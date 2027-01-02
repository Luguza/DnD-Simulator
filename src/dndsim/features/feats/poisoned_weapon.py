"""The weapon Poisoner's poison is on (XPHB 206)."""

from typing import ClassVar

from dndsim.conditions.poisoned import Poisoned
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect, Stacking
from dndsim.creatures.stats import Weapon
from dndsim.hooks.contexts import (
    Against,
    Amount,
    AttackResolvedContext,
    Bypass,
    Combatant,
    DealDamage,
    FollowUp,
    ForceSave,
    GiveEffect,
)
from dndsim.hooks.decorator import R
from dndsim.rules.enums import Ability, DamageType

__all__ = ["PoisonedWeapon", "doses_on"]


class PoisonedWeapon(Effect):
    """One dose on `weapon`, held by who wields it, until the weapon deals damage.
    `dc` is the save's, and `source` what the save is against."""

    __slots__ = ("dc", "source", "weapon")

    ID = "feat.poisoner.poisoned_weapon"
    # One for each weapon, two of one name included: `ApplyPoison` puts no second
    # dose on any.
    STACKING: ClassVar[Stacking] = Stacking.STACK
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 206",
        "Once applied, the poison retains its potency for 1 minute or until you deal "
        "damage with the poisoned item, whichever is shorter. When a creature takes "
        "damage from the poisoned item, that creature must succeed on a Constitution "
        "saving throw (DC 8 plus the modifier of the ability increased by this feat "
        "and your Proficiency Bonus) or take 2d8 Poison damage and have the Poisoned "
        "condition until the end of your next turn.",
    )

    def __init__(self, owner: Creature, weapon: Weapon, *, dc: int, source: str):
        super().__init__(owner, duration=Duration.minutes(1), charges=1)
        self.weapon = weapon
        self.dc = dc
        self.source = source

    def envenom(self, ctx: AttackResolvedContext) -> R:
        """Forces the save for damage dealt, which a miss can deal too, by an attack
        with the weapon."""
        if not ctx.damage_dealt:
            if not ctx.attack.ranged:
                return R.SKIPPED
            # The piece shot, or the weapon thrown, is gone with its poison.
            self.consume()
            return R.APPLIED
        self.consume()
        ctx.follow_up(
            ForceSave(
                (ctx.defender,),
                Ability.CONSTITUTION,
                self.dc,
                self.owner,
                against=Against(self.source, Poisoned.CONDITIONS),
                on_failure=self._failed,
                damaging=True,
            )
        )
        return R.APPLIED

    def _failed(self, target: Combatant) -> tuple[FollowUp, ...]:
        me, poison = self.owner, DamageType.POISON
        until = Duration.until_end_of_next_turn_of(me.initiative)
        # Potent Poison: this is a damage roll of its owner's too.
        potent = Bypass(resistance=frozenset({poison}))
        return (
            DealDamage(target, Amount("2d8"), poison, me, potent),
            GiveEffect(target, Poisoned(target, duration=until, caster=me)),
        )


def doses_on(wielder: Creature) -> list[PoisonedWeapon]:
    """The doses on `wielder`'s weapons, the first applied first."""
    return [each for each in wielder.effects if isinstance(each, PoisonedWeapon)]
