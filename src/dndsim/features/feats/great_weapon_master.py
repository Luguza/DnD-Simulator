"""Great Weapon Master, a General feat (XPHB 204)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.query import enemies_of
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.feats.hew import Hew, weapon_of
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import (
    ActionContext,
    AttackResolvedContext,
    Combatant,
    DamageRollContext,
    KillContext,
    MoveContext,
    TurnContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import WeaponProperty

__all__ = ["GreatWeaponMaster"]


class GreatWeaponMaster(Feature):
    """The Proficiency Bonus on the Attack action's hits with a Heavy weapon,
    and a Bonus Action attack after a Critical Hit or a kill. The Builder
    applies the Ability Score Increase.

    The attack is offered until its owner makes another attack of the Attack
    action, takes another action, walks, or ends the turn."""

    __slots__ = ("attacks", "felled", "hew_with")

    ID = Hew.ID
    SOURCE_REF = (
        "XPHB 204",
        "Ability Score Increase. Increase your Strength score by 1, to a maximum of "
        "20. Heavy Weapon Mastery. When you hit a creature with a weapon that has "
        "the Heavy property as part of the Attack action on your turn, you can cause "
        "the weapon to deal extra damage to the target. The extra damage equals your "
        "Proficiency Bonus. Hew. Immediately after you score a Critical Hit with a "
        "Melee weapon or reduce a creature to 0 Hit Points with one, you can make "
        "one attack with the same weapon as a Bonus Action.",
    )
    COMMANDS: ClassVar[tuple[str, ...]] = (Hew.ID,)
    # With a Heavy weapon in the Attack action alone, which no key says; nor does
    # one say that Hew's attack takes a Critical Hit or a kill.
    BUFF_PROFILE = Perturbation(damage_per_hit=lambda f: f.creature.proficiency_bonus)
    EXPECTATION = {
        # And, after a Critical Hit, one more attack with the trial's greatsword,
        # whose own Critical Hit is another 2d6.
        "dealt": lambda at: (
            at.proficiency * _hit(at) + (_hit(at) * (7 + at.strength) + 7 / 20) / 20
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.felled: Combatant | None = None
        self.hew_with: Weapon | None = None
        # Those the Attack action had left when Hew became possible.
        self.attacks = 0

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """One Hew for each enemy, while there is a weapon to hew with."""
        actor, weapon = self.creature, self.hew_with
        # A Grapple or Shove is an attack of the action, and resolves none.
        if weapon is None or actor.economy.attacks != self.attacks:
            return ()
        return [
            Hew(actor, enemy, weapon=weapon, log=world.log, world=world)
            for enemy in enemies_of(world, actor)
        ]

    @hook("on_damage_roll")
    def heavy_weapon_mastery(self, ctx: DamageRollContext) -> R:
        """Heavy Weapon Mastery."""
        if ctx.weapon is None or not ctx.weapon.has(WeaponProperty.HEAVY):
            return R.SKIPPED
        if not (ctx.attack.attack_action and self.creature.on_own_turn):
            return R.SKIPPED
        ctx.damage.add(flat=self.creature.proficiency_bonus)
        return R.APPLIED

    @hook("on_kill")
    def fell(self, ctx: KillContext) -> R:
        """Remembers whom, for the attack that did it to find."""
        self.felled = ctx.victim
        return R.APPLIED

    @hook("on_attack_resolved")
    def open(self, ctx: AttackResolvedContext) -> R:
        """Makes Hew possible, or no longer, after an attack that earns none."""
        earned = ctx.outcome.is_critical or self.felled is ctx.defender
        self.felled, weapon = None, weapon_of(ctx)
        if earned and weapon is not None and self.creature.on_own_turn:
            self.hew_with, self.attacks = weapon, self.creature.economy.attacks
            return R.APPLIED
        return self._close() if ctx.attack.attack_action else R.SKIPPED

    @hook("on_action")
    def act(self, ctx: ActionContext) -> R:
        """Another action, Hew included, is what came immediately after."""
        return self._close()

    @hook("on_move")
    def move(self, ctx: MoveContext) -> R:
        """So is a walk."""
        return self._close()

    @hook("on_turn_end")
    def end(self, ctx: TurnContext) -> R:
        """No Bonus Action is left to take."""
        return self._close()

    def _close(self) -> R:
        if self.hew_with is None:
            return R.SKIPPED
        self.hew_with = None
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20
