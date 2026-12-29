"""<Feature name> (XPHB <page>). `docs/decisions.md` § w3d.

The prototype a new feature is copied from: copy this file to
`features/classes/<class>/<feature>.py`, fill in every `<...>`, and delete
what the feature does not use. The three exemplars beside it are worked
copies: `classes/barbarian/rage.py`, `classes/rogue/sneak_attack.py` and
`classes/rogue/uncanny_dodge.py`.
"""

from typing import ClassVar

from dndsim.core.timeline import Reset
from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Expectation, Feature, Tables
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import HitContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Template"]


class Template(Feature):
    """<What the feature does, in one line.>"""

    __slots__ = ("dice",)

    ID = "template.feature"  # "<class>.<feature>", lowercase
    CLASS = "<Class>"  # whose table `table_value()` reads; delete if none
    LEVEL = 1  # the class level that grants it
    SOURCE_REF = ("XPHB <page>", "<the rules sentence, quoted whole>")
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = ()  # "<what is missing>: <clause> (#n)"
    APPROXIMATED: ClassVar[tuple[str, ...]] = ()  # "<what is lost, and why> (#n)"
    # What a buff does to your side, and a debuff (DEBUFF_PROFILE) to theirs;
    # delete for a rider like this one, or an effect no key fits.
    BUFF_PROFILE: ClassVar[Perturbation | None] = None
    # By measure, a number or `lambda at: <closed form>`; or why none shows it.
    EXPECTATION: ClassVar[Expectation | str | None] = None

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        # A scaling number is read from the table, never written here.
        self.dice = self.table_dice("<Column>")

    @hook("on_hit", once_per=Reset.TURN)
    def rider(self, ctx: HitContext) -> R:
        """<The clause this handler implements.>"""
        if ctx.weapon is None:
            return R.SKIPPED
        ctx.damage.add(dice=self.dice)
        return R.APPLIED
