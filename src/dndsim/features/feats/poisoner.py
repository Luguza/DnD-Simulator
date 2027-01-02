"""Poisoner, a General feat (XPHB 206)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.saves import save_dc
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.feats.brew_poison import ApplyPoison
from dndsim.features.feats.poisoned_weapon import doses_on
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import (
    AttackResolvedContext,
    DamageBag,
    DamageRollContext,
    SpellDamageRollContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, DamageType, RecoveryTrigger

__all__ = ["Poisoner"]


class Poisoner(Feature):
    """Poison damage that ignores Resistance, and as many doses as the Proficiency
    Bonus, each put on a weapon with a Bonus Action. The Builder applies the
    Ability Score Increase and the proficiency."""

    __slots__ = ()

    ID = ApplyPoison.ID
    RAISED_BY = "Poisoner"
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    SOURCE_REF = (
        "XPHB 206",
        "Ability Score Increase. Increase your Dexterity or Intelligence score by 1, "
        "to a maximum of 20. Potent Poison. When you make a damage roll that deals "
        "Poison damage, it ignores Resistance to Poison damage. Brew Poison. You gain "
        "proficiency with the Poisoner's Kit. With 1 hour of work using such a kit and "
        "expending 50 GP worth of materials, you can create a number of poison doses "
        "equal to your Proficiency Bonus. As a Bonus Action, you can apply a poison "
        "dose to a weapon or piece of ammunition. Once applied, the poison retains its "
        "potency for 1 minute or until you deal damage with the poisoned item, "
        "whichever is shorter. When a creature takes damage from the poisoned item, "
        "that creature must succeed on a Constitution saving throw (DC 8 plus the "
        "modifier of the ability increased by this feat and your Proficiency Bonus) "
        "or take 2d8 Poison damage and have the Poisoned condition until the end of "
        "your next turn.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "on_damage_roll: a damage roll that is no attack's hit and no spell's, such as "
        "what another feature deals after a hit: Potent Poison for it (OWN-ROLL)",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the Poisoner's Kit is taken to be carried: a creature's equipment has no "
        "tools in it to look for (TOOL)",
        "the hour of work and the 50 GP are taken to be spent at each Long Rest, and "
        "at no other time",
        "nobody chooses what a dose goes on: it is the first weapon in hand without "
        "one, the main hand's first, or a Ranged weapon's next shot, never one put "
        "away; and of two weapons of one name the next to deal damage is the poisoned "
        "one",
    )
    # The 2d8 are no key's: `damage_per_hit` is the enemy's here.
    DEBUFF_PROFILE = Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=lambda f: Duration.until_end_of_next_turn_of(f.creature.initiative),
        save=lambda f: Save(Ability.CONSTITUTION, save_dc(f.creature, f.raised)),
    )
    # For a Dexterity raised, and a dose for each round: a hit uses one up, and the
    # next turn's Bonus Action puts on another.
    EXPECTATION = {
        "dealt": lambda at: _hit(at) * _fail(at) * 9,
        "foe_save_failed": lambda at: _fail(at),
        # The foe's turn after the hit is the one turn of its the condition covers.
        "foe_hit": lambda at: (
            _foe_hit(at, at.own_ac) - _hit(at) * _fail(at) * _lost(at, at.own_ac)
        ),
        # Two attacks on the owner and two on the ally, whose AC is the foe's.
        "taken": lambda at: (
            -2
            * _hit(at)
            * _fail(at)
            * (_kept_off(at, at.own_ac) + _kept_off(at, at.target_ac))
        ),
    }

    def __init__(
        self,
        owner: Creature,
        *,
        tables: Tables = NO_TABLES,
        raised: Ability | None = None,
    ) -> None:
        super().__init__(owner, tables=tables, raised=raised)
        doses, daily = owner.proficiency_bonus, Recovery(RecoveryTrigger.LONG_REST, ALL)
        owner.resources.add(ResourceSpec(self.ID, "Poison doses", doses, (daily,)))

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """The Bonus Action."""
        return (ApplyPoison(self.creature, self),)

    @hook("on_attack_resolved")
    def envenom(self, ctx: AttackResolvedContext) -> R:
        """Brew Poison, for one dose: two weapons of one name may each have one, and
        one of them made this attack."""
        # By name: a feature may have changed the weapon's die.
        for dose in doses_on(self.creature):
            if ctx.weapon is not None and ctx.weapon.name == dose.weapon.name:
                return dose.envenom(ctx)
        return R.SKIPPED

    # After what adds Poison damage, or makes other damage Poison.
    @hook("on_damage_roll", order=1)
    def potent_attack(self, ctx: DamageRollContext) -> R:
        """Potent Poison, on an attack."""
        return _potent(ctx.damage)

    @hook("on_spell_damage_roll", order=1)
    def potent_spell(self, ctx: SpellDamageRollContext) -> R:
        """Potent Poison, on a spell."""
        return _potent(ctx.damage)


def _potent(damage: DamageBag) -> R:
    if DamageType.POISON not in damage.types:
        return R.SKIPPED
    damage.ignore_resistance(DamageType.POISON)
    return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.dexterity + at.proficiency) / 20


def _fail(at: Any) -> float:
    return float(7 + at.dexterity + at.proficiency - at.foe_saves["constitution"]) / 20


def _foe_hit(at: Any, ac: int) -> float:
    return float(21 - ac + at.foe_to_hit) / 20


def _lost(at: Any, ac: int) -> float:
    """What Disadvantage takes from an attack's chance to hit: h - h * h."""
    return _foe_hit(at, ac) * (1 - _foe_hit(at, ac))


def _kept_off(at: Any, ac: int) -> float:
    """What it takes from one attack's damage: the hits it turns, and the second
    dice of 1/20 - 1/400 Critical Hits."""
    dice = 3.5 * at.foe_dice
    return float(_lost(at, ac) * (dice + at.foe_flat) + dice * 19 / 400)
