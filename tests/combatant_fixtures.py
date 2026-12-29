"""`FakeCreature`, a `Combatant` that is no `Creature`, for the tests of `hooks/`,
which need something to hand a context and nothing about a creature."""

from dataclasses import dataclass

from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import InitiativeKey
from dndsim.hooks.contexts import AdvantageLedger, AttackRoll, Combatant
from dndsim.rules.enums import Condition, CreatureType, Outcome, Size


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
    ward_hp: int = 0
    size: Size = Size.MEDIUM
    creature_type: CreatureType = CreatureType.HUMANOID
    armour_class: int = 10
    level: int = 1
    conditions: frozenset[Condition] = frozenset()
    has_taken_turn: bool = False
    position: Cell = Cell(0, 0)

    def has_condition(self, condition: Condition) -> bool:
        return condition in self.conditions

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


_FACES = {
    Outcome.CRITICAL_MISS: 1,
    Outcome.MISS: 9,
    Outcome.HIT: 10,
    Outcome.CRITICAL_HIT: 20,
}


def attack_roll(outcome: Outcome) -> AttackRoll:
    """An attack's d20 thrown at AC 10 with no modifier, and come out as
    `outcome`."""
    roll = AttackRoll()
    roll.throw(ScriptedRng([_FACES[outcome]]), AdvantageLedger(), 0)
    roll.compare(10, crit_threshold=20, critical=False)
    assert roll.outcome is outcome
    return roll
