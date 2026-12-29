"""Whether a feature does what it declares: `measure()` fights a `Trial` with the
feature and without it, and holds the difference against its `EXPECTATION` and
against what its `BUFF_PROFILE` and `DEBUFF_PROFILE` predict
(`docs/decisions.md` § w3l)."""

import math
import multiprocessing
import os
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import cache, partial
from itertools import chain
from statistics import fmean
from types import MappingProxyType
from typing import Final, NamedTuple

from closed_form import UNMEASURED, Line, Worth, p_fail, worth
from fight import Fight, Slot, Span, Turn
from intervals import student_t, wilson
from trial import (
    ALLY,
    FOE,
    FOE_DICE,
    FOE_FLAT,
    FOE_SAVES,
    FOE_TO_HIT,
    ORDER,
    OURS,
    OWNER,
    ROUTINE_DC,
    ROUTINE_SAVE,
    Inputs,
    Stage,
    Trial,
    set_stage,
)

from dndsim.core.dice import Dice
from dndsim.core.rng import mix
from dndsim.core.timeline import TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.saves import save_bonus
from dndsim.features.base import Feature
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import Ability, DamageType, SaveRepeat, WeaponProperty

__all__ = ["MEANS", "PRECISION", "RATES", "TOLERANCE", "Report", "measure"]

MEANS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "dealt": "damage a round to the foe, by the owner and the ally, that "
        "the feature adds",
        "taken": "damage a round to the owner and the ally that the feature adds; "
        "negative for what it keeps off them",
        "healed": "hit points a round the owner and the ally regain because of it",
    }
)
"""What an `EXPECTATION` may name of the difference a feature makes."""

RATES: Final[Mapping[str, tuple[str, str]]] = MappingProxyType(
    {
        "hit": ("hits", "attacks"),
        "crit": ("crits", "attacks"),
        "foe_hit": ("foe_hits", "foe_attacks"),
        "foe_save_failed": ("failed", "saves"),
    }
)
"""What it may name of a fight with the feature: how many of the owner's attacks
hit or are Critical Hits, of the foe's on the owner hit, and of the foe's saves
against the feature fail."""

TOLERANCE: Final = 0.10
"""How far off its own implementation a profile may be."""

PRECISION: Final = 0.05
"""The half-width, as a share of what is predicted, past which an interval
decides nothing."""

_MASTER_SEED: Final = 20_261_229


class Report(NamedTuple):
    """What `measure()` found wrong, and what it could not measure."""

    faults: tuple[str, ...] = ()
    unmeasured: tuple[str, ...] = ()


class _Row(NamedTuple):
    """One seed's pair of fights. `means` is the difference in each of `MEANS`
    a round; `off` and `predicted` are, by what is compared, how far the
    measurement is from the prediction and the prediction itself; `baseline` is
    how far the fight without the feature is from the closed form."""

    means: dict[str, float]
    counts: Counter[str]
    off: Mapping[str, float]
    predicted: Mapping[str, float]
    baseline: float
    faults: frozenset[str]


# --- one pair of fights -----------------------------------------------------------


class _Claim:
    """One profile, its numbers read, and the creatures it says it covers."""

    def __init__(self, name: str, profile: Perturbation) -> None:
        self.name = name
        self.profile = profile
        self.keys = frozenset(profile.keys())
        root = profile.targets.split(".", 1)[0]
        ours = OWNER if root == "self" else ALLY
        self.covers = FOE if name == "DEBUFF_PROFILE" else ours
        self.lasts = profile.duration is not None
        # One handed to every hit it answers, not to an attack that may miss.
        self.per_hit = not self.lasts and self.keys <= {
            "damage_per_hit",
            "damage_taken",
        }

    def stands_for(self, fight: Fight) -> str | None:
        """The creature whose effects show this is in play: the one covered,
        or the owner of an aura that is an effect on nobody else."""
        held = {span.creature for span in fight.spans if span.held}
        if self.profile.save is None and self.covers not in held:
            return OWNER if OWNER in held else None
        return self.covers


def _claims(feature: Feature) -> list[_Claim]:
    return [
        _Claim(name, profile.of(feature))
        for name, profile in (
            ("BUFF_PROFILE", feature.BUFF_PROFILE),
            ("DEBUFF_PROFILE", feature.DEBUFF_PROFILE),
        )
        if profile is not None
    ]


class _Compared:
    """A fight with the feature beside the same fight without it."""

    def __init__(self, trial: Trial, seed: int) -> None:
        saves = _saves_forced_on(trial.feature)
        calm = set_stage(trial, seed, attached=False, saves=saves)
        stage = set_stage(trial, seed, attached=True, saves=saves)
        self.trial = trial
        self.stage = stage
        self.lines = _lines(trial, calm, saves)
        *beside, feature = stage.features
        self.claims = _claims(feature)
        self.beside = [claim for each in beside for claim in _claims(each)]
        # `ORDER` is a constant, so nothing here waits for the fight.
        calm.encounter.run()
        stage.encounter.run()
        routine = saves is not None
        self.calm = Fight(calm.log, trial.feature.ID, frozenset(), routine=routine)
        known = frozenset(self.calm.effects)
        self.fight = Fight(stage.log, trial.feature.ID, known, routine=routine)

    def row(self) -> _Row:
        rounds = self.trial.rounds
        off = dict.fromkeys((_DEALT, _TAKEN, _TURNS), 0.0)
        predicted = dict.fromkeys(off, 0.0)
        for side, measured, expected in self._differences():
            off[side] += measured - expected
            predicted[side] += expected
        for claim in self.claims:
            for held, expected in self._holds(claim):
                off[_TURNS] += held - expected
                predicted[_TURNS] += expected
        return _Row(
            {
                name: (self.fight.sums[name] - self.calm.sums[name]) / rounds
                for name in MEANS
            },
            self._counts(),
            off,
            predicted,
            sum(self._baseline()),
            frozenset(self._wrong_saves()),
        )

    def _counts(self) -> Counter[str]:
        counts = Counter(self.fight.sums)
        for name, _, _, failed in self.fight.saves:
            if name == FOE:
                counts["saves"] += 1
                counts["failed"] += failed
        return counts

    def _worth(self, line: Line, claims: Sequence[_Claim] = ()) -> Worth:
        """`line` with the features `beside` this one and `claims` in play."""
        claims = (*self.beside, *claims)
        return _worth(
            line,
            tuple(c.profile for c in claims if c.covers == line.attacker),
            tuple(c.profile for c in claims if c.covers == line.defender),
        )

    def _baseline(self) -> Iterator[float]:
        """How far each turn without the feature is from the closed form."""
        for turn in self.calm.turns:
            yield sum(s.damage for slots in turn.slots.values() for s in slots) - sum(
                self._worth(line).damage
                for pair, lines in self.lines.items()
                if pair[0] == turn.creature
                for line in lines
            )

    def _differences(self) -> Iterator[tuple[str, float, float]]:
        """The side, the measured difference and the predicted one, of each
        attack rolled with the feature in play, one it kept from being made
        included."""
        for turn, calm in zip(self.fight.turns, self.calm.turns, strict=True):
            pairs = dict.fromkeys((*self.lines, *turn.slots, *calm.slots))
            opened = [c for c in self.claims if self._in_play(c, turn.held)]
            for pair in pairs:
                own = pair[0] == turn.creature
                lines = self.lines.get(pair, []) if own else []
                allowed = _allowed(pair[0], len(lines), [*self.beside, *opened])
                slots, before = turn.slots.get(pair, []), calm.slots.get(pair, [])
                for index in range(max(len(slots), len(before), allowed)):
                    slot = slots[index] if index < len(slots) else None
                    claims = self._claims_at(turn, slot)
                    if claims is None:
                        continue
                    was = before[index].damage if index < len(before) else 0
                    measured = (0 if slot is None else slot.damage) - was
                    expected = 0.0
                    if lines:
                        line = lines[index if index < len(lines) else 0]
                        if index < allowed:
                            expected += self._value(line, claims, claims)
                        if index < len(lines):
                            expected -= self._value(line, (), claims)
                    yield _TAKEN if pair[1] in OURS else _DEALT, measured, expected

    def _value(
        self, line: Line, claims: Sequence[_Claim], asked: Sequence[_Claim]
    ) -> float:
        """What `line` is worth with `claims`: a hit, when all of `asked` are
        about hits alone, and otherwise an attack."""
        value = self._worth(line, claims)
        if asked and all(claim.per_hit for claim in asked):
            return value.per_hit
        return value.damage

    def _claims_at(self, turn: Turn, slot: Slot | None) -> list[_Claim] | None:
        """The claims in play as `slot` was rolled, or on `turn` for one never
        made; `None` when nothing of the feature's was."""
        held = turn.held if slot is None else slot.held
        credited = slot is not None and slot.credited
        claims = [c for c in self.claims if self._in_play(c, held, credited=credited)]
        lasting = any(claim.lasts for claim in self.claims)
        return claims if claims or (held and lasting) else None

    def _in_play(
        self, claim: _Claim, held: frozenset[str], *, credited: bool = False
    ) -> bool:
        if claim.lasts:
            return claim.stands_for(self.fight) in held
        return credited or "extra_attacks" in claim.keys

    def _wrong_saves(self) -> Iterator[str]:
        for claim in self.claims:
            save = claim.profile.save
            if save is not None and not callable(save):
                asked = (save.ability, save.dc)
            else:
                asked = None
            for name, ability, dc, _ in self.fight.saves:
                if name == claim.covers and (ability, dc) != asked:
                    declared = (
                        "no save"
                        if asked is None
                        else f"a {asked[0].name} save at DC {asked[1]}"
                    )
                    yield (
                        f"{claim.name} declares {declared}, and a {ability.name} "
                        f"save at DC {dc} was rolled"
                    )

    # -- how long a use lasts

    def _holds(self, claim: _Claim) -> Iterator[tuple[float, float]]:
        """For each use of a claim that lasts, the turns its creature was held
        for and those the profile predicts."""
        if not claim.lasts:
            return
        on = claim.stands_for(self.fight)
        for span in self.fight.spans:
            if span.creature == on and span.turn >= 0:
                yield span.turns, self._expected_turns(claim, span)

    def _expected_turns(self, claim: _Claim, span: Span) -> float:
        profile, turns = claim.profile, self.fight.turns
        used = turns[span.turn]
        duration = profile.duration
        assert duration is not None and not callable(duration)
        now = TimeKey(used.round, ORDER[used.creature], TurnPhase.START)
        end = duration.resolve(now).end
        fails = self._p_fail(claim)
        # The chance that it is still up.
        up = fails * self._undamaged(claim, used.creature, span.rest)
        if used.creature == span.creature and profile.repeat is SaveRepeat.TURN_END:
            up *= fails
        expected = 0.0
        for turn in turns[span.turn + 1 :]:
            if TimeKey(turn.round, ORDER[turn.creature], TurnPhase.START) >= end:
                break
            if turn.creature != span.creature:
                made = len(self.lines.get((turn.creature, span.creature), ()))
                up *= self._undamaged(claim, turn.creature, made)
                continue
            if profile.repeat is SaveRepeat.TURN_START:
                up *= fails
            expected += up
            if profile.repeat is SaveRepeat.TURN_END:
                up *= fails
        return expected

    def _p_fail(self, claim: _Claim) -> float:
        save = claim.profile.save
        if save is None:
            return 1.0
        assert not callable(save)
        if save.dc is None:
            raise ValueError(
                f"{claim.name}.save is against a spell save DC, and nobody in a "
                "trial casts; give the DC, as `save_dc()` works it out"
            )
        creature = self.stage.creatures[claim.covers]
        return p_fail(save_bonus(creature, save.ability), save.dc)

    def _undamaged(self, claim: _Claim, attacker: str, attacks: int) -> float:
        """The chance that `attacks` by `attacker` leave the effect up."""
        lines = self.lines.get((attacker, claim.covers))
        if not claim.profile.ends_on_damage or not lines:
            return 1.0
        return math.prod(
            1 - self._worth(lines[min(i, len(lines) - 1)], [claim]).hit
            for i in range(attacks)
        )


_DEALT: Final = "the damage our side deals"
_TAKEN: Final = "the damage our side takes"
_TURNS: Final = "the turns a use lasts"


@cache
def _worth(
    line: Line, attacker: tuple[Perturbation, ...], defender: tuple[Perturbation, ...]
) -> Worth:
    return worth(line, attacker, defender, foes=line.attacker == FOE)


def _allowed(attacker: str, attacks: int, claims: Sequence[_Claim]) -> int:
    """How many attacks the claims leave `attacker`, who has `attacks`."""
    for claim in claims:
        if claim.covers == attacker and attacks:
            if claim.profile.action_denied:
                return 0
            extra = claim.profile.extra_attacks
            attacks += extra if isinstance(extra, int) else 0
    return attacks


def _saves_forced_on(feature: type[Feature]) -> str | None:
    """Whose side has to save each turn for `target_save` to show, if any."""
    for profile, side in ((feature.BUFF_PROFILE, OWNER), (feature.DEBUFF_PROFILE, FOE)):
        if profile is not None and profile.target_save is not None:
            return side
    return None


def _lines(
    trial: Trial, stage: Stage, saves: str | None
) -> dict[tuple[str, str], list[Line]]:
    """Every attack each creature makes on a turn of its own, by attacker and
    defender, in order."""
    creatures = stage.creatures
    owner, weapon = creatures[OWNER], trial.weapon
    if weapon.ranged:
        modifier = owner.modifier(Ability.DEXTERITY)
    else:
        modifier = owner.modifier(Ability.STRENGTH)
        if weapon.has(WeaponProperty.FINESSE):
            modifier = max(modifier, owner.modifier(Ability.DEXTERITY))
    dice = weapon.damage if isinstance(weapon.damage, Dice) else None
    flat = modifier + (0 if isinstance(weapon.damage, Dice) else weapon.damage)
    main = Line(
        OWNER,
        FOE,
        modifier + owner.proficiency_bonus,
        trial.target_ac,
        dice,
        flat,
        weapon.damage_type,
    )

    def routine(attacker: str, defender: str, kind: DamageType) -> Line:
        ac = creatures[defender].armour_class
        return Line(attacker, defender, FOE_TO_HIT, ac, FOE_DICE, FOE_FLAT, kind)

    lines = {
        (OWNER, FOE): [main] * owner.economy.attacks_per_action,
        (ALLY, FOE): [routine(ALLY, FOE, DamageType.PIERCING)],
        **{
            (FOE, each): [
                routine(FOE, each, DamageType.SLASHING),
                routine(FOE, each, DamageType.FIRE),
            ]
            for each in (OURS if trial.distance_ft <= 5 else (ALLY,))
        },
    }
    if saves is not None:
        for saver in (FOE,) if saves == FOE else OURS:
            by = ALLY if saver == FOE else FOE
            lines.setdefault((by, saver), []).append(
                Line(
                    by,
                    saver,
                    0,
                    ROUTINE_DC,
                    FOE_DICE,
                    FOE_FLAT,
                    DamageType.FORCE,
                    save_bonus=save_bonus(creatures[saver], ROUTINE_SAVE),
                )
            )
    return lines


# --- many of them -----------------------------------------------------------------


def _rows(trial: Trial, seeds: Sequence[int]) -> list[_Row]:
    return [_Compared(trial, seed).row() for seed in seeds]


@cache
def _pool() -> ProcessPoolExecutor:
    return ProcessPoolExecutor(mp_context=multiprocessing.get_context("spawn"))


def _fought(trial: Trial) -> list[_Row]:
    """`trial.attacks` attacks, half of them without the feature, the same
    however many processes share them."""
    lines = _lines(trial, set_stage(trial, 0, attached=False), None)
    a_fight = 2 * trial.rounds * sum(map(len, lines.values()))
    # Student's t needs some fights whatever they hold.
    fights = max(math.ceil(trial.attacks / a_fight), 40)
    seeds = [mix(_MASTER_SEED, index) for index in range(fights)]
    size = math.ceil(fights / (4 * (os.cpu_count() or 1)))
    chunks = [seeds[at : at + size] for at in range(0, fights, size)]
    done = _pool().map(partial(_rows, trial), chunks)
    return [row for rows in done for row in rows]


def _inputs(trial: Trial) -> Inputs:
    owner: Creature = set_stage(trial, 0, attached=False).creatures[OWNER]
    return Inputs(
        level=trial.level,
        proficiency=owner.proficiency_bonus,
        **{ability.name.lower(): owner.modifier(ability) for ability in Ability},
        target_ac=trial.target_ac,
        own_ac=owner.armour_class,
        rounds=trial.rounds,
        foe_to_hit=FOE_TO_HIT,
        foe_dice=FOE_DICE.count,
        foe_flat=FOE_FLAT,
        foe_saves={ability.name.lower(): n for ability, n in FOE_SAVES.items()},
    )


def measure(trial: Trial) -> Report:
    """Fight `trial` and compare. Every number declared is held to its interval,
    and a profile to `TOLERANCE` of what it predicts."""
    rows = _fought(trial)
    faults = list(_expectation_faults(trial, rows))
    unmeasured: list[str] = []
    profiles = [
        profile
        for profile in (trial.feature.BUFF_PROFILE, trial.feature.DEBUFF_PROFILE)
        if profile is not None
    ]
    if profiles:
        keys = {*chain.from_iterable(profile.keys() for profile in profiles)}
        unmeasured += [
            f"{key}: {why}" for key, why in UNMEASURED.items() if key in keys
        ]
        if any(key not in UNMEASURED for key in keys):
            found = list(_profile_faults(rows))
            if trial.lacks is None:
                faults += found
            elif found:
                unmeasured += [f"{trial.lacks} ({fault})" for fault in found]
            else:
                faults.append(
                    f"the trial says the profile lacks {trial.lacks!r}, and it is "
                    "within the tolerance; take `lacks` out"
                )
    return Report(tuple(faults), tuple(unmeasured))


def _expectation_faults(trial: Trial, rows: Sequence[_Row]) -> Iterator[str]:
    declared = trial.feature.EXPECTATION
    if declared is None or isinstance(declared, str):
        return
    inputs = _inputs(trial)
    counts = sum((row.counts for row in rows), Counter[str]())
    for name, value in declared.items():
        expected = value(inputs) if callable(value) else value
        if name in MEANS:
            found = student_t([row.means[name] for row in rows])
        elif name in RATES:
            part, whole = (counts[key] for key in RATES[name])
            if not whole:
                yield f"{name!r} was never rolled for"
                continue
            found = wilson(part, whole)
        else:
            yield f"{name!r} is no measure; they are {[*MEANS, *RATES]}"
            continue
        if not expected:
            yield f"{name!r} is expected to be 0, which declares nothing"
        elif not found.holds(expected):
            yield (
                f"{name!r} is expected to be {expected:.4f}, and measures "
                f"{found.value:.4f} ({found.low:.4f} to {found.high:.4f})"
            )
        elif found.half_width > PRECISION * abs(expected):
            yield _too_few(repr(name), found.half_width, expected)


def _profile_faults(rows: Sequence[_Row]) -> Iterator[str]:
    base = student_t([row.baseline for row in rows])
    if not base.holds(0):
        yield (
            "without the feature the trial's attacks are not the closed form's, "
            f"by {base.value:.3f} damage a fight: something `beside` it changes "
            "them and declares no profile, or the weapon is fired from within 5 "
            "feet"
        )
        return
    yield from sorted({fault for row in rows for fault in row.faults})
    if not any(any(row.predicted.values()) for row in rows):
        yield "the feature was never in play as its profile says it would be"
        return
    for what in (_DEALT, _TAKEN, _TURNS):
        predicted = fmean(row.predicted[what] for row in rows)
        off = student_t([row.off[what] for row in rows])
        if abs(predicted) < 1e-9:
            if not off.holds(0):
                yield (
                    f"{what} changes by {off.value:.3f} a fight, and the profile "
                    "predicts no change"
                )
        elif off.half_width > PRECISION * abs(predicted):
            yield _too_few(what, off.half_width, predicted)
        elif abs(off.value) > TOLERANCE * abs(predicted):
            yield (
                f"{what}: the profile predicts {predicted:.3f} a fight, and it "
                f"measures {predicted + off.value:.3f}, "
                f"{abs(off.value / predicted):.0%} off"
            )


def _too_few(what: str, half_width: float, expected: float) -> str:
    return (
        f"{what} is known only to {half_width / abs(expected):.0%} of "
        f"{expected:.4f}, too wide to decide; give the trial more `attacks`"
    )
