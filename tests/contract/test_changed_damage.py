"""Damage already in the bag: changed, rolled again, pierced, or absorbed.

The hero has Strength 16 (+3) at level 5 (+3 proficiency) and a greatsword: a
natural 10 hits AC 15 for 2d6 + 3 Slashing, a natural 2 misses. Every creature
has 60 hit points where a case names none, and `FLAME` is a 1d6 Fire rider.

Sources: XPHB (2024) "Damage and Healing", "Dropping to 0 Hit Points"; Feats,
"Great Weapon Fighting", "Heavy Armor Master", "Healer", "Piercer", "Savage
Attacker", "Tavern Brawler", "Unarmed Fighting"; Classes, Barbarian "Relentless
Rage", Cleric "Supreme Healing", Wizard "Arcane Ward", "Overchannel"; ROADMAP
`w3s`; `docs/decisions.md` § w3s.
"""

from collections.abc import Callable, Mapping
from typing import Any, Final

import pytest

from dndsim.core.errors import EconomyError, FeatureContractError, PhaseError
from dndsim.core.rng import MersenneRng, ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ResourcePool, ResourceSpec
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.engine.attack import (
    FRESH,
    AttackContexts,
    PooledContexts,
    resolve_attack,
)
from dndsim.engine.damage import resolve_damage
from dndsim.engine.healing import heal
from dndsim.engine.saves import save_for_half
from dndsim.hooks import contexts as context_classes
from dndsim.hooks.contexts import Bypass
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase, hook_named
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import DamageShare, DamageType
from interaction_fixtures import (
    Flaming,
    Halves,
    Immune,
    Resists,
    Unseen,
    Vulnerable,
    creature,
    rage,
    sneak,
)
from weapon_fixtures import DAGGER, GREATSWORD, RAPIER

SLASHING: Final = DamageType.SLASHING
PIERCING: Final = DamageType.PIERCING
BLUDGEONING: Final = DamageType.BLUDGEONING
FIRE: Final = DamageType.FIRE
POISON: Final = DamageType.POISON
RADIANT: Final = DamageType.RADIANT
BPS: Final = frozenset({BLUDGEONING, PIERCING, SLASHING})

Act = Callable[[Any], object]
Amounts = Mapping[DamageType, int]
case = pytest.param

# --- Probes and creatures -----------------------------------------------------


def probe(name: str, act: Act, phase: Phase) -> type[HookSource]:
    """A source that runs `act` on the hook `name`."""

    def run(self: HookSource, ctx: Any) -> R:
        act(ctx)
        return R.APPLIED

    # A handler must name its hook's own context class.
    run.__annotations__["ctx"] = getattr(context_classes, hook_named(name).context)
    body = {"ID": "test.probe", "run": hook(name, phase=phase)(run)}
    return type("Probe", (HookSource,), body)


def on(owner: Creature, name: str, *acts: Act, phase: Phase = Phase.NORMAL) -> None:
    """Attach one source to `owner` per act, each run on the hook `name`."""
    for act in acts:
        owner.attach(probe(name, act, phase)(owner))


def once(act: Act) -> Act:
    """`act` on the first dispatch, and nothing after."""
    left = [act]
    return lambda ctx: left.pop()(ctx) if left else None


def a_hero(*, strength: int = 16, flaming: bool = False) -> Creature:
    hero = creature("Hero", strength=strength, weapon=GREATSWORD)
    if flaming:
        hero.attach(Flaming(hero))
    return hero


def a_foe(*, player_character: bool = False) -> Creature:
    return creature("Foe", cell=1, player_character=player_character)


def watch(foe: Creature) -> list[dict[DamageType, int]]:
    """The damage per type each event brings to `foe`, before its defences."""
    seen: list[dict[DamageType, int]] = []
    on(foe, "on_incoming_damage", lambda ctx: seen.append(dict(ctx.amounts)))
    return seen


def strike(
    hero: Creature,
    foe: Creature,
    *faces: int,
    weapon: Weapon | None = None,
    contexts: AttackContexts = FRESH,
) -> int:
    """The damage of one attack that draws exactly `faces`."""
    rng = ScriptedRng(faces)
    result = resolve_attack(hero, foe, rng=rng, weapon=weapon, contexts=contexts)
    assert rng.exhausted
    return result.damage_dealt


def deal(foe: Creature, amounts: Amounts, *faces: int) -> int:
    """`resolve_damage()` of `amounts`, drawing exactly `faces`."""
    rng = ScriptedRng(faces)
    total = resolve_damage(foe, amounts, rng=rng)
    assert rng.exhausted
    return total


# --- 1. The parts, before the throw -------------------------------------------


@pytest.mark.parametrize(
    ("doubles", "faces", "expected"),
    [
        # Piercer, "roll one additional damage die": 4d6 (10) + 3 + 1d6 (6) + 2.
        case(False, (20, 1, 2, 3, 4, 6), 21, id="single"),
        # The default doubles it, and still not the 2: 10 + 3 + 6 + 5 + 2.
        case(True, (20, 1, 2, 3, 4, 6, 5), 26, id="doubled"),
        # Off a Critical Hit both are one die: 3 + 4 + 3 + 6 + 2.
        case(False, (10, 3, 4, 6), 18, id="no crit"),
    ],
)
def test_a_part_can_keep_its_dice_single_on_a_critical_hit(
    doubles: bool, faces: tuple[int, ...], expected: int
) -> None:
    hero = a_hero()
    on(
        hero,
        "on_damage_roll",
        lambda ctx: ctx.damage.add(dice="1d6", flat=2, doubles=doubles),
    )
    assert strike(hero, a_foe(), *faces) == expected


@pytest.mark.parametrize("last", [False, True], ids=["before riders", "after riders"])
def test_retyping_the_attack_takes_every_part_that_inherits_its_type(
    last: bool,
) -> None:
    """Rapier 5 + 3, Rage 2 and Sneak Attack 1 + 2 + 3: 16 Radiant; the 4 Fire
    says its own type. Advantage throws two d20s."""
    hero = creature("Hero", strength=16, ac=None, weapon=RAPIER)
    hero.attach(Unseen(hero))
    if not last:
        on(hero, "on_hit", lambda ctx: ctx.damage.retype(RADIANT))
    sneak(hero)
    hero.attach(Flaming(hero))
    rage(hero)
    if last:
        on(hero, "on_damage_roll", lambda ctx: ctx.damage.retype(RADIANT))
    foe = a_foe()
    seen = watch(foe)
    assert strike(hero, foe, 10, 10, 5, 1, 2, 3, 4) == 20
    assert seen == [{RADIANT: 16, FIRE: 4}]


@pytest.mark.parametrize(
    ("index", "expected"),
    [(0, {RADIANT: 10, FIRE: 5}), (1, {SLASHING: 10, RADIANT: 5})],
    ids=["weapon", "rider"],
)
def test_retyping_one_part_leaves_the_others(index: int, expected: Amounts) -> None:
    """3 + 4 + 3 from the weapon and 5 from the rider."""
    hero, foe = a_hero(flaming=True), a_foe()
    seen = watch(foe)
    types: list[frozenset[DamageType]] = []

    def act(ctx: Any) -> None:
        ctx.damage.retype(RADIANT, ctx.damage.parts[index])
        types.append(ctx.damage.types)

    on(hero, "on_damage_roll", act)
    strike(hero, foe, 10, 3, 4, 5)
    assert seen == [expected]
    assert types == [frozenset(expected)]


@pytest.mark.parametrize(
    ("strength", "replaced", "faces", "expected"),
    [
        case(16, False, (10,), 4, id="normal: 1 + 3"),
        case(16, True, (10, 5), 8, id="1d6 + 3"),
        case(16, True, (20, 5, 6), 14, id="critical: 2d6 + 3"),
        case(10, True, (12, 5), 5, id="1d6 + 0"),
    ],
)
def test_the_weapons_damage_is_replaced_and_the_modifier_kept(
    strength: int, replaced: bool, faces: tuple[int, ...], expected: int
) -> None:
    """Unarmed Fighting: "1d6 plus your Strength modifier instead of the normal
    damage of an Unarmed Strike"."""
    hero, foe = a_hero(strength=strength), a_foe()
    seen = watch(foe)
    if replaced:
        on(
            hero,
            "on_damage_roll",
            lambda ctx: ctx.damage.replace(ctx.damage.weapon, dice="1d6"),
        )
    assert strike(hero, foe, *faces, weapon=UNARMED_STRIKE) == expected
    assert seen == [{BLUDGEONING: expected}]


def test_a_replacement_must_deal_something_and_replace_what_is_there() -> None:
    """The weapon becomes 1d8 + 1: 5 + 1 = 6."""

    def act(ctx: Any) -> None:
        old = ctx.damage.weapon
        with pytest.raises(ValueError):
            ctx.damage.replace(old)
        new = ctx.damage.replace(old, dice="1d8", flat=1)
        assert ctx.damage.weapon is new
        with pytest.raises(ValueError):
            ctx.damage.replace(old, flat=9)

    hero = a_hero()
    on(hero, "on_damage_roll", act)
    assert strike(hero, a_foe(), 10, 5) == 6


def whole(ctx: Any) -> None:
    ctx.damage.multiply(2)


def weapon_only(ctx: Any) -> None:
    ctx.damage.multiply(2, ctx.damage.weapon)


@pytest.mark.parametrize(
    ("acts", "expected"),
    [
        case((whole,), 30, id="whole: (10 + 5) * 2"),
        case((weapon_only,), 25, id="part: 10 * 2 + 5"),
        case((whole, whole), 60, id="twice: 15 * 4"),
        case((weapon_only, weapon_only), 45, id="part twice: 10 * 4 + 5"),
        case((whole, weapon_only), 50, id="both: (10 * 2 + 5) * 2"),
    ],
)
def test_damage_is_multiplied_with_what_is_added_after(
    acts: tuple[Act, ...], expected: int
) -> None:
    """3 + 4 + 3 = 10 from the weapon, and a later rider of 5."""
    hero = a_hero()
    on(hero, "on_hit", *acts)
    on(hero, "on_damage_roll", lambda ctx: ctx.damage.add(dice="1d6"))
    assert strike(hero, a_foe(), 10, 3, 4, 5) == expected


def test_doubled_damage_is_doubled_on_a_crit_and_before_a_reduction() -> None:
    """(1 + 2 + 3 + 4 + 3) * 2 = 26, less 3; doubling last would make 20."""
    hero, foe = a_hero(), a_foe()
    on(hero, "on_hit", whole)
    on(foe, "on_incoming_damage", lambda ctx: ctx.reduce(flat=3))
    assert strike(hero, foe, 20, 1, 2, 3, 4) == 23


@pytest.mark.parametrize("factor", [1, 0, -2])
def test_a_factor_below_two_is_refused(factor: int) -> None:
    def act(ctx: Any) -> None:
        with pytest.raises(ValueError):
            ctx.damage.multiply(factor)
        with pytest.raises(ValueError):
            ctx.damage.multiply(factor, ctx.damage.weapon)

    hero = a_hero()
    on(hero, "on_hit", act)
    assert strike(hero, a_foe(), 10, 3, 4) == 10


# --- 2. How the dice are read -------------------------------------------------


def floor_3(ctx: Any) -> None:
    ctx.damage.floor_dice(3)


def reroll_1(ctx: Any) -> None:
    ctx.damage.reroll_dice(1)


def maximise(ctx: Any) -> None:
    ctx.damage.maximise_dice()


@pytest.mark.parametrize(
    ("acts", "faces", "expected"),
    [
        # Great Weapon Fighting, "treat any 1 or 2 on a damage die as a 3".
        case((floor_3,), (10, 1, 2, 1), 12, id="floor: 3 + 3 + 3 + 3"),
        case((floor_3,), (10, 3, 6, 4), 16, id="floor: 3 + 6 + 3 + 4"),
        # Tavern Brawler, "reroll ... if it rolls a 1, and you must use the new
        # roll": 1 -> 5, 2 stands, and the rider's 1 -> 1 is not thrown again.
        case((reroll_1,), (10, 1, 5, 2, 1, 1), 11, id="reroll: 5 + 2 + 3 + 1"),
        # Both, either way round: 1 -> 2 -> 3, 2 -> 3, 4.
        case((floor_3, reroll_1), (10, 1, 2, 2, 4), 13, id="floor, reroll"),
        case((reroll_1, floor_3), (10, 1, 2, 2, 4), 13, id="reroll, floor"),
        # Overchannel, "maximum damage": 6 + 6 + 3 + 6; critical, 24 + 3 + 12.
        case((maximise,), (10,), 21, id="maximise"),
        case((maximise,), (20,), 39, id="maximise a crit"),
        case((maximise, reroll_1), (10,), 21, id="maximise, reroll"),
    ],
)
def test_a_rule_holds_for_every_die_in_the_bag(
    acts: tuple[Act, ...], faces: tuple[int, ...], expected: int
) -> None:
    """2d6 + 3, and a 1d6 rider added after the rule was given."""
    hero = a_hero()
    on(hero, "on_hit", *acts)
    on(hero, "on_damage_roll", lambda ctx: ctx.damage.add(dice="1d6"))
    assert strike(hero, a_foe(), *faces) == expected


@pytest.mark.parametrize(
    ("act", "faces", "expected"),
    [
        # "Instead of restoring 2d6 ... you restore 12", and 4 for the d4.
        case(lambda ctx: ctx.healing.maximise_dice(), (), 17, id="maximise"),
        # Healer: 1 -> 1 stands, 4, and the d4's 1 -> 2.
        case(lambda ctx: ctx.healing.reroll_dice(1), (1, 1, 4, 1, 2), 8, id="reroll"),
        case(lambda ctx: ctx.healing.floor_dice(3), (1, 5, 2), 12, id="floor"),
        case(lambda ctx: None, (1, 5, 2), 9, id="as rolled"),
    ],
)
def test_a_healing_die_is_read_by_the_same_rules(
    act: Act, faces: tuple[int, ...], expected: int
) -> None:
    """2d6 + 1, and a 1d4 added after the rule was given."""
    patient = a_foe()
    patient.hp = 10
    on(patient, "on_heal", act, lambda ctx: ctx.healing.add(dice="1d4"))
    rng = ScriptedRng(faces)
    assert heal(patient, rng=rng, dice="2d6", flat=1) == expected
    assert patient.hp == 10 + expected
    assert rng.exhausted


# --- 3. The dice on the table -------------------------------------------------


@pytest.mark.parametrize(
    ("face", "expected"),
    [(10, ["roll", "rolled", "incoming"]), (2, ["incoming"])],
    ids=["hit", "miss"],
)
def test_the_rolled_dice_are_shown_between_the_throw_and_the_target(
    face: int, expected: list[str]
) -> None:
    hero, foe = a_hero(), a_foe()
    seen: list[str] = []
    on(hero, "on_miss", lambda ctx: ctx.damage.add(dice="2d6", flat=3))
    on(hero, "on_damage_roll", lambda ctx: seen.append("roll"))
    on(hero, "on_damage_rolled", lambda ctx: seen.append("rolled"))
    on(foe, "on_incoming_damage", lambda ctx: seen.append("incoming"))
    assert strike(hero, foe, face, 3, 4) == 10
    assert seen == expected


@pytest.mark.parametrize("phase", [Phase.EARLY, Phase.FINAL])
def test_thrown_dice_cannot_be_vetoed(phase: Phase) -> None:
    hero = a_hero()
    # PHASE: a veto is only heard from the EARLY and FINAL bands.
    on(hero, "on_damage_rolled", lambda ctx: ctx.veto("no"), phase=phase)
    with pytest.raises(FeatureContractError):
        resolve_attack(hero, a_foe(), rng=ScriptedRng((10, 3, 4)))


def reroll_first(ctx: Any) -> None:
    ctx.thrown.reroll(ctx.thrown.dice[0])


def weapon_twice(ctx: Any) -> None:
    ctx.thrown.roll_twice(ctx.thrown.weapon)


@pytest.mark.parametrize(
    ("acts", "faces", "shown", "expected"),
    [
        # Piercer: "you must use the new roll".
        case((reroll_first,), (10, 6, 4, 5, 1), (1, 4, 5), 13, id="lower"),
        case((reroll_first,), (10, 1, 4, 5, 6), (6, 4, 5), 18, id="higher"),
        # Savage Attacker, "use either roll": the total decides, not each die,
        # and the rider's 5 is thrown once.
        case((weapon_twice,), (10, 3, 4, 5, 5, 1), (3, 4, 5), 15, id="first of two"),
        case((weapon_twice,), (10, 6, 1, 5, 4, 5), (4, 5, 5), 17, id="second of two"),
        # 4d6 (10) or 4d6 (14), and the rider's 5 + 5.
        case(
            (weapon_twice,),
            (20, 1, 2, 3, 4, 5, 5, 6, 6, 1, 1),
            (6, 6, 1, 1, 5, 5),
            27,
            id="all the crit's dice",
        ),
        # 6 -> 1 leaves 1 + 4 = 5, which 3 + 3 = 6 then beats.
        case(
            (reroll_first, weapon_twice),
            (10, 6, 4, 5, 1, 3, 3),
            (3, 3, 5),
            14,
            id="the next handler starts from the change",
        ),
    ],
)
def test_thrown_dice_are_rolled_again(
    acts: tuple[Act, ...], faces: tuple[int, ...], shown: tuple[int, ...], expected: int
) -> None:
    """2d6 + 3 and the rider's 1d6; `shown` is what the last handler sees."""
    hero = a_hero(flaming=True)
    seen: list[tuple[int, ...]] = []
    on(
        hero,
        "on_damage_rolled",
        *acts,
        lambda ctx: seen.append(tuple(die.face for die in ctx.thrown.dice)),
    )
    assert strike(hero, a_foe(), *faces) == expected
    assert seen == [shown]


@pytest.mark.parametrize(
    ("act", "faces", "expected"),
    [
        # 6 -> 1, which counts as 3: 3 + 4 + 3.
        case(reroll_first, (10, 6, 4, 1), 10, id="reroll"),
        # 3 + 3 = 6 against 5 + 3 = 8, though 1 + 2 and 5 + 1 were thrown.
        case(weapon_twice, (10, 1, 2, 5, 1), 11, id="roll twice"),
    ],
)
def test_a_floor_holds_for_a_die_rolled_again(
    act: Act, faces: tuple[int, ...], expected: int
) -> None:
    hero = a_hero()
    on(hero, "on_hit", floor_3)
    on(hero, "on_damage_rolled", act)
    assert strike(hero, a_foe(), *faces) == expected


def test_nothing_changes_once_its_event_is_over() -> None:
    """The bag is settled when the dice are thrown, the throw when it is dealt:
    3 + 4 + 3 = 10."""
    hero = a_hero()
    bags: list[Any] = []
    throws: list[Any] = []

    def settled(ctx: Any) -> None:
        throws.append(ctx.thrown)
        bag = bags[0]
        changes: tuple[Callable[[], object], ...] = (
            lambda: bag.add(flat=1),
            lambda: bag.retype(FIRE),
            lambda: bag.replace(bag.weapon, flat=1),
            lambda: bag.multiply(2),
            lambda: bag.floor_dice(3),
            lambda: bag.reroll_dice(1),
            lambda: bag.maximise_dice(),
            lambda: bag.ignore_resistance(SLASHING),
            lambda: bag.ignore_immunity(SLASHING),
        )
        for change in changes:
            with pytest.raises(PhaseError):
                change()

    on(hero, "on_damage_roll", lambda ctx: bags.append(ctx.damage))
    on(hero, "on_damage_rolled", settled)
    assert strike(hero, a_foe(), 10, 3, 4) == 10
    thrown = throws[0]
    with pytest.raises(PhaseError):
        thrown.reroll(thrown.dice[0])
    with pytest.raises(PhaseError):
        thrown.roll_twice(thrown.weapon)


@pytest.mark.parametrize("change", [None, whole, floor_3, weapon_only])
def test_listening_alone_changes_nothing(change: Act | None) -> None:
    """The same damage, and the same die next, over 40 attacks of one stream."""
    runs = []
    for listens in (False, True):
        hero, foe = a_hero(flaming=True), a_foe()
        seen = watch(foe)
        if change is not None:
            on(hero, "on_hit", change)
        if listens:
            on(hero, "on_damage_rolled", lambda ctx: ctx.thrown.dice)
        rng = MersenneRng(20)
        for _ in range(40):
            resolve_attack(hero, foe, rng=rng)
        runs.append((seen, rng.roll(1000)))
    assert runs[0] == runs[1]


# --- 4. The next attack from the same pool ------------------------------------


@pytest.mark.parametrize("natural", [10, 2], ids=["hit", "miss"])
@pytest.mark.parametrize(
    ("act", "faces", "expected"),
    [
        case(lambda bag: None, (3, 4, 5), 5, id="none: 10 // 2"),
        case(lambda bag: bag.retype(RADIANT), (3, 4, 5), 10, id="retype"),
        case(
            lambda bag: bag.retype(RADIANT, bag.parts[0]), (3, 4, 5), 10, id="one part"
        ),
        # (3 + 4 + 3 + 6) // 2.
        case(lambda bag: bag.add(dice="1d6", doubles=False), (3, 4, 5, 6), 8, id="add"),
        # (4 + 3) // 2.
        case(
            lambda bag: bag.replace(bag.parts[0], dice="1d6", flat=3),
            (4, 5),
            3,
            id="replace",
        ),
        case(lambda bag: bag.multiply(2), (3, 4, 5), 10, id="multiply"),
        case(
            lambda bag: bag.multiply(2, bag.parts[0]), (3, 4, 5), 10, id="multiply one"
        ),
        # (5 + 5 + 3) // 2, (6 + 4 + 3) // 2, (6 + 6 + 3) // 2.
        case(lambda bag: bag.floor_dice(5), (3, 4, 5), 6, id="floor"),
        case(lambda bag: bag.reroll_dice(1), (1, 6, 4, 5), 6, id="reroll"),
        case(lambda bag: bag.maximise_dice(), (), 7, id="maximise"),
        case(
            lambda bag: bag.ignore_resistance(SLASHING), (3, 4, 5), 10, id="resistance"
        ),
        # 10 // 2 and the rider's 5.
        case(lambda bag: bag.ignore_immunity(FIRE), (3, 4, 5), 10, id="immunity"),
    ],
)
def test_what_one_attack_changed_does_not_reach_the_next(
    natural: int, act: Act, faces: tuple[int, ...], expected: int
) -> None:
    """A foe that resists Slashing and is immune to Fire takes 2d6 + 3 Slashing
    and 1d6 Fire, hit or miss. The second attack is 1 + 2 + 3 and 4: 6 // 2."""
    hero, foe = a_hero(), a_foe()
    foe.attach(Resists(foe, SLASHING))
    foe.attach(Immune(foe, FIRE))
    seen = watch(foe)

    def rider(ctx: Any) -> None:
        ctx.damage.add(dice="1d6", damage_type=FIRE)

    if natural == 2:
        on(hero, "on_miss", lambda ctx: ctx.damage.add(dice="2d6", flat=3))
    name = "on_hit" if natural == 10 else "on_miss"
    on(hero, name, rider, once(lambda ctx: act(ctx.damage)))
    pool = PooledContexts(foe, hero, DAGGER)
    assert strike(hero, foe, natural, *faces, contexts=pool) == expected
    assert strike(hero, foe, natural, 1, 2, 4, contexts=pool) == 3
    assert seen[1] == {SLASHING: 6, FIRE: 4}


# --- 5. Damage that ignores a defence -----------------------------------------


def ignoring(
    resistance: tuple[DamageType, ...] = (), immunity: tuple[DamageType, ...] = ()
) -> Act:
    def act(ctx: Any) -> None:
        if resistance:
            ctx.damage.ignore_resistance(*resistance)
        if immunity:
            ctx.damage.ignore_immunity(*immunity)

    return act


@pytest.mark.parametrize(
    ("defences", "act", "expected"),
    [
        # 10 Slashing and 5 Fire: 5 + 2, then each type let through by name.
        case((Resists,), ignoring(), 7, id="resisted"),
        case((Resists,), ignoring((SLASHING,)), 12, id="one type"),
        case((Resists,), ignoring((FIRE,)), 10, id="the other type"),
        case((Resists,), ignoring((SLASHING, FIRE)), 15, id="both types"),
        case((Immune,), ignoring(), 0, id="immune"),
        case((Immune,), ignoring((), (SLASHING,)), 10, id="immunity"),
        # Neither stands in for the other.
        case((Immune,), ignoring((SLASHING, FIRE)), 0, id="resistance is not immunity"),
        case(
            (Resists,), ignoring((), (SLASHING, FIRE)), 7, id="immunity is not either"
        ),
        case(
            (Resists, Immune), ignoring((), (SLASHING,)), 5, id="resisted once let in"
        ),
        case((Resists, Immune), ignoring((SLASHING,), (SLASHING,)), 10, id="both"),
        # Vulnerability still applies: 10 * 2 + 5 // 2 * 2.
        case((Resists, Vulnerable), ignoring((SLASHING,)), 24, id="vulnerable"),
    ],
)
def test_a_defence_is_ignored_by_kind_and_by_type(
    defences: tuple[Callable[[Creature, DamageType], HookSource], ...],
    act: Act,
    expected: int,
) -> None:
    hero, foe = a_hero(flaming=True), a_foe()
    for defence in defences:
        foe.attach(defence(foe, SLASHING))
        foe.attach(defence(foe, FIRE))
    on(hero, "on_damage_roll", act)
    assert strike(hero, foe, 10, 3, 4, 5) == expected


@pytest.mark.parametrize(("act", "expected"), [(ignoring(), 2), (ignoring((FIRE,)), 5)])
def test_damage_on_a_miss_can_ignore_resistance(act: Act, expected: int) -> None:
    """5 Fire, or 5 // 2 where it is resisted."""
    hero, foe = a_hero(), a_foe()
    foe.attach(Resists(foe, FIRE))
    on(hero, "on_miss", lambda ctx: ctx.damage.add(flat=5, damage_type=FIRE), act)
    assert strike(hero, foe, 2) == expected


@pytest.mark.parametrize(
    ("share", "bypass", "expected"),
    [
        (DamageShare.HALF, Bypass(), 2),  # 11 // 2 // 2
        (DamageShare.HALF, Bypass(resistance=frozenset({POISON})), 5),
        (DamageShare.HALF, Bypass(resistance=frozenset({FIRE})), 2),
        (DamageShare.HALF, Bypass(immunity=frozenset({POISON})), 2),
        (DamageShare.ALL, Bypass(resistance=frozenset({POISON})), 11),
        (DamageShare.NONE, Bypass(resistance=frozenset({POISON})), 0),
    ],
)
def test_a_saves_damage_can_ignore_resistance(
    share: DamageShare, bypass: Bypass, expected: int
) -> None:
    foe = a_foe()
    foe.attach(Resists(foe, POISON))
    dealt = save_for_half(
        foe, {POISON: 11}, rng=ScriptedRng(()), share=share, bypass=bypass
    )
    assert dealt == expected
    assert foe.hp == 60 - expected


# --- 6. A reduction of certain types ------------------------------------------


def reducing(flat: int, types: frozenset[DamageType] | None = None) -> Act:
    return lambda ctx: ctx.reduce(flat=flat, types=types)


@pytest.mark.parametrize(
    ("amounts", "expected"),
    [
        ({SLASHING: 11}, 8),
        ({FIRE: 11}, 11),
        ({SLASHING: 5, FIRE: 4}, 6),
        ({SLASHING: 2, FIRE: 9}, 9),  # never below zero, nor out of the Fire
        ({SLASHING: 5, PIERCING: 5}, 7),  # 3 off the instance, not off each type
    ],
)
def test_heavy_armor_master_reduces_only_its_types(
    amounts: Amounts, expected: int
) -> None:
    """3 off Bludgeoning, Piercing and Slashing together."""
    foe = a_foe()
    on(foe, "on_incoming_damage", reducing(3, BPS))
    assert deal(foe, amounts) == expected


def test_a_reductions_dice_are_limited_too() -> None:
    """1d6 of 4 leaves no Slashing of 3, and all 5 Fire."""
    foe = a_foe()
    landed: list[frozenset[DamageType]] = []
    on(foe, "on_incoming_damage", lambda ctx: ctx.reduce(dice="1d6", types=BPS))
    on(foe, "on_damage_taken", lambda ctx: landed.append(ctx.damage_types))
    assert deal(foe, {SLASHING: 3, FIRE: 5}, 4) == 5
    assert landed == [frozenset({FIRE})]


@pytest.mark.parametrize("turned", [False, True])
@pytest.mark.parametrize(
    ("acts", "amounts", "expected"),
    [
        # 3 off the Slashing, then 3 off the Fire; the other way the untyped 3
        # comes off both (3 and 5 to 2 and 3) and 3 Fire is left.
        case((reducing(3, BPS), reducing(3)), {SLASHING: 3, FIRE: 5}, 2, id="untyped"),
        # The Slashing to 0, then 5 off the Fire's 6; the other way 10 to 5 as
        # 2 and 3, and 3 Fire is left.
        case(
            (
                reducing(5, frozenset({SLASHING})),
                reducing(5, frozenset({SLASHING, FIRE})),
            ),
            {SLASHING: 4, FIRE: 6},
            1,
            id="broader",
        ),
    ],
)
def test_the_narrower_reduction_is_spent_first_whoever_ran_first(
    turned: bool, acts: tuple[Act, ...], amounts: Amounts, expected: int
) -> None:
    foe = a_foe()
    on(foe, "on_incoming_damage", *(reversed(acts) if turned else acts))
    assert deal(foe, amounts) == expected


def test_halving_and_resistance_follow_a_limited_reduction() -> None:
    """11 and 4 to 8 and 4, halved to 4 and 2, the Slashing resisted: 2 + 2."""
    foe = a_foe()
    foe.attach(Resists(foe, SLASHING))
    foe.attach(Halves(foe))
    on(foe, "on_incoming_damage", reducing(3, BPS))
    assert deal(foe, {SLASHING: 11, FIRE: 4}) == 4


def test_a_reduction_of_no_types_is_refused() -> None:
    def act(ctx: Any) -> None:
        with pytest.raises(ValueError):
            ctx.reduce(flat=3, types=())

    foe = a_foe()
    on(foe, "on_incoming_damage", act)
    assert deal(foe, {SLASHING: 5}) == 5


# --- 7. A ward ----------------------------------------------------------------


def pool_of(owner: Creature, key: str, size: int, *, absorbs: bool) -> ResourcePool:
    owner.resources.add(ResourceSpec(key=key, label=key, maximum=size, absorbs=absorbs))
    return owner.resources[key]


def absorbing(pool: ResourcePool) -> Act:
    return lambda ctx: ctx.absorb(pool)


def ward(owner: Creature, size: int) -> ResourcePool:
    """A ward of `size` that takes all the damage it can."""
    pool = pool_of(owner, "test.ward", size, absorbs=True)
    on(owner, "on_incoming_damage", absorbing(pool))
    return pool


@pytest.mark.parametrize(
    ("defence", "size", "dealt", "left", "temp_hp", "hp", "taken"),
    [
        # 10 dealt to a creature with 2 temporary hit points.
        case(None, 6, 10, 0, 0, 58, [4], id="the rest goes on"),
        case(None, 9, 10, 0, 1, 60, [1], id="to temporary hit points first"),
        case(None, 10, 10, 0, 2, 60, [], id="exactly absorbed"),
        case(None, 12, 10, 2, 2, 60, [], id="wholly absorbed"),
        case(None, 0, 10, 0, 0, 52, [10], id="an empty ward"),
        # 10 // 2 = 5 and 10 * 2 = 20 are what the ward is asked for.
        case(Resists, 7, 5, 2, 2, 60, [], id="after resistance"),
        case(Vulnerable, 12, 20, 0, 0, 54, [8], id="after vulnerability"),
    ],
)
def test_a_ward_absorbs_after_every_defence_and_before_temporary_hit_points(
    defence: Callable[[Creature, DamageType], HookSource] | None,
    size: int,
    dealt: int,
    left: int,
    temp_hp: int,
    hp: int,
    taken: list[int],
) -> None:
    foe = a_foe()
    foe.temp_hp = 2
    pool = ward(foe, size)
    if defence is not None:
        foe.attach(defence(foe, SLASHING))
    landed: list[int] = []
    spent: list[object] = []
    on(foe, "on_damage_taken", lambda ctx: landed.append(ctx.amount))
    on(foe, "on_resource_spent", spent.append)
    assert deal(foe, {SLASHING: 10}) == dealt
    assert (pool.current, foe.temp_hp, foe.hp, landed) == (left, temp_hp, hp, taken)
    assert spent == []


def test_a_wards_loss_carries_to_the_next_hit() -> None:
    """A ward of 15 takes 10, then 5 of the next 10, then nothing."""
    foe = a_foe()
    pool = ward(foe, 15)
    states = []
    for _ in range(3):
        assert deal(foe, {FIRE: 10}) == 10
        states.append((pool.current, foe.hp))
    assert states == [(5, 60), (0, 55), (0, 45)]


@pytest.mark.parametrize(
    ("order", "left"),
    [((0, 1), [0, 2]), ((1, 0), [2, 0])],
    ids=["as added", "turned"],
)
def test_two_wards_absorb_in_the_order_asked(
    order: tuple[int, int], left: list[int]
) -> None:
    """Wards of 4 and 5 take 7: the first asked is emptied, 9 - 7 = 2 is left
    in the other, and a pool that does not absorb is no part of `ward_hp`."""
    foe = a_foe()
    pool_of(foe, "test.focus", 3, absorbs=False)
    assert foe.ward_hp == 0
    wards = [pool_of(foe, f"test.{n}", n, absorbs=True) for n in (4, 5)]
    assert foe.ward_hp == 9
    on(foe, "on_incoming_damage", *(absorbing(wards[index]) for index in order))
    assert deal(foe, {FIRE: 7}) == 7
    assert [pool.current for pool in wards] == left
    assert (foe.ward_hp, foe.hp) == (2, 60)


def test_a_pool_that_does_not_absorb_is_refused() -> None:
    foe = a_foe()
    pool = pool_of(foe, "test.focus", 3, absorbs=False)

    def act(ctx: Any) -> None:
        with pytest.raises(ValueError):
            ctx.absorb(pool)

    on(foe, "on_incoming_damage", act)
    assert deal(foe, {FIRE: 7}) == 7
    assert (pool.current, foe.hp) == (3, 53)


@pytest.mark.parametrize("phase", [Phase.EARLY, Phase.FINAL])
def test_damage_that_does_not_happen_leaves_the_ward(phase: Phase) -> None:
    foe = a_foe()
    pool = ward(foe, 5)
    # PHASE: a veto is only heard from the EARLY and FINAL bands.
    on(foe, "on_incoming_damage", lambda ctx: ctx.veto("no"), phase=phase)
    assert deal(foe, {FIRE: 7}) == 0
    assert (pool.current, foe.hp) == (5, 60)


def test_a_ward_keeps_a_creature_from_dropping() -> None:
    """65 less 10 leaves 5 of 60; the next 5 drops it."""
    foe = a_foe()
    ward(foe, 10)
    dropped: list[int] = []
    on(foe, "on_reduced_to_zero", lambda ctx: dropped.append(ctx.overflow))
    deal(foe, {FIRE: 65})
    assert (foe.hp, dropped) == (5, [])
    deal(foe, {FIRE: 5})
    assert (foe.hp, dropped) == (0, [0])


def test_a_ward_keeps_a_dying_creature_from_failing_a_death_save() -> None:
    """At 0 hit points a ward of 5 takes the first 5, and 1 more is a failure."""
    foe = a_foe(player_character=True)
    deal(foe, {FIRE: 60})
    ward(foe, 5)
    deal(foe, {FIRE: 5})
    assert foe.death_save_failures == 0
    deal(foe, {FIRE: 1})
    assert foe.death_save_failures == 1


# --- 8. The hit points a creature is kept at ----------------------------------


@pytest.mark.parametrize(
    ("claims", "expected"),
    [
        case(({},), 1, id="the default"),
        # Relentless Rage: "twice your Barbarian level", 5.
        case(({"hit_points": 10},), 10, id="relentless rage"),
        case(({"hit_points": 10}, {}), 10, id="the most, first"),
        case(({}, {"hit_points": 10}), 10, id="the most, last"),
        case(({"hit_points": 61},), 60, id="no more than the maximum"),
    ],
)
def test_a_creature_is_kept_up_at_the_hit_points_claimed(
    claims: tuple[dict[str, int], ...], expected: int
) -> None:
    foe = a_foe()

    def claiming(claim: dict[str, int]) -> Act:
        return lambda ctx: ctx.prevent("stays up", **claim)

    on(foe, "on_reduced_to_zero", *map(claiming, claims))
    assert deal(foe, {FIRE: 70}) == 70
    assert (foe.hp, foe.dead) == (expected, False)


@pytest.mark.parametrize("hit_points", [0, -5])
def test_a_creature_is_not_kept_up_at_nothing(hit_points: int) -> None:
    def act(ctx: Any) -> None:
        with pytest.raises(ValueError):
            ctx.prevent("stays up", hit_points=hit_points)

    foe = a_foe()
    on(foe, "on_reduced_to_zero", act)
    deal(foe, {FIRE: 60})
    assert (foe.hp, foe.dead) == (0, True)


@pytest.mark.parametrize(
    "act",
    [lambda ctx: ctx.damage.floor_dice(1), lambda ctx: ctx.damage.reroll_dice(0)],
)
def test_a_dice_rule_that_changes_no_die_raises(act: Act) -> None:
    hero = creature("Hero", strength=16, weapon=GREATSWORD)
    on(hero, "on_damage_roll", act)
    with pytest.raises(ValueError, match="none"):
        resolve_attack(hero, creature("Foe", cell=1), rng=ScriptedRng([15]))


def test_a_ward_cannot_absorb_less_than_nothing() -> None:
    """A negative amount would leave the pool above its maximum."""
    foe = creature("Foe", cell=1)
    foe.resources.add(ResourceSpec("ward", "Ward", 10, absorbs=True))
    with pytest.raises(EconomyError):
        foe.resources["ward"].absorb(-3)
    assert foe.ward_hp == 10
