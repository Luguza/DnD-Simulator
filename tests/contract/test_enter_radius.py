"""`on_enter_radius`: the step that brings a creature within the radius a source
sets, however it moves.

Squares are of the bottom row, 5 feet apart; the watcher stands at 0 unless a
case says otherwise. Sources: ROADMAP `w3w`; `docs/hooks.md`
`EnterRadiusContext`; XPHB (2024) "Movement and Position", "Grappling",
"Unarmed Strike" -> Shove; Rules Glossary "Teleportation", "Disengage".
"""

from collections.abc import Callable
from types import MappingProxyType
from typing import Any, Final

import pytest

from dndsim.actions.disengage import Disengage
from dndsim.actions.move import Move
from dndsim.conditions.prone import Prone
from dndsim.core.errors import FeatureContractError
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.creatures.stats import Armour, StatBlock
from dndsim.engine.damage import resolve_damage
from dndsim.engine.forced_movement import pull, push, teleport
from dndsim.engine.triggers import walk_provoking
from dndsim.engine.world import World
from dndsim.hooks.contexts import (
    Amount,
    DealDamage,
    FollowUp,
    Push,
    Teleport,
)
from dndsim.hooks.decorator import R
from dndsim.hooks.registry import Phase
from dndsim.rules.enums import Ability, ActionCost, DamageType, Size
from interaction_fixtures import creature
from observer_fixtures import (
    HP,
    Act,
    ask,
    cells,
    kind,
    line,
    listen,
    ready,
    seat_at,
    skip,
)

FIRE: Final = DamageType.FIRE
Crossings = list[tuple[object, ...]]


class Halted(Effect):
    """Speed 0."""

    __slots__ = ()

    ID = "test.halted"
    SPEED_ZERO = True


def at(name: str, x: int, *, size: Size = Size.MEDIUM) -> Creature:
    if size is Size.MEDIUM:
        return creature(name, cell=x)
    scores = MappingProxyType(dict.fromkeys(Ability, 10))
    return Creature(
        name=name,
        stats=StatBlock(abilities=scores, max_hp=HP, level=5, size=size),
        position=Cell(x, 0),
        armour=Armour.natural(15),
    )


def watch(
    one: Creature, radius_ft: int, crossings: Crossings, act: Act | None = None
) -> None:
    """Note who enters `radius_ft` of `one`, from where to where, and `act`."""

    def note(ctx: Any) -> None:
        assert ctx.creature is one
        crossings.append((one.name, ctx.mover.name, ctx.origin.x, ctx.mover.position.x))
        if act is not None:
            act(ctx)

    listen(one, "on_enter_radius", note, name="test.watches", radius_ft=radius_ft)


def facing(
    start: int, *, act: Act | None = None, radius_ft: int = 10
) -> tuple[World, Creature, Creature, Crossings]:
    """A watcher at 0 and a mover at `start` with its movement in hand."""
    watcher, mover = at("watcher", 0), at("mover", start)
    world = line(ScriptedRng([]), watcher, mover)
    crossings: Crossings = []
    watch(watcher, radius_ft, crossings, act)
    ready(mover)
    return world, watcher, mover, crossings


# --- The step that crosses --------------------------------------------------------


@pytest.mark.parametrize(
    ("start", "route", "crossed"),
    [
        pytest.param(4, (3, 2, 1), [(3, 2)], id="once, on the step that crosses"),
        pytest.param(2, (1,), [], id="inside already"),
        pytest.param(1, (2, 3, 4), [], id="leaving"),
        pytest.param(6, (5, 4, 3), [], id="stopping short"),
        pytest.param(3, (2, 3, 2), [(3, 2), (3, 2)], id="in, out and in again"),
    ],
)
def test_the_step_that_crosses(
    start: int, route: tuple[int, ...], crossed: list[tuple[int, int]]
) -> None:
    world, _, mover, crossings = facing(start)
    assert walk_provoking(mover, cells(*route), world) == cells(*route)
    assert crossings == [("watcher", "mover", *step) for step in crossed]
    assert mover.economy.movement_ft == 30 - 5 * len(route)


def test_each_source_is_asked_by_its_own_radius() -> None:
    world, watcher, mover, crossings = facing(5, radius_ft=15)
    watch(watcher, 5, crossings)
    walk_provoking(mover, cells(4, 3, 2, 1), world)
    assert crossings == [("watcher", "mover", 4, 3), ("watcher", "mover", 2, 1)]


def test_one_step_into_two_radii_tells_both_sources_once() -> None:
    world, watcher, mover, crossings = facing(9, radius_ft=15)
    watch(watcher, 5, crossings)
    teleport(world, mover, Cell(1, 0))
    assert crossings == [("watcher", "mover", 9, 1)] * 2


def test_every_watcher_is_told_in_initiative_order() -> None:
    first, second, mover = at("first", 0), at("second", 6), at("mover", 3)
    world = line(ScriptedRng([]), second, first, mover)
    first.position, second.position = Cell(0, 1), Cell(0, -1)
    crossings: Crossings = []
    watch(first, 10, crossings)
    watch(second, 10, crossings)
    ready(mover)
    walk_provoking(mover, cells(2), world)
    assert [crossing[0] for crossing in crossings] == ["second", "first"]


@pytest.mark.parametrize(
    ("watching", "moving", "start", "route", "crossed"),
    [
        pytest.param(Size.LARGE, Size.MEDIUM, 4, (3, 2), [(3, 2)], id="large watcher"),
        pytest.param(Size.MEDIUM, Size.LARGE, -4, (-3, -2), [(-3, -2)], id="mover"),
        pytest.param(Size.LARGE, Size.LARGE, -4, (-3, -2), [(-3, -2)], id="both"),
    ],
)
def test_a_large_creature_counts_by_its_footprint(
    watching: Size,
    moving: Size,
    start: int,
    route: tuple[int, ...],
    crossed: list[tuple[int, int]],
) -> None:
    """A radius of 5 feet round a creature whose footprint runs east of its
    anchor: the first square beside any it fills."""
    watcher, mover = at("watcher", 0, size=watching), at("mover", start, size=moving)
    world = line(ScriptedRng([]), watcher, mover)
    crossings: Crossings = []
    watch(watcher, 5, crossings)
    ready(mover)
    walk_provoking(mover, cells(*route), world)
    assert crossings == [("watcher", "mover", *step) for step in crossed]


# --- However it moves -------------------------------------------------------------


def _walk(world: World, mover: Creature, _: Creature) -> None:
    Move(mover, next(iter(world)), world=world).execute(rng=ScriptedRng([]))


def _disengaged(world: World, mover: Creature, other: Creature) -> None:
    Disengage(mover).execute(rng=ScriptedRng([]))
    _walk(world, mover, other)


@pytest.mark.parametrize(
    ("move", "crossed", "end", "spent"),
    [
        pytest.param(_walk, (3, 2), 1, 15, id="a walk"),
        pytest.param(_disengaged, (3, 2), 1, 15, id="a Disengaged walk"),
        pytest.param(
            lambda world, mover, other: push(world, mover, other, 15),
            (3, 2),
            1,
            0,
            id="a push",
        ),
        pytest.param(
            lambda world, mover, other: pull(world, mover, next(iter(world)), 10),
            (3, 2),
            2,
            0,
            id="a pull",
        ),
        pytest.param(
            lambda world, mover, other: teleport(world, mover, Cell(1, 0)),
            (4, 1),
            1,
            0,
            id="a teleport",
        ),
    ],
)
def test_however_a_creature_comes_in(
    move: Callable[[World, Creature, Creature], object],
    crossed: tuple[int, int],
    end: int,
    spent: int,
) -> None:
    world, _, mover, crossings = facing(4)
    other = at("other", 5)
    world.seat(other, "monsters")
    move(world, mover, other)
    assert mover.position.x == end
    assert crossings == [("watcher", "mover", *crossed)]
    assert mover.economy.movement_ft == 30 - spent


def dragging(holder_at: int, held_at: int) -> tuple[World, Creature, Creature]:
    """A creature that drags another along the row."""
    holder, held = at("holder", holder_at), at("held", held_at)
    world = line(ScriptedRng([]), holder, held)
    ready(holder)
    return world, holder, held


def drag(world: World, holder: Creature, held: Creature, *route: int) -> None:
    walk_provoking(holder, cells(*route), world, provokes=False, towing=(held,))


def test_a_dragged_creature_comes_in_too() -> None:
    world, holder, held = dragging(0, 1)
    watcher = at("watcher", 5)
    world.seat(watcher, "monsters")
    crossings: Crossings = []
    watch(watcher, 10, crossings)
    drag(world, holder, held, 1, 2, 3)
    assert crossings == [("watcher", "held", 2, 3), ("watcher", "holder", 2, 3)]


def test_the_watchers_own_movement_tells_it_nothing() -> None:
    world, watcher, mover, crossings = facing(4)
    ready(watcher)
    walk_provoking(watcher, cells(1, 2, 3), world)
    teleport(world, watcher, Cell(9, 0))
    teleport(world, watcher, Cell(3, 0))
    assert crossings == []


@pytest.mark.parametrize("watching", ["holder", "held"])
@pytest.mark.parametrize("held_at", [-1, 1])
def test_two_creatures_that_move_together_do_not_come_nearer(
    watching: str, held_at: int
) -> None:
    """Holder and held stay 5 feet apart, so neither enters 5 feet of the
    other."""
    world, holder, held = dragging(0, held_at)
    crossings: Crossings = []
    watch({"holder": holder, "held": held}[watching], 5, crossings)
    drag(world, holder, held, 1, 2, 3)
    assert holder.distance_to(held) == 5
    assert crossings == []


# --- What a watcher does to the mover ---------------------------------------------


@pytest.mark.parametrize(
    ("request_", "left_at", "hp"),
    [
        pytest.param(
            lambda watcher, mover: DealDamage(mover, Amount(flat=HP), FIRE, watcher),
            2,
            0,
            id="drops it",
        ),
        pytest.param(
            lambda watcher, mover: Push(mover, watcher, 10), 4, HP, id="pushes it"
        ),
        pytest.param(
            lambda watcher, mover: Teleport(mover, Cell(9, 0)), 9, HP, id="moves it"
        ),
    ],
)
def test_a_walk_ends_where_a_watcher_stops_it(
    request_: Callable[[Creature, Creature], FollowUp], left_at: int, hp: int
) -> None:
    world, watcher, mover, crossings = facing(4)
    listen(
        watcher,
        "on_enter_radius",
        ask(request_(watcher, mover)),
        costs=ActionCost.REACTION,
        radius_ft=10,
    )
    assert walk_provoking(mover, cells(3, 2, 1), world) == cells(3, 2)
    assert (mover.position, mover.hp) == (Cell(left_at, 0), hp)
    assert mover.economy.movement_ft == 20
    assert crossings == [("watcher", "mover", 3, 2)]
    assert watcher.economy.reactions == 0


@pytest.mark.parametrize("effect", [Halted, Prone])
def test_a_walk_ends_at_speed_0_or_prone(effect: type[Effect]) -> None:
    world, _, mover, _ = facing(
        4, act=lambda ctx: ctx.apply_effect(mover, effect(mover))
    )
    assert walk_provoking(mover, cells(3, 2, 1), world) == cells(3, 2)
    assert mover.position == Cell(2, 0)


def test_a_slowed_mover_walks_as_far_as_it_can_still_pay_for() -> None:
    """30 - 20 = 10 feet, which two steps have spent."""
    slows = kind(Effect, "test.slows", {})
    slows.speed_change_ft = property(lambda self: -20)  # type: ignore[assignment,method-assign]
    slows.CHANGES_PACE = True
    world, _, mover, _ = facing(
        4, act=lambda ctx: ctx.apply_effect(mover, slows(mover))
    )
    assert walk_provoking(mover, cells(3, 2, 1), world) == cells(3, 2)
    assert mover.economy.movement_ft == 0


@pytest.mark.parametrize(
    "goes",
    [
        pytest.param(
            lambda mover: resolve_damage(mover, {FIRE: HP}, rng=ScriptedRng([])),
            id="dropped",
        ),
        pytest.param(
            lambda mover: setattr(mover, "position", Cell(9, 0)), id="moved away"
        ),
    ],
)
def test_a_creature_the_first_watcher_took_away_enters_no_second_radius(
    goes: Callable[[Creature], object],
) -> None:
    world, _, mover, crossings = facing(4, act=lambda ctx: goes(mover))
    second = at("second", 0)
    second.position = Cell(0, 1)
    seat_at(second, 1)
    world.seat(second, "heroes")
    watch(second, 10, crossings)
    assert walk_provoking(mover, cells(3, 2, 1), world) == cells(3, 2)
    assert [crossing[0] for crossing in crossings] == ["watcher"]


def test_a_watcher_at_0_hit_points_watches_nobody() -> None:
    world, watcher, mover, crossings = facing(4)
    watcher.hp = 0
    walk_provoking(mover, cells(3, 2, 1), world)
    assert crossings == []


# --- The contract with a source ---------------------------------------------------


def test_a_source_that_sets_no_radius_is_refused() -> None:
    watcher, mover = at("watcher", 0), at("mover", 4)
    world = line(ScriptedRng([]), watcher, mover)
    listen(watcher, "on_enter_radius", skip)
    ready(mover)
    with pytest.raises(FeatureContractError, match="radius_ft"):
        walk_provoking(mover, cells(3), world)


def test_an_entry_cannot_be_vetoed() -> None:
    world, watcher, mover, _ = facing(3)
    listen(
        watcher,
        "on_enter_radius",
        lambda ctx: ctx.veto("no"),
        phase=Phase.EARLY,
        radius_ft=10,
    )
    with pytest.raises(FeatureContractError):
        walk_provoking(mover, cells(2), world)


def test_a_source_attached_on_the_way_watches_the_rest_of_the_walk() -> None:
    """The guard, whose reach the mover leaves first, gives the watcher its
    radius."""
    world, watcher, mover, _ = facing(4)
    for source in watcher.dispatcher.sources():
        watcher.detach(source)
    guard = at("guard", 5)
    world.seat(guard, "heroes")
    entered: list[object] = []
    aura = kind(Effect, "test.aura", {"on_enter_radius": entered.append}, radius_ft=10)
    listen(
        guard,
        "on_leave_reach",
        lambda ctx: ctx.apply_effect(watcher, aura(watcher)),
    )
    walk_provoking(mover, cells(3, 2, 1), world)
    assert len(entered) == 1


def test_a_source_that_skips_is_asked_again_next_time() -> None:
    world, watcher, mover, crossings = facing(4)
    asked: list[object] = []

    def decline(ctx: Any) -> R:
        asked.append(ctx.mover)
        return R.SKIPPED

    listen(
        watcher,
        "on_enter_radius",
        decline,
        costs=ActionCost.REACTION,
        radius_ft=10,
    )
    walk_provoking(mover, cells(3, 2, 3, 2), world)
    assert asked == [mover, mover]
    assert watcher.economy.reactions == 1
    assert len(crossings) == 2


def test_a_watcher_that_moves_the_mover_does_not_hide_it_from_the_next() -> None:
    """The review of #134: one step into both radii, and the first watcher
    moves the mover to a square still within the second's 20 feet."""
    first, second, mover = at("first", 0), at("second", -2), at("mover", 3)
    world = line(ScriptedRng([]), first, second, mover)
    crossings: Crossings = []
    watch(first, 10, crossings, lambda ctx: teleport(world, mover, Cell(2, 2)))
    watch(second, 20, crossings)
    ready(mover)
    walk_provoking(mover, cells(2, 1), world)
    assert mover.position == Cell(2, 2)
    assert crossings == [("first", "mover", 3, 2), ("second", "mover", 3, 2)]


def test_a_dragged_creature_a_watcher_moved_enters_the_next_radius_once() -> None:
    """The review of #134: the holder's entry has the held creature teleported
    into another radius, which is that teleport's entry and not the step's."""
    world, holder, held = dragging(0, -1)
    first, second = at("first", 5), at("second", -6)
    world.seat(first, "c")
    world.seat(second, "c")
    crossings: Crossings = []
    watch(first, 10, crossings, lambda ctx: teleport(world, held, Cell(-4, 0)))
    watch(second, 10, crossings)
    drag(world, holder, held, 1, 2, 3)
    assert crossings.count(("second", "held", 2, -4)) == 1
    assert [crossing for crossing in crossings if crossing[0] == "second"] == [
        ("second", "held", 2, -4)
    ]
