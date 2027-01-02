"""The trial a feature's numbers are measured in: the feature's owner and an
ally against one foe, on dice that no die the feature adds can shift
(`docs/decisions.md` § w3l).

The owner acts first, then the ally, then the foe. The foe attacks each of the
two twice a turn, for the same dice once in Slashing and once in `foe_type`; the ally
attacks once a turn, with the foe's bonus and dice in Piercing, and has the foe's
Armor Class. Nobody walks or falls, and the ally and the foe stand up from Prone as
their turns start.
"""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from functools import cache
from types import MappingProxyType
from typing import Final, NamedTuple

from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.apl.apl import Apl, Entry
from dndsim.apl.dummy import arm_dummy
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.core.log import EventLog
from dndsim.core.rng import MersenneRng, mix
from dndsim.core.timeline import InitiativeKey
from dndsim.creatures.creature import Creature
from dndsim.creatures.dummy import (
    DummyAttack,
    DummySpec,
    MovementProfile,
    TargetDummy,
)
from dndsim.creatures.stats import Armour, StatBlock, Weapon
from dndsim.engine.encounter import Encounter
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import (
    AttackDeclaredContext,
    EffectContext,
    ForcedSaveContext,
    SavingThrowContext,
    TurnContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, DamageType
from weapon_fixtures import LEATHER_ARMOR, LONGSWORD

__all__ = [
    "ALLY",
    "ATTACK_OPEN",
    "EFFECT_GIVEN",
    "FOE",
    "FOE_DICE",
    "FOE_FLAT",
    "FOE_SAVES",
    "FOE_TO_HIT",
    "ORDER",
    "OURS",
    "OWNER",
    "ROUTINE_DC",
    "ROUTINE_SAVE",
    "SAVE_OPEN",
    "TURN_OPEN",
    "Inputs",
    "Keen",
    "Stage",
    "Trial",
    "set_stage",
]

OWNER: Final = "Owner"
ALLY: Final = "Ally"
FOE: Final = "Foe"
OURS: Final = (OWNER, ALLY)

ORDER: Final[Mapping[str, InitiativeKey]] = MappingProxyType(
    {
        name: InitiativeKey(count, 10, player_character=False, tiebreak=0.0)
        for name, count in ((OWNER, 20), (ALLY, 15), (FOE, 10))
    }
)
FOE_SAVES: Final[Mapping[Ability, int]] = MappingProxyType(
    dict(zip(Ability, (4, 1, 6, -4, -1, -6), strict=True))
)
"""The foe's bonus to each save; no two are alike, so a profile that names the
wrong ability predicts the wrong rate."""

FOE_TO_HIT: Final = 7
FOE_DICE: Final = Dice(2, 6)
FOE_FLAT: Final = 3
ROUTINE_DC: Final = 13
ROUTINE_SAVE: Final = Ability.WISDOM
"""The save the other side forces once a turn, in a trial of `target_save`."""

HP: Final = 10**6


@dataclass(frozen=True, slots=True)
class Trial:
    """How one feature is measured.

    `lineage` is the option of its species a feature asks for, in the XPHB's words.
    `raised` is the ability its feat increased, by the feat's name.
    `entries` are the APL rows that use it, by default one for each id it
    provides, and come before the attack every turn ends with. `beside` are
    features the owner has with it or without it, used the same way.
    `distance_ft` is how far the owner stands from the foe, which beyond 5 is
    out of its reach, and `foe_type` the damage of its second attack. `attacks`
    is how many attacks are rolled in all, over fights of `rounds` rounds.
    `lacks` says what the profile cannot say, by which comparison is off because
    of it: `dealt`, `taken` or `turns`. That one is then reported and not failed,
    and the others still are.
    """

    feature: type[Feature]
    tables: Tables = field(default_factory=dict)
    lineage: str = ""
    raised: Mapping[str, Ability] = field(default_factory=dict)
    level: int = 5
    abilities: Mapping[Ability, int] = field(default_factory=dict)
    weapon: Weapon = LONGSWORD
    armour: Armour = LEATHER_ARMOR
    entries: tuple[Entry, ...] | None = None
    beside: tuple[type[Feature], ...] = ()
    target_ac: int = 15
    distance_ft: int = 5
    foe_type: DamageType = DamageType.FIRE
    rounds: int = 10
    attacks: int = 200_000
    lacks: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        # Neither a proxy nor its like can be sent to a worker.
        object.__setattr__(self, "tables", dict(self.tables))
        object.__setattr__(self, "abilities", dict(self.abilities))
        object.__setattr__(self, "lacks", dict(self.lacks))
        object.__setattr__(self, "raised", dict(self.raised))
        if unknown := self.lacks.keys() - {"dealt", "taken", "turns"}:
            raise ValueError(f"`lacks` is by dealt, taken or turns, not {unknown}")


class Inputs(NamedTuple):
    """What an `EXPECTATION` may be a closed form of. The six abilities are
    the owner's modifiers; each of the foe's attacks deals `foe_dice` d6 +
    `foe_flat`, and `foe_saves` is its save bonus by ability name. `crit` is how
    often the owner's attack is a Critical Hit, if that d20 hits at all."""

    level: int
    proficiency: int
    strength: int
    dexterity: int
    constitution: int
    intelligence: int
    wisdom: int
    charisma: int
    target_ac: int
    own_ac: int
    rounds: int
    foe_to_hit: int
    foe_dice: int
    foe_flat: int
    foe_saves: Mapping[str, int]
    crit: float


# --- one fight ------------------------------------------------------------------


class _Dice:
    """Dice started over for each turn and each attack, each size of die its
    own stream, so that what a feature rolls moves none of the dice rolled
    without it."""

    def __init__(self, seed: int) -> None:
        self._seed = seed
        self._turn = 0
        self._attacks: Counter[tuple[str, str]] = Counter()
        self._streams: dict[int, MersenneRng] = {}
        self._now = seed

    def _stream(self, sides: int) -> MersenneRng:
        stream = self._streams.get(sides)
        if stream is None:
            stream = self._streams[sides] = MersenneRng(mix(self._now, sides))
        return stream

    def roll(self, sides: int) -> int:
        return self._stream(sides).roll(sides)

    def total(self, count: int, sides: int) -> int:
        return self._stream(sides).total(count, sides)

    def _start(self, *place: int) -> None:
        self._streams.clear()
        self._now = mix(self._seed, self._turn)
        for step in place:
            self._now = mix(self._now, step)

    def next_turn(self) -> None:
        self._turn += 1
        self._attacks.clear()
        self._start()

    def next_attack(self, attacker: str, defender: str) -> None:
        self._attacks[attacker, defender] += 1
        names = tuple(ORDER)
        pair = names.index(attacker) * len(names) + names.index(defender)
        self._start(1 + pair, self._attacks[attacker, defender])

    def forced_save(self) -> None:
        self._start(0)


class Keen(Feature):
    """Critical Hits on 11 to 20, to put `beside` a feature that waits for one:
    a tenth of the attacks show as many."""

    __slots__ = ()

    ID = "trial.keen"
    SOURCE_REF = ("trial", "Your attack rolls can score a Critical Hit on 11-20.")
    BUFF_PROFILE = Perturbation(crit_range=11)

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.crit_threshold = 11


TURN_OPEN: Final = "trial_turn_open"
"""`(TURN_OPEN, creature)`, once its start-of-turn saves are rolled."""

ATTACK_OPEN: Final = "trial_attack_open"
"""`(ATTACK_OPEN,)`, before anything answers an attack's declaration."""

EFFECT_GIVEN: Final = "trial_effect_given"
"""`(EFFECT_GIVEN, creature, effect)`, before it is applied or renewed."""

SAVE_OPEN: Final = "trial_save_open"
"""`(SAVE_OPEN, against)`, before a save is rolled: the id of what it is
against, or `None`."""


class _Marks(HookSource):
    """Writes the four records above and starts the dice over."""

    __slots__ = ("dice", "log")

    ID = "trial.marks"

    def __init__(self, owner: Creature, log: EventLog, dice: _Dice) -> None:
        super().__init__(owner)
        self.log = log
        self.dice = dice

    @hook("on_turn_start", phase=Phase.EARLY)
    def turn(self, ctx: TurnContext) -> R:
        self.log.write((TURN_OPEN, self.owner.name))
        self.dice.next_turn()
        return R.SKIPPED

    @hook("on_declare_attack", phase=Phase.EARLY)
    def attack(self, ctx: AttackDeclaredContext) -> R:
        self.log.write((ATTACK_OPEN,))
        self.dice.next_attack(self.owner.name, ctx.defender.name)
        return R.SKIPPED

    @hook("on_effect_applied", phase=Phase.EARLY)
    def effect(self, ctx: EffectContext) -> R:
        self.log.write((EFFECT_GIVEN, self.owner.name, ctx.effect.name))
        return R.SKIPPED

    @hook("on_saving_throw", phase=Phase.EARLY)
    def saves(self, ctx: SavingThrowContext) -> R:
        self.log.write((SAVE_OPEN, ctx.against.effect))
        return R.SKIPPED


class _RoutineMarks(_Marks):
    """Those of a creature whose routine may force a save."""

    __slots__ = ()

    @hook("on_forced_save", phase=Phase.EARLY)
    def save(self, ctx: ForcedSaveContext) -> R:
        self.dice.forced_save()
        return R.SKIPPED


def _entries(features: Iterable[type[Feature]]) -> tuple[Entry, ...]:
    return tuple(Entry(name) for f in features for name in sorted(f.provides()))


@cache
def _policy(features: tuple[type[Feature], ...], entries: tuple[Entry, ...]) -> Apl:
    provided = frozenset().union(*(f.provides() for f in features))
    params = {
        name: tuple(p for f in features if name in f.provides() for p in f.PARAMS)
        for name in provided
    }
    attack = Entry("attack", target="first of enemies", move="hold")
    return Apl((*entries, attack), actions=provided, params=params)


class Stage(NamedTuple):
    """The three creatures seated, and the owner's features in the order
    attached."""

    encounter: Encounter
    creatures: Mapping[str, Creature]
    features: tuple[Feature, ...]
    log: EventLog


def set_stage(
    trial: Trial, seed: int, *, attached: bool, saves: frozenset[str] = frozenset()
) -> Stage:
    """The fight ready to run. The creatures on the sides of `saves`, each named by
    `OWNER` or `FOE`, are made to
    save once a turn by one on the other."""
    rng = _Dice(seed)
    log = EventLog()
    world = World(log=log)
    owner = Creature(
        name=OWNER,
        stats=StatBlock(
            abilities={**dict.fromkeys(Ability, 10), **trial.abilities},
            max_hp=HP,
            level=trial.level,
            mastered_weapons=frozenset({trial.weapon.name}),
        ),
        position=Cell(-trial.distance_ft // 5, 0),
        weapon=trial.weapon,
        armour=trial.armour,
        ammunition=(
            {} if trial.weapon.ammunition is None else {trial.weapon.ammunition: HP}
        ),
        player_character=True,
    )

    def dummy(name: str, position: Cell, *attacks: DummyAttack) -> TargetDummy:
        forced = (OWNER if name == FOE else FOE) in saves
        if forced:
            attacks += (
                DummyAttack(
                    None, FOE_DICE, DamageType.FORCE, FOE_FLAT, 2, ROUTINE_SAVE
                ),
            )
        return TargetDummy(
            DummySpec(
                ac=trial.target_ac,
                hp=HP,
                saves=FOE_SAVES,
                save_dc=ROUTINE_DC if forced else None,
                damage_per_round=attacks,
                movement_profile=MovementProfile.static(),
            ),
            name=name,
            position=position,
        )

    ally = dummy(ALLY, Cell(1, 0), _attack(DamageType.PIERCING, 1))
    foe = dummy(
        FOE,
        Cell(0, 0),
        _attack(DamageType.SLASHING, 2),
        _attack(trial.foe_type, 2),
    )
    features = trial.beside
    entries = _entries(features)
    if attached:
        features = (*features, trial.feature)
        used = trial.entries
        if used is None:
            used = _entries((trial.feature,))
        # A bare entry answers a gate they share only when the trial's own do not.
        named = {entry.action for entry in used}
        shared = tuple(entry for entry in entries if entry.action in named)
        entries = tuple(entry for entry in entries if entry.action not in named)
        entries += used + shared
    encounter = Encounter(world, policy={}, rng=rng, max_rounds=trial.rounds)
    for one, side in ((owner, "ours"), (ally, "ours"), (foe, "theirs")):
        encounter.join(one, side, initiative=ORDER[one.name])
        marks = _Marks if one is owner else _RoutineMarks
        one.attach(marks(one, log, rng))
        # Room to heal in, and too much to lose.
        one.hp = HP * 9 // 10
    held = tuple(
        kind.for_owner(
            owner, tables=trial.tables, lineage=trial.lineage, raised=trial.raised
        )
        for kind in features
    )
    for feature in held:
        owner.attach(feature)
    policies = encounter.policy
    assert isinstance(policies, dict)
    policy = _policy(features, entries).bind(owner, world)
    owner.dispatcher.bind(gate=policy)
    policies[owner] = policy
    owner.attach(
        OpportunityAttacks(
            owner,
            world=world,
            rng=rng,
            trigger=policy.namespace.trigger,
            policy=policy,
        )
    )
    for one in (ally, foe):
        policies[one] = arm_dummy(one, world, rng=rng)
    return Stage(encounter, {c.name: c for c in (owner, ally, foe)}, held, log)


def _attack(damage_type: DamageType, targets: int) -> DummyAttack:
    return DummyAttack(FOE_TO_HIT, FOE_DICE, damage_type, FOE_FLAT, targets)
