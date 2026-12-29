"""The weapon each attack of the Attack action equips or unequips, and the
turn's object interaction beside it (`docs/decisions.md` § w3v; debt #101 in
`ROADMAP.md`).

One equip or unequip an attack, before or after it, and one interaction a turn
that stows a weapon and draws none. The hero has Strength 16; the goblin
stands 5 feet east. Every attack here rolls 1s and misses.

Sources: XPHB Rules Glossary "Attack" (Equipping and Unequipping Weapons);
"Combat" -> Your Turn (Interacting with Things); "Equipment" -> Weapon
Properties (Ammunition, Light, Loading, Thrown).
"""

from collections.abc import Callable, Sequence
from types import MappingProxyType
from typing import Any, ClassVar, Final

import pytest

from dndsim.actions.attack import Attack, LightAttack
from dndsim.actions.base import Action
from dndsim.actions.dodge import Dodge
from dndsim.actions.opportunity_attack import OpportunityAttack
from dndsim.actions.unarmed import Grapple, ShoveDown, ShovePush, UnarmedStrike
from dndsim.conditions.charmed import Charmed
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import InitiativeKey, Reset
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import StatBlock, Weapon
from dndsim.engine.attack import PREVENTED
from dndsim.engine.follow_ups import FollowUpAttack
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.hooks.contexts import AttackResolvedContext, MakeAttack
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, ActionCost
from weapon_fixtures import (
    BLOWGUN,
    DAGGER,
    GREATSWORD,
    HAND_CROSSBOW,
    HANDAXE,
    LONGSWORD,
    MAUL,
    RAPIER,
    SHORTSWORD,
)

SCORES: Final = MappingProxyType(
    {**dict.fromkeys(Ability, 10), Ability.STRENGTH: 16}  # +3
)


def creature(name: str, x: int, initiative: int, **kit: Any) -> Creature:
    return Creature(
        name=name,
        stats=StatBlock(abilities=SCORES, max_hp=60, level=5),
        position=Cell(x, 0),
        initiative=InitiativeKey(
            initiative=initiative, dexterity=10, player_character=False, tiebreak=0.0
        ),
        **kit,
    )


class Duel:
    """The hero, its turn started with `attacks` in its Attack action, and the
    goblin `x` squares east."""

    def __init__(self, attacks: int = 2, *, x: int = 1, **kit: Any) -> None:
        self.hero = creature("hero", 0, 20, **kit)
        self.goblin = creature("goblin", x, 10)
        self.world = World()
        self.world.seat(self.hero, "heroes")
        self.world.seat(self.goblin, "monsters")
        self.hero.economy.allow_attacks(attacks)
        self.start()

    def start(self) -> None:
        self.hero.economy.turn_started(30)

    def attack(self, weapon: Weapon, kind: type[Attack] = Attack) -> Attack:
        return kind(self.hero, self.goblin, weapon=weapon, world=self.world)

    def can(self, weapon: Weapon, kind: type[Attack] = Attack) -> bool:
        return self.attack(weapon, kind).is_legal()

    def swing(self, weapon: Weapon, kind: type[Attack] = Attack) -> Any:
        return self.attack(weapon, kind).execute(rng=ScriptedRng([1, 1]))

    def interacts(self) -> bool:
        return self.hero.economy.can_interact()


def two_handed(attacks: int, *carried: Weapon) -> Duel:
    """A hero with a Greatsword in both hands and `carried` stowed."""
    return Duel(attacks, weapon=GREATSWORD, carried=dict.fromkeys(carried, 1))


# --- One weapon an attack -----------------------------------------------------


def test_the_second_attack_swaps_weapons_for_no_interaction() -> None:
    """The first attack's equip stows the Greatsword, the second's draws the
    Maul."""
    duel = two_handed(2, MAUL)
    duel.swing(GREATSWORD)
    duel.swing(MAUL)
    assert duel.hero.held == (MAUL,)
    assert dict(duel.hero.stowed) == {GREATSWORD: 1}
    assert duel.interacts()


def test_the_first_attack_swaps_with_the_interaction_and_the_second_cannot() -> None:
    """Two to do and one equip, so the interaction stows; then one equip for
    two to do."""
    duel = two_handed(2, MAUL)
    duel.swing(MAUL)
    assert not duel.interacts()
    assert not duel.can(GREATSWORD)
    assert duel.can(MAUL)


def test_equips_left_by_two_attacks_do_for_the_third() -> None:
    """Swapped with the interaction, then a swing that leaves its equip."""
    duel = two_handed(3, MAUL)
    duel.swing(MAUL)
    duel.swing(MAUL)
    duel.swing(GREATSWORD)
    assert duel.hero.held == (GREATSWORD,)


def test_a_third_swap_takes_the_interaction_and_a_fourth_is_refused() -> None:
    """Swing; swap for two equips; swap for one and the interaction. A second
    Attack action's first attack has one equip and no interaction."""
    duel = two_handed(3, MAUL, LONGSWORD)
    duel.hero.economy.grant(ActionCost.ACTION)
    duel.swing(GREATSWORD)
    duel.swing(MAUL)
    assert duel.interacts()
    duel.swing(LONGSWORD)
    assert not duel.interacts()
    assert duel.hero.held == (LONGSWORD,)
    assert dict(duel.hero.stowed) == {GREATSWORD: 1, MAUL: 1}
    assert not duel.can(GREATSWORD)


@pytest.mark.parametrize(
    ("before", "legal", "interaction_left"),
    [(0, False, True), (1, True, False), (2, True, True)],
)
def test_two_weapons_stowed_for_one_drawn_are_three_to_do(
    before: int, legal: bool, interaction_left: bool
) -> None:
    """`before` attacks left an equip each, and this one brings its own."""
    duel = Duel(3, weapon=SHORTSWORD, off_hand=DAGGER, carried={GREATSWORD: 1})
    for _ in range(before):
        duel.swing(SHORTSWORD)
    assert duel.can(GREATSWORD) is legal
    if legal:
        duel.swing(GREATSWORD)
        assert duel.hero.held == (GREATSWORD,)
        assert dict(duel.hero.stowed) == {SHORTSWORD: 1, DAGGER: 1}
    assert duel.interacts() is interaction_left


def test_the_interaction_draws_nothing() -> None:
    """A hand free, the attack's equip spent on the Shortsword and the
    interaction in hand: no Dagger for the Light attack."""
    duel = Duel(1, carried={SHORTSWORD: 1, DAGGER: 1})
    duel.swing(SHORTSWORD)
    assert duel.interacts()
    assert not duel.can(DAGGER, LightAttack)


def test_a_thrown_weapon_is_drawn_by_its_throw() -> None:
    """15 feet off: the attack's one equip stows the Greatsword."""
    duel = Duel(1, x=3, weapon=GREATSWORD, carried={HANDAXE: 1})
    duel.swing(HANDAXE)
    assert duel.hero.held == ()
    assert dict(duel.hero.stowed) == {GREATSWORD: 1}
    assert duel.interacts()


# --- An attack that is not made -----------------------------------------------


def test_a_vetoed_swap_puts_the_hands_back_and_spends_nothing() -> None:
    duel = Duel(3, weapon=SHORTSWORD, off_hand=DAGGER, carried={GREATSWORD: 1})
    duel.swing(SHORTSWORD)
    charm = Charmed(duel.hero, caster=duel.goblin)
    duel.hero.effects.apply(charm)
    assert duel.swing(GREATSWORD) is PREVENTED
    assert (duel.hero.weapon, duel.hero.off_hand) == (SHORTSWORD, DAGGER)
    assert dict(duel.hero.stowed) == {GREATSWORD: 1}
    assert duel.interacts()
    duel.hero.effects.remove(charm)
    # The first attack's equip, this one's and the interaction: none was added.
    duel.swing(GREATSWORD)
    assert not duel.interacts()


def test_a_vetoed_unarmed_strike_leaves_no_equip() -> None:
    duel = two_handed(2, MAUL)
    charm = Charmed(duel.hero, caster=duel.goblin)
    duel.hero.effects.apply(charm)
    strike = UnarmedStrike(duel.hero, duel.goblin, world=duel.world)
    assert strike.execute(rng=ScriptedRng([])) is PREVENTED
    duel.hero.effects.remove(charm)
    duel.swing(MAUL)
    assert not duel.interacts()


# --- Which attacks bring one --------------------------------------------------


@pytest.mark.parametrize("option", [UnarmedStrike, Grapple, ShoveDown, ShovePush])
def test_an_unarmed_strike_of_the_attack_action_leaves_its_equip(option: Any) -> None:
    """The Longsword leaves a hand free to Grapple, and the goblin saves."""
    duel = Duel(weapon=LONGSWORD, carried={MAUL: 1})
    face = 1 if option is UnarmedStrike else 20
    option(duel.hero, duel.goblin, world=duel.world).execute(rng=ScriptedRng([face]))
    duel.swing(MAUL)
    assert duel.hero.held == (MAUL,)
    assert duel.interacts()


class BonusAttack(Attack):
    ID: ClassVar[str] = "test.swap_bonus_attack"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION


class BonusDodge(Dodge):
    ID: ClassVar[str] = "test.swap_bonus_dodge"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION


def _opportunity(duel: Duel) -> None:
    OpportunityAttack(duel.hero, duel.goblin, world=duel.world).execute(
        rng=ScriptedRng([1])
    )


def _follow_up(duel: Duel) -> None:
    duel.swing(GREATSWORD, FollowUpAttack)


def _bonus(duel: Duel) -> None:
    duel.swing(GREATSWORD, BonusAttack)


def _folded(duel: Duel) -> None:
    host = BonusDodge(duel.hero)
    assert host.fold(duel.attack(GREATSWORD), rng=ScriptedRng([1])) is not None


@pytest.mark.parametrize("other", [_opportunity, _follow_up, _bonus, _folded])
def test_an_attack_outside_the_attack_action_brings_none(
    other: Callable[[Duel], None],
) -> None:
    """The swap after it still needs the interaction."""
    duel = two_handed(1, MAUL)
    other(duel)
    duel.swing(MAUL)
    assert not duel.interacts()


@pytest.mark.parametrize("kind", [BonusAttack, FollowUpAttack])
def test_an_attack_outside_the_attack_action_draws_nothing_by_itself(
    kind: type[Attack],
) -> None:
    duel = Duel(weapon=SHORTSWORD, carried={LONGSWORD: 1})
    assert not duel.can(LONGSWORD, kind)


def test_a_folded_attack_draws_nothing_by_itself() -> None:
    duel = Duel(weapon=SHORTSWORD, carried={LONGSWORD: 1})
    host = BonusDodge(duel.hero)
    assert host.fold(duel.attack(LONGSWORD), rng=ScriptedRng([1])) is None
    assert duel.hero.held == (SHORTSWORD,)


# --- The Light property -------------------------------------------------------


def test_the_light_attack_draws_with_the_equip_an_attack_left() -> None:
    duel = Duel(1, weapon=SHORTSWORD, carried={DAGGER: 1})
    duel.swing(SHORTSWORD)
    duel.swing(DAGGER, LightAttack)
    assert duel.hero.held == (SHORTSWORD, DAGGER)
    assert duel.interacts()


def test_the_interaction_stows_so_that_the_light_attack_can_draw() -> None:
    """Greatsword; Shortsword; Dagger. Two equips draw the last two and the
    interaction stows the first."""
    duel = two_handed(2, SHORTSWORD, DAGGER)
    duel.swing(GREATSWORD)
    duel.swing(SHORTSWORD)
    assert duel.can(DAGGER, LightAttack)


def test_the_light_weapon_stowed_with_another_is_still_the_one_used() -> None:
    """XPHB "Light": "a different Light weapon". Five attacks: both weapons away
    for the Greatsword on three equips, two more to bring one back."""
    duel = Duel(5, weapon=SHORTSWORD, off_hand=DAGGER, carried={GREATSWORD: 1})
    for weapon in (SHORTSWORD, SHORTSWORD, GREATSWORD, GREATSWORD, GREATSWORD):
        duel.swing(weapon)
    assert not duel.can(SHORTSWORD, LightAttack)
    assert duel.can(DAGGER, LightAttack)


# --- A hand to load with ------------------------------------------------------


@pytest.mark.parametrize(
    ("weapon", "ammunition"), [(HAND_CROSSBOW, "Bolt"), (BLOWGUN, "Needle")]
)
def test_a_one_handed_weapon_that_loads_stows_the_other(
    weapon: Weapon, ammunition: str
) -> None:
    duel = Duel(1, weapon=weapon, off_hand=DAGGER, ammunition={ammunition: 5})
    duel.swing(weapon)
    assert duel.hero.held == (weapon,)
    assert dict(duel.hero.stowed) == {DAGGER: 1}
    assert duel.hero.ammunition(ammunition) == 4
    assert duel.interacts()


def test_a_shield_is_not_stowed_to_load() -> None:
    duel = Duel(1, weapon=HAND_CROSSBOW, shield=True, ammunition={"Bolt": 5})
    assert not duel.can(HAND_CROSSBOW)


# --- The end of the turn ------------------------------------------------------


def test_nothing_carries_over_to_the_next_turn() -> None:
    duel = two_handed(2, MAUL)
    duel.swing(GREATSWORD)
    duel.start()
    duel.swing(MAUL)
    assert not duel.interacts()


class ReactionAttack(Attack):
    ID: ClassVar[str] = "test.swap_reaction_attack"
    COST: ClassVar[ActionCost | None] = ActionCost.REACTION


class Swings:
    """A `Policy`: the hero's first attack on offer, then nothing; the goblin's
    turn only asks `then`."""

    def __init__(self, then: Callable[[], None]) -> None:
        self.then = then
        self.swung = False

    def choose(
        self, actor: Creature, offers: Sequence[Action[Any]]
    ) -> Action[Any] | None:
        if actor.name != "hero":
            self.then()
        elif not self.swung:
            self.swung = True
            return next(offer for offer in offers if type(offer) is Attack)
        return None


def test_an_equip_left_over_is_gone_when_the_turn_is() -> None:
    """The equip is "before or after the attack", so none is in hand for a
    Reaction on the goblin's turn."""
    duel = Duel(1, weapon=SHORTSWORD, carried={LONGSWORD: 1})
    drew: list[bool] = []
    policy = Swings(lambda: drew.append(duel.can(LONGSWORD, ReactionAttack)))
    for one in (duel.hero, duel.goblin):
        take_turn(duel.world, one, 1, policy=policy, rng=ScriptedRng([1]))
    assert policy.swung
    assert drew == [False]


def test_the_interaction_gives_no_swap_back_once_the_turn_is_over() -> None:
    """The second attack stowed the Greatsword with a swap; moving that onto the
    interaction would leave one to draw the Dagger with, on this turn alone."""
    duel = Duel(2, weapon=GREATSWORD, carried={SHORTSWORD: 1, DAGGER: 1})
    duel.swing(GREATSWORD)
    duel.swing(SHORTSWORD)
    assert duel.can(DAGGER, LightAttack)
    duel.hero.economy.turn_ended()
    assert not duel.can(DAGGER, ReactionAttack)


def test_the_light_weapon_that_attacked_is_remembered_past_a_second_swap() -> None:
    """A Shield leaves one hand: the Dagger is stowed for the Longsword, and
    that for the Rapier. The Dagger is still not "a different Light weapon"."""
    duel = Duel(5, weapon=DAGGER, shield=True, carried={LONGSWORD: 1, RAPIER: 1})
    for weapon in (DAGGER, DAGGER, DAGGER, LONGSWORD, RAPIER):
        duel.swing(weapon)
    assert not duel.can(DAGGER, LightAttack)


def test_a_light_weapon_drawn_where_the_first_was_is_another() -> None:
    """The Dagger attacked and is stowed; the Shortsword a follow-up drew into
    the hand it left may make the extra attack, and the Dagger may not."""
    duel = Duel(2, weapon=DAGGER, shield=True, carried={SHORTSWORD: 1})
    duel.swing(DAGGER)
    duel.swing(SHORTSWORD, FollowUpAttack)
    assert duel.hero.held == (SHORTSWORD,)
    assert duel.can(SHORTSWORD, LightAttack)
    assert not duel.can(DAGGER, LightAttack)


def test_an_interaction_left_over_is_gone_when_the_turn_is() -> None:
    """One interaction, "during either your move or action": none is left to
    stow the Shortsword with and load the Hand Crossbow on another's turn."""
    duel = Duel(1, weapon=HAND_CROSSBOW, off_hand=SHORTSWORD, ammunition={"Bolt": 20})
    assert duel.can(HAND_CROSSBOW, FollowUpAttack)
    duel.hero.economy.turn_ended()
    assert not duel.can(HAND_CROSSBOW, FollowUpAttack)


class FollowsWithADagger(HookSource):
    """Asks once for an attack with the Dagger after its owner's first."""

    ID = "test.follows_with_a_dagger"

    @hook("on_attack_resolved", once_per=Reset.TURN)
    def follow(self, ctx: AttackResolvedContext) -> R:
        ctx.follow_up(MakeAttack(ctx.attacker, ctx.defender, DAGGER))
        return R.APPLIED


def test_what_follows_an_unarmed_strike_may_use_the_swap_it_left() -> None:
    world = World(rng=ScriptedRng([1]))
    hero = creature("hero", 0, 20, carried={DAGGER: 1})
    goblin = creature("goblin", 1, 10)
    world.seat(hero, "heroes")
    world.seat(goblin, "monsters")
    hero.attach(FollowsWithADagger(hero))
    hero.economy.turn_started(30)
    UnarmedStrike(hero, goblin, world=world).execute(rng=ScriptedRng([1]))
    assert hero.held == (DAGGER,)
    assert hero.economy.swaps == 0
