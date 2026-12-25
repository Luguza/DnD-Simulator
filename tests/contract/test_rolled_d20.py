"""A d20 already rolled: rerolled, replaced, floored, added to, or turned.

The hero is level 5 (+3 proficiency) with Strength and Dexterity 16 (+3), AC 15
and 60 hit points: an attack is natural + 6 for 2d6 + 3, a Dexterity check, save
or Initiative natural + 3, a death save the natural alone. DCs and ACs are 15
where a case names none.

Sources: XPHB (2024) "D20 Tests", "Combat" -> Making an Attack, "Dropping to 0
Hit Points"; Rules Glossary "Blinded", "Deafened", "Paralyzed", "Petrified",
"Stunned", "Unconscious"; ROADMAP `w3r`; `docs/decisions.md` § w3r;
`docs/questions.md` #49.
"""

from collections.abc import Callable
from typing import Any, Final, NamedTuple

import pytest

from combatant_fixtures import FakeCreature
from dndsim.actions.routine import Routine
from dndsim.conditions.blinded import Blinded
from dndsim.conditions.deafened import Deafened
from dndsim.conditions.paralyzed import Paralyzed
from dndsim.conditions.petrified import Petrified
from dndsim.conditions.stunned import Stunned
from dndsim.conditions.unconscious import Unconscious
from dndsim.core.dice import Dice
from dndsim.core.errors import PhaseError
from dndsim.core.geometry import Cell
from dndsim.core.log import EventLog, LogLevel
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Reset
from dndsim.creatures.creature import Creature
from dndsim.creatures.dummy import DummyAttack, DummySpec, TargetDummy
from dndsim.creatures.effects import Effect
from dndsim.engine.attack import (
    ATTACK_ROLL,
    FRESH,
    AttackContexts,
    AttackResult,
    PooledContexts,
    resolve_attack,
)
from dndsim.engine.d20 import CheckResult, ability_check
from dndsim.engine.damage import resolve_damage
from dndsim.engine.dying import DeathSaveResult, death_save
from dndsim.engine.saves import SaveResult, force_save, save_for_half, saving_throw
from dndsim.engine.turn import roll_initiative
from dndsim.engine.world import World
from dndsim.hooks import contexts as context_classes
from dndsim.hooks.contexts import ForcedSaveContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase, hook_named
from dndsim.hooks.source import HookSource
from dndsim.rules.constants import CLOSE_COMBAT, LONG_RANGE
from dndsim.rules.enums import (
    Ability,
    DamageShare,
    DamageType,
    Outcome,
    SaveOutcome,
    Sense,
)
from interaction_fixtures import creature
from weapon_fixtures import DAGGER, GREATSWORD, LONGBOW

STR: Final = Ability.STRENGTH
DEX: Final = Ability.DEXTERITY
CON: Final = Ability.CONSTITUTION
FIRE: Final = DamageType.FIRE
SUCCESS: Final = SaveOutcome.SUCCESS
FAILURE: Final = SaveOutcome.FAILURE
NONE, HALF, ALL = DamageShare.NONE, DamageShare.HALF, DamageShare.ALL

Act = Callable[[Any], object]

# --- Probes and creatures -----------------------------------------------------


def on(
    owner: Creature,
    name: str,
    act: Act,
    *,
    phase: Phase = Phase.NORMAL,
    once_per: Reset | None = None,
    source: str = "test.probe",
) -> None:
    """Attach a source to `owner` that runs `act` on the hook `name`."""

    def run(self: HookSource, ctx: Any) -> R:
        act(ctx)
        return R.APPLIED

    # A handler must name its hook's own context class.
    run.__annotations__["ctx"] = getattr(context_classes, hook_named(name).context)
    handler = hook(name, phase=phase, once_per=once_per)(run)
    probe = type("Probe", (HookSource,), {"ID": source, "run": handler})
    owner.attach(probe(owner))


def nothing(ctx: Any) -> None:
    """The act of a side that does not answer."""


def in_turn(*acts: Act) -> Act:
    """One act per dispatch, in order, then none."""
    left = list(acts)
    return lambda ctx: left.pop(0)(ctx) if left else None


def saying(seen: list[str], word: str) -> Act:
    return lambda ctx: seen.append(word)


def ignoring(cause: str) -> Act:
    return lambda ctx: ctx.ignore_disadvantage(cause)


def a_hero(*, player_character: bool = False) -> Creature:
    return creature(
        "Hero",
        strength=16,
        dexterity=16,
        weapon=GREATSWORD,
        player_character=player_character,
    )


def a_foe(*, ac: int = 15) -> Creature:
    return creature("Foe", cell=1, ac=ac)


def dying_hero() -> Creature:
    hero = a_hero(player_character=True)
    resolve_damage(hero, {FIRE: 60}, rng=ScriptedRng([]))
    return hero


def pool(pooled: bool, hero: Creature, foe: Creature) -> AttackContexts:
    # Placeholders the first attack must replace: the ends are swapped.
    return PooledContexts(foe, hero, DAGGER) if pooled else FRESH


# --- 1. One shape on every D20 Test -------------------------------------------


class Kind(NamedTuple):
    """One kind of D20 Test, always a miss or a failure when it is an attack."""

    before: str
    after: str
    modifier: int
    roll: Callable[[Creature, ScriptedRng], object]
    tail: tuple[int, ...] = ()


KINDS: Final = {
    "attack": Kind(
        "on_declare_attack",
        "on_attack_rolled",
        6,
        lambda hero, rng: resolve_attack(hero, a_foe(ac=60), rng=rng),
    ),
    "check": Kind(
        "on_ability_check",
        "on_check_resolved",
        3,
        lambda hero, rng: ability_check(hero, DEX, skill="stealth", dc=15, rng=rng),
    ),
    "save": Kind(
        "on_saving_throw",
        "on_save_resolved",
        3,
        lambda hero, rng: saving_throw(hero, ability=DEX, dc=15, rng=rng),
    ),
    # The last face is the tiebreak.
    "initiative": Kind(
        "on_initiative_roll",
        "on_check_resolved",
        3,
        lambda hero, rng: roll_initiative(hero, rng=rng),
        (1,),
    ),
    "death save": Kind(
        "on_death_save",
        "on_save_resolved",
        0,
        lambda hero, rng: death_save(hero, rng=rng),
    ),
}


def rolling(kind: Kind) -> Creature:
    return dying_hero() if kind.before == "on_death_save" else a_hero()


def lucky(ctx: Any) -> None:
    """Halfling Luck: a 1 is rolled again."""
    if 1 in ctx.roll.dice:
        ctx.roll.reroll()


@pytest.mark.parametrize("kind", KINDS.values(), ids=KINDS)
@pytest.mark.parametrize(
    ("before", "after", "faces", "natural", "added"),
    [
        (nothing, nothing, (7,), 7, 0),
        (nothing, lucky, (1, 12), 12, 0),
        (nothing, lucky, (5,), 5, 0),
        # The new roll stands, a lower one too.
        (nothing, lambda ctx: ctx.roll.reroll(), (9, 2), 2, 0),
        # Portent: no d20 is drawn.
        (lambda ctx: ctx.roll.replace(17), nothing, (), 17, 0),
        (nothing, lambda ctx: ctx.roll.replace(17), (4,), 17, 0),
        # Reliable Talent: 9 or lower counts as 10, and 11 as itself.
        (lambda ctx: ctx.roll.floor(10), nothing, (9,), 10, 0),
        (nothing, lambda ctx: ctx.roll.floor(10), (9,), 10, 0),
        (lambda ctx: ctx.roll.floor(10), nothing, (11,), 11, 0),
        (lambda ctx: ctx.roll.floor(10), lambda ctx: ctx.roll.reroll(), (9, 4), 10, 0),
        (lambda ctx: ctx.roll.floor(10), lambda ctx: ctx.roll.reroll(), (9, 14), 14, 0),
        (nothing, lambda ctx: ctx.roll.add(dice="1d6", flat=2), (9, 4), 9, 4 + 2),
        (nothing, lambda ctx: ctx.roll.subtract(dice="1d6"), (9, 4), 9, -4),
    ],
)
def test_every_d20_test_takes_the_same_changes(
    kind: Kind,
    before: Act,
    after: Act,
    faces: tuple[int, ...],
    natural: int,
    added: int,
) -> None:
    hero = rolling(kind)
    seen: list[tuple[int, int]] = []
    on(hero, kind.before, before)
    on(hero, kind.after, after)
    on(hero, kind.after, lambda ctx: seen.append((ctx.roll.natural, ctx.roll.total)))
    rng = ScriptedRng([*faces, *kind.tail])

    kind.roll(hero, rng)

    assert seen == [(natural, natural + kind.modifier + added)]
    assert rng.exhausted


@pytest.mark.parametrize("kind", KINDS.values(), ids=KINDS)
@pytest.mark.parametrize(
    ("edge", "faces", "dice", "natural"),
    [
        (lambda ctx: ctx.grant_advantage("test"), (1, 1, 14), {1, 14}, 14),
        (lambda ctx: ctx.grant_advantage("test"), (1, 6, 3), {6, 3}, 6),
        (lambda ctx: ctx.impose_disadvantage("test"), (15, 1, 9), {15, 9}, 9),
        (lambda ctx: ctx.impose_disadvantage("test"), (1, 9, 15), {9, 15}, 9),
    ],
)
def test_a_reroll_rolls_one_of_two_dice(
    kind: Kind, edge: Act, faces: tuple[int, ...], dice: set[int], natural: int
) -> None:
    hero = rolling(kind)
    seen: list[tuple[set[int], int]] = []
    on(hero, kind.before, edge)
    on(hero, kind.after, lucky)
    on(
        hero,
        kind.after,
        lambda ctx: seen.append((set(ctx.roll.dice), ctx.roll.natural)),
    )
    rng = ScriptedRng([*faces, *kind.tail])

    kind.roll(hero, rng)

    assert seen == [(dice, natural)]
    assert rng.exhausted


@pytest.mark.parametrize("kind", KINDS.values(), ids=KINDS)
@pytest.mark.parametrize(
    "act",
    [
        lambda ctx: ctx.roll.reroll(),
        lambda ctx: ctx.roll.reroll(advantage=True),
        lambda ctx: ctx.roll.add(flat=1),
        lambda ctx: ctx.roll.subtract(flat=1),
        lambda ctx: ctx.roll.natural,
        lambda ctx: ctx.roll.total,
        lambda ctx: ctx.roll.dice,
    ],
)
def test_a_die_not_yet_thrown_is_neither_read_nor_rerolled(
    kind: Kind, act: Act
) -> None:
    hero = rolling(kind)

    def refused(ctx: Any) -> None:
        with pytest.raises(PhaseError):
            act(ctx)
        refusals.append(ctx)

    refusals: list[object] = []
    on(hero, kind.before, refused)
    rng = ScriptedRng([7, *kind.tail])
    kind.roll(hero, rng)
    assert len(refusals) == 1
    assert rng.exhausted


# --- 2. Checks, Initiative and saves ------------------------------------------


def adding(flat: int) -> Act:
    return lambda ctx: ctx.roll.add(flat=flat)


def indomitable(ctx: Any) -> None:
    """A failed test is rolled again, with +5."""
    if ctx.failed:
        ctx.roll.reroll()
        ctx.roll.add(flat=5)


def stroke_of_luck(ctx: Any) -> None:
    if ctx.failed:
        ctx.roll.replace(20)


@pytest.mark.parametrize(
    ("act", "dc", "faces", "succeeds", "total"),
    [
        # 4 + 3 = 7 fails; 8 + 3 + 5 = 16.
        (indomitable, 15, (4, 8), True, 16),
        # 6 + 3 + 5 = 14.
        (indomitable, 15, (4, 6), False, 14),
        # 12 + 3 = 15 needs no reroll.
        (indomitable, 15, (12,), True, 15),
        # 20 + 3 = 23, which no natural 20 carries past DC 24.
        (stroke_of_luck, 15, (4,), True, 23),
        (stroke_of_luck, 24, (4,), False, 23),
        # Tactical Mind: 11 + 3 + 1 = 15.
        (adding(1), 15, (11,), True, 15),
        (lambda ctx: ctx.roll.subtract(flat=1), 15, (12,), False, 14),
    ],
)
def test_a_check_and_a_save_follow_the_changed_roll(
    act: Act, dc: int, faces: tuple[int, ...], succeeds: bool, total: int
) -> None:
    hero = a_hero()
    on(hero, "on_check_resolved", act)
    on(hero, "on_save_resolved", act)

    rng = ScriptedRng(faces)
    check = ability_check(hero, DEX, skill="stealth", dc=dc, rng=rng)
    assert check == CheckResult(succeeds, total)
    assert rng.exhausted

    rng = ScriptedRng(faces)
    save = saving_throw(hero, ability=DEX, dc=dc, rng=rng)
    assert save == SaveResult(SUCCESS if succeeds else FAILURE, total, dc)
    assert rng.exhausted


@pytest.mark.parametrize(
    ("before", "faces", "natural"),
    [
        (nothing, (4, 8, 13), 13),
        # Both of the dice are new, so the first 16 is gone.
        (lambda ctx: ctx.grant_advantage("own"), (2, 16, 8, 13), 13),
        # Cancelled: one die.
        (lambda ctx: ctx.impose_disadvantage("own"), (15, 4, 9), 9),
        (lambda ctx: ctx.forbid_advantage(), (4, 9), 9),
    ],
)
def test_countercharm_rolls_the_whole_save_again_with_advantage(
    before: Act, faces: tuple[int, ...], natural: int
) -> None:
    hero = a_hero()
    on(hero, "on_saving_throw", before)
    on(hero, "on_save_resolved", lambda ctx: ctx.roll.reroll(advantage=True))
    rng = ScriptedRng(faces)
    result = saving_throw(hero, ability=DEX, dc=25, rng=rng)
    assert result.total == natural + 3
    assert rng.exhausted


def test_initiative_arrives_as_a_check_with_no_dc() -> None:
    """7 + 3 + 4 = 14."""
    hero = a_hero()
    seen: list[tuple[object, ...]] = []
    on(
        hero,
        "on_check_resolved",
        lambda ctx: seen.append((ctx.ability, ctx.dc, ctx.succeeded, ctx.failed)),
    )
    on(hero, "on_check_resolved", adding(4))
    assert roll_initiative(hero, rng=ScriptedRng([7, 1])).initiative == 14
    assert seen == [(DEX, None, False, False)]


# --- 3. Death saves -----------------------------------------------------------


@pytest.mark.parametrize(
    ("face", "act", "faces", "expected", "hp"),
    [
        (9, nothing, (), DeathSaveResult(9, 9, 0, 1), 0),
        (9, adding(1), (), DeathSaveResult(9, 10, 1, 0), 0),
        (
            10,
            lambda ctx: ctx.roll.subtract(flat=1),
            (),
            DeathSaveResult(10, 9, 0, 1),
            0,
        ),
        # A natural 1 is two failures and a 20 revives, whatever the total.
        (1, adding(15), (), DeathSaveResult(1, 16, 0, 2), 0),
        (
            20,
            lambda ctx: ctx.roll.subtract(flat=15),
            (),
            DeathSaveResult(20, 5, 0, 0),
            1,
        ),
        (1, lucky, (12,), DeathSaveResult(12, 12, 1, 0), 0),
        (1, lucky, (20,), DeathSaveResult(20, 20, 0, 0), 1),
        (1, lambda ctx: ctx.roll.floor(10), (), DeathSaveResult(10, 10, 1, 0), 0),
        (4, stroke_of_luck, (), DeathSaveResult(20, 20, 0, 0), 1),
        (4, lambda ctx: ctx.succeed("test"), (), DeathSaveResult(4, 4, 1, 0), 0),
        (15, lambda ctx: ctx.fail("test"), (), DeathSaveResult(15, 15, 0, 1), 0),
    ],
)
def test_a_death_save_counts_the_changed_roll(
    face: int, act: Act, faces: tuple[int, ...], expected: DeathSaveResult, hp: int
) -> None:
    hero = dying_hero()
    on(hero, "on_save_resolved", act)
    rng = ScriptedRng([face, *faces])
    assert death_save(hero, rng=rng) == expected
    assert hero.hp == hp
    assert rng.exhausted


@pytest.mark.parametrize(
    ("face", "bonus", "succeeds"), [(20, -15, True), (1, 15, False), (10, 0, True)]
)
def test_a_death_save_says_how_it_stands(face: int, bonus: int, succeeds: bool) -> None:
    hero = dying_hero()
    seen: list[tuple[object, ...]] = []
    if bonus:
        on(hero, "on_save_resolved", adding(bonus))
    on(
        hero,
        "on_save_resolved",
        lambda ctx: seen.append((ctx.ability, ctx.dc, ctx.succeeded, ctx.failed)),
    )
    death_save(hero, rng=ScriptedRng([face]))
    assert seen == [(None, 10, succeeds, not succeeds)]


# --- 4. The attack, turned ----------------------------------------------------


def precision(ctx: Any) -> None:
    ctx.roll.add(dice="1d8")


def parry(flat: int) -> Act:
    """Defensive Duelist: the AC rises by `flat` once the attack has hit."""
    return lambda ctx: ctx.roll.subtract(flat=flat)


def prowess(ctx: Any) -> None:
    ctx.make_hit("Boon of Combat Prowess")


def illusory(ctx: Any) -> None:
    ctx.make_miss("Illusory Self")


HIT_TEN: Final = AttackResult(Outcome.HIT, 3 + 4 + 3)
CRITICAL: Final = AttackResult(Outcome.CRITICAL_HIT, 1 + 2 + 3 + 4 + 3)
GRAZED: Final = AttackResult(Outcome.MISS, 3)
MISS, TAKEN, HIT = "on_miss", "on_hit_taken", "on_hit"


@pytest.mark.parametrize("pooled", [False, True])
@pytest.mark.parametrize(
    ("missed", "taken", "faces", "hooks", "expected"),
    [
        (nothing, nothing, (10, 3, 4), (TAKEN, HIT), HIT_TEN),
        (nothing, nothing, (3,), (MISS,), GRAZED),
        # 8 + 6 = 14, and + 5 = 19.
        (precision, nothing, (8, 5, 3, 4), (MISS, TAKEN, HIT), HIT_TEN),
        # 5 + 6 + 2 = 13.
        (precision, nothing, (5, 2), (MISS,), GRAZED),
        (
            adding(20),
            nothing,
            (1,),
            (MISS,),
            AttackResult(Outcome.CRITICAL_MISS, 3),
        ),
        (prowess, nothing, (3, 3, 4), (MISS, TAKEN, HIT), HIT_TEN),
        (
            lambda ctx: ctx.roll.replace(20),
            nothing,
            (3, 1, 2, 3, 4),
            (MISS, TAKEN, HIT),
            CRITICAL,
        ),
        (
            lambda ctx: ctx.roll.reroll(),
            nothing,
            (3, 9, 3, 4),
            (MISS, TAKEN, HIT),
            HIT_TEN,
        ),
        # 10 + 6 = 16 against AC 15 raised by 2, and by 1.
        (nothing, parry(2), (10,), (TAKEN, MISS), GRAZED),
        (nothing, parry(1), (10, 3, 4), (TAKEN, HIT), HIT_TEN),
        (nothing, parry(30), (20, 1, 2, 3, 4), (TAKEN, HIT), CRITICAL),
        (nothing, illusory, (10,), (TAKEN, MISS), GRAZED),
        (nothing, illusory, (20,), (TAKEN, MISS), GRAZED),
        # 14 + 5 = 19, and - 5 = 14.
        (precision, parry(5), (8, 5), (MISS, TAKEN), GRAZED),
        (prowess, illusory, (3,), (MISS, TAKEN), GRAZED),
        # 16 - 3 = 13, and + 5 = 18.
        (precision, parry(3), (10, 5, 3, 4), (TAKEN, MISS, HIT), HIT_TEN),
        (prowess, illusory, (10, 3, 4), (TAKEN, MISS, HIT), HIT_TEN),
        # Declared a miss, which a higher total does not answer.
        (precision, illusory, (10, 5), (TAKEN, MISS), GRAZED),
    ],
)
def test_each_side_answers_an_attack_once(
    pooled: bool,
    missed: Act,
    taken: Act,
    faces: tuple[int, ...],
    hooks: tuple[str, ...],
    expected: AttackResult,
) -> None:
    """Graze's 3 is dealt exactly when the attack ends as a miss."""
    hero, foe = a_hero(), a_foe()
    seen: list[str] = []
    outcomes: list[Outcome] = []
    for owner, name in ((hero, MISS), (foe, TAKEN), (hero, HIT)):
        on(owner, name, saying(seen, name))
    on(hero, MISS, lambda ctx: ctx.damage.add(flat=3))
    on(hero, MISS, missed)
    on(foe, TAKEN, taken)
    on(hero, "on_attack_resolved", lambda ctx: outcomes.append(ctx.outcome))
    rng = ScriptedRng(faces)

    result = resolve_attack(hero, foe, rng=rng, contexts=pool(pooled, hero, foe))

    assert result == expected
    assert seen == list(hooks)
    assert outcomes == [expected.outcome]
    assert foe.hp == 60 - expected.damage_dealt
    assert rng.exhausted


@pytest.mark.parametrize("pooled", [False, True])
def test_a_hit_turned_into_a_miss_spends_nothing_on_the_hit(pooled: bool) -> None:
    """Of three hits in one turn the first is turned away, so the second is the
    one that carries the 5: 3 + 4 + 3 + 5 = 15, then 10."""
    hero, foe = a_hero(), a_foe()
    on(hero, HIT, lambda ctx: ctx.damage.add(flat=5), once_per=Reset.TURN)
    on(foe, TAKEN, in_turn(illusory))
    contexts = pool(pooled, hero, foe)
    dealt = [
        resolve_attack(hero, foe, rng=ScriptedRng(faces), contexts=contexts)[1]
        for faces in ((10,), (10, 3, 4), (10, 3, 4))
    ]
    assert dealt == [0, 15, 10]


@pytest.mark.parametrize("pooled", [False, True])
def test_the_roll_is_settled_once_the_attack_has_hit(pooled: bool) -> None:
    changes: tuple[Act, ...] = (
        lambda roll: roll.reroll(),
        lambda roll: roll.replace(1),
        lambda roll: roll.floor(20),
        lambda roll: roll.add(flat=1),
        lambda roll: roll.subtract(flat=20),
    )
    hero, foe = a_hero(), a_foe()
    refused: list[str] = []

    def refuses(name: str) -> Act:
        def act(ctx: Any) -> None:
            for change in changes:
                with pytest.raises(PhaseError):
                    change(ctx.attack.roll)
            if name == HIT:
                for change in changes:
                    with pytest.raises(PhaseError):
                        change(ctx.roll)
                with pytest.raises(PhaseError):
                    ctx.make_miss("late")
            refused.append(name)

        return act

    later = (HIT, "on_damage_roll", "on_attack_resolved")
    for name in later:
        on(hero, name, refuses(name))
    result = resolve_attack(
        hero, foe, rng=ScriptedRng([10, 3, 4]), contexts=pool(pooled, hero, foe)
    )
    assert result == HIT_TEN
    assert refused == list(later)


def test_the_outcome_is_not_known_before_the_ac_is() -> None:
    def refused(ctx: Any) -> None:
        with pytest.raises(PhaseError):
            _ = ctx.roll.outcome
        ctx.roll.reroll()

    hero = a_hero()
    on(hero, "on_attack_rolled", refused)
    rng = ScriptedRng([3, 10, 3, 4])
    assert resolve_attack(hero, a_foe(), rng=rng) == HIT_TEN


@pytest.mark.parametrize("pooled", [False, True])
@pytest.mark.parametrize("advantage", [True, False])
@pytest.mark.parametrize(
    ("name", "act", "faces"),
    [
        ("on_declare_attack", lambda ctx: ctx.roll.replace(10), (3, 4)),
        ("on_declare_attack", lambda ctx: ctx.roll.floor(10), (2, 2, 3, 4)),
        ("on_declare_attack", lambda ctx: ctx.make_critical("x"), (9, 9, 1, 2, 3, 4)),
        (
            "on_declare_attack",
            lambda ctx: (ctx.forbid_advantage(), ctx.forbid_disadvantage()),
            (10, 3, 4),
        ),
        (
            "on_declare_attack",
            lambda ctx: (ctx.ignore_advantage("edge"), ctx.ignore_disadvantage("edge")),
            (10, 3, 4),
        ),
        ("on_attack_rolled", adding(9), (3, 3, 3, 4)),
        (MISS, lambda ctx: ctx.roll.replace(20), (3, 3, 1, 2, 3, 4)),
        (MISS, prowess, (3, 3, 3, 4)),
        (TAKEN, illusory, (10, 10)),
    ],
)
def test_the_next_attack_inherits_no_change(
    pooled: bool, advantage: bool, name: str, act: Act, faces: tuple[int, ...]
) -> None:
    """The second attack throws two dice of its own and misses at 3 + 6 = 9;
    the third hits at 10 + 6."""
    hero, foe = a_hero(), a_foe()
    on(foe if name == TAKEN else hero, name, in_turn(act))

    def edge(ctx: Any) -> None:
        (ctx.grant_advantage if advantage else ctx.impose_disadvantage)("edge")

    on(hero, "on_declare_attack", edge)
    contexts = pool(pooled, hero, foe)
    results = []
    for script in (faces, (3, 3), (10, 10, 3, 4)):
        rng = ScriptedRng(script)
        results.append(resolve_attack(hero, foe, rng=rng, contexts=contexts))
        assert rng.exhausted
    assert results[1:] == [AttackResult(Outcome.MISS, 0), HIT_TEN]


@pytest.mark.parametrize("pooled", [False, True])
@pytest.mark.parametrize(
    ("name", "act", "faces", "rolls"),
    [
        (HIT, nothing, (10, 3, 4), [(10, 16)]),
        (MISS, nothing, (3,), [(3, 9)]),
        ("on_attack_rolled", lambda ctx: ctx.roll.reroll(), (3, 5), [(3, 9), (5, 11)]),
        (MISS, adding(1), (3,), [(3, 9), (3, 10)]),
        (TAKEN, parry(2), (10,), [(10, 16), (10, 14)]),
    ],
)
def test_a_changed_roll_is_logged_again(
    pooled: bool,
    name: str,
    act: Act,
    faces: tuple[int, ...],
    rolls: list[tuple[int, int]],
) -> None:
    for level, expected in ((LogLevel.FULL, rolls), (LogLevel.SUMMARY, [])):
        hero, foe = a_hero(), a_foe()
        on(foe if name == TAKEN else hero, name, act)
        log = EventLog(level)
        resolve_attack(
            hero,
            foe,
            rng=ScriptedRng(faces),
            contexts=pool(pooled, hero, foe),
            log=log,
        )
        written = [record for record in log if record[0] == ATTACK_ROLL]
        assert written == [
            (ATTACK_ROLL, "Hero", "Foe", *roll, False, False) for roll in expected
        ]


# --- 5. Advantage forgone, forbidden and ignored ------------------------------

FOR: Final = ("test.keen", True)
ALSO_FOR: Final = ("test.guided", True)
AGAINST: Final = ("test.murk", False)
ALSO_AGAINST: Final = ("test.mire", False)


@pytest.mark.parametrize("taker_first", [True, False])
@pytest.mark.parametrize(
    "kind", [KINDS["attack"], KINDS["save"]], ids=["attack", "save"]
)
@pytest.mark.parametrize(
    ("given", "take", "edge"),
    [
        ((FOR,), lambda ctx: ctx.forbid_advantage(), 0),
        ((FOR, AGAINST), lambda ctx: ctx.forbid_advantage(), -1),
        ((AGAINST,), lambda ctx: ctx.forbid_disadvantage(), 0),
        ((FOR, AGAINST), lambda ctx: ctx.forbid_disadvantage(), 1),
        ((FOR,), lambda ctx: ctx.ignore_advantage("test.keen"), 0),
        ((FOR,), lambda ctx: ctx.ignore_advantage("test.keen's reason"), 0),
        ((FOR,), lambda ctx: ctx.ignore_advantage("test.guided"), 1),
        ((FOR, ALSO_FOR), lambda ctx: ctx.ignore_advantage("test.keen"), 1),
        ((FOR, AGAINST), lambda ctx: ctx.ignore_advantage("test.keen"), -1),
        ((AGAINST,), lambda ctx: ctx.ignore_disadvantage("test.murk"), 0),
        ((AGAINST,), lambda ctx: ctx.ignore_disadvantage("test.murk's reason"), 0),
        (
            (AGAINST, ALSO_AGAINST),
            lambda ctx: ctx.ignore_disadvantage("test.murk"),
            -1,
        ),
        ((FOR, AGAINST), lambda ctx: ctx.ignore_disadvantage("test.murk"), 1),
        # One word takes off its own side only.
        ((AGAINST,), lambda ctx: ctx.ignore_advantage("test.murk"), -1),
    ],
)
def test_taking_an_edge_away_does_not_depend_on_order(
    taker_first: bool,
    kind: Kind,
    given: tuple[tuple[str, bool], ...],
    take: Act,
    edge: int,
) -> None:
    """Of 4 and 16, Advantage keeps the 16, Disadvantage the 4, and neither
    never throws the second."""
    hero = a_hero()
    seen: list[int] = []
    if taker_first:
        on(hero, kind.before, take)
    for source, advantage in given:
        reason = f"{source}'s reason"

        def give(ctx: Any, advantage: bool = advantage, reason: str = reason) -> None:
            (ctx.grant_advantage if advantage else ctx.impose_disadvantage)(reason)

        on(hero, kind.before, give, source=source)
    if not taker_first:
        on(hero, kind.before, take)
    on(hero, kind.after, lambda ctx: seen.append(ctx.roll.natural))
    rng = ScriptedRng((4, 16) if edge else (4,))

    kind.roll(hero, rng)

    assert seen == [16 if edge > 0 else 4]
    assert rng.exhausted


@pytest.mark.parametrize(
    ("ignored", "near", "far", "faces"),
    [
        ((), True, True, (18, 10)),
        # Crossbow Expert, then Sharpshooter.
        ((CLOSE_COMBAT,), True, True, (18, 10)),
        ((LONG_RANGE,), True, True, (18, 10)),
        ((CLOSE_COMBAT, LONG_RANGE), True, True, (10,)),
        ((CLOSE_COMBAT,), True, False, (10,)),
        ((LONG_RANGE,), False, True, (10,)),
        ((LONG_RANGE,), True, False, (18, 10)),
        ((CLOSE_COMBAT,), False, True, (18, 10)),
    ],
)
def test_close_combat_and_long_range_are_two_disadvantages(
    ignored: tuple[str, ...], near: bool, far: bool, faces: tuple[int, ...]
) -> None:
    """A longbow at 200 or 100 feet, past its normal 150 or not: the 10 is kept
    and hits for 5 + 3."""
    hero = creature("Hero", dexterity=16, weapon=LONGBOW)
    target = creature("Target", cell=40 if far else 20)
    world = World()
    world.seat(hero, "heroes")
    world.seat(target, "monsters")
    if near:
        world.seat(creature("Foe", cell=1), "monsters")
    sources: list[tuple[str, ...]] = []
    for reason in ignored:
        on(hero, "on_declare_attack", ignoring(reason))
    on(
        hero,
        "on_declare_attack",
        lambda ctx: sources.append(ctx.disadvantage_sources),
    )
    rng = ScriptedRng([*faces, 5])

    result = resolve_attack(hero, target, rng=rng, world=world)

    assert result == AttackResult(Outcome.HIT, 8)
    assert rng.exhausted
    imposed = [CLOSE_COMBAT] * near + [LONG_RANGE] * far
    assert sources == [tuple(f"engine.attack: {reason}" for reason in imposed)]


# --- 6. A forced save, per target ---------------------------------------------


def test_a_forced_save_is_given_to_one_target_of_several() -> None:
    """Three goblins of one name: the first keeps 16 of 4 and 16, the second 4,
    and the third throws one die."""
    caster = creature("Caster")
    goblins = [creature("Goblin") for _ in range(3)]
    seen: list[tuple[object, ...]] = []
    for goblin in goblins:
        on(
            goblin,
            "on_saving_throw",
            lambda ctx: seen.append((ctx.advantage_sources, ctx.disadvantage_sources)),
        )

    def favour(ctx: Any) -> None:
        ctx.grant_advantage(goblins[0], "Careful")
        ctx.impose_disadvantage(goblins[1], "Heightened")

    on(caster, "on_forced_save", favour, source="test.metamagic")
    rng = ScriptedRng([4, 16, 4, 16, 10])

    results = force_save(caster, goblins, ability=DEX, dc=15, rng=rng)

    assert [result.total for result in results] == [16, 4, 10]
    assert seen == [
        (("test.metamagic: Careful",), ()),
        ((), ("test.metamagic: Heightened",)),
        ((), ()),
    ]
    assert rng.exhausted


@pytest.mark.parametrize(
    "act",
    [
        lambda ctx: ctx.grant_advantage("own"),
        lambda ctx: ctx.forbid_disadvantage(),
        lambda ctx: ctx.ignore_disadvantage("test.metamagic"),
        lambda ctx: ctx.ignore_disadvantage("Heightened"),
    ],
)
def test_the_target_answers_what_the_imposer_gave(act: Act) -> None:
    caster, goblin = creature("Caster"), creature("Goblin")
    on(
        caster,
        "on_forced_save",
        lambda ctx: ctx.impose_disadvantage(goblin, "Heightened"),
        source="test.metamagic",
    )
    on(goblin, "on_saving_throw", act)
    rng = ScriptedRng([10])
    force_save(caster, [goblin], ability=DEX, dc=15, rng=rng)
    assert rng.exhausted


def test_a_favour_is_for_a_target_of_the_save() -> None:
    """A creature equal to a target in every value is still another creature."""
    target, twin = FakeCreature("Goblin"), FakeCreature("Goblin")
    assert target == twin
    ctx = ForcedSaveContext(
        creature=FakeCreature("Caster"), targets=(target,), ability=DEX, dc=15
    )
    ctx.stamp("test.metamagic", Phase.NORMAL)
    with pytest.raises(ValueError, match="Goblin"):
        ctx.grant_advantage(twin, "Careful")
    with pytest.raises(ValueError, match="Goblin"):
        ctx.impose_disadvantage(twin, "Heightened")
    ctx.grant_advantage(target, "Careful")
    (favour,) = ctx.favours
    assert favour.target is target


# --- 7. Declared failures -----------------------------------------------------


@pytest.mark.parametrize("condition", [Paralyzed, Petrified, Stunned, Unconscious])
@pytest.mark.parametrize(
    ("ability", "outcome"),
    [(STR, FAILURE), (DEX, FAILURE), (CON, SUCCESS), (Ability.WISDOM, SUCCESS)],
)
def test_the_helpless_fail_strength_and_dexterity_saves(
    condition: type[Effect], ability: Ability, outcome: SaveOutcome
) -> None:
    hero = a_hero()
    hero.effects.apply(condition(hero))
    result = saving_throw(hero, ability=ability, dc=5, rng=ScriptedRng([20]))
    assert result.outcome is outcome
    # The roll stands beside the declaration.
    assert result.total == 20 + hero.modifier(ability)


@pytest.mark.parametrize(
    ("condition", "lost"), [(Blinded, Sense.SIGHT), (Deafened, Sense.HEARING)]
)
@pytest.mark.parametrize("requires", [Sense.SIGHT, Sense.HEARING, None])
def test_a_check_fails_without_the_sense_it_requires(
    condition: type[Effect], lost: Sense, requires: Sense | None
) -> None:
    """20 + 0 + nothing against DC 5."""
    hero = creature("Hero")
    hero.effects.apply(condition(hero))
    result = ability_check(
        hero,
        Ability.WISDOM,
        skill="perception",
        dc=5,
        rng=ScriptedRng([20]),
        requires=requires,
    )
    assert result == CheckResult(requires is not lost, 20)


@pytest.mark.parametrize("success_first", [True, False])
@pytest.mark.parametrize("face", [2, 20])
def test_a_declared_success_beats_a_declared_failure(
    success_first: bool, face: int
) -> None:
    acts: list[Act] = [lambda ctx: ctx.succeed("yes"), lambda ctx: ctx.fail("no")]
    if not success_first:
        acts.reverse()
    hero = a_hero()
    seen: list[tuple[object, ...]] = []

    def note(ctx: Any) -> None:
        seen.append((ctx.succeeded, ctx.failed, ctx.forced_success, ctx.forced_failure))

    for name in ("on_check_resolved", "on_save_resolved"):
        for act in (*acts, note):
            on(hero, name, act)

    save = saving_throw(hero, ability=DEX, dc=15, rng=ScriptedRng([face]))
    check = ability_check(hero, DEX, skill="", dc=15, rng=ScriptedRng([face]))
    assert save.outcome is SUCCESS
    assert save.forced_by == ("test.probe: yes",)
    assert check.succeeded
    assert seen == [(True, False, True, False)] * 2


@pytest.mark.parametrize("declared", [True, False])
def test_a_late_handler_spends_nothing_on_a_declared_failure(declared: bool) -> None:
    """A reroll helps 4 + 3 = 7, to 15 + 3 = 18, and never a declaration."""
    hero = a_hero()
    spent: list[bool] = []

    def spend(ctx: Any) -> None:
        if ctx.failed and not ctx.forced_failure:
            ctx.roll.reroll()
            spent.append(True)

    # PHASE: asks whether any handler declared a failure, so it follows them.
    on(hero, "on_save_resolved", spend, phase=Phase.LATE)
    if declared:
        on(hero, "on_save_resolved", lambda ctx: ctx.fail("test"))
    rng = ScriptedRng([4] if declared else [4, 15])
    result = saving_throw(hero, ability=DEX, dc=15, rng=rng)
    assert (result.outcome, result.total) == (
        (FAILURE, 7) if declared else (SUCCESS, 18)
    )
    assert spent == ([] if declared else [True])
    assert rng.exhausted


def test_a_condition_declares_its_failure_before_a_feature_answers() -> None:
    """The feature is attached first, and still sees the failure."""
    hero = a_hero()
    seen: list[bool] = []
    on(hero, "on_save_resolved", lambda ctx: seen.append(ctx.forced_failure))
    hero.effects.apply(Stunned(hero))
    saving_throw(hero, ability=DEX, dc=5, rng=ScriptedRng([20]))
    assert seen == [True]


# --- 8. Half damage, changed --------------------------------------------------


def evasion(ctx: Any) -> None:
    ctx.take_none_on_success("Evasion")
    ctx.take_half_on_failure("Evasion")


def shield_master(ctx: Any) -> None:
    ctx.take_none_on_success("Shield Master")


@pytest.mark.parametrize(
    ("act", "on_success", "on_failure"),
    [(nothing, HALF, ALL), (evasion, NONE, HALF), (shield_master, NONE, ALL)],
)
@pytest.mark.parametrize("act_first", [True, False])
@pytest.mark.parametrize(
    ("change", "face", "succeeds"),
    [
        # 12 + 3 = 15, 11 + 3 = 14, and each moved by 1.
        (nothing, 12, True),
        (nothing, 11, False),
        (adding(1), 11, True),
        (lambda ctx: ctx.roll.subtract(flat=1), 12, False),
        (lambda ctx: ctx.succeed("test"), 11, True),
        (lambda ctx: ctx.fail("test"), 12, False),
    ],
)
def test_the_share_of_the_damage_follows_the_save(
    act: Act,
    on_success: DamageShare,
    on_failure: DamageShare,
    act_first: bool,
    change: Act,
    face: int,
    succeeds: bool,
) -> None:
    hero = a_hero()
    for one in (act, change) if act_first else (change, act):
        on(hero, "on_save_resolved", one)
    result = saving_throw(
        hero, ability=DEX, dc=15, rng=ScriptedRng([face]), halves_damage=True
    )
    assert result.outcome is (SUCCESS if succeeds else FAILURE)
    assert result.damage_share is (on_success if succeeds else on_failure)


def test_a_save_that_halves_nothing_has_no_share() -> None:
    hero = a_hero()
    shares: list[object] = []

    def refused(ctx: Any) -> None:
        with pytest.raises(ValueError):
            ctx.take_none_on_success("Evasion")
        with pytest.raises(ValueError):
            ctx.take_half_on_failure("Evasion")
        shares.append(ctx.damage_share)

    on(hero, "on_save_resolved", refused)
    result = saving_throw(hero, ability=DEX, dc=15, rng=ScriptedRng([12]))
    assert result.damage_share is None
    assert shares == [None]


@pytest.mark.parametrize(
    ("share", "dealt", "dispatched"), [(NONE, 0, 0), (HALF, 9 // 2, 1), (ALL, 9, 1)]
)
def test_no_damage_is_no_instance_of_damage(
    share: DamageShare, dealt: int, dispatched: int
) -> None:
    hero = a_hero()
    seen: list[object] = []
    on(hero, "on_incoming_damage", seen.append)
    assert save_for_half(hero, {FIRE: 9}, rng=ScriptedRng([]), share=share) == dealt
    assert hero.hp == 60 - dealt
    assert len(seen) == dispatched


@pytest.mark.parametrize(
    ("act", "face", "dealt"),
    [
        # 2d6 (4 + 4) + 1 = 9 against DC 13: 10 + 3 makes it and 9 + 3 does not.
        (nothing, 10, 4),
        (nothing, 9, 9),
        (evasion, 10, 0),
        (evasion, 9, 4),
        (shield_master, 10, 0),
        (shield_master, 9, 9),
    ],
)
def test_a_dummys_routine_deals_the_share_the_save_left(
    act: Act, face: int, dealt: int
) -> None:
    breath = DummyAttack(None, Dice(2, 6), FIRE, flat=1, save=DEX)
    dummy = TargetDummy(
        DummySpec(save_dc=13, damage_per_round=(breath,)),
        name="Dummy",
        position=Cell(1, 0),
    )
    hero = a_hero()
    world = World()
    world.seat(dummy, "monsters")
    world.seat(hero, "heroes")
    dummy.economy.turn_started(dummy.speed_ft)
    on(hero, "on_save_resolved", act)
    rng = ScriptedRng([face, 4, 4])

    assert Routine(dummy, world=world).execute(rng=rng) == dealt
    assert hero.hp == 60 - dealt
    assert rng.exhausted
