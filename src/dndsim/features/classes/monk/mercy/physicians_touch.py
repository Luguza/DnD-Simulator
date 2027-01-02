"""Physician's Touch (XPHB 104)."""

from typing import Any, Final

from dndsim.conditions.poisoned import Poisoned
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.features.base import Feature
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import Condition

__all__ = ["CURED", "PhysiciansTouch", "has_touch", "poisoned"]

CURED: Final = {
    str(each.value): each
    for each in (
        Condition.PARALYZED,
        Condition.STUNNED,
        Condition.BLINDED,
        Condition.POISONED,
        Condition.DEAFENED,
    )
}
"""The conditions it ends, by name."""


class PhysiciansTouch(Feature):
    """Hand of Harm gives the Poisoned condition, and Hand of Healing ends one of
    `CURED`: each asks its owner for this."""

    __slots__ = ()

    ID = "monk.mercy.physicians_touch"
    CLASS = "Monk"
    SUBCLASS = "Mercy"
    LEVEL = 6
    SOURCE_REF = (
        "XPHB 104",
        "Your Hand of Harm and Hand of Healing improve, as detailed below. Hand of "
        "Harm. When you use Hand of Harm on a creature, you can also give that "
        "creature the Poisoned condition until the end of your next turn. Hand of "
        "Healing. When you use Hand of Healing, you can also end one of the following "
        "conditions on the creature you heal: Blinded, Deafened, Paralyzed, Poisoned, "
        "or Stunned.",
    )
    # After a Hand of Harm. No key is a condition ended, nor a Poisoned creature's
    # ability checks.
    DEBUFF_PROFILE = Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=lambda f: Duration.until_end_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {
        # Each round's one attack poisons the foe for the turn it takes next.
        "foe_hit": lambda at: _foe_hit(at, at.own_ac) - _lost(at, at.own_ac),
        # It attacks each of the two twice.
        "taken": lambda at: -2 * (_kept(at, at.own_ac) + _kept(at, at.target_ac)),
    }


def has_touch(creature: Creature) -> bool:
    """Whether `creature` has Physician's Touch."""
    sources = creature.dispatcher.sources()
    return any(isinstance(source, PhysiciansTouch) for source in sources)


def poisoned(healer: Creature, target: Creature) -> Poisoned:
    """What a Hand of Harm of `healer`'s leaves on `target`."""
    until = Duration.until_end_of_next_turn_of(healer.initiative)
    return Poisoned(target, duration=until, caster=healer)


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _foe_hit(at: Any, ac: int) -> float:
    return float(21 - ac + at.foe_to_hit) / 20


def _lost(at: Any, ac: int) -> float:
    """What Disadvantage takes from an attack's chance to hit: h - h * h."""
    return _hit(at) * _foe_hit(at, ac) * (1 - _foe_hit(at, ac))


def _kept(at: Any, ac: int) -> float:
    """What it takes from one attack's damage: the hits it turns, and the second
    dice of 1/20 - 1/400 Critical Hits."""
    dice = 3.5 * at.foe_dice
    return float(_lost(at, ac) * (dice + at.foe_flat) + _hit(at) * dice * 19 / 400)
