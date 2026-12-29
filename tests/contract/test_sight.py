"""Where creatures stand to one another and who sees whom: the `Combatant`
view of a creature, and the attack rolls, checks, effects and Opportunity
Attacks that ask it.

Every creature is built by `creature()`: level 5 (proficiency +3), Strength 18
(+4), Dexterity 14 (+2), natural AC 15 and 40 hit points. A greatsword swings
at natural + 7 for 2d6 + 4, a longbow at natural + 5 for 1d8 + 2, so a natural
17 hits AC 15 with either and a natural 3 misses. Two d20s are scripted for a
roll with Advantage or Disadvantage and one for a roll with neither or both.

Sources: XPHB (2024) "Combat" (Opportunity Attacks, Ranged Attacks in Close
Combat), Rules Glossary "Blinded", "Blindsight", "Dodge", "Frightened",
"Invisible"; `docs/decisions.md` § w3p.
"""

from types import MappingProxyType
from typing import Final

import pytest

from dndsim.actions.dodge import Dodge
from dndsim.conditions.base import Condition
from dndsim.conditions.blinded import Blinded
from dndsim.conditions.frightened import Frightened
from dndsim.conditions.incapacitated import Incapacitated
from dndsim.conditions.invisible import Invisible
from dndsim.conditions.paralyzed import Paralyzed
from dndsim.conditions.petrified import Petrified
from dndsim.conditions.poisoned import Poisoned
from dndsim.conditions.stunned import Stunned
from dndsim.conditions.unconscious import Unconscious
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.creatures.stats import Armour, StatBlock, Weapon
from dndsim.engine.attack import resolve_attack
from dndsim.engine.triggers import walk_provoking
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.hooks.contexts import (
    AbilityCheckContext,
    Combatant,
    InitiativeContext,
    LeaveReachContext,
    TurnContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.definitions import ON_ABILITY_CHECK, ON_INITIATIVE_ROLL
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import (
    Ability,
    ActionCost,
    CreatureType,
    DamageType,
    Outcome,
    Size,
    WeaponProperty,
)
from dndsim.rules.enums import Condition as Name
from weapon_fixtures import GREATSWORD, LONGBOW

SCORES: Final = MappingProxyType(
    {
        **dict.fromkeys(Ability, 10),
        Ability.STRENGTH: 18,  # +4
        Ability.DEXTERITY: 14,  # +2
    }
)
LOW: Final = 3
HIGH: Final = 17

PIKE: Final = Weapon(
    name="Pike",
    damage=Dice(1, 10),
    damage_type=DamageType.PIERCING,
    properties=frozenset({WeaponProperty.REACH}),
    reach_ft=10,
)


ORIGIN: Final = Cell(0, 0)


def creature(
    name: str,
    cell: Cell = ORIGIN,
    *,
    weapon: Weapon = GREATSWORD,
    size: Size = Size.MEDIUM,
) -> Creature:
    return Creature(
        name=name,
        stats=StatBlock(abilities=SCORES, max_hp=40, level=5, size=size),
        position=cell,
        weapon=weapon,
        armour=Armour.natural(15),
    )


def seated(
    *sides: tuple[Creature, str], opaque: frozenset[Cell] = frozenset()
) -> World:
    world = World(opaque=opaque)
    for one, side in sides:
        world.seat(one, side)
    return world


def impose(victim: Creature, *conditions: type[Condition]) -> None:
    for condition in conditions:
        assert victim.effects.apply(condition(victim)) is not None


def outcome(
    attacker: Creature, defender: Creature, faces: list[int], world: World | None = None
) -> Outcome | None:
    """One attack on `faces`, every one of which it must roll."""
    rng = ScriptedRng(faces)
    result = resolve_attack(attacker, defender, rng=rng, world=world)
    assert rng.exhausted
    return result.outcome


# The damage faces that follow a greatsword's and a longbow's hit.
SWORD: Final = [1, 1]
ARROW: Final = [1]


# --- Where, and on whose side -------------------------------------------------


def test_within_measures_between_footprints_on_any_side_in_seating_order() -> None:
    """A Large creature at (0, 0) fills (0..1, 0..1): (2, 0) is 5 feet away,
    (3, 0) 10 feet and (4, 0) 15 feet."""
    ogre = creature("ogre", size=Size.LARGE)
    far, foe = creature("far", Cell(4, 0)), creature("foe", Cell(3, 0))
    friend = creature("friend", Cell(2, 0))
    seated((far, "heroes"), (foe, "heroes"), (ogre, "ogres"), (friend, "ogres"))

    assert ogre.within(5) == (friend,)
    assert ogre.within(10) == (foe, friend)
    assert ogre.within(15) == (far, foe, friend)
    assert friend.within(5) == (foe, ogre)
    assert (ogre.distance_to(friend), ogre.distance_to(foe)) == (5, 10)
    assert foe.distance_to(ogre) == 10


def test_the_dead_and_the_departed_are_near_nobody() -> None:
    hero, corpse, gone = creature("hero"), creature("corpse"), creature("gone")
    world = seated((hero, "a"), (corpse, "b"), (gone, "b"))
    assert hero.within(5) == (corpse, gone)

    corpse.die()
    assert hero.within(5) == (gone,)
    world.leave(gone)
    assert hero.within(5) == ()
    assert gone.within(5) == ()


def test_sides_make_allies_and_enemies_and_a_creature_is_neither_to_itself() -> None:
    hero, friend, foe = creature("hero"), creature("friend"), creature("foe")
    seated((hero, "a"), (friend, "a"), (foe, "b"))

    assert hero.is_ally_of(friend) and friend.is_ally_of(hero)
    assert hero.is_enemy_of(foe) and foe.is_enemy_of(hero)
    assert not hero.is_enemy_of(friend)
    assert not hero.is_ally_of(foe)
    assert not hero.is_ally_of(hero)
    assert not hero.is_enemy_of(hero)


def test_a_creature_in_no_encounter_answers_every_question() -> None:
    hero, other = creature("hero"), creature("other", Cell(2, 0))

    def answers(one: Combatant, two: Combatant) -> None:
        assert one.within(100) == ()
        assert not one.is_ally_of(two)
        assert not one.is_enemy_of(two)
        assert one.can_see(two)
        assert one.distance_to(two) == 10
        assert not one.has_taken_turn
        assert one.conditions == frozenset()

    answers(hero, other)
    # The other one seated changes nothing between them.
    seated((other, "a"))
    answers(hero, other)
    answers(other, hero)


def test_creatures_in_two_encounters_are_strangers() -> None:
    hero, other = creature("hero"), creature("other")
    seated((hero, "a"))
    seated((other, "a"))
    assert not hero.is_ally_of(other)
    assert not hero.is_enemy_of(other)
    assert hero.within(5) == ()


# --- What a creature is -------------------------------------------------------


def test_size_type_level_and_ac_are_the_stat_blocks() -> None:
    beast = Creature(
        name="bear",
        stats=StatBlock(
            abilities=SCORES,
            max_hp=30,
            level=4,
            size=Size.LARGE,
            creature_type=CreatureType.BEAST,
        ),
        position=Cell(0, 0),
        armour=Armour.natural(13),
    )
    assert (beast.size, beast.creature_type) == (Size.LARGE, CreatureType.BEAST)
    assert (beast.level, beast.armour_class) == (4, 13)
    assert creature("hero").creature_type is CreatureType.HUMANOID


@pytest.mark.parametrize(
    ("condition", "names"),
    [
        (Poisoned, {Name.POISONED}),
        (Incapacitated, {Name.INCAPACITATED}),
        (Paralyzed, {Name.PARALYZED, Name.INCAPACITATED}),
        (Stunned, {Name.STUNNED, Name.INCAPACITATED}),
        (Petrified, {Name.PETRIFIED, Name.INCAPACITATED}),
        (Unconscious, {Name.UNCONSCIOUS, Name.INCAPACITATED, Name.PRONE}),
    ],
)
def test_conditions_name_what_a_condition_brings_with_it(
    condition: type[Condition], names: set[Name]
) -> None:
    victim = creature("victim")
    assert victim.conditions == frozenset()
    impose(victim, condition)
    assert victim.conditions == names


def test_conditions_are_every_effects_and_end_with_them() -> None:
    victim = creature("victim")
    poison, stun = Poisoned(victim), Stunned(victim)
    victim.effects.apply(poison)
    victim.effects.apply(stun)
    assert victim.conditions == {Name.POISONED, Name.STUNNED, Name.INCAPACITATED}
    victim.effects.remove(stun)
    assert victim.conditions == {Name.POISONED}


class Asks(HookSource):
    """Records whether its owner has taken a turn, as its turn starts."""

    __slots__ = ("answers",)

    ID = "test.asks"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.answers: list[bool] = []

    @hook("on_turn_start")
    def ask(self, ctx: TurnContext) -> R:
        self.answers.append(self.owner.has_taken_turn)
        return R.APPLIED


class Idle:
    """A `Policy` that ends every turn at once."""

    def choose(self, actor: Creature, offered: object) -> None:
        return None


def test_a_turn_is_taken_once_it_has_begun_and_until_the_creature_leaves() -> None:
    hero, foe = creature("hero"), creature("foe")
    asks = Asks(hero)
    hero.attach(asks)
    world = seated((hero, "a"), (foe, "b"))

    def taken() -> tuple[bool, bool]:
        return hero.has_taken_turn, foe.has_taken_turn

    assert taken() == (False, False)
    take_turn(world, hero, 1, policy=Idle(), rng=ScriptedRng([]))
    assert asks.answers == [True]
    assert taken() == (True, False)

    world.leave(hero)
    assert taken() == (False, False)
    world.seat(hero, "a")
    assert taken() == (False, False)


# --- Sight ----------------------------------------------------------------------


def test_a_blinded_creature_sees_only_itself() -> None:
    hero, foe = creature("hero"), creature("foe", Cell(1, 0))
    assert hero.can_see(foe)
    impose(hero, Blinded)
    assert not hero.can_see(foe)
    assert hero.can_see(hero)
    assert foe.can_see(hero)


def test_an_invisible_creature_is_seen_by_itself_alone() -> None:
    hero, foe = creature("hero"), creature("foe", Cell(1, 0))
    impose(foe, Invisible)
    assert not hero.can_see(foe)
    assert foe.can_see(foe)
    assert foe.can_see(hero)


@pytest.mark.parametrize(("cell", "seen"), [(Cell(2, 0), True), (Cell(3, 0), False)])
def test_blindsight_sees_through_both_conditions_within_its_range(
    cell: Cell, seen: bool
) -> None:
    """Blindsight 10 feet: (2, 0) is 10 feet away and (3, 0) is 15."""
    hero, foe = creature("hero"), creature("foe", cell)
    hero.blindsight_ft = 10
    impose(foe, Invisible)
    assert hero.can_see(foe) is seen
    impose(hero, Blinded)
    assert hero.can_see(foe) is seen


def test_blindsight_reaches_a_large_creatures_nearest_square() -> None:
    """A Large creature at (-3, 0) fills x = -3 and -2: 10 feet from (0, 0)."""
    hero, ogre = creature("hero"), creature("ogre", Cell(-3, 0), size=Size.LARGE)
    hero.blindsight_ft = 10
    impose(ogre, Invisible)
    assert hero.can_see(ogre)


@pytest.mark.parametrize(("cell", "seen"), [(Cell(2, 0), True), (Cell(3, 0), False)])
def test_seeing_the_invisible_has_a_range_and_does_not_help_the_blinded(
    cell: Cell, seen: bool
) -> None:
    hero, foe = creature("hero"), creature("foe", cell)
    hero.sees_invisible_ft = 10
    impose(foe, Invisible)
    assert hero.can_see(foe) is seen
    impose(hero, Blinded)
    assert not hero.can_see(foe)


class Senses(Effect):
    """Gives Blindsight 10 feet and sight of the Invisible to 20 feet."""

    __slots__ = ()

    ID = "test.senses"

    @property
    def blindsight_ft(self) -> int:
        return 10

    @property
    def sees_invisible_ft(self) -> int:
        return 20


def test_an_effect_gives_a_sense_while_it_lasts() -> None:
    hero = creature("hero")
    near, far = creature("near", Cell(2, 0)), creature("far", Cell(4, 0))
    impose(near, Invisible)
    impose(far, Invisible)
    senses = Senses(hero)
    hero.effects.apply(senses)
    assert hero.can_see(near) and hero.can_see(far)
    impose(hero, Blinded)
    assert hero.can_see(near) and not hero.can_see(far)
    hero.effects.remove(senses)
    assert not hero.can_see(near)


def test_the_longer_of_two_blindsights_is_the_one_that_counts() -> None:
    hero, foe = creature("hero"), creature("foe", Cell(3, 0))
    impose(hero, Blinded)
    hero.blindsight_ft = 15
    hero.effects.apply(Senses(hero))
    assert hero.can_see(foe)


def test_an_opaque_square_blocks_sight_and_every_sense() -> None:
    hero, foe = creature("hero"), creature("foe", Cell(2, 0))
    hero.blindsight_ft = hero.sees_invisible_ft = 60
    seated((hero, "a"), (foe, "b"), opaque=frozenset({Cell(1, 0)}))
    assert not hero.can_see(foe)
    assert not foe.can_see(hero)
    # Row 1 is clear all the way.
    hero.position, foe.position = Cell(0, 1), Cell(2, 1)
    assert hero.can_see(foe)


def test_a_large_creature_sees_and_is_seen_from_any_square_it_fills() -> None:
    """Both fill rows 0 and 1, x = 0..1 and 5..6. A pillar at (3, 0) leaves row
    1 clear; a wall over (3, 0) and (3, 1) crosses every line between them."""
    low, high = Cell(3, 0), Cell(3, 1)
    for opaque, seen in ((frozenset({low}), True), (frozenset({low, high}), False)):
        ogre = creature("ogre", size=Size.LARGE)
        troll = creature("troll", Cell(5, 0), size=Size.LARGE)
        seated((ogre, "a"), (troll, "b"), opaque=opaque)
        assert ogre.can_see(troll) is seen
        assert troll.can_see(ogre) is seen
    # Between Medium creatures on row 0 the pillar is enough.
    one, two = creature("one"), creature("two", Cell(5, 0))
    seated((one, "a"), (two, "b"), opaque=frozenset({low}))
    assert not one.can_see(two)


# --- Invisible --------------------------------------------------------------------


@pytest.mark.parametrize("sense", ["blindsight_ft", "sees_invisible_ft"])
def test_invisible_is_no_benefit_against_a_creature_that_sees_you(sense: str) -> None:
    """One d20 each way: 17 + 7 = 24 hits, and 3 + 7 = 10 misses."""
    unseen, seer = creature("unseen"), creature("seer", Cell(1, 0))
    impose(unseen, Invisible)
    setattr(seer, sense, 5)
    assert outcome(unseen, seer, [LOW]) is Outcome.MISS
    assert outcome(seer, unseen, [HIGH, *SWORD]) is Outcome.HIT


def test_invisible_keeps_its_benefit_against_everybody_else() -> None:
    unseen, other = creature("unseen"), creature("other", Cell(1, 0))
    seer = creature("seer", Cell(0, 1))
    seer.blindsight_ft = 5
    seated((unseen, "a"), (other, "b"), (seer, "b"))
    impose(unseen, Invisible)
    # Advantage takes the 17, Disadvantage the 3.
    assert outcome(unseen, other, [LOW, HIGH, *SWORD]) is Outcome.HIT
    assert outcome(other, unseen, [HIGH, LOW]) is Outcome.MISS


class Hexed(Effect):
    """An effect whose text requires its target to be seen."""

    __slots__ = ()

    ID = "test.hexed"
    REQUIRES_SIGHT = True


class Burned(Effect):
    """An effect that does not."""

    __slots__ = ()

    ID = "test.burned"


def test_an_invisible_creature_is_missed_by_what_must_see_it() -> None:
    target, caster = creature("target"), creature("caster", Cell(1, 0))
    assert target.effects.apply(Hexed(target, caster=caster)) is not None

    unseen = creature("unseen")
    impose(unseen, Invisible)
    assert unseen.effects.apply(Hexed(unseen, caster=caster)) is None
    assert not any(isinstance(held, Hexed) for held in unseen.effects)
    assert unseen.effects.apply(Burned(unseen, caster=caster)) is not None

    caster.blindsight_ft = 5
    assert unseen.effects.apply(Hexed(unseen, caster=caster)) is not None


def test_an_invisible_creature_may_affect_itself() -> None:
    """A creature sees itself."""
    unseen = creature("unseen")
    impose(unseen, Invisible)
    assert unseen.effects.apply(Hexed(unseen, caster=unseen)) is not None


# --- Frightened -------------------------------------------------------------------


def check_is_hindered(victim: Creature) -> bool:
    """Whether a Wisdom check has Disadvantage; Initiative, a Dexterity check,
    must agree."""
    initiative = InitiativeContext(creature=victim)
    victim.dispatch(ON_INITIATIVE_ROLL, initiative)
    ctx = AbilityCheckContext(creature=victim, ability=Ability.WISDOM, dc=10)
    victim.dispatch(ON_ABILITY_CHECK, ctx)
    assert initiative.had_disadvantage is ctx.had_disadvantage
    return ctx.had_disadvantage


def test_fear_hinders_a_check_only_while_its_source_is_seen() -> None:
    victim, dragon = creature("victim"), creature("dragon", Cell(1, 0))
    victim.effects.apply(Frightened(victim, caster=dragon))
    assert check_is_hindered(victim)

    hidden = Invisible(dragon)
    dragon.effects.apply(hidden)
    assert not check_is_hindered(victim)
    dragon.effects.remove(hidden)
    assert check_is_hindered(victim)

    impose(victim, Blinded)
    assert not check_is_hindered(victim)
    victim.blindsight_ft = 5
    assert check_is_hindered(victim)


def test_fear_of_a_source_behind_a_wall_does_not_hinder_an_attack() -> None:
    """Disadvantage takes the 3 of 17 and 3; behind the wall one d20 of 17
    hits."""
    victim, target = creature("victim"), creature("target", Cell(0, 1))
    dragon = creature("dragon", Cell(2, 0))
    seated(
        (victim, "a"),
        (target, "b"),
        (dragon, "b"),
        opaque=frozenset({Cell(1, 0)}),
    )
    victim.effects.apply(Frightened(victim, caster=dragon))
    assert outcome(victim, target, [HIGH, *SWORD]) is Outcome.HIT
    # (0, 3) has a clear column to (0, 0).
    dragon.position = Cell(0, 3)
    assert outcome(victim, target, [HIGH, LOW]) is Outcome.MISS


# --- Dodge ------------------------------------------------------------------------


def dodging() -> Creature:
    dodger = creature("dodger", Cell(1, 0))
    dodger.economy.turn_started(dodger.speed_ft)
    Dodge(dodger).execute(rng=ScriptedRng([]))
    return dodger


def test_dodge_hinders_an_attacker_the_dodger_sees() -> None:
    assert outcome(creature("foe"), dodging(), [HIGH, LOW]) is Outcome.MISS


def test_dodge_does_not_hinder_an_attacker_the_dodger_cannot_see() -> None:
    """An unseen Invisible attacker has its Advantage uncancelled, and takes
    the 17; seen, it has none and the dodge takes the 3."""
    foe, dodger = creature("foe"), dodging()
    impose(foe, Invisible)
    assert outcome(foe, dodger, [LOW, HIGH, *SWORD]) is Outcome.HIT
    dodger.sees_invisible_ft = 5
    assert outcome(foe, dodger, [HIGH, LOW]) is Outcome.MISS


def test_a_blinded_dodger_hinders_nobody() -> None:
    """Attacks against the Blinded have Advantage, uncancelled: the 17."""
    dodger = dodging()
    impose(dodger, Blinded)
    assert outcome(creature("foe"), dodger, [LOW, HIGH, *SWORD]) is Outcome.HIT


# --- Ranged Attacks in Close Combat ------------------------------------------------


def shot(*, side: str = "foes") -> tuple[Creature, Creature, Creature, World]:
    """An archer at (0, 0), its target 30 feet away, and a third creature on
    `side` 5 feet from the archer."""
    archer = creature("archer", weapon=LONGBOW)
    target, near = creature("target", Cell(6, 0)), creature("near", Cell(0, 1))
    world = seated((archer, "heroes"), (target, "foes"), (near, side))
    return archer, target, near, world


def test_an_adjacent_enemy_that_sees_the_archer_hinders_the_shot() -> None:
    archer, target, _, world = shot()
    assert outcome(archer, target, [HIGH, LOW], world) is Outcome.MISS


@pytest.mark.parametrize("condition", [Blinded, Incapacitated, Stunned])
def test_an_adjacent_enemy_that_cannot_see_or_act_does_not(
    condition: type[Condition],
) -> None:
    archer, target, near, world = shot()
    impose(near, condition)
    assert outcome(archer, target, [HIGH, *ARROW], world) is Outcome.HIT


def test_an_adjacent_ally_does_not_hinder_the_shot() -> None:
    archer, target, _, world = shot(side="heroes")
    assert outcome(archer, target, [HIGH, *ARROW], world) is Outcome.HIT


def test_a_blinded_enemy_with_blindsight_hinders_the_shot() -> None:
    archer, target, near, world = shot()
    impose(near, Blinded)
    near.blindsight_ft = 5
    assert outcome(archer, target, [HIGH, LOW], world) is Outcome.MISS


def test_an_invisible_archer_is_hindered_only_by_an_enemy_that_sees_it() -> None:
    """The target does not see it: Advantage alone takes the 17; with the
    adjacent enemy's Disadvantage the two cancel to one d20."""
    archer, target, near, world = shot()
    impose(archer, Invisible)
    assert outcome(archer, target, [LOW, HIGH, *ARROW], world) is Outcome.HIT
    near.blindsight_ft = 5
    assert outcome(archer, target, [LOW], world) is Outcome.MISS


# --- Opportunity Attacks -------------------------------------------------------------


class Swing(HookSource):
    """An Opportunity Attack that records the square it was made at."""

    __slots__ = ("at",)

    ID = "test.swing"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.at: list[object] = []

    @hook("on_leave_reach", costs=ActionCost.REACTION)
    def swing(self, ctx: LeaveReachContext) -> R:
        self.at.append(ctx.origin)
        return R.APPLIED


def walk_past(
    guard: Creature,
    mover: Creature,
    *path: Cell,
    opaque: frozenset[Cell] = frozenset(),
) -> list[object]:
    """Walk `mover` along `path`; returns the squares `guard` swung at."""
    swing = Swing(guard)
    guard.attach(swing)
    seated((guard, "guards"), (mover, "runners"), opaque=opaque)
    mover.economy.turn_started(mover.speed_ft)
    walk_provoking(mover, path, [guard])
    assert mover.position == path[-1]
    return swing.at


AWAY: Final = (Cell(2, 0), Cell(3, 0))
"""Two steps east from (1, 0), the first of them out of a 5-foot reach."""


def test_a_seen_mover_provokes() -> None:
    guard, mover = creature("guard"), creature("mover", Cell(1, 0))
    assert walk_past(guard, mover, *AWAY) == [Cell(1, 0)]
    assert not guard.economy.can_spend(ActionCost.REACTION)


@pytest.mark.parametrize("hidden", ["blinded guard", "invisible mover"])
def test_an_unseen_mover_provokes_nothing_and_leaves_the_reaction(hidden: str) -> None:
    guard, mover = creature("guard"), creature("mover", Cell(1, 0))
    if hidden == "blinded guard":
        impose(guard, Blinded)
    else:
        impose(mover, Invisible)
    assert walk_past(guard, mover, *AWAY) == []
    assert guard.economy.can_spend(ActionCost.REACTION)


@pytest.mark.parametrize("hidden", ["blinded guard", "invisible mover"])
def test_blindsight_over_the_square_being_left_restores_the_offer(
    hidden: str,
) -> None:
    """Blindsight 5 feet covers (1, 0), which the mover leaves, and not (2, 0),
    where it arrives."""
    guard, mover = creature("guard"), creature("mover", Cell(1, 0))
    guard.blindsight_ft = 5
    if hidden == "blinded guard":
        impose(guard, Blinded)
    else:
        impose(mover, Invisible)
    assert walk_past(guard, mover, *AWAY) == [Cell(1, 0)]
    assert not guard.economy.can_spend(ActionCost.REACTION)


def test_blindsight_shorter_than_the_reach_offers_nothing_at_its_edge() -> None:
    """The mover leaves a 10-foot reach from (2, 0), 10 feet away."""
    guard = creature("guard", weapon=PIKE)
    mover = creature("mover", Cell(1, 0))
    guard.blindsight_ft = 5
    impose(mover, Invisible)
    assert walk_past(guard, mover, *AWAY) == []
    assert guard.economy.can_spend(ActionCost.REACTION)


def test_a_mover_behind_a_wall_provokes_only_from_where_it_is_seen() -> None:
    """A 10-foot reach and an opaque (1, 0): the mover first leaves reach from
    (2, 0), behind it, comes back at (2, 2), in view along the diagonal, and
    leaves from there."""
    guard = creature("guard", weapon=PIKE)
    mover = creature("mover", Cell(2, 0))
    path = (Cell(3, 0), Cell(3, 1), Cell(2, 2), Cell(3, 3))
    swings = walk_past(guard, mover, *path, opaque=frozenset({Cell(1, 0)}))
    assert swings == [Cell(2, 2)]
