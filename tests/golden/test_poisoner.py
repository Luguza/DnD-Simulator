"""Poisoner (XPHB 206): "Potent Poison. When you make a damage roll that deals Poison
damage, it ignores Resistance to Poison damage. Brew Poison. [...] you can create a
number of poison doses equal to your Proficiency Bonus. As a Bonus Action, you can apply
a poison dose to a weapon or piece of ammunition. Once applied, the poison retains its
potency for 1 minute or until you deal damage with the poisoned item, whichever is
shorter. When a creature takes damage from the poisoned item, that creature must succeed
on a Constitution saving throw (DC 8 plus the modifier of the ability increased by this
feat and your Proficiency Bonus) or take 2d8 Poison damage and have the Poisoned
condition until the end of your next turn."

The hero is level 5 with Dexterity 16, the ability increased: 8 + 3 + 3 = 14, and 3
doses. It has a rapier at +6 for 1d8 + 3 against AC 15, so an 8 misses and a 9 hits. The
foe has 60 hit points and saves with the d20 alone. The world's script is the save, and
then the 2d8.
"""

from typing import NamedTuple

import pytest
from mastery_fixtures import FOES, HERO, at, fighter, seated

from dndsim.apl.apl import Apl, Entry
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, Armour, StatBlock, Weapon
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.feats.poisoner import Poisoner
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import DamageBag, DamageRollContext, SpellDamageRollContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.definitions import ON_SPELL_DAMAGE_ROLL
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import (
    Ability,
    ActionCost,
    Condition,
    DamageType,
    RecoveryTrigger,
)
from golden_harness import Strike
from interaction_fixtures import Graze, Immune, Resists
from weapon_fixtures import DAGGER, LONGBOW, RAPIER, SHORTSWORD


class Spray(NamedTuple):
    """A spell, which nothing casts yet."""

    name: str = "Poison Spray"
    level: int = 0


class Venomous(HookSource):
    """4 flat Poison on each damage roll."""

    __slots__ = ()

    ID = "test.venomous"

    @hook("on_damage_roll")
    def add(self, ctx: DamageRollContext) -> R:
        ctx.damage.add(flat=4, damage_type=DamageType.POISON)
        return R.APPLIED


def fight(
    *rolls: int, held: tuple[Weapon, ...] = (RAPIER,), cell: int = 1
) -> tuple[World, Creature, Creature]:
    hero = fighter("Hero", *held, seat=HERO, dexterity=16)
    return arm(hero, *rolls, cell=cell)


def arm(hero: Creature, *rolls: int, cell: int) -> tuple[World, Creature, Creature]:
    foe = fighter("Foe", cell=cell)
    world = seated([hero], [foe], ScriptedRng(rolls))
    hero.attach(Poisoner(hero, raised=Ability.DEXTERITY))
    return world, hero, foe


def coat(world: World, hero: Creature) -> bool:
    """On a turn's fresh budget, apply a dose if it can; whether it could."""
    hero.economy.turn_started(hero.speed_ft)
    policy = Apl([Entry(Poisoner.ID, move="hold")], actions=[Poisoner.ID])
    command = policy.bind(hero, world).choose(hero, offers(world, hero))
    if command is None:
        return False
    command.execute(rng=ScriptedRng([]))
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    return True


def doses(hero: Creature) -> int:
    return hero.resources[Poisoner.ID].current


def poisoned(foe: Creature) -> bool:
    return foe.has_condition(Condition.POISONED)


def test_a_failed_save_is_2d8_and_poisoned_to_the_end_of_the_next_turn(
    strike: Strike,
) -> None:
    world, hero, foe = fight(13, 2, 7)
    assert coat(world, hero)
    assert doses(hero) == 2
    # 5 + 3 = 8, and 2 + 7 = 9 on a 13 against 14: 60 - 17 = 43.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert (foe.hp, poisoned(foe)) == (43, True)
    at(world, 1, FOES)
    # Two d20s, and the lower misses.
    strike(foe, hero, [20, 2], weapon=UNARMED_STRIKE)
    at(world, 2, HERO)
    assert poisoned(foe)
    at(world, 2, HERO, TurnPhase.END)
    assert not poisoned(foe)


def test_a_save_made_is_neither(strike: Strike) -> None:
    world, hero, foe = fight(14)
    coat(world, hero)
    # 5 + 3 = 8.
    strike(hero, foe, [9, 5])
    assert (foe.hp, poisoned(foe)) == (52, False)


def test_one_dose_is_one_hit_s_and_a_miss_keeps_it(strike: Strike) -> None:
    world, hero, foe = fight(13, 1, 1)
    coat(world, hero)
    strike(hero, foe, [8])
    # A weapon that has a dose is given no second.
    assert not coat(world, hero)
    strike(hero, foe, [9, 5])
    strike(hero, foe, [9, 5])
    # 8, 1 + 1, and 8: 60 - 18 = 42.
    assert foe.hp == 42


def test_a_critical_hit_doubles_the_weapon_s_die_alone(strike: Strike) -> None:
    world, hero, foe = fight(13, 2, 7)
    coat(world, hero)
    # 5 + 6 + 3 = 14, and 9: 60 - 23 = 37.
    assert strike(hero, foe, [20, 5, 6]).damage_dealt == 14
    assert foe.hp == 37


def test_damage_dealt_on_a_miss_is_from_the_poisoned_item(strike: Strike) -> None:
    world, hero, foe = fight(13, 2, 7)
    hero.attach(Graze(hero))
    coat(world, hero)
    # 3 on a miss, and 9: 60 - 12 = 48.
    strike(hero, foe, [8])
    assert foe.hp == 48


def test_a_hit_that_deals_nothing_keeps_the_dose(strike: Strike) -> None:
    world, hero, foe = fight()
    foe.attach(Immune(foe, DamageType.PIERCING))
    coat(world, hero)
    strike(hero, foe, [9, 5])
    assert not coat(world, hero)
    # None of the 60, and one of 3 doses used.
    assert (foe.hp, doses(hero)) == (60, 2)


def test_it_is_gone_after_a_minute(strike: Strike) -> None:
    world, hero, foe = fight(13, 1, 1)
    coat(world, hero)
    at(world, 10, FOES)
    assert not coat(world, hero)
    at(world, 11, HERO)
    # No save is rolled: 5 + 3 = 8.
    strike(hero, foe, [9, 5])
    assert foe.hp == 52


def test_three_doses_until_a_long_rest(strike: Strike) -> None:
    world, hero, foe = fight(14, 14, 14)
    for _ in range(3):
        assert coat(world, hero)
        strike(hero, foe, [9, 1])
    assert not coat(world, hero)
    # 3 - 3 = 0, and the Proficiency Bonus is 3.
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert doses(hero) == 0
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert doses(hero) == 3


def test_each_weapon_has_its_own(strike: Strike) -> None:
    world, hero, foe = fight(13, 1, 1, 13, 1, 1, held=(SHORTSWORD, DAGGER))
    assert coat(world, hero)
    # The main hand's has it: the dagger's hit asks for no save. 60 - (1 + 3) = 56.
    strike(hero, foe, [9, 1], weapon=DAGGER)
    assert foe.hp == 56
    assert coat(world, hero)
    assert not coat(world, hero)
    strike(hero, foe, [9, 1], weapon=DAGGER)
    strike(hero, foe, [9, 1], weapon=SHORTSWORD)
    # 4 and 1 + 1 for each: 56 - 12 = 44.
    assert foe.hp == 44


def test_two_weapons_of_one_name_each_have_one(strike: Strike) -> None:
    world, hero, foe = fight(13, 1, 1, 13, 1, 1, held=(SHORTSWORD, SHORTSWORD))
    assert coat(world, hero)
    assert coat(world, hero)
    assert not coat(world, hero)
    # 3 - 2 = 1.
    assert doses(hero) == 1
    # Each hit is one dose's: 1 + 3 and 1 + 1 are 6, 60 - 6 = 54 and 54 - 6 = 48.
    strike(hero, foe, [9, 1], weapon=SHORTSWORD)
    assert foe.hp == 54
    strike(hero, foe, [9, 1], weapon=SHORTSWORD)
    assert foe.hp == 48
    # Both are spent: 1 + 3 alone, 48 - 4 = 44.
    strike(hero, foe, [9, 1], weapon=SHORTSWORD)
    assert foe.hp == 44


def archer() -> Creature:
    """Level 5, Dexterity 16: a longbow at +6 for 1d8 + 3."""
    return Creature(
        name="Hero",
        stats=StatBlock(
            abilities=dict.fromkeys(Ability, 10) | {Ability.DEXTERITY: 16},
            max_hp=60,
            level=5,
        ),
        position=Cell(0, 0),
        weapon=LONGBOW,
        ammunition={"Arrow": 20},
        armour=Armour.natural(15),
        initiative=HERO,
    )


def test_an_arrow_that_misses_takes_its_poison_with_it(strike: Strike) -> None:
    world, hero, foe = arm(archer(), 13, 2, 7, cell=6)
    coat(world, hero)
    strike(hero, foe, [8], world=world)
    strike(hero, foe, [9, 5], world=world)
    # 5 + 3 = 8, and no save.
    assert (foe.hp, poisoned(foe)) == (52, False)
    assert coat(world, hero)
    strike(hero, foe, [9, 5], world=world)
    # 8 more, and 9: 52 - 17 = 35.
    assert (foe.hp, poisoned(foe)) == (35, True)


def test_resistance_to_poison_is_ignored(strike: Strike) -> None:
    world, hero, foe = fight(13, 2, 7)
    foe.attach(Resists(foe, DamageType.POISON))
    hero.attach(Venomous(hero))
    coat(world, hero)
    # 5 + 3 and 4 Poison = 12, and 9, all whole: 60 - 21 = 39.
    assert strike(hero, foe, [9, 5]).damage_dealt == 12
    assert foe.hp == 39


def test_immunity_and_other_resistances_are_not(strike: Strike) -> None:
    world, hero, foe = fight(13, 2, 7)
    foe.attach(Immune(foe, DamageType.POISON))
    foe.attach(Resists(foe, DamageType.PIERCING))
    coat(world, hero)
    # 5 + 3 = 8, halved to 4; the 9 is none of it, and it is Poisoned: 60 - 4 = 56.
    assert strike(hero, foe, [9, 5]).damage_dealt == 4
    assert (foe.hp, poisoned(foe)) == (56, True)


@pytest.mark.parametrize("kind", [DamageType.POISON, DamageType.FIRE])
def test_a_spell_s_poison_damage_ignores_it_too(kind: DamageType) -> None:
    _, hero, foe = fight()
    bag = DamageBag()
    ctx = SpellDamageRollContext(
        caster=hero, spell=Spray(), slot_level=0, targets=(foe,), damage=bag
    )
    ctx.stamp("test.spray", None)
    bag.add(dice="1d12", damage_type=kind)
    ctx.stamp(None, None)
    hero.dispatch(ON_SPELL_DAMAGE_ROLL, ctx)
    ctx.close()
    ignored = {DamageType.POISON} if kind is DamageType.POISON else set()
    assert bag.bypass.resistance == ignored
    assert not bag.bypass.immunity


@pytest.mark.parametrize(
    ("raised", "dc"),
    [
        (Ability.DEXTERITY, 14),
        # An Intelligence of 10: 8 + 0 + 3 = 11.
        (Ability.INTELLIGENCE, 11),
    ],
)
def test_the_profile_is_the_condition(raised: Ability, dc: int) -> None:
    # A Dexterity of 16: 8 + 3 + 3 = 14.
    hero = fighter("Hero", RAPIER, seat=HERO, dexterity=16)
    assert Poisoner.DEBUFF_PROFILE is not None
    assert Poisoner.DEBUFF_PROFILE.of(Poisoner(hero, raised=raised)) == Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=Duration.until_end_of_next_turn_of(HERO),
        save=Save(Ability.CONSTITUTION, dc),
    )
