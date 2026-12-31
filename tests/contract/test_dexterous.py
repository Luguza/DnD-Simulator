"""A creature that may use Dexterity for Strength with a Melee weapon or its
Unarmed Strike (`docs/decisions.md` § w4l).

The hero has Strength 12 (+1), Dexterity 18 (+4) and proficiency +2 unless a case
says otherwise.

XPHB "Monk" -> Dexterous Attacks; "Unarmed Strike".
"""

from dataclasses import replace
from types import MappingProxyType
from typing import Final

import pytest

from dndsim.actions.opportunity_attack import OpportunityShoveDown
from dndsim.actions.unarmed import (
    EscapeGrapple,
    Grapple,
    ShoveDown,
    UnarmedStrike,
    grips,
    unarmed_dc,
)
from dndsim.conditions.grappled import Grappled
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, StatBlock, Weapon
from dndsim.engine.attack import attack_ability, resolve_attack
from dndsim.engine.world import World
from dndsim.features.feats.unarmed_damage import strike_with
from dndsim.hooks.contexts import DamageRollContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, SaveOutcome
from weapon_fixtures import DART, LONGBOW, LONGSWORD, QUARTERSTAFF

HP: Final = 40
QUICK: Final = MappingProxyType(
    {**dict.fromkeys(Ability, 10), Ability.STRENGTH: 12, Ability.DEXTERITY: 18}
)
STRONG: Final = MappingProxyType(
    {**dict.fromkeys(Ability, 10), Ability.STRENGTH: 18, Ability.DEXTERITY: 12}
)


def monkish(weapon: Weapon) -> bool:
    return not weapon.martial


def one(
    name: str = "hero",
    cell: int = 0,
    *,
    scores: MappingProxyType[Ability, int] = QUICK,
    dexterous: bool = True,
) -> Creature:
    creature = Creature(
        name=name, stats=StatBlock(abilities=scores, max_hp=HP), position=Cell(cell, 0)
    )
    if dexterous:
        creature.dexterous_with = monkish
    return creature


def duel(hero: Creature) -> tuple[World, Creature]:
    world = World()
    foe = one("foe", 1, scores=MappingProxyType(dict.fromkeys(Ability, 10)))
    foe.dexterous_with = None
    for each, side in ((hero, "ours"), (foe, "theirs")):
        world.seat(each, side)
        each.economy.turn_started(30)
    return world, foe


@pytest.mark.parametrize(
    ("weapon", "quick", "strong"),
    [
        (UNARMED_STRIKE, Ability.DEXTERITY, Ability.STRENGTH),
        (QUARTERSTAFF, Ability.DEXTERITY, Ability.STRENGTH),
        # Not one it says yes to.
        (LONGSWORD, Ability.STRENGTH, Ability.STRENGTH),
        # A Ranged weapon was Dexterity's already, but for a Finesse one.
        (replace(LONGBOW, martial=False), Ability.DEXTERITY, Ability.DEXTERITY),
        (DART, Ability.DEXTERITY, Ability.STRENGTH),
    ],
    ids=str,
)
def test_the_better_of_the_two_with_the_weapons_it_says(
    weapon: Weapon, quick: Ability, strong: Ability
) -> None:
    assert attack_ability(one(), weapon) is quick
    assert attack_ability(one(scores=STRONG), weapon) is strong


def test_a_tie_and_a_creature_that_says_nothing_are_strength_s() -> None:
    level = MappingProxyType(dict.fromkeys(Ability, 14))
    assert attack_ability(one(scores=level), UNARMED_STRIKE) is Ability.STRENGTH
    assert attack_ability(one(dexterous=False), UNARMED_STRIKE) is Ability.STRENGTH


def test_it_is_asked_at_each_attack() -> None:
    """As it is for a Monk, which may take up another weapon in between."""
    hero = one()
    hero.dexterous_with = lambda _: hero.weapon is None
    assert attack_ability(hero, UNARMED_STRIKE) is Ability.DEXTERITY
    hero.weapon = LONGSWORD
    assert attack_ability(hero, UNARMED_STRIKE) is Ability.STRENGTH


def test_an_unarmed_strike_rolls_and_deals_with_dexterity() -> None:
    """A natural 4: 4 + 4 + 2 = 10 hits AC 10, where + 1 + 2 = 7 would not. It
    deals 1 + 4 = 5."""
    hero = one()
    world, foe = duel(hero)
    UnarmedStrike(hero, foe, world=world).execute(rng=ScriptedRng([4]))
    assert foe.hp == HP - 5


@pytest.mark.parametrize(("dexterous", "dc"), [(True, 14), (False, 11)])
def test_the_dc_of_a_grapple_and_of_escaping_it(dexterous: bool, dc: int) -> None:
    """8 + 2 + 4 = 14, or 8 + 2 + 1 = 11; the foe saves with +0."""
    hero = one(dexterous=dexterous)
    world, foe = duel(hero)
    assert unarmed_dc(hero) == dc
    grapple = Grapple(hero, foe, world=world)
    assert grapple.execute(rng=ScriptedRng([dc - 1])) is SaveOutcome.FAILURE
    (grip,) = grips(hero)
    assert grip.escape_dc == dc


@pytest.mark.parametrize(
    ("natural", "outcome"), [(13, SaveOutcome.FAILURE), (14, SaveOutcome.SUCCESS)]
)
def test_a_shove_s_dc_on_a_turn_and_as_an_opportunity_attack(
    natural: int, outcome: SaveOutcome
) -> None:
    """8 + 2 + 4 = 14."""
    for option in (ShoveDown, OpportunityShoveDown):
        hero = one()
        world, foe = duel(hero)
        shove = option(hero, foe, world=world)
        assert shove.execute(rng=ScriptedRng([natural])) is outcome


@pytest.mark.parametrize(("natural", "escaped"), [(13, False), (14, True)])
def test_escaping_a_grapple_nobody_s_hand_holds(natural: int, escaped: bool) -> None:
    """A Grappled condition from elsewhere: the grappler's own DC, 14."""
    hero = one()
    world, foe = duel(hero)
    foe.effects.apply(Grappled(foe, caster=hero))
    escape = EscapeGrapple(foe, hero, log=world.log)
    assert escape.execute(rng=ScriptedRng([natural])) is escaped


class _Brawls(HookSource):
    ID = "test.brawls"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.creature = owner

    @hook("on_damage_roll")
    def brawl(self, ctx: DamageRollContext) -> R:
        done = strike_with(self.creature, ctx, Dice(1, 4))
        return R.APPLIED if done else R.SKIPPED


def test_dice_in_place_of_a_strike_s_damage_keep_its_dexterity() -> None:
    """XPHB "Tavern Brawler": 1d4 (3) plus the modifier, +4 for a Monk: 7."""
    hero = one()
    _, foe = duel(hero)
    hero.attach(_Brawls(hero))
    resolve_attack(hero, foe, rng=ScriptedRng([15, 3]), weapon=UNARMED_STRIKE)
    assert foe.hp == HP - 7
