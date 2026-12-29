"""How long an effect counted in rounds or minutes lasts, and Rage's ten
minutes (`docs/decisions.md` § w3v; debt #16 in `ROADMAP.md`).

Three creatures act in the order high, mid, low, or `ORDER`. A `Watch` on each
writes down, as its turn starts and as it ends, whether the effect is still
held, so a test names the last boundary it is seen at.

Sources: XPHB "Combat" -> The Order of Combat (a round is about 6 seconds);
"Rage" (Duration).
"""

from collections.abc import Callable, Sequence
from types import MappingProxyType
from typing import Any, Final

import pytest

from dndsim.actions.base import Action
from dndsim.conditions.poisoned import Poisoned
from dndsim.conditions.prone import Prone
from dndsim.conditions.unconscious import Unconscious
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration, InitiativeKey
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect, RepeatSave
from dndsim.creatures.stats import StatBlock
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.hooks.contexts import TurnContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, SaveRepeat
from interaction_fixtures import TABLES

START: Final = "start"
END: Final = "end"
ORDER: Final = ("high", "mid", "low")
Moment = tuple[int, str, str]
"""A round, whose turn, and which end of it."""


class Mark(Effect):
    """Does nothing but last."""

    __slots__ = ()

    ID = "test.mark"


class Watch(HookSource):
    """Writes down each boundary of its owner's turns at which `victim` holds
    an effect of `kind`."""

    __slots__ = ("kind", "seen", "victim")

    ID = "test.watch"

    def __init__(
        self,
        owner: Creature,
        victim: Creature,
        kind: type[Effect],
        seen: list[Moment],
    ) -> None:
        super().__init__(owner)
        self.victim, self.kind, self.seen = victim, kind, seen

    def _note(self, ctx: TurnContext, boundary: str) -> R:
        if any(type(effect) is self.kind for effect in self.victim.effects):
            self.seen.append((ctx.time.round, self.owner.name, boundary))
        return R.SKIPPED

    @hook("on_turn_start")
    def start(self, ctx: TurnContext) -> R:
        return self._note(ctx, START)

    @hook("on_turn_end")
    def end(self, ctx: TurnContext) -> R:
        return self._note(ctx, END)


class AtEnd(HookSource):
    """Calls `then` as its owner's turn ends in round 1."""

    __slots__ = ("then",)

    ID = "test.at_end"

    def __init__(self, owner: Creature, then: Callable[[], object]) -> None:
        super().__init__(owner)
        self.then = then

    @hook("on_turn_end")
    def end(self, ctx: TurnContext) -> R:
        if ctx.time.round == 1:
            self.then()
        return R.APPLIED


class Script:
    """A `Policy` that does what `when` holds for a round and a creature, once,
    and ends the turn."""

    def __init__(self, world: World, when: dict[tuple[int, str], Any]) -> None:
        self.world, self.when = world, when

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        act = self.when.pop((self.world.clock.now.round, actor.name), None)
        if act is not None:
            act()


class Fight:
    """The three seated, every one of them watching `victim`."""

    def __init__(self, victim: str = "low", kind: type[Effect] = Mark) -> None:
        self.world = World()
        self.seen: list[Moment] = []
        scores = MappingProxyType(dict.fromkeys(Ability, 10))
        self.creatures = {
            name: Creature(
                name=name,
                stats=StatBlock(abilities=scores, max_hp=60, level=5),
                position=Cell(index, 0),
                initiative=InitiativeKey(
                    initiative=20 - index,
                    dexterity=10,
                    player_character=False,
                    tiebreak=0.0,
                ),
            )
            for index, name in enumerate(ORDER)
        }
        self.victim = self.creatures[victim]
        for name, one in self.creatures.items():
            self.world.seat(one, name)
            one.attach(Watch(one, self.victim, kind, self.seen))

    def give(self, duration: Duration) -> None:
        self.victim.effects.apply(Mark(self.victim, duration=duration))

    def run(
        self,
        rounds: int,
        when: dict[tuple[int, str], Any] | None = None,
        rng: ScriptedRng | None = None,
    ) -> None:
        script = Script(self.world, {} if when is None else when)
        for number in range(1, rounds + 1):
            for one in self.creatures.values():
                if one in self.world:
                    take_turn(
                        self.world, one, number, policy=script, rng=rng or NO_DICE
                    )


NO_DICE: Final = ScriptedRng([])


def moments(first: Moment, last: Moment) -> list[Moment]:
    """Every boundary from `first` through `last`."""
    every = [
        (number, name, boundary)
        for number in range(1, last[0] + 1)
        for name in ORDER
        for boundary in (START, END)
    ]
    return every[every.index(first) : every.index(last) + 1]


# --- Duration.rounds() and Duration.minutes() ---------------------------------


@pytest.mark.parametrize(
    ("duration", "rounds"),
    [
        (Duration.rounds(1), 1),
        (Duration.rounds(3), 3),
        (Duration.minutes(1), 10),
        (Duration.minutes(2), 20),
    ],
)
@pytest.mark.parametrize("victim", ORDER)
def test_applied_during_a_turn_it_is_gone_before_that_turn_starts_again(
    duration: Duration, rounds: int, victim: str
) -> None:
    """Applied by mid, in round 1: last seen as high's turn ends in round
    1 + n, whoever holds it."""
    fight = Fight(victim)
    fight.run(rounds + 2, {(1, "mid"): lambda: fight.give(duration)})
    assert fight.seen == moments((1, "mid", END), (rounds + 1, "high", END))


@pytest.mark.parametrize(
    ("duration", "rounds"), [(Duration.rounds(2), 2), (Duration.minutes(1), 10)]
)
def test_applied_as_a_turn_ends_it_is_gone_after_that_turn_ends_again(
    duration: Duration, rounds: int
) -> None:
    """Given after mid's own `Watch` has looked, so first seen by low."""
    fight = Fight()
    mid = fight.creatures["mid"]
    mid.attach(AtEnd(mid, lambda: fight.give(duration)))
    fight.run(rounds + 2)
    assert fight.seen == moments((1, "low", START), (rounds + 1, "mid", END))


def test_the_anchor_leaving_the_encounter_changes_nothing() -> None:
    """Mid, gone in round 2, would start its third turn after high's."""
    fight = Fight()
    mid = fight.creatures["mid"]
    fight.run(
        4,
        {
            (1, "mid"): lambda: fight.give(Duration.rounds(2)),
            (2, "high"): lambda: fight.world.leave(mid),
        },
    )
    expected = moments((1, "mid", END), (3, "high", END))
    gone = [(2, "mid", START), (2, "mid", END)]
    assert fight.seen == [moment for moment in expected if moment not in gone]


@pytest.mark.parametrize("count", [0, -1])
def test_no_duration_is_less_than_a_round(count: int) -> None:
    with pytest.raises(ValueError):
        Duration.rounds(count)
    with pytest.raises(ValueError):
        Duration.minutes(count)


@pytest.mark.parametrize("again", ["refresh", "apply"])
def test_a_refresh_restarts_it_from_the_turn_it_happens_on(again: str) -> None:
    """Two rounds from mid's turn in round 1, and two more from high's in
    round 2: gone before high's fourth turn."""
    fight = Fight()

    def restart() -> None:
        if again == "apply":
            fight.give(Duration.rounds(2))
        else:
            (mark,) = fight.victim.effects
            mark.refresh()

    fight.run(
        5,
        {
            (1, "mid"): lambda: fight.give(Duration.rounds(2)),
            (2, "high"): restart,
        },
    )
    assert fight.seen == moments((1, "mid", END), (3, "low", END))


@pytest.mark.parametrize("victim", ORDER)
@pytest.mark.parametrize("at_end", [False, True])
def test_a_minute_offers_ten_saves(victim: str, at_end: bool) -> None:
    """Cast by mid; a natural 1 never makes DC 30, and an eleventh save would
    find no die."""
    fight = Fight(victim, Poisoned)
    save = RepeatSave(Ability.CONSTITUTION, 30, SaveRepeat.TURN_END)

    def cast() -> None:
        fight.victim.effects.apply(
            Poisoned(fight.victim, duration=Duration.minutes(1), repeat_save=save)
        )

    rng = ScriptedRng([1] * 10)
    if at_end:
        mid = fight.creatures["mid"]
        mid.attach(AtEnd(mid, cast))
        fight.run(13, rng=rng)
    else:
        fight.run(13, {(1, "mid"): cast}, rng=rng)
    assert rng.exhausted
    assert not list(fight.victim.effects)


# --- A condition applied while it is held (`docs/decisions.md` § w4i) ---------


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (Duration.minutes(1), Duration.rounds(1)),
        (Duration.rounds(1), Duration.minutes(1)),
    ],
)
def test_a_condition_lasts_as_long_as_its_longest_application(
    first: Duration, second: Duration
) -> None:
    """Both by mid in round 1: a minute is gone before its eleventh turn after."""
    fight = Fight(kind=Poisoned)
    victim = fight.victim

    def cast() -> None:
        for duration in (first, second):
            victim.effects.apply(Poisoned(victim, duration=duration))

    fight.run(13, {(1, "mid"): cast})
    assert fight.seen == moments((1, "mid", END), (11, "high", END))


@pytest.mark.parametrize(
    ("dcs", "faces", "left"),
    [
        ((10, 15), (12, 12, 15), [15]),
        ((15, 10), (12, 12, 15), [15]),
        ((10, 15), (9, 14, 10, 15), [10, 15]),
        ((10, 15), (9, 15, 10), [10]),
        ((10, 15), (10, 15), []),
    ],
    ids=["first-saved", "second-saved", "neither", "harder-saved", "both"],
)
def test_each_application_is_saved_against_on_its_own(
    dcs: tuple[int, int], faces: tuple[int, ...], left: list[int]
) -> None:
    """`left` holds the DCs still held in round 2, whose saves end the rest."""
    fight = Fight(kind=Poisoned)
    victim = fight.victim
    held: list[int] = []

    def cast() -> None:
        for dc in dcs:
            save = RepeatSave(Ability.CONSTITUTION, dc, SaveRepeat.TURN_END)
            victim.effects.apply(
                Poisoned(victim, duration=Duration.minutes(1), repeat_save=save)
            )

    def look() -> None:
        held.extend(each.repeat_save.dc for each in victim.effects if each.repeat_save)

    rng = ScriptedRng(faces)
    fight.run(3, {(1, "mid"): cast, (2, "high"): look}, rng=rng)
    assert held == left
    assert rng.exhausted
    assert not list(victim.effects)


@pytest.mark.parametrize(("rounds", "ends"), [((1, 1), 2), ((1, 2), 3), ((2, 1), 3)])
def test_prone_is_gained_once_as_the_last_unconscious_expires(
    rounds: tuple[int, int], ends: int
) -> None:
    """Both by mid in round 1, so the last is gone before mid's turn starts in
    round `ends`."""
    fight = Fight(kind=Prone)
    victim = fight.victim

    def cast() -> None:
        for count in rounds:
            victim.effects.apply(Unconscious(victim, duration=Duration.rounds(count)))

    fight.run(4, {(1, "mid"): cast})
    assert fight.seen == moments((ends, "mid", START), (4, "low", END))
    assert [type(effect) for effect in victim.effects] == [Prone]


# --- Rage ---------------------------------------------------------------------


def rager(*rounds: int) -> tuple[Fight, dict[tuple[int, str], Any]]:
    """A fight in which mid enters or extends its Rage as a Bonus Action in
    each of `rounds`."""
    fight = Fight("mid", Raging)
    feature = Rage(fight.victim, tables=TABLES)
    fight.victim.attach(feature)

    def bonus_action() -> None:
        feature.enter().execute(rng=NO_DICE)

    return fight, {(number, "mid"): bonus_action for number in rounds}


def test_a_rage_not_extended_ends_with_the_next_turn() -> None:
    fight, when = rager(1)
    fight.run(4, when)
    assert fight.seen == moments((1, "mid", END), (2, "mid", END))


def test_a_rage_extended_every_round_ends_after_ten_minutes() -> None:
    """100 rounds from round 1: gone as mid's turn in round 101 starts."""
    fight, when = rager(*range(1, 101))
    fight.run(102, when)
    assert fight.seen == moments((1, "mid", END), (101, "high", END))


def test_a_rage_begun_anew_has_ten_minutes_of_its_own() -> None:
    """The second begins in round 101, on the turn the first is gone from, and
    ends as round 201's starts, for a second of its uses."""
    fight, when = rager(*range(1, 201))
    fight.run(202, when)
    assert fight.seen == [
        *moments((1, "mid", END), (101, "high", END)),
        *moments((101, "mid", END), (201, "high", END)),
    ]
    assert fight.victim.resources[Rage.ID].current == 1
