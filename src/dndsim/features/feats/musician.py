"""Musician, an Origin feat (XPHB 201)."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.heroic_inspiration import HeroicInspiration
from dndsim.hooks.contexts import Combatant, EncounterContext, RestContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Musician"]


class Musician(Feature):
    """Heroic Inspiration for as many allies as the Proficiency Bonus, as the first
    fight after a rest begins. The Builder gives the proficiencies.

    `unheard` is whether the song of the last rest has yet to be given."""

    __slots__ = ("unheard",)

    ID = "feat.musician"
    SOURCE_REF = (
        "XPHB 201, 368",
        "Instrument Training. You gain proficiency with three Musical Instruments of "
        "your choice. Encouraging Song. As you finish a Short or Long Rest, you can "
        "play a song on a Musical Instrument with which you have proficiency and give "
        "Heroic Inspiration to allies who hear the song. The number of allies you can "
        "affect in this way equals your Proficiency Bonus. Heroic Inspiration. If you "
        "gain Heroic Inspiration but already have it, it's lost unless you give it to "
        "a player character who lacks it.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "provides(): an ally's policy may name only the ids its own features provide, "
        "so an ally with no Heroic Inspiration of its own never expends the one given "
        "(#124)",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the instrument is taken to be carried: a creature's equipment has no tools in "
        "it to look for (TOOL)",
        "every ally is taken to have heard the song, and it is given as the next fight "
        "begins: a rest knows nobody but who rests",
    )
    # No profile: no key is one roll made again.
    EXPECTATION = "An ally's rerolls: the trial's ally has no policy that expends one"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.unheard = True

    @hook("on_encounter_start")
    def encourage(self, ctx: EncounterContext) -> R:
        """Gives it, in seating order, to those without it."""
        if not self.unheard:
            return R.SKIPPED
        self.unheard = False
        # What another Musician gives at this same moment is not on anybody yet.
        given = [
            one
            for one, effect in ctx.pending_effects
            if isinstance(effect, HeroicInspiration)
        ]
        lacking = [
            one
            for one in ctx.combatants
            if self.owner.is_ally_of(one) and one not in given and not _inspired(one)
        ]
        for one in lacking[: self.creature.proficiency_bonus]:
            ctx.apply_effect(one, HeroicInspiration(one))
        return R.APPLIED

    @hook("on_short_rest")
    def short_rest(self, ctx: RestContext) -> R:
        """Plays the song."""
        return self._play()

    @hook("on_long_rest")
    def long_rest(self, ctx: RestContext) -> R:
        """The same."""
        return self._play()

    def _play(self) -> R:
        if self.unheard:
            return R.SKIPPED
        self.unheard = True
        return R.APPLIED


def _inspired(one: Combatant) -> bool:
    return isinstance(one, Creature) and any(
        isinstance(effect, HeroicInspiration) for effect in one.effects
    )
