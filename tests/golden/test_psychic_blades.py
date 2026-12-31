"""Psychic Blades (XPHB 136): "Whenever you take the Attack action or make an
Opportunity Attack, you can manifest a Psychic Blade in your free hand and make the
attack with that blade. [...] The blade vanishes immediately after it hits or misses
its target [...] After you attack with the blade on your turn, you can make a melee or
ranged attack with a second psychic blade as a Bonus Action on the same turn if your
other hand is free to create it. The damage die of this bonus attack is 1d4 instead of
1d6."

The Soulknife is level 5 with Dexterity 16: a blade is +6 for 1d6 + 3 against AC 15.
"""

from typing import Any

import pytest

from dndsim.actions.unarmed import Grappling
from dndsim.conditions.grappled import Grappled
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.features.classes.rogue.soulknife.psychic_blades import PsychicBlades
from dndsim.features.mastery.vex import Vex
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost, DamageType, Outcome
from golden_harness import Strike
from interaction_fixtures import Resists
from soulknife_fixtures import ALLIES, begin, blade, fight, one, soulknife, take
from weapon_fixtures import DAGGER, PSYCHIC_BLADE


def second(world: World, hero: Creature, *faces: int) -> bool:
    """Whether the policy could take the Bonus Action attack, rolling `faces`."""
    return take(world, hero, PsychicBlades, faces, target="first of enemies")


def test_a_second_blade_for_a_d4_and_the_modifier() -> None:
    world, hero, foe = fight(PsychicBlades)
    # 9 + 6 = 15 hits: 4 + 3 = 7 of 60.
    blade(world, hero, foe, [9, 4])
    assert foe.hp == 53
    # 2 + 3 = 5 more.
    assert second(world, hero, 9, 2)
    assert foe.hp == 48
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert hero.held == ()
    assert not second(world, hero)


def test_a_critical_hit_rolls_two_d4s() -> None:
    world, hero, foe = fight(PsychicBlades)
    blade(world, hero, foe, [2])
    second(world, hero, 20, 4, 3)
    # 4 + 3 + 3 = 10 of 60.
    assert foe.hp == 50


def test_it_is_psychic() -> None:
    world, hero, foe = fight(PsychicBlades)
    foe.attach(Resists(foe, DamageType.PSYCHIC))
    blade(world, hero, foe, [2])
    second(world, hero, 9, 3)
    # Half of 3 + 3 = 6 is 3, of 60.
    assert foe.hp == 57


def test_only_after_an_attack_with_the_blade_hit_or_miss() -> None:
    world, hero, foe = fight(PsychicBlades)
    assert not second(world, hero)
    # 8 + 6 = 14 misses, and 2 + 6 = 8 does.
    assert blade(world, hero, foe, [8]).outcome is Outcome.MISS
    assert second(world, hero, 2)


def test_not_after_an_attack_with_another_weapon(strike: Strike) -> None:
    world, hero, foe = fight(PsychicBlades, hero=soulknife(weapon=DAGGER))
    strike(hero, foe, [2], world=world)
    hero.stow(0)
    assert not second(world, hero)


def test_not_on_a_later_turn() -> None:
    world, hero, foe = fight(PsychicBlades)
    blade(world, hero, foe, [2])
    begin(world, hero, 2)
    assert not second(world, hero)


def test_thrown_60_feet() -> None:
    far = one("Foe", cell=Cell(12, 0))
    world, hero, foe = fight(PsychicBlades, foes=[far])
    # One d20 each, in normal range: 4 + 3 = 7 and 2 + 3 = 5 of 60.
    blade(world, hero, foe, [9, 4])
    assert second(world, hero, 9, 2)
    assert foe.hp == 48


@pytest.mark.parametrize(
    "kit", [{"shield": True}, {"weapon": DAGGER}, {"off_hand": DAGGER}]
)
def test_not_when_the_other_hand_holds_something(kit: dict[str, Any]) -> None:
    world, hero, foe = fight(PsychicBlades, hero=soulknife(**kit))
    blade(world, hero, foe, [2])
    assert not second(world, hero)


def test_not_when_the_other_hand_holds_a_creature() -> None:
    world, hero, foe = fight(PsychicBlades)
    foe.effects.apply(Grappled(foe, caster=hero))
    hero.effects.apply(Grappling(hero, target=foe, escape_dc=10))
    blade(world, hero, foe, [2])
    assert not second(world, hero)


def test_a_hand_emptied_since_is_free() -> None:
    world, hero, foe = fight(PsychicBlades, hero=soulknife(weapon=DAGGER))
    blade(world, hero, foe, [2])
    hero.stow(0)
    assert second(world, hero, 2)


def test_what_the_first_hand_takes_up_since_leaves_the_other_free() -> None:
    world, hero, foe = fight(PsychicBlades, hero=soulknife(carried={DAGGER: 2}))
    blade(world, hero, foe, [2])
    # Into the main hand, which made the blade; the second is made in the other.
    assert hero.draw(DAGGER) == 0
    assert second(world, hero, 2)
    assert hero.held == (DAGGER,)
    hero.economy.grant(ActionCost.BONUS_ACTION)
    # With one in each hand there is none.
    hero.draw(DAGGER)
    assert not second(world, hero)


def test_any_attack_with_the_blade_on_the_owner_s_turn(strike: Strike) -> None:
    world, hero, foe = fight(PsychicBlades)
    # A Reaction's, say.
    strike(hero, foe, [2], weapon=PSYCHIC_BLADE, world=world, opportunity=True)
    assert second(world, hero, 2)


def test_none_on_another_s_turn(strike: Strike) -> None:
    world, hero, foe = fight(PsychicBlades)
    begin(world, foe, 1)
    strike(hero, foe, [2], weapon=PSYCHIC_BLADE, world=world, opportunity=True)
    # Its Bonus Action is unspent.
    assert hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert not second(world, hero)


def test_sneak_attack_with_the_second_if_not_with_the_first() -> None:
    ally = one("Ally", cell=Cell(2, 0), seat=ALLIES)
    world, hero, foe = fight(SneakAttack, PsychicBlades, allies=[ally])
    blade(world, hero, foe, [2])
    second(world, hero, 9, 2, 1, 2, 3)
    # 2 + 3 = 5 and 3d6, 1 + 2 + 3 = 6: 11 of 60.
    assert foe.hp == 49


def test_vex_from_the_first_to_the_second_and_on() -> None:
    world, hero, foe = fight(Vex, PsychicBlades)
    blade(world, hero, foe, [9, 4])
    # max(2, 9) + 6 = 15 hits.
    second(world, hero, 2, 9, 2)
    begin(world, hero, 2)
    # The second's Vex lasts to the end of this turn: max(9, 2).
    blade(world, hero, foe, [9, 2, 1])
    # 7, 5 and 1 + 3 = 4 of 60.
    assert foe.hp == 44


def test_a_build_makes_the_blade() -> None:
    # The name of the statblock the text refers to.
    assert PsychicBlades.MAKES == ("Psychic Blade",)


def test_the_profile() -> None:
    _, hero, _ = fight()
    assert PsychicBlades.BUFF_PROFILE is not None
    profile = PsychicBlades.BUFF_PROFILE.of(PsychicBlades(hero))
    assert profile == Perturbation(extra_attacks=1)
