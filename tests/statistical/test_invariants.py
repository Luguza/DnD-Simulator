"""What holds of every fight, whoever is in it: over seeded fights of the
authored features against dummies that attack, force saves, regenerate and move.
"""

from collections import Counter
from collections.abc import Iterator
from functools import cache
from pathlib import Path
from typing import Any, Final, NamedTuple

import pytest
import yaml

from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.api import SimConfig, run_sim, run_trace
from dndsim.apl.apl import Apl, Entry
from dndsim.apl.dummy import arm_dummy
from dndsim.builds.loader import Catalogue, parse_build
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.core.log import CreditedRecord, EventLog
from dndsim.core.rng import MersenneRng, mix
from dndsim.core.timeline import TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.dummy import (
    DummyAttack,
    DummySpec,
    MovementProfile,
    build_dummies,
)
from dndsim.creatures.effects import EFFECT_APPLIED, Effect
from dndsim.creatures.stats import Armour, StatBlock, Weapon
from dndsim.engine.attack import ATTACK
from dndsim.engine.damage import DAMAGE
from dndsim.engine.encounter import Encounter
from dndsim.engine.healing import HEAL
from dndsim.engine.turn import TURN_START
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.features.classes.rogue.uncanny_dodge import UncannyDodge
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, Condition, DamageType
from interaction_fixtures import TABLES
from origin_fixtures import (
    ALERT,
    BARBARIAN,
    BARBARIAN_TABLE,
    HUMAN,
    SAVAGE_ATTACKER,
    SOLDIER,
)
from weapon_fixtures import BREASTPLATE, GREATSWORD, HANDAXE, LEATHER_ARMOR, RAPIER

SEEDS: Final = 400
MASTER_SEED: Final = 31_337


class Hero(NamedTuple):
    """One combatant with authored features."""

    name: str
    ability: Ability
    weapon: Weapon
    armour: Armour
    features: tuple[type[Feature], ...]


BARBARIAN_HERO: Final = Hero(
    "Barbarian", Ability.STRENGTH, GREATSWORD, BREASTPLATE, (Rage,)
)
ROGUE_HERO: Final = Hero(
    "Rogue", Ability.DEXTERITY, RAPIER, LEATHER_ARMOR, (SneakAttack, UncannyDodge)
)
BOTH: Final = Hero(
    "Both",
    Ability.STRENGTH,
    RAPIER,
    LEATHER_ARMOR,
    (Rage, SneakAttack, UncannyDodge),
)
PARTIES: Final = (
    (BARBARIAN_HERO,),
    (ROGUE_HERO,),
    (BARBARIAN_HERO, ROGUE_HERO),
    (BOTH, ROGUE_HERO),
)
SLASH: Final = DummyAttack(6, Dice(2, 6), DamageType.SLASHING, 3, 2)
BURN: Final = DummyAttack(5, Dice(3, 6), DamageType.FIRE)
BLAST: Final = DummyAttack(
    None, Dice(4, 6), DamageType.COLD, targets=2, save=Ability.DEXTERITY
)
ENEMIES: Final = (
    DummySpec(hp=80, damage_per_round=(SLASH,)),
    DummySpec(hp=40, count=3, damage_per_round=(SLASH, BURN)),
    DummySpec(
        ac=13,
        hp=60,
        count=2,
        save_dc=14,
        damage_per_round=(BLAST, BURN),
        regeneration=5,
        resistances=frozenset({DamageType.SLASHING}),
        vulnerabilities=frozenset({DamageType.PIERCING}),
    ),
    DummySpec(
        hp=70,
        count=2,
        save_dc=12,
        damage_per_round=(BLAST,),
        movement_profile=MovementProfile.kites_at(20),
    ),
)
"""Some that fight in melee, some that heal, and some that walk away."""

SCENARIOS: Final = tuple(
    pytest.param(range(at, SEEDS, len(PARTIES) * len(ENEMIES)), id=f"scenario{at}")
    for at in range(len(PARTIES) * len(ENEMIES))
)
"""The seeds of each party against each of `ENEMIES`."""


class Fought(NamedTuple):
    """One fight that is over: its log, and each creature with what it held
    before."""

    log: EventLog
    world: World
    rounds: int
    before: dict[Creature, tuple[int, int, tuple[HookSource, ...]]]


def seat(hero: Hero, position: Cell) -> Creature:
    """The hero at level 7 with 45 hit points, its features attached."""
    creature = Creature(
        name=hero.name,
        stats=StatBlock(
            abilities=dict.fromkeys(Ability, 12) | {hero.ability: 18},
            max_hp=45,
            level=7,
        ),
        position=position,
        weapon=hero.weapon,
        armour=hero.armour,
        player_character=True,
    )
    for feature in hero.features:
        creature.attach(feature(creature, tables=TABLES))
    return creature


@cache
def policy(features: tuple[type[Feature], ...]) -> Apl:
    """Everything the features offer, then an attack."""
    ids = sorted(frozenset().union(*(feature.provides() for feature in features)))
    reaction = Entry("opportunity_attack")
    return Apl((*map(Entry, ids), Entry("attack"), reaction), actions=ids)


@cache
def fight(seed: int) -> Fought:
    """The fight of `seed`, which picks who is in it."""
    party = PARTIES[seed % len(PARTIES)]
    enemies = ENEMIES[seed // len(PARTIES) % len(ENEMIES)]
    rng = MersenneRng(mix(MASTER_SEED, seed))
    log = EventLog()
    world = World(log=log)
    encounter = Encounter(world, policy={}, rng=rng, max_rounds=12)
    for index, hero in enumerate(party):
        creature = seat(hero, Cell(-1, index))
        bound = policy(hero.features).bind(creature, world)
        encounter.join(creature, "ours", policy=bound)
        creature.dispatcher.bind(gate=bound)
        creature.attach(
            OpportunityAttacks(
                creature,
                world=world,
                rng=rng,
                trigger=bound.namespace.trigger,
                policy=bound,
            )
        )
    for dummy in build_dummies(enemies):
        encounter.join(dummy, "theirs")
        assert isinstance(encounter.policy, dict)
        encounter.policy[dummy] = arm_dummy(dummy, world, rng=rng)
    before = {
        one: (one.hp, len(one.effects), one.dispatcher.sources()) for one in world
    }
    return Fought(log, world, encounter.run().rounds, before)


def records(fought: Fought, *kinds: str) -> Iterator[Any]:
    """The log's records of `kinds`, in order."""
    return (record for record in fought.log if record[0] in kinds)


def off_turn(fought: Fought) -> Iterator[tuple[str, str]]:
    """Each Reaction the log shows, as whose it is and what: an attack made on
    another's turn, and a hit an Uncanny Dodge halved. `("", name)` is a turn
    of `name` starting."""
    active = ""
    for record in records(fought, TURN_START, ATTACK):
        assert isinstance(record, CreditedRecord)
        if record[0] == TURN_START:
            active = str(record[2])
            yield "", active
            continue
        attacker, defender = str(record[1]), str(record[2])
        if attacker != active:
            yield attacker, "opportunity attack"
        if UncannyDodge.ID in record.by:
            yield defender, UncannyDodge.ID


@pytest.mark.parametrize("seeds", SCENARIOS)
def test_damage_and_healing_are_never_negative(seeds: range) -> None:
    for seed in seeds:
        for record in records(fight(seed), ATTACK, DAMAGE, HEAL):
            assert record[-1] >= 0, (seed, record)


@pytest.mark.parametrize("seeds", SCENARIOS)
def test_hit_points_are_what_the_log_says_was_taken_and_healed(seeds: range) -> None:
    """A hit past 0 takes no more than there was."""
    for seed in seeds:
        fought = fight(seed)
        left = {one.name: hp for one, (hp, _, _) in fought.before.items()}
        for record in records(fought, ATTACK, DAMAGE, HEAL):
            name, amount = record[2], record[-1]
            if record[0] == HEAL:
                left[name] += amount
            else:
                left[name] = max(left[name] - amount, 0)
        assert left == {one.name: one.hp for one in fought.before}, seed


@pytest.mark.parametrize("seeds", SCENARIOS)
def test_nobody_takes_two_reactions_between_two_of_its_turns(seeds: range) -> None:
    for seed in seeds:
        taken: Counter[str] = Counter()
        for whose, what in off_turn(fight(seed)):
            if not whose:
                taken[what] = 0
                continue
            taken[whose] += 1
            assert taken[whose] == 1, (seed, whose, what)


def fallen(creature: Creature) -> list[Effect]:
    """What being down has left on `creature`, which no deadline ends:
    Unconscious while it is down, and Prone until it stands up."""
    left = {Condition.PRONE}
    if creature.is_down:
        left.add(Condition.UNCONSCIOUS)
    return [
        effect
        for effect in creature.effects
        if effect.expiry is None and effect.CONDITION in left
    ]


@pytest.mark.parametrize("seeds", SCENARIOS)
def test_nothing_outlives_the_fight_and_its_deadline(seeds: range) -> None:
    """What is attached afterwards is what was attached before."""
    for seed in seeds:
        fought = fight(seed)
        # No Duration here is over ten minutes.
        late = fought.rounds + 101
        for one in fought.world:
            end = TimeKey(late, one.initiative, TurnPhase.END)
            fought.world.clock.expire_after(end)
        for one, (_, effects, sources) in fought.before.items():
            down = fallen(one)
            assert len(one.effects) - len(down) == effects, (seed, one.name)
            attached = [s for s in one.dispatcher.sources() if s not in down]
            assert attached == list(sources), (seed, one.name)


def test_the_fights_put_the_invariants_to_the_test() -> None:
    """Both kinds of Reaction, a fall to 0, healing, a hit for nothing left and
    a Rage are all somewhere in them."""
    seen: Counter[str] = Counter()
    for seed in range(SEEDS):
        fought = fight(seed)
        seen.update(what for whose, what in off_turn(fought) if whose)
        seen.update(str(record[0]) for record in records(fought, HEAL, DAMAGE))
        seen.update(str(record[2]) for record in records(fought, EFFECT_APPLIED))
        seen["down"] += sum(one.hp == 0 for one in fought.before)
    for what in ("opportunity attack", UncannyDodge.ID, HEAL, DAMAGE, Raging.ID):
        assert seen[what] >= 20, (what, seen)
    assert seen["down"] >= 100


# --- through the API ----------------------------------------------------------------


BUILDS: Final = Path(__file__).parents[2] / "builds"
CATALOGUE: Final = Catalogue(
    classes={BARBARIAN.name: BARBARIAN},
    species={HUMAN.name: HUMAN},
    backgrounds={SOLDIER.name: SOLDIER},
    feats={f.name: f for f in (ALERT, SAVAGE_ATTACKER)},
    weapons={weapon.name: weapon for weapon in (GREATSWORD, HANDAXE)},
    armour={BREASTPLATE.name: BREASTPLATE},
    tables={("Barbarian", None): BARBARIAN_TABLE},
)


@pytest.mark.parametrize("enemies", ENEMIES[:3], ids=["one", "three", "healing"])
def test_a_run_deals_what_its_logs_add_up_to(enemies: DummySpec) -> None:
    """The raging build's damage in `run_sim()` is that of its hits on the
    enemies in each seed's trace, and never negative."""
    written = yaml.safe_load((BUILDS / "barbarian_l2.yaml").read_text())
    build = parse_build(yaml.safe_dump(written))
    config = SimConfig(
        builds=[build], catalogue=CATALOGUE, dummy=enemies, seeds=tuple(range(40))
    )
    for seed in run_sim(config).per_seed:
        dealt = [
            record[-1]
            for record in run_trace(config, seed.seed).records
            if record[0] in (ATTACK, DAMAGE) and record[1] == build.name
        ]
        assert all(isinstance(amount, int) and amount >= 0 for amount in dealt)
        assert seed.damage == sum(int(str(amount)) for amount in dealt)
