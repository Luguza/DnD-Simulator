"""`unreachable()`: what it reports can never fire, whatever the encounter
(ROADMAP `w3b`, § The W0 debt register #83).

The property tests generate conditions from a fixed seed, over constants kept
close to the values the facts take, so that contradictions and boundaries are
both common.
"""

from collections.abc import Sequence
from types import MappingProxyType, SimpleNamespace
from typing import Any, Final

import pytest

from dndsim.actions.attack import Attack
from dndsim.actions.base import Action
from dndsim.actions.dash import Dash
from dndsim.actions.dodge import Dodge
from dndsim.apl.apl import Apl, Entry
from dndsim.apl.reachability import unreachable
from dndsim.apl.schema import Kind, NamespaceSchema
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell, in_reach
from dndsim.core.rng import MersenneRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import StatBlock, Weapon
from dndsim.engine.world import World
from dndsim.rules.enums import Ability, DamageType
from weapon_fixtures import GREATSWORD

SCHEMA: Final = (
    NamespaceSchema()
    .extend("raging", Kind.BOOL, lambda creature: False)
    .extend("uses", Kind.NUMBER, lambda creature: 0)
)


def dead(*entries: Entry, actions: Sequence[str] = ()) -> list[int]:
    apl = Apl(entries, schema=SCHEMA, actions=actions)
    return [found.entry for found in unreachable(apl)]


def dead_conditions(*conditions: str) -> list[int]:
    """The entries reported when each condition is on an action of its own."""
    ids = [f"test.act{number}" for number in range(len(conditions))]
    rows = [Entry(a, if_=c) for a, c in zip(ids, conditions, strict=True)]
    return dead(*rows, actions=ids)


# --- a condition no state satisfies -------------------------------------------


@pytest.mark.parametrize(
    "condition",
    [
        "False",
        "not True",
        "self.hp < 0",
        "self.hp_pct > 1",
        "self.hp_pct < 0",
        "target.hp_pct >= 1.01",
        "enemies < 0",
        "enemies.within(30) < 0",
        "allies.down <= -1",
        "self.slots.highest > 9",
        "self.hp > 10 and self.hp < 5",
        "self.hp > 3 and self.hp < 4",
        "5 < self.hp < 3",
        "enemies and enemies.alive == 0",
        "enemies.alive >= 2 and enemies < 2",
        "enemies and not enemies",
        "self.raging and not self.raging",
        "enemies >= 1 and enemies == 0",
        "enemies.alive == 1.5",
        "self.hp_pct > 0.5 and not self.hp_pct > 0.25",
        "(self.hp > 5 or self.hp > 7) and self.hp <= 5",
        "enemies < 0 if self.raging else allies < 0",
        "enemies - 1 >= 0 and enemies == 0",
        "self.down and self.down == False",
    ],
)
def test_a_condition_no_state_satisfies_is_reported(condition: str) -> None:
    assert dead(Entry("attack", if_=condition)) == [1]


@pytest.mark.parametrize(
    "condition",
    [
        "True",
        "self.hp == 0",
        "self.hp_pct == 1",
        "self.hp_pct == 0",
        "self.hp_pct >= 1.0",
        "self.hp_pct < 1 and self.hp_pct > 0.999",
        "0 < self.hp_pct < 0.01",
        "self.slots.highest == 9",
        "self.slots.highest <= 0",
        "not enemies",
        "enemies == 0",
        "enemies != enemies.in_reach",
        "allies.down > allies",
        "enemies.within(10) > enemies.within(30)",
        "self.hp > 3 and self.hp < 5",
        "self.hp > 3.5 and self.hp < 4.5",
        "self.hp / 2 > 3 and self.hp / 2 < 4",
        "not (1 < self.hp < 3)",
        "self.hp > self.max_hp",
        # An unbound target reads 0 for every number, and is not down.
        "target.max_hp == 0",
        "target.ac == 0",
        "target.hp == 0 and not target.down",
        "target.hp_pct == 0 and target.max_hp == 0",
        "lowest_hp(enemies).hp == 0 and enemies == 0",
        "nearest(enemies).hp != nearest(allies).hp",
        "self.uses < 0",
        "self.uses == 0.5",
        "trigger.damage_estimate == 0 and trigger.crit",
        "trigger.origin == trigger.destination",
        "trigger.origin != trigger.destination",
        "(self.hp if self.raging else self.ac) == 0",
        "self.raging == self.down",
        "self.raging != self.down",
        "(enemies > 1) != (allies > 1)",
        "self.hp - target.hp < 0",
        "-self.hp >= 0",
        "self.hp * -1 == -3",
        "enemies * 0 == 0",
        "self.hp / -2 < -1",
        "(enemies if self.raging else allies)",
        "not (enemies if self.raging else allies)",
    ],
)
def test_a_condition_some_state_satisfies_is_not_reported(condition: str) -> None:
    assert dead(Entry("attack", if_=condition)) == []


def test_whole_numbers_past_a_floats_precision_are_told_apart() -> None:
    # With 1 hit point: 10**16 - 1 < 10**16, and 1 < 2.
    ten_to_16 = "1000000000000000 * 10"
    condition = f"{ten_to_16} - self.hp < {ten_to_16} and self.hp < 2"
    apl = Apl([Entry("attack", if_=condition)])
    ns: Any = SimpleNamespace(self=SimpleNamespace(hp=1))
    assert apl.compiled[0].condition(ns) is True
    assert unreachable(apl) == ()


# --- an earlier entry that takes the action first -----------------------------


def test_an_unconditional_entry_hides_the_same_action_below_it() -> None:
    apl = Apl([Entry("dodge"), Entry("attack"), Entry("dodge", if_="enemies >= 2")])
    (found,) = unreachable(apl)
    assert found.entry == 3
    assert "1" in found.reason


@pytest.mark.parametrize(
    ("earlier", "later"),
    [
        ("self.hp > 5", "self.hp > 5"),
        ("self.hp > 5", "self.hp > 10"),
        ("self.hp > 5", "self.hp >= 6"),
        ("enemies", "enemies.alive >= 1"),
        ("enemies >= 1 or self.raging", "self.raging"),
        ("not self.raging", "not self.raging and enemies"),
        ("self.hp_pct < 0.5", "self.hp_pct < 0.25"),
    ],
)
def test_a_condition_that_implies_an_earlier_one_is_reported(
    earlier: str, later: str
) -> None:
    assert dead(Entry("dodge", if_=earlier), Entry("dodge", if_=later)) == [2]


@pytest.mark.parametrize(
    ("earlier", "later"),
    [
        ("self.hp > 5", "self.hp >= 5"),
        ("self.hp > 5", None),
        ("self.hp_pct < 0.5", "self.hp_pct <= 0.5"),
        ("enemies", "enemies.in_reach"),
        ("enemies.within(30)", "enemies.within(10)"),
        ("self.raging", "enemies"),
        ("self.hp > 5 and enemies", "self.hp > 5"),
        ("self.uses > 1", "self.uses > 0.5"),
        ("not (2 <= self.hp <= 4)", "self.hp == 3"),
    ],
)
def test_a_condition_that_can_outlast_the_earlier_one_is_not_reported(
    earlier: str, later: str | None
) -> None:
    assert dead(Entry("dodge", if_=earlier), Entry("dodge", if_=later)) == []


NEAREST: Final = "nearest of enemies"
LOWEST: Final = "lowest_hp of enemies"


@pytest.mark.parametrize(
    ("earlier", "later"),
    [
        (Entry("dash"), Entry("dodge")),
        (Entry("attack", target=NEAREST), Entry("attack", target=LOWEST)),
        (Entry("attack", target=NEAREST), Entry("attack")),
        (
            Entry("attack", with_=(("weapon", "Greatsword"),)),
            Entry("attack", with_=(("weapon", "Longbow"),)),
        ),
        (Entry("attack", with_=(("weapon", "Greatsword"),)), Entry("attack")),
        (Entry("attack"), Entry("attack", with_=(("weapon", "Longbow"),))),
        (
            Entry("opportunity_attack"),
            Entry("opportunity_attack", with_=(("option", "shove_push"),)),
        ),
        # The later entry walks even when no attack is on offer.
        (Entry("attack"), Entry("attack", move="toward enemies until in_reach")),
        (
            Entry("attack", move="toward enemies until in_reach"),
            Entry("attack", move="away_from enemies to 30 ft"),
        ),
        # The earlier `if:` asks about another creature than the later one's.
        (
            Entry("attack", if_="target.hp < 5"),
            Entry("attack", if_="target.hp < 5", target=LOWEST),
        ),
        (
            Entry("attack", if_="target.hp < 5", target=NEAREST),
            Entry("attack", if_="target.hp < 5", target=LOWEST),
        ),
        (
            Entry("attack", if_="target.hp >= 0", target=NEAREST),
            Entry("attack", target=LOWEST),
        ),
    ],
    ids=[
        "action",
        "target",
        "a-target-then-none",
        "weapon",
        "a-weapon-then-none",
        "no-weapon-then-one",
        "option",
        "a-walk",
        "two-walks",
        "aim-of-none",
        "aim-of-another",
        "a-pick-with-no-offer",
    ],
)
def test_an_entry_that_does_something_else_is_not_hidden(
    earlier: Entry, later: Entry
) -> None:
    assert dead(earlier, later) == []


def test_the_same_question_of_the_same_target_is_hidden() -> None:
    first = Entry("attack", if_="target.hp < 5", target=LOWEST)
    second = Entry("attack", if_="target.hp < 3", target=LOWEST)
    assert dead(first, second) == [2]


def test_an_entry_with_no_target_hides_one_that_names_a_target() -> None:
    assert dead(Entry("attack"), Entry("attack", target=LOWEST)) == [2]


def test_a_held_position_hides_nothing_more_than_the_action() -> None:
    assert dead(Entry("attack"), Entry("attack", move="hold")) == [2]


def test_no_entries_and_every_command_alone_are_reachable() -> None:
    assert dead() == []
    assert dead(Entry("attack"), Entry("dash"), Entry("dodge")) == []


# --- against the compiled callables -------------------------------------------


def pick(rng: MersenneRng, options: Sequence[Any]) -> Any:
    return options[rng.roll(len(options)) - 1]


NUMBERS: Final = (
    "self.hp",
    "self.hp_pct",
    "self.slots.highest",
    "self.uses",
    "target.hp",
    "target.hp_pct",
    "target.max_hp",
    "enemies",
    "enemies.alive",
    "enemies.in_reach",
    "enemies.within(10)",
    "allies.down",
    "trigger.damage_estimate",
    "first(enemies).hp",
    "lowest_hp(allies).hp_pct",
)
CONSTANTS: Final = ("0", "1", "2", "3", "0.5", "1.0", "0.1", "-1", "2.5", "9", "10")
TRUTHS: Final = (
    "self.raging",
    "target.down",
    "trigger.crit",
    "enemies",
    "enemies.alive",
    "allies.down",
    "first(enemies).down",
    "True",
)
OPERATORS: Final = ("<", "<=", ">", ">=", "==", "!=")
DIVISORS: Final = ("2", "3", "-2", "0.1")


def number(rng: MersenneRng, depth: int) -> str:
    shape = rng.roll(10)
    if depth == 0 or shape <= 5:
        return str(pick(rng, NUMBERS if rng.roll(3) > 1 else CONSTANTS))
    if shape == 6:
        return f"(-{number(rng, depth - 1)})"
    if shape == 7:
        return f"({number(rng, depth - 1)} / {pick(rng, DIVISORS)})"
    if shape == 8:
        test = truth(rng, depth - 1)
        # The arms are of one kind, and a group plus 0 is a number.
        return f"(({number(rng, 0)} + 0) if {test} else ({number(rng, 0)} + 0))"
    operator = pick(rng, ("+", "-", "*"))
    return f"({number(rng, depth - 1)} {operator} {number(rng, depth - 1)})"


def truth(rng: MersenneRng, depth: int) -> str:
    shape = rng.roll(10)
    if depth == 0 or shape <= 4:
        if rng.roll(4) == 1:
            return str(pick(rng, TRUTHS))
        left, right = number(rng, 1), pick(rng, CONSTANTS)
        if rng.roll(4) == 1:
            right = number(rng, 1)
        if rng.roll(4) == 1:
            left = f"{pick(rng, CONSTANTS)} {pick(rng, OPERATORS)} {left}"
        return f"({left} {pick(rng, OPERATORS)} {right})"
    if shape == 5:
        return f"(not {truth(rng, depth - 1)})"
    if shape == 6:
        test = truth(rng, depth - 1)
        return f"({truth_value(rng)} if {test} else {truth_value(rng)})"
    if shape == 7:
        equal = pick(rng, ("==", "!="))
        return f"({truth_value(rng)} {equal} {truth_value(rng)})"
    joined = pick(rng, (" and ", " and ", " or "))
    return f"({joined.join(truth(rng, depth - 1) for _ in range(1 + rng.roll(2)))})"


def truth_value(rng: MersenneRng) -> str:
    """A condition that is a bool, never a group."""
    if rng.roll(2) == 1:
        return str(pick(rng, ("self.raging", "trigger.crit", "target.down")))
    return f"({number(rng, 0)} {pick(rng, OPERATORS)} {pick(rng, CONSTANTS)})"


def fake_creature(rng: MersenneRng) -> SimpleNamespace:
    max_hp = rng.roll(10)
    hp = pick(rng, (0, 1, max_hp, rng.roll(max_hp)))
    return SimpleNamespace(hp=hp, max_hp=max_hp, is_down=hp == 0, down=hp == 0)


def fake_side(rng: MersenneRng) -> SimpleNamespace:
    alive = tuple(fake_creature(rng) for _ in range(rng.roll(4) - 1))
    near = alive[: rng.roll(len(alive) + 1) - 1]
    return SimpleNamespace(
        alive=alive,
        in_reach=near,
        within=lambda feet: near,
        down=tuple(fake_creature(rng) for _ in range(rng.roll(3) - 1)),
    )


def fake_facts(rng: MersenneRng) -> SimpleNamespace:
    """A namespace no encounter made, its values among those one can."""
    own, target = fake_creature(rng), fake_creature(rng)
    if rng.roll(3) == 1:
        target = SimpleNamespace(hp=0, max_hp=0, down=False)
    return SimpleNamespace(
        self=SimpleNamespace(
            hp=own.hp,
            hp_pct=own.hp / own.max_hp,
            raging=rng.roll(2) == 1,
            uses=pick(rng, (0, 1, 2, -1, 0.5)),
            slots=SimpleNamespace(highest=pick(rng, (0, 1, 2, 3, 9))),
        ),
        target=SimpleNamespace(
            hp=target.hp,
            max_hp=target.max_hp,
            hp_pct=target.hp / target.max_hp if target.max_hp else 0.0,
            down=target.down,
        ),
        trigger=SimpleNamespace(
            crit=rng.roll(2) == 1, damage_estimate=pick(rng, (0, 1, 2, 3, 10, 11))
        ),
        enemies=fake_side(rng),
        allies=fake_side(rng),
    )


@pytest.mark.parametrize("seed", range(4))
def test_a_condition_that_came_out_true_is_never_reported(seed: int) -> None:
    rng = MersenneRng(seed)
    facts: list[Any] = [fake_facts(rng) for _ in range(150)]
    reported = 0
    for _ in range(400):
        written = truth(rng, 2)
        apl = Apl([Entry("dodge", if_=written)], schema=SCHEMA)
        if unreachable(apl):
            reported += 1
            condition = apl.compiled[0].condition
            assert not any(condition(ns) for ns in facts), written
    assert reported >= 10


@pytest.mark.parametrize("seed", range(4))
def test_an_entry_the_earlier_one_once_let_through_is_never_reported(
    seed: int,
) -> None:
    rng = MersenneRng(100 + seed)
    facts: list[Any] = [fake_facts(rng) for _ in range(150)]
    reported = 0
    for _ in range(400):
        later = truth(rng, 1)
        # Half the earlier conditions are weaker forms of the later one.
        earlier = truth(rng, 1)
        if rng.roll(2) == 1:
            earlier = f"{later} or {earlier}"
        apl = Apl(
            [Entry("dodge", if_=earlier), Entry("dodge", if_=later)], schema=SCHEMA
        )
        if 2 in [found.entry for found in unreachable(apl)]:
            reported += 1
            first, second = (entry.condition for entry in apl.compiled)
            let_through = [ns for ns in facts if second(ns) and not first(ns)]
            assert not let_through, (earlier, later)
    assert reported >= 50


# --- against the policy itself ------------------------------------------------

SPEAR: Final = Weapon(
    name="Spear", damage=Dice(1, 6), damage_type=DamageType.PIERCING, reach_ft=5
)
SELECTORS: Final = (
    None,
    None,
    "nearest of enemies",
    "lowest_hp of enemies",
    "enemies.in_reach",
    "first of allies",
)
MOVES: Final = (
    "hold",
    "hold",
    "hold",
    "toward nearest of enemies until in_reach",
    "away_from nearest of enemies to 10 ft",
)
IFS: Final = (
    None,
    "target.hp < 3",
    "target.hp >= 3",
    "target.hp > 0",
    "not target.down",
    "target.hp_pct == 1",
    "enemies.in_reach",
    "enemies.alive >= 1",
    "enemies.in_reach == 0",
    "self.hp_pct < 0.5",
    "self.hp_pct < 0.25",
    "self.hp < 0",
    "lowest_hp(enemies).hp < 3",
)


def standing(rng: MersenneRng, name: str, weapon: Weapon | None = None) -> Creature:
    creature = Creature(
        name=name,
        stats=StatBlock(
            abilities=MappingProxyType(dict.fromkeys(Ability, 10)), max_hp=4
        ),
        position=Cell(rng.roll(5) - 1, rng.roll(5) - 1),
        weapon=weapon,
    )
    creature.hp = rng.roll(4)
    return creature


def random_entry(rng: MersenneRng) -> Entry:
    action = pick(rng, ("attack", "attack", "attack", "dodge", "dash"))
    named = action == "attack" and rng.roll(3) == 1
    return Entry(
        action,
        if_=pick(rng, IFS),
        target=pick(rng, SELECTORS) if action == "attack" else None,
        move=pick(rng, MOVES),
        with_=(("weapon", pick(rng, ("Greatsword", "Spear"))),) if named else (),
    )


def fired(entries: Sequence[Entry], actor: Creature, world: World) -> int | None:
    """The entry the policy acts on: the last of the shortest list that acts."""
    offers: list[Action[Any]] = [
        Attack(actor, foe, weapon=weapon)
        for weapon in (GREATSWORD, SPEAR)
        for foe in world
        if foe is not actor and in_reach(actor.position, foe.position, 5)
    ]
    offers += [Dodge(actor)] if actor.hp > 1 else [Dash(actor)]
    for length in range(1, len(entries) + 1):
        apl = Apl(entries[:length]).bind(actor, world)
        if apl.choose(actor, offers) is not None:
            return length
    return None


def test_an_entry_the_policy_acted_on_is_never_reported() -> None:
    rng = MersenneRng(7)
    reported, acted = 0, 0
    for _ in range(200):
        entries = [random_entry(rng) for _ in range(4)]
        found = {each.entry for each in unreachable(Apl(entries))}
        reported += len(found)
        for _ in range(4):
            actor = standing(rng, "actor", GREATSWORD)
            world = World()
            world.seat(actor, "party")
            world.seat(standing(rng, "ally"), "party")
            for name in ("one", "two"):
                world.seat(standing(rng, name), "monsters")
            entry = fired(entries, actor, world)
            acted += entry is not None
            assert entry not in found, (entry, entries)
    assert reported >= 25
    assert acted >= 200
