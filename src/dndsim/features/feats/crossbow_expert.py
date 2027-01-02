"""Crossbow Expert, a General feat (XPHB 203)."""

from typing import Any, Final

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.hooks.contexts import AttackDeclaredContext, DamageRollContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import CLOSE_COMBAT

__all__ = ["CrossbowExpert"]

CROSSBOWS: Final = frozenset({"Hand Crossbow", "Heavy Crossbow", "Light Crossbow"})


class CrossbowExpert(Feature):
    """Crossbows without Loading, without Disadvantage in melee, and with the
    ability modifier in the Light property's extra attack. The Builder applies
    the Ability Score Increase."""

    __slots__ = ()

    ID = "feat.crossbow_expert"
    SOURCE_REF = (
        "XPHB 203",
        "Ability Score Increase. Increase your Dexterity score by 1, to a maximum "
        "of 20. Ignore Loading. You ignore the Loading property of the Hand "
        "Crossbow, Heavy Crossbow, and Light Crossbow (all called crossbows "
        "elsewhere in this feat). If you're holding one of them, you can load a "
        "piece of ammunition into it even if you lack a free hand. Firing in "
        "Melee. Being within 5 feet of an enemy doesn't impose Disadvantage on "
        "your attack rolls with crossbows. Dual Wielding. When you make the extra "
        "attack of the Light property, you can add your ability modifier to the "
        "damage of the extra attack if that attack is with a crossbow that has the "
        "Light property and you aren't already adding that modifier to the damage.",
    )
    # No profile: no key says that Disadvantage is taken away, and the modifier
    # is a rider on the one extra attack.
    EXPECTATION = {
        # One d20 for the lower of two, with a foe within 5 feet.
        "hit": lambda at: _hit(at),
        # A Hand Crossbow's 1d6 and Dexterity on the hits gained, h - h * h of
        # them, and a second d6 on the Critical Hits gained, 1/20 for 1/400.
        "dealt": lambda at: (
            (3.5 + at.dexterity) * _hit(at) * (1 - _hit(at)) + 3.5 * 19 / 400
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.loads_freely |= CROSSBOWS

    @hook("on_declare_attack")
    def firing_in_melee(self, ctx: AttackDeclaredContext) -> R:
        """Firing in Melee."""
        if ctx.weapon is None or ctx.weapon.name not in CROSSBOWS:
            return R.SKIPPED
        if not any(CLOSE_COMBAT in each for each in ctx.disadvantage_sources):
            return R.SKIPPED
        ctx.ignore_disadvantage(CLOSE_COMBAT)
        return R.APPLIED

    @hook("on_damage_roll")
    def dual_wielding(self, ctx: DamageRollContext) -> R:
        """Dual Wielding, unless the weapon's part has a modifier already: a
        negative one, or one another feature added."""
        part, weapon = ctx.damage.weapon, ctx.weapon
        modifier = self.creature.modifier(ctx.attack.ability)
        if weapon is None or weapon.name not in CROSSBOWS or not ctx.attack.light:
            return R.SKIPPED
        if part is None or part.flat or modifier <= 0:
            return R.SKIPPED
        ctx.damage.replace(part, dice=part.dice, flat=modifier)
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.dexterity + at.proficiency) / 20
