"""Alert (XPHB 200): "Initiative Proficiency. When you roll Initiative, you can add
your Proficiency Bonus to the roll."

The Proficiency Bonus is +3 at level 5 and +4 at level 9.
"""

import pytest
from gate_fixtures import arm, hero_of
from mastery_fixtures import seated

from dndsim.engine.turn import roll_initiative
from dndsim.features.feats.alert import Alert
from golden_harness import ScriptedRngFactory
from interaction_fixtures import dummy


@pytest.mark.parametrize(
    ("level", "total"),
    [
        (5, 15),  # 10 + 2 + 3
        (9, 16),  # 10 + 2 + 4
    ],
)
def test_the_proficiency_bonus_on_initiative(
    scripted_rng: ScriptedRngFactory, level: int, total: int
) -> None:
    hero = hero_of(level, dexterity=14)
    arm(hero, seated([hero], [dummy()]), [], Alert)
    # A 10, and the tiebreak's 1.
    rng = scripted_rng([10, 1])
    assert roll_initiative(hero, rng=rng).initiative == total
    assert rng.exhausted


def test_nobody_else_s(scripted_rng: ScriptedRngFactory) -> None:
    hero, foe = hero_of(5), dummy()
    arm(hero, seated([hero], [foe]), [], Alert)
    # 10 + 0.
    assert roll_initiative(foe, rng=scripted_rng([10, 1])).initiative == 10
