"""`PoleStrike`, the Bonus Action attack of Polearm Master, and what marks it
(XPHB 206)."""

from typing import ClassVar

from dndsim.actions.attack import Attack
from dndsim.core.dice import Dice
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.creatures.stats import Weapon
from dndsim.engine.attack import AttackResult, within_reach
from dndsim.hooks.contexts import AttackResolvedContext, HitContext, MissContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost, DamageType, WeaponProperty

__all__ = ["OppositeEnd", "PoleStrike", "held_polearm", "is_polearm", "swung_polearm"]


def is_polearm(weapon: Weapon) -> bool:
    """Whether `weapon` is one the feat names."""
    return weapon.name in ("Quarterstaff", "Spear") or (
        weapon.has(WeaponProperty.HEAVY) and weapon.has(WeaponProperty.REACH)
    )


def held_polearm(creature: Creature) -> Weapon | None:
    """The first weapon in `creature`'s hands that is one."""
    return next(filter(is_polearm, creature.held), None)


def swung_polearm(ctx: AttackResolvedContext) -> Weapon | None:
    """The polearm an attack of the Attack action was made with, but for one
    thrown, which has left the hand."""
    weapon, attack = ctx.weapon, ctx.attack
    if not isinstance(weapon, Weapon) or not is_polearm(weapon):
        return None
    return weapon if attack.attack_action and not attack.thrown else None


class OppositeEnd(Effect):
    """Makes its owner's next attack deal a d4 of Bludgeoning; ends with it."""

    __slots__ = ()

    ID = "feat.polearm_master.opposite_end"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 206",
        "The weapon deals Bludgeoning damage, and the weapon's damage die for this "
        "attack is a d4.",
    )

    # Ahead of the riders that ask what the attack deals.
    @hook("on_hit", order=-1)
    def turn(self, ctx: HitContext) -> R:
        """Puts the d4 in the place of the weapon's die."""
        part = ctx.damage.weapon
        if part is None:
            return R.SKIPPED
        ctx.damage.replace(part, dice=Dice(1, 4), flat=part.flat)
        ctx.damage.retype(DamageType.BLUDGEONING)
        return R.APPLIED

    @hook("on_miss")
    def glance(self, ctx: MissContext) -> R:
        """Graze deals the weapon's type too."""
        ctx.damage.retype(DamageType.BLUDGEONING)
        return R.APPLIED

    @hook("on_attack_resolved")
    def over(self, ctx: AttackResolvedContext) -> R:
        """Ends, before what follows from the attack."""
        self.consume()
        return R.APPLIED


class PoleStrike(Attack):
    """One melee attack with the opposite end of the weapon."""

    __slots__ = ()

    ID: ClassVar[str] = "feat.polearm_master"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _reaches(self, weapon: Weapon) -> bool:
        return within_reach(self.actor, self.target, weapon)

    def _perform(self, rng: Rng) -> AttackResult:
        effects = self.actor.effects
        until = Duration.until_end_of_current_turn()
        mark = OppositeEnd(self.actor, duration=until, charges=1)
        effects.apply(mark)
        result = super()._perform(rng)
        if mark in effects:
            # The attack was prevented.
            effects.remove(mark)
        return result
