"""Fanatical Focus (XPHB 57): "Once per active Rage, if you fail a saving throw, you can
reroll it with a bonus equal to your Rage Damage bonus, and you must use the new
roll."

The Barbarian is level 6 with Strength 16 (+3), 10 in Constitution, and no saving throw
proficiency; its Rage Damage bonus is +2, and +3 from level 9 (XPHB 51). The saves are
against DC 15.
"""

import pytest

from dndsim.conditions.incapacitated import Incapacitated
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.saves import SaveResult, saving_throw
from dndsim.features.classes.barbarian.active_rage import active_rage
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.barbarian.zealot.fanatical_focus import FanaticalFocus
from dndsim.hooks.contexts import SaveResolvedContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, ActionCost, SaveOutcome
from golden_harness import ScriptedRngFactory
from interaction_fixtures import TABLES, Policy, creature


def zealot(
    *, level: int = 6, raging: bool = True, allows: bool = True
) -> tuple[Creature, Rage]:
    hero = creature("Hero", strength=16, level=level, ac=None)
    hero.dispatcher.bind(gate=Policy(allows=allows))
    rage = Rage(hero, tables=TABLES)
    hero.attach(rage)
    hero.attach(FanaticalFocus(hero, tables=TABLES))
    if raging:
        enter(hero, rage)
    return hero, rage


def enter(hero: Creature, rage: Rage) -> None:
    hero.economy.grant(ActionCost.BONUS_ACTION)
    rage.enter().execute(rng=ScriptedRng([]))


def save(
    hero: Creature,
    scripted_rng: ScriptedRngFactory,
    *faces: int,
    ability: Ability = Ability.CONSTITUTION,
) -> SaveResult:
    """A save that rolls every one of `faces`."""
    rng = scripted_rng(faces)
    return saving_throw(hero, ability=ability, dc=15, rng=rng)


@pytest.mark.parametrize(
    ("level", "again", "total", "outcome"),
    [
        (6, 13, 15, SaveOutcome.SUCCESS),
        (6, 12, 14, SaveOutcome.FAILURE),
        (9, 12, 15, SaveOutcome.SUCCESS),
        (6, 1, 3, SaveOutcome.FAILURE),
    ],
)
def test_a_failed_save_is_rolled_again_with_the_bonus(
    scripted_rng: ScriptedRngFactory,
    level: int,
    again: int,
    total: int,
    outcome: SaveOutcome,
) -> None:
    hero, _ = zealot(level=level)
    # 14 fails by 1. 13 + 2 = 15 and 12 + 2 = 14; 12 + 3 = 15 at level 9; and
    # 1 + 2 = 3, worse than the 14, is the roll that counts.
    result = save(hero, scripted_rng, 14, again)
    assert (result.total, result.outcome) == (total, outcome)


def test_once_in_each_rage(scripted_rng: ScriptedRngFactory) -> None:
    hero, rage = zealot()
    # A success, 15, does not use it.
    assert save(hero, scripted_rng, 15).outcome is SaveOutcome.SUCCESS
    # 5 fails; 10 + 2 = 12 fails too, and it is used.
    assert save(hero, scripted_rng, 5, 10).total == 12
    assert save(hero, scripted_rng, 5).total == 5
    # The Rage extended is the same Rage.
    enter(hero, rage)
    assert save(hero, scripted_rng, 5).total == 5
    # Ended, there is none, and a new one has its own.
    gone = Incapacitated(hero)
    hero.effects.apply(gone)
    hero.effects.remove(gone)
    assert active_rage(hero) is None
    assert save(hero, scripted_rng, 5).total == 5
    enter(hero, rage)
    assert save(hero, scripted_rng, 5, 10).total == 12


def test_with_advantage_the_lower_die_is_rolled_again(
    scripted_rng: ScriptedRngFactory,
) -> None:
    hero, _ = zealot()
    # Rage gives a Strength save Advantage: 5 of 3 and 5, 5 + 3 = 8, fails. The 3
    # is rolled again: 12 + 3 + 2 = 17.
    result = save(hero, scripted_rng, 3, 5, 12, ability=Ability.STRENGTH)
    assert (result.total, result.outcome) == (17, SaveOutcome.SUCCESS)


@pytest.mark.parametrize("case", [{"raging": False}, {"allows": False}])
def test_nothing_out_of_a_rage_or_not_wanted(
    scripted_rng: ScriptedRngFactory, case: dict[str, bool]
) -> None:
    hero, _ = zealot(**case)
    # One d20: 5.
    assert save(hero, scripted_rng, 5).total == 5


class Doomed(HookSource):
    """Fails every save by declaration."""

    __slots__ = ()

    ID = "test.doomed"

    @hook("on_save_resolved")
    def doom(self, ctx: SaveResolvedContext) -> R:
        ctx.fail(self.ID)
        return R.APPLIED


def test_not_spent_on_a_failure_no_roll_changes(
    scripted_rng: ScriptedRngFactory,
) -> None:
    hero, _ = zealot()
    doomed = Doomed(hero)
    hero.attach(doomed)
    # 18 would succeed, and is declared a failure: no second d20.
    assert save(hero, scripted_rng, 18).outcome is SaveOutcome.FAILURE
    hero.detach(doomed)
    # Still there for the next: 5, then 13 + 2 = 15.
    assert save(hero, scripted_rng, 5, 13).outcome is SaveOutcome.SUCCESS
