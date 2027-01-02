"""Shield Master, a General feat (XPHB 207)."""

from typing import Any, ClassVar

from dndsim.core.timeline import Duration, Reset
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.saves import save_dc
from dndsim.features.base import Feature
from dndsim.features.feats.shield_bash import bash_save
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import AttackResolvedContext, SaveResolvedContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules.enums import Ability, ActionCost, Condition, DamageShare

__all__ = ["ShieldMaster"]


class ShieldMaster(Feature):
    """A Strength save against a push or Prone on a melee hit, and a Reaction that
    leaves nothing of a halved Dexterity save's damage. The Builder applies the
    Ability Score Increase."""

    __slots__ = ()

    ID = "feat.shield_master"
    INTERPOSE: ClassVar[str] = "feat.shield_master_interpose"
    PARAMS = (
        Param(
            "bash",
            "what failing the save against Shield Bash does: Prone, or a push",
            options=("prone", "push"),
            default="prone",
        ),
    )
    SOURCE_REF = (
        "XPHB 207",
        "Ability Score Increase. Increase your Strength score by 1, to a maximum of "
        "20. Shield Bash. If you attack a creature within 5 feet of you as part of the "
        "Attack action and hit with a Melee weapon, you can immediately bash the "
        "target with your Shield if it's equipped, forcing the target to make a "
        "Strength saving throw (DC 8 plus your Strength modifier and Proficiency "
        "Bonus). On a failed save, you either push the target 5 feet from you or "
        "cause it to have the Prone condition (your choice). You can use this benefit "
        "only once on each of your turns. Interpose Shield. If you're subjected to an "
        "effect that allows you to make a Dexterity saving throw to take only half "
        "damage, you can take a Reaction to take no damage if you succeed on the "
        "saving throw and are holding a Shield.",
    )
    # Prone lasts until the target stands up, which no key says: until your next
    # turn, for one that stands on its own. `advantage_against` is for attackers
    # within 5 feet; those farther off have Disadvantage, which no key says either,
    # nor where a target that is pushed stands. Its own attacks have Disadvantage
    # only while it does not stand, so that is not claimed. Nor is Interpose Shield:
    # no key is the damage of a save.
    DEBUFF_PROFILE = Perturbation(
        advantage_against=True,
        targets="target",
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
        save=lambda f: Save(Ability.STRENGTH, save_dc(f.creature, Ability.STRENGTH)),
    )
    EXPECTATION = {
        "foe_save_failed": lambda at: _fail(at),
        # The foe stands up on its own turn, so only the ally's one attack, with the
        # foe's bonus and dice, has Advantage.
        "dealt": lambda at: (
            (21 - at.target_ac + at.strength + at.proficiency)
            / 20
            * _fail(at)
            * _gain(at)
        ),
    }

    @hook("on_attack_resolved", once_per=Reset.OWN_TURN, gate=ID)
    def shield_bash(self, ctx: AttackResolvedContext) -> R:
        """Forces the save, unless the hit killed the target, or the one to be knocked
        down is down."""
        me, target, weapon = self.creature, ctx.defender, ctx.weapon
        if not (ctx.outcome.is_hit and isinstance(target, Creature)) or target.dead:
            return R.SKIPPED
        if weapon is None or weapon.ranged or weapon == UNARMED_STRIKE:
            return R.SKIPPED
        if not (me.shield and me.on_own_turn and ctx.attack.attack_action):
            return R.SKIPPED
        falls = ctx.choices["bash"] == "prone"
        if me.distance_to(target) > 5 or (
            falls and target.has_condition(Condition.PRONE)
        ):
            return R.SKIPPED
        ctx.follow_up(bash_save(self.ID, me, target, falls=falls))
        return R.APPLIED

    # PHASE: it is taken on a success, which a changed roll may yet give or undo.
    # After what leaves none of the damage for nothing.
    @hook(
        "on_save_resolved",
        phase=Phase.LATE,
        order=3,
        costs=ActionCost.REACTION,
        gate=INTERPOSE,
    )
    def interpose_shield(self, ctx: SaveResolvedContext) -> R:
        """Interpose Shield, on a success that would leave half."""
        if ctx.ability is not Ability.DEXTERITY or not ctx.succeeded:
            return R.SKIPPED
        if ctx.damage_share is not DamageShare.HALF or not self.creature.shield:
            return R.SKIPPED
        ctx.take_none_on_success(self.ID)
        return R.APPLIED


def _fail(at: Any) -> float:
    return float(7 + at.strength + at.proficiency - at.foe_saves["strength"]) / 20


def _gain(at: Any) -> float:
    """What Advantage adds to the ally's attack: h - h * h of its hits, and 39/400
    for 1/20 of its Critical Hits' second dice."""
    hit, dice = (21 - at.target_ac + at.foe_to_hit) / 20, 3.5 * at.foe_dice
    return float((dice + at.foe_flat) * hit * (1 - hit) + dice * 19 / 400)
