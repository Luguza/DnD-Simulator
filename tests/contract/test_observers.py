"""The `on_observed_*` hooks: who is told, when, what it can change, and that a
fight nobody observes is not changed.

The fight and its arithmetic are `observer_fixtures.Fight`. Sources: ROADMAP
`w3w`; `docs/hooks.md`; XPHB (2024) "D20 Tests", "Damage and Healing".
"""

from collections.abc import Callable, Sequence
from typing import Any, Final

import pytest

from dndsim.actions.base import Action
from dndsim.core.errors import FeatureContractError
from dndsim.core.geometry import Cell
from dndsim.core.log import Record
from dndsim.core.rng import MersenneRng, ScriptedRng
from dndsim.core.timeline import Duration, Reset, TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.engine.aftermath import Aftermath
from dndsim.engine.attack import AttackResult, PooledContexts
from dndsim.engine.d20 import CheckResult, ability_check
from dndsim.engine.damage import resolve_damage
from dndsim.engine.dying import death_save
from dndsim.engine.encounter import Encounter
from dndsim.engine.saves import force_save, saving_throw
from dndsim.engine.turn import roll_initiative, take_turn
from dndsim.engine.world import World
from dndsim.hooks.contexts import (
    AbilityCheckContext,
    Amount,
    CheckResolvedContext,
    DealDamage,
    DeathSaveContext,
    InitiativeContext,
    Kill,
    MakeAttack,
    SaveResolvedContext,
    SavingThrowContext,
)
from dndsim.hooks.decorator import R
from dndsim.hooks.registry import Phase, all_hooks
from dndsim.rules.enums import Ability, ActionCost, DamageType, Outcome, SaveOutcome
from interaction_fixtures import creature
from observer_fixtures import (
    HIT,
    HP,
    MISS,
    Act,
    Fight,
    ask,
    kind,
    line,
    listen,
    skip,
)
from weapon_fixtures import DAGGER, GREATSWORD

WIS: Final = Ability.WISDOM
FIRE: Final = DamageType.FIRE
PREVENTED: Final = AttackResult(None, 0)
Heard = list[tuple[str, str]]


class Passive:
    """Ends every turn at once."""

    def choose(
        self, actor: Creature, offers: Sequence[Action[Any]]
    ) -> Action[Any] | None:
        return None


def overhear(fight: Fight, *left_out: str) -> Heard:
    """Attach to everyone a source that notes every hook it is asked, and
    return the notes, `(creature, hook)`."""
    heard: Heard = []

    def note(one: Creature, event: str) -> Act:
        def act(ctx: Any) -> R:
            heard.append((one.name, event))
            return R.SKIPPED

        return act

    for one in fight.everyone:
        for spec in all_hooks():
            if spec.name not in left_out and spec.name != "on_enter_radius":
                listen(one, spec.name, note(one, spec.name))
    return heard


def told(event: str, *names: str) -> Heard:
    return [(name, event) for name in names]


# --- Who is told, and when --------------------------------------------------------


def test_everyone_an_attack_that_hits_is_told_to() -> None:
    fight = Fight(*HIT)
    heard = overhear(fight)
    assert fight.swing() == AttackResult(Outcome.HIT, 10)
    assert heard == [
        ("hero", "on_declare_attack"),
        ("foe", "on_incoming_attack_declared"),
        *told("on_observed_attack_declared", "near", "far"),
        ("hero", "on_attack_rolled"),
        *told("on_observed_attack_rolled", "foe", "near", "far"),
        ("foe", "on_hit_taken"),
        *told("on_observed_hit", "near", "far"),
        ("hero", "on_hit"),
        ("hero", "on_damage_roll"),
        ("hero", "on_damage_rolled"),
        ("foe", "on_incoming_damage"),
        *told("on_observed_damage", "hero", "near", "far"),
        ("foe", "on_damage_taken"),
        ("hero", "on_attack_resolved"),
        *told("on_observed_attack_resolved", "foe", "near", "far"),
    ]


def test_everyone_an_attack_that_misses_is_told_to() -> None:
    fight = Fight(*MISS)
    heard = overhear(fight)
    assert fight.swing() == AttackResult(Outcome.MISS, 0)
    assert heard[5:] == [
        *told("on_observed_attack_rolled", "foe", "near", "far"),
        ("hero", "on_miss"),
        *told("on_observed_miss", "foe", "near", "far"),
        ("hero", "on_attack_resolved"),
        *told("on_observed_attack_resolved", "foe", "near", "far"),
    ]


def test_everyone_a_drop_is_told_to() -> None:
    fight = Fight(foe_hp=5)
    heard = overhear(fight)
    resolve_damage(
        fight.foe, {FIRE: 5}, rng=fight.rng, attacker=fight.hero, log=fight.log
    )
    assert heard == [
        ("foe", "on_incoming_damage"),
        *told("on_observed_damage", "hero", "near", "far"),
        ("foe", "on_reduced_to_zero"),
        *told("on_observed_drop", "hero", "near", "far"),
        ("hero", "on_kill"),
        ("foe", "on_damage_taken"),
    ]


def test_damage_nobody_deals_is_told_to_all_but_the_victim() -> None:
    fight = Fight()
    heard = overhear(fight)
    resolve_damage(fight.near, {FIRE: 5}, rng=fight.rng)
    assert heard == [
        ("near", "on_incoming_damage"),
        *told("on_observed_damage", "hero", "foe", "far"),
        ("near", "on_damage_taken"),
    ]


def test_a_turn_is_told_to_all_but_whose_it_is() -> None:
    fight = Fight()
    heard = overhear(fight)
    take_turn(fight.world, fight.foe, 1, policy=Passive(), rng=fight.rng)
    assert heard == [
        ("foe", "on_turn_start"),
        *told("on_observed_turn_start", "hero", "near", "far"),
        ("foe", "on_turn_end"),
        *told("on_observed_turn_end", "hero", "near", "far"),
    ]


def a_check(fight: Fight) -> CheckResult:
    return ability_check(fight.foe, WIS, skill="medicine", dc=10, rng=fight.rng)


def a_save(fight: Fight) -> SaveOutcome:
    """Forced by the hero, who is told as everyone else is."""
    (result,) = force_save(
        fight.hero, (fight.foe,), ability=WIS, dc=10, rng=fight.rng, log=fight.log
    )
    return result.outcome


def a_death_save(fight: Fight) -> tuple[int, int]:
    """The tally of successes and failures."""
    fight.foe.hp = 0
    result = death_save(fight.foe, rng=fight.rng)
    return result.successes, result.failures


def an_initiative_roll(fight: Fight) -> int:
    return roll_initiative(fight.foe, rng=fight.rng).initiative


TESTS: Final = [
    pytest.param(
        a_check,
        (10,),
        ["on_ability_check", "on_check_resolved"],
        AbilityCheckContext,
        CheckResolvedContext,
        id="check",
    ),
    pytest.param(
        a_save,
        (10,),
        ["on_saving_throw", "on_save_resolved"],
        SavingThrowContext,
        SaveResolvedContext,
        id="save",
    ),
    pytest.param(
        a_death_save,
        (10,),
        ["on_death_save", "on_save_resolved"],
        DeathSaveContext,
        SaveResolvedContext,
        id="death save",
    ),
    pytest.param(
        an_initiative_roll,
        (10, 1),
        ["on_initiative_roll", "on_check_resolved"],
        InitiativeContext,
        CheckResolvedContext,
        id="initiative",
    ),
]


@pytest.mark.parametrize(("run", "faces", "own", "before", "after"), TESTS)
def test_a_d20_test_is_told_to_all_but_its_roller(
    run: Callable[[Fight], object],
    faces: tuple[int, ...],
    own: list[str],
    before: type,
    after: type,
) -> None:
    fight = Fight(*faces, foe_is_pc=True)
    heard = overhear(fight, "on_forced_save")
    seen: list[type] = []
    for event in ("on_observed_test", "on_observed_test_resolved"):
        listen(fight.far, event, lambda ctx: seen.append(type(ctx)))
    run(fight)
    assert heard == [
        ("foe", own[0]),
        *told("on_observed_test", "hero", "near", "far"),
        ("foe", own[1]),
        *told("on_observed_test_resolved", "hero", "near", "far"),
    ]
    assert seen == [before, after]
    assert fight.rng.exhausted


def test_a_creature_at_0_hit_points_is_told_nothing() -> None:
    fight = Fight(*HIT)
    fight.near.hp = 0
    heard = overhear(fight)
    fight.swing()
    assert {name for name, _ in heard} == {"hero", "foe", "far"}


def test_a_creature_outside_the_encounter_is_told_nothing() -> None:
    fight = Fight(*HIT)
    heard = overhear(fight)
    fight.world.leave(fight.near)
    fight.swing()
    assert {name for name, _ in heard} == {"hero", "foe", "far"}


# --- What an observer can change --------------------------------------------------


def test_disadvantage_from_an_observer() -> None:
    fight = Fight(10, 3)
    listen(
        fight.near,
        "on_observed_attack_declared",
        lambda ctx: ctx.impose_disadvantage("shield"),
    )
    assert fight.swing() == AttackResult(Outcome.MISS, 0)
    assert fight.rng.exhausted


def test_an_observer_vetoes_a_declaration_and_nobody_behind_it_is_asked() -> None:
    fight = Fight()
    asked: list[str] = []
    listen(
        fight.near,
        "on_observed_attack_declared",
        lambda ctx: ctx.veto("no"),
        phase=Phase.EARLY,
    )
    listen(fight.far, "on_observed_attack_declared", lambda ctx: asked.append("far"))
    assert fight.swing() == PREVENTED
    assert asked == []


def test_an_attack_its_attacker_vetoed_is_observed_by_nobody() -> None:
    fight = Fight()
    heard: list[str] = []
    listen(
        fight.hero,
        "on_declare_attack",
        lambda ctx: ctx.veto("no"),
        phase=Phase.EARLY,
    )
    listen(fight.far, "on_observed_attack_declared", lambda ctx: heard.append("far"))
    assert fight.swing() == PREVENTED
    assert heard == []


@pytest.mark.parametrize(
    ("faces", "event", "act", "result"),
    [
        pytest.param(
            (10,),
            "on_observed_attack_rolled",
            lambda ctx: ctx.roll.subtract(flat=2),
            AttackResult(Outcome.MISS, 0),
            id="16 - 2 misses 15",
        ),
        pytest.param(
            (8, 1, 3, 4),
            "on_observed_attack_rolled",
            lambda ctx: ctx.roll.add(dice="1d4"),
            AttackResult(Outcome.HIT, 10),
            id="14 + 1 hits 15",
        ),
        pytest.param(
            (10,),
            "on_observed_hit",
            lambda ctx: ctx.make_miss("glorious"),
            AttackResult(Outcome.MISS, 0),
            id="a hit made a miss",
        ),
        pytest.param(
            (10,),
            "on_observed_hit",
            lambda ctx: ctx.roll.subtract(flat=2),
            AttackResult(Outcome.MISS, 0),
            id="a hit lowered to a miss",
        ),
        pytest.param(
            (3, 3, 4),
            "on_observed_miss",
            lambda ctx: ctx.make_hit("guided"),
            AttackResult(Outcome.HIT, 10),
            id="a miss made a hit",
        ),
        pytest.param(
            (3, 3, 4),
            "on_observed_miss",
            lambda ctx: ctx.roll.add(flat=10),
            AttackResult(Outcome.HIT, 10),
            id="9 + 10 hits 15",
        ),
        pytest.param(
            HIT,
            "on_observed_damage",
            lambda ctx: ctx.reduce(flat=4),
            AttackResult(Outcome.HIT, 6),
            id="10 - 4",
        ),
        pytest.param(
            HIT,
            "on_observed_damage",
            lambda ctx: ctx.add_resistance(DamageType.SLASHING),
            AttackResult(Outcome.HIT, 5),
            id="10 resisted",
        ),
    ],
)
def test_what_an_observer_makes_of_an_attack(
    faces: tuple[int, ...], event: str, act: Act, result: AttackResult
) -> None:
    fight = Fight(*faces)
    listen(fight.near, event, act)
    assert fight.swing() == result
    assert fight.foe.hp == HP - result.damage_dealt
    assert fight.rng.exhausted


def test_an_observer_keeps_another_creature_up() -> None:
    fight = Fight(*HIT, foe_hp=8)
    killed: list[str] = []
    listen(fight.near, "on_observed_drop", lambda ctx: ctx.prevent("ward"))
    listen(fight.hero, "on_kill", lambda ctx: killed.append("foe"))
    fight.swing()
    assert (fight.foe.hp, fight.foe.dead, killed) == (1, False, [])


@pytest.mark.parametrize(
    ("run", "faces", "event", "act", "result"),
    [
        pytest.param(
            a_check,
            (9,),
            "on_observed_test",
            lambda ctx: ctx.bonus.add(flat=1),
            CheckResult(True, 10),
            id="9 + 1 makes the check",
        ),
        pytest.param(
            a_check,
            (12,),
            "on_observed_test_resolved",
            lambda ctx: ctx.roll.subtract(flat=3),
            CheckResult(False, 9),
            id="12 - 3 fails it",
        ),
        pytest.param(
            a_check,
            (2,),
            "on_observed_test_resolved",
            lambda ctx: ctx.succeed("fate"),
            CheckResult(True, 2),
            id="a check declared made",
        ),
        pytest.param(
            a_save,
            (15, 4),
            "on_observed_test",
            lambda ctx: ctx.impose_disadvantage("omen"),
            SaveOutcome.FAILURE,
            id="a save with Disadvantage",
        ),
        pytest.param(
            a_save,
            (12,),
            "on_observed_test_resolved",
            lambda ctx: ctx.roll.subtract(flat=3),
            SaveOutcome.FAILURE,
            id="a save lowered",
        ),
        pytest.param(
            a_save,
            (20,),
            "on_observed_test_resolved",
            lambda ctx: ctx.fail("doom"),
            SaveOutcome.FAILURE,
            id="a save declared failed",
        ),
        pytest.param(
            a_death_save,
            (4, 15),
            "on_observed_test",
            lambda ctx: ctx.grant_advantage("beacon"),
            (1, 0),
            id="a death save with Advantage",
        ),
        pytest.param(
            a_death_save,
            (9,),
            "on_observed_test_resolved",
            lambda ctx: ctx.roll.add(flat=1),
            (1, 0),
            id="a death save raised",
        ),
        pytest.param(
            an_initiative_roll,
            (5, 12, 1),
            "on_observed_test",
            lambda ctx: ctx.grant_advantage("watchful"),
            12,
            id="initiative with Advantage",
        ),
        pytest.param(
            an_initiative_roll,
            (12, 1),
            "on_observed_test_resolved",
            lambda ctx: ctx.roll.add(flat=3),
            15,
            id="initiative raised",
        ),
    ],
)
def test_what_an_observer_makes_of_a_d20_test(
    run: Callable[[Fight], object],
    faces: tuple[int, ...],
    event: str,
    act: Act,
    result: object,
) -> None:
    fight = Fight(*faces, foe_is_pc=True)
    listen(fight.near, event, act)
    assert run(fight) == result
    assert fight.rng.exhausted


@pytest.mark.parametrize(
    ("event", "run"),
    [
        ("on_observed_attack_rolled", Fight.swing),
        ("on_observed_hit", Fight.swing),
        ("on_observed_attack_resolved", Fight.swing),
        ("on_observed_test", a_save),
        ("on_observed_test_resolved", a_save),
    ],
)
def test_a_veto_of_what_has_happened_is_refused(
    event: str, run: Callable[[Fight], object]
) -> None:
    fight = Fight(*HIT)
    listen(fight.near, event, lambda ctx: ctx.veto("no"), phase=Phase.EARLY)
    with pytest.raises(FeatureContractError):
        run(fight)


# --- No further than it goes ------------------------------------------------------


@pytest.mark.parametrize(
    ("faces", "foe_hp", "event", "act"),
    [
        pytest.param(
            (10,), HP, "on_observed_hit", lambda ctx: ctx.make_miss("near"), id="hit"
        ),
        pytest.param(
            (3, 3, 4),
            HP,
            "on_observed_miss",
            lambda ctx: ctx.make_hit("near"),
            id="miss",
        ),
        pytest.param(
            HIT, 10, "on_observed_drop", lambda ctx: ctx.prevent("near"), id="drop"
        ),
    ],
)
def test_once_an_observer_changed_the_moment_nobody_behind_it_is_told(
    faces: tuple[int, ...], foe_hp: int, event: str, act: Act
) -> None:
    fight = Fight(*faces, foe_hp=foe_hp)
    asked: list[str] = []
    listen(fight.near, event, act)
    listen(fight.far, event, lambda ctx: asked.append("far"))
    fight.swing()
    assert asked == []
    assert fight.rng.exhausted


def test_a_hit_its_target_turned_is_observed_as_a_miss_alone() -> None:
    fight = Fight(10)
    heard = overhear(fight)
    listen(fight.foe, "on_hit_taken", lambda ctx: ctx.make_miss("parry"))
    assert fight.swing() == AttackResult(Outcome.MISS, 0)
    observed = [each for each in heard if each[1] in _OUTCOMES]
    assert observed == told("on_observed_miss", "foe", "near", "far")


def test_a_miss_its_attacker_turned_is_observed_as_a_hit_alone() -> None:
    fight = Fight(3, 3, 4)
    heard = overhear(fight)
    listen(fight.hero, "on_miss", lambda ctx: ctx.make_hit("precise"))
    assert fight.swing() == AttackResult(Outcome.HIT, 10)
    observed = [each for each in heard if each[1] in _OUTCOMES]
    assert observed == told("on_observed_hit", "near", "far")


_OUTCOMES: Final = ("on_observed_hit", "on_observed_miss")


def test_a_drop_its_owner_prevented_is_not_observed() -> None:
    fight = Fight(*HIT, foe_hp=10)
    heard = overhear(fight)
    listen(fight.foe, "on_reduced_to_zero", lambda ctx: ctx.prevent("endure"))
    fight.swing()
    assert "on_observed_drop" not in {event for _, event in heard}
    assert fight.foe.hp == 1


def test_two_observers_that_undo_each_other_end_the_attack_once() -> None:
    """The near one turns the hit, the far one the miss it became; the second
    hit is offered to nobody (`docs/decisions.md` § w3r)."""
    fight = Fight(*HIT)
    listen(fight.near, "on_observed_hit", lambda ctx: ctx.make_miss("near"))
    listen(fight.far, "on_observed_miss", lambda ctx: ctx.make_hit("far"))
    assert fight.swing() == AttackResult(Outcome.HIT, 10)
    assert fight.rng.exhausted


# --- Reactions, and creatures that go mid-event -------------------------------------


def riposte(fight: Fight) -> None:
    """The foe answers a miss against it with its dagger, for its Reaction."""
    fight.foe.weapon = DAGGER
    listen(
        fight.foe,
        "on_observed_miss",
        ask(MakeAttack(fight.foe, fight.hero)),
        costs=ActionCost.REACTION,
    )


@pytest.mark.parametrize("pooled", [False, True])
def test_a_riposte(pooled: bool) -> None:
    """12 + 3 hits 15 for 1d4 (2); the second miss finds no Reaction."""
    fight = Fight(3, 12, 2, 3)
    riposte(fight)
    keyword = (
        {"contexts": PooledContexts(fight.hero, fight.foe, GREATSWORD)}
        if pooled
        else {}
    )
    assert fight.swing(**keyword) == AttackResult(Outcome.MISS, 0)
    assert fight.hero.hp == 58
    assert fight.foe.economy.reactions == 0
    fight.swing(**keyword)
    assert fight.hero.hp == 58
    assert fight.rng.exhausted


def test_an_attack_made_while_a_pooled_one_is_under_way() -> None:
    """The near one, moved beside the hero, strikes before the pooled hit's
    damage: 12 + 3 hits for 1d4 (2)."""
    fight = Fight(10, 12, 2, 3, 4)
    fight.near.position = Cell(0, 1)
    fight.near.weapon = DAGGER

    def strike(ctx: Any) -> R:
        if ctx.attacker is not fight.hero:
            return R.SKIPPED
        other = Fight.__new__(Fight)
        other.hero, other.foe = fight.near, fight.hero
        other.rng, other.log, other.world = fight.rng, fight.log, fight.world
        other.swing()
        return R.APPLIED

    listen(fight.near, "on_observed_hit", strike)
    pool = PooledContexts(fight.hero, fight.foe, GREATSWORD)
    assert fight.swing(contexts=pool) == AttackResult(Outcome.HIT, 10)
    assert (fight.hero.hp, fight.foe.hp) == (58, 50)
    assert fight.rng.exhausted


def test_an_observer_an_earlier_one_dropped_is_not_told() -> None:
    fight = Fight(*HIT)
    asked: list[str] = []
    listen(
        fight.near,
        "on_observed_attack_declared",
        lambda ctx: resolve_damage(fight.far, {FIRE: HP}, rng=fight.rng),
    )
    listen(fight.far, "on_observed_attack_declared", lambda ctx: asked.append("far"))
    fight.swing()
    assert fight.far.dead
    assert asked == []


def test_a_source_an_earlier_observer_removed_is_not_asked() -> None:
    fight = Fight(*HIT)
    asked: list[str] = []
    late = listen(
        fight.far, "on_observed_attack_declared", lambda ctx: asked.append("far")
    )
    listen(
        fight.near, "on_observed_attack_declared", lambda ctx: fight.far.detach(late)
    )
    fight.swing()
    assert asked == []


def test_a_kill_an_observer_asks_lets_the_attack_finish() -> None:
    fight = Fight(*HIT)
    listen(fight.near, "on_observed_hit", ask(Kill(fight.hero)))
    assert fight.swing() == AttackResult(Outcome.HIT, 10)
    assert fight.hero.dead


def test_a_once_per_turn_observer_answers_once() -> None:
    fight = Fight(*HIT, *HIT)
    listen(
        fight.near,
        "on_observed_damage",
        lambda ctx: ctx.reduce(flat=4),
        once_per=Reset.TURN,
    )
    assert [fight.swing().damage_dealt, fight.swing().damage_dealt] == [6, 10]


# --- Who listens ------------------------------------------------------------------


Ear: Final = kind(
    Effect, "test.ear", {"on_observed_hit": skip, "on_observed_miss": skip}
)


def listening(world: World) -> dict[str, int]:
    return {spec.name: count for spec, count in world.aftermath.observed.items()}


def test_the_count_follows_attaching_and_detaching() -> None:
    """Of creatures, so a second source on one adds nothing."""
    fight = Fight()
    counts = [listening(fight.world)]
    first = listen(fight.near, "on_observed_hit", skip)
    second = listen(fight.near, "on_observed_hit", skip)
    third = listen(fight.far, "on_observed_hit", skip)
    counts.append(listening(fight.world))
    fight.near.detach(first)
    counts.append(listening(fight.world))
    fight.near.detach(second)
    counts.append(listening(fight.world))
    fight.far.detach(third)
    counts.append(listening(fight.world))
    assert counts == [
        {},
        {"on_observed_hit": 2},
        {"on_observed_hit": 2},
        {"on_observed_hit": 1},
        {},
    ]


def test_the_count_follows_seating_and_leaving() -> None:
    fight = Fight()
    late = creature("late", cell=30)
    first = listen(late, "on_observed_hit", skip)
    listen(late, "on_observed_miss", skip)
    assert listening(fight.world) == {}
    fight.world.seat(late, "heroes")
    assert listening(fight.world) == {"on_observed_hit": 1, "on_observed_miss": 1}
    fight.world.leave(late)
    assert listening(fight.world) == {}
    late.detach(first)
    assert listening(fight.world) == {}
    fight.world.seat(late, "heroes")
    assert listening(fight.world) == {"on_observed_miss": 1}


def test_the_count_follows_an_effect_that_expires() -> None:
    fight = Fight()
    ending = Duration.until_start_of_next_turn_of(fight.foe.initiative)
    fight.near.effects.apply(Ear(fight.near, duration=ending))
    assert listening(fight.world) == {"on_observed_hit": 1, "on_observed_miss": 1}
    fight.world.clock.expire_before(TimeKey(2, fight.foe.initiative, TurnPhase.START))
    assert list(fight.near.effects) == []
    assert listening(fight.world) == {}


def test_a_hook_of_ones_own_is_not_counted() -> None:
    fight = Fight()
    listen(fight.near, "on_hit", skip)
    listen(fight.near, "on_action", skip)
    listen(fight.near, "on_leave_reach", skip)
    assert listening(fight.world) == {}


@pytest.mark.parametrize("somebody_else_listens", [False, True])
def test_an_observer_that_arrives_mid_attack_hears_the_rest_of_it(
    somebody_else_listens: bool,
) -> None:
    """The hero's declaration gives the near one an effect that turns a hit into
    a miss, whether or not anybody observes anything else."""
    fight = Fight(10, 3, 4)
    turns = kind(
        Effect, "test.turns", {"on_observed_hit": lambda ctx: ctx.make_miss("near")}
    )
    listen(
        fight.hero,
        "on_declare_attack",
        lambda ctx: ctx.apply_effect(fight.near, turns(fight.near)),
    )
    if somebody_else_listens:
        listen(fight.far, "on_observed_turn_end", skip)
    assert fight.swing() == AttackResult(Outcome.MISS, 0)


# --- Nobody listens ---------------------------------------------------------------


class Restless:
    """Takes a Command of those offered, or none, on a generator of its own."""

    def __init__(self, seed: int) -> None:
        self.rng = MersenneRng(seed)

    def choose(
        self, actor: Creature, offers: Sequence[Action[Any]]
    ) -> Action[Any] | None:
        pick = self.rng.roll(len(offers) + 1) - 1
        return offers[pick] if pick < len(offers) else None


def melee(
    seed: int, prepare: Callable[[Creature], None]
) -> tuple[Sequence[Record], int]:
    """Four creatures doing what they like for ten rounds: the log, and the
    generator's next number."""
    fighters = [
        creature(name, cell=cell, strength=16, weapon=GREATSWORD, player_character=pc)
        for name, cell, pc in (("a", 0, True), ("b", 4, False), ("c", 7, True))
    ]
    world = line(None, *fighters)
    for one in fighters:
        prepare(one)
    rng = MersenneRng(seed)
    Encounter(world, policy=Restless(seed), rng=rng, max_rounds=10).run()
    assert world.log is not None
    return world.log.records, rng.roll(2**20)


def ignore_everything(one: Creature) -> None:
    for spec in all_hooks():
        listen(one, spec.name, skip, radius_ft=10)


def do_nothing(one: Creature) -> None:
    pass


@pytest.mark.parametrize("seed", range(20))
def test_a_source_that_skips_everything_changes_no_number(seed: int) -> None:
    assert melee(seed, ignore_everything) == melee(seed, do_nothing)


@pytest.mark.parametrize("seed", range(3))
def test_nobody_is_looked_for_when_nobody_listens(
    seed: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(self: Aftermath, spec: object) -> list[Creature]:
        raise AssertionError(f"looked for who observes {spec}")

    monkeypatch.setattr(Aftermath, "observers", refuse)
    melee(seed, do_nothing)


def test_a_creature_in_no_encounter_is_observed_by_nobody() -> None:
    alone, rng = creature("alone"), ScriptedRng([10])
    result = saving_throw(alone, ability=WIS, dc=10, rng=rng)
    assert result.outcome is SaveOutcome.SUCCESS


def test_a_follow_up_an_observer_asks_waits_for_the_event() -> None:
    fight = Fight()
    listen(
        fight.near,
        "on_observed_damage",
        ask(DealDamage(fight.near, Amount(flat=3), FIRE, None)),
    )
    seen: list[int] = []
    listen(fight.foe, "on_damage_taken", lambda ctx: seen.append(fight.near.hp))
    resolve_damage(fight.foe, {FIRE: 5}, rng=fight.rng, attacker=fight.hero)
    assert (seen, fight.near.hp) == ([HP], HP - 3)
