"""What Rage of the Wilds leaves on the Barbarian, one state for each animal, until
the Rage it was chosen for ends (XPHB 55)."""

from typing import ClassVar, Final

from dndsim.creatures.effects import Effect
from dndsim.hooks.contexts import (
    AttackDeclaredContext,
    IncomingDamageContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import DamageType

__all__ = ["BEAR_RESISTS", "Bear", "Eagle", "Wolf"]

BEAR_RESISTS: Final = tuple(
    each
    for each in DamageType
    if each
    not in (
        DamageType.FORCE,
        DamageType.NECROTIC,
        DamageType.PSYCHIC,
        DamageType.RADIANT,
    )
)


class Bear(Effect):
    """Resistance to `BEAR_RESISTS`."""

    __slots__ = ()

    ID = "barbarian.wild_heart.bear"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 55",
        "Bear. While your Rage is active, you have Resistance to every damage type "
        "except Force, Necrotic, Psychic, and Radiant.",
    )

    @hook("on_incoming_damage")
    def resistance(self, ctx: IncomingDamageContext) -> R:
        """Bear."""
        for damage_type in BEAR_RESISTS:
            ctx.add_resistance(damage_type)
        return R.APPLIED


class Eagle(Effect):
    """Lets its owner take `EagleRush`, which asks whether it is held."""

    __slots__ = ()

    ID = "barbarian.wild_heart.eagle"


class Wolf(Effect):
    """Advantage for its owner's allies against the enemies beside it."""

    __slots__ = ()

    ID = "barbarian.wild_heart.wolf"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 55",
        "Wolf. While your Rage is active, your allies have Advantage on attack "
        "rolls against any enemy of yours within 5 feet of you.",
    )

    @hook("on_observed_attack_declared")
    def pack(self, ctx: AttackDeclaredContext) -> R:
        """Wolf."""
        me, prey = self.owner, ctx.defender
        if not (me.is_ally_of(ctx.attacker) and me.is_enemy_of(prey)):
            return R.SKIPPED
        if me.distance_to(prey) > 5:
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        return R.APPLIED
