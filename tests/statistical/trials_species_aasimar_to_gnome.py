"""The trials of the traits of the Aasimar, the Dragonborn and the Dwarf. Those of the
Elf and the Gnome show in none."""

from trial import Trial

from dndsim.apl.apl import Entry
from dndsim.features.species.aasimar.celestial_resistance import CelestialResistance
from dndsim.features.species.aasimar.celestial_revelation import CelestialRevelation
from dndsim.features.species.aasimar.healing_hands import HealingHands
from dndsim.features.species.dragonborn.breath_weapon import BreathWeapon
from dndsim.features.species.dragonborn.damage_resistance import DamageResistance
from dndsim.features.species.dwarf.dwarven_resilience import DwarvenResilience
from dndsim.rules.enums import Ability, DamageType

STRONG = {Ability.STRENGTH: 18}

TRIALS = (
    Trial(CelestialResistance, abilities=STRONG, foe_type=DamageType.NECROTIC),
    # Its one use is the first round's.
    Trial(HealingHands, abilities=STRONG, rounds=1),
    # Necrotic Shroud, whose fear is over before the foe's second turn.
    Trial(
        CelestialRevelation,
        abilities={Ability.STRENGTH: 18, Ability.CHARISMA: 14},
        entries=(Entry(CelestialRevelation.ID),),
        rounds=2,
    ),
    # Three uses, one a round.
    Trial(
        BreathWeapon,
        lineage="Red",
        abilities={Ability.STRENGTH: 18, Ability.CONSTITUTION: 16},
        rounds=3,
        attacks=600_000,
    ),
    Trial(DamageResistance, lineage="Red", abilities=STRONG, foe_type=DamageType.FIRE),
    Trial(DwarvenResilience, abilities=STRONG, foe_type=DamageType.POISON),
)
