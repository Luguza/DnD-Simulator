"""`ctx.roll_save()`: a saving throw answered while the event that asks for it
is open.

The fight and its arithmetic are `observer_fixtures.Fight`; a save is the natural
roll. Sources: ROADMAP `w3w` (#100); `docs/hooks.md` `Context`; XPHB (2024)
Barbarian "Relentless Rage", College of Glamour "Unbreakable Majesty".
"""

from typing import Any, Final

import pytest

from dndsim.core.errors import EngineAssemblyError
from dndsim.engine.attack import AttackResult, PooledContexts
from dndsim.engine.saves import SAVE
from dndsim.hooks.contexts import Against, Amount, Combatant, DealDamage, TurnContext
from dndsim.hooks.decorator import R
from dndsim.hooks.definitions import ON_TURN_START
from dndsim.rules.enums import Ability, DamageType, Outcome, SaveOutcome
from interaction_fixtures import creature
from observer_fixtures import HIT, HP, Act, Fight, ask, listen
from weapon_fixtures import GREATSWORD

CON: Final = Ability.CONSTITUTION
CHA: Final = Ability.CHARISMA
FIRE: Final = DamageType.FIRE


def relentless(ctx: Any) -> R:
    if not ctx.roll_save(ctx.defender, CON, dc=10, by=None):
        return R.SKIPPED
    ctx.prevent("relentless", hit_points=7)
    return R.APPLIED


def majesty(by: Combatant | None) -> Act:
    def answer(ctx: Any) -> R:
        if ctx.roll_save(ctx.attacker, CHA, dc=15, by=by):
            return R.SKIPPED
        ctx.make_miss("majesty")
        return R.APPLIED

    return answer


@pytest.mark.parametrize(
    ("natural", "outcome", "hp"),
    [(10, SaveOutcome.SUCCESS, 7), (9, SaveOutcome.FAILURE, 0)],
)
def test_a_save_that_decides_whether_a_creature_drops(
    natural: int, outcome: SaveOutcome, hp: int
) -> None:
    fight = Fight(*HIT, natural, foe_hp=10)
    listen(fight.foe, "on_reduced_to_zero", relentless)
    assert fight.swing() == AttackResult(Outcome.HIT, 10)
    assert (fight.foe.hp, fight.foe.dead) == (hp, hp == 0)
    assert fight.records(SAVE) == [(SAVE, "foe", CON, 10, natural, outcome)]
    assert fight.rng.exhausted


@pytest.mark.parametrize("pooled", [False, True])
@pytest.mark.parametrize(
    ("faces", "result"),
    [
        ((10, 14), AttackResult(Outcome.MISS, 0)),
        ((10, 15, 3, 4), AttackResult(Outcome.HIT, 10)),
    ],
)
def test_a_save_that_decides_whether_an_attack_hits(
    faces: tuple[int, ...], result: AttackResult, pooled: bool
) -> None:
    fight = Fight(*faces)
    listen(fight.foe, "on_hit_taken", majesty(fight.foe))
    if pooled:
        pool = PooledContexts(fight.hero, fight.foe, GREATSWORD)
        assert fight.swing(contexts=pool) == result
    else:
        assert fight.swing() == result
    assert fight.foe.hp == HP - result.damage_dealt
    assert fight.rng.exhausted


def test_an_observer_may_wait_on_a_save_too() -> None:
    fight = Fight(10, 14)
    listen(fight.near, "on_observed_hit", majesty(fight.near))
    assert fight.swing() == AttackResult(Outcome.MISS, 0)


@pytest.mark.parametrize("forced", [True, False])
def test_who_forces_the_save_is_asked_about_its_dc(forced: bool) -> None:
    """A natural 15 makes DC 15 and not DC 16."""
    fight = Fight(10, 15, *(() if forced else (3, 4)))
    listen(fight.foe, "on_hit_taken", majesty(fight.foe if forced else None))
    listen(fight.foe, "on_forced_save", lambda ctx: ctx.dc_bonus.add(flat=1))
    imposers: list[object] = []
    listen(fight.hero, "on_saving_throw", lambda ctx: imposers.append(ctx.imposed_by))
    assert fight.swing().outcome is (Outcome.MISS if forced else Outcome.HIT)
    assert imposers == [fight.foe if forced else None]


def test_the_save_names_what_it_is_against() -> None:
    fight = Fight(10)
    against = Against("test.dread")
    seen: list[object] = []
    listen(
        fight.hero,
        "on_turn_start",
        lambda ctx: ctx.roll_save(fight.foe, CON, dc=10, by=None, against=against),
    )
    listen(fight.foe, "on_saving_throw", lambda ctx: seen.append(ctx.against))
    begin(fight)
    assert seen == [against]


def begin(fight: Fight) -> None:
    """A single dispatch, inside no wider event."""
    fight.hero.dispatch(
        ON_TURN_START, TurnContext(creature=fight.hero, time=fight.world.clock.now)
    )


def test_a_follow_up_of_the_save_waits_for_the_attack() -> None:
    fight = Fight(10, 15, 3, 4)
    listen(fight.foe, "on_hit_taken", majesty(fight.foe))
    listen(
        fight.hero,
        "on_save_resolved",
        ask(DealDamage(fight.hero, Amount(flat=5), FIRE, None)),
    )
    seen: list[int] = []
    listen(fight.hero, "on_attack_resolved", lambda ctx: seen.append(fight.hero.hp))
    fight.swing()
    assert (seen, fight.hero.hp) == ([HP], HP - 5)


def test_a_follow_up_of_the_save_waits_for_a_lone_dispatch() -> None:
    """The second handler of the same moment still finds it undone."""
    fight = Fight(10)
    listen(
        fight.hero,
        "on_turn_start",
        lambda ctx: ctx.roll_save(fight.foe, CON, dc=10, by=fight.hero),
    )
    listen(
        fight.foe,
        "on_save_resolved",
        ask(DealDamage(fight.foe, Amount(flat=5), FIRE, None)),
    )
    seen: list[int] = []
    listen(fight.hero, "on_turn_start", lambda ctx: seen.append(fight.foe.hp))
    begin(fight)
    assert seen == [HP]
    fight.world.aftermath.settle()
    assert fight.foe.hp == HP - 5


@pytest.mark.parametrize("part", ["saver", "imposer"])
def test_a_creature_outside_the_encounter_is_refused(part: str) -> None:
    fight = Fight(10)
    stranger = creature("stranger")
    saver, by = (stranger, None) if part == "saver" else (fight.foe, stranger)
    listen(
        fight.hero,
        "on_turn_start",
        lambda ctx: ctx.roll_save(saver, CON, dc=10, by=by),
    )
    with pytest.raises(EngineAssemblyError):
        begin(fight)


def test_outside_an_encounter_there_is_nobody_to_ask() -> None:
    fight = Fight(10)
    fight.world.leave(fight.hero)
    listen(
        fight.hero,
        "on_turn_start",
        lambda ctx: ctx.roll_save(fight.foe, CON, dc=10, by=None),
    )
    with pytest.raises(EngineAssemblyError):
        begin(fight)
