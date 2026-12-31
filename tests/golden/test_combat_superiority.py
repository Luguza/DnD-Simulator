"""Combat Superiority (XPHB 93): "You can use only one maneuver per attack. [...] You
have four Superiority Dice, which are d8. A Superiority Die is expended when you use
it. You regain all expended Superiority Dice when you finish a Short or Long Rest. You
gain an additional Superiority Die when you reach Fighter levels 7 (five dice total)
and 15 (six dice total). [...] the DC equals 8 plus your Strength or Dexterity
modifier (your choice) and Proficiency Bonus."

The Battle Master is level 5: a longsword at +6 against AC 15 for 1d8 + 3, and a d8
with a maneuver.
"""

import pytest
from battle_master_fixtures import battle_master, dice, fight

from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    SUPERIORITY,
    CombatSuperiority,
    has_die,
    maneuver_dc,
    mark_maneuver,
    spend_die,
    superiority_die,
    use_maneuver,
)
from dndsim.features.classes.fighter.battle_master.trip_attack import TripAttack
from dndsim.hooks.contexts import AttackDeclaredContext, HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import RecoveryTrigger
from golden_harness import Strike
from interaction_fixtures import WEAPON


class Another(HookSource):
    """A second maneuver on every hit."""

    __slots__ = ("creature",)

    ID = "test.another"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.creature = owner

    @hook("on_hit")
    def use(self, ctx: HitContext) -> R:
        die = use_maneuver(self.creature)
        if die is None:
            return R.SKIPPED
        ctx.damage.add(dice=die)
        return R.APPLIED


class Paid(HookSource):
    """A maneuver paid for earlier, that claims the next attack as it is declared."""

    __slots__ = ("creature", "waits")

    ID = "test.paid"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.creature = owner
        self.waits = False

    @hook("on_declare_attack")
    def claim(self, ctx: AttackDeclaredContext) -> R:
        if not self.waits:
            return R.SKIPPED
        assert mark_maneuver(self.creature)
        self.waits = False
        return R.APPLIED


@pytest.mark.parametrize(
    ("level", "number"),
    # Four, five from level 7 and six from 15.
    [(3, 4), (6, 4), (7, 5), (14, 5), (15, 6)],
)
def test_the_number_of_dice(level: int, number: int) -> None:
    hero = battle_master(level=level)
    hero.attach(CombatSuperiority(hero))
    assert dice(hero) == number
    assert superiority_die(hero) == Dice(1, 8)


@pytest.mark.parametrize(
    "rest", [RecoveryTrigger.SHORT_REST, RecoveryTrigger.LONG_REST]
)
def test_either_rest_gives_back_all(rest: RecoveryTrigger) -> None:
    hero = battle_master()
    hero.attach(CombatSuperiority(hero))
    # 4 - 3 = 1, then all 4.
    hero.resources.spend(SUPERIORITY, 3)
    assert dice(hero) == 1
    hero.resources.recover(rest)
    assert dice(hero) == 4


def test_a_die_is_expended_until_none_is_left() -> None:
    _, hero, _ = fight()
    # Four at level 5.
    for left in (3, 2, 1, 0):
        assert has_die(hero)
        assert spend_die(hero) == Dice(1, 8)
        assert dice(hero) == left
    assert not has_die(hero)


@pytest.mark.parametrize(
    ("strength", "dexterity", "dc"),
    # 8 + 3 + 3, by either ability, and 8 + 4 + 3 by the better.
    [(16, 10, 14), (10, 16, 14), (16, 18, 15)],
)
def test_the_dc_is_by_the_better_ability(
    strength: int, dexterity: int, dc: int
) -> None:
    assert maneuver_dc(battle_master(strength=strength, dexterity=dexterity)) == dc


def test_one_maneuver_an_attack(strike: Strike) -> None:
    # The save of Trip Attack, which is attached first, on each of two attacks.
    _, hero, foe = fight(TripAttack, rolls=[20, 20])
    hero.attach(Another(hero))
    for left in (3, 2):
        # 5 + 3 = 8, and one die of 4, though both would have one.
        struck = strike(hero, foe, [9, 5, 4])
        assert struck.parts_by_source == {WEAPON: 8, TripAttack.ID: 4}
        assert dice(hero) == left


def test_an_attack_claimed_as_it_is_declared_has_no_other(strike: Strike) -> None:
    _, hero, foe = fight(TripAttack, rolls=[20, 20])
    paid = Paid(hero)
    hero.attach(paid)
    # 5 + 3 = 8 and a die of 4, so the second attack is declared after one that had
    # its maneuver.
    assert strike(hero, foe, [9, 5, 4]).damage_dealt == 12
    paid.waits = True
    # 5 + 3 = 8 alone, and no die expended for it.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert dice(hero) == 3
    # The third is free again: 8 + 4.
    assert strike(hero, foe, [9, 5, 4]).damage_dealt == 12
    assert dice(hero) == 2


def test_no_maneuver_without_a_die_or_without_the_feature(strike: Strike) -> None:
    _, spent, foe = fight(TripAttack)
    spent.resources.spend(SUPERIORITY, 4)
    # 5 + 3 = 8.
    assert strike(spent, foe, [9, 5]).damage_dealt == 8
    # Nothing was used, so the attack may still have one.
    assert mark_maneuver(spent)
    _, hero, foe = fight(TripAttack, superior=False)
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
