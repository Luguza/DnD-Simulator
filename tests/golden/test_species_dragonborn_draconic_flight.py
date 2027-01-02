"""Draconic Flight (XPHB 187): "As a Bonus Action, you sprout spectral wings on your
back that last for 10 minutes or until you retract the wings (no action required) or
have the Incapacitated condition. During that time, you have a Fly Speed equal to your
Speed. [...] Once you use this trait, you can't use it again until you finish a
Long Rest."

The Dragonborn has a Speed of 30 feet.
"""

from dndsim.conditions.grappled import Grappled
from dndsim.conditions.stunned import Stunned
from dndsim.core.timeline import TimeKey, TurnPhase
from dndsim.features.species.dragonborn.draconic_flight import DraconicFlight
from dndsim.rules.enums import ActionCost, RecoveryTrigger
from monk_fixtures import begin, fight, take

ID = DraconicFlight.ID


def test_a_bonus_action_gives_a_fly_speed() -> None:
    world, hero, foe = fight(DraconicFlight)
    assert hero.fly_speed_ft == 0
    assert take(world, hero, ID)
    # Its 30.
    assert hero.fly_speed_ft == 30
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    hero.effects.apply(Grappled(hero, caster=foe))
    # Equal to a Speed of 0.
    assert hero.fly_speed_ft == 0


def test_once_until_a_long_rest() -> None:
    world, hero, _ = fight(DraconicFlight)
    take(world, hero, ID)
    begin(world, hero, 2)
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert not take(world, hero, ID)
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert take(world, hero, ID)


def test_incapacitated_ends_it() -> None:
    world, hero, foe = fight(DraconicFlight)
    take(world, hero, ID)
    stunned = Stunned(hero, caster=foe)
    hero.effects.apply(stunned)
    hero.effects.remove(stunned)
    assert hero.fly_speed_ft == 0


def test_another_condition_does_not() -> None:
    world, hero, foe = fight(DraconicFlight)
    take(world, hero, ID)
    held = Grappled(hero, caster=foe)
    hero.effects.apply(held)
    hero.effects.remove(held)
    # 30 again.
    assert hero.fly_speed_ft == 30


def test_it_lasts_10_minutes() -> None:
    world, hero, _ = fight(DraconicFlight)
    take(world, hero, ID)
    world.clock.expire_after(TimeKey(100, hero.initiative, TurnPhase.END))
    # 30 through the 100 rounds of 10 minutes.
    assert hero.fly_speed_ft == 30
    world.clock.expire_before(TimeKey(101, hero.initiative, TurnPhase.START))
    assert hero.fly_speed_ft == 0
