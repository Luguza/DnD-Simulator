"""Divine Fury (XPHB 57)."""

from dndsim.core.timeline import Reset
from dndsim.features.base import Feature
from dndsim.features.classes.barbarian.active_rage import active_rage
from dndsim.features.params import Param
from dndsim.hooks.contexts import HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import DamageType

__all__ = ["DivineFury"]


class DivineFury(Feature):
    """1d6 and half the Barbarian level on the first hit of each of the owner's
    turns in a Rage."""

    __slots__ = ()

    ID = "barbarian.zealot.divine_fury"
    CLASS = "Barbarian"
    SUBCLASS = "Zealot"
    LEVEL = 3
    PARAMS = (
        Param(
            "type",
            "what the extra damage is; with no entry it is radiant",
            options=("radiant", "necrotic"),
            default="radiant",
        ),
    )
    SOURCE_REF = (
        "XPHB 57",
        "You can channel divine power into your strikes. On each of your turns "
        "while your Rage is active, the first creature you hit with a weapon or an "
        "Unarmed Strike takes extra damage equal to 1d6 plus half your Barbarian "
        "level (round down). The extra damage is Necrotic or Radiant; you choose "
        "the type each time you deal the damage.",
    )
    # No profile: a rider on one hit.
    EXPECTATION = {
        # On the one attack a turn; a Critical Hit, 1 in 20, has another d6.
        "dealt": lambda at: (
            (3.5 + at.level // 2)
            * (21 - at.target_ac + at.strength + at.proficiency)
            / 20
            + 3.5 / 20
        ),
    }

    @hook("on_hit", once_per=Reset.OWN_TURN)
    def fury(self, ctx: HitContext) -> R:
        """Adds the damage, which nobody refuses, as Radiant."""
        if ctx.weapon is None or not self.creature.on_own_turn:
            return R.SKIPPED
        if active_rage(self.creature) is None:
            return R.SKIPPED
        half = self.creature.stats.level // 2
        ctx.damage.add(dice="1d6", flat=half, damage_type=DamageType.RADIANT)
        return R.APPLIED

    @hook("on_hit", order=1, gate=ID)
    def choose_type(self, ctx: HitContext) -> R:
        """Makes it Necrotic where the policy says so."""
        added = [part for part in ctx.damage.parts if part.source == self.ID]
        if not added or ctx.choices["type"] == DamageType.RADIANT.value:
            return R.SKIPPED
        ctx.damage.retype(DamageType.NECROTIC, added[0])
        return R.APPLIED
