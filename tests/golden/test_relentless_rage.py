"""Relentless Rage (XPHB 53): "If you drop to 0 Hit Points while your Rage is active
and don't die outright, you can make a DC 10 Constitution saving throw. If you
succeed, your Hit Points instead change to a number equal to twice your Barbarian
level. Each time you use this feature after the first, the DC increases by 5. When you
finish a Short or Long Rest, the DC resets to 10."

The Barbarian is level 11 with 60 hit points and Constitution 10 (+0). Fire is not
resisted in a Rage. The saves are the world's dice.
"""

import pytest
from mastery_fixtures import HERO, seated

from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.damage import resolve_damage
from dndsim.features.classes.barbarian.relentless_rage import RelentlessRage
from dndsim.hooks.contexts import ReducedToZeroContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Condition, DamageType, RecoveryTrigger
from interaction_fixtures import creature, rage, raging


class Endures(HookSource):
    """Stays up at 1 hit point."""

    ID = "test.endures"

    @hook("on_reduced_to_zero")
    def endure(self, ctx: ReducedToZeroContext) -> R:
        ctx.prevent(self.ID)
        return R.APPLIED


def barbarian(
    *saves: int, enraged: bool = True, endures: bool = False
) -> tuple[Creature, ScriptedRng]:
    hero = creature("Barbarian", strength=16, ac=None, level=11, player_character=True)
    hero.initiative = HERO
    rng = ScriptedRng(saves)
    seated([hero], [creature("Foe", cell=1)], rng)
    if enraged:
        rage(hero)
    if endures:
        hero.attach(Endures(hero))
    hero.attach(RelentlessRage(hero))
    return hero, rng


def burn(hero: Creature, amount: int) -> None:
    resolve_damage(hero, {DamageType.FIRE: amount}, rng=ScriptedRng([]))


def test_a_success_leaves_twice_the_level() -> None:
    hero, rng = barbarian(10)
    # 10 + 0 meets DC 10: 2 * 11 = 22 hit points, and the Rage goes on.
    burn(hero, 60)
    assert hero.hp == 22
    assert rng.exhausted
    assert raging(hero)
    assert not hero.conditions


def test_a_failure_drops_the_barbarian() -> None:
    hero, _ = barbarian(9)
    # 9 misses DC 10.
    burn(hero, 60)
    assert hero.hp == 0
    assert hero.has_condition(Condition.UNCONSCIOUS)
    assert not raging(hero)


def test_each_use_raises_the_dc_by_5() -> None:
    hero, rng = barbarian(10, 15, 19)
    # 10 meets DC 10 and 15 meets DC 15; 19 misses DC 20.
    burn(hero, 60)
    burn(hero, 22)
    assert hero.hp == 22
    burn(hero, 22)
    assert hero.hp == 0
    assert rng.exhausted


@pytest.mark.parametrize(
    "rest", [RecoveryTrigger.SHORT_REST, RecoveryTrigger.LONG_REST]
)
def test_a_rest_puts_the_dc_back_to_10(rest: RecoveryTrigger) -> None:
    hero, _ = barbarian(10, 15, 10, 14)
    burn(hero, 60)
    burn(hero, 22)
    hero.resources.recover(rest)
    # 10 meets DC 10 again, and 14 misses DC 15.
    burn(hero, 22)
    assert hero.hp == 22
    burn(hero, 22)
    assert hero.hp == 0


def test_dying_outright_is_not_prevented() -> None:
    # 60 left over past 0 is the hit point maximum: dead, and no save.
    hero, _ = barbarian()
    burn(hero, 120)
    assert hero.dead
    # 59 left over is not: 10 meets DC 10.
    hero, _ = barbarian(10)
    burn(hero, 119)
    assert hero.hp == 22


def test_nothing_without_a_rage() -> None:
    # No save is rolled.
    hero, _ = barbarian(enraged=False)
    burn(hero, 60)
    assert hero.hp == 0


def test_one_kept_up_already_does_not_use_it() -> None:
    hero, rng = barbarian(10, endures=True)
    # At 1 hit point it has not dropped to 0: no save, and the DC stays 10.
    burn(hero, 60)
    assert hero.hp == 1
    assert not rng.exhausted
