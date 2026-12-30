"""Whether a feature does what it declares: `measure()` fights a `Trial` with the
feature and without it, and holds the difference against its `EXPECTATION` and
against what its `BUFF_PROFILE` and `DEBUFF_PROFILE` predict
(`docs/decisions.md` § w3l)."""

import math
import multiprocessing
import os
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping, Sequence
from collections.abc import Set as AbstractSet
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import cache, partial
from itertools import chain
from statistics import fmean
from types import MappingProxyType
from typing import Final, NamedTuple, TypeAlias

from closed_form import UNMEASURED, Line, Worth, given, p_fail, worth
from fight import Fight, Slot, Span, Turn
from intervals import Interval, student_t, wilson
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

_NOTHING: Final = 1e-9
"""A prediction no larger is rounding."""

_MASTER_SEED: Final = 20_261_229


class Report(NamedTuple):
    """What `measure()` found wrong, and what it could not measure."""

    faults: tuple[str, ...] = ()
    unmeasured: tuple[str, ...] = ()


_Which: TypeAlias = tuple[str, str, int]
"""An attack by attacker, defender, and which of the turn's it is."""

_What: TypeAlias = str | _Which
"""What is compared: a side's damage, a use's turns, or one attack's damage."""


_Lasted: TypeAlias = tuple[Mapping[_What, float], Mapping[_What, float]]


class _Row(NamedTuple):
    """One seed's pair of fights. `means` is the difference in each of `MEANS`
    a round; `off` and `predicted` are, by what is compared, how far the
    measurement is from the prediction and the prediction itself; `baseline` is
    how far the fight without the feature is from the closed form; `lasted` is,
    by the creature held, `off` and `predicted` of the turns a use holds, first if
    a use waits for the last one to end and then if it does not, and `renewed` on
    whom one was seen not to; `in_play` is whether the feature did anything its
    profile could be about."""

    means: dict[str, float]
    counts: Counter[str]
    off: Mapping[_What, float]
    predicted: Mapping[_What, float]
    lasted: Mapping[str, tuple[_Lasted, _Lasted]]
    renewed: frozenset[str]
    baseline: float
    in_play: bool
    faults: frozenset[str]


# --- one pair of fights -----------------------------------------------------------


_Sides: TypeAlias = tuple[tuple[Perturbation, ...], tuple[Perturbation, ...]]


class _Claim:
    """One profile, its numbers read, and the creatures it says it covers: the
    owner, the foe, or our side for a group of allies."""

    def __init__(self, name: str, profile: Perturbation) -> None:
        self.name = name
        self.profile = profile
        self.keys = frozenset(profile.keys())
        if name == "DEBUFF_PROFILE":
            self.covers: tuple[str, ...] = (FOE,)
        elif profile.targets.split(".", 1)[0] == "self":
            self.covers = (OWNER,)
        else:
            self.covers = (ALLY, OWNER)
        self.lasts = profile.duration is not None
        # The log credits no handler with these.
        self.passive = not self.lasts and not self.keys.isdisjoint(
            {"extra_attacks", "crit_range"}
        )

    def bearers(self, ever: AbstractSet[str]) -> dict[str, str]:
        """Who has to hold an effect for each creature covered to be under it,
        of those that `ever` hold one: itself; or, if it never does, the owner
        of an aura, or the foe a vow is against. The owner is one of its allies
        when it holds one."""
        found: dict[str, str] = {}
        stands = next((name for name in ORDER if name in ever), None)
        for name in self.covers:
            if name in ever or self.profile.save is not None:
                found[name] = name
            elif name == self.covers[0] and stands is not None:
                found[name] = stands
        return found

    def on(self, held: AbstractSet[str], ever: AbstractSet[str]) -> "_Active | None":
        """This on each creature that is under it while `held` hold an effect;
        `None` when nobody is."""
        under = {name for name, by in self.bearers(ever).items() if by in held}
        return _Active(self, frozenset(under)) if under else None


class _Active(NamedTuple):
    """A claim, and the creatures it is on now."""

    claim: _Claim
    on: frozenset[str]


def _claims(feature: Feature) -> list[_Claim]:
    return [
        _Claim(name, profile.of(feature))
        for name, profile in (
            ("BUFF_PROFILE", feature.BUFF_PROFILE),
            ("DEBUFF_PROFILE", feature.DEBUFF_PROFILE),
        )
        if profile is not None
    ]


class _Beside(NamedTuple):
    """What the features `beside` the one measured do without it: the effects
    they give and the ids their saves are against, and what they deal on each
    attack beyond what their profiles say, as `Line.riders`."""

    names: frozenset[str]
    riders: dict[_Which, tuple[float, float, float]]


class _Prices:
    """What each attack is worth in closed form: the trial's own, and what is
    `beside` the feature as far as its profiles say. `riders` is the rest."""

    def __init__(
        self,
        trial: Trial,
        calm: Stage,
        riders: Mapping[_Which, tuple[float, float, float]],
    ) -> None:
        self.lines = _lines(trial, calm, _saves_forced_on(trial.feature))
        self.riders = riders
        self.beside = [
            claim
            for feature in calm.features[: len(trial.beside)]
            for claim in _claims(feature)
            if claim.lasts or claim.passive
        ]

    def line(self, pair: tuple[str, str], index: int) -> Line:
        """Attack `index` of a turn's, one past the known ones being like the
        first."""
        lines = self.lines[pair]
        line = lines[index if index < len(lines) else 0]
        riders = self.riders.get((*pair, index))
        return line if riders is None else replace(line, riders=riders)

    def in_play(self, held: AbstractSet[str], ever: AbstractSet[str]) -> list[_Active]:
        """The claims of what is beside, while `held` hold its effects, of all
        that `ever` do in the fight."""
        found = (
            _Active(claim, frozenset(claim.covers))
            if claim.passive
            else claim.on(held, ever)
            for claim in self.beside
        )
        return [active for active in found if active is not None]

    def worth(self, line: Line, claims: Sequence[_Active]) -> Worth:
        """`line` with `claims` in play."""
        return _worth(line, *_sides(line, claims))

    def given(
        self,
        line: Line,
        roll: tuple[int, int],
        before: Sequence[_Active],
        added: Sequence[_Active],
    ) -> float:
        """`line` with `added` in play, where with `before` alone its d20 and
        its total were `roll`."""
        return _given(line, roll, _sides(line, before), _sides(line, added))


class _Compared:
    """A fight with the feature beside the same fight without it."""

    def __init__(self, trial: Trial, known: _Beside, seed: int) -> None:
        saves = _saves_forced_on(trial.feature)
        calm = set_stage(trial, seed, attached=False, saves=saves)
        stage = set_stage(trial, seed, attached=True, saves=saves)
        self.trial = trial
        self.stage = stage
        self.prices = _Prices(trial, calm, known.riders)
        self.lines = self.prices.lines
        self.claims = _claims(stage.features[-1])
        # `ORDER` is a constant, so nothing here waits for the fight.
        calm.encounter.run()
        stage.encounter.run()
        self.calm = Fight(calm.log, trial.feature.ID, None, routine=saves)
        self.fight = Fight(stage.log, trial.feature.ID, known.names, routine=saves)
        self.ever = {span.creature for span in self.fight.spans if span.held}

    def row(self) -> _Row:
        rounds = self.trial.rounds
        off: defaultdict[_What, float] = defaultdict(float)
        predicted: defaultdict[_What, float] = defaultdict(float)
        in_play = any(span.held or span.saved for span in self.fight.spans)
        for which, measured, expected in self._differences():
            in_play = True
            for what in (_TAKEN if which[1] in OURS else _DEALT, which):
                off[what] += measured - expected
                predicted[what] += expected
        return _Row(
            {
                name: (self.fight.sums[name] - self.calm.sums[name]) / rounds
                for name in MEANS
            },
            self._counts(),
            off,
            predicted,
            {
                name: (self._lasted(name, cut=False), self._lasted(name, cut=True))
                for name in ORDER
            },
            self.fight.renewed,
            sum(self._baseline()),
            in_play,
            frozenset(self._wrong_saves()),
        )

    def _counts(self) -> Counter[str]:
        counts = Counter(self.fight.sums)
        for name, _, _, failed in self.fight.saves:
            if name == FOE:
                counts["saves"] += 1
                counts["failed"] += failed
        return counts

    def _baseline(self) -> Iterator[float]:
        """How far each turn without the feature is from the closed form."""
        for turn in self.calm.turns:
            for pair in self.lines:
                slots = turn.slots.get(pair, [])
                for index in range(self._made(turn, pair)):
                    slot = slots[index] if index < len(slots) else None
                    beside = self._beside_at(self.calm, turn, slot)
                    worth = self.prices.worth(self.prices.line(pair, index), beside)
                    yield (0 if slot is None else slot.damage) - worth.damage

    def _made(self, calm: Turn, pair: tuple[str, str]) -> int:
        """How many attacks of `pair` a turn without the feature has."""
        if pair[0] != calm.creature or pair not in self.lines:
            return 0
        return len(calm.slots.get(pair, []))

    def _beside_at(self, fight: Fight, turn: Turn, slot: Slot | None) -> list[_Active]:
        held = turn.beside if slot is None else slot.beside
        return self.prices.in_play(held, fight.ever_beside)

    def _differences(self) -> Iterator[tuple[_Which, float, float]]:
        """Which it is, the measured difference and the predicted one, of each
        attack rolled with the feature in play, one it kept from being made
        included."""
        for turn, calm in zip(self.fight.turns, self.calm.turns, strict=True):
            pairs = dict.fromkeys((*self.lines, *turn.slots, *calm.slots))
            opened = self._in_play(turn.held)
            for pair in pairs:
                made = self._made(calm, pair)
                slots, before = turn.slots.get(pair, []), calm.slots.get(pair, [])
                # What a creature gains on its turn is in time for that turn's.
                held = turn.held.union(*(slot.held for slot in slots))
                allowed = _allowed(pair[0], made, opened, self._in_play(held))
                for index in range(max(len(slots), len(before), allowed)):
                    slot = slots[index] if index < len(slots) else None
                    claims = self._claims_at(held, slot)
                    if claims is None:
                        continue
                    was = before[index] if index < len(before) else None
                    measured = (0 if slot is None else slot.damage) - (
                        0 if was is None else was.damage
                    )
                    expected = 0.0
                    if made:
                        line = self.prices.line(pair, index)
                        now = self._beside_at(self.fight, turn, slot)
                        then = self._beside_at(self.calm, calm, was)
                        answers = any(not active.claim.lasts for active in claims)
                        if answers and was is not None and was.roll is not None:
                            # It may answer hits alone, or misses, or low rolls.
                            on = partial(self.prices.given, line, was.roll, then)
                            expected -= on([])
                            expected += on(claims) if index < allowed else 0.0
                        else:
                            if index < allowed:
                                expected += self.prices.worth(
                                    line, [*now, *claims]
                                ).damage
                            if index < made:
                                expected -= self.prices.worth(line, then).damage
                    yield (*pair, index), measured, expected

    def _claims_at(
        self, held: frozenset[str], slot: Slot | None
    ) -> list[_Active] | None:
        """The claims in play as `slot` was rolled, or, for one never made, while
        `held` hold an effect; `None` when nothing of the feature's was."""
        held = held if slot is None else slot.held
        credited = slot is not None and slot.credited
        claims = self._in_play(held, credited=credited)
        return claims if claims or held else None

    def _in_play(
        self, held: frozenset[str], *, credited: bool = False
    ) -> list[_Active]:
        found: list[_Active] = []
        for claim in self.claims:
            if claim.lasts:
                active = claim.on(held, self.ever)
                found += [] if active is None else [active]
            elif credited or claim.passive:
                found.append(_Active(claim, frozenset(claim.covers)))
        return found

    def _wrong_saves(self) -> Iterator[str]:
        for claim in self.claims:
            save = claim.profile.save
            if save is not None and not callable(save):
                asked = (save.ability, save.dc)
            else:
                asked = None
            for name, ability, dc, _ in self.fight.saves:
                if name in claim.covers and (ability, dc) != asked:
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

    def _lasted(self, name: str, *, cut: bool) -> _Lasted:
        off: defaultdict[_What, float] = defaultdict(float)
        predicted: defaultdict[_What, float] = defaultdict(float)
        for claim in self.claims:
            for what, held, expected in self._holds(claim, name, cut=cut):
                off[what] += held - expected
                predicted[what] += expected
        return off, predicted

    def _holds(
        self, claim: _Claim, name: str, *, cut: bool
    ) -> Iterator[tuple[str, float, float]]:
        """For each use on `name` of a claim that lasts, the turns that opened
        with it held and those the profile predicts, `cut` at the next use."""
        if not claim.lasts or name not in claim.bearers(self.ever).values():
            return
        for span in self.fight.spans:
            if span.creature == name and span.turn >= 0:
                own, others = self._expected_turns(claim, span, cut=cut)
                yield _TURNS, span.turns, own
                yield _OTHERS, span.others, others

    def _expected_turns(
        self, claim: _Claim, span: Span, *, cut: bool
    ) -> tuple[float, float]:
        """The turns of its creature's own, and of the others', that open with
        a use still up."""
        profile, turns = claim.profile, self.fight.turns
        used = turns[span.turn]
        duration = profile.duration
        assert duration is not None and not callable(duration)
        given = turns[max(span.since, 0)]
        now = TimeKey(given.round, ORDER[given.creature], TurnPhase.START)
        end = duration.resolve(now).end
        name = span.creature
        # The chance that it is still up.
        up = 1.0 if span.sure else self._p_fail(claim, name, span.beside)
        up *= self._undamaged(claim, name, used, span.rest)
        if used.creature == name and profile.repeat is SaveRepeat.TURN_END:
            up *= self._p_fail(claim, name, span.beside, repeated=True)
        mine = others = 0.0
        last = span.until + 1 if cut and span.until is not None else len(turns)
        for turn in turns[span.turn + 1 : last]:
            if TimeKey(turn.round, ORDER[turn.creature], TurnPhase.START) >= end:
                break
            own = turn.creature == name
            if own and profile.repeat is SaveRepeat.TURN_START:
                up *= self._p_fail(claim, name, turn.beside_before, repeated=True)
            if own:
                mine += up
            else:
                others += up
            up *= self._undamaged(claim, name, turn)
            if own and profile.repeat is SaveRepeat.TURN_END:
                up *= self._p_fail(claim, name, turn.beside, repeated=True)
        return mine, others

    def _p_fail(
        self,
        claim: _Claim,
        name: str,
        held: frozenset[str],
        *,
        repeated: bool = False,
    ) -> float:
        """How often `name`'s save fails while `held` hold an effect of what is
        beside; a repeated one is made with what the effect itself does to it."""
        save = claim.profile.save
        if save is None:
            return 1.0
        assert not callable(save)
        if save.dc is None:
            raise ValueError(
                f"{claim.name}.save is against a spell save DC, and nobody in a "
                "trial casts; give the DC, as `save_dc()` works it out"
            )
        creature = self.stage.creatures[name]
        beside = self.prices.in_play(held, self.fight.ever_beside)
        profiles = [c.claim.profile for c in beside if name in c.on]
        if repeated:
            profiles.append(claim.profile)
        changed = [p.target_save for p in profiles if p.target_save is not None]
        return p_fail(save_bonus(creature, save.ability), save.dc, changed)

    def _undamaged(
        self, claim: _Claim, name: str, turn: Turn, last: int | None = None
    ) -> float:
        """The chance that the attacks on `name` in `turn`, or the `last` of
        them, leave the effect on it up."""
        if not claim.profile.ends_on_damage:
            return 1.0
        active = _Active(claim, frozenset({name}))
        chances = []
        for pair, slots in turn.slots.items():
            if pair[1] != name or pair not in self.lines:
                continue
            first = 0 if last is None else max(len(slots) - last, 0)
            for index in range(first, len(slots)):
                line = self.prices.line(pair, index)
                claims = [*self._beside_at(self.fight, turn, slots[index]), active]
                # A save for half deals damage either way.
                harmless = line.save_bonus is None
                chances.append(harmless * (1 - self.prices.worth(line, claims).hit))
        return math.prod(chances)


_DEALT: Final = "the damage our side deals"
_TAKEN: Final = "the damage our side takes"
_SIDES: Final = (_DEALT, _TAKEN)
_TURNS: Final = "the turns a use lasts"
_OTHERS: Final = "the turns of others a use lasts"
_PARTS: Final[Mapping[str, str]] = MappingProxyType(
    {_DEALT: "dealt", _TAKEN: "taken", _TURNS: "turns", _OTHERS: "turns"}
)
"""What a trial's `lacks` calls each thing a profile is compared on."""


@cache
def _worth(
    line: Line, attacker: tuple[Perturbation, ...], defender: tuple[Perturbation, ...]
) -> Worth:
    return worth(line, attacker, defender, foes=line.attacker == FOE)


@cache
def _given(line: Line, roll: tuple[int, int], before: _Sides, added: _Sides) -> float:
    return given(line, roll, before, added, foes=line.attacker == FOE)


def _sides(line: Line, claims: Sequence[_Active]) -> _Sides:
    """The profiles of `claims` on the attacker of `line`, and on its
    defender."""
    return (
        tuple(c.claim.profile for c in claims if line.attacker in c.on),
        tuple(c.claim.profile for c in claims if line.defender in c.on),
    )


def _allowed(
    attacker: str, attacks: int, opened: Sequence[_Active], gained: Sequence[_Active]
) -> int:
    """How many attacks `attacker`, who has `attacks`, is left by the claims in
    play as its turn `opened`, and given by those in play by its last attack."""
    if not attacks or any(
        claim.profile.action_denied for claim, on in opened if attacker in on
    ):
        return 0
    extras = (claim.profile.extra_attacks for claim, on in gained if attacker in on)
    return attacks + sum(extra for extra in extras if isinstance(extra, int))


def _saves_forced_on(feature: type[Feature]) -> frozenset[str]:
    """The sides that have to save each turn for `target_save` to show, each as
    `set_stage()` names it."""
    return frozenset(
        side
        for profile, side in (
            (feature.BUFF_PROFILE, OWNER),
            (feature.DEBUFF_PROFILE, FOE),
        )
        if profile is not None and profile.target_save is not None
    )


def _lines(
    trial: Trial, stage: Stage, saves: frozenset[str]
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
                routine(FOE, each, trial.foe_type),
            ]
            for each in (OURS if trial.distance_ft <= 5 else (ALLY,))
        },
    }
    for side in sorted(saves):
        for saver in (FOE,) if side == FOE else OURS:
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


def _rows(trial: Trial, known: _Beside, seeds: Sequence[int]) -> list[_Row]:
    return [_Compared(trial, known, seed).row() for seed in seeds]


class _Seen(NamedTuple):
    """What some fights without the feature showed: every name, whose handlers
    had a hand in the owner's attacks, and by attack and how it came out (0 a
    miss, 1 a hit, 2 a Critical Hit), how many there were and what they dealt
    beyond the closed form."""

    names: set[str]
    credits: set[str]
    made: Counter[tuple[_Which, int]]
    beyond: defaultdict[tuple[_Which, int], float]


def _seen(trial: Trial, seeds: Sequence[int]) -> _Seen:
    saves = _saves_forced_on(trial.feature)
    seen = _Seen(set(), set(), Counter(), defaultdict(float))
    for seed in seeds:
        stage = set_stage(trial, seed, attached=False, saves=saves)
        prices = _Prices(trial, stage, {})
        stage.encounter.run()
        fight = Fight(stage.log, trial.feature.ID, None, routine=saves)
        seen.names.update(fight.names)
        seen.credits.update(fight.credits)
        for turn in fight.turns:
            for pair, slots in turn.slots.items():
                if pair[0] != turn.creature or pair not in prices.lines:
                    continue
                for index, slot in enumerate(slots):
                    beside = prices.in_play(slot.beside, fight.ever_beside)
                    worth = prices.worth(prices.line(pair, index), beside)
                    how = slot.landed + slot.critical
                    known = (worth.missed, worth.plain, worth.doubled)[how]
                    seen.made[(*pair, index), how] += 1
                    seen.beyond[(*pair, index), how] += slot.damage - known
    return seen


def _beside(trial: Trial, chunks: Sequence[Sequence[int]]) -> _Beside:
    """What `trial.beside` does, over the same fights it is then compared in."""
    if not trial.beside:
        return _Beside(frozenset(), {})
    seen = _Seen(set(), set(), Counter(), defaultdict(float))
    for some in _pool().map(partial(_seen, trial), chunks):
        seen.names.update(some.names)
        seen.credits.update(some.credits)
        seen.made.update(some.made)
        for key, beyond in some.beyond.items():
            seen.beyond[key] += beyond
    if all(map(_priced, trial.beside)):
        return _Beside(frozenset(seen.names), {})
    if seen.credits and not seen.made[(OWNER, FOE, 0), 1]:
        raise ValueError(
            f"at AC {trial.target_ac} the owner hits with a Critical Hit or not at "
            "all, which leaves what is `beside` the feature unpriced on any other "
            "hit; give the trial a lower `target_ac`"
        )

    def mean(which: _Which, how: int) -> float:
        made = seen.made[which, how]
        return seen.beyond[which, how] / made if made else 0.0

    riders = {
        which: (mean(which, 0), mean(which, 1), mean(which, 2))
        for which in {which for which, _ in seen.made}
    }
    return _Beside(frozenset(seen.names), riders)


def _priced(feature: type[Feature]) -> bool:
    """Whether its profiles say what it does to any attack, and not only to
    those it answers."""
    profiles = [p for p in (feature.BUFF_PROFILE, feature.DEBUFF_PROFILE) if p]
    return bool(profiles) and all(
        profile.duration is not None or _Claim("", profile).passive
        for profile in profiles
    )


@cache
def _pool() -> ProcessPoolExecutor:
    return ProcessPoolExecutor(mp_context=multiprocessing.get_context("spawn"))


def _fought(trial: Trial) -> list[_Row]:
    """`trial.attacks` attacks, half of them without the feature, the same
    however many processes share them."""
    lines = _lines(trial, set_stage(trial, 0, attached=False), frozenset())
    a_fight = 2 * trial.rounds * sum(map(len, lines.values()))
    # Student's t needs some fights whatever they hold.
    fights = max(math.ceil(trial.attacks / a_fight), 40)
    seeds = [mix(_MASTER_SEED, index) for index in range(fights)]
    size = math.ceil(fights / (4 * (os.cpu_count() or 1)))
    chunks = [seeds[at : at + size] for at in range(0, fights, size)]
    known = _beside(trial, chunks)
    done = _pool().map(partial(_rows, trial, known), chunks)
    rows = [row for some in done for row in some]
    # Asked of all the fights: which one saw a use renewed depends on the dice.
    renewed = frozenset[str]().union(*(row.renewed for row in rows))
    return [_with_turns(row, renewed) for row in rows]


def _with_turns(row: _Row, renewed: frozenset[str]) -> _Row:
    off = defaultdict(float, row.off)
    predicted = defaultdict(float, row.predicted)
    for name, lasted in row.lasted.items():
        for total, turns in zip((off, predicted), lasted[name in renewed], strict=True):
            for what, value in turns.items():
                total[what] += value
    return row._replace(off=off, predicted=predicted)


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
        crit=(21 - owner.crit_threshold) / 20,
    )


def measure(trial: Trial) -> Report:
    """Fight `trial` and compare. Every number declared is held to its interval,
    and a profile to `TOLERANCE` of what it predicts."""
    rows = _fought(trial)
    faults = list(_expectation_faults(trial, rows))
    stale = set(trial.lacks)
    profiles = [
        profile
        for profile in (trial.feature.BUFF_PROFILE, trial.feature.DEBUFF_PROFILE)
        if profile is not None
    ]
    keys = {*chain.from_iterable(profile.keys() for profile in profiles)}
    unmeasured = [f"{key}: {why}" for key, why in UNMEASURED.items() if key in keys]
    if any(key not in UNMEASURED for key in keys):
        unfit = list(_unfit(rows))
        differences = [] if unfit else list(_profile_differences(rows))
        wide = [] if unfit else list(_undecided(rows))
        faults += [*unfit, *wide]
        unmeasured += _unshown(trial)
        for part, each in differences:
            clause = trial.lacks.get(part)
            if clause is None:
                faults.append(each)
            else:
                unmeasured.append(f"{clause} ({each})")
        # Nothing was decided about a part of an unfit or a wide comparison.
        stale = set() if unfit or wide else stale - {part for part, _ in differences}
    faults += [
        f"the trial says the profile lacks {trial.lacks[part]!r}, and {part!r} is "
        "within the tolerance or not compared; take it out of `lacks`"
        for part in sorted(stale)
    ]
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


def _unshown(trial: Trial) -> Iterator[str]:
    """Each key of the profiles that changes no attack the trial has, and so
    would be neither right nor wrong."""
    calm = set_stage(trial, 0, attached=False)
    prices = _Prices(trial, calm, {})
    lines = [line for each in prices.lines.values() for line in each]
    feature = set_stage(trial, 0, attached=True).features[-1]
    for claim in _claims(feature):
        for key in sorted(claim.keys - UNMEASURED.keys()):
            value = getattr(claim.profile, key)
            alone = Perturbation(targets=claim.profile.targets, **{key: value})
            active = _Active(_Claim(claim.name, alone), frozenset(claim.covers))
            counts = key in ("extra_attacks", "action_denied")
            if not any(
                line.attacker in claim.covers
                if counts
                else abs(
                    prices.worth(line, [active]).damage - prices.worth(line, []).damage
                )
                > _NOTHING
                for line in lines
            ):
                yield f"{claim.name}'s {key}: no attack in the trial shows it"


def _unfit(rows: Sequence[_Row]) -> Iterator[str]:
    """What leaves a profile nothing to be compared with, whatever it lacks."""
    base = student_t([row.baseline for row in rows])
    if not base.holds(0):
        yield (
            "without the feature the trial's attacks are not the closed form's, "
            f"by {base.value:.3f} damage a fight: something `beside` it changes "
            "how often they hit and declares no profile, or the weapon is fired "
            "from within 5 feet"
        )
    elif not any(row.in_play for row in rows):
        yield "the feature was never in play as its profile says it would be"
    else:
        yield from sorted({fault for row in rows for fault in row.faults})


def _compared(rows: Sequence[_Row], what: _What) -> tuple[float, Interval]:
    """What the profile predicts of `what` a fight, and how far off it is."""
    predicted = fmean(row.predicted[what] for row in rows)
    return predicted, student_t([row.off[what] for row in rows])


def _undecided(rows: Sequence[_Row]) -> Iterator[str]:
    for what in (*_SIDES, _TURNS, _OTHERS):
        predicted, off = _compared(rows, what)
        if abs(predicted) > _NOTHING and off.half_width > PRECISION * abs(predicted):
            yield _too_few(what, off.half_width, predicted)


def _profile_differences(rows: Sequence[_Row]) -> Iterator[tuple[str, str]]:
    """Where the feature does something else than its profile predicts, by the
    part `lacks` may excuse."""
    sides: set[str] = set()
    for what in (*_SIDES, _TURNS, _OTHERS):
        predicted, off = _compared(rows, what)
        if abs(predicted) <= _NOTHING:
            if not off.holds(0):
                sides.add(what)
                yield (
                    _PARTS[what],
                    f"{what} changes by {off.value:.3f} a fight, and the profile "
                    "predicts no change",
                )
        elif off.half_width > PRECISION * abs(predicted):
            continue
        elif abs(off.value) > TOLERANCE * abs(predicted):
            sides.add(what)
            yield (
                _PARTS[what],
                f"{what}: the profile predicts {predicted:.3f} a fight, and it "
                f"measures {predicted + off.value:.3f}, "
                f"{abs(off.value / predicted):.0%} off",
            )
    # Two attacks of one side can be off by as much either way.
    for which in sorted({w for row in rows for w in row.off if isinstance(w, tuple)}):
        predicted, off = _compared(rows, which)
        side = _TAKEN if which[1] in OURS else _DEALT
        if side in sides:
            continue
        if abs(off.value) - off.half_width > TOLERANCE * abs(predicted) + _NOTHING:
            attacker, defender, index = which
            yield (
                _PARTS[side],
                f"attack {index + 1} of the {attacker} on the {defender}: the "
                f"profile predicts {predicted:.3f} a fight, and it measures "
                f"{predicted + off.value:.3f}",
            )


def _too_few(what: str, half_width: float, expected: float) -> str:
    return (
        f"{what} is known only to {half_width / abs(expected):.0%} of "
        f"{expected:.4f}, too wide to decide; give the trial more `attacks`"
    )
