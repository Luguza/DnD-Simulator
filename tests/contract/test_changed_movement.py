"""Speed, a Fly Speed, a rule of movement and reach, each changed while an
effect lasts (`docs/decisions.md` § w3v).

Creatures are Medium with a Speed of 30 feet, Strength 16 (+3) and proficiency
+2 unless a case says otherwise, so a natural 15 hits AC 10.

Sources: XPHB "Combat" -> Movement and Position (Difficult Terrain, Moving
Around Other Creatures), Opportunity Attacks; Rules Glossary "Speed", "Dash",
"Flying", "Prone", "Grappled", "Unarmed Strike"; the feats and features each
test names.
"""

from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import Any, ClassVar, Final

import pytest

from dndsim.actions.attack import Attack
from dndsim.actions.base import Action
from dndsim.actions.dash import Dash
from dndsim.actions.move import Move
from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.actions.stand_up import StandUp
from dndsim.actions.unarmed import (
    Grapple,
    ShoveDown,
    ShovePush,
    UnarmedStrike,
    grips,
    loosen_grapples,
)
from dndsim.conditions.exhaustion import Exhaustion
from dndsim.conditions.incapacitated import Incapacitated
from dndsim.conditions.prone import Prone
from dndsim.core.geometry import Cell
from dndsim.core.log import EventLog
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect, Stacking
from dndsim.creatures.stats import UNARMED_STRIKE, StatBlock, Weapon
from dndsim.engine.attack import ATTACK
from dndsim.engine.triggers import walk_provoking
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.hooks.contexts import NO_CHOICES, Context
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import (
    Ability,
    MovementRule,
    Outcome,
    SaveOutcome,
    Size,
    WeaponProperty,
)
from weapon_fixtures import GREATSWORD, LONGBOW, LONGSWORD, SHORTSWORD

SCORES: Final = MappingProxyType(
    {**dict.fromkeys(Ability, 10), Ability.STRENGTH: 16}  # +3
)
HP: Final = 60
ORIGIN: Final = Cell(0, 0)
NO_DICE: Final = ScriptedRng([])


def creature(
    name: str = "hero",
    cell: Cell = ORIGIN,
    *,
    size: Size = Size.MEDIUM,
    weapon: Weapon | None = None,
    speed: int = 30,
) -> Creature:
    return Creature(
        name=name,
        stats=StatBlock(abilities=SCORES, max_hp=HP, size=size, speed_ft=speed),
        position=cell,
        weapon=weapon,
    )


def ready(subject: Creature) -> Creature:
    subject.economy.turn_started(subject.pace_ft)
    return subject


def left(subject: Creature) -> int:
    return subject.economy.movement_ft


def give(effect: Effect) -> None:
    assert isinstance(effect.owner, Creature)
    assert effect.owner.effects.apply(effect) is effect


def end(effect: Effect) -> None:
    assert isinstance(effect.owner, Creature)
    effect.owner.effects.remove(effect)


class Gait(Effect):
    """Changes Speed by `change`, and gives a Fly and a Swim Speed."""

    __slots__ = ("change", "fly", "swim")

    ID = "test.gait"
    STACKING = Stacking.STACK

    def __init__(
        self, owner: Creature, change: int = 0, *, fly: int = 0, swim: int = 0
    ) -> None:
        super().__init__(owner)
        self.change, self.fly, self.swim = change, fly, swim

    @property
    def speed_change_ft(self) -> int:
        return self.change

    @property
    def fly_speed_ft(self) -> int:
        return self.fly

    @property
    def swim_speed_ft(self) -> int:
        return self.swim


class Rooted(Effect):
    """Sets Speed to 0."""

    __slots__ = ()

    ID = "test.rooted"
    SPEED_ZERO = True


class Halved(Effect):
    __slots__ = ()

    ID = "test.halved"
    STACKING = Stacking.STACK
    SPEED_HALVED = True


class Doubled(Effect):
    __slots__ = ()

    ID = "test.doubled"
    SPEED_DOUBLED = True


# --- Speed --------------------------------------------------------------------


def test_speed_is_halved_or_doubled_rounding_down() -> None:
    """35 / 2 = 17.5, down to 17; 35 / 4 = 8.75, down to 8; 35 x 2 = 70."""
    hero = creature(speed=35)
    slow = Halved(hero)
    give(slow)
    assert (hero.speed_ft, hero.pace_ft) == (17, 17)
    again = Halved(hero)
    give(again)
    assert (hero.speed_ft, hero.pace_ft) == (8, 8)
    end(slow)
    end(again)
    give(Doubled(hero))
    assert (hero.speed_ft, hero.pace_ft) == (70, 70)


@pytest.mark.parametrize("doubled_first", [True, False])
def test_halved_and_doubled_is_as_it_was(doubled_first: bool) -> None:
    hero = creature(speed=35)
    changes: list[Effect] = [Doubled(hero), Halved(hero)]
    for change in changes if doubled_first else reversed(changes):
        give(change)
    assert (hero.speed_ft, hero.pace_ft) == (35, 35)


@pytest.mark.parametrize("halved_first", [True, False])
def test_what_is_added_is_halved_too(halved_first: bool) -> None:
    """(30 + 10) / 2 = 20, and the Fly Speed of 60 is (60 + 10) / 2 = 35;
    the Swim Speed of 20 is (20 + 10) / 2 = 15."""
    hero = creature()
    changes: list[Effect] = [Halved(hero), Gait(hero, 10, fly=60, swim=20)]
    for change in changes if halved_first else reversed(changes):
        give(change)
    assert (hero.speed_ft, hero.fly_speed_ft, hero.swim_speed_ft) == (20, 35, 15)
    assert (hero.pace_ft, hero.unscaled_speed_ft) == (35, 40)


def test_a_speed_of_nothing_is_not_doubled() -> None:
    """Speed 0, and 30 - 40, which is 0 before it is doubled."""
    for stopped in (Rooted, lambda hero: Gait(hero, -40)):
        hero = creature()
        give(stopped(hero))
        give(Doubled(hero))
        assert (hero.speed_ft, hero.pace_ft) == (0, 0)


def test_speed_halved_mid_turn_leaves_half_less_what_is_walked() -> None:
    """30 / 2 - 10 = 5 feet; free again, 30 - 10 = 20."""
    hero = ready(creature())
    hero.economy.move(10)
    slow = Halved(hero)
    give(slow)
    assert left(hero) == 5
    end(slow)
    assert left(hero) == 20


def test_speed_raised_mid_turn_gives_the_difference_and_takes_it_back() -> None:
    """30 - 10 = 20 left; 40 - 10 = 30; 40 - 15 = 25; 30 - 15 = 15."""
    hero = ready(creature())
    hero.economy.move(10)
    fast = Gait(hero, 10)
    give(fast)
    assert (hero.speed_ft, left(hero)) == (40, 30)
    hero.economy.move(5)
    assert left(hero) == 25
    end(fast)
    assert (hero.speed_ft, left(hero)) == (30, 15)


def test_feet_already_walked_past_the_lower_speed_leave_none() -> None:
    """35 of 40 feet walked, then a Speed of 30."""
    hero = ready(creature())
    fast = Gait(hero, 10)
    give(fast)
    hero.economy.move(35)
    end(fast)
    assert left(hero) == 0
    assert not hero.economy.can_move(5)


def test_speed_lowered_mid_turn_comes_off_what_is_left() -> None:
    """20 walked at 30, then a Speed of 15: none left, and 10 once it ends."""
    hero = ready(creature())
    hero.economy.move(20)
    slow = Gait(hero, -15)
    give(slow)
    assert (hero.speed_ft, left(hero)) == (15, 0)
    end(slow)
    assert left(hero) == 10


def test_a_speed_is_never_below_nothing() -> None:
    """30 - 40, and two changes add: 30 - 40 + 20 = 10."""
    hero = ready(creature())
    give(Gait(hero, -40))
    assert (hero.speed_ft, hero.pace_ft, left(hero)) == (0, 0, 0)
    give(Gait(hero, 20))
    assert (hero.speed_ft, left(hero)) == (10, 10)


def test_speed_0_leaves_no_movement_and_gives_back_the_unspent() -> None:
    hero = ready(creature())
    hero.economy.move(10)
    roots = Rooted(hero)
    give(roots)
    assert (hero.speed_ft, left(hero)) == (0, 0)
    end(roots)
    assert left(hero) == 20


def test_speed_0_is_ahead_of_what_raises_it() -> None:
    hero = ready(creature())
    give(Gait(hero, 10, fly=60, swim=60))
    give(Rooted(hero))
    assert (hero.speed_ft, hero.fly_speed_ft, hero.swim_speed_ft) == (0, 0, 0)
    assert (hero.pace_ft, left(hero)) == (0, 0)


def test_speed_0_leaves_nothing_of_a_dash_either() -> None:
    """XPHB "Dash" adds to the turn's movement, and a Speed of 0 allows none:
    60 feet in hand, then 0, then 60 again."""
    hero = ready(creature())
    Dash(hero).execute(rng=NO_DICE)
    assert left(hero) == 60
    roots = Rooted(hero)
    give(roots)
    assert left(hero) == 0
    end(roots)
    assert left(hero) == 60


def test_a_rooted_creature_that_dashed_does_not_walk() -> None:
    world, hero, goblin = facing(Cell(5, 0))
    Dash(hero).execute(rng=NO_DICE)
    give(Rooted(hero))
    assert not Move(hero, goblin, world=world).is_legal()


def test_a_dash_is_the_speed_as_it_is_now() -> None:
    """30 + 10, and 40 more."""
    hero = ready(creature())
    give(Gait(hero, 10))
    Dash(hero).execute(rng=NO_DICE)
    assert left(hero) == 80


# --- Special speeds -----------------------------------------------------------


class Notes:
    """A `Policy` that notes the movement a turn starts with, and ends it."""

    def __init__(self) -> None:
        self.feet: list[int] = []

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        self.feet.append(actor.economy.movement_ft)


@pytest.mark.parametrize(("fly", "feet"), [(60, 60), (30, 30), (20, 30), (0, 30)])
def test_a_turn_and_a_dash_use_the_higher_of_speed_and_fly_speed(
    fly: int, feet: int
) -> None:
    hero = creature()
    give(Gait(hero, fly=fly))
    world = World()
    world.seat(hero, "heroes")
    notes = Notes()
    take_turn(world, hero, 1, policy=notes, rng=NO_DICE)
    assert notes.feet == [feet]
    assert (hero.speed_ft, hero.fly_speed_ft) == (30, fly)
    Dash(hero).execute(rng=NO_DICE)
    assert left(hero) == 2 * feet


def test_a_fly_speed_gained_and_lost_mid_turn_counts_the_feet_walked() -> None:
    """60 - 20 = 40; 60 - 25 = 35; 30 - 25 = 5; and 60 - 50, then none."""
    hero = ready(creature())
    hero.economy.move(20)
    wings = Gait(hero, fly=60)
    give(wings)
    assert left(hero) == 40
    hero.economy.move(5)
    assert left(hero) == 35
    end(wings)
    assert left(hero) == 5
    again = Gait(hero, fly=60)
    give(again)
    hero.economy.move(25)
    end(again)
    assert left(hero) == 0


def test_a_special_speed_changes_as_speed_does() -> None:
    """+10, then one level of Exhaustion's -5; no speed it lacks appears."""
    hero = creature()
    give(Gait(hero, fly=60, swim=40))
    give(Gait(hero, 10))
    assert (hero.speed_ft, hero.fly_speed_ft, hero.swim_speed_ft) == (40, 70, 50)
    give(Exhaustion(hero))
    assert (hero.speed_ft, hero.fly_speed_ft, hero.swim_speed_ft) == (35, 65, 45)
    assert hero.pace_ft == 65
    walker = creature("walker")
    give(Gait(walker, 10))
    assert (walker.fly_speed_ft, walker.swim_speed_ft) == (0, 0)


def test_a_swim_speed_moves_nobody() -> None:
    hero = ready(creature())
    give(Gait(hero, swim=60))
    assert (hero.swim_speed_ft, hero.pace_ft, left(hero)) == (60, 30, 30)


def test_a_prone_creature_flies_only_once_it_stands() -> None:
    """A Speed of 30 to crawl with; standing costs 15, and 60 - 15 = 45."""
    hero = creature()
    give(Gait(hero, fly=60))
    give(Prone(hero))
    ready(hero)
    assert (hero.pace_ft, left(hero)) == (30, 30)
    StandUp(hero).execute(rng=NO_DICE)
    assert (hero.pace_ft, left(hero)) == (60, 45)


def test_a_flyer_knocked_prone_has_its_speed_to_crawl_with() -> None:
    """20 of 60 flown: 30 - 20 = 10."""
    hero = creature()
    give(Gait(hero, fly=60))
    ready(hero)
    hero.economy.move(20)
    give(Prone(hero))
    assert left(hero) == 10


# --- Rules of movement --------------------------------------------------------


def excepting(rule: MovementRule) -> type[Effect]:
    """An effect that excepts its holder from `rule`."""

    class Excepted(Effect):
        __slots__ = ()

        ID = "test.excepted"
        MOVEMENT_RULES: ClassVar[frozenset[MovementRule]] = frozenset({rule})

    return Excepted


def facing(
    at: Cell, *, size: Size = Size.MEDIUM, speed: int = 30, weapon: Weapon | None = None
) -> tuple[World, Creature, Creature]:
    """The hero at the origin, its turn started, and a goblin."""
    hero = creature(size=size, speed=speed, weapon=weapon)
    goblin = creature("goblin", at)
    world = World()
    world.seat(ready(hero), "heroes")
    world.seat(goblin, "monsters")
    return world, hero, goblin


def wall(world: World, *, size: Size = Size.MEDIUM) -> list[Creature]:
    """Enemies on `x = 1`, too long a line to walk round this turn."""
    line = [creature(f"wall{y}", Cell(1, y), size=size) for y in range(-7, 8)]
    for one in line:
        world.seat(one, "monsters")
    return line


def crossing(world: World, hero: Creature, goblin: Creature) -> int | None:
    """What the hero has left once it has crossed the wall to the goblin at
    (4, 0), `None` if it does not. It is put back before."""
    hero.position = Cell(0, 0)
    ready(hero)
    move = Move(hero, goblin, world=world)
    if move.is_legal():
        move.execute(rng=NO_DICE)
    return left(hero) if hero.position.x == 3 else None


@pytest.mark.parametrize(
    ("rule", "mover", "walls"),
    [
        # XPHB Monk, Cloak of Shadows: "occupied spaces as if they were
        # Difficult Terrain".
        (MovementRule.PASSES_CREATURES, Size.MEDIUM, Size.MEDIUM),
        (MovementRule.PASSES_CREATURES, Size.MEDIUM, Size.SMALL),
        # XPHB Halfling Nimbleness: "a size larger than you".
        (MovementRule.PASSES_LARGER, Size.SMALL, Size.MEDIUM),
    ],
)
def test_a_wall_is_passed_while_the_rule_is_changed(
    rule: MovementRule, mover: Size, walls: Size
) -> None:
    """Three squares and 5 feet for the wall's Difficult Terrain: 20 of 30."""
    world, hero, goblin = facing(Cell(4, 0), size=mover)
    wall(world, size=walls)
    assert crossing(world, hero, goblin) is None
    leave = excepting(rule)(hero)
    give(leave)
    assert crossing(world, hero, goblin) == 10
    end(leave)
    assert crossing(world, hero, goblin) is None


@pytest.mark.parametrize("walls", [Size.MEDIUM, Size.SMALL])
def test_only_a_larger_creature_is_passed_for_being_larger(walls: Size) -> None:
    world, hero, goblin = facing(Cell(4, 0))
    wall(world, size=walls)
    give(excepting(MovementRule.PASSES_LARGER)(hero))
    assert crossing(world, hero, goblin) is None


@pytest.mark.parametrize(
    ("rule", "size"),
    [
        (MovementRule.PASSES_CREATURES, Size.MEDIUM),
        (MovementRule.PASSES_LARGER, Size.SMALL),
    ],
)
def test_a_space_passed_is_not_stopped_in(rule: MovementRule, size: Size) -> None:
    """The first square costs 10 feet, all there is, and is taken."""
    world, hero, goblin = facing(Cell(4, 0), size=size, speed=10)
    wall(world)
    give(excepting(rule)(hero))
    assert not Move(hero, goblin, world=world).is_legal()


def test_difficult_terrain_costs_nothing_extra_while_it_is_ignored() -> None:
    """XPHB Speedy: three squares past the Incapacitated, 20 feet or 15."""
    world, hero, goblin = facing(Cell(4, 0))
    for one in wall(world):
        give(Incapacitated(one))
    assert crossing(world, hero, goblin) == 10
    speedy = excepting(MovementRule.IGNORES_DIFFICULT_TERRAIN)(hero)
    give(speedy)
    assert crossing(world, hero, goblin) == 15
    end(speedy)
    assert crossing(world, hero, goblin) == 10


def test_ignoring_difficult_terrain_passes_nobody() -> None:
    world, hero, goblin = facing(Cell(4, 0))
    wall(world)
    give(excepting(MovementRule.IGNORES_DIFFICULT_TERRAIN)(hero))
    assert crossing(world, hero, goblin) is None


@pytest.mark.parametrize(
    ("foe", "freely"), [(Size.SMALL, 10), (Size.MEDIUM, 10), (Size.LARGE, 0)]
)
def test_a_creature_of_its_size_or_smaller_is_dragged_freely(
    foe: Size, freely: int
) -> None:
    """XPHB Grappler, "Fast Wrestler". The goblin is four squares off: 20 feet
    at 5 a square; at 10, 30 feet run out after three."""
    world, hero, goblin = facing(Cell(-5, 0))
    held = creature("held", Cell(1, 0), size=foe)
    world.seat(held, "monsters")
    outcome = Grapple(hero, held, world=world).execute(rng=ScriptedRng([2]))
    assert outcome is SaveOutcome.FAILURE

    def drag() -> tuple[int, int]:
        hero.position, held.position = Cell(0, 0), Cell(1, 0)
        ready(hero)
        walked = Move(hero, goblin, world=world).execute(rng=NO_DICE)
        there = hero.position
        assert held.position == Cell(there.x + 1, there.y)
        return len(walked), left(hero)

    assert drag() == (3, 0)
    wrestler = excepting(MovementRule.DRAGS_FREELY)(hero)
    give(wrestler)
    assert drag() == ((4, 10) if freely else (3, 0))
    end(wrestler)
    assert drag() == (3, 0)


def test_standing_up_takes_five_feet_while_the_rule_is_changed() -> None:
    """XPHB Athlete, "Hop Up": 30 - 5 = 25; half of 30 leaves 15."""
    hero = creature()
    athlete = excepting(MovementRule.STANDS_FOR_FIVE)(hero)
    give(athlete)
    give(Prone(hero))
    ready(hero).economy.move(25)
    assert StandUp(hero).is_legal()
    ready(hero)
    StandUp(hero).execute(rng=NO_DICE)
    assert left(hero) == 25

    end(athlete)
    give(Prone(hero))
    ready(hero).economy.move(25)
    assert not StandUp(hero).is_legal()
    ready(hero)
    StandUp(hero).execute(rng=NO_DICE)
    assert left(hero) == 15


def test_nobody_stands_at_speed_0() -> None:
    """XPHB "Prone": "If your Speed is 0, you can't right yourself"."""
    hero = ready(creature())
    give(excepting(MovementRule.STANDS_FOR_FIVE)(hero))
    give(Prone(hero))
    give(Rooted(hero))
    assert not StandUp(hero).is_legal()


# --- Reach --------------------------------------------------------------------


class Attunement(Effect):
    """XPHB Warrior of the Elements, Elemental Attunement (Reach)."""

    __slots__ = ()

    ID = "test.attunement"

    def reach_bonus_ft(self, weapon: Weapon) -> int:
        return 10 if weapon == UNARMED_STRIKE else 0


class Roots(Effect):
    """XPHB Path of the World Tree, Battering Roots."""

    __slots__ = ()

    ID = "test.roots"

    def reach_bonus_ft(self, weapon: Weapon) -> int:
        lengthened = {WeaponProperty.HEAVY, WeaponProperty.VERSATILE}
        return 0 if weapon.ranged or lengthened.isdisjoint(weapon.properties) else 10


@pytest.mark.parametrize("option", [UnarmedStrike, Grapple, ShoveDown, ShovePush])
def test_every_unarmed_strike_reaches_15_feet_while_it_is_lengthened(
    option: Any,
) -> None:
    """The goblin stands 15 feet off, then 20."""
    world, monk, goblin = facing(Cell(3, 0))
    strike = option(monk, goblin, world=world)
    assert (monk.reach_ft, strike.is_legal()) == (5, False)
    attuned = Attunement(monk)
    give(attuned)
    assert (monk.reach_ft, strike.is_legal()) == (15, True)
    goblin.position = Cell(4, 0)
    assert not strike.is_legal()
    goblin.position = Cell(3, 0)
    end(attuned)
    assert (monk.reach_ft, strike.is_legal()) == (5, False)


def test_a_fist_that_reaches_lengthens_no_sword() -> None:
    world, monk, goblin = facing(Cell(2, 0), weapon=SHORTSWORD)
    give(Attunement(monk))
    assert not Attack(monk, goblin, world=world).is_legal()
    assert UnarmedStrike(monk, goblin, world=world).is_legal()
    assert monk.reach_ft == 15


def test_a_blow_from_15_feet_is_not_one_from_within_5() -> None:
    """XPHB "Prone": Disadvantage from farther than 5 feet, so two d20s. The
    15 is thrown away for the 1."""
    world, monk, goblin = facing(Cell(3, 0))
    give(Attunement(monk))
    give(Prone(goblin))
    rng = ScriptedRng([15, 1])
    UnarmedStrike(monk, goblin, world=world).execute(rng=rng)
    assert rng.exhausted
    assert goblin.hp == HP


@pytest.mark.parametrize(
    ("weapon", "reach"), [(GREATSWORD, 15), (LONGSWORD, 15), (SHORTSWORD, 5)]
)
def test_a_heavy_or_versatile_weapon_reaches_10_feet_farther(
    weapon: Weapon, reach: int
) -> None:
    world, hero, goblin = facing(Cell(3, 0), weapon=weapon)
    roots = Roots(hero)
    give(roots)
    assert (hero.reach_ft, hero.reach_with(weapon)) == (reach, reach)
    assert hero.reach_with(UNARMED_STRIKE) == 5
    attack = Attack(hero, goblin, world=world)
    assert attack.is_legal() is (reach == 15)
    end(roots)
    assert hero.reach_ft == 5
    assert not attack.is_legal()


def test_a_heavy_bow_is_no_melee_weapon() -> None:
    hero = creature(weapon=LONGBOW)
    give(Roots(hero))
    assert hero.reach_ft == 5


def test_a_grapple_holds_as_far_as_it_reaches() -> None:
    """XPHB "Grappled": it ends when the distance "exceeds the grapple's
    range". Held at 15 feet; not at 20, nor at 15 with the reach gone."""
    for away, ended, holds in ((3, False, True), (4, False, False), (3, True, False)):
        world, monk, goblin = facing(Cell(3, 0))
        attuned = Attunement(monk)
        give(attuned)
        Grapple(monk, goblin, world=world).execute(rng=ScriptedRng([2]))
        assert [grip.target for grip in grips(monk)] == [goblin]
        goblin.position = Cell(away, 0)
        if ended:
            end(attuned)
        loosen_grapples(world, monk)
        assert bool(grips(monk)) is holds


def test_a_walk_stops_where_the_longer_reach_begins() -> None:
    """25 feet off: 10 feet bring it within 15."""
    world, monk, goblin = facing(Cell(5, 0))
    give(Attunement(monk))
    Move(monk, goblin, world=world).execute(rng=NO_DICE)
    assert (monk.position.x, left(monk)) == (2, 20)


# --- The Opportunity Attack ---------------------------------------------------


class Yes:
    """Answers every gate with yes."""

    def answer(
        self, gate_id: str, source: HookSource, ctx: Context
    ) -> Mapping[str, Any] | None:
        return NO_CHOICES


def threatened(
    weapon: Weapon | None, faces: list[int]
) -> tuple[World, Creature, Creature, ScriptedRng]:
    """A monk at the origin that takes every Opportunity Attack, and a runner."""
    world = World(log=EventLog())
    monk, runner = creature("monk", weapon=weapon), creature("runner")
    world.seat(monk, "heroes")
    world.seat(runner, "monsters")
    rng = ScriptedRng(faces)
    monk.dispatcher.bind(gate=Yes())
    monk.attach(OpportunityAttacks(monk, world=world, rng=rng))
    return world, monk, runner, rng


def step(world: World, runner: Creature, start: int) -> list[tuple[object, ...]]:
    """The attacks drawn by a step east from `start`."""
    runner.position = Cell(start, 0)
    walk_provoking(runner, (Cell(start + 1, 0),), world, charge=False)
    assert world.log is not None
    return [record for record in world.log if record[0] == ATTACK]


@pytest.mark.parametrize("weapon", [None, SHORTSWORD])
def test_leaving_the_longer_reach_draws_the_fist(weapon: Weapon | None) -> None:
    """15 + 3 + 2 = 20 hits, for 1 + 3 = 4. A step from 5 to 10 feet, or from
    10 to 15, leaves no reach."""
    world, monk, runner, rng = threatened(weapon, [15])
    give(Attunement(monk))
    assert step(world, runner, 1) == []
    assert step(world, runner, 2) == []
    assert step(world, runner, 3) == [
        (ATTACK, "monk", "runner", UNARMED_STRIKE.name, Outcome.HIT, 4)
    ]
    assert (runner.hp, monk.economy.reactions) == (HP - 4, 0)
    assert rng.exhausted


def test_the_longer_reach_gone_the_sword_guards_5_feet() -> None:
    """15 + 3 + 2 = 20 hits, for 1d6 (4) + 3 = 7."""
    world, monk, runner, _ = threatened(SHORTSWORD, [15, 4])
    attuned = Attunement(monk)
    give(attuned)
    end(attuned)
    assert step(world, runner, 3) == []
    assert step(world, runner, 1) == [
        (ATTACK, "monk", "runner", "Shortsword", Outcome.HIT, 7)
    ]


def test_a_lengthened_weapon_makes_the_opportunity_attack() -> None:
    """2d6 (1, 1) + 3 = 5."""
    world, hero, runner, _ = threatened(GREATSWORD, [15, 1, 1])
    give(Roots(hero))
    assert step(world, runner, 1) == []
    assert step(world, runner, 3) == [
        (ATTACK, "monk", "runner", "Greatsword", Outcome.HIT, 5)
    ]
