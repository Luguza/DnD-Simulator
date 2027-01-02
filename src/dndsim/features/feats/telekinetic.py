"""Telekinetic, a General feat (XPHB 208)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.feats.telekinetic_shove import TelekineticShove
from dndsim.features.params import Param

__all__ = ["Telekinetic"]


class Telekinetic(Feature):
    """`TelekineticShove`. The Builder applies the Ability Score Increase."""

    __slots__ = ()

    ID = TelekineticShove.ID
    RAISED_BY = "Telekinetic"
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    PARAMS = (
        Param(
            "creature",
            "whom to shove, friend or foe: the nearest of these in sight within 30 "
            "feet",
            selects=True,
            default="enemies",
        ),
        Param(
            "way",
            "straight away from you, or straight toward you",
            options=("away", "toward"),
            default="away",
        ),
    )
    SOURCE_REF = (
        "XPHB 208",
        "Ability Score Increase. Increase your Intelligence, Wisdom, or Charisma score "
        "by 1, to a maximum of 20. Minor Telekinesis. You learn the Mage Hand spell. "
        "You can cast it without Verbal or Somatic components, you can make the "
        "spectral hand Invisible, and its range and the distance it can be away from "
        "you both increase by 30 feet when you cast it. The spell's spellcasting "
        "ability is the ability increased by this feat. Telekinetic Shove. As a Bonus "
        "Action, you can telekinetically shove one creature you can see within 30 "
        "feet of yourself. When you do so, the target must succeed on a Strength "
        "saving throw (DC 8 plus the ability modifier of the score increased by this "
        "feat and your Proficiency Bonus) or be moved 5 feet toward or away from you.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no spell is a feature's to give: the Mage Hand of Minor Telekinesis, without "
        "components, Invisible, and 30 feet farther off (#117)",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "an ally is shoved only while an enemy could be, and a policy that names "
        "nobody within 30 feet then spends its Bonus Action on nobody: whether there "
        "is anyone to shove is settled before it says whom (UNASKED)",
    )
    # No profile: no key says where a creature stands.
    EXPECTATION = {
        # For a Wisdom raised.
        "foe_save_failed": lambda at: (
            (7 + at.wisdom + at.proficiency - at.foe_saves["strength"]) / 20
        ),
    }

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """The shove."""
        return (TelekineticShove(self.creature, world, self),)
