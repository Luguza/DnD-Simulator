"""Celestial Revelation (XPHB 186): "When you reach character level 3, you can transform
as a Bonus Action using one of the options below (choose the option each time you
transform). The transformation lasts for 1 minute or until you end it (no action
required). Once you transform, you can't do so again until you finish a Long Rest. Once
on each of your turns before the transformation ends, you can deal extra damage to one
target when you deal damage to it with an attack or a spell. The extra damage equals
your Proficiency Bonus, and the extra damage's type is either Necrotic for Necrotic
Shroud or Radiant for Heavenly Wings and Inner Radiance. Heavenly Wings. [...] you have
a Fly Speed equal to your Speed. Inner Radiance. [...] at the end of each of your turns,
each creature within 10 feet of you takes Radiant damage equal to your Proficiency
Bonus. Necrotic Shroud. [...] Creatures other than your allies within 10 feet of you
must succeed on a Charisma saving throw (DC 8 plus your Charisma modifier and
Proficiency Bonus) or have the Frightened condition until the end of your next turn."

The Aasimar is level 5 with Strength 18 and Charisma 14: proficiency +3, a Longsword at
+7 for 1d8 + 4, a DC of 8 + 2 + 3 = 13 and a Speed of 30 feet. Everybody has AC 15 and
60 hit points, and 10 in each other score.
"""

from typing import Any

import pytest
from gate_fixtures import turn

from dndsim.core.geometry import Cell
from dndsim.core.timeline import Duration, TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.perturbation import Perturbation, Save
from dndsim.features.species.aasimar.celestial_revelation import CelestialRevelation
from dndsim.features.species.aasimar.transformed import Transformed
from dndsim.rules.enums import (
    Ability,
    ActionCost,
    Condition,
    DamageType,
    RecoveryTrigger,
)
from golden_harness import Strike
from interaction_fixtures import Immune, Resists
from monk_fixtures import ALLIES, HERO, begin, fight, one, take
from weapon_fixtures import LONGSWORD

ID = CelestialRevelation.ID
END = CelestialRevelation.COMMANDS[1]


def aasimar() -> Creature:
    return one(
        "Hero",
        cell=Cell(0, 0),
        seat=HERO,
        scores={Ability.STRENGTH: 18, Ability.CHARISMA: 14},
        weapon=LONGSWORD,
        player_character=True,
    )


def revealed(option: str, **more: Any) -> tuple[World, Creature, Creature]:
    """Transformed on its first turn; the first foe saves with a 20."""
    world, hero, foe = fight(CelestialRevelation, hero=aasimar(), **more)
    saves = [20] if option == "necrotic_shroud" else []
    assert take(world, hero, ID, saves, option=option)
    return world, hero, foe


def transformed(hero: Creature) -> bool:
    return any(isinstance(effect, Transformed) for effect in hero.effects)


def test_a_bonus_action_once_until_a_long_rest() -> None:
    world, hero, _ = revealed("heavenly_wings")
    assert transformed(hero)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    begin(world, hero, 2)
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert not take(world, hero, ID)
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert take(world, hero, ID, option="heavenly_wings")


@pytest.mark.parametrize(
    ("option", "resisted", "left"),
    [
        ("heavenly_wings", DamageType.RADIANT, 51),
        ("heavenly_wings", DamageType.NECROTIC, 49),
        ("inner_radiance", DamageType.RADIANT, 51),
        ("necrotic_shroud", DamageType.NECROTIC, 51),
        ("necrotic_shroud", DamageType.RADIANT, 49),
    ],
)
def test_the_bonus_in_the_option_s_type(
    strike: Strike, option: str, resisted: DamageType, left: int
) -> None:
    _, hero, foe = revealed(option)
    foe.attach(Resists(foe, resisted))
    strike(hero, foe, [8, 4])
    # 60 - (4 + 4) - 3, or only 3 // 2 = 1 of the 3.
    assert foe.hp == left


def test_a_critical_hit_does_not_double_it(strike: Strike) -> None:
    _, hero, foe = revealed("heavenly_wings")
    strike(hero, foe, [20, 4, 5])
    # 60 - (4 + 5 + 4) - 3.
    assert foe.hp == 44


def test_once_on_each_of_its_own_turns(strike: Strike) -> None:
    world, hero, foe = revealed("heavenly_wings")
    # 7 + 7 = 14 misses, and keeps it.
    strike(hero, foe, [7])
    strike(hero, foe, [8, 4])
    strike(hero, foe, [8, 4])
    # 60 - (8 + 3) - 8.
    assert foe.hp == 41
    begin(world, foe, 1)
    strike(hero, foe, [8, 4])
    # 41 - 8, as with an Opportunity Attack.
    assert foe.hp == 33
    begin(world, hero, 2)
    strike(hero, foe, [8, 4])
    # 33 - (8 + 3).
    assert foe.hp == 22


def test_not_with_an_attack_that_deals_no_damage(strike: Strike) -> None:
    _, hero, foe = revealed("heavenly_wings")
    foe.attach(Immune(foe, DamageType.SLASHING))
    strike(hero, foe, [8, 4])
    # All of the 60.
    assert foe.hp == 60


def test_nothing_before_it_transforms(strike: Strike) -> None:
    _, hero, foe = fight(CelestialRevelation, hero=aasimar())
    strike(hero, foe, [8, 4])
    # 60 - 8.
    assert foe.hp == 52


def test_heavenly_wings_fly_at_its_speed() -> None:
    _, hero, _ = revealed("heavenly_wings")
    # Its 30.
    assert hero.fly_speed_ft == 30


@pytest.mark.parametrize("option", ["inner_radiance", "necrotic_shroud"])
def test_the_others_do_not_fly(option: str) -> None:
    _, hero, _ = revealed(option)
    assert hero.fly_speed_ft == 0


def test_inner_radiance_burns_everybody_within_10_feet() -> None:
    ally = one("Ally", cell=Cell(-2, 0), seat=ALLIES)
    out = one("Out", cell=Cell(3, 0))
    foes = [one("Foe"), out]
    world, hero, foe = fight(
        CelestialRevelation, hero=aasimar(), foes=foes, allies=[ally]
    )
    turn(world, hero, 1, lambda: _take(world, hero, "inner_radiance"))
    # 60 - 3 for the two within 10 feet, and nothing at 15 or for its owner.
    assert (foe.hp, ally.hp, out.hp, hero.hp) == (57, 57, 60, 60)
    turn(world, foe, 1, lambda: None)
    # Not at the end of another's turn: 57 still.
    assert foe.hp == 57
    turn(world, hero, 2, lambda: None)
    # 57 - 3.
    assert (foe.hp, ally.hp) == (54, 54)


def _take(world: World, hero: Creature, option: str) -> None:
    assert take(world, hero, ID, option=option)


@pytest.mark.parametrize(("d20", "afraid"), [(12, True), (13, False)])
def test_necrotic_shroud_frightens_on_a_failed_save(d20: int, afraid: bool) -> None:
    world, hero, foe = fight(CelestialRevelation, hero=aasimar())
    # 12 + 0 is under the DC of 13, and 13 + 0 is not.
    take(world, hero, ID, [d20])
    assert foe.has_condition(Condition.FRIGHTENED) is afraid


def test_enemies_within_10_feet_alone() -> None:
    ally = one("Ally", cell=Cell(-1, 0), seat=ALLIES)
    near, out = one("Near", cell=Cell(2, 0)), one("Out", cell=Cell(3, 0))
    foes = [one("Foe"), near, out]
    world, hero, _ = fight(
        CelestialRevelation, hero=aasimar(), foes=foes, allies=[ally]
    )
    # Two saves, for the foes at 5 and 10 feet.
    take(world, hero, ID, [1, 1])
    afraid = [each.has_condition(Condition.FRIGHTENED) for each in (*foes, ally)]
    assert afraid == [True, True, False, False]


def test_the_fear_ends_with_its_owner_s_next_turn() -> None:
    world, hero, foe = fight(CelestialRevelation, hero=aasimar())
    take(world, hero, ID, [1])
    world.clock.expire_after(TimeKey(1, hero.initiative, TurnPhase.END))
    world.clock.expire_before(TimeKey(2, hero.initiative, TurnPhase.START))
    assert foe.has_condition(Condition.FRIGHTENED)
    world.clock.expire_after(TimeKey(2, hero.initiative, TurnPhase.END))
    assert not foe.has_condition(Condition.FRIGHTENED)


def test_it_lasts_a_minute() -> None:
    world, hero, _ = revealed("heavenly_wings")
    world.clock.expire_after(TimeKey(10, hero.initiative, TurnPhase.END))
    assert transformed(hero)
    # 10 rounds after the first.
    world.clock.expire_before(TimeKey(11, hero.initiative, TurnPhase.START))
    assert not transformed(hero)


def test_its_owner_ends_it_at_no_cost() -> None:
    world, hero, _ = fight(CelestialRevelation, hero=aasimar())
    assert not take(world, hero, END)
    take(world, hero, ID, option="inner_radiance")
    assert take(world, hero, END)
    assert not transformed(hero)
    assert hero.economy.can_spend(ActionCost.ACTION)


def test_the_profile() -> None:
    _, hero, _ = fight(hero=aasimar())
    # The DC is 8 + 2 + 3.
    assert CelestialRevelation.DEBUFF_PROFILE.of(
        CelestialRevelation(hero)
    ) == Perturbation(
        their_disadvantage=True,
        targets="enemies.within(10)",
        duration=Duration.until_end_of_next_turn_of(HERO),
        save=Save(Ability.CHARISMA, 13),
    )
