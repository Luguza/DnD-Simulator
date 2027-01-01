"""Brave (XPHB 193): "You have Advantage on saving throws you make to avoid or end the
Frightened condition."

The Halfling has 10 in every score and no saving throw proficiency. The saves are Wisdom
ones against DC 12.
"""

from gate_fixtures import hero_of
from mastery_fixtures import HERO, seated

from dndsim.conditions.charmed import Charmed
from dndsim.conditions.frightened import Frightened
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import RepeatSave
from dndsim.engine.saves import saving_throw
from dndsim.engine.turn import take_turn
from dndsim.features.species.halfling.brave import Brave
from dndsim.hooks.contexts import Against
from dndsim.rules.enums import Ability, Condition, SaveOutcome, SaveRepeat
from golden_harness import ScriptedRngFactory
from interaction_fixtures import dummy


def halfling() -> Creature:
    hero = hero_of(5)
    hero.attach(Brave(hero))
    return hero


def save(rng: ScriptedRngFactory, against: Against, *d20s: int) -> SaveOutcome:
    rolled = rng(d20s)
    result = saving_throw(
        halfling(), ability=Ability.WISDOM, dc=12, rng=rolled, against=against
    )
    assert rolled.exhausted
    return result.outcome


def test_advantage_to_avoid_it(scripted_rng: ScriptedRngFactory) -> None:
    fear = Against("test.fear", Frightened.CONDITIONS)
    # The better of 3 and 12; and 11 twice is not enough.
    assert save(scripted_rng, fear, 3, 12) is SaveOutcome.SUCCESS
    assert save(scripted_rng, fear, 11, 11) is SaveOutcome.FAILURE


def test_on_no_other_save(scripted_rng: ScriptedRngFactory) -> None:
    charm = Against("test.charm", Charmed.CONDITIONS)
    # One d20 each.
    assert save(scripted_rng, charm, 3) is SaveOutcome.FAILURE
    assert save(scripted_rng, Against(), 3) is SaveOutcome.FAILURE


class _Waits:
    def choose(self, actor: Creature, offers: object) -> None:
        return None


def test_advantage_to_end_it() -> None:
    hero, foe = halfling(), dummy()
    world = seated([hero], [foe])
    world.clock.expire_before(TimeKey(1, HERO, TurnPhase.START))
    repeat = RepeatSave(Ability.WISDOM, 12, SaveRepeat.TURN_END)
    hero.effects.apply(Frightened(hero, caster=foe, repeat_save=repeat))
    rng = ScriptedRng([3, 12])
    # At the end of its turn, the better of 3 and 12.
    take_turn(world, hero, 1, policy=_Waits(), rng=rng)
    assert rng.exhausted
    assert not hero.has_condition(Condition.FRIGHTENED)
