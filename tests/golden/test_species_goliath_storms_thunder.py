"""Storm's Thunder (XPHB 192): "When you take damage from a creature within 60 feet of
you, you can take a Reaction to deal 1d8 Thunder damage to that creature", as often as
the Proficiency Bonus between Long Rests.

The Goliath is level 5 with 60 hit points and has three uses; the foe has 60 too. What
the Goliath rolls is on the world's script.
"""

import pytest
from gate_fixtures import arm, hero_of
from mastery_fixtures import seated

from dndsim.apl.apl import Entry
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.damage import resolve_damage
from dndsim.features.species.goliath.giant_ancestry import GiantAncestry
from dndsim.features.species.goliath.storms_thunder import StormsThunder
from dndsim.rules.enums import ActionCost, DamageType
from interaction_fixtures import Immune, Resists, creature


def fight(
    *rolls: int, cell: int = 1, ally: bool = False, declines: bool = False
) -> tuple[Creature, Creature, ScriptedRng]:
    """The Goliath, and who damages it, 5 feet away for each point of `cell`."""
    hero, other = hero_of(5), creature("Other", cell=cell)
    rng = ScriptedRng(rolls)
    world = seated([hero, other], [], rng) if ally else seated([hero], [other], rng)
    entries = [] if declines else [Entry(StormsThunder.ID)]
    arm(hero, world, entries, GiantAncestry, StormsThunder)
    return hero, other, rng


def burn(hero: Creature, by: Creature | None, amount: int = 10) -> None:
    fire = {DamageType.FIRE: amount}
    resolve_damage(hero, fire, rng=ScriptedRng([]), attacker=by)


def uses(hero: Creature) -> int:
    return hero.resources[GiantAncestry.ID].current


@pytest.mark.parametrize("cell", [1, 12])
def test_whoever_damages_it_takes_a_d8(cell: int) -> None:
    hero, foe, _ = fight(6, cell=cell)
    # 5 feet away, and 60.
    burn(hero, foe)
    # 60 - 10, and 60 - 6.
    assert (hero.hp, foe.hp, uses(hero)) == (50, 54, 2)
    assert not hero.economy.can_spend(ActionCost.REACTION)
    # No Reaction left: 50 - 10, and no second d8.
    burn(hero, foe)
    assert (hero.hp, foe.hp, uses(hero)) == (40, 54, 2)


def test_it_is_thunder() -> None:
    hero, foe, _ = fight(7)
    foe.attach(Resists(foe, DamageType.THUNDER))
    burn(hero, foe)
    # 60 - 7 // 2.
    assert foe.hp == 57


@pytest.mark.parametrize(
    "case", ["far", "nobody's", "ally", "immune", "declined", "no use", "dropped"]
)
def test_nothing_otherwise(case: str) -> None:
    cell = 13 if case == "far" else 1
    hero, other, _ = fight(cell=cell, ally=case == "ally", declines=case == "declined")
    if case == "immune":
        hero.attach(Immune(hero, DamageType.FIRE))
    if case == "no use":
        hero.resources.spend(GiantAncestry.ID, 3)
    before = uses(hero)
    by = None if case == "nobody's" else other
    # 65 feet is too far; at 0 hit points it is Unconscious, and takes no Reaction.
    burn(hero, by, 60 if case == "dropped" else 10)
    # No d8 is rolled: all 60 are left.
    assert other.hp == 60
    assert uses(hero) == before
