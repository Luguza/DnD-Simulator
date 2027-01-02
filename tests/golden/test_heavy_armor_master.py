"""Heavy Armor Master (XPHB 204): "Damage Reduction. When you're hit by an attack while
you're wearing Heavy armor, any Bludgeoning, Piercing, and Slashing damage dealt to you
by that attack is reduced by an amount equal to your Proficiency Bonus."

The hero wears Plate Armor, AC 18, and its Proficiency Bonus is +3 at level 5 and +4 at
level 9. The foe has Strength 16 and a longsword: +6, for 1d8 + 3 Slashing.
"""

import pytest
from gate_fixtures import arm, hero_of
from mastery_fixtures import fighter, seated

from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Armour
from dndsim.engine.damage import resolve_damage
from dndsim.features.feats.heavy_armor_master import HeavyArmorMaster
from dndsim.features.perturbation import Perturbation, Reduced
from dndsim.hooks.contexts import Amount, HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import DamageType
from golden_harness import Strike
from interaction_fixtures import Flaming, Graze, Resists
from weapon_fixtures import LEATHER_ARMOR, LONGSWORD, PLATE_ARMOR


class Spiked(HookSource):
    """2 Piercing damage on each hit."""

    ID = "test.spiked"

    @hook("on_hit")
    def spike(self, ctx: HitContext) -> R:
        ctx.damage.add(flat=2, damage_type=DamageType.PIERCING)
        return R.APPLIED


def fight(
    *, level: int = 5, armour: Armour = PLATE_ARMOR, strength: int = 16
) -> tuple[Creature, Creature]:
    hero = hero_of(level)
    hero.armour = armour
    foe = fighter("Foe", LONGSWORD, strength=strength, cell=1)
    arm(hero, seated([hero], [foe]), [], HeavyArmorMaster)
    return hero, foe


@pytest.mark.parametrize(
    ("level", "faces", "dealt"),
    [
        (5, [12, 5], 5),  # 5 + 3 - 3
        (9, [12, 5], 4),  # 5 + 3 - 4
        (5, [20, 5, 6], 11),  # 5 + 6 + 3 - 3
    ],
)
def test_the_proficiency_bonus_off_each_hit(
    strike: Strike, level: int, faces: list[int], dealt: int
) -> None:
    hero, foe = fight(level=level)
    assert strike(foe, hero, faces).damage_dealt == dealt
    # And off the next.
    assert strike(foe, hero, faces).damage_dealt == dealt


def test_no_less_than_nothing(strike: Strike) -> None:
    hero, foe = fight(strength=10)
    # 15 + 3 = 18 hits, for 2 + 0 - 3.
    assert strike(foe, hero, [15, 2]).damage_dealt == 0


def test_nothing_out_of_heavy_armor(strike: Strike) -> None:
    hero, foe = fight(armour=LEATHER_ARMOR)
    # 5 + 3.
    assert strike(foe, hero, [12, 5]).damage_dealt == 8


def test_other_damage_of_the_hit_is_not_reduced(strike: Strike) -> None:
    hero, foe = fight(strength=10)
    foe.attach(Flaming(foe))
    # 2 + 0 - 3 is no Slashing damage, and the 4 Fire are all taken.
    assert strike(foe, hero, [15, 2, 4]).damage_dealt == 4


def test_two_of_the_types_are_reduced_once(strike: Strike) -> None:
    hero, foe = fight()
    foe.attach(Spiked(foe))
    # 5 + 3 Slashing + 2 Piercing - 3.
    assert strike(foe, hero, [12, 5]).damage_dealt == 7


def test_before_resistance(strike: Strike) -> None:
    hero, foe = fight()
    hero.attach(Resists(hero, DamageType.SLASHING))
    # 6 + 3 - 3 = 6, halved.
    assert strike(foe, hero, [12, 6]).damage_dealt == 3


def test_only_when_hit_by_an_attack(strike: Strike) -> None:
    hero, foe = fight()
    foe.attach(Graze(foe))
    # 2 + 6 = 8 misses, for 3 damage all the same.
    assert strike(foe, hero, [2]).damage_dealt == 3
    resolve_damage(hero, {DamageType.BLUDGEONING: 7}, rng=ScriptedRng([]))
    # 60 - 3 - 7.
    assert hero.hp == 50


def test_the_profile() -> None:
    hero, _ = fight()
    assert HeavyArmorMaster.BUFF_PROFILE is not None
    # The Proficiency Bonus.
    assert HeavyArmorMaster.BUFF_PROFILE.of(HeavyArmorMaster(hero)) == Perturbation(
        damage_taken=Reduced(
            Amount(flat=3),
            frozenset(
                {DamageType.BLUDGEONING, DamageType.PIERCING, DamageType.SLASHING}
            ),
        )
    )
