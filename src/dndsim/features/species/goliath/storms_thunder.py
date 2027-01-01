"""Storm's Thunder, the boon of a Storm Giant's descendant (XPHB 192)."""

from dndsim.creatures.creature import Creature
from dndsim.features.base import Feature
from dndsim.features.species.goliath.giant_ancestry import has_use, spend_use
from dndsim.hooks.contexts import Amount, DamageTakenContext, DealDamage
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost, DamageType

__all__ = ["StormsThunder"]


class StormsThunder(Feature):
    """A Reaction and a use that deal 1d8 Thunder damage to an enemy within 60 feet
    that damaged the owner."""

    __slots__ = ()

    ID = "species.goliath.storms_thunder"
    LINEAGES = ("Storm Giant",)
    SOURCE_REF = (
        "XPHB 192",
        "Choose one of the following benefits—a supernatural boon from your ancestry; "
        "you can use the chosen benefit a number of times equal to your Proficiency "
        "Bonus, and you regain all expended uses when you finish a Long Rest: Storm's "
        "Thunder (Storm Giant). When you take damage from a creature within 60 feet "
        "of you, you can take a Reaction to deal 1d8 Thunder damage to that creature.",
    )
    # No profile: no key is damage dealt on another's turn.
    EXPECTATION = {
        # One Reaction a round, while the uses last, if either of the foe's two
        # attacks on the owner hits.
        "dealt": lambda at: (
            (1 - (1 - (21 - at.own_ac + at.foe_to_hit) / 20) ** 2) * 4.5
        ),
    }

    @hook("on_damage_taken", costs=ActionCost.REACTION, gate=ID)
    def thunder(self, ctx: DamageTakenContext) -> R:
        """Deals it, and never to an ally."""
        me, attacker = self.creature, ctx.attacker
        if not isinstance(attacker, Creature) or attacker.dead or not has_use(me):
            return R.SKIPPED
        if not me.is_enemy_of(attacker) or me.distance_to(attacker) > 60:
            return R.SKIPPED
        spend_use(me)
        ctx.follow_up(DealDamage(attacker, Amount("1d8"), DamageType.THUNDER, me))
        return R.APPLIED
