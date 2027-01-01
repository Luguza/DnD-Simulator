"""Heightened Focus (XPHB 103). `carrying.py` is what it adds to Step of the Wind."""

from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.carrying import Carrying, can_carry
from dndsim.features.classes.monk.flurry_of_blows import Flurry
from dndsim.features.classes.monk.patient_defense import FocusedDefense
from dndsim.features.classes.monk.step_of_the_wind import FocusedStep
from dndsim.features.classes.monk.strikes import strike_params
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount, GiveTempHp, Referee

__all__ = ["HeightenedFocus"]


class HeightenedFocus(Feature):
    """A third strike, temporary hit points or a companion, for the Focus Point that
    each of three Commands expends."""

    __slots__ = ("dice",)

    ID = "monk.heightened_focus"
    CLASS = "Monk"
    LEVEL = 10
    RIDES: ClassVar[tuple[str, ...]] = (Flurry.ID, FocusedDefense.ID, FocusedStep.ID)
    PARAMS = (
        *strike_params("third_"),
        Param(
            "companion",
            "whom Step of the Wind takes along: the first that can be; "
            "`allies.within(0)` is nobody",
            selects=True,
            default="allies.within(0)",
        ),
    )
    SOURCE_REF = (
        "XPHB 103",
        "Your Flurry of Blows, Patient Defense, and Step of the Wind gain the "
        "following benefits. Flurry of Blows. You can expend 1 Focus Point to use "
        "Flurry of Blows and make three Unarmed Strikes with it instead of two. "
        "Patient Defense. When you expend a Focus Point to use Patient Defense, you "
        "gain a number of Temporary Hit Points equal to two rolls of your Martial Arts "
        "die. Step of the Wind. When you expend a Focus Point to use Step of the Wind, "
        "you can choose a willing creature within 5 feet of yourself that is Large or "
        "smaller. You move the creature with you until the end of your turn. The "
        "creature's movement doesn't provoke Opportunity Attacks.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the creature taken along is put down after each walk, in the free space "
        "nearest to the owner and then to where it stood, instead of moving with each "
        "step to whichever space the player likes: no `Param` names a square (SQUARE)",
    )
    # The third strike of a Flurry of Blows. No key is temporary hit points, nor where
    # an ally stands.
    BUFF_PROFILE = Perturbation(extra_attacks=1)
    EXPECTATION = {
        # 1 and Strength, and no die for a Critical Hit to double.
        "dealt": lambda at: (
            (21 - at.target_ac + at.strength + at.proficiency) / 20 * (1 + at.strength)
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.dice = self.table_dice("Martial Arts")

    def ride(self, command: Action[Any], referee: Referee, rng: Rng) -> None:
        """What each of the three gains."""
        me = self.creature
        if isinstance(command, Flurry):
            command.strike(rng, "third_")
        elif command.ID == FocusedDefense.ID:
            referee.ask(self.ID, GiveTempHp(me, Amount(self.dice.doubled())))
        else:
            chosen = (one for one in command.choices["companion"] if can_carry(me, one))
            companion = next(chosen, None)
            if companion is not None:
                me.effects.apply(Carrying(me, companion))
