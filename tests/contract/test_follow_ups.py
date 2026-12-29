"""What a handler starts: a follow-up, resolved once the event is over, and a
die it reads.

Creatures are `interaction_fixtures.creature()`: level 5 (+3 proficiency), AC 15,
60 hit points, 10 in every score a case does not name, so a save is the natural
roll. The attacker has Strength 16 (+3) and a greatsword: `HIT` is a natural 10,
10 + 3 + 3 = 16 against 15, for 3 + 4 + 3 = 10 Slashing.

Sources: XPHB (2024) "Combat" -> Opportunity Attacks; "Unarmed Strike"; Rules
Glossary "Incapacitated", "Teleportation"; ROADMAP `w3t`; `docs/decisions.md`
§ w3t.
"""

from collections.abc import Callable, Sequence
from typing import Any, Final

import pytest

from dndsim.actions.attack import Attack
from dndsim.actions.base import Action
from dndsim.actions.move import Move
from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.actions.routine import Routine
from dndsim.actions.unarmed import (
    EscapeGrapple,
    Grapple,
    ShoveDown,
    ShovePush,
    grips,
)
from dndsim.apl.apl import Apl
from dndsim.apl.dummy import arm_dummy
from dndsim.builds.loader import arm_character, load_build
from dndsim.conditions.incapacitated import Incapacitated
from dndsim.conditions.prone import Prone
from dndsim.conditions.unconscious import Unconscious
from dndsim.core.dice import Dice
from dndsim.core.errors import EngineAssemblyError, FeatureContractError, PhaseError
from dndsim.core.geometry import Cell
from dndsim.core.log import EventLog, LogLevel, Record
from dndsim.core.rng import MersenneRng, Rng, ScriptedRng
from dndsim.core.timeline import Duration, InitiativeKey
from dndsim.creatures.character import Character
from dndsim.creatures.creature import Creature
from dndsim.creatures.dummy import DummyAttack, DummySpec, TargetDummy
from dndsim.creatures.effects import EFFECT_APPLIED, Effect, RepeatSave
from dndsim.creatures.resources import ResourceSpec
from dndsim.creatures.stats import Armour, StatBlock, Weapon
from dndsim.engine.aftermath import HANDLER_ROLL, MAX_FOLLOW_UPS
from dndsim.engine.attack import (
    ATTACK,
    ATTACK_ROLL,
    DAMAGE_ROLL,
    AttackResult,
    resolve_attack,
)
from dndsim.engine.damage import DAMAGE, resolve_damage
from dndsim.engine.dying import DROPPED
from dndsim.engine.encounter import ROUND_END, ROUND_START, Encounter
from dndsim.engine.healing import HEAL, grant_temp_hp, heal
from dndsim.engine.saves import SAVE, force_save, saving_throw
from dndsim.engine.triggers import walk_provoking
from dndsim.engine.turn import INITIATIVE, TURN_END, TURN_START, take_turn
from dndsim.engine.world import World
from dndsim.hooks import contexts
from dndsim.hooks.contexts import (
    Amount,
    Combatant,
    DealDamage,
    FollowUp,
    ForceSave,
    GiveEffect,
    GiveTempHp,
    Heal,
    Kill,
    MakeAttack,
    Pull,
    Push,
    Teleport,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase, all_hooks, hook_named
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, DamageType, Outcome, SaveOutcome, SaveRepeat
from dndsim.sim import scenario
from interaction_fixtures import Policy, creature
from m1_fixtures import CATALOGUE, fighter
from weapon_fixtures import DAGGER, GREATSWORD, HANDAXE, LONGBOW

FIRE: Final = DamageType.FIRE
CON: Final = Ability.CONSTITUTION
HP: Final = 60
HIT: Final = (10, 3, 4)

Act = Callable[[Any], object]


class Marked(Effect):
    """An effect with no handlers."""

    __slots__ = ()

    ID = "test.marked"


class Lasting(Effect):
    """Another, with no handlers either."""

    __slots__ = ()

    ID = "test.lasting"


class Passive:
    """Ends every turn at once, and records each actor it was asked about."""

    def __init__(self) -> None:
        self.asked: list[str] = []

    def choose(
        self, actor: Creature, offers: Sequence[Action[Any]]
    ) -> Action[Any] | None:
        self.asked.append(actor.name)
        return None


class FirstAttack:
    """Takes the first Attack offered."""

    def choose(
        self, actor: Creature, offers: Sequence[Action[Any]]
    ) -> Action[Any] | None:
        return next((one for one in offers if one.ID == "attack"), None)


# --- Probes -------------------------------------------------------------------


def on(owner: Creature, event: str, act: Act, *, always: bool = False) -> HookSource:
    """Attach a source that runs `act` on the context of `event`, the first
    time only unless `always`."""
    left = [act]

    def answer(self: HookSource, ctx: Any) -> R:
        if not left:
            return R.SKIPPED
        (left[0] if always else left.pop())(ctx)
        return R.APPLIED

    answer.__annotations__ = {
        "ctx": getattr(contexts, hook_named(event).context),
        "return": R,
    }
    body = {"__slots__": (), "ID": "test.probe", "answer": hook(event)(answer)}
    made: type[HookSource] = type("Probe", (HookSource,), body)
    source = made(owner)
    owner.attach(source)
    return source


def ask(*requests: FollowUp) -> Act:
    """Asks for `requests`, in order."""

    def act(ctx: contexts.Context) -> None:
        for request in requests:
            ctx.follow_up(request)

    return act


def burn(target: Combatant, amount: int, by: Combatant | None = None) -> DealDamage:
    return DealDamage(target, Amount(flat=amount), FIRE, by)


class Refuses(HookSource):
    """Asks for one follow-up and vetoes its owner's attack."""

    __slots__ = ("request",)

    ID = "test.refuses"

    def __init__(self, owner: Creature, request: FollowUp) -> None:
        super().__init__(owner)
        self.request = request

    @hook("on_declare_attack", phase=Phase.EARLY)
    def refuse(self, ctx: contexts.AttackDeclaredContext) -> R:
        ctx.follow_up(self.request)
        ctx.veto("no")
        return R.APPLIED


# --- The fight ----------------------------------------------------------------


def hero(cell: int = 0, *, hp: int = HP) -> Creature:
    return creature("hero", cell=cell, strength=16, hp=hp, weapon=GREATSWORD)


def world_of(
    rng: Rng | None, *creatures: Creature, level: LogLevel = LogLevel.FULL
) -> World:
    """The first creature on one side, every other on the other."""
    world = World(log=EventLog(level), rng=rng)
    for index, one in enumerate(creatures):
        world.seat(one, "monsters" if index else "heroes")
    return world


def duel(
    *faces: int, foe_hp: int = HP, level: LogLevel = LogLevel.FULL
) -> tuple[World, Creature, Creature, ScriptedRng]:
    """The hero beside a foe one cell east, over one scripted generator."""
    rng = ScriptedRng(faces)
    attacker, foe = hero(), creature("foe", cell=1, hp=foe_hp)
    return world_of(rng, attacker, foe, level=level), attacker, foe, rng


def swing(
    world: World, attacker: Creature, defender: Creature, rng: Rng
) -> AttackResult:
    return resolve_attack(attacker, defender, rng=rng, log=world.log, world=world)


def records(world: World, *kinds: str) -> list[Record]:
    assert world.log is not None
    return [record for record in world.log if record[0] in kinds]


def amounts(world: World) -> list[object]:
    """What each attack and each instance of damage outside one came to."""
    return [record[-1] for record in records(world, DAMAGE, ATTACK)]


def grappled(world: World, grappler: Creature, foe: Creature, rng: Rng) -> None:
    """`grappler` grapples `foe`, which rolls the 9 that fails DC 8 + 3 + 3."""
    ready(grappler)
    grappler.weapon = None
    Grapple(grappler, foe, world=world).execute(rng=rng)
    assert [grip.target for grip in grips(grappler)] == [foe]


def ready(*creatures: Creature) -> None:
    for one in creatures:
        one.economy.turn_started(one.speed_ft)


# --- Once, after the event, in the order asked ----------------------------------


@pytest.mark.parametrize(
    ("asker", "event"),
    [
        ("hero", "on_declare_attack"),
        ("foe", "on_incoming_attack_declared"),
        ("hero", "on_attack_rolled"),
        ("foe", "on_hit_taken"),
        ("hero", "on_hit"),
        ("hero", "on_damage_roll"),
        ("hero", "on_damage_rolled"),
        ("foe", "on_incoming_damage"),
        ("foe", "on_damage_taken"),
        ("hero", "on_attack_resolved"),
    ],
)
def test_a_follow_up_asked_in_an_attack_waits_for_the_whole_attack(
    asker: str, event: str
) -> None:
    """60 - 10 = 50 when `on_attack_resolved` fires, and 50 - 5 = 45 after."""
    world, attacker, foe, rng = duel(*HIT)
    on({"hero": attacker, "foe": foe}[asker], event, ask(burn(foe, 5, attacker)))
    at_the_end: list[int] = []
    on(attacker, "on_attack_resolved", lambda ctx: at_the_end.append(foe.hp))

    result = swing(world, attacker, foe, rng)

    assert result == AttackResult(Outcome.HIT, 10)
    assert at_the_end == [50]
    assert foe.hp == 45
    assert records(world, DAMAGE, ATTACK) == [
        (ATTACK, "hero", "foe", "Greatsword", Outcome.HIT, 10),
        (DAMAGE, "hero", "foe", 5),
    ]
    assert rng.exhausted


@pytest.mark.parametrize("event", ["on_miss", "on_attack_resolved"])
def test_a_follow_up_asked_on_a_miss_happens(event: str) -> None:
    """A natural 3 is 9 against AC 15."""
    world, attacker, foe, rng = duel(3)
    on(attacker, event, ask(burn(foe, 5)))
    swing(world, attacker, foe, rng)
    assert foe.hp == 55


def test_a_follow_up_asked_in_a_vetoed_attack_happens() -> None:
    world, attacker, foe, rng = duel()
    attacker.attach(Refuses(attacker, burn(foe, 7)))
    assert swing(world, attacker, foe, rng).outcome is None
    assert foe.hp == 53


def test_every_kind_happens_once_in_the_order_asked() -> None:
    """The dice, in the order asked: 1d6 + 1 (2) = 3, 1d4 (4), an attack
    10/1/1 = 5 and a save of 9. The foe goes 60 - 10 - 3 + 4 - 5 = 46, then
    dies."""
    world, attacker, foe, rng = duel(*HIT, 2, 4, 10, 1, 1, 9)
    where: list[Cell] = []
    on(foe, "on_damage_taken", lambda ctx: where.append(foe.position), always=True)
    on(foe, "on_heal", lambda ctx: where.append(foe.position))
    on(foe, "on_saving_throw", lambda ctx: where.append(foe.position))
    on(
        attacker,
        "on_hit",
        ask(
            DealDamage(foe, Amount("1d6", 1), FIRE, attacker),
            Heal(foe, Amount("1d4"), attacker),
            GiveTempHp(attacker, Amount(flat=7)),
            GiveEffect(foe, Marked(foe)),
            Push(foe, attacker, 10),
            Pull(foe, attacker, 10),
            MakeAttack(attacker, foe),
            Teleport(foe, Cell(5, 5)),
            ForceSave((foe,), CON, 10, attacker),
            Kill(foe),
        ),
    )

    swing(world, attacker, foe, rng)

    assert records(world, DAMAGE, ATTACK, HEAL, EFFECT_APPLIED, SAVE, DROPPED) == [
        (ATTACK, "hero", "foe", "Greatsword", Outcome.HIT, 10),
        (DAMAGE, "hero", "foe", 3),
        (HEAL, "hero", "foe", 4),
        (EFFECT_APPLIED, "foe", "test.marked"),
        (ATTACK, "hero", "foe", "Greatsword", Outcome.HIT, 5),
        (SAVE, "foe", CON, 10, 9, SaveOutcome.FAILURE),
        (DROPPED, None, "foe", True),
    ]
    assert where == [Cell(1, 0)] * 4 + [Cell(5, 5)]
    assert attacker.temp_hp == 7
    assert foe.dead
    assert foe.hp == 0
    assert rng.exhausted


def test_a_critical_hit_does_not_double_a_follow_ups_dice() -> None:
    """A natural 20 throws 4d6 (1 + 2 + 3 + 4) + 3 = 13; the follow-up one d6."""
    world, attacker, foe, rng = duel(20, 1, 2, 3, 4, 6)
    on(attacker, "on_hit", ask(DealDamage(foe, Amount("1d6"), FIRE, attacker)))
    swing(world, attacker, foe, rng)
    assert amounts(world) == [13, 6]
    assert rng.exhausted


def test_a_follow_up_attack_is_not_the_attack_action_and_costs_nothing() -> None:
    world, attacker, foe, rng = duel(3, 3)
    seen: list[tuple[bool, bool]] = []
    on(
        attacker,
        "on_declare_attack",
        lambda ctx: seen.append((ctx.attack_action, ctx.opportunity)),
        always=True,
    )
    on(attacker, "on_miss", ask(MakeAttack(attacker, foe)))
    ready(attacker)

    Attack(attacker, foe, log=world.log, world=world).execute(rng=rng)

    assert seen == [(True, False), (False, False)]
    assert attacker.economy.actions == 0
    assert attacker.economy.bonus_actions == 1
    assert attacker.economy.reactions == 1
    assert rng.exhausted


def test_a_follow_up_attack_is_made_with_the_weapon_it_names() -> None:
    """The dagger in the off hand is 1d4 + 3, not the main hand's 1d8 + 3."""
    club = Weapon(name="Club", damage=Dice(1, 8), damage_type=DamageType.BLUDGEONING)
    rng = ScriptedRng([10, 8, 10, 2])
    attacker = Creature(
        name="hero",
        stats=StatBlock(
            abilities=dict.fromkeys(Ability, 10) | {Ability.STRENGTH: 16},
            max_hp=HP,
            level=5,
        ),
        position=Cell(0, 0),
        weapon=club,
        off_hand=DAGGER,
        armour=Armour.natural(15),
    )
    foe = creature("foe", cell=1)
    world = world_of(rng, attacker, foe)
    on(attacker, "on_hit", ask(MakeAttack(attacker, foe, DAGGER)))
    swing(world, attacker, foe, rng)
    assert amounts(world) == [11, 5]


def test_a_follow_up_attack_waits_for_the_last_arrow_to_be_spent() -> None:
    """XPHB "Equipment" -> Ammunition. The
    one arrow is the first attack's, so there is no second."""
    rng = ScriptedRng([10, 5])
    archer = Creature(
        name="archer",
        stats=StatBlock(
            abilities=dict.fromkeys(Ability, 10) | {Ability.DEXTERITY: 16}, max_hp=HP
        ),
        position=Cell(0, 0),
        weapon=LONGBOW,
        ammunition={"Arrow": 1},
    )
    foe = creature("foe", cell=6, ac=10)
    world = world_of(rng, archer, foe)
    on(archer, "on_hit", ask(MakeAttack(archer, foe)))
    ready(archer)

    Attack(archer, foe, log=world.log, world=world).execute(rng=rng)

    assert foe.hp == HP - (5 + 3)
    assert len(records(world, ATTACK)) == 1
    assert archer.ammunition("Arrow") == 0


def test_a_follow_up_attack_waits_for_the_thrown_weapon_to_leave_the_hand() -> None:
    """XPHB "Equipment" -> Thrown. The one handaxe is across the room by then."""
    rng = ScriptedRng([10, 2])
    thrower = creature("thrower", weapon=HANDAXE)
    foe = creature("foe", cell=3, ac=10)
    world = world_of(rng, thrower, foe)
    on(thrower, "on_hit", ask(MakeAttack(thrower, foe)))
    ready(thrower)

    Attack(thrower, foe, log=world.log, world=world).execute(rng=rng)

    assert len(records(world, ATTACK)) == 1
    assert thrower.weapon is None


def test_an_attacker_a_vetoed_attack_fells_has_put_its_weapon_away() -> None:
    """The greatsword drawn for the attack is stowed again before the
    attacker is Unconscious."""
    rng = ScriptedRng([])
    attacker = Creature(
        name="hero",
        stats=StatBlock(abilities=dict.fromkeys(Ability, 10), max_hp=HP),
        position=Cell(0, 0),
        carried={GREATSWORD: 1},
    )
    foe = creature("foe", cell=1)
    world = world_of(rng, attacker, foe)
    attacker.attach(Refuses(attacker, GiveEffect(attacker, Unconscious(attacker))))
    ready(attacker)

    result = Attack(
        attacker, foe, weapon=GREATSWORD, log=world.log, world=world
    ).execute(rng=rng)

    assert result.outcome is None
    assert attacker.weapon is None
    assert attacker.stowed == {GREATSWORD: 1}
    assert attacker.incapacitated


@pytest.mark.parametrize("kind", ["character", "dummy"])
def test_a_follow_up_attack_tells_the_attackers_policy_its_own_hit(kind: str) -> None:
    """`trigger.crit` is the outer natural 20's, then the natural 10's."""
    rng = MersenneRng(1)
    foe = creature("foe", cell=1, hp=1000, ac=1)
    attacker: Creature
    if kind == "character":
        build = load_build(fighter(), CATALOGUE)
        character = build.character(Cell(0, 0))
        world = world_of(rng, character, foe)
        attacker = character
        trigger = arm_character(character, build.apl, world, rng=rng).namespace.trigger
    else:
        dummy = TargetDummy(DummySpec(), name="dummy", position=Cell(0, 0))
        dummy.weapon = HANDAXE
        world = world_of(rng, dummy, foe)
        attacker = dummy
        trigger = arm_dummy(dummy, world, rng=rng).namespace.trigger
    world.aftermath.rng = ScriptedRng([10, 3, 4])
    on(attacker, "on_hit", ask(MakeAttack(attacker, foe)))
    crits: list[bool] = []
    on(foe, "on_incoming_damage", lambda ctx: crits.append(trigger.crit), always=True)

    resolve_attack(
        attacker, foe, rng=ScriptedRng([20, 1, 1, 1, 1]), trigger=trigger, world=world
    )

    assert crits == [True, False]


# --- Inside a wider event -------------------------------------------------------


def guarded(faces: Sequence[int]) -> tuple[World, Creature, Creature, Policy]:
    """The hero with its Opportunity Attack, and a foe to its east."""
    world, attacker, foe, rng = duel(*faces)
    gate = Policy()
    attacker.dispatcher.bind(gate=gate)
    attacker.attach(OpportunityAttacks(attacker, world=world, rng=rng))
    return world, attacker, foe, gate


def test_what_an_opportunity_attack_asks_happens_before_the_mover_walks_on() -> None:
    world, attacker, foe, _ = guarded(HIT)
    where: list[tuple[int, Cell]] = []
    on(
        foe,
        "on_damage_taken",
        lambda ctx: where.append((ctx.amount, foe.position)),
        always=True,
    )
    on(attacker, "on_hit", ask(burn(foe, 5)))

    walk_provoking(foe, (Cell(2, 0), Cell(3, 0)), world, charge=False)

    assert where == [(10, Cell(1, 0)), (5, Cell(1, 0))]
    assert foe.position == Cell(3, 0)


def test_a_mover_an_opportunity_attack_pushes_stops_where_it_was_put() -> None:
    world, attacker, foe, _ = guarded(HIT)
    on(attacker, "on_hit", ask(Push(foe, attacker, 10)))
    walked = walk_provoking(
        foe, (Cell(2, 0), Cell(3, 0), Cell(4, 0), Cell(5, 0)), world, charge=False
    )
    assert walked == ()
    assert foe.position == Cell(3, 0)


SAVE_HOOKS: Final = (
    ("hero", "on_forced_save"),
    ("foe", "on_saving_throw"),
    ("foe", "on_save_resolved"),
)


@pytest.mark.parametrize(("asker", "event"), SAVE_HOOKS)
@pytest.mark.parametrize(
    ("option", "consequence"),
    [
        (ShovePush, lambda foe: foe.position == Cell(2, 0)),
        (ShoveDown, lambda foe: any(isinstance(e, Prone) for e in foe.effects)),
        (Grapple, lambda foe: foe.speed_ft == 0),
    ],
)
def test_a_follow_up_on_an_unarmed_strikes_save_comes_after_what_it_does(
    option: type[Grapple | ShoveDown | ShovePush],
    consequence: Callable[[Creature], bool],
    asker: str,
    event: str,
) -> None:
    """A natural 9 fails against DC 8 + 3 + 3 = 14."""
    world, attacker, foe, rng = duel(9)
    ready(attacker)
    attacker.weapon = None
    on({"hero": attacker, "foe": foe}[asker], event, ask(burn(foe, 5)))
    seen: list[bool] = []
    on(foe, "on_damage_taken", lambda ctx: seen.append(consequence(foe)))

    option(attacker, foe, world=world).execute(rng=rng)

    assert seen == [True]
    assert foe.hp == 55


def test_a_follow_up_on_an_escape_comes_after_the_grapple_ends() -> None:
    """Natural 9 fails DC 14; natural 14 meets it."""
    world, attacker, foe, rng = duel(9, 14)
    ready(foe)
    grappled(world, attacker, foe, rng)
    on(foe, "on_check_resolved", ask(burn(foe, 5)))
    seen: list[int] = []
    on(foe, "on_damage_taken", lambda ctx: seen.append(foe.speed_ft))

    assert EscapeGrapple(foe, attacker, log=world.log).execute(rng=rng)
    assert seen == [30]


@pytest.mark.parametrize("event", ["on_saving_throw", "on_save_resolved"])
def test_a_follow_up_on_the_dummys_save_comes_after_its_damage(event: str) -> None:
    """Two targets fail DC 13 on 2 and 3, for 1d8 = 6 and 7; the first asked."""
    entry = DummyAttack(None, Dice(1, 8), FIRE, targets=2, save=CON)
    dummy = TargetDummy(
        DummySpec(damage_per_round=(entry,), save_dc=13),
        name="dummy",
        position=Cell(0, 0),
    )
    first, second = creature("first", cell=1), creature("second", cell=-1)
    rng = ScriptedRng([2, 3, 6, 7])
    world = world_of(rng, dummy, first, second)
    ready(dummy)
    on(first, event, ask(burn(second, 1)))

    Routine(dummy, world=world, log=world.log).execute(rng=rng)

    assert amounts(world) == [6, 7, 1]


def test_a_dummy_moved_out_of_reach_leaves_its_second_attack() -> None:
    """The first target pushes it from (0, 0) to (-2, 0), 10 feet from the
    second at (0, 1)."""
    entry = DummyAttack(6, Dice(1, 8), FIRE, targets=2)
    dummy = TargetDummy(
        DummySpec(damage_per_round=(entry,)), name="dummy", position=Cell(0, 0)
    )
    first, second = creature("first", cell=1), creature("second")
    second.position = Cell(0, 1)
    rng = ScriptedRng([10, 5])
    world = world_of(rng, dummy, first, second)
    ready(dummy)
    on(first, "on_hit_taken", ask(Push(dummy, first, 10)))

    dealt = Routine(dummy, world=world, log=world.log).execute(rng=rng)

    assert dealt == 5
    assert dummy.position == Cell(-2, 0)
    assert (first.hp, second.hp) == (55, 60)


def test_a_follow_up_on_a_repeat_save_comes_after_the_effect_it_ended() -> None:
    world, _, foe, rng = duel(15)
    save = RepeatSave(CON, 10, SaveRepeat.TURN_START)
    foe.effects.apply(Marked(foe, repeat_save=save))
    on(foe, "on_save_resolved", ask(burn(foe, 5)))
    held: list[int] = []
    on(foe, "on_damage_taken", lambda ctx: held.append(len(tuple(foe.effects))))

    take_turn(world, foe, 1, policy=Passive(), rng=rng)

    assert held == [0]


# --- ForceSave ------------------------------------------------------------------


def test_each_target_gets_what_its_own_save_does() -> None:
    """Against DC 12: 12 succeeds, 11 and 1 fail; every save is rolled before
    any result is dealt."""
    rng = ScriptedRng([12, 11, 1])
    caster = hero()
    targets = [creature(name, cell=cell) for cell, name in enumerate("abc", 1)]
    world = world_of(rng, caster, *targets)
    forced: list[tuple[Combatant, ...]] = []
    on(caster, "on_forced_save", lambda ctx: forced.append(ctx.targets), always=True)
    imposers: list[Combatant | None] = []
    for target in targets:
        on(target, "on_saving_throw", lambda ctx: imposers.append(ctx.imposed_by))
    on(
        caster,
        "on_turn_start",
        ask(
            ForceSave(
                tuple(targets),
                CON,
                12,
                caster,
                on_failure=lambda target: (burn(target, 6, caster),),
                on_success=lambda target: (burn(target, 3, caster),),
                damaging=True,
            )
        ),
    )

    take_turn(world, caster, 1, policy=Passive(), rng=rng)

    assert forced == [tuple(targets)]
    assert imposers == [caster] * 3
    assert [target.hp for target in targets] == [57, 54, 54]
    assert [record[0] for record in records(world, SAVE, DAMAGE)] == [
        *[SAVE] * 3,
        *[DAMAGE] * 3,
    ]
    assert rng.exhausted


def test_a_result_holds_several_follow_ups_in_order() -> None:
    """Pushed out of reach first, so the attack behind it is not made."""
    world, attacker, foe, rng = duel(*HIT, 5)
    on(
        attacker,
        "on_hit",
        ask(
            ForceSave(
                (foe,),
                CON,
                10,
                attacker,
                on_failure=lambda target: (
                    burn(target, 2),
                    GiveEffect(target, Marked(target)),
                    Push(target, attacker, 10),
                    MakeAttack(attacker, target),
                ),
                damaging=True,
            )
        ),
    )
    swing(world, attacker, foe, rng)
    assert foe.hp == 48
    assert [effect.name for effect in foe.effects] == ["test.marked"]
    assert foe.position == Cell(3, 0)
    assert len(records(world, ATTACK)) == 1
    assert rng.exhausted


@pytest.mark.parametrize("natural", [9, 10])
def test_a_result_that_says_nothing_does_nothing(natural: int) -> None:
    world, attacker, foe, rng = duel(*HIT, natural)
    on(attacker, "on_hit", ask(ForceSave((foe,), CON, 10, attacker)))
    swing(world, attacker, foe, rng)
    assert foe.hp == 50
    assert rng.exhausted


def test_a_save_nobody_forces() -> None:
    world, attacker, foe, rng = duel(*HIT, 9)
    forced: list[object] = []
    for one in (attacker, foe):
        on(one, "on_forced_save", forced.append)
    imposers: list[Combatant | None] = []
    on(foe, "on_saving_throw", lambda ctx: imposers.append(ctx.imposed_by))
    on(
        attacker,
        "on_hit",
        ask(
            ForceSave(
                (foe,), CON, 10, None, on_failure=lambda t: (burn(t, 4),), damaging=True
            )
        ),
    )
    swing(world, attacker, foe, rng)
    assert forced == []
    assert imposers == [None]
    assert foe.hp == 46


def test_a_dead_target_makes_no_save_and_the_others_do() -> None:
    rng = ScriptedRng([9])
    caster, corpse, foe = hero(), creature("corpse", cell=1), creature("foe", cell=2)
    world = world_of(rng, caster, corpse, foe)
    on(
        caster,
        "on_turn_start",
        ask(
            Kill(corpse),
            ForceSave(
                (corpse, foe),
                CON,
                10,
                caster,
                on_failure=lambda t: (burn(t, 4),),
                damaging=True,
            ),
        ),
    )
    take_turn(world, caster, 1, policy=Passive(), rng=rng)
    assert [record[1] for record in records(world, SAVE)] == ["foe"]
    assert foe.hp == 56


# --- Chains and cycles ----------------------------------------------------------


def test_a_follow_ups_own_follow_up_joins_the_end_of_the_queue() -> None:
    """1 asks for 3 while 2 is still waiting."""
    world, attacker, foe, rng = duel(*HIT)
    on(attacker, "on_hit", ask(burn(foe, 1), burn(foe, 2)))
    on(
        foe,
        "on_damage_taken",
        lambda ctx: ctx.follow_up(burn(foe, 3)) if ctx.amount == 1 else None,
        always=True,
    )
    swing(world, attacker, foe, rng)
    assert amounts(world) == [10, 1, 2, 3]


def test_a_follow_up_attack_is_over_before_what_it_asks_for() -> None:
    world, attacker, foe, rng = duel(*HIT, *HIT)
    on(attacker, "on_hit", ask(MakeAttack(attacker, foe)))
    on(attacker, "on_hit", ask(burn(foe, 1)), always=True)
    swing(world, attacker, foe, rng)
    # The second hit's 1 comes behind the first hit's.
    assert amounts(world) == [10, 10, 1, 1]
    assert [record[0] for record in records(world, ATTACK, DAMAGE)] == [
        ATTACK,
        ATTACK,
        DAMAGE,
        DAMAGE,
    ]


def test_a_chain_that_ends_at_the_limit_is_not_a_cycle() -> None:
    world, attacker, foe, _ = duel(foe_hp=1000)
    left = [MAX_FOLLOW_UPS]

    def next_one(ctx: Any) -> None:
        if left[0]:
            left[0] -= 1
            ctx.follow_up(burn(foe, 1))

    on(foe, "on_damage_taken", next_one, always=True)
    resolve_damage(foe, {FIRE: 1}, rng=ScriptedRng([]), log=world.log)
    assert foe.hp == 1000 - 1 - MAX_FOLLOW_UPS


def test_a_cycle_raises_and_leaves_nothing_behind() -> None:
    """After the refusal the same world resolves an event, and only what that
    event asks for."""
    world, attacker, foe, rng = duel(foe_hp=1000)
    loop = on(
        foe,
        "on_damage_taken",
        ask(burn(foe, 1), burn(attacker, 1)),
        always=True,
    )
    with pytest.raises(FeatureContractError, match=r"test\.probe"):
        resolve_damage(foe, {FIRE: 1}, rng=rng, log=world.log)

    foe.detach(loop)
    before = (attacker.hp, foe.hp)
    on(foe, "on_damage_taken", ask(burn(attacker, 2)))
    resolve_damage(foe, {FIRE: 1}, rng=rng, log=world.log)
    assert (attacker.hp, foe.hp) == (before[0] - 2, before[1] - 1)


def test_attacks_that_start_attacks_are_a_cycle() -> None:
    rng = MersenneRng(1)
    attacker, foe = hero(), creature("foe", cell=1, hp=10_000)
    world = world_of(rng, attacker, foe)
    on(attacker, "on_attack_resolved", ask(MakeAttack(attacker, foe)), always=True)
    with pytest.raises(FeatureContractError):
        swing(world, attacker, foe, rng)


# --- No longer possible ---------------------------------------------------------


@pytest.mark.parametrize(
    "request_for",
    [
        lambda foe, by: DealDamage(foe, Amount("1d6"), FIRE, by),
        lambda foe, by: Heal(foe, Amount("1d6"), by),
        lambda foe, by: GiveTempHp(foe, Amount("1d6")),
        lambda foe, by: GiveEffect(foe, Marked(foe)),
        lambda foe, by: Push(foe, by, 10),
        lambda foe, by: Pull(foe, by, 10),
        lambda foe, by: Teleport(foe, Cell(5, 5)),
        lambda foe, by: MakeAttack(by, foe),
        lambda foe, by: Kill(foe),
        lambda foe, by: ForceSave((foe,), CON, 10, by),
    ],
)
def test_nothing_happens_to_a_creature_that_has_died(
    request_for: Callable[[Creature, Creature], FollowUp],
) -> None:
    """The hit's 10 kills a foe with 10; no die is thrown and nothing written
    after the attack."""
    world, attacker, foe, rng = duel(*HIT, foe_hp=10)
    on(attacker, "on_hit", ask(request_for(foe, attacker)))
    swing(world, attacker, foe, rng)
    assert foe.dead
    assert (foe.hp, foe.temp_hp, foe.position) == (0, 0, Cell(1, 0))
    assert list(foe.effects) == []
    assert world.log is not None
    assert world.log.records[-1][0] == ATTACK
    assert len(records(world, DROPPED)) == 1


def test_an_attack_out_of_reach_is_not_made() -> None:
    world, attacker, foe, rng = duel(*HIT)
    on(attacker, "on_hit", ask(Push(foe, attacker, 5), MakeAttack(attacker, foe)))
    swing(world, attacker, foe, rng)
    assert len(records(world, ATTACK)) == 1


def test_a_creature_brought_to_zero_does_not_attack_back() -> None:
    """A player character at 0 hit points is down and not dead."""
    rng = ScriptedRng(HIT)
    attacker = hero()
    foe = creature("foe", cell=1, hp=10, weapon=GREATSWORD, player_character=True)
    world = world_of(rng, attacker, foe)
    on(foe, "on_hit_taken", ask(MakeAttack(foe, attacker)))
    swing(world, attacker, foe, rng)
    assert not foe.dead
    assert len(records(world, ATTACK)) == 1


def test_an_incapacitated_creature_does_not_attack_back() -> None:
    """ "You can't take any action, Bonus Action, or Reaction." """
    rng = ScriptedRng(HIT)
    attacker, foe = hero(), creature("foe", cell=1, weapon=GREATSWORD)
    world = world_of(rng, attacker, foe)
    on(foe, "on_hit_taken", ask(MakeAttack(foe, attacker)))
    on(attacker, "on_hit", lambda ctx: ctx.apply_effect(foe, Incapacitated(foe)))
    swing(world, attacker, foe, rng)
    assert len(records(world, ATTACK)) == 1


def test_a_creature_its_turn_start_save_kills_takes_no_turn() -> None:
    world, _, foe, rng = duel(5)
    save = RepeatSave(CON, 10, SaveRepeat.TURN_START)
    foe.effects.apply(Marked(foe, repeat_save=save))
    on(foe, "on_save_resolved", ask(Kill(foe)))
    started: list[object] = []
    on(foe, "on_turn_start", started.append)
    policy = Passive()

    assert take_turn(world, foe, 1, policy=policy, rng=rng) == 0

    assert foe.dead
    assert started == []
    assert policy.asked == []


def turn_of(world: World, foe: Creature, rng: Rng) -> tuple[list[str], list[str]]:
    """Play `foe`'s turn in round 2: which of its two boundaries it was told
    of, and whom the policy was asked about."""
    told: list[str] = []
    on(foe, "on_turn_start", lambda ctx: told.append("on_turn_start"))
    on(foe, "on_turn_end", lambda ctx: told.append("on_turn_end"))
    policy = Passive()
    take_turn(world, foe, 2, policy=policy, rng=rng)
    return told, policy.asked


LETHAL_OR_NOT: Final = pytest.mark.parametrize("damage", [HP, 5])
"""60 kills a monster with 60 hit points; 5 leaves it its whole turn."""

BOTH: Final = ["on_turn_start", "on_turn_end"]


@LETHAL_OR_NOT
def test_a_creature_an_expiry_kills_rolls_no_turn_start_save(damage: int) -> None:
    world, _, foe, rng = duel(5)
    save = RepeatSave(CON, 10, SaveRepeat.TURN_START)
    foe.effects.apply(Marked(foe, repeat_save=save))
    ending = Duration.until_start_of_next_turn_of(foe.initiative)
    foe.effects.apply(Lasting(foe, duration=ending))
    on(foe, "on_effect_expired", ask(burn(foe, damage)))

    told, asked = turn_of(world, foe, rng)

    lives = damage < HP
    assert foe.dead is not lives
    assert len(records(world, SAVE)) == (1 if lives else 0)
    assert rng.remaining == (0 if lives else 1)
    assert told == (BOTH if lives else [])
    assert asked == (["foe"] if lives else [])


@LETHAL_OR_NOT
def test_a_creature_its_turn_start_kills_has_no_turn_end(damage: int) -> None:
    world, _, foe, rng = duel(5)
    save = RepeatSave(CON, 10, SaveRepeat.TURN_END)
    foe.effects.apply(Marked(foe, repeat_save=save))
    on(foe, "on_turn_start", ask(burn(foe, damage)))

    told, asked = turn_of(world, foe, rng)

    lives = damage < HP
    assert foe.dead is not lives
    assert len(records(world, SAVE)) == (1 if lives else 0)
    assert rng.remaining == (0 if lives else 1)
    assert told == (BOTH if lives else ["on_turn_start"])
    assert asked == (["foe"] if lives else [])


@LETHAL_OR_NOT
def test_a_creature_its_first_turn_end_save_kills_rolls_no_second(damage: int) -> None:
    world, _, foe, rng = duel(5, 6)
    save = RepeatSave(CON, 10, SaveRepeat.TURN_END)
    foe.effects.apply(Marked(foe, repeat_save=save))
    foe.effects.apply(Lasting(foe, repeat_save=save))
    on(foe, "on_save_resolved", ask(burn(foe, damage)))

    told, asked = turn_of(world, foe, rng)

    lives = damage < HP
    assert foe.dead is not lives
    assert len(records(world, SAVE)) == (2 if lives else 1)
    assert rng.remaining == (0 if lives else 1)
    assert told == (BOTH if lives else ["on_turn_start"])
    assert asked == ["foe"]


def test_a_kill_needs_no_generator() -> None:
    attacker, foe = hero(), creature("foe", cell=1)
    world = world_of(None, attacker, foe)
    on(attacker, "on_hit", ask(Kill(foe)))
    swing(world, attacker, foe, ScriptedRng(HIT))
    assert foe.dead


def test_killing_a_grappler_frees_whom_it_holds() -> None:
    world, attacker, foe, rng = duel(9)
    grappled(world, attacker, foe, rng)
    on(foe, "on_damage_taken", ask(Kill(attacker)))
    resolve_damage(foe, {FIRE: 1}, rng=rng, log=world.log)
    assert attacker.dead
    assert list(foe.effects) == []
    assert foe.speed_ft == 30


# --- Forced movement ------------------------------------------------------------


def moved(request: FollowUp, *creatures: Creature) -> World:
    """`request`, asked by the first creature as its turn starts."""
    rng = ScriptedRng([])
    world = world_of(rng, *creatures)
    on(creatures[0], "on_turn_start", ask(request))
    take_turn(world, creatures[0], 1, policy=Passive(), rng=rng)
    return world


def test_a_teleport_needs_a_free_square() -> None:
    attacker, foe, third = hero(), creature("foe", cell=1), creature("third", cell=4)
    moved(Teleport(foe, Cell(4, 0)), attacker, foe, third)
    assert foe.position == Cell(1, 0)


def test_a_teleport_passes_over_whoever_is_between() -> None:
    attacker, foe, third = hero(), creature("foe", cell=1), creature("third", cell=2)
    moved(Teleport(foe, Cell(6, 3)), attacker, foe, third)
    assert foe.position == Cell(6, 3)


@pytest.mark.parametrize(
    ("start", "feet", "end"),
    [
        (Cell(1, 0), 5, Cell(2, 0)),
        (Cell(1, 0), 10, Cell(3, 0)),
        (Cell(1, 1), 10, Cell(3, 3)),
        (Cell(0, -1), 15, Cell(0, -4)),
        (Cell(-3, 0), 9, Cell(-4, 0)),
    ],
)
def test_a_push_goes_directly_away(start: Cell, feet: int, end: Cell) -> None:
    attacker, foe = hero(), creature("foe")
    foe.position = start
    moved(Push(foe, attacker, feet), attacker, foe)
    assert foe.position == end


@pytest.mark.parametrize(
    ("start", "feet", "end"),
    [
        (Cell(4, 0), 10, Cell(2, 0)),
        (Cell(4, 0), 30, Cell(1, 0)),
        (Cell(3, 3), 10, Cell(1, 1)),
        (Cell(1, 0), 10, Cell(1, 0)),
    ],
)
def test_a_pull_goes_directly_toward_and_stops_beside(
    start: Cell, feet: int, end: Cell
) -> None:
    attacker, foe = hero(), creature("foe")
    foe.position = start
    moved(Pull(foe, attacker, feet), attacker, foe)
    assert foe.position == end


def test_a_push_stops_short_of_a_creature() -> None:
    attacker, foe, wall = hero(), creature("foe", cell=1), creature("wall", cell=4)
    moved(Push(foe, attacker, 20), attacker, foe, wall)
    assert foe.position == Cell(3, 0)


def test_a_pull_stops_short_of_a_creature() -> None:
    attacker, wall, foe = hero(), creature("wall", cell=2), creature("foe", cell=5)
    moved(Pull(foe, attacker, 20), attacker, wall, foe)
    assert foe.position == Cell(3, 0)


@pytest.mark.parametrize(
    "request_for",
    [
        lambda foe, by: Push(foe, by, 10),
        lambda foe, by: Pull(foe, by, 10),
        lambda foe, by: Teleport(foe, Cell(9, 9)),
    ],
)
def test_forced_movement_provokes_nothing_and_costs_nothing(
    request_for: Callable[[Creature, Creature], FollowUp],
) -> None:
    """XPHB "Combat" -> Opportunity Attacks. The guard is at (5, 1)."""
    rng = ScriptedRng([])
    attacker, foe = hero(), creature("foe", cell=5)
    guard = creature("guard", weapon=GREATSWORD)
    guard.position = Cell(5, 1)
    world = World(log=EventLog(), rng=rng)
    world.seat(attacker, "heroes")
    world.seat(guard, "heroes")
    world.seat(foe, "monsters")
    guard.dispatcher.bind(gate=Policy())
    guard.attach(OpportunityAttacks(guard, world=world, rng=rng))
    ready(foe, guard)
    on(attacker, "on_turn_start", ask(request_for(foe, attacker)))

    take_turn(world, attacker, 1, policy=Passive(), rng=rng)

    assert foe.position not in (Cell(5, 0), Cell(4, 0), Cell(6, 0))
    assert records(world, ATTACK) == []
    assert guard.economy.reactions == 1
    assert foe.economy.movement_ft == 30


@pytest.mark.parametrize("pushed", ["foe", "hero"])
def test_a_push_ends_a_grapple_it_breaks(pushed: str) -> None:
    """Whichever of the two is moved out of the other's grasp."""
    world, attacker, foe, rng = duel(9)
    grappled(world, attacker, foe, rng)
    pair = {"foe": (foe, attacker), "hero": (attacker, foe)}
    target, origin = pair[pushed]
    on(foe, "on_damage_taken", ask(Push(target, origin, 5)))

    resolve_damage(foe, {FIRE: 1}, rng=rng, log=world.log)

    assert grips(attacker) == []
    assert list(foe.effects) == []
    assert foe.speed_ft == 30


def test_a_teleport_to_a_square_beside_the_grappler_keeps_the_grapple() -> None:
    world, attacker, foe, rng = duel(9)
    grappled(world, attacker, foe, rng)
    on(foe, "on_damage_taken", ask(Teleport(foe, Cell(0, 1))))
    resolve_damage(foe, {FIRE: 1}, rng=rng, log=world.log)
    assert foe.position == Cell(0, 1)
    assert [grip.target for grip in grips(attacker)] == [foe]


# --- A die a handler reads ------------------------------------------------------


def add_the_roll(ctx: Any) -> None:
    ctx.damage.add(flat=ctx.roll_dice("1d6"), damage_type=FIRE)


def test_a_handler_reads_a_die_off_the_encounters_generator() -> None:
    """The 5 is thrown between the d20 and the weapon's 3 and 4: 10 + 5 = 15."""
    world, attacker, foe, rng = duel(10, 5, 3, 4)
    on(attacker, "on_hit", add_the_roll)

    assert swing(world, attacker, foe, rng).damage_dealt == 15

    rolls = records(world, ATTACK_ROLL, HANDLER_ROLL, DAMAGE_ROLL)
    assert [record[0] for record in rolls] == [ATTACK_ROLL, HANDLER_ROLL, DAMAGE_ROLL]
    assert rolls[1] == (HANDLER_ROLL, "test.probe", "1d6", 5)
    assert rng.exhausted


def test_a_summary_log_keeps_no_handler_roll() -> None:
    world, attacker, foe, rng = duel(10, 5, 3, 4, level=LogLevel.SUMMARY)
    on(attacker, "on_hit", add_the_roll)
    assert swing(world, attacker, foe, rng).damage_dealt == 15
    assert records(world, HANDLER_ROLL) == []


def test_a_handler_may_throw_a_parsed_die() -> None:
    world, attacker, foe, rng = duel(3, 2, 4)
    read: list[int] = []
    on(attacker, "on_miss", lambda ctx: read.append(ctx.roll_dice(Dice(2, 4))))
    swing(world, attacker, foe, rng)
    assert read == [6]


def test_an_encounter_gives_its_world_its_generator() -> None:
    """The handler's 4 comes before both initiative rolls."""
    attacker, foe = hero(), creature("foe", cell=1)
    world = world_of(None, attacker, foe)
    read: list[int] = []
    on(attacker, "on_encounter_start", lambda ctx: read.append(ctx.roll_dice("1d4")))
    rng = ScriptedRng([4, 18, 1, 8, 1])
    Encounter(world, policy=Passive(), rng=rng, max_rounds=1).run()
    assert read == [4]
    assert rng.exhausted


# --- Where it cannot be asked ---------------------------------------------------

ASKING: Final[list[Act]] = [
    lambda ctx: ctx.follow_up(burn(ctx.attacker, 1)),
    lambda ctx: ctx.roll_dice("1d6"),
]


@pytest.mark.parametrize("act", ASKING)
def test_outside_an_encounter_there_is_nobody_to_ask(act: Act) -> None:
    attacker, foe = hero(), creature("foe", cell=1)
    on(attacker, "on_hit", act)
    with pytest.raises(EngineAssemblyError, match="no encounter"):
        resolve_attack(attacker, foe, rng=ScriptedRng(HIT))


@pytest.mark.parametrize("act", ASKING)
def test_a_creature_that_left_the_encounter_has_nobody_to_ask(act: Act) -> None:
    world, attacker, foe, _ = duel()
    world.leave(attacker)
    on(attacker, "on_hit", act)
    with pytest.raises(EngineAssemblyError, match="no encounter"):
        resolve_attack(attacker, foe, rng=ScriptedRng(HIT))


@pytest.mark.parametrize("act", ASKING)
def test_a_world_with_no_generator_is_refused(act: Act) -> None:
    attacker, foe = hero(), creature("foe", cell=1)
    world = world_of(None, attacker, foe)
    on(attacker, "on_hit", act)
    with pytest.raises(EngineAssemblyError, match="generator"):
        swing(world, attacker, foe, ScriptedRng(HIT))


@pytest.mark.parametrize("act", ASKING)
def test_a_context_kept_past_its_handler_is_refused(act: Act) -> None:
    world, attacker, foe, rng = duel(*HIT)
    kept: list[Any] = []
    on(attacker, "on_hit", kept.append)
    swing(world, attacker, foe, rng)
    with pytest.raises(PhaseError):
        act(kept[0])
    assert foe.hp == 50


@pytest.mark.parametrize(
    "request_for",
    [
        lambda stranger, foe: burn(stranger, 1),
        lambda stranger, foe: burn(foe, 1, stranger),
        lambda stranger, foe: Push(foe, stranger, 5),
        lambda stranger, foe: MakeAttack(stranger, foe),
        lambda stranger, foe: MakeAttack(foe, stranger),
        lambda stranger, foe: Kill(stranger),
        lambda stranger, foe: ForceSave((foe, stranger), CON, 10, None),
        lambda stranger, foe: ForceSave((foe,), CON, 10, stranger),
    ],
)
def test_a_creature_of_no_part_in_the_encounter_is_refused(
    request_for: Callable[[Creature, Creature], FollowUp],
) -> None:
    world, attacker, foe, rng = duel(*HIT)
    on(attacker, "on_hit", ask(request_for(creature("stranger"), foe)))
    with pytest.raises(EngineAssemblyError, match="stranger"):
        swing(world, attacker, foe, rng)


# --- Events that are not attacks ------------------------------------------------

Doing = Callable[[World, Creature, Rng], object]


def spend(world: World, foe: Creature, rng: Rng) -> None:
    foe.resources.add(ResourceSpec(key="focus", label="Focus Point", maximum=1))
    foe.resources.spend("focus")


def lose_an_effect(world: World, foe: Creature, rng: Rng) -> None:
    marked = Marked(foe)
    foe.effects.apply(marked)
    foe.effects.remove(marked)


def outlast_an_effect(world: World, foe: Creature, rng: Rng) -> None:
    foe.effects.apply(Marked(foe, duration=Duration.until_end_of_current_turn()))
    world.clock.expire_after(world.clock.now)
    take_turn(world, foe, 1, policy=Passive(), rng=rng)


def stand_and_fall(world: World, foe: Creature, rng: Rng) -> None:
    prone = Prone(foe)
    foe.effects.apply(prone)
    foe.effects.remove(prone)


def turn(world: World, foe: Creature, rng: Rng) -> None:
    take_turn(world, foe, 1, policy=Passive(), rng=rng)


def walk(world: World, foe: Creature, rng: Rng) -> None:
    ready(foe)
    far = creature("far", cell=9)
    world.seat(far, "heroes")
    Move(foe, far, world=world).execute(rng=rng)


@pytest.mark.parametrize(
    ("event", "happens", "faces"),
    [
        ("on_effect_applied", lambda w, foe, rng: foe.effects.apply(Marked(foe)), ()),
        ("on_effect_expired", lose_an_effect, ()),
        ("on_effect_expired", outlast_an_effect, ()),
        ("on_condition_gained", stand_and_fall, ()),
        ("on_condition_lost", stand_and_fall, ()),
        ("on_turn_start", turn, ()),
        ("on_turn_end", turn, ()),
        ("on_resource_spent", spend, ()),
        ("on_move", walk, ()),
        ("on_heal", lambda w, foe, rng: heal(foe, rng=rng, flat=1), ()),
        ("on_temp_hp_gained", lambda w, foe, rng: grant_temp_hp(foe, 1), ()),
        (
            "on_saving_throw",
            lambda w, foe, rng: saving_throw(foe, ability=CON, dc=10, rng=rng),
            (9,),
        ),
        (
            "on_forced_save",
            lambda w, foe, rng: force_save(foe, (foe,), ability=CON, dc=9, rng=rng),
            (9,),
        ),
    ],
)
def test_a_follow_up_from_any_event_is_resolved(
    event: str, happens: Doing, faces: tuple[int, ...]
) -> None:
    world, attacker, foe, rng = duel(*faces)
    on(foe, event, ask(burn(attacker, 5)))
    happens(world, foe, rng)
    assert attacker.hp == 55
    assert amounts(world) == [5]


def test_an_effect_is_held_before_what_its_application_asks_for() -> None:
    world, _, foe, _ = duel()
    on(foe, "on_effect_applied", ask(burn(foe, 5)))
    held: list[int] = []
    on(foe, "on_damage_taken", lambda ctx: held.append(len(tuple(foe.effects))))
    foe.effects.apply(Marked(foe))
    assert held == [1]


def held_when_hurt(foe: Creature) -> list[int]:
    """How many effects `foe` holds each time it takes damage, as it does."""
    held: list[int] = []
    on(
        foe,
        "on_damage_taken",
        lambda ctx: held.append(len(tuple(foe.effects))),
        always=True,
    )
    return held


@pytest.mark.parametrize("event", ["on_turn_start", "on_turn_end"])
def test_a_boundarys_queued_effects_land_before_its_follow_up(event: str) -> None:
    world, _, foe, rng = duel()

    def queue(ctx: Any) -> None:
        ctx.follow_up(burn(foe, 5))
        ctx.apply_effect(foe, Marked(foe))
        ctx.apply_effect(foe, Prone(foe))

    on(foe, event, queue)
    held = held_when_hurt(foe)
    take_turn(world, foe, 1, policy=Passive(), rng=rng)
    assert held == [2]


def test_a_transaction_announces_every_spend_before_a_follow_up() -> None:
    world, _, foe, _ = duel()
    foe.resources.add(
        ResourceSpec(key="focus", label="Focus Point", maximum=1),
        ResourceSpec(key="rage", label="Rage", maximum=1),
    )
    told: list[str] = []
    on(foe, "on_resource_spent", lambda ctx: told.append(ctx.resource), always=True)
    on(foe, "on_resource_spent", ask(burn(foe, 5)))
    on(foe, "on_damage_taken", lambda ctx: told.append("follow-up"))
    with foe.resources.transaction() as txn:
        txn.spend("focus")
        txn.spend("rage")
    assert told == ["focus", "rage", "follow-up"]


@pytest.mark.parametrize(
    "duration_of",
    [Duration.until_start_of_next_turn_of, Duration.until_end_of_next_turn_of],
)
def test_effects_that_end_together_are_all_gone_before_a_follow_up(
    duration_of: Callable[[InitiativeKey], Duration],
) -> None:
    world, _, foe, rng = duel()
    duration = duration_of(foe.initiative)
    foe.effects.apply(Marked(foe, duration=duration))
    foe.effects.apply(Lasting(foe, duration=duration))
    assert len(tuple(foe.effects)) == 2
    on(foe, "on_effect_expired", ask(burn(foe, 5)))
    held = held_when_hurt(foe)
    take_turn(world, foe, 2, policy=Passive(), rng=rng)
    assert held == [0]


def test_a_follow_up_on_an_initiative_roll_waits_for_the_whole_order() -> None:
    attacker, foe = hero(), creature("foe", cell=1)
    world = world_of(None, attacker, foe)
    on(attacker, "on_initiative_roll", ask(burn(foe, 5)))
    rng = ScriptedRng([18, 1, 8, 1])
    Encounter(world, policy=Passive(), rng=rng, max_rounds=1).run()
    assert [r[0] for r in records(world, INITIATIVE, DAMAGE, ROUND_START)] == [
        INITIATIVE,
        INITIATIVE,
        DAMAGE,
        ROUND_START,
    ]


def test_a_late_joiners_follow_up_is_resolved_with_its_place_settled() -> None:
    """The joiner rolls 5: it asks on its roll, and is hit in its own place."""
    attacker, foe, late = hero(), creature("foe", cell=1), creature("late", cell=5)
    world = world_of(None, attacker, foe)
    rng = ScriptedRng([18, 1, 8, 1, 5, 1])
    fight = Encounter(world, policy=Passive(), rng=rng, max_rounds=1)
    on(late, "on_initiative_roll", ask(burn(late, 5)))
    seats: list[int] = []
    on(late, "on_damage_taken", lambda ctx: seats.append(late.initiative.initiative))
    on(attacker, "on_turn_start", lambda ctx: fight.join(late, "monsters"))
    fight.run()
    assert late.hp == 55
    assert seats == [5]


@pytest.mark.parametrize(
    ("event", "before", "after"),
    [
        ("on_encounter_start", None, INITIATIVE),
        ("on_round_start", ROUND_START, TURN_START),
        ("on_round_end", TURN_END, ROUND_END),
        ("on_encounter_end", ROUND_END, None),
    ],
)
def test_a_follow_up_on_a_boundary_of_the_fight_happens_there(
    event: str, before: str | None, after: str | None
) -> None:
    attacker, foe = hero(), creature("foe", cell=1)
    world = world_of(None, attacker, foe)
    on(attacker, event, ask(burn(foe, 5)))
    rng = ScriptedRng([18, 1, 8, 1])
    Encounter(world, policy=Passive(), rng=rng, max_rounds=1).run()
    assert world.log is not None
    kinds = [None, *(record[0] for record in world.log), None]
    at = kinds.index(DAMAGE)
    assert (kinds[at - 1], kinds[at + 1]) == (before, after)
    assert foe.hp == 55


def test_an_attack_before_the_first_round_is_in_no_rounds_tally(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def arm(character: Character, apl: Apl, world: World, *, rng: Rng) -> Apl:
        target = next(one for one in world if isinstance(one, TargetDummy))
        on(character, "on_encounter_start", ask(MakeAttack(character, target)))
        return arm_character(character, apl, world, rng=rng)

    monkeypatch.setattr(scenario, "arm_character", arm)
    loaded = scenario.load(
        scenario.Scenario(
            builds=(fighter(),),
            catalogue=CATALOGUE,
            dummy=DummySpec(hp=1000, ac=1),
            max_rounds=1,
        )
    )
    log = EventLog()

    outcome = scenario.fight(loaded, rng=MersenneRng(1), log=log)

    begins = next(i for i, record in enumerate(log) if record[0] == ROUND_START)
    early = [record for record in log.records[:begins] if record[0] == ATTACK]
    later = [record for record in log.records[begins:] if record[0] == ATTACK]
    assert len(early) == 1
    assert outcome.attacks_per_round == (len(later),)


# --- Nobody asks ----------------------------------------------------------------


@pytest.mark.parametrize("seed", range(5))
def test_a_fight_nobody_asks_anything_in_is_unchanged(seed: int) -> None:
    """A source listening to every hook and asking for nothing leaves the
    records and the generator where they were."""

    def fight(*, listening: bool) -> tuple[tuple[Record, ...], int]:
        attacker, foe = hero(), creature("foe", cell=1, weapon=GREATSWORD)
        world = world_of(None, attacker, foe)
        if listening:
            for spec in all_hooks():
                on(attacker, spec.name, lambda ctx: None, always=True)
        rng = MersenneRng(seed)
        Encounter(world, policy=FirstAttack(), rng=rng).run()
        assert world.log is not None
        return world.log.records, rng.roll(2**20)

    assert fight(listening=True) == fight(listening=False)
