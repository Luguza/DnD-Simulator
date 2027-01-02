"""What Slasher leaves on the creature hit (XPHB 208)."""

from typing import ClassVar

from dndsim.creatures.effects import Effect, Stacking
from dndsim.features.mastery.slow import Slowed
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Gashed", "Hamstrung"]


class Hamstrung(Slowed):
    """10 feet less Speed, beside what Slow takes. A creature holds one, whoever
    hamstrung it, until the last of its deadlines."""

    __slots__ = ()

    ID = "feat.slasher.hamstrung"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 208",
        "you can reduce the Speed of that creature by 10 feet until the start of "
        "your next turn.",
    )


class Gashed(Effect):
    """Disadvantage on its owner's attack rolls."""

    __slots__ = ()

    ID = "feat.slasher.gashed"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 208",
        "it has Disadvantage on attack rolls until the start of your next turn.",
    )
    # Each Slasher's has a deadline of its own.
    STACKING = Stacking.UNIQUE_PER_SOURCE

    @hook("on_declare_attack")
    def disadvantage(self, ctx: AttackDeclaredContext) -> R:
        """Imposes it."""
        ctx.impose_disadvantage(self.name)
        return R.APPLIED
