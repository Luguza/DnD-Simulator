"""`FakeCreature`, a `Combatant` that is no `Creature`, for the tests of `hooks/`,
which need something to hand a context and nothing about a creature."""

from dataclasses import dataclass

from dndsim.core.geometry import Cell
from dndsim.core.timeline import InitiativeKey
from dndsim.hooks.contexts import Combatant
from dndsim.rules.enums import Condition, CreatureType, Size


@dataclass(frozen=True, slots=True)
class FakeCreature:
    """The narrowest thing that satisfies `Combatant`, alone in no encounter.

    Everything but its name carries a default; a test that cares says
    so."""

    name: str
    initiative: InitiativeKey = InitiativeKey(
        initiative=20, dexterity=10, player_character=True, tiebreak=0.0
    )
    hp: int = 20
    max_hp: int = 20
    temp_hp: int = 0
    size: Size = Size.MEDIUM
    creature_type: CreatureType = CreatureType.HUMANOID
    armour_class: int = 10
    level: int = 1
    conditions: frozenset[Condition] = frozenset()
    has_taken_turn: bool = False
    position: Cell = Cell(0, 0)

    def distance_to(self, other: Combatant) -> int:
        return 0

    def within(self, distance_ft: int) -> tuple[Combatant, ...]:
        return ()

    def is_ally_of(self, other: Combatant) -> bool:
        return False

    def is_enemy_of(self, other: Combatant) -> bool:
        return False

    def can_see(self, other: Combatant) -> bool:
        return True
