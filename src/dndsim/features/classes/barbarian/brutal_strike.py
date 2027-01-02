"""Brutal Strike (XPHB 53). `brutal_effects.py` is what Hamstring Blow leaves."""

from typing import Any, ClassVar

from dndsim.core.timeline import Duration, Reset
from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.barbarian.brutal_effects import Hamstrung
from dndsim.features.classes.barbarian.reckless import Reckless
from dndsim.features.params import Param
from dndsim.hooks.contexts import (
    AttackDeclaredContext,
    HitContext,
    MoveUpTo,
    Push,
    StraightToward,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules.enums import Ability

__all__ = ["BrutalStrike"]


class BrutalStrike(Feature):
    """1d10 and an effect on the hit of one Strength attack a turn, for the
    Advantage Reckless Attack gives it."""

    __slots__ = ("blow", "follows")

    ID = "barbarian.brutal_strike"
    CLASS = "Barbarian"
    LEVEL = 9
    PARAMS = (
        Param(
            "blow",
            "the Brutal Strike effect",
            options=("none", "forceful", "hamstring"),
            default="hamstring",
        ),
        Param("follow", "whether to walk after a Forceful Blow", default="1"),
    )
    SOURCE_REF = (
        "XPHB 53",
        "If you use Reckless Attack, you can forgo any Advantage on one "
        "Strength-based attack roll of your choice on your turn. The chosen attack "
        "roll mustn't have Disadvantage. If the chosen attack roll hits, the target "
        "takes an extra 1d10 damage of the same type dealt by the weapon or Unarmed "
        "Strike, and you can cause one Brutal Strike effect of your choice. You have "
        "the following effect options. Forceful Blow. The target is pushed 15 feet "
        "straight away from you. You can then move up to half your Speed straight "
        "toward the target without provoking Opportunity Attacks. Hamstring Blow. "
        "The target's Speed is reduced by 15 feet until the start of your next turn. "
        "A target can be affected by only one Hamstring Blow at a time—the most "
        "recent one.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "Disadvantage the target or an onlooker imposes comes after the choice: the "
        "roll is then made with it, its Advantage forgone, and the strike is spent "
        "for nothing, where the rule would not let that roll be chosen "
        "(UNSEEN-DISADVANTAGE)",
    )
    # No profile: a rider on one hit, and no key takes 15 feet off a Speed.
    EXPECTATION = {
        # The trial's one attack a round is the one chosen.
        "hit": lambda at: _hit(at),
        # 1d10, two on a Critical Hit, less what Advantage added to a greatsword's
        # 2d6 + Strength: h - h * h of the hits, and 39/400 for 1/20 Critical Hits.
        "dealt": lambda at: (
            5.5 * (_hit(at) + 1 / 20)
            - (7 + at.strength) * _hit(at) * (1 - _hit(at))
            - 7 * 19 / 400
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        # The effect chosen for the attack under way, `None` for no Brutal Strike.
        self.blow: str | None = None
        self.follows = False

    @hook("on_declare_attack")
    def another(self, ctx: AttackDeclaredContext) -> R:
        """Forgets the attack chosen before this one."""
        if self.blow is None:
            return R.SKIPPED
        self.blow = None
        return R.APPLIED

    # PHASE: LATE, once every handler of the owner's has said what the roll has.
    @hook("on_declare_attack", phase=Phase.LATE, once_per=Reset.OWN_TURN, gate=ID)
    def forgo(self, ctx: AttackDeclaredContext) -> R:
        """Chooses this attack roll. Reckless Attack has given it Advantage, so
        one without has Disadvantage too."""
        me = self.creature
        if not me.on_own_turn or ctx.ability is not Ability.STRENGTH:
            return R.SKIPPED
        if not (Reckless.used_by(me, ctx) and ctx.had_advantage):
            return R.SKIPPED
        ctx.forbid_advantage()
        self.blow, self.follows = ctx.choices["blow"], bool(ctx.choices["follow"])
        return R.APPLIED

    @hook("on_hit")
    def strike(self, ctx: HitContext) -> R:
        """Deals the damage and causes the effect."""
        if self.blow is None or ctx.attack.had_disadvantage:
            return R.SKIPPED
        me, target = self.creature, ctx.defender
        ctx.damage.add(dice="1d10")
        if self.blow == "forceful":
            ctx.follow_up(Push(target, me, 15))
            if self.follows:
                ctx.follow_up(MoveUpTo(me, me.speed_ft // 2, StraightToward(target)))
        elif self.blow == "hamstring":
            until = Duration.until_start_of_next_turn_of(me.initiative)
            ctx.apply_effect(target, Hamstrung(target, duration=until, caster=me))
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20
