"""Telekinetic Thrust (XPHB 99)."""

from typing import Any, ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.engine.saves import save_dc
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.fighter.psi_warrior.psionic_strike import struck
from dndsim.features.classes.fighter.psi_warrior.thrown_back import thrust_save
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import (
    AttackResolvedContext,
    Combatant,
    ForcedSaveContext,
    IncomingDamageContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["TelekineticThrust"]


class TelekineticThrust(Feature):
    """A Strength save against Prone, or against being moved, once a Psionic Strike
    has dealt damage. `target` is whom it is asked of, and `pool` the hit points,
    temporary ones included, it had as the last damage came to it."""

    __slots__ = ("pool", "target")

    ID = "fighter.psi_warrior.telekinetic_thrust"
    CLASS = "Fighter"
    SUBCLASS = "Psi Warrior"
    LEVEL = 7
    PARAMS = (
        Param(
            "thrust",
            "what failing does: Prone, or a move straight away from or toward you",
            options=("prone", "away", "toward"),
            default="prone",
        ),
        Param("feet", "how far to move it, up to 10 feet", default="10"),
    )
    SOURCE_REF = (
        "XPHB 99",
        "When you deal damage to a target with your Psionic Strike, you can force the "
        "target to make a Strength saving throw (DC 8 plus your Intelligence modifier "
        "and Proficiency Bonus). On a failed save, you can give the target the Prone "
        "condition or transport it up to 10 feet horizontally.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the target is moved straight away from the owner or straight toward it, and "
        "stops short of a creature in the way, instead of going to whichever space "
        "the player likes: no `Param` names a square (SQUARE)",
    )
    # Prone lasts until the target stands up, which no key says: until your next
    # turn, for one that stands on its own. `advantage_against` is for attackers
    # within 5 feet; those farther off have Disadvantage, which no key says either,
    # nor where a target that is moved stands. Its own attacks have Disadvantage only
    # while it does not stand, so that is not claimed.
    DEBUFF_PROFILE = Perturbation(
        advantage_against=True,
        targets="target",
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
        save=lambda f: Save(
            Ability.STRENGTH, save_dc(f.creature, Ability.INTELLIGENCE)
        ),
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

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.target: Combatant | None = None
        self.pool = 0

    @hook("on_attack_resolved", order=1, gate=ID)
    def thrust(self, ctx: AttackResolvedContext) -> R:
        """Asks for the save, to follow the Psionic Strike's damage."""
        me, target = self.creature, ctx.defender
        if struck(me) is not target:
            return R.SKIPPED
        self.target, self.pool = target, target.hp + target.temp_hp
        ctx.follow_up(thrust_save(self.ID, me, target, **ctx.choices))
        return R.APPLIED

    @hook("on_observed_damage")
    def about_to_land(self, ctx: IncomingDamageContext) -> R:
        """Notes the pool as damage comes to the target, the Strike's the last."""
        if ctx.defender is not self.target:
            return R.SKIPPED
        self.pool = ctx.defender.hp + ctx.defender.temp_hp
        return R.APPLIED

    @hook("on_forced_save")
    def nothing_dealt(self, ctx: ForcedSaveContext) -> R:
        """Calls the save off when the Strike took nothing from the pool."""
        target = self.target
        if target is None or ctx.against.effect != self.ID:
            return R.SKIPPED
        self.target = None
        if target.hp + target.temp_hp < self.pool:
            return R.SKIPPED
        ctx.drop_target(target, "the Psionic Strike dealt no damage")
        return R.APPLIED


def _fail(at: Any) -> float:
    """A d20 and the foe's bonus under 8, Intelligence and proficiency."""
    return float(7 + at.intelligence + at.proficiency - at.foe_saves["strength"]) / 20


def _gain(at: Any) -> float:
    """What Advantage adds to the ally's attack: h - h * h of its hits, and 39/400
    for 1/20 of its Critical Hits' second dice."""
    hit, dice = (21 - at.target_ac + at.foe_to_hit) / 20, 3.5 * at.foe_dice
    return float((dice + at.foe_flat) * hit * (1 - hit) + dice * 19 / 400)
