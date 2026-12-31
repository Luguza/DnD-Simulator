"""Goading Attack, a Battle Master maneuver (XPHB 95)."""

from typing import Any, ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.effects import Effect, Stacking
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    maneuver_dc,
    use_maneuver,
)
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import (
    Against,
    AttackDeclaredContext,
    ForceSave,
    GiveEffect,
    HitContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["Goaded", "GoadingAttack"]


class Goaded(Effect):
    """Disadvantage on its owner's attack rolls against anybody but its `caster`."""

    __slots__ = ()

    ID = "maneuver.goaded"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 95",
        "The target must succeed on a Wisdom saving throw or have Disadvantage on "
        "attack rolls against targets other than you until the end of your next turn.",
    )
    STACKING = Stacking.UNIQUE_PER_SOURCE

    @hook("on_declare_attack")
    def disadvantage(self, ctx: AttackDeclaredContext) -> R:
        """Imposes it."""
        if ctx.defender is self.caster:
            return R.SKIPPED
        ctx.impose_disadvantage(self.name)
        return R.APPLIED


class GoadingAttack(Feature):
    """A Superiority Die of damage on a hit, and a Wisdom save against `Goaded`."""

    __slots__ = ()

    ID = "maneuver.goading_attack"
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 95, 93",
        "When you hit a creature with an attack roll, you can expend one Superiority "
        "Die to attempt to goad the target into attacking you. Add the Superiority "
        "Die to the attack's damage roll. The target must succeed on a Wisdom saving "
        "throw or have Disadvantage on attack rolls against targets other than you "
        "until the end of your next turn. Combat Superiority. You can use only one "
        "maneuver per attack. You have four Superiority Dice, which are d8. If a "
        "maneuver requires a saving throw, the DC equals 8 plus your Strength or "
        "Dexterity modifier (your choice) and Proficiency Bonus.",
    )
    # No key says that its attacks on the owner are spared, nor the die on the one hit.
    DEBUFF_PROFILE = Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=lambda f: Duration.until_end_of_next_turn_of(f.creature.initiative),
        save=lambda f: Save(Ability.WISDOM, maneuver_dc(f.creature)),
    )
    EXPECTATION = {
        "foe_save_failed": lambda at: _fail(at),
        # 1d8, two on a Critical Hit.
        "dealt": lambda at: 4.5 * (_hit(at) + 1 / 20),
        # Of the foe's four attacks on its one turn before the end of the owner's
        # next, the two on the ally, who has the foe's Armor Class.
        "taken": lambda at: -2 * _hit(at) * _fail(at) * _kept_off(at, at.target_ac),
    }

    @hook("on_hit", gate=ID)
    def goad(self, ctx: HitContext) -> R:
        """Adds the die, and forces the save once the damage is dealt."""
        me = self.creature
        die = use_maneuver(me)
        if die is None:
            return R.SKIPPED
        ctx.damage.add(dice=die)
        goaded = Goaded(
            ctx.defender,
            duration=Duration.until_end_of_next_turn_of(me.initiative),
            caster=self.owner,
        )
        ctx.follow_up(
            ForceSave(
                (ctx.defender,),
                Ability.WISDOM,
                maneuver_dc(me),
                self.owner,
                against=Against(self.ID),
                on_failure=lambda target: (GiveEffect(target, goaded),),
            )
        )
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _fail(at: Any) -> float:
    """A d20 and the foe's bonus under 8, the better ability and proficiency."""
    better = max(at.strength, at.dexterity)
    return float(7 + better + at.proficiency - at.foe_saves["wisdom"]) / 20


def _foe_hit(at: Any, ac: int) -> float:
    return float(21 - ac + at.foe_to_hit) / 20


def _kept_off(at: Any, ac: int) -> float:
    """What Disadvantage takes from one attack's damage: h - h * h of its hits, and
    the second dice of 1/20 - 1/400 Critical Hits."""
    hit, dice = _foe_hit(at, ac), 3.5 * at.foe_dice
    return float(hit * (1 - hit) * (dice + at.foe_flat) + dice * 19 / 400)
