"""Combat Superiority (XPHB 93): the Superiority Dice, and what every maneuver asks
of them."""

from typing import Final

from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import Recovery, ResourceSpec
from dndsim.creatures.stats import StatBlock
from dndsim.engine.saves import save_dc
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules.enums import Ability, RecoveryTrigger

__all__ = [
    "IMPROVED",
    "SUPERIORITY",
    "CombatSuperiority",
    "has_die",
    "maneuver_dc",
    "mark_maneuver",
    "spend_die",
    "superiority_die",
    "use_maneuver",
]

SUPERIORITY: Final = "fighter.battle_master.combat_superiority"
"""The pool of Superiority Dice."""

IMPROVED: Final = "fighter.battle_master.improved_combat_superiority"
"""The feature that makes each a d10."""

_RESTS: Final = (RecoveryTrigger.SHORT_REST, RecoveryTrigger.LONG_REST)


class CombatSuperiority(Feature):
    """The pool, which the maneuvers spend, each a feature gated by its own id.
    The Builder counts the maneuvers known.
    `used` is whether the owner's latest attack has had its one maneuver."""

    __slots__ = ("used",)

    ID = SUPERIORITY
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 93",
        "Many maneuvers enhance an attack in some way. You can use only one maneuver "
        "per attack. Superiority Dice. You have four Superiority Dice, which are d8. "
        "A Superiority Die is expended when you use it. You regain all expended "
        "Superiority Dice when you finish a Short or Long Rest. You gain an "
        "additional Superiority Die when you reach Fighter levels 7 (five dice total) "
        "and 15 (six dice total). Saving Throws. If a maneuver requires a saving "
        "throw, the DC equals 8 plus your Strength or Dexterity modifier (your "
        "choice) and Proficiency Bonus.",
    )
    EXPECTATION = "Nothing by itself: the dice are spent by features of their own"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.used = False
        recovery = tuple(Recovery(rest) for rest in _RESTS)
        owner.resources.add(
            ResourceSpec(self.ID, "Superiority Dice", _number, recovery)
        )

    # Before a maneuver that claims the attack as it is declared.
    @hook("on_declare_attack", phase=Phase.EARLY, order=-1)
    def next_attack(self, ctx: AttackDeclaredContext) -> R:
        """Forgets the last attack's maneuver."""
        if not self.used:
            return R.SKIPPED
        self.used = False
        return R.APPLIED


def _number(stats: StatBlock) -> int:
    """How many dice: the prose's, there being no table of them."""
    return 4 + (stats.level >= 7) + (stats.level >= 15)


def superiority_die(creature: Creature) -> Dice:
    """The Superiority Die of `creature` now."""
    improved = any(held.ID == IMPROVED for held in creature.dispatcher.sources())
    return Dice(1, 10 if improved else 8)


def has_die(creature: Creature) -> bool:
    """Whether `creature` has a Superiority Die left."""
    return creature.resources.can_spend(SUPERIORITY)


def spend_die(creature: Creature) -> Dice:
    """Expend one of the dice, which must be left, and return what to roll. For a
    maneuver that is not on an attack of the owner's."""
    creature.resources.spend(SUPERIORITY)
    return superiority_die(creature)


def mark_maneuver(creature: Creature) -> bool:
    """Make the attack of `creature` under way have its one maneuver, and return
    whether it had none. For a maneuver whose die is already expended."""
    for held in creature.dispatcher.sources():
        if isinstance(held, CombatSuperiority) and not held.used:
            held.used = True
            return True
    return False


def use_maneuver(creature: Creature) -> Dice | None:
    """Use a maneuver on the attack of `creature` under way: expend a die and return
    it, or `None` when the attack has had one or no die is left."""
    if not has_die(creature) or not mark_maneuver(creature):
        return None
    return spend_die(creature)


def maneuver_dc(creature: Creature) -> int:
    """The DC of a maneuver's save, by the better of the two abilities."""
    return max(
        save_dc(creature, Ability.STRENGTH), save_dc(creature, Ability.DEXTERITY)
    )
