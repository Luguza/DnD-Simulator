"""The file to copy for a new feature: replace every `<...>` and delete what
the feature does not use. The three worked examples are `classes/barbarian/`'s
Rage and `classes/rogue/`'s Sneak Attack and Uncanny Dodge."""

from dndsim.core.timeline import Reset
from dndsim.creatures.creature import Creature
from dndsim.features.base import Feature
from dndsim.features.params import FeatureParams, Scaling
from dndsim.hooks.contexts import HitContext
from dndsim.hooks.decorator import R, hook

__all__ = ["DICE", "Template"]

# A number that grows with level is read off the class table, never typed in.
DICE = Scaling("<Class>", "<column>")


class Template(Feature):
    """<What the feature does, in one sentence.>"""

    __slots__ = ("dice",)
    ID = "template.example"  # <class>.<feature>, as in "rogue.sneak_attack"
    source_ref = (
        "XPHB 0",  # <book> <page>
        "<The rules sentences this class implements, quoted exactly.>",
    )
    # One entry per clause that cannot be written: "<what is missing> (ROADMAP.md
    # § The W0 debt register #<n>): \"<the clause, quoted>\"".
    NEEDS_HOOK = ()
    # One entry per clause written lossily: "<what is lost>: \"<the clause>\"".
    APPROXIMATED = ()

    def __init__(self, owner: Creature, params: FeatureParams) -> None:
        super().__init__(owner, params)
        self.dice = params.dice(DICE)

    # "Once per turn" is Reset.TURN; "once on each of your turns" Reset.OWN_TURN.
    @hook("on_hit", once_per=Reset.TURN)
    def rider(self, ctx: HitContext) -> R:
        if ctx.weapon is None:  # <the rules text's condition, not met>
            return R.SKIPPED
        # dice doubles on a Critical Hit; flat never does.
        ctx.damage.add(dice=self.dice)
        return R.APPLIED
