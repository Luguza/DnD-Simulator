"""Shield Master (XPHB 207): "Shield Bash. If you attack a creature within 5 feet of you
as part of the Attack action and hit with a Melee weapon, you can immediately bash the
target with your Shield if it's equipped, forcing the target to make a Strength saving
throw (DC 8 plus your Strength modifier and Proficiency Bonus). On a failed save, you
either push the target 5 feet from you or cause it to have the Prone condition (your
choice). You can use this benefit only once on each of your turns. Interpose Shield. If
you're subjected to an effect that allows you to make a Dexterity saving throw to take
only half damage, you can take a Reaction to take no damage if you succeed on the saving
throw and are holding a Shield."

The hero is level 5 with Strength 16: DC 8 + 3 + 3 = 14, and a longsword at +6 against
AC 15, so a 9 hits. The foe saves with the d20 alone, on the world's script. The mage's
Fireball is 29 Fire against DC 15, and the hero saves with the d20 alone.
"""

import pytest
from mastery_fixtures import FOES, HERO, at, fighter, give, seated

from dndsim.conditions.incapacitated import Incapacitated
from dndsim.conditions.prone import Prone
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.engine.saves import force_save, save_for_half
from dndsim.engine.world import World
from dndsim.features.classes.rogue.evasion import Evasion
from dndsim.features.feats.shield_master import ShieldMaster
from dndsim.features.perturbation import Perturbation, Save
from dndsim.rules.enums import Ability, ActionCost, Condition, DamageType
from golden_harness import Strike
from weapon_fixtures import DART, LONGSWORD, SPEAR


def fight(
    *rolls: int,
    weapon: Weapon = LONGSWORD,
    cell: int = 1,
    declines: bool = False,
    bash: str | None = None,
) -> tuple[World, Creature, Creature]:
    """The hero with a Shield, on its turn, and the foe."""
    hero = fighter("Hero", weapon, seat=HERO, strength=16)
    hero.shield = True
    foe = fighter("Foe", cell=cell)
    world = seated([hero], [foe], ScriptedRng(rolls))
    chosen = {} if bash is None else {"bash": bash}
    give(hero, world, ShieldMaster, declines=declines, **chosen)
    return world, hero, foe


def prone(foe: Creature) -> bool:
    return foe.has_condition(Condition.PRONE)


@pytest.mark.parametrize(("d20", "falls"), [(13, True), (14, False)])
def test_a_strength_save_against_14_or_prone(
    strike: Strike, d20: int, falls: bool
) -> None:
    _, hero, foe = fight(d20)
    # 5 + 3 = 8, and the Shield deals nothing.
    assert strike(hero, foe, [9, 5], attack_action=True).damage_dealt == 8
    assert (foe.hp, prone(foe)) == (52, falls)


@pytest.mark.parametrize(
    ("d20", "stands"),
    [
        # Failed, from the square beside the hero to the next, and made, not.
        (13, 2),
        (14, 1),
    ],
)
def test_or_pushed_5_feet(strike: Strike, d20: int, stands: int) -> None:
    _, hero, foe = fight(d20, bash="push")
    strike(hero, foe, [9, 5], attack_action=True)
    assert foe.position == Cell(stands, 0)
    assert not prone(foe)


def test_once_on_each_of_the_hero_s_turns(strike: Strike) -> None:
    world, hero, foe = fight(14, 13)
    strike(hero, foe, [9, 5], attack_action=True)
    # The first was saved against, and there is no second this turn.
    strike(hero, foe, [9, 5], attack_action=True)
    assert not prone(foe)
    at(world, 1, FOES)
    strike(hero, foe, [9, 5], attack_action=True)
    assert not prone(foe)
    at(world, 2, HERO)
    strike(hero, foe, [9, 5], attack_action=True)
    assert prone(foe)


def test_no_bash_on_a_miss_outside_the_attack_action_or_declined(
    strike: Strike,
) -> None:
    # The world's script is empty: a save rolled would fail the test.
    _, hero, foe = fight()
    strike(hero, foe, [8], attack_action=True)
    strike(hero, foe, [9, 5])
    _, hero, foe = fight(declines=True)
    strike(hero, foe, [9, 5], attack_action=True)


def test_no_bash_without_the_shield_or_a_melee_weapon_or_from_farther(
    strike: Strike,
) -> None:
    _, hero, foe = fight()
    hero.shield = False
    strike(hero, foe, [9, 5], attack_action=True)
    _, hero, foe = fight()
    # 1 + 3, with no die.
    strike(hero, foe, [9], weapon=UNARMED_STRIKE, attack_action=True)
    world, hero, foe = fight(weapon=DART)
    # Within 5 feet of an enemy a ranged attack has Disadvantage: two d20s.
    strike(hero, foe, [15, 15, 2], world=world, attack_action=True)
    world, hero, foe = fight(weapon=SPEAR, cell=2)
    strike(hero, foe, [9, 2], world=world, attack_action=True)


def test_one_already_down_is_not_knocked_down(strike: Strike) -> None:
    _, hero, foe = fight()
    foe.effects.apply(Prone(foe))
    # Advantage against it, within 5 feet.
    strike(hero, foe, [9, 9, 5], attack_action=True)
    _, hero, foe = fight(13, bash="push")
    foe.effects.apply(Prone(foe))
    strike(hero, foe, [9, 9, 5], attack_action=True)
    # It is pushed all the same, one square.
    assert foe.position == Cell(2, 0)


def test_a_hit_that_kills_keeps_it_for_another(strike: Strike) -> None:
    world, hero, foe = fight(13)
    other = fighter("Other", cell=-1)
    world.seat(other, "foes")
    foe.hp = 8
    # 5 + 3 = 8 leaves none, and the one save on the script is the other's: 13 fails.
    strike(hero, foe, [9, 5], attack_action=True)
    assert foe.dead
    strike(hero, other, [9, 5], attack_action=True)
    assert prone(other)


def burnt(hero: Creature, d20: int, ability: Ability = Ability.DEXTERITY) -> int:
    """What the Fireball costs the hero, which rolls `d20` to save."""
    (save,) = force_save(
        fighter("Mage"),
        [hero],
        ability=ability,
        dc=15,
        rng=ScriptedRng([d20]),
        halves_damage=True,
    )
    assert save.damage_share is not None
    return save_for_half(
        hero, {DamageType.FIRE: 29}, rng=ScriptedRng([]), share=save.damage_share
    )


def test_a_reaction_takes_nothing_on_a_success() -> None:
    _, hero, _ = fight()
    assert burnt(hero, 15) == 0
    assert not hero.economy.can_spend(ActionCost.REACTION)
    # No second Reaction: 29 // 2 = 14.
    assert burnt(hero, 15) == 14


@pytest.mark.parametrize(
    ("d20", "ability", "shield", "declines", "taken"),
    [
        # A failure takes all of it, and a success half: 29 // 2 = 14.
        (14, Ability.DEXTERITY, True, False, 29),
        (15, Ability.CONSTITUTION, True, False, 14),
        (15, Ability.DEXTERITY, False, False, 14),
        (15, Ability.DEXTERITY, True, True, 14),
    ],
)
def test_otherwise_what_anyone_takes_and_the_reaction_is_kept(
    d20: int, ability: Ability, shield: bool, declines: bool, taken: int
) -> None:
    _, hero, _ = fight(declines=declines)
    hero.shield = shield
    # The working is beside each case.
    assert burnt(hero, d20, ability) == taken
    assert hero.economy.can_spend(ActionCost.REACTION)


def test_incapacitated_it_has_no_reaction() -> None:
    _, hero, _ = fight()
    hero.effects.apply(Incapacitated(hero))
    # 29 // 2 = 14.
    assert burnt(hero, 15) == 14


def test_no_reaction_for_what_evasion_leaves_nothing_of() -> None:
    _, hero, _ = fight()
    hero.attach(Evasion(hero))
    assert burnt(hero, 15) == 0
    assert hero.economy.can_spend(ActionCost.REACTION)


def test_the_profile_is_prone() -> None:
    _, hero, _ = fight()
    assert ShieldMaster.DEBUFF_PROFILE is not None
    assert ShieldMaster.DEBUFF_PROFILE.of(ShieldMaster(hero)) == Perturbation(
        advantage_against=True,
        targets="target",
        duration=Duration.until_start_of_next_turn_of(HERO),
        # 8 + 3 + 3 = 14.
        save=Save(Ability.STRENGTH, 14),
    )
