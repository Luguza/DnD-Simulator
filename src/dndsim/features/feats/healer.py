"""Healer, an Origin feat (XPHB 201). `battle_medic.py` is its Command."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import HIT_POINT_DICE
from dndsim.engine.healing import heal
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.feats.battle_medic import BattleMedic
from dndsim.features.params import Param
from dndsim.hooks.contexts import HealContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Healer"]


class Healer(Feature):
    """`BattleMedic`, and its dice and those of healing spells rerolled."""

    __slots__ = ("_tending",)

    ID = BattleMedic.ID
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    PARAMS = (
        Param(
            "patient",
            "whom to tend to: the first of these within 5 feet that lacks hit points "
            "and has a Hit Point Die left, and any other ally only after them",
            selects=True,
            default="allies",
        ),
        Param(
            "down",
            "whether an ally at 0 hit points comes before all others, `allies` being "
            "those that stand",
            default="True",
        ),
        Param(
            "own",
            "whether you come before them, or after every ally",
            options=("first", "last"),
            default="last",
        ),
    )
    SOURCE_REF = (
        "XPHB 201",
        "Battle Medic. If you have a Healer's Kit, you can expend one use of it and "
        "tend to a creature within 5 feet of yourself as a Utilize action. That "
        "creature can expend one of its Hit Point Dice, and you then roll that die. "
        "The creature regains a number of Hit Points equal to the roll plus your "
        "Proficiency Bonus. Healing Rerolls. Whenever you roll a die to determine the "
        "number of Hit Points you restore with a spell or with this feat's Battle "
        "Medic benefit, you can reroll the die if it rolls a 1, and you must use the "
        "new roll.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "a Healer's Kit is taken as carried, and its uses never run out (TOOL)",
        "no kind of action is Utilize: what changes that action does not change this "
        "one (OBJECT)",
    )
    # No profile: no key is healing.
    EXPECTATION = {
        # A die a round, a 1 in 10 of them rolled again; a trial's is a d10.
        "healed": lambda at: 5.5 + (5.5 - 1) / 10 + at.proficiency,
        # For the one attack of the action, of 1d8 and Strength.
        "dealt": lambda at: (
            -(
                (21 - at.target_ac + at.strength + at.proficiency)
                / 20
                * (4.5 + at.strength)
                + 4.5 / 20
            )
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self._tending = False

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`BattleMedic`."""
        return (BattleMedic(self.creature, world, self.tend),)

    def tend(self, patient: Creature, rng: Rng) -> None:
        """Heals `patient` by the Hit Point Die it has expended."""
        me, die = self.creature, patient.resources[HIT_POINT_DICE].spec.die
        self._tending = True
        heal(patient, rng=rng, dice=die, flat=me.proficiency_bonus, healer=me)

    @hook("on_healing_given")
    def reroll(self, ctx: HealContext) -> R:
        """Healing Rerolls."""
        if ctx.spell is None and not self._tending:
            return R.SKIPPED
        # Here, not in `tend()`: what follows from the healing heals before that ends.
        self._tending = False
        ctx.healing.reroll_dice(1)
        return R.APPLIED
