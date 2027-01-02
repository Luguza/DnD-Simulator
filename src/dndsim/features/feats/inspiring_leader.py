"""Inspiring Leader, a General feat (XPHB 204)."""

from typing import ClassVar, Final

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.hooks.contexts import Amount, EncounterContext, GiveTempHp, RestContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["InspiringLeader"]

_WITNESSES: Final = 6


class InspiringLeader(Feature):
    """Temporary Hit Points for the owner and its allies, from the start of the first
    fight after a rest. It starts as after a Long Rest."""

    __slots__ = ("_rested",)

    ID = "feat.inspiring_leader"
    RAISED_BY = "Inspiring Leader"
    SOURCE_REF = (
        "XPHB 204",
        "Bolstering Performance. When you finish a Short or Long Rest, you can give "
        "an inspiring performance: a speech, song, or dance. When you do so, choose "
        "up to six allies (which can include yourself) within 30 feet of yourself who "
        "witness the performance. The chosen creatures each gain Temporary Hit Points "
        "equal to your character level plus the modifier of the ability you increased "
        "with this feat.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "nobody chooses between more than six: the owner and the first five allies "
        "seated have the Temporary Hit Points (UNASKED)",
        "every ally is taken to have witnessed it within 30 feet, and the Temporary "
        "Hit Points are given as the next fight begins: a rest knows nobody but who "
        "rests",
    )
    # No profile: no key is Temporary Hit Points.
    EXPECTATION = "Temporary Hit Points: no measure counts them"

    def __init__(
        self,
        owner: Creature,
        *,
        tables: Tables = NO_TABLES,
        raised: Ability | None = None,
    ) -> None:
        super().__init__(owner, tables=tables, raised=raised)
        self._rested = True

    @hook("on_encounter_start")
    def perform(self, ctx: EncounterContext) -> R:
        """Gives what the performance after the last rest gave, once. Nobody at 0 Hit
        Points witnessed it."""
        if not self._rested:
            return R.SKIPPED
        self._rested = False
        me = self.creature
        allies = [one for one in ctx.combatants if me.is_ally_of(one) and one.hp > 0]
        amount = Amount(flat=me.level + me.modifier(self.raised))
        for one in (me, *allies)[:_WITNESSES]:
            ctx.follow_up(GiveTempHp(one, amount))
        return R.APPLIED

    @hook("on_short_rest")
    def short_rest(self, ctx: RestContext) -> R:
        """Lets it perform again."""
        return self._rest()

    @hook("on_long_rest")
    def long_rest(self, ctx: RestContext) -> R:
        """The same."""
        return self._rest()

    def _rest(self) -> R:
        if self._rested:
            return R.SKIPPED
        self._rested = True
        return R.APPLIED
