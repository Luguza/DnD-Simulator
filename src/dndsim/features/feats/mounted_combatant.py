"""Mounted Combatant, a General feat (XPHB 205)."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["MountedCombatant"]


class MountedCombatant(Feature):
    """Nothing yet: nobody has a mount. The Builder applies the Ability Score
    Increase."""

    __slots__ = ()

    ID = "feat.mounted_combatant"
    SOURCE_REF = (
        "XPHB 205",
        "Ability Score Increase. Increase your Strength, Dexterity, or Wisdom score by "
        "1, to a maximum of 20. Mounted Strike. While mounted, you have Advantage on "
        "attack rolls against any unmounted creature within 5 feet of your mount that "
        "is at least one size smaller than the mount. Leap Aside. If your mount is "
        "subjected to an effect that allows it to make a Dexterity saving throw to "
        "take only half damage, it instead takes no damage if it succeeds on the "
        "saving throw and only half damage if it fails. For your mount to gain this "
        "benefit, you must be riding it, and neither of you can have the "
        "Incapacitated condition. Veer. While mounted, you can force an attack that "
        "hits your mount to hit you instead if you don't have the Incapacitated "
        "condition.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "on_declare_attack: no creature is another's mount, nor says it is ridden: "
        "Mounted Strike (COMPANION)",
        "on_save_resolved: no creature is another's mount: Leap Aside (COMPANION)",
        "on_observed_hit: no creature is another's mount, and no hit is moved to "
        "another creature: Veer (COMPANION)",
    )
    EXPECTATION = "A mount: nobody rides in a trial"
