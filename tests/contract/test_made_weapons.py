"""A weapon a creature makes for one attack, which it neither holds nor carries
(`docs/decisions.md` § w4l).

Every creature has Strength 10 (+0), Dexterity 16 (+3), proficiency +2 and no
armour, so AC 13: a natural 15 hits, 15 + 3 + 2 = 20. The Psychic Blade is
Finesse and deals 1d6 + 3.

XPHB "Rogue" -> Soulknife, Psychic Blades; "Actions" -> Attack (Equipping and
Unequipping Weapons); "Grappling", One Grapple per Hand.
"""

from collections.abc import Sequence
from dataclasses import replace
from types import MappingProxyType
from typing import Any, ClassVar, Final

import pytest

from dndsim.actions.attack import Attack, LightAttack
from dndsim.actions.base import Action
from dndsim.actions.opportunity_attack import OpportunityAttack, OpportunityAttacks
from dndsim.actions.unarmed import Grapple
from dndsim.apl.apl import Apl
from dndsim.conditions.charmed import Charmed
from dndsim.conditions.unconscious import Unconscious
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, StatBlock, Weapon
from dndsim.engine.attack import PREVENTED
from dndsim.engine.triggers import walk_provoking
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.hooks.contexts import AttackResolvedContext, HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, ActionCost
from interaction_fixtures import Policy
from weapon_fixtures import (
    DAGGER,
    GREATSWORD,
    HAND_CROSSBOW,
    LONGBOW,
    PSYCHIC_BLADE,
    SHORTSWORD,
)

SCORES: Final = MappingProxyType({**dict.fromkeys(Ability, 10), Ability.DEXTERITY: 16})
HP: Final = 40


def one(name: str = "hero", cell: int = 0, **kit: Any) -> Creature:
    return Creature(
        name=name,
        stats=StatBlock(abilities=SCORES, max_hp=HP),
        position=Cell(cell, 0),
        **kit,
    )


def duel(*, cell: int = 1, **kit: Any) -> tuple[World, Creature, Creature]:
    """A hero that makes Psychic Blades, its turn started, and a foe."""
    hero, foe = one(makes=(PSYCHIC_BLADE,), **kit), one("foe", cell)
    world = World()
    world.seat(hero, "ours")
    world.seat(foe, "theirs")
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe


def blades(offered: Sequence[Action[Any]]) -> list[Action[Any]]:
    return [
        offer
        for offer in offered
        if isinstance(offer, Attack) and offer.weapon == PSYCHIC_BLADE
    ]


def nothing_left(hero: Creature) -> bool:
    return not (hero.held or hero.stowed or hero.dropped)


# --- the Attack action ----------------------------------------------------------


@pytest.mark.parametrize("cell", [1, 12], ids=["swung", "thrown 60 feet"])
def test_a_blade_is_made_for_the_attack_and_gone_after_it(cell: int) -> None:
    """1d6 (4) + 3 = 7."""
    world, hero, foe = duel(cell=cell)
    (attack,) = blades(offers(world, hero))
    rng = ScriptedRng([15, 4])
    attack.execute(rng=rng)
    assert foe.hp == HP - 7
    assert rng.exhausted
    assert nothing_left(hero)


def test_a_miss_ends_it_too_and_the_next_attack_makes_another() -> None:
    world, hero, _ = duel()
    hero.economy.allow_attacks(2)
    for _ in range(2):
        (attack,) = blades(offers(world, hero))
        attack.execute(rng=ScriptedRng([2]))
        assert nothing_left(hero)
    assert blades(offers(world, hero)) == []


class _Watches(HookSource):
    """Keeps what its owner holds as it hits and once the attack is resolved."""

    ID = "test.watches"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.creature = owner
        self.saw: list[tuple[Weapon, ...]] = []

    @hook("on_hit")
    def hit(self, ctx: HitContext) -> R:
        self.saw.append(self.creature.held)
        return R.APPLIED

    @hook("on_attack_resolved")
    def resolved(self, ctx: AttackResolvedContext) -> R:
        self.saw.append(self.creature.held)
        return R.APPLIED


def test_it_is_in_the_free_hand_while_the_attack_is_made() -> None:
    world, hero, foe = duel(weapon=SHORTSWORD)
    watches = _Watches(hero)
    hero.attach(watches)
    attack = Attack(hero, foe, weapon=PSYCHIC_BLADE, world=world)
    attack.execute(rng=ScriptedRng([15, 4]))
    assert watches.saw == [(SHORTSWORD, PSYCHIC_BLADE)] * 2
    assert hero.held == (SHORTSWORD,)


def test_a_creature_that_makes_none_cannot_attack_with_one() -> None:
    world, hero, foe = duel()
    hero.makes = ()
    assert not Attack(hero, foe, weapon=PSYCHIC_BLADE, world=world).is_legal()
    assert blades(offers(world, hero)) == []
    with pytest.raises(ValueError, match="cannot make a Psychic Blade"):
        hero.make(PSYCHIC_BLADE)


def test_a_vetoed_attack_leaves_the_hands_as_they_were() -> None:
    """Charmed: it cannot attack the charmer."""
    world, hero, foe = duel(weapon=SHORTSWORD, off_hand=DAGGER)
    hero.effects.apply(Charmed(hero, caster=foe))
    attack = Attack(hero, foe, weapon=PSYCHIC_BLADE, world=world)
    assert attack.execute(rng=ScriptedRng([])) is PREVENTED
    assert (hero.weapon, hero.off_hand) == (SHORTSWORD, DAGGER)
    assert not hero.stowed
    assert not hero.dropped


class _Faints(HookSource):
    ID = "test.faints"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.creature = owner

    @hook("on_hit")
    def faint(self, ctx: HitContext) -> R:
        ctx.apply_effect(self.owner, Unconscious(self.creature))
        return R.APPLIED


def test_one_dropped_while_the_attack_is_made_lies_nowhere() -> None:
    world, hero, foe = duel(weapon=SHORTSWORD)
    hero.attach(_Faints(hero))
    attack = Attack(hero, foe, weapon=PSYCHIC_BLADE, world=world)
    attack.execute(rng=ScriptedRng([15, 4]))
    assert hero.held == ()
    assert hero.dropped == ((SHORTSWORD, Cell(0, 0)),)


# --- a free hand ------------------------------------------------------------------


@pytest.mark.parametrize(
    "kit",
    [
        {"weapon": GREATSWORD},
        {"weapon": SHORTSWORD, "off_hand": DAGGER},
        {"weapon": SHORTSWORD, "shield": True},
    ],
    ids=["two hands", "two weapons", "a Shield"],
)
def test_an_attack_of_the_action_may_unequip_a_weapon_for_it(
    kit: dict[str, Any],
) -> None:
    """One unequip an attack, which this one is made with."""
    world, hero, foe = duel(**kit)
    held = len(hero.held)
    attack = Attack(hero, foe, weapon=PSYCHIC_BLADE, world=world)
    attack.execute(rng=ScriptedRng([2]))
    assert len(hero.held) == held - 1
    assert sum(hero.stowed.values()) == 1
    assert hero.economy.swaps == 0


def test_a_hand_that_holds_a_creature_is_not_free() -> None:
    world, hero, foe = duel(shield=True)
    grapple = Grapple(hero, foe, world=world)
    hero.economy.allow_attacks(2)
    # The foe's better save is Dexterity's, 1 + 3, against 8 + 2 + 0 = 10.
    grapple.execute(rng=ScriptedRng([1]))
    assert hero.free_hands == 0
    assert blades(offers(world, hero)) == []


# --- as a Bonus Action ------------------------------------------------------------


class _Second(Attack):
    """A feature's own attack with a second blade, of another die."""

    __slots__ = ()

    ID: ClassVar[str] = "test.second_blade"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION


def test_a_command_of_a_feature_s_own_makes_one_with_another_die() -> None:
    """1d6 (4) + 3 = 7, then 1d4 (2) + 3 = 5."""
    world, hero, foe = duel()
    small = replace(PSYCHIC_BLADE, damage=Dice(1, 4))
    rng = ScriptedRng([15, 4, 15, 2])
    Attack(hero, foe, weapon=PSYCHIC_BLADE, world=world).execute(rng=rng)
    second = _Second(hero, foe, weapon=small, world=world)
    second.execute(rng=rng)
    assert foe.hp == HP - 7 - 5
    assert (hero.economy.actions, hero.economy.bonus_actions) == (0, 0)
    assert nothing_left(hero)


def test_a_blade_is_no_light_weapon_s_second() -> None:
    """The Shortsword earns the Light property's extra attack, which takes a
    Light weapon; an attack with a blade before it earns none."""
    world, hero, foe = duel(weapon=SHORTSWORD)
    hero.economy.allow_attacks(2)
    Attack(hero, foe, weapon=PSYCHIC_BLADE, world=world).execute(rng=ScriptedRng([2]))
    assert hero.economy.light_attack is None
    Attack(hero, foe, weapon=SHORTSWORD, world=world).execute(rng=ScriptedRng([2]))
    assert not LightAttack(hero, foe, weapon=PSYCHIC_BLADE, world=world).is_legal()


# --- as an Opportunity Attack -------------------------------------------------------


@pytest.mark.parametrize(
    ("kit", "weapon"),
    [
        ({}, PSYCHIC_BLADE),
        ({"weapon": HAND_CROSSBOW}, PSYCHIC_BLADE),
        ({"weapon": SHORTSWORD}, SHORTSWORD),
        ({"weapon": LONGBOW}, UNARMED_STRIKE),
        ({"weapon": HAND_CROSSBOW, "shield": True}, UNARMED_STRIKE),
    ],
    ids=["bare hands", "one hand free", "a weapon held", "both full", "a Shield"],
)
def test_which_weapon_an_opportunity_attack_is_made_with(
    kit: dict[str, Any], weapon: Weapon
) -> None:
    world, hero, foe = duel(**kit)
    attack = OpportunityAttack(hero, foe, world=world)
    assert attack.weapon == weapon
    assert attack.is_legal()


def test_a_creature_that_walks_away_is_struck_with_a_blade() -> None:
    """1d6 (4) + 3 = 7, on the Reaction."""
    world, hero, foe = duel()
    hero.dispatcher.bind(gate=Policy())
    hero.attach(OpportunityAttacks(hero, world=world, rng=ScriptedRng([15, 4])))
    foe.economy.turn_started(foe.speed_ft)
    walk_provoking(foe, (Cell(2, 0),), world)
    assert foe.hp == HP - 7
    assert hero.economy.reactions == 0
    assert nothing_left(hero)


# --- the policy ---------------------------------------------------------------------


def test_a_policy_names_it_as_it_names_any_weapon() -> None:
    world, hero, foe = duel(weapon=SHORTSWORD)
    for entry, weapon in (
        ("- {action: attack, with: {weapon: Psychic Blade}}", PSYCHIC_BLADE),
        ("- {action: attack}", SHORTSWORD),
    ):
        apl = Apl.from_yaml(entry).bind(hero, world)
        chosen = apl.choose(hero, offers(world, hero))
        assert isinstance(chosen, Attack)
        assert (chosen.weapon, chosen.target) == (weapon, foe)
