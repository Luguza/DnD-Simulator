"""A walk a handler grants: `MoveUpTo`, resolved at once on anybody's turn.

Creatures are `observer_fixtures`' and `interaction_fixtures.creature()`'s: Speed
30, 60 hit points, AC 15. `HIT` is a greatsword's 10 Slashing.

Sources: ROADMAP `w4k`; XPHB "Withdraw", "Tactical Shift", "Maneuvering Attack",
"Brutal Strike" (Forceful Blow); "Combat" -> Opportunity Attacks, "Difficult
Terrain"; Rules Glossary "Frightened", "Grappled", "Prone"; `docs/decisions.md`
§ w3t.
"""

from collections.abc import Callable, Sequence
from typing import Any, ClassVar, Final

import pytest

from dndsim.actions.base import Action
from dndsim.actions.disengage import Disengaged
from dndsim.actions.move import Move, Retreat
from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.actions.unarmed import Grapple, grips
from dndsim.apl.apl import Apl, Entry
from dndsim.apl.expr import AplLoadError
from dndsim.apl.namespace import Namespace
from dndsim.apl.schema import NamespaceSchema
from dndsim.conditions.frightened import Frightened
from dndsim.conditions.incapacitated import Incapacitated
from dndsim.conditions.poisoned import Poisoned
from dndsim.conditions.prone import Prone
from dndsim.conditions.restrained import Restrained
from dndsim.core.errors import EconomyError, EngineAssemblyError, FeatureContractError
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.creatures.stats import Weapon
from dndsim.engine.aftermath import MAX_WALKS
from dndsim.engine.attack import resolve_attack
from dndsim.engine.triggers import Allowance
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.params import Param
from dndsim.hooks.contexts import (
    Amount,
    Combatant,
    DealDamage,
    FollowUp,
    GiveEffect,
    HitContext,
    Kill,
    MoveUpTo,
    Push,
    StraightToward,
    Teleport,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules.enums import ActionCost, DamageType
from interaction_fixtures import Policy, creature
from observer_fixtures import HIT, HP, Act, ask, cells, line, listen, ready
from weapon_fixtures import GREATSWORD, HANDAXE

REACTION: Final = ActionCost.REACTION
EAST: Final = Cell(10, 0)


class Passive:
    """Ends every turn at once."""

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        return None


# --- The field ----------------------------------------------------------------


def at(name: str, x: int, y: int = 0, **kwargs: Any) -> Creature:
    one: Creature = creature(name, **kwargs)
    one.position = Cell(x, y)
    return one


def field(
    *faces: int, goal: Cell = EAST, others: Sequence[Creature] = (), hp: int = HP
) -> tuple[World, Creature, Creature]:
    """The hero at the origin, and against it the foe at `goal` and `others`."""
    hero = creature("hero", strength=16, hp=hp, weapon=GREATSWORD)
    foe = at("foe", goal.x, goal.y)
    return line(ScriptedRng(faces), hero, foe, *others), hero, foe


def grant(world: World, *requests: FollowUp) -> None:
    """Resolve `requests` as a handler's, no event being open."""
    for request in requests:
        world.aftermath.ask("test.grants", request)
    world.aftermath.settle()


def toward(mover: Creature, foe: Creature, feet: int = 15, **kwargs: Any) -> MoveUpTo:
    return MoveUpTo(mover, feet, StraightToward(foe), **kwargs)


def burn(target: Creature, amount: int) -> DealDamage:
    return DealDamage(target, Amount(flat=amount), DamageType.FIRE, None)


def watch(*creatures: Creature) -> list[str]:
    """Who is offered an Opportunity Attack, as they are; none takes it."""
    offered: list[str] = []
    for one in creatures:

        def note(ctx: Any, name: str = one.name) -> R:
            offered.append(name)
            return R.SKIPPED

        listen(one, "on_leave_reach", note)
    return offered


def guard(world: World, x: int = 0, y: int = 1) -> Creature:
    """An enemy of the hero with a greatsword and its Opportunity Attack."""
    one = at("guard", x, y, strength=16, weapon=GREATSWORD)
    world.seat(one, "monsters")
    one.dispatcher.bind(gate=Policy())
    one.attach(OpportunityAttacks(one, world=world, rng=world.aftermath.generator()))
    return one


def give(target: Creature, *effects: type[Effect]) -> None:
    for effect in effects:
        target.effects.apply(effect(target))


# --- Whose feet they are ------------------------------------------------------


@pytest.mark.parametrize("left", [30, 5, 0])
@pytest.mark.parametrize(
    ("feet", "x"), [(0, 0), (4, 0), (5, 1), (12, 2), (15, 3), (60, 9)]
)
def test_the_feet_are_not_the_turns(left: int, feet: int, x: int) -> None:
    world, hero, foe = field()
    ready(hero)
    hero.economy.move(30 - left)
    grant(world, toward(hero, foe, feet))
    assert hero.position == Cell(x, 0)
    assert hero.economy.movement_ft == left


def test_it_happens_on_another_creatures_turn() -> None:
    world, hero, foe = field()
    ready(hero)
    hero.economy.move(30)
    listen(foe, "on_turn_start", ask(toward(hero, foe)))
    take_turn(world, foe, 1, policy=Passive(), rng=ScriptedRng([]))
    assert hero.position == Cell(3, 0)
    assert hero.economy.movement_ft == 0
    assert foe.economy.movement_ft == 30


def test_an_allowance_is_not_overdrawn() -> None:
    _, hero, _ = field()
    allowance = Allowance(hero, 12)
    allowance.move(10)
    assert allowance.movement_ft == 2
    with pytest.raises(EconomyError):
        allowance.move(5)
    assert allowance.movement_ft == 2
    give(hero, Restrained)
    with pytest.raises(EconomyError):
        allowance.move(1)


# --- Whom it provokes ---------------------------------------------------------


@pytest.mark.parametrize(
    ("spared", "disengaged", "offered"),
    [
        (None, False, []),
        ((), False, ["left", "right"]),
        (("left",), False, ["right"]),
        (("left", "right"), False, []),
        ((), True, []),
    ],
)
def test_whom_the_walk_provokes(
    spared: tuple[str, ...] | None, disengaged: bool, offered: list[str]
) -> None:
    left, right = at("left", 0, 1), at("right", 0, -1)
    world, hero, foe = field(others=(left, right))
    asked = watch(left, right)
    if disengaged:
        give(hero, Disengaged)
    named = {"left": left, "right": right}
    out = None if spared is None else tuple(named[name] for name in spared)

    grant(world, toward(hero, foe, spared=out))

    assert hero.position == Cell(3, 0)
    assert asked == offered


def test_the_turns_own_walk_provokes_after_it() -> None:
    """The granted feet leave `behind`'s reach, and the turn's `ahead`'s."""
    behind, ahead = at("behind", 0, 1), at("ahead", 2, 1)
    world, hero, foe = field(others=(behind, ahead))
    offered = watch(behind, ahead)
    ready(hero)
    grant(world, toward(hero, foe))
    Move(hero, foe, world=world).execute(rng=ScriptedRng([]))
    assert offered == ["ahead"]
    assert hero.distance_to(foe) == 5
    assert hero.economy.movement_ft == 0


# --- The Reaction -------------------------------------------------------------


def announced(one: Creature) -> list[tuple[str, ActionCost | None, Cell]]:
    """Each action `one` is announced to have taken, and where it then stood."""
    taken: list[tuple[str, ActionCost | None, Cell]] = []
    listen(
        one,
        "on_action_taken",
        lambda ctx: taken.append((ctx.action, ctx.cost, one.position)),
    )
    return taken


def test_a_reaction_is_spent_and_announced_once() -> None:
    world, hero, foe = field()
    taken = announced(hero)
    walk = toward(hero, foe, reaction=True)
    grant(world, walk, walk)
    assert hero.position == Cell(3, 0)
    assert hero.economy.reactions == 0
    assert taken == [("test.grants", REACTION, Cell(3, 0))]


def test_a_walk_for_no_reaction_is_no_action() -> None:
    world, hero, foe = field()
    taken = announced(hero)
    grant(world, toward(hero, foe))
    assert hero.economy.reactions == 1
    assert taken == []


@pytest.mark.parametrize(
    ("hinder", "left"),
    [
        (lambda hero, foe: hero.economy.spend(REACTION), 0),
        (lambda hero, foe: give(hero, Incapacitated), 1),
        (lambda hero, foe: give(hero, Restrained), 1),
        (lambda hero, foe: foe.die(), 1),
        (lambda hero, foe: setattr(foe, "position", Cell(1, 0)), 1),
        (
            lambda hero, foe: listen(
                hero, "on_action", lambda ctx: ctx.veto("no"), phase=Phase.EARLY
            ),
            1,
        ),
        (
            lambda hero, foe: listen(
                hero, "on_action", lambda ctx: hero.economy.spend(REACTION)
            ),
            0,
        ),
    ],
    ids=[
        "spent",
        "incapacitated",
        "speed-zero",
        "dead-target",
        "in-reach",
        "vetoed",
        "spent-in-answer",
    ],
)
def test_a_reaction_is_kept_by_who_does_not_walk(
    hinder: Callable[[Creature, Creature], object], left: int
) -> None:
    world, hero, foe = field()
    taken = announced(hero)
    hinder(hero, foe)
    grant(world, toward(hero, foe, reaction=True))
    assert hero.position == Cell(0, 0)
    assert hero.economy.reactions == left
    assert taken == []


# --- What slows or stops it ---------------------------------------------------


@pytest.mark.parametrize("state", ["speed-zero", "dead", "down"])
def test_who_cannot_walk_stays(state: str) -> None:
    world, hero, foe = field()
    if state == "speed-zero":
        give(hero, Restrained)
    elif state == "dead":
        hero.die()
    else:
        hero.hp = 0
    grant(world, toward(hero, foe))
    assert hero.position == Cell(0, 0)


@pytest.mark.parametrize(("feet", "x"), [(5, 0), (15, 1), (20, 2)])
def test_a_prone_creature_crawls(feet: int, x: int) -> None:
    world, hero, foe = field()
    give(hero, Prone)
    grant(world, toward(hero, foe, feet))
    assert hero.position == Cell(x, 0)


@pytest.mark.parametrize(("feet", "x"), [(10, 0), (15, 2), (20, 3)])
def test_a_creature_in_the_way_is_difficult_and_no_place_to_stop(
    feet: int, x: int
) -> None:
    """An Incapacitated enemy on the first square: 10 feet, then 5 each."""
    body = at("body", 1)
    world, hero, foe = field(others=(body,))
    give(body, Incapacitated)
    grant(world, toward(hero, foe, feet))
    assert hero.position == Cell(x, 0)


@pytest.mark.parametrize(("feet", "walked"), [(5, 0), (15, 1), (20, 2)])
def test_a_grappler_drags_its_captive(feet: int, walked: int) -> None:
    captive = at("captive", 1)
    world, hero, foe = field(goal=Cell(-10, 0), others=(captive,))
    hero.weapon = None
    ready(hero)
    Grapple(hero, captive, world=world).execute(rng=ScriptedRng([9]))

    grant(world, toward(hero, foe, feet))

    assert (hero.position, captive.position) == cells(-walked, 1 - walked)
    assert [grip.target for grip in grips(hero)] == [captive]


def test_a_frightened_creature_does_not_approach() -> None:
    world, hero, foe = field()
    hero.effects.apply(Frightened(hero, caster=foe))
    grant(world, toward(hero, foe))
    assert hero.position == Cell(0, 0)


# --- What an Opportunity Attack does to it ------------------------------------


@pytest.mark.parametrize("stop", ["dropped", "speed-zero", "prone"])
def test_a_mover_stopped_on_the_way_stays_where_it_was(stop: str) -> None:
    """The guard at (0, 1) is left by the second step."""
    world, hero, foe = field(*HIT, hp=10 if stop == "dropped" else HP)
    one = guard(world)
    routes: list[tuple[object, ...]] = []
    listen(hero, "on_move", lambda ctx: routes.append((ctx.route, ctx.distance_ft)))
    if stop != "dropped":
        effect = Restrained if stop == "speed-zero" else Prone
        listen(one, "on_hit", ask(GiveEffect(hero, effect(hero))))

    grant(world, toward(hero, foe, spared=()))

    assert hero.position == Cell(1, 0)
    assert hero.is_down is (stop == "dropped")
    assert routes == [(cells(1), 5)]


def test_what_an_opportunity_attack_starts_comes_before_the_next_step() -> None:
    """And what the walk itself starts, the 3, before what was asked for with it."""
    world, hero, foe = field(*HIT)
    one = guard(world)
    listen(one, "on_hit", ask(burn(hero, 5)))
    seen: list[tuple[int, int]] = []
    listen(
        hero, "on_damage_taken", lambda ctx: seen.append((ctx.amount, hero.position.x))
    )
    listen(hero, "on_move", ask(burn(hero, 3)))

    grant(world, toward(hero, foe, spared=()), burn(hero, 1), burn(hero, 2))

    assert seen == [(10, 1), (5, 1), (3, 3), (1, 3), (2, 3)]


def test_a_walk_granted_on_a_walk_ends_it() -> None:
    """The hit on the turn's first step sends the hero 15 feet west; the turn has
    paid for nothing."""
    world, hero, foe = field(*HIT)
    west = at("west", -10)
    world.seat(west, "monsters")
    guard(world, -1, 1)
    ready(hero)
    listen(hero, "on_damage_taken", ask(toward(hero, west)))
    walked = Move(hero, foe, world=world).execute(rng=ScriptedRng([]))
    assert walked == ()
    assert hero.position == Cell(-3, 0)
    assert hero.economy.movement_ft == 30


def test_a_walk_asked_for_in_an_attack_waits_for_all_of_it() -> None:
    world, hero, foe = field(goal=Cell(1, 0))
    away = at("away", -10)
    world.seat(away, "monsters")
    stood: list[Cell] = []
    listen(hero, "on_hit", ask(toward(hero, away)))
    listen(hero, "on_attack_resolved", lambda ctx: stood.append(hero.position))
    resolve_attack(hero, foe, rng=ScriptedRng(HIT), world=world)
    assert stood == [Cell(0, 0)]
    assert hero.position == Cell(-3, 0)


# --- Straight toward ----------------------------------------------------------


@pytest.mark.parametrize(
    ("goal", "wall", "feet", "end"),
    [
        (Cell(6, 0), None, 15, Cell(3, 0)),
        (Cell(0, -6), None, 15, Cell(0, -3)),
        (Cell(5, 5), None, 15, Cell(3, 3)),
        (Cell(-4, 4), None, 30, Cell(-3, 3)),
        (Cell(6, 0), Cell(3, 0), 30, Cell(2, 0)),
        (Cell(6, 6), Cell(3, 3), 30, Cell(2, 2)),
        (Cell(6, 0), Cell(1, 0), 30, Cell(0, 0)),
        (Cell(1, 1), None, 15, Cell(0, 0)),
    ],
)
def test_straight_toward_goes_in_a_line_and_not_round(
    goal: Cell, wall: Cell | None, feet: int, end: Cell
) -> None:
    others = () if wall is None else (at("wall", wall.x, wall.y),)
    world, hero, foe = field(goal=goal, others=others)
    grant(world, toward(hero, foe, feet))
    assert hero.position == end


@pytest.mark.parametrize(
    ("start", "pushed", "end"),
    [(Cell(1, 0), Cell(4, 0), Cell(3, 0)), (Cell(-1, 1), Cell(-4, 4), Cell(-3, 3))],
)
def test_it_follows_a_push(start: Cell, pushed: Cell, end: Cell) -> None:
    """Forceful Blow, asked for at the hit."""
    world, hero, foe = field(goal=start)
    listen(hero, "on_hit", ask(Push(foe, hero, 15), toward(hero, foe)))
    resolve_attack(hero, foe, rng=ScriptedRng(HIT), world=world)
    assert (foe.position, hero.position) == (pushed, end)


def test_a_dead_target_is_not_walked_toward() -> None:
    world, hero, foe = field()
    grant(world, Kill(foe), toward(hero, foe))
    assert hero.position == Cell(0, 0)


# --- Where the policy says ----------------------------------------------------


class Strides(Feature):
    """On a hit its owner walks 30 feet where its entry says."""

    ID = "test.strides"
    SOURCE_REF = ("test", "When you hit, you can move up to your Speed.")
    PARAMS: ClassVar[tuple[Param, ...]] = (
        Param("go", "where to", moves=True, default="hold"),
    )

    def __init__(self, owner: Creature, **kwargs: Any) -> None:
        super().__init__(owner, **kwargs)
        self.chosen: list[Any] = []

    @hook("on_hit", gate=ID)
    def stride(self, ctx: HitContext) -> R:
        self.chosen.append(ctx.choices["go"])
        ctx.follow_up(MoveUpTo(self.creature, 30, ctx.choices["go"]))
        return R.APPLIED


def policy(*go: str) -> Apl:
    """One entry for `Strides`, its `go` written as given or left out."""
    row = Entry(Strides.ID, with_=tuple(("go", text) for text in go))
    return Apl([row], actions=[row.action], params={row.action: Strides.PARAMS})


def struck(*go: str, foe_hp: int = HP, weapon: Weapon = GREATSWORD) -> Any:
    """The hero hits the foe east of it for 10, with `far` 50 feet north; the
    three of them, and the `Strides`."""
    hero = creature("hero", strength=16, weapon=weapon)
    foe, far = at("foe", 1, hp=foe_hp), at("far", 0, 10)
    world = line(ScriptedRng([]), hero, foe, far)
    hero.dispatcher.bind(gate=policy(*go).bind(hero, world))
    strides = Strides(hero)
    hero.attach(strides)
    faces = HIT if weapon is GREATSWORD else (10, 6)
    resolve_attack(hero, foe, rng=ScriptedRng(faces), world=world)
    return hero, foe, far, strides


NEAREST: Final = "toward nearest of enemies until in_reach"


@pytest.mark.parametrize(
    ("go", "weapon", "from_foe", "from_far"),
    [
        ("toward farthest of enemies until in_reach", GREATSWORD, 30, 20),
        (NEAREST, GREATSWORD, 5, 50),
        ("away_from nearest of enemies to 15 ft", GREATSWORD, 15, None),
        ("away_from nearest of enemies to_max_range", GREATSWORD, 35, None),
        ("away_from nearest of enemies to_max_range", HANDAXE, 20, None),
        ("hold", GREATSWORD, 5, 50),
    ],
)
def test_each_form_of_move(
    go: str, weapon: Weapon, from_foe: int, from_far: int | None
) -> None:
    """30 feet, or as few as the form asks. The Handaxe's normal range is 20."""
    hero, foe, far, strides = struck(go, weapon=weapon)
    assert hero.distance_to(foe) == from_foe
    assert from_far is None or hero.distance_to(far) == from_far
    (chosen,) = strides.chosen
    assert chosen is None if go == "hold" else chosen.source == go


def test_a_move_left_out_is_its_default() -> None:
    hero, _, _, strides = struck()
    assert strides.chosen == [None]
    assert hero.position == Cell(0, 0)


def test_the_selector_is_asked_when_the_walk_begins() -> None:
    """The nearest enemy was the foe, which the hit has killed by then."""
    hero, foe, far, _ = struck(NEAREST, foe_hp=10)
    assert foe.dead
    assert hero.distance_to(far) == 20


def heading(text: str, namespace: Namespace) -> Any:
    return Strides.PARAMS[0].compile(text, NamespaceSchema()).fn(namespace)


@pytest.mark.parametrize(
    "go",
    [
        "toward farthest of enemies.within(target.hp) until in_reach",
        "toward trigger.mover until in_reach",
    ],
)
def test_target_and_trigger_are_whom_the_policy_was_asked_about(go: str) -> None:
    """The foe, 20 feet east with 20 hit points; by the walk both roots hold
    `later`, 50 feet north with 60, and hold it still after."""
    later = at("later", 0, 10)
    world, hero, foe = field(goal=Cell(4, 0), others=(later,))
    foe.hp = 20
    namespace = policy().bind(hero, world).namespace
    namespace.target.bind(foe)
    namespace.trigger.offer_movement(foe, Cell(4, 0), Cell(5, 0))
    to = heading(go, namespace)
    namespace.target.bind(later)
    namespace.trigger.offer_movement(later, Cell(0, 10), Cell(0, 11))
    stamp = namespace.trigger.stamp

    grant(world, MoveUpTo(hero, 30, to))

    assert hero.distance_to(foe) == 5
    assert namespace.target.creature is later
    trigger = namespace.trigger
    assert (trigger.mover, trigger.origin) == (later, Cell(0, 10))
    assert (trigger.destination, trigger.stamp) == (Cell(0, 11), stamp)


def test_a_policy_sends_another_creature_by_its_own_nearest() -> None:
    """The ally has `far` nearest and is sent to the hero's nearest."""
    far, ally = at("far", 0, 10), at("ally", 0, 8)
    world, hero, foe = field(goal=Cell(4, 8), others=(far,))
    world.seat(ally, "heroes")
    to = heading(NEAREST, policy().bind(hero, world).namespace)
    grant(world, MoveUpTo(ally, 15, to, spared=(foe,), reaction=True))
    assert (ally.distance_to(foe), ally.distance_to(far)) == (5, 15)
    assert (ally.economy.reactions, hero.economy.reactions) == (0, 1)
    assert hero.position == Cell(0, 0)


@pytest.mark.parametrize(
    "go", ["1", "nearest of enemies", "away_from nearest of enemies to 4 ft", "toward"]
)
def test_a_clause_that_is_no_move_is_refused_at_load(go: str) -> None:
    with pytest.raises(AplLoadError):
        policy(go)


@pytest.mark.parametrize(
    ("go", "reads"),
    [
        ("hold", set()),
        (NEAREST, {"enemies.alive"}),
        ("toward trigger.mover until in_reach", {"trigger.mover"}),
    ],
)
def test_a_move_counts_among_what_a_policy_reads(go: str, reads: set[str]) -> None:
    assert policy(go).reads == reads


@pytest.mark.parametrize(
    "kinds",
    [
        {"options": ("a", "b"), "moves": True},
        {"selects": True, "moves": True},
        {"options": ("a", "b"), "selects": True},
    ],
)
def test_a_parameter_is_of_one_kind(kinds: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        Param("go", "where to", **kinds)


# --- Somebody moved into the way ----------------------------------------------


def reacts(
    one: Creature, *requests: FollowUp, event: str = "on_leave_reach", radius: int = 5
) -> None:
    """`one` asks for `requests` at the first `event` it is offered."""
    answers(one, ask(*requests), event=event, radius=radius)


def answers(
    one: Creature, act: Act, *, event: str = "on_leave_reach", radius: int = 5
) -> None:
    """`one` does `act` at the first `event` it is offered."""
    left = [act]

    def once(ctx: Any) -> R:
        if not left:
            return R.SKIPPED
        left.pop()(ctx)
        return R.APPLIED

    listen(one, event, once, radius_ft=radius if event == "on_enter_radius" else None)


def apart(world: World) -> bool:
    """Whether no two living creatures share a square."""
    squares = [one.position for one in world if not one.dead]
    return len(set(squares)) == len(squares)


def told(mover: Creature) -> list[tuple[Any, int]]:
    routes: list[tuple[Any, int]] = []
    listen(mover, "on_move", lambda ctx: routes.append((ctx.route, ctx.distance_ft)))
    return routes


def test_a_rogue_that_withdraws_onto_the_way_is_not_walked_into() -> None:
    """The case of the review: it lands on the last square of the route."""

    def run(*, answers: bool) -> tuple[World, Creature, Creature, Any]:
        rogue, walker = at("rogue", 0), at("walker", 1)
        enemy, ally = at("enemy", -1, hp=59), at("ally", 4, -4)
        world = line(ScriptedRng([]), rogue, walker, enemy, ally)
        namespace = policy().bind(rogue, world).namespace
        to = heading("away_from lowest_hp of enemies to 60 ft", namespace)
        if answers:
            reacts(rogue, MoveUpTo(rogue, 15, to))
        ready(walker)
        walked = Move(walker, ally, world=world).execute(rng=ScriptedRng([]))
        assert walked[-1] == walker.position
        assert walker.distance_to(ally) == 5
        assert walker.economy.movement_ft == 30 - 5 * len(walked)
        return world, rogue, walker, walked

    _, _, _, planned = run(answers=False)
    world, rogue, walker, _ = run(answers=True)
    assert rogue.position == planned[-1] == Cell(3, -3)
    assert walker.position != rogue.position
    assert apart(world)


def crossing(
    kind: str, event: str, square: Cell | None
) -> tuple[World, Creature, Creature, Any]:
    """The hero walks 30 feet, and on the way somebody reacts by putting an
    enemy on `square`, or, with `None`, nobody does."""
    goal = Cell(-1, 0) if kind == "retreat" else Cell(7, 0)
    leaving = event == "on_leave_reach"
    one = at("reactor", 0, 1) if leaving else at("reactor", 10, 0)
    late = at("late", 0, 20)
    world, hero, foe = field(goal=goal, others=(one, late))
    if square is not None:
        reacts(one, Teleport(late, square), event=event, radius=40)
    routes = told(hero)
    ready(hero)
    if kind == "granted":
        to = heading("toward first of enemies until in_reach", policy_of(hero, world))
        grant(world, MoveUpTo(hero, 30, to, spared=()))
        assert hero.economy.movement_ft == 30
    else:
        walk = (Retreat if kind == "retreat" else Move)(hero, foe, world=world)
        assert walk.execute(rng=ScriptedRng([])) == routes[0][0]
        assert hero.economy.movement_ft == 0
    # Told once, of every square, each beside the one before.
    ((walked, feet),) = routes
    assert (len(walked), feet) == (6, 30)
    assert walked[-1] == hero.position
    path = (Cell(0, 0), *walked)
    pairs = zip(path, path[1:], strict=False)
    assert all(max(abs(a.x - b.x), abs(a.y - b.y)) == 1 for a, b in pairs)
    return world, hero, foe, walked


def policy_of(one: Creature, world: World) -> Namespace:
    return policy().bind(one, world).namespace


@pytest.mark.parametrize("index", [3, -1], ids=["mid-route", "last"])
@pytest.mark.parametrize("event", ["on_leave_reach", "on_enter_radius"])
@pytest.mark.parametrize("kind", ["move", "retreat", "granted"])
def test_a_walk_goes_round_whom_a_reaction_put_in_its_way(
    kind: str, event: str, index: int
) -> None:
    """It arrives as it would have, at no more than the 30 feet it has."""
    planned = crossing(kind, event, None)[-1]
    world, hero, foe, walked = crossing(kind, event, planned[index])
    assert planned[index] not in walked
    assert apart(world)
    assert hero.distance_to(foe) == (35 if kind == "retreat" else 5)


@pytest.mark.parametrize("event", ["on_leave_reach", "on_enter_radius"])
@pytest.mark.parametrize("kind", ["move", "retreat", "granted"])
def test_a_reaction_that_blocks_nothing_leaves_the_route(kind: str, event: str) -> None:
    planned = crossing(kind, event, None)[-1]
    assert crossing(kind, event, Cell(0, 15))[-1] == planned


@pytest.mark.parametrize(
    ("who", "feet", "x"),
    [
        ("ally", 15, 2),
        ("ally", 20, 4),
        ("ally", 30, 6),
        ("enemy", 30, 2),
        # Difficult Terrain: 5, 5, 10, 5, 5.
        ("incapacitated", 20, 2),
        ("incapacitated", 25, 4),
        ("incapacitated", 30, 5),
    ],
)
def test_whom_a_straight_walk_may_pass_when_they_land_on_it(
    who: str, feet: int, x: int
) -> None:
    """On (3, 0), as the hero leaves the reach of (0, 1)."""
    one, late = at("reactor", 0, 1), at("late", 0, 20)
    world, hero, foe = field(others=(one,))
    world.seat(late, "heroes" if who == "ally" else "monsters")
    if who == "incapacitated":
        give(late, Incapacitated)
    reacts(one, Teleport(late, Cell(3, 0)))
    routes = told(hero)
    grant(world, toward(hero, foe, feet, spared=()))
    assert late.position == Cell(3, 0)
    assert hero.position == Cell(x, 0)
    assert routes == [(cells(*range(1, x + 1)), 5 * x)]


@pytest.mark.parametrize(
    ("reactor", "plug", "x"),
    [(Cell(-1, 0), Cell(1, 0), 0), (Cell(0, 1), Cell(2, 0), 1)],
)
def test_a_walk_with_no_way_left_ends_where_it_stands(
    reactor: Cell, plug: Cell, x: int
) -> None:
    """Enemies all round (0, 0) and (1, 0) but at (2, 0), the only way out."""
    walls = {
        Cell(column, row): at(f"wall {column},{row}", column, row)
        for column in range(-1, 3)
        for row in (-1, 0, 1)
        if (column, row) not in {(0, 0), (1, 0), (2, 0)}
    }
    late = at("late", 0, 20)
    world, hero, foe = field(others=(*walls.values(), late))
    reacts(walls[reactor], Teleport(late, plug))
    ready(hero)
    walked = Move(hero, foe, world=world).execute(rng=ScriptedRng([]))
    assert late.position == plug
    assert walked == cells(*range(1, x + 1))
    assert hero.position == Cell(x, 0)
    assert hero.economy.movement_ft == 30 - 5 * x


def test_a_reaction_that_always_blocks_ends_the_walk() -> None:
    """Free, and at every offer: the hero is planned round it once."""
    one, late = at("reactor", -1), at("late", 0, 20)
    world, hero, foe = field(others=(one, late))
    offers: list[Cell] = []

    def block(ctx: Any) -> None:
        offers.append(ctx.destination)
        ctx.follow_up(Teleport(late, ctx.destination))

    listen(one, "on_leave_reach", block)
    ready(hero)
    walked = Move(hero, foe, world=world).execute(rng=ScriptedRng([]))
    assert walked == ()
    assert hero.position == Cell(0, 0)
    assert hero.economy.movement_ft == 30
    assert len(set(offers)) == len(offers) == 2


@pytest.mark.parametrize(
    ("side", "beside", "squares"),
    # The walker may pass its ally, so there it stops a square short.
    [("heroes", 0, 2), ("heroes", 1, 3), ("monsters", 0, 3), ("monsters", 1, 3)],
)
def test_a_grappler_is_planned_again_with_its_captive(
    side: str, beside: int, squares: int
) -> None:
    """Somebody lands where the walker, or, `beside` it, what it drags, would
    have ended."""

    def run(square: Cell | None) -> tuple[World, Any]:
        captive, one = at("captive", 1), at("reactor", 0, 1)
        world, hero, foe = field(goal=Cell(-10, 0), others=(captive, one))
        late = at("late", 0, 20)
        world.seat(late, side)
        hero.weapon = None
        ready(hero)
        Grapple(hero, captive, world=world).execute(rng=ScriptedRng([9]))
        if square is not None:
            reacts(one, Teleport(late, square))
        walked = Move(hero, foe, world=world).execute(rng=ScriptedRng([]))
        assert square is None or late.position == square
        assert hero.position == walked[-1]
        assert captive.position == Cell(hero.position.x + 1, hero.position.y)
        assert [grip.target for grip in grips(hero)] == [captive]
        assert hero.economy.movement_ft == 30 - 10 * len(walked)
        return world, walked

    _, planned = run(None)
    last = planned[-1]
    world, walked = run(Cell(last.x + beside, last.y))
    assert apart(world)
    assert (len(planned), len(walked)) == (3, squares)


# --- Something else it was planned with changes --------------------------------


def walks(kind: str, world: World, hero: Creature, foe: Creature, feet: int) -> Any:
    """The squares the hero walks toward the foe: on its turn, which has its
    Speed and is charged for these, or on `feet` granted, for which it is not."""
    routes = told(hero)
    ready(hero)
    if kind == "move":
        Move(hero, foe, world=world).execute(rng=ScriptedRng([]))
    elif kind == "straight":
        grant(world, toward(hero, foe, feet, spared=()))
    else:
        to = heading("toward first of enemies until in_reach", policy_of(hero, world))
        grant(world, MoveUpTo(hero, feet, to, spared=()))
    walked = routes[0][0] if routes else ()
    assert hero.position == (walked[-1] if walked else Cell(0, 0))
    charged = 5 * len(walked) if kind == "move" else 0
    assert hero.economy.movement_ft == hero.speed_ft - charged
    return walked


@pytest.mark.parametrize("new", [False, True], ids=["source-moved", "frightened-now"])
def test_fear_that_a_reaction_brings_ahead_stops_the_walk(new: bool) -> None:
    """The hero is at (1, 0), 35 feet from the source, and would come to 30."""
    source = at("source", 8, 3) if new else at("source", -3)
    one = at("reactor", 0, 1)
    world, hero, foe = field(others=(one, source))
    fear = Frightened(hero, caster=source)
    if new:
        reacts(one, GiveEffect(hero, fear))
    else:
        hero.effects.apply(fear)
        reacts(one, Teleport(source, Cell(8, 3)))
    assert walks("straight", world, hero, foe, 30) == cells(1)
    assert source.position == Cell(8, 3)


@pytest.mark.parametrize("kind", ["move", "granted", "straight"])
def test_an_enemy_a_reaction_rouses_is_not_walked_through(kind: str) -> None:
    """It lies in the one gap of a wall, whose ends 30 feet only just reach."""

    def run(*, roused: bool) -> Any:
        body, one = at("body", 3), at("reactor", 0, 1)
        wall = [at(f"wall {y}", 3, y) for y in range(-5, 6) if y]
        world, hero, foe = field(goal=Cell(6, 0), others=(body, one, *wall))
        asleep = Incapacitated(body)
        body.effects.apply(asleep)
        if not roused:
            grant(world, toward(hero, foe, 30))
            return hero.position
        answers(one, lambda ctx: body.effects.remove(asleep))
        walked = walks(kind, world, hero, foe, 30)
        assert not body.incapacitated
        assert apart(world)
        return walked

    assert run(roused=False) == Cell(5, 0)
    walked = run(roused=True)
    assert walked
    assert Cell(3, 0) not in walked
    if kind == "straight":
        assert walked == cells(1, 2)


@pytest.mark.parametrize(
    ("kind", "reactor", "goal", "squares"),
    [
        # `Move` has gone to (1, 1) by then, which is on the way.
        ("move", Cell(0, 1), Cell(3, 4), 3),
        ("straight", Cell(0, 1), Cell(3, 4), 4),
        ("move", Cell(-1, 0), Cell(0, 5), 4),
        ("straight", Cell(-1, 0), Cell(0, 5), 4),
        ("move", Cell(-1, 0), Cell(-1, -1), 0),
        ("straight", Cell(-1, 0), Cell(-1, -1), 0),
    ],
)
def test_a_walk_follows_a_target_a_reaction_moved(
    kind: str, reactor: Cell, goal: Cell, squares: int
) -> None:
    """Once the walk is under way or, by the reactor at (-1, 0), before it is."""
    one = at("reactor", reactor.x, reactor.y)
    world, hero, foe = field(others=(one,))
    reacts(one, Teleport(foe, goal))
    walked = walks(kind, world, hero, foe, 30)
    assert foe.position == goal
    assert hero.distance_to(foe) == 5
    assert len(walked) == squares


@pytest.mark.parametrize("kind", ["move", "granted", "straight"])
@pytest.mark.parametrize("effect", ["poisoned", "fear-behind", "asleep-aside"])
def test_an_effect_that_changes_nothing_leaves_the_route(
    kind: str, effect: str
) -> None:
    def run(*, given: bool) -> Any:
        one, aside = at("reactor", -1), at("aside", 0, 9)
        world, hero, foe = field(others=(one, aside))
        made = {
            "poisoned": GiveEffect(hero, Poisoned(hero)),
            "fear-behind": GiveEffect(hero, Frightened(hero, caster=one)),
            "asleep-aside": GiveEffect(aside, Incapacitated(aside)),
        }
        if given:
            reacts(one, made[effect])
        walked = walks(kind, world, hero, foe, 30)
        assert len([*hero.effects, *aside.effects]) == given
        return walked

    planned = run(given=False)
    assert len(planned) == 6
    assert run(given=True) == planned


@pytest.mark.parametrize(
    ("answer", "to", "end"),
    [
        (lambda hero, foe, body: give(hero, Prone), "straight", Cell(3, 0)),
        (
            lambda hero, foe, body: body.effects.remove(next(iter(body.effects))),
            "straight",
            Cell(2, 0),
        ),
        (
            lambda hero, foe, body: setattr(foe, "position", Cell(0, -10)),
            "straight",
            Cell(0, -6),
        ),
        (
            lambda hero, foe, body: setattr(foe, "position", Cell(-40, 0)),
            NEAREST,
            None,
        ),
    ],
    ids=["prone", "roused", "target-moved", "another-nearest"],
)
def test_a_reaction_walk_is_planned_after_on_action(
    answer: Callable[[Creature, Creature, Creature], object], to: str, end: Cell | None
) -> None:
    """The foe is 50 feet east and `other` 100 north. An Incapacitated enemy
    lies on (3, 0) where it is roused, and otherwise far away."""
    other = at("other", 0, 20)
    body = at("body", 3 if end == Cell(2, 0) else 90)
    world, hero, foe = field(others=(other, body))
    give(body, Incapacitated)
    taken = announced(hero)
    listen(hero, "on_action", lambda ctx: answer(hero, foe, body))
    way = (
        StraightToward(foe) if to == "straight" else heading(to, policy_of(hero, world))
    )
    grant(world, MoveUpTo(hero, 30, way, reaction=True))
    assert end in (None, hero.position)
    assert end is not None or hero.distance_to(other) == 100 - 30
    assert hero.economy.reactions == 0
    assert taken == [("test.grants", REACTION, hero.position)]


def test_what_a_reaction_starts_is_over_before_what_already_waits() -> None:
    """Prone, asked for at `on_action`, holds on the walk: 10 feet a square."""
    world, hero, foe = field()
    listen(hero, "on_action", ask(GiveEffect(hero, Prone(hero))))
    listen(hero, "on_action_taken", ask(burn(hero, 5)))
    seen: list[int] = []
    listen(hero, "on_damage_taken", lambda ctx: seen.append(ctx.amount))
    grant(world, toward(hero, foe, 30, reaction=True), burn(hero, 1))
    assert hero.position == Cell(3, 0)
    assert seen == [5, 1]


@pytest.mark.parametrize("kind", ["move", "granted", "straight"])
def test_a_target_that_backs_off_at_the_last_step_is_followed(kind: str) -> None:
    """The hero has come 10 feet when the foe goes from (3, 0) to (6, 0)."""
    world, hero, foe = field(goal=Cell(3, 0))
    reacts(foe, Teleport(foe, Cell(6, 0)), event="on_enter_radius")
    walked = walks(kind, world, hero, foe, 30)
    assert foe.position == Cell(6, 0)
    assert hero.distance_to(foe) == 5
    assert len(walked) == 5


@pytest.mark.parametrize("kind", ["move", "granted", "straight"])
@pytest.mark.parametrize("death", [Kill, lambda foe: burn(foe, 2 * HP)])
def test_a_walk_ends_when_its_target_dies(
    kind: str, death: Callable[[Creature], FollowUp]
) -> None:
    """On the second square, 40 feet from the reactor."""
    one = at("reactor", 10, 6)
    world, hero, foe = field(others=(one,))
    reacts(one, death(foe), event="on_enter_radius", radius=40)
    walked = walks(kind, world, hero, foe, 30)
    assert foe.dead
    assert len(walked) == 2


@pytest.mark.parametrize("kind", ["move", "straight"])
@pytest.mark.parametrize("event", ["on_leave_reach", "on_enter_radius"])
@pytest.mark.parametrize("gone", ["killed", "in-reach"])
@pytest.mark.parametrize("allies", [1, 2])
def test_a_walk_with_no_target_left_leaves_an_allys_space(
    kind: str, event: str, gone: str, allies: int
) -> None:
    """The one gap in a wall at `x = 2` is an ally's, and with two the square
    after it; the hero stands in the first when the foe dies or comes to it."""
    leaving = event == "on_leave_reach"
    one = at("reactor", 1, -1) if leaving else at("reactor", 9, 7)
    wall = [
        at(f"wall {x},{y}", x, y)
        for x in range(2, 2 + allies)
        for y in range(-6, 7)
        if y
    ]
    world, hero, foe = field(goal=Cell(8, 0), others=(one, *wall))
    for x in range(2, 2 + allies):
        world.seat(at(f"ally {x}", x), "heroes")
    request = Kill(foe) if gone == "killed" else Teleport(foe, Cell(1, 1))
    reacts(one, request, event=event, radius=35)
    walked = walks(kind, world, hero, foe, 30)
    assert foe.dead if gone == "killed" else foe.position == Cell(1, 1)
    assert walked[1] == Cell(2, 0)
    assert apart(world)
    if gone == "killed":
        assert hero.position.x == 2 + allies
        assert len(walked) == 2 + allies


class Slowed(Effect):
    """10 feet off its holder's Speed."""

    __slots__ = ()

    ID = "test.slowed"

    @property
    def speed_change_ft(self) -> int:
        return -10


@pytest.mark.parametrize("event", ["on_leave_reach", "on_enter_radius"])
@pytest.mark.parametrize(
    ("kind", "ally", "end"),
    [
        # 20 feet would end on the ally, so 15 and a square short of it.
        ("move", True, Cell(3, -1)),
        ("move", False, Cell(4, 0)),
        # What was granted is not the turn's, and only Speed 0 ends it.
        ("straight", True, Cell(6, 0)),
        ("straight", False, Cell(6, 0)),
    ],
)
def test_a_walk_slowed_on_the_way_is_planned_with_what_is_left(
    event: str, kind: str, ally: bool, end: Cell
) -> None:
    """Through the one gap, (4, 0), in a wall; 30 feet, and 20 once slowed."""
    leaving = event == "on_leave_reach"
    one = at("reactor", 0, 1) if leaving else at("reactor", 9, 5)
    wall = [at(f"wall {y}", 4, y) for y in range(-7, 8) if y]
    world, hero, foe = field(goal=Cell(7, 0), others=(one, *wall))
    if ally:
        world.seat(at("ally", 4), "heroes")
    reacts(one, GiveEffect(hero, Slowed(hero)), event=event, radius=35)
    walked = walks(kind, world, hero, foe, 30)
    assert hero.speed_ft == 20
    assert hero.position == end
    assert len(walked) == end.x
    assert apart(world)


# --- What it tells, and what it refuses ---------------------------------------


def test_a_walk_is_told_once() -> None:
    world, hero, foe = field()
    routes: list[tuple[object, ...]] = []
    listen(hero, "on_move", lambda ctx: routes.append((ctx.route, ctx.distance_ft)))
    grant(world, toward(hero, foe))
    assert routes == [(cells(1, 2, 3), 15)]


def chained(walks: int) -> tuple[World, Creature, Creature]:
    """Each walk of 5 feet starts the next, `walks` of them."""
    world, hero, foe = field(goal=Cell(1000, 0))
    left = [walks - 1]

    def again(ctx: Any) -> R:
        if not left[0]:
            return R.SKIPPED
        left[0] -= 1
        ctx.follow_up(toward(hero, foe, 5))
        return R.APPLIED

    listen(hero, "on_move", again)
    return world, hero, foe


def test_walks_that_start_walks_may_end() -> None:
    world, hero, foe = chained(MAX_WALKS)
    grant(world, toward(hero, foe, 5))
    assert hero.position == Cell(MAX_WALKS, 0)


def test_walks_that_start_one_another_without_end_are_a_cycle() -> None:
    """After the refusal the same world still resolves a walk, and only that."""
    world, hero, foe = chained(500)
    with pytest.raises(FeatureContractError, match=r"test\.listens"):
        grant(world, toward(hero, foe, 5), burn(hero, 7))
    for source in hero.dispatcher.sources():
        hero.detach(source)
    hero.position = Cell(0, 0)
    grant(world, toward(hero, foe))
    assert hero.position == Cell(3, 0)
    assert hero.hp == HP


@pytest.mark.parametrize(
    "asked",
    [
        lambda hero, foe, nobody: toward(nobody, foe),
        lambda hero, foe, nobody: toward(hero, nobody),
        lambda hero, foe, nobody: toward(hero, foe, spared=(nobody,)),
    ],
    ids=["mover", "target", "spared"],
)
def test_everyone_it_names_is_in_the_encounter(
    asked: Callable[[Creature, Creature, Combatant], MoveUpTo],
) -> None:
    world, hero, foe = field()
    with pytest.raises(EngineAssemblyError, match="nobody"):
        grant(world, asked(hero, foe, at("nobody", 5)))


@pytest.mark.parametrize("to", [NEAREST, Cell(5, 0), "foe"])
def test_a_way_that_is_none_is_refused(to: Any) -> None:
    world, hero, foe = field()
    way: Any = foe if to == "foe" else to
    with pytest.raises(FeatureContractError, match=r"test\.grants"):
        grant(world, MoveUpTo(hero, 15, way))
    assert hero.position == Cell(0, 0)
