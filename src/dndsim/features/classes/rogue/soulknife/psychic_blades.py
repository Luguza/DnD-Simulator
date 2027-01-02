"""Psychic Blades (XPHB 136)."""

from collections.abc import Sequence
from dataclasses import replace
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.dice import Dice
from dndsim.core.timeline import TimeKey
from dndsim.creatures.creature import Creature
from dndsim.engine.query import enemies_of
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.rogue.soulknife.second_blade import SecondBlade
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import AttackResolvedContext
from dndsim.hooks.decorator import R, hook

__all__ = ["BLADE", "PsychicBlades"]

BLADE: Final = "Psychic Blade"
"""The name of the blade, whatever its die."""


class PsychicBlades(Feature):
    """Makes the blade for the Attack action and an Opportunity Attack, and
    offers `SecondBlade` once an attack with one is over, for the rest of the
    owner's turn."""

    __slots__ = ("hand", "struck_on")

    ID = SecondBlade.ID
    CLASS = "Rogue"
    SUBCLASS = "Soulknife"
    LEVEL = 3
    MAKES = (BLADE,)
    COMMANDS: ClassVar[tuple[str, ...]] = (SecondBlade.ID,)
    # The traits are the fields of the blade's entry among the items.
    SOURCE_REF = (
        "XPHB 136",
        "You can manifest shimmering blades of psychic energy. Whenever you take "
        "the Attack action or make an Opportunity Attack, you can manifest a "
        "Psychic Blade in your free hand and make the attack with that blade. The "
        "magic blade has the following traits: Simple Melee; 1d6 Psychic; Finesse, "
        "Thrown (60/120); Vex (you can use this property, and it doesn't count "
        "against the number of properties you can use with Weapon Mastery). The "
        "blade vanishes immediately after it hits or misses its target, and it "
        "leaves no mark if it deals damage. After you attack with the blade on your "
        "turn, you can make a melee or ranged attack with a second psychic blade as "
        "a Bonus Action on the same turn if your other hand is free to create it. "
        "The damage die of this bonus attack is 1d4 instead of 1d6.",
    )
    # For a d4 and a Bonus Action, which no key says.
    BUFF_PROFILE = Perturbation(extra_attacks=1)
    EXPECTATION = {
        # 1d4 and Dexterity, and another d4 on a Critical Hit.
        "dealt": lambda at: (
            (2.5 + at.dexterity)
            * (21 - at.target_ac + at.dexterity + at.proficiency)
            / 20
            + 2.5 / 20
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        # The turn the latest blade was used on, and the hand that made it.
        self.struck_on: TimeKey | None = None
        self.hand = 0

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """One `SecondBlade` for each enemy."""
        me = self.creature
        if self.struck_on != me.effects.now or not self._other_hand_free():
            return ()
        return [
            SecondBlade(
                me,
                enemy,
                weapon=replace(made, damage=Dice(1, 4)),
                log=world.log,
                world=world,
            )
            for made in me.makes
            if made.name == BLADE
            for enemy in enemies_of(world, me)
        ]

    def _other_hand_free(self) -> bool:
        me = self.creature
        # The hand of the first blade counts among the free ones, unless it has
        # taken something up since.
        first_is_free = (me.weapon, me.off_hand)[self.hand] is None
        return me.free_hands > first_is_free

    @hook("on_attack_resolved")
    def strike(self, ctx: AttackResolvedContext) -> R:
        """Remembers an attack with a blade on the owner's turn, hit or miss."""
        me, weapon = self.creature, ctx.weapon
        if weapon is None or weapon.name != BLADE or not me.on_own_turn:
            return R.SKIPPED
        # The blade is in the hand that made it until the attack is over.
        self.hand = 0 if me.weapon == weapon else 1
        self.struck_on = me.effects.now
        return R.APPLIED
