"""Relentless Endurance (XPHB 195): "When you are reduced to 0 Hit Points but not killed
outright, you can drop to 1 Hit Point instead. Once you use this trait, you can't do so
again until you finish a Long Rest."

The Orc has 60 hit points. Damage left over at 0 that is its maximum kills it outright
(XPHB, "Dropping to 0 Hit Points").
"""

from gate_fixtures import arm, hero_of
from mastery_fixtures import seated

from dndsim.apl.apl import Entry
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.damage import resolve_damage
from dndsim.features.species.orc.relentless_endurance import RelentlessEndurance
from dndsim.hooks.contexts import ReducedToZeroContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Condition, DamageType, RecoveryTrigger
from interaction_fixtures import dummy


class Endures(HookSource):
    """Stays up at 7 hit points for nothing."""

    ID = "test.endures"

    @hook("on_reduced_to_zero")
    def endure(self, ctx: ReducedToZeroContext) -> R:
        ctx.prevent(self.ID, hit_points=7)
        return R.APPLIED


def orc(*, declines: bool = False) -> Creature:
    hero = hero_of(5)
    world = seated([hero], [dummy()])
    entries = [] if declines else [Entry(RelentlessEndurance.ID)]
    arm(hero, world, entries, RelentlessEndurance)
    return hero


def burn(hero: Creature, amount: int) -> None:
    resolve_damage(hero, {DamageType.FIRE: amount}, rng=ScriptedRng([]))


def ready(hero: Creature) -> bool:
    return hero.resources.can_spend(RelentlessEndurance.ID)


def test_at_1_once_until_a_long_rest() -> None:
    hero = orc()
    burn(hero, 60)
    assert hero.hp == 1
    assert not hero.conditions
    assert not ready(hero)
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert not ready(hero)
    burn(hero, 1)
    assert hero.hp == 0
    assert hero.has_condition(Condition.UNCONSCIOUS)
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert ready(hero)


def test_not_when_killed_outright() -> None:
    hero = orc()
    # 120 - 60 = 60 left over.
    burn(hero, 120)
    assert hero.dead
    hero = orc()
    # 59 left over.
    burn(hero, 119)
    assert hero.hp == 1


def test_not_above_0_nor_when_declined() -> None:
    hero = orc()
    # 60 - 59.
    burn(hero, 59)
    assert hero.hp == 1
    assert ready(hero)
    hero = orc(declines=True)
    burn(hero, 60)
    assert hero.hp == 0
    assert ready(hero)


def test_not_spent_on_one_kept_up_already() -> None:
    hero = orc()
    # Attached after it, and answering first.
    hero.attach(Endures(hero))
    burn(hero, 60)
    # Those 7.
    assert hero.hp == 7
    assert ready(hero)
