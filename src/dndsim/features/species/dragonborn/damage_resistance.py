"""Damage Resistance (XPHB 187). `ancestry.py` is the table it reads."""

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.features.species.dragonborn.ancestry import ANCESTRY
from dndsim.hooks.contexts import IncomingDamageContext
from dndsim.hooks.decorator import R, hook

__all__ = ["DamageResistance"]


class DamageResistance(Feature):
    """Resistance to the damage of its owner's dragon."""

    __slots__ = ("damage_type",)

    ID = "species.dragonborn.damage_resistance"
    LINEAGES = tuple(ANCESTRY)
    SOURCE_REF = (
        "XPHB 187",
        "You have Resistance to the damage type determined by your Draconic Ancestry "
        "trait. Draconic Ancestors. Black: Acid. Blue: Lightning. Brass: Fire. Bronze: "
        "Lightning. Copper: Acid. Gold: Fire. Green: Poison. Red: Fire. Silver: Cold. "
        "White: Cold.",
    )
    BUFF_PROFILE = Perturbation(
        damage_taken=lambda f: Resistance(frozenset({f.damage_type}))
    )
    EXPECTATION = {
        # Half of one attack, if it is of that type: of d6s, rounding down keeps off
        # 1/4 more.
        "taken": lambda at: (
            -(
                (21 - at.own_ac + at.foe_to_hit)
                / 20
                * ((3.5 * at.foe_dice + at.foe_flat) / 2 + 1 / 4)
                + 3.5 * at.foe_dice / 2 / 20
            )
        ),
    }

    def __init__(
        self, owner: Creature, *, tables: Tables = NO_TABLES, lineage: str
    ) -> None:
        super().__init__(owner, tables=tables, lineage=lineage)
        self.damage_type = ANCESTRY[lineage]

    @hook("on_incoming_damage")
    def resist(self, ctx: IncomingDamageContext) -> R:
        """Gives it."""
        ctx.add_resistance(self.damage_type)
        return R.APPLIED
