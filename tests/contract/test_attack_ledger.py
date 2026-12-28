"""The Attack action counted in attacks: Extra Attack, an attack replaced, an
Action barred from a kind, and Loading.

Creatures are `interaction_fixtures.creature()`: level 5 (+3 proficiency), AC 15,
60 hit points, 10 in every score a case does not name. The hero has Strength 16
(+3), so a natural 15 hits 15 for the die + 3 and a natural 1 misses.

Sources: ROADMAP `w3u`; XPHB "Extra Attack", "Action Surge", "Loading",
"Light", "Actions" -> Attack; Rules Glossary "Incapacitated";
`docs/decisions.md` § w3u.
"""

import importlib
import itertools
import pkgutil
from collections.abc import Callable, Iterator
from typing import Any, ClassVar, Final

import pytest

import dndsim
from dndsim.actions.attack import Attack, LightAttack
from dndsim.actions.base import Action, legal
from dndsim.actions.dash import Dash
from dndsim.actions.disengage import Disengage
from dndsim.actions.dodge import Dodge
from dndsim.actions.move import Move
from dndsim.actions.pick_up import PickUpWeapon
from dndsim.actions.stabilize import Stabilize
from dndsim.actions.stand_up import StandUp
from dndsim.actions.unarmed import (
    Grapple,
    ShoveDown,
    ShovePush,
    UnarmedStrike,
    unarmed_options,
)
from dndsim.apl.apl import Apl, Entry
from dndsim.conditions.charmed import Charmed
from dndsim.conditions.incapacitated import Incapacitated
from dndsim.core.errors import EconomyError
from dndsim.core.geometry import Cell
from dndsim.core.log import EventLog, LogLevel
from dndsim.core.rng import MersenneRng, Rng, ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.economy import ActionEconomy
from dndsim.creatures.stats import UNARMED_STRIKE, StatBlock, Weapon
from dndsim.engine.attack import ATTACK, PREVENTED
from dndsim.engine.turn import offers, take_turn
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.hooks.contexts import AttackDeclaredContext, MissContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, ActionCost, ActionKind
from interaction_fixtures import creature
from weapon_fixtures import (
    BLOWGUN,
    DAGGER,
    GREATSWORD,
    HAND_CROSSBOW,
    SHORTSWORD,
)

ACTION: Final = ActionCost.ACTION
BONUS: Final = ActionCost.BONUS_ACTION
REACTION: Final = ActionCost.REACTION
MAGIC: Final = ActionKind.MAGIC
NOT_MAGIC: Final = frozenset({MAGIC})

MISS: Final = (1,)
FAR: Final = 4
"""20 feet east: out of reach, inside the ranges here."""


# --- Commands ------------------------------------------------------------------


class _Free(Action[None]):
    """A Command with nothing to ask and nothing to do."""

    COST: ClassVar[ActionCost | None] = ACTION

    def _permits(self) -> bool:
        return True

    def _perform(self, rng: Rng) -> None:
        return None


class Breath(_Free):
    """Takes the place of one attack, once an Attack action."""

    ID: ClassVar[str] = "test.ledger_breath"
    KIND: ClassVar[ActionKind | None] = ActionKind.ATTACK
    ATTACKS: ClassVar[int] = 1
    ONCE_PER_ATTACK_ACTION: ClassVar[bool] = True


class Trick(_Free):
    """Takes the place of one attack, as often as wanted."""

    ID: ClassVar[str] = "test.ledger_trick"
    KIND: ClassVar[ActionKind | None] = ActionKind.ATTACK
    ATTACKS: ClassVar[int] = 1


class Volley(_Free):
    """Takes the place of two attacks."""

    ID: ClassVar[str] = "test.ledger_volley"
    KIND: ClassVar[ActionKind | None] = ActionKind.ATTACK
    ATTACKS: ClassVar[int] = 2


class Cast(_Free):
    """A Magic action."""

    ID: ClassVar[str] = "test.ledger_cast"
    KIND: ClassVar[ActionKind | None] = MAGIC


class QuickCast(Cast):
    """The same, as a Bonus Action."""

    ID: ClassVar[str] = "test.ledger_quick_cast"
    COST: ClassVar[ActionCost | None] = BONUS


class Ponder(_Free):
    """An action of no kind the game names."""

    ID: ClassVar[str] = "test.ledger_ponder"


class CunningDash(Dash):
    ID: ClassVar[str] = "test.ledger_cunning_dash"
    COST: ClassVar[ActionCost | None] = BONUS


class FreeDodge(Dodge):
    ID: ClassVar[str] = "test.ledger_free_dodge"
    COST: ClassVar[ActionCost | None] = None


class BonusGrapple(Grapple):
    ID: ClassVar[str] = "test.ledger_bonus_grapple"
    COST: ClassVar[ActionCost | None] = BONUS


class FreeGrapple(Grapple):
    ID: ClassVar[str] = "test.ledger_free_grapple"
    COST: ClassVar[ActionCost | None] = None


class BonusAttack(Attack):
    ID: ClassVar[str] = "test.ledger_bonus_attack"
    COST: ClassVar[ActionCost | None] = BONUS


class FreeAttack(Attack):
    ID: ClassVar[str] = "test.ledger_free_attack"
    COST: ClassVar[ActionCost | None] = None


class RenamedAttack(Attack):
    """An attack under another id, at the same cost."""

    ID: ClassVar[str] = "test.ledger_renamed_attack"


class OnceStrike(Attack):
    """An attack that can be made once an Attack action, with any weapon."""

    ID: ClassVar[str] = "test.ledger_once_strike"
    ONCE_PER_ATTACK_ACTION: ClassVar[bool] = True


class Bag(Feature):
    """Offers the Commands above that need no target."""

    ID = "test.ledger_bag"
    SOURCE_REF = ("test", "You know all of these.")
    KINDS: ClassVar[tuple[type[Action[Any]], ...]] = (
        Breath,
        Trick,
        Volley,
        Cast,
        QuickCast,
        Ponder,
        CunningDash,
        FreeDodge,
    )
    COMMANDS: ClassVar[tuple[str, ...]] = tuple(kind.ID for kind in KINDS)

    def commands(self, world: World) -> tuple[Action[Any], ...]:
        return tuple(kind(self.creature) for kind in self.KINDS)


# --- The fight -----------------------------------------------------------------


def turn(attacks: int = 2, *, extra: int = 0) -> ActionEconomy:
    """A turn begun by a creature whose Attack action is `attacks` attacks, with
    `extra` Actions more than its own."""
    economy = ActionEconomy()
    economy.allow_attacks(attacks)
    economy.turn_started(30)
    if extra:
        economy.grant(ACTION, extra)
    return economy


def duel(
    *,
    attacks: int = 2,
    weapon: Weapon | None = GREATSWORD,
    carried: dict[Weapon, int] | None = None,
    ammunition: dict[str, int] | None = None,
    foe_cell: int = 1,
) -> tuple[World, Creature, Creature]:
    """The hero, its turn started with `attacks` attacks, and a foe to its
    east."""
    scores = {**dict.fromkeys(Ability, 10), Ability.STRENGTH: 16}
    hero = Creature(
        name="hero",
        stats=StatBlock(abilities=scores, max_hp=60, level=5),
        position=Cell(0, 0),
        weapon=weapon,
        carried=carried,
        ammunition=ammunition,
    )
    foe = creature("foe", cell=foe_cell)
    world = World(log=EventLog(LogLevel.FULL), rng=ScriptedRng([]))
    world.seat(hero, "heroes")
    world.seat(foe, "monsters")
    hero.economy.allow_attacks(attacks)
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe


def shot(world: World, hero: Creature, foe: Creature, weapon: Weapon) -> Attack:
    return Attack(hero, foe, weapon=weapon, world=world)


def do(*commands: Action[Any]) -> None:
    """Carry each out; an attack misses on its one or two natural 1s, and a
    save is a natural 20."""
    for command in commands:
        faces = [1, 1] if isinstance(command, Attack) else [20]
        command.execute(rng=ScriptedRng(faces))


# --- Extra Attack ----------------------------------------------------------------


@pytest.mark.parametrize("given", [(2, 3), (3, 2), (3, 3, 2), (2, 2, 3)])
def test_extra_attacks_do_not_add_up(given: tuple[int, ...]) -> None:
    economy = ActionEconomy()
    assert economy.attacks_per_action == 1
    for count in given:
        economy.allow_attacks(count)
    assert economy.attacks_per_action == 3
    economy.turn_started(30)
    for _ in range(3):
        assert economy.can_attack()
        economy.attack()
    assert not economy.can_attack()


def test_the_number_of_attacks_is_not_assigned() -> None:
    economy = ActionEconomy()
    with pytest.raises(AttributeError):
        economy.attacks_per_action = 3  # type: ignore[misc]
    assert economy.attacks_per_action == 1


def test_one_attack_is_all_an_attack_action_is_without_it() -> None:
    world, hero, foe = duel(attacks=1)
    do(Attack(hero, foe, world=world))
    assert not Attack(hero, foe, world=world).is_legal()
    assert hero.economy.actions == 0


@pytest.mark.parametrize(
    "pair",
    list(
        itertools.product(
            (Attack, UnarmedStrike, Grapple, ShoveDown, ShovePush, Trick), repeat=2
        )
    ),
)
def test_every_kind_of_attack_spends_one(pair: tuple[Any, Any]) -> None:
    """The Dagger leaves a hand free to Grapple. Every save succeeds."""
    world, hero, foe = duel(weapon=DAGGER)

    def make(kind: Any) -> Action[Any]:
        made = kind(hero) if kind is Trick else kind(hero, foe, world=world)
        assert isinstance(made, Action)
        return made

    first, second = (make(kind) for kind in pair)
    do(first)
    assert (hero.economy.actions, hero.economy.attacks) == (0, 1)
    do(second)
    assert (hero.economy.actions, hero.economy.attacks) == (0, 0)
    third = make(pair[0])
    assert not third.is_legal()
    with pytest.raises(ValueError, match="cannot take"):
        third.execute(rng=ScriptedRng([]))


def test_other_things_come_between_two_attacks() -> None:
    """The second Action pays for the Dodge, not the first attack's rest."""
    world, hero, foe = duel()
    hero.economy.grant(ACTION)
    do(Attack(hero, foe, world=world), Dodge(hero), CunningDash(hero))
    hero.economy.move(5)
    assert (hero.economy.actions, hero.economy.bonus_actions) == (0, 0)
    do(Attack(hero, foe, world=world))
    assert not Attack(hero, foe, world=world).is_legal()


def test_a_foe_out_of_reach_is_walked_to_between_two_attacks() -> None:
    world, hero, foe = duel()
    far = creature("far", cell=3)
    far.position = Cell(0, 3)
    world.seat(far, "monsters")
    do(Attack(hero, foe, world=world))
    assert not Attack(hero, far, world=world).is_legal()
    do(Move(hero, far, world=world))
    assert Attack(hero, far, world=world).is_legal()


def test_attacks_left_over_are_lost_at_the_next_turn() -> None:
    """2 in the action less 1, then a fresh 2 and no more."""
    economy = turn()
    economy.attack()
    economy.turn_started(30)
    assert economy.attacks == 0
    economy.spend(ACTION)
    assert not economy.can_attack()
    with pytest.raises(EconomyError):
        economy.attack()


def test_the_number_of_attacks_outlasts_the_turn() -> None:
    economy = turn(3)
    economy.turn_started(30)
    assert economy.attacks_per_action == 3


def test_attacks_left_over_buy_no_other_action() -> None:
    world, hero, foe = duel()
    do(Attack(hero, foe, world=world))
    assert not Dodge(hero).is_legal()
    assert not Cast(hero).is_legal()


def test_an_incapacitated_creature_has_no_attack_left() -> None:
    """With one in hand of the action taken, and with the Action not taken."""
    for taken in (False, True):
        world, hero, foe = duel()
        if taken:
            do(Attack(hero, foe, world=world))
        hero.effects.apply(Incapacitated(hero))
        assert not hero.economy.can_attack()
        with pytest.raises(EconomyError):
            hero.economy.attack()
        assert not Attack(hero, foe, world=world).is_legal()
        assert unarmed_options(world, hero, [foe]) == []
        assert legal(hero, [Attack(hero, foe, world=world), Trick(hero)]) == []


def test_a_policy_attacks_twice_a_turn() -> None:
    """Three turns, two attacks each."""
    rng = MersenneRng(3)
    world, hero, foe = duel()
    apl = Apl([Entry("attack")]).bind(hero, world)
    for number in (1, 2, 3):
        foe.hp = 60
        take_turn(world, hero, number, policy=apl, rng=rng)
        assert world.log is not None
        swings = [record for record in world.log if record[0] == ATTACK]
        assert len(swings) == 2 * number


def test_the_light_attack_is_beside_the_attack_action() -> None:
    """Two Shortsword attacks, and the held Dagger as the Bonus
    Action; it spends none of the attacks."""
    world, hero, foe = duel(weapon=SHORTSWORD, carried={DAGGER: 1})
    hero.draw(DAGGER)
    do(Attack(hero, foe, world=world))
    light = LightAttack(hero, foe, weapon=DAGGER, world=world)
    do(light)
    assert (hero.economy.attacks, hero.economy.bonus_actions) == (1, 0)
    do(Attack(hero, foe, world=world))
    assert not hero.economy.can_attack()


# --- An attack folded into another Command --------------------------------------


class Listens(HookSource):
    """Records whether each of its owner's attacks is part of the Attack action,
    as declared and as it reads on the miss."""

    __slots__ = ("heard",)

    ID = "test.ledger_listens"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.heard: list[bool] = []

    @hook("on_declare_attack")
    def declared(self, ctx: AttackDeclaredContext) -> R:
        self.heard.append(ctx.attack_action)
        return R.SKIPPED

    @hook("on_miss")
    def missed(self, ctx: MissContext) -> R:
        self.heard.append(ctx.attack.attack_action)
        return R.SKIPPED


def light_duel() -> tuple[World, Creature, Creature, Listens]:
    """The hero with a Shortsword and a Dagger, both Light, in hand."""
    world, hero, foe = duel(weapon=SHORTSWORD, carried={DAGGER: 1})
    hero.draw(DAGGER)
    listens = Listens(hero)
    hero.attach(listens)
    return world, hero, foe, listens


def light_offered(world: World, hero: Creature) -> list[str]:
    return [
        offer.weapon.name
        for offer in offers(world, hero)
        if isinstance(offer, LightAttack) and offer.weapon is not None
    ]


@pytest.mark.parametrize("host", [CunningDash, FreeDodge, Dodge, BonusAttack])
def test_an_attack_folded_outside_the_attack_action_is_no_part_of_it(
    host: Any,
) -> None:
    """The Bonus Action is still in hand, so only the fold withholds the Light
    attack."""
    world, hero, foe, listens = light_duel()
    into = host(hero, foe, world=world) if host is BonusAttack else host(hero)
    folded = into.fold(shot(world, hero, foe, SHORTSWORD), rng=ScriptedRng(MISS))
    assert folded is not None
    assert listens.heard == [False, False]
    assert hero.economy.light_attack is None
    assert hero.economy.bonus_actions == 1
    assert light_offered(world, hero) == []


def test_an_attack_folded_into_one_of_the_attacks_is_part_of_the_action() -> None:
    world, hero, foe, listens = light_duel()
    host = Trick(hero)
    do(host)
    folded = host.fold(shot(world, hero, foe, SHORTSWORD), rng=ScriptedRng(MISS))
    assert folded is not None
    assert listens.heard == [True, True]
    assert light_offered(world, hero) == ["Dagger"]
    # The Trick took one of the two, and the folded attack none.
    assert hero.economy.attacks == 1


def test_an_unfolded_attack_is_part_of_the_attack_action() -> None:
    world, hero, foe, listens = light_duel()
    do(shot(world, hero, foe, SHORTSWORD))
    assert listens.heard == [True, True]
    assert light_offered(world, hero) == ["Dagger"]


def test_a_folded_attack_leaves_the_light_attack_already_earned() -> None:
    world, hero, foe, _ = light_duel()
    do(shot(world, hero, foe, SHORTSWORD))
    host = FreeDodge(hero)
    host.fold(shot(world, hero, foe, DAGGER), rng=ScriptedRng(MISS))
    assert light_offered(world, hero) == ["Dagger"]


# --- An attack replaced -----------------------------------------------------------


@pytest.mark.parametrize("breath_first", [True, False])
def test_a_command_takes_the_place_of_either_attack(breath_first: bool) -> None:
    world, hero, foe = duel()
    pair: list[Action[Any]] = [Breath(hero), Attack(hero, foe, world=world)]
    do(*(pair if breath_first else reversed(pair)))
    assert (hero.economy.actions, hero.economy.attacks) == (0, 0)
    assert not Breath(hero).is_legal()
    assert not Attack(hero, foe, world=world).is_legal()


def test_two_attacks_replaced_need_two() -> None:
    _, hero, _ = duel(attacks=1)
    assert not Volley(hero).is_legal()
    _, hero, _ = duel(attacks=2)
    do(Volley(hero))
    assert (hero.economy.actions, hero.economy.attacks) == (0, 0)
    _, hero, _ = duel(attacks=2)
    do(Trick(hero))
    assert not Volley(hero).is_legal()
    # 3 - 1 = 2 left.
    _, hero, _ = duel(attacks=3)
    do(Trick(hero), Volley(hero))
    assert hero.economy.attacks == 0


def test_two_attacks_replaced_take_a_second_attack_action_for_want_of_one() -> None:
    """2 - 1 = 1 left of the first; the second is all the Volley's."""
    _, hero, _ = duel()
    hero.economy.grant(ACTION)
    do(Trick(hero), Volley(hero))
    assert hero.economy.actions == 0
    do(Trick(hero))
    assert not hero.economy.can_attack()


def test_two_attacks_replaced_are_both_of_one_attack_action() -> None:
    """A second Breath opens the second action, which leaves 1 of each: 2 left,
    and no two of one action. A third action pays for the Volley."""
    _, hero, _ = duel()
    hero.economy.grant(ACTION)
    do(Breath(hero), Breath(hero))
    assert (hero.economy.actions, hero.economy.attacks) == (0, 2)
    assert not Volley(hero).is_legal()
    assert legal(hero, [Volley(hero)]) == []
    with pytest.raises(EconomyError):
        hero.economy.attack(2)
    assert hero.economy.attacks == 2
    hero.economy.grant(ACTION)
    do(Volley(hero), Trick(hero), Trick(hero))
    assert (hero.economy.actions, hero.economy.attacks) == (0, 0)


def test_a_refused_attack_spends_nothing() -> None:
    economy = turn(1)
    with pytest.raises(EconomyError):
        economy.attack(2)
    assert (economy.actions, economy.attacks) == (1, 0)


def test_one_of_the_attacks_is_replaced_once_an_attack_action() -> None:
    """Three attacks to an action; a second Attack action allows it again."""
    world, hero, foe = duel(attacks=3)
    do(Breath(hero))
    assert not Breath(hero).is_legal()
    do(Attack(hero, foe, world=world))
    assert not Breath(hero).is_legal()
    assert Trick(hero).is_legal()
    hero.economy.grant(ACTION)
    do(Breath(hero))
    assert hero.economy.actions == 0
    assert not Breath(hero).is_legal()


def test_it_is_allowed_again_on_the_next_turn() -> None:
    _, hero, _ = duel()
    do(Breath(hero))
    hero.economy.turn_started(30)
    assert Breath(hero).is_legal()


def test_the_rest_of_the_first_attack_action_does_not_hold_it_twice() -> None:
    """Two Actions of two attacks. Breath is one of the first's; the Volley
    needs two, so it is the whole of the second. What is left is the first's
    other attack, and the first has had its Breath."""
    _, hero, _ = duel()
    hero.economy.grant(ACTION)
    do(Breath(hero), Volley(hero))
    assert hero.economy.actions == 0
    assert Trick(hero).is_legal()
    assert not Breath(hero).is_legal()


def test_both_attack_actions_hold_it_once_each_in_any_order() -> None:
    _, hero, _ = duel()
    hero.economy.grant(ACTION)
    do(Breath(hero), Breath(hero), Trick(hero), Trick(hero))
    assert not hero.economy.can_attack()
    _, hero, _ = duel()
    hero.economy.grant(ACTION)
    do(Breath(hero), Trick(hero), Trick(hero), Breath(hero))
    assert not hero.economy.can_attack()


# --- A Command at another cost -----------------------------------------------------


def test_a_cheaper_command_is_a_subclass_with_its_own_cost() -> None:
    world, hero, foe = duel(weapon=None)
    do(CunningDash(hero), FreeDodge(hero), FreeDodge(hero))
    assert (hero.economy.actions, hero.economy.bonus_actions) == (1, 0)
    assert hero.economy.movement_ft == 60
    assert not CunningDash(hero).is_legal()
    hero.economy.grant(BONUS)
    do(BonusGrapple(hero, foe, world=world))
    assert (hero.economy.actions, hero.economy.bonus_actions) == (1, 0)
    assert hero.economy.attacks == 0


@pytest.mark.parametrize("taken", [False, True])
@pytest.mark.parametrize(
    ("kind", "bonus_actions"),
    [(BonusAttack, 0), (BonusGrapple, 0), (FreeAttack, 1), (FreeGrapple, 1)],
)
def test_an_attack_at_another_cost_spends_that_and_no_attack(
    kind: type[Attack] | type[Grapple], bonus_actions: int, taken: bool
) -> None:
    """Before the Attack action, 1 Action and 0 attacks open; after its first
    attack, 0 and 2 - 1 = 1."""
    assert kind.ATTACKS == 0
    world, hero, foe = duel(weapon=DAGGER)
    if taken:
        do(Attack(hero, foe, world=world))
    do(kind(hero, foe, world=world))
    economy = hero.economy
    assert economy.bonus_actions == bonus_actions
    assert (economy.actions, economy.attacks) == ((0, 1) if taken else (1, 0))
    again = kind(hero, foe, world=world)
    assert again.is_legal() is (bonus_actions == 1)
    assert legal(hero, [again]) == ([again] if bonus_actions else [])


def test_an_attack_at_another_cost_needs_no_attack_left() -> None:
    world, hero, foe = duel()
    do(*(Attack(hero, foe, world=world) for _ in range(2)))
    do(BonusAttack(hero, foe, world=world), FreeAttack(hero, foe, world=world))
    assert (hero.economy.actions, hero.economy.bonus_actions) == (0, 0)


def test_an_attack_under_another_id_is_still_one_of_the_attacks() -> None:
    world, hero, foe = duel()
    do(RenamedAttack(hero, foe, world=world))
    assert (hero.economy.actions, hero.economy.attacks) == (0, 1)


def test_every_command_that_is_an_attack_costs_an_attack_action() -> None:
    for module in pkgutil.walk_packages(dndsim.__path__, "dndsim."):
        # Importing the template registers its placeholder feature.
        if not module.name.endswith(("__main__", ".TEMPLATE")):
            importlib.import_module(module.name)

    def descend(cls: type[Any]) -> Iterator[type[Any]]:
        for sub in cls.__subclasses__():
            yield sub
            yield from descend(sub)

    counted = {
        cls
        for cls in descend(Action)
        if cls.__module__.startswith("dndsim.") and cls.ATTACKS > 0
    }
    assert {Attack, UnarmedStrike, Grapple, ShoveDown, ShovePush} <= counted
    for cls in counted:
        assert (cls.KIND, cls.COST) == (ActionKind.ATTACK, ACTION), cls


def test_the_kinds_are_the_xphb_s() -> None:
    kinds: dict[type[Action[Any]], ActionKind] = {
        Attack: ActionKind.ATTACK,
        Grapple: ActionKind.ATTACK,
        Dash: ActionKind.DASH,
        Disengage: ActionKind.DISENGAGE,
        Dodge: ActionKind.DODGE,
        Stabilize: ActionKind.HELP,
    }
    assert {cls: cls.KIND for cls in kinds} == kinds


# --- An Action barred from a kind (Action Surge) --------------------------------------


@pytest.mark.parametrize("cast_first", [True, False])
def test_action_surge_leaves_one_magic_action_in_either_order(
    cast_first: bool,
) -> None:
    world, hero, foe = duel(attacks=1)
    hero.economy.grant(ACTION, barred=NOT_MAGIC)
    swing = Attack(hero, foe, world=world)
    if cast_first:
        do(Cast(hero))
        assert not Cast(hero).is_legal()
        assert swing.is_legal()
        do(swing)
    else:
        do(swing)
        assert Cast(hero).is_legal()
        do(Cast(hero))
    assert hero.economy.actions == 0
    assert not Cast(hero).is_legal()
    assert not swing.is_legal()


@pytest.mark.parametrize("other", [Dodge, Ponder, Dash])
def test_any_other_action_leaves_the_one_for_magic(other: Any) -> None:
    _, hero, _ = duel()
    hero.economy.grant(ACTION, barred=NOT_MAGIC)
    do(other(hero))
    assert Cast(hero).is_legal()
    do(Cast(hero))
    assert not other(hero).is_legal()


def test_a_surge_granted_after_the_magic_action_does_not_pay_for_another() -> None:
    _, hero, _ = duel()
    do(Cast(hero))
    hero.economy.grant(ACTION, barred=NOT_MAGIC)
    assert not Cast(hero).is_legal()
    with pytest.raises(EconomyError):
        hero.economy.spend(ACTION, MAGIC)
    assert hero.economy.actions == 1
    assert Dodge(hero).is_legal()


def test_a_magic_bonus_action_is_not_barred() -> None:
    _, hero, _ = duel()
    do(Cast(hero))
    hero.economy.grant(ACTION, barred=NOT_MAGIC)
    assert QuickCast(hero).is_legal()


def test_two_surges_give_one_magic_action_between_three() -> None:
    _, hero, _ = duel()
    hero.economy.grant(ACTION, 2, barred=NOT_MAGIC)
    do(Dodge(hero), Dodge(hero))
    assert Cast(hero).is_legal()
    do(Cast(hero))
    assert hero.economy.actions == 0


def test_two_bars_of_different_kinds_each_pay_for_the_other() -> None:
    economy = ActionEconomy()
    economy.grant(ACTION, barred=NOT_MAGIC)
    economy.grant(ACTION, barred={ActionKind.ATTACK})
    economy.attack()
    assert not economy.can_attack()
    assert economy.can_spend(ACTION, MAGIC)
    economy.spend(ACTION, MAGIC)
    assert economy.actions == 0


def test_a_bar_is_forgotten_at_the_next_turn() -> None:
    _, hero, _ = duel()
    hero.economy.grant(ACTION, barred=NOT_MAGIC)
    hero.economy.turn_started(30)
    assert hero.economy.actions == 1
    assert Cast(hero).is_legal()


@pytest.mark.parametrize("cost", [BONUS, REACTION])
def test_only_an_action_is_barred(cost: ActionCost) -> None:
    economy = turn()
    with pytest.raises(EconomyError):
        economy.grant(cost, barred=NOT_MAGIC)
    assert (economy.bonus_actions, economy.reactions) == (1, 1)


def test_a_surged_attack_action_is_two_more_attacks() -> None:
    """2 + 2 = 4, and the ordinary Action's two are not the barred one's."""
    world, hero, foe = duel()
    hero.economy.grant(ACTION, barred=NOT_MAGIC)
    do(*(Attack(hero, foe, world=world) for _ in range(4)))
    assert not Attack(hero, foe, world=world).is_legal()


# --- Loading --------------------------------------------------------------------------


def archer(
    *, attacks: int = 2, foe_cell: int = 1
) -> tuple[World, Creature, Creature, Attack]:
    world, hero, foe = duel(
        attacks=attacks,
        weapon=BLOWGUN,
        carried={DAGGER: 1},
        ammunition={"Needle": 9},
        foe_cell=foe_cell,
    )
    return world, hero, foe, shot(world, hero, foe, BLOWGUN)


def test_a_loading_weapon_fires_once_an_attack_action() -> None:
    world, hero, foe, fire = archer(attacks=3)
    do(fire)
    assert hero.ammunition("Needle") == 8
    assert not fire.is_legal()
    with pytest.raises(ValueError, match="cannot take"):
        fire.execute(rng=ScriptedRng([]))
    do(UnarmedStrike(hero, foe, world=world))
    assert not fire.is_legal()
    assert hero.economy.can_attack()


@pytest.mark.parametrize("name", ["dagger", "unarmed", "grapple", "trick"])
@pytest.mark.parametrize("fire_first", [True, False])
def test_another_attack_goes_with_a_loading_weapon(name: str, fire_first: bool) -> None:
    world, hero, foe, fire = archer()
    others: dict[str, Callable[[], Action[Any]]] = {
        "dagger": lambda: shot(world, hero, foe, DAGGER),
        "unarmed": lambda: UnarmedStrike(hero, foe, world=world),
        "grapple": lambda: Grapple(hero, foe, world=world),
        "trick": lambda: Trick(hero),
    }
    other = others[name]()
    do(fire if fire_first else other)
    second = other if fire_first else fire
    if name == "dagger" and not fire_first:
        # The Dagger drawn fills the hand that loads.
        hero.stow(1)
    assert second.is_legal()
    do(second)
    assert hero.ammunition("Needle") == 8
    assert not hero.economy.can_attack()


def test_two_shots_with_a_loading_weapon_take_two_attack_actions() -> None:
    """The second opens the second action; the attack left of each is not a
    shot."""
    world, hero, foe, fire = archer()
    hero.economy.grant(ACTION)
    do(fire, fire)
    assert (hero.economy.actions, hero.ammunition("Needle")) == (0, 7)
    assert not fire.is_legal()
    do(UnarmedStrike(hero, foe, world=world))
    assert not fire.is_legal()
    do(UnarmedStrike(hero, foe, world=world))
    assert not hero.economy.can_attack()


def test_a_loading_weapon_loads_again_on_the_next_turn() -> None:
    _, hero, _, fire = archer()
    do(fire)
    hero.economy.turn_started(30)
    assert fire.is_legal()


def test_the_rest_of_the_first_attack_action_does_not_fire_it_twice() -> None:
    """As with a Breath: the Volley is the whole of the second Action, and the
    first has fired its one Needle."""
    _, hero, _, fire = archer()
    hero.economy.grant(ACTION)
    do(fire, Volley(hero))
    assert hero.economy.actions == 0
    assert not fire.is_legal()


def test_two_attack_actions_each_hold_a_shot_and_a_breath() -> None:
    """The second shot opens the second action; the attack left of each is
    free for its own Breath."""
    _, hero, _, fire = archer()
    hero.economy.grant(ACTION)
    do(fire, fire, Breath(hero))
    assert Breath(hero).is_legal()


def test_an_incidental_action_between_does_not_reload() -> None:
    _, hero, _, fire = archer()
    hero.economy.grant(ACTION)
    do(fire, Dodge(hero))
    assert hero.economy.attacks == 1
    assert not fire.is_legal()


def test_a_bonus_action_fires_a_loading_weapon_of_its_own() -> None:
    """A Hand Crossbow, then the Dagger thrown, which leaves the hand, then the
    Hand Crossbow, the other Light weapon, as the Bonus Action: one Bolt by the
    Action and one by the Bonus Action."""
    world, hero, foe = duel(
        weapon=HAND_CROSSBOW,
        carried={DAGGER: 1},
        ammunition={"Bolt": 5},
        foe_cell=FAR,
    )
    fire = shot(world, hero, foe, HAND_CROSSBOW)
    do(fire, shot(world, hero, foe, DAGGER))
    light = LightAttack(hero, foe, weapon=HAND_CROSSBOW, world=world)
    assert light.is_legal()
    do(light)
    assert hero.ammunition("Bolt") == 3


def test_a_loading_attack_folds_when_no_attack_is_left() -> None:
    """Folded into a Bonus Action, it is paid for by none of the Attack
    action."""
    world, hero, foe, fire = archer(foe_cell=FAR)
    hero.economy.spend(ACTION)
    host = CunningDash(hero)
    thrown = shot(world, hero, foe, DAGGER)
    assert host.fold(thrown, rng=ScriptedRng(MISS)) is not None
    assert host.fold(fire, rng=ScriptedRng(MISS)) is not None
    assert (hero.economy.actions, hero.economy.attacks) == (0, 0)


def test_a_once_only_attack_with_a_loading_weapon_is_still_once_only() -> None:
    """The Needle, then the Dagger: the same Command twice in one Attack
    action."""
    world, hero, foe, _ = archer()
    do(OnceStrike(hero, foe, weapon=BLOWGUN, world=world))
    assert not OnceStrike(hero, foe, weapon=DAGGER, world=world).is_legal()
    assert shot(world, hero, foe, DAGGER).is_legal()


# --- What a folded Command shares with its host ---------------------------------


class Hosts(Action[list[Any]]):
    """One attack of the Attack action that folds `inner` in, in order, and
    returns what each came to."""

    ID: ClassVar[str] = "test.ledger_hosts"
    COST: ClassVar[ActionCost | None] = ACTION
    KIND: ClassVar[ActionKind | None] = ActionKind.ATTACK
    ATTACKS: ClassVar[int] = 1

    def __init__(self, actor: Creature, *inner: Action[Any]) -> None:
        super().__init__(actor)
        self.inner = inner

    def _permits(self) -> bool:
        return True

    def _perform(self, rng: Rng) -> list[Any]:
        return [self.fold(command, rng=rng) for command in self.inner]


class BonusHosts(Hosts):
    ID: ClassVar[str] = "test.ledger_bonus_hosts"
    COST: ClassVar[ActionCost | None] = BONUS


class FreeHosts(Hosts):
    ID: ClassVar[str] = "test.ledger_free_hosts"
    COST: ClassVar[ActionCost | None] = None


class DodgeHosts(Hosts):
    """An Action that is not the Attack action."""

    ID: ClassVar[str] = "test.ledger_dodge_hosts"
    KIND: ClassVar[ActionKind | None] = ActionKind.DODGE
    ATTACKS: ClassVar[int] = 0


class ShootsOn(Attack):
    """An attack that folds `inner` in after it."""

    ID: ClassVar[str] = "test.ledger_shoots_on"
    inner: tuple[Action[Any], ...] = ()
    came_to: list[Any]

    def _perform(self, rng: Rng) -> Any:
        result = super()._perform(rng)
        self.came_to = [self.fold(command, rng=rng) for command in self.inner]
        return result


class Nick(LightAttack):
    """The Light attack made as part of the Attack action, for nothing."""

    ID: ClassVar[str] = "test.ledger_nick"
    COST: ClassVar[ActionCost | None] = None

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.attack_action = True


class Marks(_Free):
    """Once an action; records that it happened."""

    ID: ClassVar[str] = "test.ledger_marks"
    COST: ClassVar[ActionCost | None] = None
    ONCE_PER_ATTACK_ACTION: ClassVar[bool] = True

    def __init__(self, actor: Creature, made: list[str]) -> None:
        super().__init__(actor)
        self.made = made

    def _perform(self, rng: Rng) -> None:
        self.made.append(self.ID)


OUTSIDE: Final = (BonusHosts, FreeHosts, DodgeHosts)


def ones() -> ScriptedRng:
    """Every d20 a natural 1, to spare."""
    return ScriptedRng([1] * 20)


def fired(results: list[Any]) -> list[bool]:
    return [result is not None for result in results]


@pytest.mark.parametrize("weapon", [BLOWGUN, HAND_CROSSBOW])
def test_a_shot_folded_into_the_attack_that_fired_it_is_refused(
    weapon: Weapon,
) -> None:
    """One piece spent of 9, and the Dagger folds all the same."""
    kind = weapon.ammunition
    assert kind is not None
    world, hero, foe = duel(
        weapon=weapon, carried={DAGGER: 1}, ammunition={kind: 9}, foe_cell=FAR
    )
    host = ShootsOn(hero, foe, weapon=weapon, world=world)
    host.inner = (
        shot(world, hero, foe, weapon),
        shot(world, hero, foe, DAGGER),
        shot(world, hero, foe, weapon),
    )
    host.execute(rng=ones())
    assert fired(host.came_to) == [False, True, False]
    assert hero.ammunition(kind) == 8


def test_a_folded_shot_is_the_attack_action_s_one() -> None:
    """The second attack may not fire, and may be anything else."""
    world, hero, foe, fire = archer()
    results = Hosts(hero, shot(world, hero, foe, BLOWGUN)).execute(rng=ones())
    assert fired(results) == [True]
    assert not fire.is_legal()
    assert legal(hero, [fire]) == []
    assert "attack Blowgun" not in _named(offers(world, hero))
    results = Hosts(hero, shot(world, hero, foe, BLOWGUN)).execute(rng=ones())
    assert fired(results) == [False]
    assert hero.ammunition("Needle") == 8


def test_a_shot_before_the_host_counts_against_a_folded_one() -> None:
    world, hero, foe, fire = archer()
    do(fire)
    host = Hosts(hero, shot(world, hero, foe, BLOWGUN))
    assert fired(host.execute(rng=ones())) == [False]
    assert hero.ammunition("Needle") == 8


def test_the_last_attack_of_the_action_still_holds_what_it_did() -> None:
    """One attack to the action, so none is left when the folds are asked."""
    world, hero, foe, _ = archer(attacks=1)
    host = Hosts(hero, *(shot(world, hero, foe, BLOWGUN) for _ in range(2)))
    assert fired(host.execute(rng=ones())) == [True, False]
    assert hero.ammunition("Needle") == 8


@pytest.mark.parametrize("kind", [Hosts, *OUTSIDE])
def test_two_shots_folded_into_one_command_fire_one(kind: type[Hosts]) -> None:
    world, hero, foe, _ = archer(foe_cell=FAR)
    host = kind(
        hero,
        shot(world, hero, foe, BLOWGUN),
        shot(world, hero, foe, BLOWGUN),
        shot(world, hero, foe, DAGGER),
    )
    assert fired(host.execute(rng=ones())) == [True, False, True]
    assert hero.ammunition("Needle") == 8


@pytest.mark.parametrize("kind", OUTSIDE)
def test_a_shot_outside_the_attack_action_leaves_the_action_its_own(
    kind: type[Hosts],
) -> None:
    """XPHB "Loading": one by "an action, a Bonus Action, or a Reaction"."""
    world, hero, foe, fire = archer()
    hero.economy.grant(ACTION)
    do(fire)
    host = kind(hero, shot(world, hero, foe, BLOWGUN))
    assert fired(host.execute(rng=ones())) == [True]
    assert hero.ammunition("Needle") == 7


@pytest.mark.parametrize("kind", [Hosts, *OUTSIDE])
def test_a_once_only_command_folded_twice_happens_once(kind: type[Hosts]) -> None:
    _, hero, _ = duel()
    made: list[str] = []
    kind(hero, Marks(hero, made), Marks(hero, made)).execute(rng=ones())
    assert made == [Marks.ID]


def test_a_once_only_command_does_not_fold_into_itself() -> None:
    _, hero, _ = duel()
    made: list[str] = []
    host = Marks(hero, made)
    host.execute(rng=ones())
    host.fold(Marks(hero, made), rng=ones())
    assert made == [Marks.ID]


def test_a_fold_that_cannot_be_done_uses_up_nothing() -> None:
    """The Blowgun at a foe out of its range, then at one within it."""
    world, hero, foe, fire = archer()
    far = creature("far", cell=30)
    world.seat(far, "monsters")
    host = Hosts(hero, shot(world, hero, far, BLOWGUN), fire)
    assert fired(host.execute(rng=ones())) == [False, True]
    assert hero.ammunition("Needle") == 8

    world, hero, foe, fire = archer()
    far = creature("far", cell=30)
    world.seat(far, "monsters")
    Hosts(hero, shot(world, hero, far, BLOWGUN)).execute(rng=ones())
    assert fire.is_legal()


def test_what_was_folded_is_forgotten_by_the_next_attack_action() -> None:
    world, hero, foe, fire = archer(attacks=1)
    made: list[str] = []
    for count in (1, 2):
        host = Hosts(hero, shot(world, hero, foe, BLOWGUN), Marks(hero, made))
        host.execute(rng=ones())
        assert len(made) == count
        assert hero.ammunition("Needle") == 9 - count
        hero.economy.grant(ACTION)
    hero.economy.turn_started(30)
    assert fire.is_legal()


@pytest.mark.parametrize("kind", [Hosts, *OUTSIDE])
def test_a_command_carried_out_again_starts_afresh(kind: type[Hosts]) -> None:
    """The same object, paid for by another Action or Bonus Action."""
    world, hero, foe, _ = archer(attacks=1)
    hero.economy.grant(ACTION)
    hero.economy.grant(BONUS)
    host = kind(hero, shot(world, hero, foe, BLOWGUN))
    assert fired(host.execute(rng=ones())) == [True]
    assert fired(host.execute(rng=ones())) == [True]
    assert hero.ammunition("Needle") == 7


def test_an_attack_folded_and_then_made_is_part_of_the_attack_action() -> None:
    world, hero, foe, listens = light_duel()
    attack = shot(world, hero, foe, SHORTSWORD)
    FreeHosts(hero, attack).execute(rng=ones())
    attack.execute(rng=ones())
    assert listens.heard == [False, False, True, True]
    assert light_offered(world, hero) == ["Dagger"]


@pytest.mark.parametrize("middle", [Hosts, *OUTSIDE])
def test_a_fold_in_a_fold_is_part_of_the_outermost(middle: type[Hosts]) -> None:
    """The host fires and folds `middle`, which may not fire; the Dagger it
    folds instead is part of the Attack action."""
    world, hero, foe, _ = archer()
    listens = Listens(hero)
    hero.attach(listens)
    host = ShootsOn(hero, foe, weapon=BLOWGUN, world=world)
    blowgun, dagger = (shot(world, hero, foe, arm) for arm in (BLOWGUN, DAGGER))
    host.inner = (middle(hero, blowgun, dagger),)
    host.execute(rng=ones())
    (results,) = host.came_to
    assert fired(results) == [False, True]
    assert listens.heard == [True] * 4
    assert hero.ammunition("Needle") == 8


# --- A shot vetoed at its declaration ---------------------------------------------


def charmed_archer(
    *, attacks: int = 3
) -> tuple[World, Creature, Callable[[], Attack], Callable[[], Attack]]:
    """The archer Charmed by the foe, with a second enemy behind it: a shot at
    the charmer, which is vetoed, and one at the other."""
    world, hero, foe, _ = archer(attacks=attacks)
    other = creature("other", cell=2)
    world.seat(other, "monsters")
    hero.effects.apply(Charmed(hero, caster=foe))
    return (
        world,
        hero,
        lambda: shot(world, hero, foe, BLOWGUN),
        lambda: shot(world, hero, other, BLOWGUN),
    )


def test_a_vetoed_shot_leaves_the_action_its_one_shot() -> None:
    """Three attacks: one vetoed, one fired, and one that may not fire."""
    _, hero, vetoed, good = charmed_archer()
    assert vetoed().execute(rng=ScriptedRng([])) is PREVENTED
    assert (hero.economy.actions, hero.economy.attacks) == (0, 2)
    assert hero.ammunition("Needle") == 9
    second = good()
    assert second.is_legal()
    assert legal(hero, [second]) == [second]
    do(second)
    assert (hero.economy.attacks, hero.ammunition("Needle")) == (1, 8)
    assert not good().is_legal()
    assert not vetoed().is_legal()
    assert Trick(hero).is_legal()


def test_two_attacks_hold_a_vetoed_shot_and_a_fired_one() -> None:
    _, hero, vetoed, good = charmed_archer(attacks=2)
    assert vetoed().execute(rng=ScriptedRng([])) is PREVENTED
    do(good())
    assert (hero.economy.actions, hero.economy.attacks) == (0, 0)
    assert hero.ammunition("Needle") == 8


@pytest.mark.parametrize("kind", [Hosts, *OUTSIDE])
def test_a_vetoed_folded_shot_leaves_the_host_its_shot(kind: type[Hosts]) -> None:
    _, hero, vetoed, good = charmed_archer()
    results = kind(hero, vetoed(), good(), good()).execute(rng=ones())
    assert results[0] is PREVENTED
    assert fired(results[1:]) == [True, False]
    assert hero.ammunition("Needle") == 8


def test_a_vetoed_folded_shot_leaves_the_next_attack_its_shot() -> None:
    _, hero, vetoed, good = charmed_archer()
    assert Hosts(hero, vetoed()).execute(rng=ones()) == [PREVENTED]
    do(good())
    assert not good().is_legal()
    assert hero.ammunition("Needle") == 8


def test_a_vetoed_shot_leaves_another_once_only_entry_in_force() -> None:
    _, hero, vetoed, good = charmed_archer()
    do(Breath(hero))
    assert vetoed().execute(rng=ScriptedRng([])) is PREVENTED
    assert hero.economy.attacks == 1
    assert not Breath(hero).is_legal()
    assert good().is_legal()


# --- Another creature's Command folded in ----------------------------------------


def ally_of(
    world: World,
    *,
    weapon: Weapon,
    off_hand: Weapon | None = None,
    ammunition: dict[str, int] | None = None,
) -> tuple[Creature, Listens]:
    """An ally on the foe's other side, its turn not started."""
    ally = Creature(
        name="ally",
        stats=StatBlock(abilities=dict.fromkeys(Ability, 10), max_hp=60, level=5),
        position=Cell(2, 0),
        weapon=weapon,
        off_hand=off_hand,
        ammunition=ammunition,
    )
    world.seat(ally, "heroes")
    listens = Listens(ally)
    ally.attach(listens)
    return ally, listens


def test_an_ally_s_shot_folds_in_beside_the_host_s_own() -> None:
    world, hero, foe, fire = archer()
    ally, listens = ally_of(world, weapon=BLOWGUN, ammunition={"Needle": 3})
    host = ShootsOn(hero, foe, weapon=BLOWGUN, world=world)
    host.inner = (
        shot(world, ally, foe, BLOWGUN),
        shot(world, hero, foe, BLOWGUN),
    )
    host.execute(rng=ones())
    assert fired(host.came_to) == [True, False]
    assert (hero.ammunition("Needle"), ally.ammunition("Needle")) == (8, 2)
    assert listens.heard == [False, False]
    assert not fire.is_legal()


@pytest.mark.parametrize("kind", [Hosts, *OUTSIDE])
def test_an_ally_s_shot_leaves_the_host_s_action_its_own(kind: type[Hosts]) -> None:
    """The ally's first, then the hero's, then a second of the hero's."""
    world, hero, foe, _ = archer()
    ally, _ = ally_of(world, weapon=BLOWGUN, ammunition={"Needle": 3})
    needles = [shot(world, one, foe, BLOWGUN) for one in (ally, hero, hero)]
    results = kind(hero, *needles).execute(rng=ones())
    assert fired(results) == [True, True, False]
    assert (hero.ammunition("Needle"), ally.ammunition("Needle")) == (8, 2)


def test_an_ally_s_folded_attack_earns_nobody_a_light_attack() -> None:
    """The ally has a Bonus Action and a second Light weapon in hand."""
    world, hero, foe = duel()
    ally, listens = ally_of(world, weapon=SHORTSWORD, off_hand=DAGGER)
    ally.economy.turn_started(30)
    strike = shot(world, ally, foe, SHORTSWORD)
    assert fired(Hosts(hero, strike).execute(rng=ones())) == [True]
    assert listens.heard == [False, False]
    assert (ally.economy.light_attack, hero.economy.light_attack) == (None, None)
    assert light_offered(world, ally) == []
    assert (ally.economy.actions, ally.economy.attacks) == (1, 0)


def test_a_shot_in_a_fold_in_a_fold_is_the_action_s_one() -> None:
    world, hero, foe, fire = archer()
    inner = FreeHosts(hero, shot(world, hero, foe, BLOWGUN))
    after = shot(world, hero, foe, BLOWGUN)
    (first, second) = Hosts(hero, inner, after).execute(rng=ones())
    assert fired(first) == [True]
    assert second is None
    assert not fire.is_legal()
    assert hero.ammunition("Needle") == 8


@pytest.mark.parametrize("outer", OUTSIDE)
def test_an_attack_folded_outside_carries_that_to_what_it_folds(
    outer: type[Hosts],
) -> None:
    """The middle Command is one that would itself be of the Attack action."""
    world, hero, foe, listens = light_duel()
    middle = Hosts(hero, shot(world, hero, foe, SHORTSWORD))
    outer(hero, middle).execute(rng=ones())
    assert listens.heard == [False, False]
    assert light_offered(world, hero) == []


def test_a_light_attack_folded_into_the_attack_action_earns_no_other() -> None:
    """The Shortsword, then the Dagger's Light attack inside the second attack:
    the Shortsword may not follow as the Dagger's own Light attack."""
    world, hero, foe, listens = light_duel()
    do(shot(world, hero, foe, SHORTSWORD))
    earned = hero.economy.light_attack
    light = LightAttack(hero, foe, weapon=DAGGER, world=world)
    assert fired(Hosts(hero, light).execute(rng=ones())) == [True]
    assert listens.heard == [True] * 4
    assert hero.economy.light_attack == earned
    assert hero.economy.bonus_actions == 1
    assert "Shortsword" not in light_offered(world, hero)


def test_a_command_may_say_it_is_part_of_the_attack_action() -> None:
    world, hero, foe, listens = light_duel()
    do(shot(world, hero, foe, SHORTSWORD))
    do(Nick(hero, foe, weapon=DAGGER, world=world))
    assert listens.heard == [True] * 4
    assert (hero.economy.attacks, hero.economy.bonus_actions) == (1, 1)
    assert "Shortsword" not in light_offered(world, hero)


# --- Asked once, or asked each ------------------------------------------------


STEPS: Final[dict[str, Callable[[World, Creature, Creature], None]]] = {
    "trick": lambda w, h, f: do(Trick(h)),
    "breath": lambda w, h, f: do(Breath(h)),
    "volley": lambda w, h, f: do(Volley(h)),
    "fire": lambda w, h, f: do(shot(w, h, f, BLOWGUN)),
    "cast": lambda w, h, f: do(Cast(h)),
    "ponder": lambda w, h, f: do(Ponder(h)),
    "bonus": lambda w, h, f: do(CunningDash(h)),
    "surge": lambda w, h, f: h.economy.grant(ACTION, barred=NOT_MAGIC),
    "no attack": lambda w, h, f: h.economy.grant(ACTION, barred={ActionKind.ATTACK}),
    "action": lambda w, h, f: h.economy.grant(ACTION),
}


def _every_command(world: World, hero: Creature, foe: Creature) -> list[Action[Any]]:
    """Every Command the hero could be offered against `foe`, legal or not."""
    arms = list(dict.fromkeys((*hero.held, *hero.stowed)))
    light = [LightAttack(hero, foe, weapon=arm, world=world) for arm in arms]
    return [
        *(shot(world, hero, foe, arm) for arm in arms),
        *(one for one in light if one.is_legal()),
        *(kind(hero, foe, world=world) for kind in UNARMED),
        *(kind(hero) for kind in Bag.KINDS),
        *(PickUpWeapon(hero, weapon) for weapon, _ in hero.dropped),
        *(kind(hero) for kind in (Dodge, Disengage, Dash, StandUp)),
        Move(hero, foe, world=world),
    ]


UNARMED: Final = (UnarmedStrike, Grapple, ShoveDown, ShovePush)


def _named(commands: list[Any]) -> list[str]:
    def weapon(command: Any) -> str:
        held = command.weapon if isinstance(command, Attack) else None
        return "" if held is None or held == UNARMED_STRIKE else held.name

    return sorted(f"{command.ID} {weapon(command)}" for command in commands)


def _states() -> Iterator[tuple[str, ...]]:
    for length in range(4):
        yield from itertools.product(STEPS, repeat=length)


@pytest.mark.parametrize("attacks", [1, 2, 3])
@pytest.mark.parametrize("incapacitated", [False, True])
def test_what_is_offered_is_exactly_what_is_legal(
    attacks: int, incapacitated: bool
) -> None:
    """Every state three steps reach. A step that cannot be taken ends its
    sequence."""
    reached = 0
    for steps in _states():
        world, hero, foe, _ = archer(attacks=attacks)
        hero.attach(Bag(hero))
        try:
            for step in steps:
                STEPS[step](world, hero, foe)
        except ValueError:
            continue
        reached += 1
        if incapacitated:
            hero.effects.apply(Incapacitated(hero))
        commands = _every_command(world, hero, foe)
        expected = [command for command in commands if command.is_legal()]
        assert legal(hero, commands) == expected, steps
        # What is asked first must not answer for what is asked later.
        assert legal(hero, commands[::-1]) == expected[::-1], steps
        assert _named(offers(world, hero)) == _named(expected), steps
        unarmed = [one for one in expected if type(one) in UNARMED]
        assert _named(unarmed_options(world, hero, [foe])) == _named(unarmed), steps
        if incapacitated:
            assert expected == []
    assert reached > 100


@pytest.mark.parametrize(
    ("attacks", "barred", "paid"),
    [
        (1, None, (Trick, Cast)),
        (2, None, (Trick, Volley, Cast)),
        (1, MAGIC, (Trick,)),
        (2, MAGIC, (Trick, Volley)),
        (1, ActionKind.ATTACK, (Cast,)),
        (2, ActionKind.ATTACK, (Cast,)),
    ],
)
def test_two_attacks_and_a_barred_action_are_asked_apart(
    attacks: int, barred: ActionKind | None, paid: tuple[type[Action[Any]], ...]
) -> None:
    """One Action in hand, which may not be used for `barred`."""
    _, hero, _ = duel(attacks=attacks)
    if barred is not None:
        hero.economy.spend(ACTION)
        hero.economy.grant(ACTION, barred={barred})
    for order in itertools.permutations((Trick, Volley, Cast)):
        commands: list[Action[Any]] = [kind(hero) for kind in order]
        expected = [one for one in commands if type(one) in paid]
        assert legal(hero, commands) == expected
        assert [one for one in commands if one.is_legal()] == expected


@pytest.mark.parametrize("attacks", [1, 2, 3])
def test_what_is_legal_can_be_paid_for_and_what_is_not_cannot(attacks: int) -> None:
    """`is_legal()` and the ledger's own refusal, in every such state."""
    for steps in _states():
        world, hero, foe, _ = archer(attacks=attacks)
        try:
            for step in steps:
                STEPS[step](world, hero, foe)
        except ValueError:
            continue
        for kind in (Trick, Breath, Volley, Cast, Ponder):
            economy = hero.economy
            affordable = kind(hero).affordable()
            assert affordable is kind(hero).is_legal(), (steps, kind)
            if affordable:
                continue
            before = (economy.actions, economy.attacks)
            with pytest.raises(EconomyError):
                if kind.ATTACKS:
                    once = (kind.ID,) if kind.ONCE_PER_ATTACK_ACTION else ()
                    economy.attack(kind.ATTACKS, once=once)
                else:
                    economy.spend(ACTION, kind.KIND)
            assert (economy.actions, economy.attacks) == before, (steps, kind)
