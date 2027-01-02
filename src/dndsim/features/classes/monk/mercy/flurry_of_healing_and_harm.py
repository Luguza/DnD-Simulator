"""Flurry of Healing and Harm (XPHB 104)."""

from typing import Any, Final

from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.rules.enums import Ability, RecoveryTrigger

__all__ = ["FlurryOfHealingAndHarm", "spend_use"]

_RECOVERY: Final = (Recovery(RecoveryTrigger.LONG_REST, ALL),)


class FlurryOfHealingAndHarm(Feature):
    """The uses, which Hand of Healing and Hand of Harm expend through
    `spend_use()`."""

    __slots__ = ()

    ID = "monk.mercy.flurry_of_healing_and_harm"
    CLASS = "Monk"
    SUBCLASS = "Mercy"
    LEVEL = 11
    SOURCE_REF = (
        "XPHB 104",
        "When you use Flurry of Blows, you can replace each of the Unarmed Strikes "
        "with a use of Hand of Healing without expending Focus Points for the healing. "
        "In addition, when you make an Unarmed Strike with Flurry of Blows and deal "
        "damage, you can use Hand of Harm with that strike without expending a Focus "
        "Point for Hand of Harm. You can still use Hand of Harm only once per turn. "
        "You can use these benefits a total number of times equal to your Wisdom "
        "modifier (minimum of once). You regain all expended uses when you finish a "
        "Long Rest.",
    )
    # No profile: no key is healing, or a Focus Point kept.
    EXPECTATION = {
        # A second healing, 1d10 and Wisdom, in the place of a second strike of 1 and
        # Strength, in as many rounds as there are uses.
        "healed": lambda at: _share(at) * (5.5 + at.wisdom),
        "dealt": lambda at: (
            -_share(at)
            * (21 - at.target_ac + at.strength + at.proficiency)
            / 20
            * (1 + at.strength)
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        uses = max(owner.modifier(Ability.WISDOM), 1)
        label = "Flurry of Healing and Harm"
        owner.resources.add(ResourceSpec(self.ID, label, uses, _RECOVERY))


def spend_use(creature: Creature) -> bool:
    """Expend one of `creature`'s uses, and return whether it had one."""
    if not creature.resources.can_spend(FlurryOfHealingAndHarm.ID):
        return False
    creature.resources.spend(FlurryOfHealingAndHarm.ID)
    return True


def _share(at: Any) -> float:
    return float(max(at.wisdom, 1) / at.rounds)
