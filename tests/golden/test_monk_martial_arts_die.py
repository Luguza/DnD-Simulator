"""Martial Arts Die (XPHB 101): "You can roll 1d6 in place of the normal damage of your
Unarmed Strike or Monk weapons. This die changes as you gain Monk levels, as shown in
the Martial Arts column of the Monk Features table."

The column is 1d6 up to level 4, 1d8 up to 10 and 1d10 up to 16. The Monk of
`monk_fixtures.py` attacks with Strength here, +0, and with a Finesse weapon by
Dexterity, +3: at +3 and +6, and one less below level 5.
"""

import pytest

from dndsim.actions.attack import Attack
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.classes.monk.martial_arts_die import MartialArtsDie
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount
from golden_harness import ScriptedRngFactory, Strike
from monk_fixtures import MONK_TABLES, fight, monk, one
from weapon_fixtures import DAGGER, LONGSWORD, QUARTERSTAFF, SHORTSWORD


@pytest.mark.parametrize(
    ("level", "sides"), [(1, 6), (4, 6), (5, 8), (10, 8), (11, 10), (12, 10)]
)
def test_the_profile_is_the_die_of_the_level_for_the_normal_1(
    level: int, sides: int
) -> None:
    feature = MartialArtsDie(monk(level=level), tables=MONK_TABLES)
    # The Martial Arts column.
    assert MartialArtsDie.BUFF_PROFILE.of(feature) == Perturbation(
        damage_per_hit=Amount(Dice(1, sides), -1)
    )


@pytest.mark.parametrize(
    ("faces", "dealt"),
    [
        ([12, 5], 5),  # 1d8: 5 + 0
        ([20, 5, 7], 12),  # 2d8: 5 + 7 + 0
    ],
)
def test_an_unarmed_strike_deals_the_die(
    strike: Strike, faces: list[int], dealt: int
) -> None:
    _, hero, foe = fight(MartialArtsDie)
    assert strike(hero, foe, faces, weapon=UNARMED_STRIKE).damage_dealt == dealt


@pytest.mark.parametrize(
    ("faces", "dealt"),
    [
        ([9, 8], 11),  # 1d8 for the Shortsword's 1d6: 8 + 3
        ([20, 8, 7], 18),  # 2d8: 8 + 7 + 3
    ],
)
def test_a_monk_weapon_deals_the_better_die(
    strike: Strike, faces: list[int], dealt: int
) -> None:
    _, hero, foe = fight(MartialArtsDie, hero=monk(weapon=SHORTSWORD))
    assert strike(hero, foe, faces).damage_dealt == dealt


def test_a_monk_weapon_keeps_its_own_better_die(strike: Strike) -> None:
    staff = QUARTERSTAFF
    both_hands = type(staff)(
        name=staff.name,
        damage=Dice(1, 8),
        damage_type=staff.damage_type,
        properties=staff.properties,
        versatile_damage=Dice(1, 8),
    )
    _, hero, foe = fight(MartialArtsDie, hero=monk(level=4, weapon=both_hands))
    # 13 + 0 + 2 = 15 hits; an 8 is on no d6: 8 + 0.
    assert strike(hero, foe, [13, 8]).damage_dealt == 8


def test_a_thrown_dagger_deals_it_too(scripted_rng: ScriptedRngFactory) -> None:
    far = one("Foe", cell=Cell(4, 0))
    world, hero, foe = fight(MartialArtsDie, hero=monk(weapon=DAGGER), foes=[far])
    Attack(hero, foe, world=world).execute(rng=scripted_rng([9, 8]))
    # 20 feet off: 8 + 3 = 11 off 60.
    assert foe.hp == 49


def test_no_other_weapon_deals_it(strike: Strike) -> None:
    _, hero, foe = fight(MartialArtsDie, hero=monk(weapon=LONGSWORD, level=11))
    # 11 + 0 + 4 = 15 hits, for the Longsword's 1d8 and not a 1d10: 8 + 0.
    assert strike(hero, foe, [11, 8]).damage_dealt == 8
