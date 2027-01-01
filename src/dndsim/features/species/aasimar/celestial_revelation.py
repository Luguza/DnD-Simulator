"""Celestial Revelation (XPHB 186). `transform.py` is its Commands, and
`transformed.py` what they leave."""

from collections.abc import Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.saves import save_dc
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation, Save
from dndsim.features.species.aasimar.transform import Revert, Transform
from dndsim.features.species.aasimar.transformed import OPTIONS, SHROUD
from dndsim.rules.enums import Ability, RecoveryTrigger

__all__ = ["CelestialRevelation"]

_RECOVERY: Final = (Recovery(RecoveryTrigger.LONG_REST, ALL),)


class CelestialRevelation(Feature):
    """The one use, `Transform`, which spends it, and `Revert`."""

    __slots__ = ()

    ID = Transform.ID
    LEVEL = 3
    COMMANDS: ClassVar[tuple[str, ...]] = (Transform.ID, Revert.ID)
    PARAMS = (
        Param(
            "option",
            "the transformation; `inner_radiance` burns allies within 10 feet too",
            options=tuple(OPTIONS),
            default=SHROUD,
        ),
    )
    SOURCE_REF = (
        "XPHB 186",
        "When you reach character level 3, you can transform as a Bonus Action using "
        "one of the options below (choose the option each time you transform). The "
        "transformation lasts for 1 minute or until you end it (no action required). "
        "Once you transform, you can't do so again until you finish a Long Rest. Once "
        "on each of your turns before the transformation ends, you can deal extra "
        "damage to one target when you deal damage to it with an attack or a spell. "
        "The extra damage equals your Proficiency Bonus, and the extra damage's type "
        "is either Necrotic for Necrotic Shroud or Radiant for Heavenly Wings and "
        "Inner Radiance. Heavenly Wings. Two spectral wings sprout from your back "
        "temporarily. Until the transformation ends, you have a Fly Speed equal to "
        "your Speed. Inner Radiance. Searing light temporarily radiates from your eyes "
        "and mouth. For the duration, you shed Bright Light in a 10-foot radius and "
        "Dim Light for an additional 10 feet, and at the end of each of your turns, "
        "each creature within 10 feet of you takes Radiant damage equal to your "
        "Proficiency Bonus. Necrotic Shroud. Your eyes briefly become pools of "
        "darkness, and flightless wings sprout from your back temporarily. Creatures "
        "other than your allies within 10 feet of you must succeed on a Charisma "
        "saving throw (DC 8 plus your Charisma modifier and Proficiency Bonus) or have "
        "the Frightened condition until the end of your next turn.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no square is dark: Inner Radiance's Bright Light and Dim Light (LIGHT)",
        "a spell with a saving throw rolls one damage for all its targets: the extra "
        "damage to one of them (SPELLDMG)",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the extra damage follows the attack's instead of being dealt with it, so what "
        "halves or reduces the damage of one attack leaves it whole, and a "
        "Concentration is rolled for twice: whether an attack deals damage is known "
        "only once it is dealt (DEALT)",
        "Heavenly Wings flies along the ground, over nobody and in everybody's reach: "
        "the grid has no height (SPEED)",
    )
    # Necrotic Shroud's, whose fear holds only while the target sees the owner and
    # keeps it from coming closer. No key is the extra damage once a turn, Heavenly
    # Wings' Fly Speed or Inner Radiance's damage to everybody near.
    DEBUFF_PROFILE = Perturbation(
        their_disadvantage=True,
        targets="enemies.within(10)",
        duration=lambda f: Duration.until_end_of_next_turn_of(f.creature.initiative),
        save=lambda f: Save(Ability.CHARISMA, save_dc(f.creature, Ability.CHARISMA)),
    )
    EXPECTATION = {
        # Necrotic Shroud's. Its one save, and with the turn's one attack the bonus.
        "foe_save_failed": lambda at: _fail(at),
        "dealt": lambda at: (
            at.proficiency * (21 - at.target_ac + at.strength + at.proficiency) / 20
        ),
        # Disadvantage takes h - h * h of the foe's hits on its one turn before the end
        # of the owner's next, on which it attacks the owner and the ally twice each.
        "foe_hit": lambda at: (
            _foe_hit(at, at.own_ac)
            * (1 - _fail(at) * (1 - _foe_hit(at, at.own_ac)) / at.rounds)
        ),
        "taken": lambda at: (
            -2
            * _fail(at)
            * (_kept_off(at, at.own_ac) + _kept_off(at, at.target_ac))
            / at.rounds
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.resources.add(ResourceSpec(self.ID, "Celestial Revelation", 1, _RECOVERY))

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """Both."""
        return (Transform(self.creature, world), Revert(self.creature))


def _fail(at: Any) -> float:
    """A d20 and the foe's bonus under 8, Charisma and proficiency."""
    return float(7 + at.charisma + at.proficiency - at.foe_saves["charisma"]) / 20


def _foe_hit(at: Any, ac: int) -> float:
    return float(21 - ac + at.foe_to_hit) / 20


def _kept_off(at: Any, ac: int) -> float:
    """What Disadvantage takes from one attack's damage: h - h * h of its hits, and
    the second dice of 1/20 - 1/400 Critical Hits."""
    hit, dice = _foe_hit(at, ac), 3.5 * at.foe_dice
    return float(hit * (1 - hit) * (dice + at.foe_flat) + dice * 19 / 400)
