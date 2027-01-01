"""Open Hand Technique (XPHB 107). `addled.py` is what Addle leaves."""

from typing import Any

from dndsim.conditions.prone import Prone
from dndsim.core.timeline import Duration
from dndsim.features.base import Feature
from dndsim.features.classes.monk.flurry_of_blows import of_a_flurry
from dndsim.features.classes.monk.focus import focus_dc
from dndsim.features.classes.monk.open_hand.addled import Addled
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import Against, ForceSave, GiveEffect, HitContext, Push
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import CELL_SIZE_FT
from dndsim.rules.enums import Ability, Condition

__all__ = ["OpenHandTechnique"]


class OpenHandTechnique(Feature):
    """Addle, Push or Topple on each hit of a Flurry of Blows."""

    __slots__ = ()

    ID = "monk.open_hand.open_hand_technique"
    CLASS = "Monk"
    SUBCLASS = "Open Hand"
    LEVEL = 3
    PARAMS = (
        Param(
            "effect",
            "what a hit imposes; to topple one that is Prone is nothing",
            options=("addle", "push", "topple"),
            default="topple",
        ),
        Param("feet", "how far to push, up to 15 feet", default="15"),
    )
    SOURCE_REF = (
        "XPHB 107, 101",
        "Whenever you hit a creature with an attack granted by your Flurry of Blows, "
        "you can impose one of the following effects on that target. Addle. The target "
        "can't make Opportunity Attacks until the start of its next turn. Push. The "
        "target must succeed on a Strength saving throw or be pushed up to 15 feet "
        "away from you. Topple. The target must succeed on a Dexterity saving throw or "
        "have the Prone condition. Monk's Focus. Some features that use Focus Points "
        "require your target to make a saving throw. The save DC equals 8 plus your "
        "Wisdom modifier and Proficiency Bonus.",
    )
    # Topple's: no key is where a creature stands, or an Opportunity Attack. Prone
    # lasts until the target stands up, which no key says: until your next turn, for
    # one that stands on its own. `advantage_against` is for attackers within 5 feet;
    # those farther off have Disadvantage, which no key says either. Its own attacks
    # have Disadvantage only while it does not stand, so that is not claimed.
    DEBUFF_PROFILE = Perturbation(
        advantage_against=True,
        targets="target",
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
        save=lambda f: Save(Ability.DEXTERITY, focus_dc(f.creature)),
    )
    EXPECTATION = {
        "foe_save_failed": lambda at: _fail(at),
        "dealt": lambda at: _toppled(at),
    }

    @hook("on_hit", gate=ID)
    def impose(self, ctx: HitContext) -> R:
        """Addles the target, or forces the save once the damage is dealt."""
        me, foe, effect = self.creature, ctx.defender, ctx.choices["effect"]
        if not of_a_flurry(me, ctx.attack):
            return R.SKIPPED
        if effect == "addle":
            return self._addle(ctx)
        push, feet = effect == "push", min(int(ctx.choices["feet"]), 15)
        idle = feet < CELL_SIZE_FT if push else foe.has_condition(Condition.PRONE)
        if idle:
            return R.SKIPPED
        ctx.follow_up(
            ForceSave(
                (foe,),
                Ability.STRENGTH if push else Ability.DEXTERITY,
                focus_dc(me),
                me,
                against=Against(self.ID, frozenset() if push else Prone.CONDITIONS),
                on_failure=lambda one: (
                    Push(one, me, feet) if push else GiveEffect(one, Prone(one)),
                ),
            )
        )
        return R.APPLIED

    def _addle(self, ctx: HitContext) -> R:
        foe = ctx.defender
        until = Duration.until_start_of_next_turn_of(foe.initiative)
        ctx.apply_effect(foe, Addled(foe, duration=until, caster=self.owner))
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _fail(at: Any) -> float:
    return float(7 + at.wisdom + at.proficiency - at.foe_saves["dexterity"]) / 20


def _toppled(at: Any) -> float:
    """What Advantage adds to the second strike, the attack of the action and the
    ally's, the foe being Prone by then or not. It stands up on its own turn. A strike
    deals 1 and Strength, with no die to double."""
    hit, fail, ally = _hit(at), _fail(at), (21 - at.target_ac + at.foe_to_hit) / 20
    first = hit * fail
    both = first + (1 - first) * first
    strikes = (first + both) * hit * (1 - hit) * (1 + at.strength)
    dice = 3.5 * at.foe_dice
    gain = (dice + at.foe_flat) * ally * (1 - ally) + dice * 19 / 400
    return float(strikes + both * gain)
