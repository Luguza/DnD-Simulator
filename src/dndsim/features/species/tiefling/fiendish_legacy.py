"""Fiendish Legacy (XPHB 197)."""

from collections.abc import Mapping
from types import MappingProxyType
from typing import ClassVar, Final

from dndsim.features.base import Feature
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.hooks.contexts import IncomingDamageContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import DamageType

__all__ = ["FiendishLegacy"]

_RESISTED: Final[Mapping[str, DamageType]] = MappingProxyType(
    {
        "Abyssal": DamageType.POISON,
        "Chthonic": DamageType.NECROTIC,
        "Infernal": DamageType.FIRE,
    }
)


class FiendishLegacy(Feature):
    """Resistance to the damage of the owner's legacy."""

    __slots__ = ()

    ID = "species.tiefling.fiendish_legacy"
    LINEAGES = ("Abyssal", "Chthonic", "Infernal")
    SOURCE_REF = (
        "XPHB 197",
        "Choose a legacy from the Fiendish Legacies table. You gain the level 1 "
        "benefit of the chosen legacy. When you reach character levels 3 and 5, you "
        "learn a higher-level spell, as shown on the table. You always have that spell "
        "prepared. You can cast it once without a spell slot, and you regain the "
        "ability to cast it in that way when you finish a Long Rest. You can also cast "
        "the spell using any spell slots you have of the appropriate level. "
        "Intelligence, Wisdom, or Charisma is your spellcasting ability for the spells "
        "you cast with this trait (choose the ability when you select the legacy). "
        "Legacy | Level 1 | Level 3 | Level 5. Abyssal | You have Resistance to Poison "
        "damage. You also know the Poison Spray cantrip. | Ray of Sickness | Hold "
        "Person. Chthonic | You have Resistance to Necrotic damage. You also know the "
        "Chill Touch cantrip. | False Life | Ray of Enfeeblement. Infernal | You have "
        "Resistance to Fire damage. You also know the Fire Bolt cantrip. | Hellish "
        "Rebuke | Darkness.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "nobody casts a spell: the cantrip known from level 1, Poison Spray (Abyssal), "
        "Chill Touch (Chthonic) or Fire Bolt (Infernal) (#117)",
        "the same for the spell always prepared from character level 3, Ray of "
        "Sickness (Abyssal), False Life (Chthonic) or Hellish Rebuke (Infernal), and "
        "its one casting a Long Rest without a slot (#117)",
        "the same for the one from character level 5, Hold Person (Abyssal), Ray of "
        "Enfeeblement (Chthonic) or Darkness (Infernal) (#117)",
        "the choice of Intelligence, Wisdom or Charisma for them (#117)",
    )
    BUFF_PROFILE = Perturbation(
        damage_taken=lambda f: Resistance(frozenset({f.resisted}))
    )
    EXPECTATION = {
        # Half of the foe's one attack a round on the owner with that damage: of d6s,
        # rounding down keeps off 1/4 more.
        "taken": lambda at: (
            -(
                (21 - at.own_ac + at.foe_to_hit)
                / 20
                * ((3.5 * at.foe_dice + at.foe_flat) / 2 + 1 / 4)
                + 3.5 * at.foe_dice / 2 / 20
            )
        ),
    }

    @property
    def resisted(self) -> DamageType:
        """The damage of the legacy."""
        return _RESISTED[self.lineage]

    @hook("on_incoming_damage")
    def resist(self, ctx: IncomingDamageContext) -> R:
        """Resists it."""
        if self.resisted not in ctx.amounts:
            return R.SKIPPED
        ctx.add_resistance(self.resisted)
        return R.APPLIED
