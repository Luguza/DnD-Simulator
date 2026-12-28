"""Whom a `FULL` log credits a record to, and how the trace prints it.

The fight and its arithmetic are `observer_fixtures.Fight`. Sources: ROADMAP
`w3w` (#82); `core/log.py`; `docs/hooks.md`.
"""

from collections.abc import Callable
from typing import Any, Final

import pytest

from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.core.log import CreditedRecord, EventLog, LogLevel, Record
from dndsim.creatures.effects import EFFECT_APPLIED, Effect
from dndsim.engine.aftermath import HANDLER_ROLL
from dndsim.engine.attack import ATTACK, ATTACK_ROLL, DAMAGE_ROLL
from dndsim.engine.damage import DAMAGE, resolve_damage
from dndsim.engine.encounter import Encounter
from dndsim.engine.healing import HEAL, heal
from dndsim.engine.saves import SAVE, force_save
from dndsim.engine.triggers import walk_provoking
from dndsim.engine.turn import DEATH_SAVE, INITIATIVE, take_turn
from dndsim.hooks.contexts import Amount, DealDamage, Heal
from dndsim.reporting.render_trace import render_trace
from dndsim.reporting.result import SeedResult
from dndsim.rules.enums import Ability, DamageType, Outcome, SaveOutcome
from interaction_fixtures import (
    Flaming,
    Graze,
    Halves,
    Hindered,
    Policy,
    Resists,
    Searing,
    Unseen,
)
from observer_fixtures import HIT, Act, Fight, ask, cells, listen, ready, skip

FIRE: Final = DamageType.FIRE
WIS: Final = Ability.WISDOM

EVERY: Final = (ATTACK_ROLL, DAMAGE_ROLL, DAMAGE, ATTACK)

RESULT: Final = SeedResult(
    seed=1,
    rounds=1,
    winner=None,
    damage=0,
    dpr=0.0,
    actions_per_round=(0,),
    attacks_per_round=(0,),
)


class Marked(Effect):
    __slots__ = ()

    ID = "test.marked"


class Passive:
    """Ends every turn at once."""

    def choose(self, actor: Any, offers: Any) -> None:
        return None


def nothing(ctx: object) -> None:
    """Apply, and change nothing."""


def credits(fight: Fight, *kinds: str) -> list[tuple[object, tuple[str, ...]]]:
    """Each record of `kinds`, by its kind, and whom it is credited to."""
    found: list[tuple[object, tuple[str, ...]]] = []
    for record in fight.log:
        assert isinstance(record, CreditedRecord)
        if record[0] in kinds:
            found.append((record[0], record.by))
    return found


# --- What a record is -------------------------------------------------------------


def test_a_credited_record_is_the_plain_tuple_and_more() -> None:
    fight = Fight(*HIT)
    fight.swing()
    plain = (ATTACK, "hero", "foe", "Greatsword", Outcome.HIT, 10)
    for record in (list(fight.log)[-1], fight.log.records[-1]):
        assert record == plain
        assert hash(record) == hash(plain)
        assert isinstance(record, CreditedRecord)
        assert record.by == ()


def test_what_no_handler_touched_is_credited_to_nobody() -> None:
    """A handler that skipped touched nothing."""
    fight = Fight(*HIT)
    for event in ("on_declare_attack", "on_hit", "on_attack_resolved"):
        listen(fight.hero, event, skip)
    fight.swing()
    assert credits(fight, *EVERY) == [
        (ATTACK_ROLL, ()),
        (DAMAGE_ROLL, ()),
        (ATTACK, ()),
    ]


def test_a_summary_log_holds_plain_tuples() -> None:
    fight = Fight(10, 14, *HIT[1:], level=LogLevel.SUMMARY)
    fight.hero.attach(Unseen(fight.hero))
    listen(
        fight.hero,
        "on_hit",
        lambda ctx: ctx.apply_effect(fight.foe, Marked(fight.foe)),
    )
    fight.swing()
    assert [record[0] for record in fight.log] == [EFFECT_APPLIED, ATTACK]
    assert {type(record) for record in fight.log} == {tuple}


# --- Who was running --------------------------------------------------------------


def test_an_effect_a_handler_queued() -> None:
    fight = Fight(*HIT)
    listen(
        fight.hero,
        "on_hit",
        lambda ctx: ctx.apply_effect(fight.foe, Marked(fight.foe)),
        name="test.marks",
    )
    fight.swing()
    assert credits(fight, EFFECT_APPLIED) == [(EFFECT_APPLIED, ("test.marks",))]


def test_a_follow_ups_damage_and_healing() -> None:
    fight = Fight(3)
    listen(
        fight.hero,
        "on_miss",
        ask(
            DealDamage(fight.foe, Amount(flat=9), FIRE, fight.hero),
            Heal(fight.foe, Amount(flat=2), fight.near),
        ),
        name="test.asks",
    )
    fight.foe.attach(Halves(fight.foe))
    fight.swing()
    assert credits(fight, DAMAGE, HEAL) == [
        (DAMAGE, ("test.asks", "test.halves")),
        (HEAL, ("test.asks",)),
    ]


def test_an_opportunity_attack() -> None:
    fight = Fight(*HIT)
    fight.hero.dispatcher.bind(gate=Policy())
    fight.hero.attach(OpportunityAttacks(fight.hero, world=fight.world, rng=fight.rng))
    ready(fight.foe)
    walk_provoking(fight.foe, cells(2), fight.world)
    by = ("opportunity_attack",)
    assert credits(fight, *EVERY) == [
        (ATTACK_ROLL, by),
        (DAMAGE_ROLL, by),
        (ATTACK, by),
    ]


def test_an_attack_after_an_opportunity_attack_is_nobodys() -> None:
    fight = Fight(*HIT, *HIT)
    fight.hero.dispatcher.bind(gate=Policy())
    fight.hero.attach(OpportunityAttacks(fight.hero, world=fight.world, rng=fight.rng))
    ready(fight.foe)
    walk_provoking(fight.foe, cells(2), fight.world)
    fight.foe.position = cells(1)[0]
    fight.swing()
    assert credits(fight, ATTACK) == [(ATTACK, ("opportunity_attack",)), (ATTACK, ())]


# --- Who changed it ---------------------------------------------------------------


def test_each_record_of_an_attack_names_who_changed_it() -> None:
    """Advantage on 10 and 4; 3 + 4 + 3 Slashing, 5 Fire and 2 more; the
    Slashing halved to 5."""
    fight = Fight(10, 4, 3, 4, 5)
    for source in (Unseen, Flaming, Searing):
        fight.hero.attach(source(fight.hero))
    fight.foe.attach(Resists(fight.foe, DamageType.SLASHING))
    assert fight.swing().damage_dealt == 12
    assert credits(fight, *EVERY) == [
        (ATTACK_ROLL, ("test.unseen",)),
        (DAMAGE_ROLL, ("test.flaming", "test.searing")),
        (ATTACK, ("test.unseen", "test.flaming", "test.searing", "test.resists")),
    ]


def test_the_damage_of_a_miss_names_who_dealt_it() -> None:
    """As a hit's does: Disadvantage changed the attack roll, not this one."""
    fight = Fight(3, 14)
    fight.hero.attach(Hindered(fight.hero))
    fight.hero.attach(Graze(fight.hero))
    assert fight.swing().damage_dealt == 3
    assert credits(fight, ATTACK_ROLL, DAMAGE_ROLL) == [
        (ATTACK_ROLL, ("test.hindered",)),
        (DAMAGE_ROLL, ("test.graze",)),
    ]


def test_a_miss_turned_and_turned_back_names_the_misss_own_handlers() -> None:
    """The review of #134: what turned the hit back dealt none of the 3."""
    fight = Fight(3, 14)
    fight.hero.attach(Graze(fight.hero))
    listen(fight.hero, "on_miss", lambda ctx: ctx.make_hit("turned"), name="test.turns")
    listen(
        fight.foe,
        "on_hit_taken",
        lambda ctx: ctx.make_miss("parried"),
        name="test.parries",
    )
    assert fight.swing().damage_dealt == 3
    assert credits(fight, DAMAGE_ROLL) == [(DAMAGE_ROLL, ("test.graze", "test.turns"))]


@pytest.mark.parametrize("spec", ["on_hit_taken", "on_observed_hit"])
def test_damage_added_as_the_hit_lands_names_who_added_it(spec: str) -> None:
    """The review of #134: the two hooks before the attacker's own `on_hit`."""
    fight = Fight(*HIT)
    listen(
        fight.foe if spec == "on_hit_taken" else fight.near,
        spec,
        lambda ctx: ctx.damage.add(flat=5),
        name="test.adds",
    )
    assert fight.swing().damage_dealt == 15
    assert credits(fight, DAMAGE_ROLL) == [(DAMAGE_ROLL, ("test.adds",))]


def test_damage_outside_an_attack_names_who_reduced_it() -> None:
    fight = Fight()
    fight.foe.attach(Resists(fight.foe, FIRE))
    listen(
        fight.near,
        "on_observed_damage",
        lambda ctx: ctx.reduce(flat=4),
        name="test.ward",
    )
    resolve_damage(fight.foe, {FIRE: 10}, rng=fight.rng, log=fight.log)
    assert fight.records(DAMAGE) == [(DAMAGE, None, "foe", 3)]
    assert credits(fight, DAMAGE) == [(DAMAGE, ("test.resists", "test.ward"))]


def test_an_observer_is_named_as_the_attackers_own_is() -> None:
    fight = Fight(*HIT)
    listen(
        fight.near,
        "on_observed_damage",
        lambda ctx: ctx.reduce(flat=4),
        name="test.ward",
    )
    fight.swing()
    assert credits(fight, ATTACK) == [(ATTACK, ("test.ward",))]


def test_a_source_that_changed_it_twice_is_named_once() -> None:
    fight = Fight(*HIT)
    for event in ("on_hit", "on_damage_roll"):
        listen(fight.hero, event, lambda ctx: ctx.damage.add(flat=1), name="test.adds")
    fight.swing()
    assert credits(fight, DAMAGE_ROLL) == [(DAMAGE_ROLL, ("test.adds",))]


def test_the_next_attack_is_not_credited_with_the_last_ones_handlers() -> None:
    fight = Fight(10, 14, 3, 4, *HIT)
    source = Unseen(fight.hero)
    fight.hero.attach(source)
    fight.swing()
    fight.hero.detach(source)
    fight.swing()
    assert credits(fight, ATTACK) == [(ATTACK, ("test.unseen",)), (ATTACK, ())]


def _saves(fight: Fight) -> None:
    force_save(
        fight.hero, (fight.foe,), ability=WIS, dc=10, rng=fight.rng, log=fight.log
    )


def _heals(fight: Fight) -> None:
    fight.foe.hp = 10
    heal(fight.foe, rng=fight.rng, flat=5, healer=fight.hero)


def _dies(fight: Fight) -> None:
    fight.foe.hp = 0
    take_turn(fight.world, fight.foe, 1, policy=Passive(), rng=fight.rng)


def _begins(fight: Fight) -> None:
    for one in (fight.near, fight.far, fight.hero):
        fight.world.leave(one)
    fight.world.seat(fight.near, "heroes")
    Encounter(fight.world, policy=Passive(), rng=fight.rng, max_rounds=1).run()


@pytest.mark.parametrize(
    ("run", "faces", "event", "after", "act", "written"),
    [
        pytest.param(
            _saves,
            (10,),
            "on_saving_throw",
            "on_observed_test_resolved",
            lambda ctx: ctx.bonus.add(flat=1),
            SAVE,
            id="save",
        ),
        pytest.param(
            _dies,
            (10,),
            "on_death_save",
            "on_observed_test_resolved",
            lambda ctx: ctx.bonus.add(flat=1),
            DEATH_SAVE,
            id="death save",
        ),
        pytest.param(
            _heals,
            (),
            "on_heal",
            None,
            lambda ctx: ctx.healing.add(flat=1),
            HEAL,
            id="heal",
        ),
        pytest.param(
            _begins,
            (10, 1, 10, 2),
            "on_initiative_roll",
            "on_observed_test_resolved",
            lambda ctx: ctx.bonus.add(flat=1),
            INITIATIVE,
            id="initiative",
        ),
    ],
)
def test_every_other_roll_names_who_changed_it(
    run: Callable[[Fight], None],
    faces: tuple[int, ...],
    event: str,
    after: str | None,
    act: Act,
    written: str,
) -> None:
    fight = Fight(*faces, foe_is_pc=True)
    listen(fight.foe, event, act, name="test.own")
    if after is not None:

        def only_the_foes(ctx: Any) -> Any:
            return ctx.roll.add(flat=1) if ctx.creature is fight.foe else skip(ctx)

        listen(fight.near, after, only_the_foes, name="test.other")
    run(fight)
    names = ("test.own",) if after is None else ("test.own", "test.other")
    by_foe = [
        record.by
        for record in fight.log
        if isinstance(record, CreditedRecord)
        and record[0] == written
        and "foe" in record
    ]
    assert by_foe == [names]


# --- The trace --------------------------------------------------------------------


def test_the_trace_names_them_after_the_line() -> None:
    fight = Fight(10, 4, 3, 4, 5)
    fight.hero.attach(Unseen(fight.hero))
    fight.hero.attach(Flaming(fight.hero))
    fight.swing()
    assert render_trace(fight.log, RESULT).splitlines()[:-1] == [
        "    hero rolls 10 (16) to hit foe with advantage [test.unseen]",
        "    hero rolls damage against foe: 10 slashing, 5 fire [test.flaming]",
        "    hero attacks foe with Greatsword: hit, 15 damage"
        " [test.unseen, test.flaming]",
    ]


def test_a_handlers_own_roll_names_it_once() -> None:
    fight = Fight(*HIT, 3)
    listen(
        fight.foe,
        "on_incoming_damage",
        lambda ctx: ctx.reduce(flat=ctx.roll_dice("1d4")),
        name="test.rolls",
    )
    fight.swing()
    assert credits(fight, HANDLER_ROLL) == [(HANDLER_ROLL, ("test.rolls",))]
    lines = render_trace(fight.log, RESULT).splitlines()
    assert "    test.rolls rolls 1d4: 3" in lines
    assert "    hero attacks foe with Greatsword: hit, 7 damage [test.rolls]" in lines


def test_a_trace_of_plain_records_has_no_brackets() -> None:
    record: Record = (SAVE, "foe", WIS, 10, 9, SaveOutcome.FAILURE)
    log = EventLog(LogLevel.SUMMARY)
    log.write(record)
    assert "[" not in render_trace(log, RESULT)
    assert "[" not in render_trace([record], RESULT)


def test_a_cleared_log_credits_afresh() -> None:
    fight = Fight(10, 4, 3, 4, *HIT)
    source = Unseen(fight.hero)
    fight.hero.attach(source)
    fight.swing()
    fight.hero.detach(source)
    fight.log.clear()
    fight.swing()
    assert credits(fight, ATTACK) == [(ATTACK, ())]


def test_a_save_names_who_changed_it_as_it_was_forced() -> None:
    """The review of #134: a DC raised for every target, and Disadvantage
    given to one of them alone."""
    fight = Fight(10, 10, 10)
    listen(
        fight.hero, "on_forced_save", lambda c: c.dc_bonus.add(flat=5), name="test.dc"
    )
    listen(
        fight.hero,
        "on_forced_save",
        lambda c: c.impose_disadvantage(fight.foe, "heightened"),
        name="test.heightened",
    )
    force_save(
        fight.hero,
        (fight.foe, fight.near),
        ability=WIS,
        dc=8,
        rng=fight.rng,
        log=fight.log,
    )
    assert credits(fight, SAVE) == [
        (SAVE, ("test.dc", "test.heightened")),
        (SAVE, ("test.dc",)),
    ]


def test_who_answers_a_drop_did_not_make_the_damage() -> None:
    """The review of #134: 8 fire on 5 hit points."""
    fight = Fight(foe_hp=5)
    listen(fight.hero, "on_kill", nothing, name="test.kill")
    listen(fight.near, "on_observed_drop", nothing, name="test.drop")
    resolve_damage(
        fight.foe, {FIRE: 8}, rng=fight.rng, attacker=fight.hero, log=fight.log
    )
    assert credits(fight, DAMAGE) == [(DAMAGE, ())]


def test_a_changed_roll_names_who_changed_it_and_no_later_handler() -> None:
    """The review of #134: 1 added to the d20, and a hit answered by a handler
    that leaves the roll alone."""
    fight = Fight(*HIT)
    listen(
        fight.near,
        "on_observed_hit",
        lambda ctx: ctx.roll.add(flat=1),
        name="test.raise",
    )
    listen(fight.foe, "on_hit_taken", nothing, name="test.dodge")
    fight.swing()
    assert credits(fight, ATTACK_ROLL) == [
        (ATTACK_ROLL, ()),
        (ATTACK_ROLL, ("test.raise",)),
    ]
