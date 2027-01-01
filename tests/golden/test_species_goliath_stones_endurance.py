"""Stone's Endurance (XPHB 192): "When you take damage, you can take a Reaction to roll
1d12. Add your Constitution modifier to the number rolled and reduce the damage by that
total", as often as the Proficiency Bonus between Long Rests.

The Goliath is level 5 with 60 hit points, AC 15 and Constitution 16, +3, unless told
otherwise, and has three uses. The foe swings a greatsword at +7 for 2d6 + 4. What the
Goliath rolls is on the world's script.
"""

from collections.abc import Mapping
from types import MappingProxyType

import pytest
from gate_fixtures import arm
from mastery_fixtures import seated

from dndsim.apl.apl import Entry
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.damage import resolve_damage
from dndsim.features.perturbation import Perturbation, Reduced
from dndsim.features.species.goliath.giant_ancestry import GiantAncestry
from dndsim.features.species.goliath.stones_endurance import StonesEndurance
from dndsim.hooks.contexts import Amount
from dndsim.rules.enums import Ability, ActionCost, DamageType
from golden_harness import Strike
from interaction_fixtures import Immune, Resists, fighter
from monk_fixtures import HERO, one

NONE: Mapping[str, str] = MappingProxyType({})


def fight(
    *rolls: int,
    constitution: int = 16,
    chosen: Mapping[str, str] = NONE,
    declines: bool = False,
) -> tuple[Creature, Creature, ScriptedRng]:
    scores = {Ability.CONSTITUTION: constitution}
    hero, foe = one("Hero", cell=Cell(1, 0), seat=HERO, scores=scores), fighter()
    rng = ScriptedRng(rolls)
    world = seated([hero], [foe], rng)
    entry = Entry(StonesEndurance.ID, with_=tuple(chosen.items()))
    arm(hero, world, [] if declines else [entry], GiantAncestry, StonesEndurance)
    return hero, foe, rng


def uses(hero: Creature) -> int:
    return hero.resources[GiantAncestry.ID].current


def test_a_hit_is_reduced_for_a_reaction_and_a_use(strike: Strike) -> None:
    hero, foe, _ = fight(2)
    # 3 + 4 + 4 = 11, less 2 + 3.
    assert strike(foe, hero, [10, 3, 4]).damage_dealt == 6
    assert (hero.hp, uses(hero)) == (54, 2)
    assert not hero.economy.can_spend(ActionCost.REACTION)
    # No Reaction left: 11 whole.
    assert strike(foe, hero, [10, 3, 4]).damage_dealt == 11


def test_no_more_than_the_damage(strike: Strike) -> None:
    hero, foe, _ = fight(12)
    # 12 + 3 = 15 off 1 + 1 + 4 = 6.
    assert strike(foe, hero, [10, 1, 1]).damage_dealt == 0
    assert hero.hp == 60


def test_damage_that_is_no_attack_s_too() -> None:
    hero, _, _ = fight(4)
    # 20 - (4 + 3).
    assert resolve_damage(hero, {DamageType.FIRE: 20}, rng=ScriptedRng([])) == 13


def test_off_the_damage_before_resistance() -> None:
    hero, _, _ = fight(4)
    hero.attach(Resists(hero, DamageType.FIRE))
    # (20 - 7) // 2.
    assert resolve_damage(hero, {DamageType.FIRE: 20}, rng=ScriptedRng([])) == 6


@pytest.mark.parametrize(("face", "taken"), [(1, 11), (5, 7)])
def test_a_constitution_below_10_takes_from_the_roll(
    strike: Strike, face: int, taken: int
) -> None:
    hero, foe, _ = fight(face, constitution=8)
    # 11 - (1 - 1), and 11 - (5 - 1).
    assert strike(foe, hero, [10, 3, 4]).damage_dealt == taken
    assert uses(hero) == 2


@pytest.mark.parametrize("case", ["immune", "declined", "no use", "too little"])
def test_nothing_is_rolled_otherwise(case: str) -> None:
    chosen = {"least": "21"} if case == "too little" else {}
    hero, _, _ = fight(declines=case == "declined", chosen=chosen)
    if case == "immune":
        hero.attach(Immune(hero, DamageType.FIRE))
    if case == "no use":
        hero.resources.spend(GiantAncestry.ID, 3)
    before = uses(hero)
    taken = resolve_damage(hero, {DamageType.FIRE: 20}, rng=ScriptedRng([]))
    # All 20, or none of it for one that is immune.
    assert taken == (0 if case == "immune" else 20)
    assert uses(hero) == before
    assert hero.economy.can_spend(ActionCost.REACTION)


def test_the_profile() -> None:
    hero, _, _ = fight()
    # The d12 and the +3.
    assert StonesEndurance.BUFF_PROFILE.of(StonesEndurance(hero)) == Perturbation(
        damage_taken=Reduced(Amount("1d12", 3))
    )
