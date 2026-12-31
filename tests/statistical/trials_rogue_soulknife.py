"""The trials of the Soulknife's features."""

from collections.abc import Sequence
from typing import Any, ClassVar

from trial import Trial

from dndsim.actions.attack import Attack
from dndsim.actions.base import Action
from dndsim.creatures.creature import Creature
from dndsim.engine.query import enemies_of
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.rogue.soulknife.homing_strikes import HomingStrikes
from dndsim.features.classes.rogue.soulknife.psionic_power import PsionicPower
from dndsim.features.classes.rogue.soulknife.psychic_blades import PsychicBlades
from dndsim.rules.enums import Ability
from soulknife_fixtures import SOULKNIFE_TABLES
from weapon_fixtures import PSYCHIC_BLADE


class BladeAttack(Attack):
    """An attack by an id of its own: a bare `attack` is made with what is held."""

    __slots__ = ()

    ID: ClassVar[str] = "trial.blade_attack"


class EmptyHanded(Feature):
    """Its owner holds nothing and attacks with a Psychic Blade each turn, to put
    `beside` what is done with one."""

    __slots__ = ()

    ID = "trial.empty_handed"
    COMMANDS: ClassVar[tuple[str, ...]] = (BladeAttack.ID,)
    SOURCE_REF = ("trial", "You hold nothing, and can manifest a Psychic Blade.")

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.weapon = None
        owner.makes = (PSYCHIC_BLADE,)

    def commands(self, world: World) -> Sequence[Action[Any]]:
        me, log = self.creature, world.log
        return [
            BladeAttack(me, enemy, weapon=PSYCHIC_BLADE, log=log, world=world)
            for enemy in enemies_of(world, me)
        ]


TRIALS = (
    Trial(
        PsychicBlades,
        tables=SOULKNIFE_TABLES,
        abilities={Ability.DEXTERITY: 18},
        weapon=PSYCHIC_BLADE,
        beside=(EmptyHanded,),
        lacks={"dealt": "the second blade's d4 for the first's d6"},
    ),
    Trial(
        HomingStrikes,
        tables=SOULKNIFE_TABLES,
        level=9,
        abilities={Ability.DEXTERITY: 18},
        weapon=PSYCHIC_BLADE,
        beside=(PsionicPower, EmptyHanded),
        # As long as the eight dice last, at one a round.
        rounds=8,
        attacks=400_000,
    ),
)
