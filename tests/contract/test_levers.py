"""What the `w3x` performance levers may not change: a pooled context comes back
empty, a hook nobody listens to costs nothing but time, and each short cut
agrees with the long way round.

Attacks are `observer_fixtures.Fight`'s, and its docstring has the arithmetic.

`docs/decisions.md` § w3x.
"""

import copy
import dataclasses
import pickle
from collections.abc import Callable, Iterator, Mapping
from itertools import product
from types import FunctionType, SimpleNamespace
from typing import Any, Final, NamedTuple

import pytest

from combatant_fixtures import FakeCreature
from dndsim.conditions.stunned import Stunned
from dndsim.core import rng as rng_module
from dndsim.core.dice import Dice
from dndsim.core.errors import PhaseError
from dndsim.core.geometry import Cell, distance_ft, in_reach
from dndsim.core.log import LogLevel
from dndsim.core.rng import MersenneRng, Rng, ScriptedRng
from dndsim.core.timeline import Duration, Expiry, InitiativeKey, TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.creatures.resources import ResourceSpec
from dndsim.creatures.stats import Weapon
from dndsim.engine.attack import (
    FRESH,
    AttackContexts,
    AttackResult,
    PooledContexts,
    resolve_attack,
)
from dndsim.engine.damage import resolve_damage, roll_damage
from dndsim.hooks import contexts as contexts_module
from dndsim.hooks.contexts import (
    AdvantageLedger,
    Amount,
    Context,
    DamageBag,
    DealDamage,
    EffectContext,
)
from dndsim.hooks.contexts import Effect as AnyEffect
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules import enums
from dndsim.rules.enums import ActionCost, DamageType, Mastery, Outcome, Size
from interaction_fixtures import creature
from observer_fixtures import HIT, HP, MISS, Fight, ask, listen, ready, skip
from weapon_fixtures import BLOWGUN, GREATSWORD

FIRE: Final = DamageType.FIRE
SOMEBODY: Final = FakeCreature("somebody")

# --- A pooled context's own bags ---------------------------------------------

Change = Callable[[Any], object]


def _thrown(roll: Any) -> None:
    roll.throw(ScriptedRng([7] * 4), AdvantageLedger(), 3)


def _after_throw(change: Change) -> Change:
    def act(roll: Any) -> None:
        _thrown(roll)
        change(roll)

    return act


def _against_ac(roll: Any) -> None:
    _thrown(roll)
    roll.compare(5, crit_threshold=7, critical=True)


CHANGES: Final[Mapping[str, Mapping[str, tuple[Change, ...]]]] = {
    "AdvantageLedger": {
        "grant": (lambda bag: bag.grant("why"),),
        "impose": (lambda bag: bag.impose("why"),),
        "forbid_advantage": (lambda bag: bag.forbid_advantage(),),
        "forbid_disadvantage": (lambda bag: bag.forbid_disadvantage(),),
        "ignore_advantage": (lambda bag: bag.ignore_advantage("why"),),
        "ignore_disadvantage": (lambda bag: bag.ignore_disadvantage("why"),),
    },
    "ModifierBag": {
        "add": (lambda bag: bag.add(flat=2), lambda bag: bag.add(dice="1d4")),
    },
    "HealingBag": {
        "add": (lambda bag: bag.add(flat=2), lambda bag: bag.add(dice="1d4")),
        "floor_dice": (lambda bag: bag.floor_dice(3),),
        "reroll_dice": (lambda bag: bag.reroll_dice(1),),
        "maximise_dice": (lambda bag: bag.maximise_dice(),),
    },
    "D20Roll": {
        "throw": (_thrown,),
        "settle": (_after_throw(lambda roll: roll.settle()),),
        "reroll": (
            _after_throw(lambda roll: roll.reroll()),
            _after_throw(lambda roll: roll.reroll(advantage=True)),
        ),
        "replace": (
            lambda roll: roll.replace(20),
            _after_throw(lambda roll: roll.replace(20)),
        ),
        "floor": (
            lambda roll: roll.floor(10),
            _after_throw(lambda roll: roll.floor(10)),
        ),
        "add": (_after_throw(lambda roll: roll.add(flat=2)),),
        "subtract": (_after_throw(lambda roll: roll.subtract(flat=2)),),
    },
    "AttackRoll": {"compare": (_against_ac,)},
    "MitigationLedger": {
        "resist": (lambda bag: bag.resist(FIRE),),
        "immune": (lambda bag: bag.immune(FIRE),),
        "vulnerable": (lambda bag: bag.vulnerable(FIRE),),
        "reduce": (
            lambda bag: bag.reduce(None, 3, None),
            lambda bag: bag.reduce("1d4", 0, {FIRE}),
        ),
        "halve": (lambda bag: bag.halve("why"),),
        "absorb": (lambda bag: bag.absorb(SimpleNamespace(absorbs=True)),),
    },
    "OverrideLedger": {"claim": (lambda bag: bag.claim("ctx.fail()", "why"),)},
    "SurvivalLedger": {
        "claim": (lambda bag: bag.claim("ctx.prevent()", "why"),),
        "survive": (lambda bag: bag.survive("why", 1),),
    },
    "MasteryLedger": {
        "swap": (lambda bag: bag.swap(Mastery.VEX),),
        "add": (lambda bag: bag.add(Mastery.VEX),),
    },
    "FavourLedger": {
        "give": (lambda bag: bag.give("a", SOMEBODY, "why", advantage=True),),
    },
    "TargetLedger": {"drop": (lambda bag: bag.drop(SOMEBODY, "why"),)},
}
"""Every way to change each bag a context owns, by the bag's class and method.
An `AttackRoll` is changed in every way a `D20Roll` is too."""

READERS: Final[Mapping[str, frozenset[str]]] = {
    "AdvantageLedger": frozenset({"edge"}),
    "MasteryLedger": frozenset({"settled"}),
    "TargetLedger": frozenset({"holds"}),
}
"""The public methods that change nothing."""

UNREADABLE: Final = frozenset(
    {
        "_armour_class",
        "_critical",
        "_crit_threshold",
        "_dice",
        "_edge",
        "_ledger",
        "_modifier",
        "_natural",
        "_outcome",
        "_total",
    }
)
"""What a roll keeps of the last throw, which nobody can read before the next
one overwrites it: `test_a_reopened_roll_is_not_thrown_yet`."""

OWNERS: Final = [
    (cls, name)
    for cls in vars(contexts_module).values()
    if isinstance(cls, type) and issubclass(cls, Context)
    for name in cls._owned_bags
]


def _changes(kind: str) -> Mapping[str, tuple[Change, ...]]:
    own = CHANGES[kind]
    return {**CHANGES["D20Roll"], **own} if kind == "AttackRoll" else own


def _slots(bag: object) -> dict[str, object]:
    """What `bag` holds, but for whose it is and whether it was touched."""
    names = {
        name for base in type(bag).__mro__ for name in getattr(base, "__slots__", ())
    }
    held = {
        name: getattr(bag, name, "unset") for name in names - {"_frame", "_touched"}
    }
    # Copied, or a collection emptied later would empty this too.
    return {
        name: copy.copy(value) if isinstance(value, (list, set)) else value
        for name, value in held.items()
    }


def _handed(cls: type[Context]) -> dict[str, Any]:
    """A value for every field `cls` does not default."""
    return {
        name: DamageBag() if name in cls._bag_fields else object()
        for name in cls._required_fields
    }


def _clean(bag: object) -> dict[str, object]:
    """The slots of `bag` that `reopen()` answers for."""
    kept = UNREADABLE if isinstance(bag, contexts_module.D20Roll) else frozenset()
    return {name: held for name, held in _slots(bag).items() if name not in kept}


def test_every_way_to_change_an_owned_bag_is_listed() -> None:
    owned: set[Any] = {
        spec.default_factory
        for owner, name in OWNERS
        for spec in dataclasses.fields(owner)
        if spec.name == name
    }
    assert {cls.__name__ for cls in owned} == set(CHANGES)
    for cls in owned:
        public = {
            name
            for base in cls.__mro__
            for name, value in vars(base).items()
            if isinstance(value, FunctionType) and not name.startswith("_")
        }
        listed = set(_changes(cls.__name__)) | READERS.get(cls.__name__, frozenset())
        assert public - {"clear"} == listed, cls.__name__


@pytest.mark.parametrize(
    ("cls", "name"), OWNERS, ids=[f"{cls.__name__}.{name}" for cls, name in OWNERS]
)
def test_reopen_empties_whatever_was_changed(cls: type[Context], name: str) -> None:
    ctx: Any = cls(**_handed(cls))
    fresh = getattr(cls(**_handed(cls)), name)
    bag = getattr(ctx, name)
    for method, ways in _changes(type(bag).__name__).items():
        for change in ways:
            ctx.stamp("test.changes", Phase.NORMAL)
            change(bag)
            assert _slots(bag) != _slots(fresh), f"{method} changed nothing"
            ctx.reopen(**_handed(cls))
            assert getattr(ctx, name) is bag
            assert _clean(bag) == _clean(fresh), method
    # The other bags of the context were not touched, and are as they were.
    for other in cls._owned_bags:
        twin = getattr(cls(**_handed(cls)), other)
        assert _clean(getattr(ctx, other)) == _clean(twin)


@pytest.mark.parametrize("name", ["D20Roll", "AttackRoll"])
def test_a_reopened_roll_is_not_thrown_yet(name: str) -> None:
    """Its last throw cannot be read, and leaves nothing in the next."""
    cls: type[Context] = (
        contexts_module.AttackDeclaredContext
        if name == "AttackRoll"
        else contexts_module.D20TestContext
    )
    for ways in _changes(name).values():
        for change in ways:
            ctx: Any = cls(**_handed(cls))
            ctx.stamp("test.changes", Phase.NORMAL)
            change(ctx.roll)
            ctx.reopen(**_handed(cls))
            fresh: Any = cls(**_handed(cls))
            for attribute in ("natural", "total", "dice", "outcome"):
                if hasattr(type(ctx.roll), attribute):
                    with pytest.raises(PhaseError):
                        getattr(ctx.roll, attribute)
            ledger = AdvantageLedger()
            for one in (ctx, fresh):
                rng = ScriptedRng([4])
                one.roll.throw(rng, ledger, 1)
                if name == "AttackRoll":
                    one.roll.compare(5, crit_threshold=20, critical=False)
            left, right = _slots(ctx.roll), _slots(fresh.roll)
            del left["_rng"], right["_rng"]
            assert left == right


# --- A hook nobody listens to ------------------------------------------------

ATTACKING: Final = (
    "on_declare_attack",
    "on_attack_rolled",
    "on_miss",
    "on_hit",
    "on_damage_roll",
    "on_damage_rolled",
    "on_attack_resolved",
)
DEFENDING: Final = (
    "on_incoming_attack_declared",
    "on_hit_taken",
    "on_incoming_damage",
    "on_damage_taken",
)
OBSERVING: Final = (
    "on_observed_attack_declared",
    "on_observed_attack_rolled",
    "on_observed_hit",
    "on_observed_miss",
    "on_observed_damage",
    "on_observed_attack_resolved",
)
POOLS: Final = pytest.mark.parametrize("pooled", [False, True], ids=["fresh", "pooled"])


def _contexts(fight: Fight, *, pooled: bool, weapon: Weapon) -> AttackContexts:
    return PooledContexts(fight.hero, fight.foe, weapon) if pooled else FRESH


class Bout(NamedTuple):
    weapon: Weapon = GREATSWORD
    foe_hp: int = HP
    temp_hp: int = 0
    foe_is_pc: bool = False
    level: LogLevel = LogLevel.FULL


BOUTS: Final = {
    "plain": Bout(),
    "flat damage": Bout(weapon=BLOWGUN),
    "temporary hit points": Bout(temp_hp=9),
    "a monster dropped": Bout(foe_hp=12),
    "a character dropped": Bout(foe_hp=12, foe_is_pc=True),
    "summary log": Bout(foe_hp=25, temp_hp=5, level=LogLevel.SUMMARY),
}


def _bout(
    bout: Bout,
    seed: int,
    *,
    pooled: bool,
    events: tuple[str, ...] = (),
) -> tuple[list[object], set[Outcome | None]]:
    """Up to six attacks, with a listener that skips on each of `events`: all
    that they left behind, and the outcomes."""
    fight = Fight(foe_hp=bout.foe_hp, foe_is_pc=bout.foe_is_pc, level=bout.level)
    fight.foe.temp_hp = bout.temp_hp
    for event in events:
        if event in OBSERVING:
            listen(fight.near, event, skip)
            listen(fight.far, event, skip)
        else:
            listen(fight.hero if event in ATTACKING else fight.foe, event, skip)
    rng = MersenneRng(seed)
    contexts = _contexts(fight, pooled=pooled, weapon=bout.weapon)
    seen: list[object] = []
    outcomes: set[Outcome | None] = set()
    for _ in range(6):
        if not fight.foe.is_alive:
            break
        result = resolve_attack(
            fight.hero,
            fight.foe,
            rng=rng,
            weapon=bout.weapon,
            contexts=contexts,
            log=fight.log,
            world=fight.world,
        )
        outcomes.add(result.outcome)
        foe = fight.foe
        seen.append((result, foe.hp, foe.temp_hp, foe.is_alive, foe.conditions))
    return [*seen, rng.roll(10**6), *fight.log], outcomes


@POOLS
@pytest.mark.parametrize("name", BOUTS)
def test_listeners_that_skip_change_nothing(name: str, pooled: bool) -> None:
    bout = BOUTS[name]
    seen: set[Outcome | None] = set()
    for seed in range(30):
        alone, outcomes = _bout(bout, seed, pooled=pooled)
        seen |= outcomes
        for events in (
            ATTACKING,
            DEFENDING,
            OBSERVING,
            (*ATTACKING, *DEFENDING, *OBSERVING),
        ):
            assert _bout(bout, seed, pooled=pooled, events=events)[0] == alone
    if name == "plain":
        assert seen == set(Outcome)


@pytest.mark.parametrize("event", [*ATTACKING, *DEFENDING, *OBSERVING])
def test_one_listener_that_skips_changes_nothing(event: str) -> None:
    bout = Bout(foe_hp=25, temp_hp=5, foe_is_pc=True)
    for seed in range(8):
        alone, _ = _bout(bout, seed, pooled=False)
        assert _bout(bout, seed, pooled=True, events=(event,))[0] == alone


@POOLS
@pytest.mark.parametrize("event", [*ATTACKING, *DEFENDING])
def test_a_listener_is_heard_when_it_is_the_only_one(event: str, pooled: bool) -> None:
    fight = Fight(*(MISS if event == "on_miss" else HIT))
    heard: list[object] = []
    listen(fight.hero if event in ATTACKING else fight.foe, event, heard.append)
    fight.swing(contexts=_contexts(fight, pooled=pooled, weapon=GREATSWORD))
    assert len(heard) == 1


@POOLS
@pytest.mark.parametrize("faces", [HIT, MISS], ids=["hit", "miss"])
def test_an_onlooker_hears_an_attack_between_creatures_that_listen_to_nothing(
    faces: tuple[int, ...], pooled: bool
) -> None:
    """Each event on its own, so that no other's listener has its context made."""
    struck = faces == HIT
    happen = {
        "on_observed_attack_declared": 1,
        "on_observed_attack_rolled": 1,
        "on_observed_hit": int(struck),
        "on_observed_miss": int(not struck),
        "on_observed_damage": int(struck),
        "on_observed_attack_resolved": 1,
    }
    for event, times in happen.items():
        fight = Fight(*faces)
        heard: list[object] = []
        listen(fight.far, event, heard.append)
        fight.swing(contexts=_contexts(fight, pooled=pooled, weapon=GREATSWORD))
        assert len(heard) == times, event
        assert fight.foe.hp == (HP - 10 if struck else HP)


@POOLS
@pytest.mark.parametrize(
    ("event", "observed", "faces"),
    [
        ("on_miss", "on_observed_miss", MISS),
        ("on_attack_rolled", "on_observed_attack_rolled", HIT),
        ("on_incoming_damage", "on_observed_damage", HIT),
        ("on_attack_resolved", "on_observed_attack_resolved", HIT),
    ],
)
def test_an_onlooker_who_begins_to_listen_during_the_event_hears_it(
    event: str, observed: str, faces: tuple[int, ...], pooled: bool
) -> None:
    fight = Fight(*faces)
    heard: list[object] = []
    owner = fight.hero if event in ATTACKING else fight.foe
    listen(owner, event, lambda ctx: listen(fight.near, observed, heard.append))
    fight.swing(contexts=_contexts(fight, pooled=pooled, weapon=GREATSWORD))
    assert len(heard) == 1


@POOLS
def test_a_listener_attached_by_the_hook_before_is_heard(pooled: bool) -> None:
    """What a creature listens to is read as the attack reaches each hook."""
    fight = Fight(*HIT)
    heard: list[str] = []
    order = (*ATTACKING[:2], *ATTACKING[3:])

    def chain(index: int) -> Callable[[Any], None]:
        def act(ctx: Any) -> None:
            heard.append(order[index])
            if index + 1 < len(order):
                listen(fight.hero, order[index + 1], chain(index + 1))

        return act

    listen(fight.hero, order[0], chain(0))
    fight.swing(contexts=_contexts(fight, pooled=pooled, weapon=GREATSWORD))
    assert heard == list(order)


@POOLS
@pytest.mark.parametrize("listening", [False, True])
@pytest.mark.parametrize(
    ("dealt", "temp_hp", "total", "left"),
    [(9, 0, 4, (0, 56)), (1, 0, 0, (0, 60)), (9, 3, 4, (0, 59)), (9, 7, 4, (3, 60))],
)
def test_damage_a_caller_halves_is_halved_whoever_listens(
    dealt: int,
    temp_hp: int,
    total: int,
    left: tuple[int, int],
    listening: bool,
    pooled: bool,
) -> None:
    """Rounded down, then temporary hit points, then hit points."""
    fight = Fight()
    foe = fight.foe
    foe.temp_hp = temp_hp
    if listening:
        listen(foe, "on_incoming_damage", skip)
        listen(foe, "on_damage_taken", skip)
    contexts = _contexts(fight, pooled=pooled, weapon=GREATSWORD)
    amounts = {FIRE: dealt}
    for again in range(2):
        came_to = resolve_damage(
            foe,
            amounts,
            rng=fight.rng,
            contexts=contexts,
            halved_by=None if again else "saved",
            log=fight.log,
        )
        if not again:
            assert (came_to, (foe.temp_hp, foe.hp)) == (total, left)
        else:
            # Nothing of the halving is left for the next instance.
            assert came_to == dealt


@pytest.mark.parametrize("listening", [False, True])
def test_a_resource_spent_unheard_is_logged_and_ends_the_event(listening: bool) -> None:
    fight = Fight()
    hero = fight.hero
    hero.resources.add(ResourceSpec("ki", "Focus Point", 5))
    if listening:
        listen(hero, "on_resource_spent", skip)
    due = DealDamage(fight.foe, Amount(flat=3), FIRE, hero)

    fight.world.aftermath.ask("test.asks", due)
    hero.resources.spend("ki", 2)
    assert fight.foe.hp == HP - 3

    with hero.resources.transaction() as paid:
        paid.spend("ki")
        fight.world.aftermath.ask("test.asks", due)
        assert fight.foe.hp == HP - 3
    assert fight.foe.hp == HP - 6
    assert [record[-1] for record in fight.records("resource_spent")] == [2, 1]
    assert not hero.resources.can_spend("ki", 3)
    assert hero.resources.can_spend("ki", 2)


def test_what_answers_a_resource_being_spent_is_told() -> None:
    fight = Fight()
    fight.hero.resources.add(ResourceSpec("ki", "Focus Point", 5))
    due = DealDamage(fight.foe, Amount(flat=3), FIRE, fight.hero)
    listen(fight.hero, "on_resource_spent", ask(due))
    fight.hero.resources.spend("ki")
    assert fight.foe.hp == HP - 3


# --- A roll turned round -----------------------------------------------------


def _graze(ctx: Any) -> None:
    ctx.damage.add(flat=3)


def _to_hit(ctx: Any) -> None:
    ctx.make_hit("turned")


def _to_miss(ctx: Any) -> None:
    ctx.make_miss("turned")


@POOLS
@pytest.mark.parametrize(
    ("faces", "on_miss", "on_hit_taken", "expected"),
    [
        ((3,), None, None, AttackResult(Outcome.MISS, 0)),
        ((3,), _graze, None, AttackResult(Outcome.MISS, 3)),
        ((3, 3, 4), _to_hit, None, AttackResult(Outcome.HIT, 10)),
        ((10,), None, _to_miss, AttackResult(Outcome.MISS, 0)),
        ((10,), _graze, _to_miss, AttackResult(Outcome.MISS, 3)),
        ((20,), None, _to_miss, AttackResult(Outcome.MISS, 0)),
        ((10, 3, 4), _to_hit, _to_miss, AttackResult(Outcome.HIT, 10)),
        ((3,), _to_hit, _to_miss, AttackResult(Outcome.MISS, 0)),
    ],
)
def test_an_attack_turned_round(
    faces: tuple[int, ...],
    on_miss: Callable[[Any], None] | None,
    on_hit_taken: Callable[[Any], None] | None,
    expected: AttackResult,
    pooled: bool,
) -> None:
    """Between two attacks nobody answers, which it takes nothing from and
    leaves nothing to."""
    plain = (*MISS, *HIT)
    fight = Fight(*plain, *faces, *plain)
    contexts = _contexts(fight, pooled=pooled, weapon=GREATSWORD)
    quiet = [AttackResult(Outcome.MISS, 0), AttackResult(Outcome.HIT, 10)]
    assert [fight.swing(contexts=contexts) for _ in quiet] == quiet

    answering = [
        (owner, listen(owner, event, act))
        for owner, event, act in (
            (fight.hero, "on_miss", on_miss),
            (fight.foe, "on_hit_taken", on_hit_taken),
        )
        if act is not None
    ]
    assert fight.swing(contexts=contexts) == expected
    for owner, source in answering:
        owner.detach(source)

    assert [fight.swing(contexts=contexts) for _ in quiet] == quiet
    assert fight.rng.exhausted
    assert fight.foe.hp == HP - 20 - expected.damage_dealt


# --- Dice --------------------------------------------------------------------

SIDES: Final = (1, 2, 4, 6, 8, 10, 12, 20, 100, 7919, 3 * 10**9)
"""The last discards about three words in ten."""


@pytest.mark.parametrize("first_use", [False, True])
@pytest.mark.parametrize("sides", SIDES)
def test_a_total_is_that_many_rolls(
    sides: int, first_use: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    for seed, count in product(range(10), (0, 1, 2, 3, 20)):
        one, other = MersenneRng(seed), MersenneRng(seed)
        monkeypatch.setattr(rng_module, "_THRESHOLDS", {})
        if not first_use:
            MersenneRng(0).roll(sides)
        total = one.total(count, sides)
        assert total == sum(other.roll(sides) for _ in range(count))
        assert one.roll(10**6) == other.roll(10**6)


def test_a_scripted_total_is_that_many_rolls() -> None:
    rng = ScriptedRng([3, 4, 5, 2])
    assert rng.total(3, 6) == 12
    assert rng.total(0, 6) == 0
    assert rng.roll(4) == 2
    assert rng.exhausted


@pytest.mark.parametrize("make", [lambda: MersenneRng(1), lambda: ScriptedRng([1])])
def test_a_total_refuses_a_die_with_no_sides(make: Callable[[], Rng]) -> None:
    with pytest.raises(ValueError):
        make().total(1, 0)


class Recorder:
    """An `Rng` that remembers the sides of each die it threw."""

    def __init__(self, seed: int) -> None:
        self.thrown: list[int] = []
        self._rng = MersenneRng(seed)

    def roll(self, sides: int) -> int:
        self.thrown.append(sides)
        return self._rng.roll(sides)

    def total(self, count: int, sides: int) -> int:
        return sum([self.roll(sides) for _ in range(count)])


def test_a_critical_hit_draws_the_doubled_pool() -> None:
    """Each part's dice twice before the next part's, and flat once."""
    ctx: Any = contexts_module.HitContext(
        **{**_handed(contexts_module.HitContext), "damage": DamageBag(FIRE)}
    )
    ctx.stamp("test.adds", Phase.NORMAL)
    ctx.damage.add(dice="2d6", flat=3)
    ctx.damage.add(flat=2, damage_type=DamageType.COLD)
    ctx.damage.add(dice="1d8", damage_type=DamageType.COLD)
    for seed in range(20):
        rng, by_hand = Recorder(seed), MersenneRng(seed)
        fire = Dice(4, 6).roll(by_hand) + 3
        cold = 2 + Dice(2, 8).roll(by_hand)
        assert roll_damage(ctx.damage, rng=rng, critical=True) == {
            FIRE: fire,
            DamageType.COLD: cold,
        }
        assert rng.thrown == [6, 6, 6, 6, 8, 8]
        assert rng.roll(100) == by_hand.roll(100)


# --- Reach -------------------------------------------------------------------


@pytest.mark.parametrize("sizes", list(product(Size, Size)), ids=str)
def test_in_reach_is_a_distance_compared(sizes: tuple[Size, Size]) -> None:
    mine, theirs = sizes
    here = Cell(5, 5)
    for x, y, reach_ft in product(range(11), range(11), (-5, -1, 0, 4, 5, 9, 10, 15)):
        there = Cell(x, y)
        feet = distance_ft(here, there, origin_size=mine, destination_size=theirs)
        assert (
            in_reach(here, there, reach_ft, origin_size=mine, destination_size=theirs)
        ) is (feet <= reach_ft)
        if sizes == (Size.MEDIUM, Size.MEDIUM):
            assert feet == 5 * max(abs(x - 5), abs(y - 5))


# --- Deadlines ---------------------------------------------------------------


def _seat(initiative: int, tiebreak: float = 0.5) -> InitiativeKey:
    return InitiativeKey(
        initiative=initiative, dexterity=10, player_character=True, tiebreak=tiebreak
    )


def _times() -> Iterator[TimeKey]:
    """Every boundary of two rounds, in the order play runs."""
    first = _seat(15, 0.1)
    order = (first, first.sharing_turn(), _seat(15, 0.2), _seat(-1))
    for round_, seat, phase in product((1, 2), order, TurnPhase):
        yield TimeKey(round_, seat, phase)


def test_a_deadline_follows_the_order_of_play() -> None:
    times = list(_times())
    for (at, end), (now, time) in product(enumerate(times), enumerate(_times())):
        for through_phase in (False, True):
            expiry = Expiry(end, through_phase=through_phase)
            assert expiry.expires_before(time) is (
                now > at if through_phase else now >= at
            )
            assert expiry.expires_after(time) is (now >= at)
        assert (time > end, time >= end, time == end) == (
            now > at,
            now >= at,
            now == at,
        )


class Fades(Effect):
    """Takes `other` with it when it ends."""

    __slots__ = ("other",)

    ID = "test.fades"

    def __init__(
        self,
        owner: Creature,
        duration: Duration | None,
        other: Effect | None = None,
    ) -> None:
        super().__init__(owner, duration=duration)
        self.other = other

    @hook("on_effect_expired")
    def take(self, ctx: EffectContext) -> R:
        if ctx.effect is not self or self.other is None:
            return R.SKIPPED
        assert isinstance(self.owner, Creature)
        self.owner.effects.remove(self.other)
        return R.APPLIED


class Follows(Fades):
    __slots__ = ()

    ID = "test.follows"


class Dragged(Fades):
    __slots__ = ()

    ID = "test.dragged"


class Stays(Fades):
    __slots__ = ()

    ID = "test.stays"


@pytest.mark.parametrize("through", [False, True])
def test_one_sweep_ends_each_effect_once(through: bool) -> None:
    """Dragged is due in the sweep that Fades ends in, and goes with it. Stays
    has a later deadline, and outlasts them all."""
    hero = creature("hero")
    hero.initiative = _seat(15)
    hero.effects.expire_before(TimeKey(1, _seat(15), TurnPhase.START))
    due = Duration.until_start_of_next_turn_of(hero.initiative)
    dragged = Dragged(hero, due)
    stays = Stays(hero, Duration.until_end_of_next_turn_of(hero.initiative))
    ended: list[str] = []
    listen(hero, "on_effect_expired", lambda ctx: ended.append(ctx.effect.name))
    for effect in (Fades(hero, due, dragged), dragged, Follows(hero, due), stays):
        assert hero.effects.apply(effect) is effect

    store = hero.effects
    sweep = store.expire_after if through else store.expire_before
    sweep(TimeKey(1, _seat(5), TurnPhase.END))
    assert ended == []
    sweep(TimeKey(2, _seat(15), TurnPhase.START))
    assert sorted(ended) == ["test.dragged", "test.fades", "test.follows"]
    assert list(store) == [stays]
    store.expire_after(TimeKey(2, _seat(15), TurnPhase.END))
    assert list(store) == []
    assert ended[-1] == "test.stays"
    assert len(ended) == 4


# --- Enums -------------------------------------------------------------------

ENUMS: Final = [getattr(enums, name) for name in enums.__all__]


@pytest.mark.parametrize("cls", ENUMS, ids=lambda cls: cls.__name__)
def test_a_member_survives_being_copied(cls: Any) -> None:
    members = list(cls)
    assert members
    table = {member: member.value for member in members}
    round_trips: tuple[Callable[[Any], Any], ...] = (
        copy.copy,
        copy.deepcopy,
        lambda it: pickle.loads(pickle.dumps(it)),
    )
    for round_trip in round_trips:
        for member in members:
            twin = round_trip(member)
            assert twin is member
            assert hash(twin) == hash(member)
            assert table[twin] == member.value
            assert cls(member.value) is cls[member.name] is member
        other = round_trip(table)
        assert other == table
        assert all(other[member] == member.value for member in members)
        assert round_trip(frozenset(members)) == frozenset(members)


def test_members_of_two_enums_are_never_one_key() -> None:
    members = [member for cls in ENUMS for member in cls]
    assert len(set(members)) == len(members)
    assert all(isinstance(member.value, str) for member in members)


# --- Movement and incapacitation ---------------------------------------------


class Slowed(Effect):
    __slots__ = ("by_ft",)

    ID = "test.slowed"

    def __init__(self, owner: Creature, by_ft: int) -> None:
        super().__init__(owner)
        self.by_ft = by_ft

    @property
    def speed_change_ft(self) -> int:
        return -self.by_ft


@pytest.mark.parametrize(
    ("walked", "by_ft", "left"),
    [(0, 10, 20), (20, 10, 0), (20, 15, 0), (0, 30, 0), (20, 30, 0), (5, 0, 25)],
)
def test_movement_left_is_never_below_nothing(
    walked: int, by_ft: int, left: int
) -> None:
    """Of a Speed of 30 feet; and none at Speed 0, whatever was granted."""
    hero = creature("hero")
    ready(hero)
    economy = hero.economy
    economy.move(walked)
    slowed = Slowed(hero, by_ft)
    hero.effects.apply(slowed)
    assert economy.movement_ft == left
    assert economy.can_move(left)
    assert not economy.can_move(left + 5)
    economy.grant(ActionCost.ACTION)
    hero.effects.remove(slowed)
    assert economy.movement_ft == 30 - walked


class Calm(Effect):
    """Suppresses the effects of `ID` `over`."""

    __slots__ = ("over",)

    ID = "test.calm"

    def __init__(self, owner: Creature, over: str) -> None:
        super().__init__(owner)
        self.over = over

    def suppresses(self, other: AnyEffect) -> bool:
        return other.name == self.over


class Dazed(Effect):
    __slots__ = ()

    ID = "test.dazed"
    INCAPACITATES = True


def test_only_an_effect_that_does_something_incapacitates() -> None:
    hero = creature("hero")
    ready(hero)
    effects = hero.effects
    stunned, dazed, calm = Stunned(hero), Dazed(hero), Calm(hero, Dazed.ID)

    def incapacitated() -> bool:
        able = hero.economy.can_spend(ActionCost.ACTION)
        assert able is not hero.incapacitated
        return not able

    effects.apply(Slowed(hero, 5))
    assert not incapacitated()
    effects.apply(dazed)
    assert incapacitated()
    effects.apply(calm)
    assert not incapacitated()
    effects.apply(stunned)
    assert incapacitated()
    effects.remove(stunned)
    assert not incapacitated()
    effects.remove(calm)
    assert incapacitated()
    effects.remove(dazed)
    assert not incapacitated()
