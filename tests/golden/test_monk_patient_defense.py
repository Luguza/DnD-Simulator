"""Patient Defense (XPHB 101): "You can take the Disengage action as a Bonus Action.
Alternatively, you can expend 1 Focus Point to take both the Disengage and the Dodge
actions as a Bonus Action."

The Monk of `monk_fixtures.py` has AC 10 + 3 = 13 and five Focus Points; the foe's
Unarmed Strike is at +3, so it hits with a 10, for 1.
"""

from dndsim.actions.disengage import disengaged
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.classes.monk.patient_defense import (
    FocusedDefense,
    PatientDefense,
    PatientDisengage,
)
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import ActionContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import ActionCost, ActionKind, Outcome
from golden_harness import Strike
from monk_fixtures import HERO, begin, fight, points, take


class Actions(HookSource):
    """Lists the actions its owner takes."""

    ID = "test.actions"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.taken: set[ActionKind | None] = set()

    @hook("on_action_taken")
    def saw(self, ctx: ActionContext) -> R:
        self.taken.add(ctx.kind)
        return R.SKIPPED


def test_the_free_one_is_a_disengage_for_the_bonus_action(strike: Strike) -> None:
    world, hero, foe = fight(PatientDefense)
    assert take(world, hero, PatientDisengage.ID)
    assert disengaged(hero)
    assert points(hero) == 5  # None spent of the five.
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    # One d20, no Dodge: 10 + 3 = 13 hits.
    assert strike(foe, hero, [10], weapon=UNARMED_STRIKE).outcome is Outcome.HIT


def test_for_a_point_it_dodges_too(strike: Strike) -> None:
    world, hero, foe = fight(PatientDefense)
    assert take(world, hero, FocusedDefense.ID)
    assert disengaged(hero)
    # 5 - 1.
    assert points(hero) == 4
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    # The lower of 15 and 9: 9 + 3 = 12 misses 13.
    struck = strike(foe, hero, [15, 9], weapon=UNARMED_STRIKE)
    assert struck.outcome is Outcome.MISS
    # Until the start of its next turn: one d20 again.
    begin(world, hero, 2)
    assert strike(foe, hero, [10], weapon=UNARMED_STRIKE).outcome is Outcome.HIT


def test_both_are_seen_as_the_actions_they_are() -> None:
    world, hero, _ = fight(PatientDefense)
    seen = Actions(hero)
    hero.attach(seen)
    take(world, hero, FocusedDefense.ID)
    assert seen.taken == {ActionKind.DISENGAGE, ActionKind.DODGE}


def test_no_point_is_paid_for_what_it_has() -> None:
    world, hero, _ = fight(PatientDefense)
    take(world, hero, FocusedDefense.ID)
    hero.economy.grant(ActionCost.BONUS_ACTION)
    assert not take(world, hero, FocusedDefense.ID)
    # 5 - 1.
    assert points(hero) == 4


def test_without_a_point_only_the_free_one() -> None:
    world, hero, _ = fight(PatientDefense)
    hero.resources.spend("monk.monks_focus", 5)
    assert not take(world, hero, FocusedDefense.ID)
    assert take(world, hero, PatientDisengage.ID)


def test_the_profile() -> None:
    _, hero, _ = fight()
    assert PatientDefense.BUFF_PROFILE.of(PatientDefense(hero)) == Perturbation(
        their_disadvantage=True, duration=Duration.until_start_of_next_turn_of(HERO)
    )
