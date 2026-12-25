"""What an attack, a save or a check says it is, on every context of it.

Creatures are `interaction_fixtures.creature()`: level 5 (+3 proficiency), AC 15,
60 hit points, 10 in every score a case does not name. An attack with a score
of 16 is natural + 3 + 3, so a natural 10 hits and a natural 3 misses.

Sources: XPHB (2024) "D20 Tests", "Unarmed Strike", "Equipment" -> Weapon
Properties; Rules Glossary "Advantage", "Critical Hit", "Paralyzed", "Prone",
"Unconscious"; ROADMAP `w3q`; `docs/decisions.md` § w3q.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from operator import attrgetter
from typing import Any, Final

import pytest

from dndsim.actions.attack import Attack, LightAttack
from dndsim.actions.base import Action
from dndsim.actions.opportunity_attack import (
    OpportunityAttack,
    OpportunityGrapple,
    OpportunityShoveDown,
    OpportunityShovePush,
)
from dndsim.actions.routine import Routine
from dndsim.actions.unarmed import (
    EscapeGrapple,
    Grapple,
    ShoveDown,
    ShovePush,
    UnarmedStrike,
    grips,
)
from dndsim.conditions.grappled import Grappled
from dndsim.conditions.paralyzed import Paralyzed
from dndsim.conditions.prone import Prone
from dndsim.conditions.stunned import Stunned
from dndsim.conditions.unconscious import Unconscious
from dndsim.core.dice import Dice
from dndsim.core.errors import PhaseError
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import InitiativeKey
from dndsim.creatures.creature import Creature
from dndsim.creatures.dummy import DummyAttack, DummySpec, TargetDummy
from dndsim.creatures.effects import Effect, RepeatSave
from dndsim.creatures.stats import Weapon
from dndsim.engine.attack import (
    FRESH,
    AttackContexts,
    AttackResult,
    PooledContexts,
    resolve_attack,
)
from dndsim.engine.d20 import ability_check
from dndsim.engine.saves import force_save, save_for_half
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.hooks.contexts import (
    AbilityCheckContext,
    Against,
    AttackDeclaredContext,
    AttackResolvedContext,
    AttackRollContext,
    Context,
    DamageRollContext,
    ForcedSaveContext,
    HitContext,
    IncomingDamageContext,
    MissContext,
    SaveResolvedContext,
    SavingThrowContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import (
    Ability,
    ActionCost,
    Condition,
    DamageShare,
    DamageType,
    Mastery,
    Outcome,
    SaveOutcome,
    SaveRepeat,
    WeaponProperty,
)
from interaction_fixtures import (
    TABLES,
    Graze,
    Hindered,
    Policy,
    Unseen,
    creature,
    dodge,
    raging,
)
from weapon_fixtures import (
    DAGGER,
    DART,
    GREATSWORD,
    LONGBOW,
    LONGSWORD,
    RAPIER,
    SHORTSWORD,
)

STR: Final = Ability.STRENGTH
DEX: Final = Ability.DEXTERITY
GLAIVE: Final = Weapon(
    name="Glaive",
    damage=Dice(1, 10),
    damage_type=DamageType.SLASHING,
    properties=frozenset(
        {WeaponProperty.HEAVY, WeaponProperty.REACH, WeaponProperty.TWO_HANDED}
    ),
    mastery=Mastery.GRAZE,
    reach_ft=10,
)
PART_OF: Final = ("attack_action", "opportunity", "light")
HIT_HOOKS: Final = (
    "on_attack_rolled",
    "on_hit_taken",
    "on_hit",
    "on_damage_roll",
    "on_incoming_damage",
    "on_attack_resolved",
)
MISS_HOOKS: Final = ("on_attack_rolled", "on_miss", "on_attack_resolved")
GRAZE_HOOKS: Final = (
    "on_attack_rolled",
    "on_miss",
    "on_incoming_damage",
    "on_attack_resolved",
)
SAVE_HOOKS: Final = ("on_forced_save", "on_saving_throw", "on_save_resolved")

Read = Callable[[Any], object]
Change = Callable[[AttackDeclaredContext], object]
Seen = list[tuple[str, object]]


@dataclass(frozen=True, slots=True)
class Cantrip:
    """The narrowest `Spell`."""

    name: str = "Eldritch Blast"
    level: int = 0


# --- Probes -------------------------------------------------------------------


class Watch(HookSource):
    """What `read` makes of each context of an attack after its declaration,
    and of each save and check, in dispatch order."""

    __slots__ = ("read", "seen")

    ID = "test.watch"

    def __init__(self, owner: Creature, read: Read, seen: Seen) -> None:
        super().__init__(owner)
        self.read = read
        self.seen = seen

    def _note(self, name: str, ctx: Context) -> R:
        self.seen.append((name, self.read(ctx)))
        return R.SKIPPED

    @hook("on_attack_rolled")
    def rolled(self, ctx: AttackRollContext) -> R:
        return self._note("on_attack_rolled", ctx)

    @hook("on_hit")
    def hit(self, ctx: HitContext) -> R:
        return self._note("on_hit", ctx)

    @hook("on_hit_taken")
    def hit_taken(self, ctx: HitContext) -> R:
        return self._note("on_hit_taken", ctx)

    @hook("on_miss")
    def miss(self, ctx: MissContext) -> R:
        return self._note("on_miss", ctx)

    @hook("on_damage_roll")
    def damage_roll(self, ctx: DamageRollContext) -> R:
        return self._note("on_damage_roll", ctx)

    @hook("on_incoming_damage")
    def incoming(self, ctx: IncomingDamageContext) -> R:
        return self._note("on_incoming_damage", ctx)

    @hook("on_attack_resolved")
    def resolved(self, ctx: AttackResolvedContext) -> R:
        return self._note("on_attack_resolved", ctx)

    @hook("on_forced_save")
    def forced(self, ctx: ForcedSaveContext) -> R:
        return self._note("on_forced_save", ctx)

    @hook("on_saving_throw")
    def saving(self, ctx: SavingThrowContext) -> R:
        return self._note("on_saving_throw", ctx)

    @hook("on_save_resolved")
    def save_resolved(self, ctx: SaveResolvedContext) -> R:
        return self._note("on_save_resolved", ctx)

    @hook("on_ability_check")
    def check(self, ctx: AbilityCheckContext) -> R:
        return self._note("on_ability_check", ctx)


class Declares(HookSource):
    """Runs one function on its owner's next attack's declaration only."""

    __slots__ = ("act",)

    ID = "test.declares"

    def __init__(self, owner: Creature, act: Change) -> None:
        super().__init__(owner)
        self.act: Change | None = act

    @hook("on_declare_attack")
    def declare(self, ctx: AttackDeclaredContext) -> R:
        if self.act is None:
            return R.SKIPPED
        self.act(ctx)
        self.act = None
        return R.APPLIED


class Riposte(HookSource):
    """Answers a hit with an attack of its own, from its own pool."""

    __slots__ = ("creature", "faces", "foe")

    ID = "test.riposte"

    def __init__(self, owner: Creature, foe: Creature, faces: list[int]) -> None:
        super().__init__(owner)
        self.creature = owner
        self.foe = foe
        self.faces = faces

    @hook("on_hit_taken")
    def answer(self, ctx: HitContext) -> R:
        creature, foe = self.creature, self.foe
        resolve_attack(
            creature,
            foe,
            rng=ScriptedRng(self.faces),
            contexts=PooledContexts(creature, foe, RAPIER),
            opportunity=True,
        )
        return R.APPLIED


class Imposing(HookSource):
    """A bonus to the DC of the saves its owner forces."""

    __slots__ = ("flat", "dice")

    ID = "test.imposing"

    def __init__(self, owner: Creature, flat: int, dice: str | None) -> None:
        super().__init__(owner)
        self.flat = flat
        self.dice = dice

    @hook("on_forced_save")
    def impose(self, ctx: ForcedSaveContext) -> R:
        ctx.dc_bonus.add(flat=self.flat, dice=self.dice)
        return R.APPLIED


def against_what(ctx: Any) -> object:
    return getattr(ctx, "against", None)


def facts(*names: str) -> Read:
    """Those attributes of a context's `attack`."""
    return attrgetter(*(f"attack.{name}" for name in names))


def watch(read: Read, *ends: Creature) -> Seen:
    seen: Seen = []
    for end in ends:
        end.attach(Watch(end, read, seen))
    return seen


def at(seen: Seen, name: str) -> list[object]:
    return [value for hook_name, value in seen if hook_name == name]


def seated(hero: Creature, *foes: Creature) -> World:
    """`hero` alone on one side, with every cost in hand."""
    world = World()
    world.seat(hero, "heroes")
    for foe in foes:
        world.seat(foe, "monsters")
    for one in (hero, *foes):
        one.economy.turn_started(one.speed_ft)
    return world


def duel(
    weapon: Weapon = GREATSWORD, *, cells: int = 1, ac: int = 15
) -> tuple[Creature, Creature, World]:
    """A Hero of Strength and Dexterity 16, and a Foe `cells` squares away."""
    hero = creature("Hero", strength=16, dexterity=16, weapon=weapon)
    foe = creature("Foe", cell=cells, ac=ac)
    return hero, foe, seated(hero, foe)


def pool(pooled: bool, hero: Creature, foe: Creature) -> AttackContexts:
    # Placeholders the first attack must replace: the ends are swapped.
    return PooledContexts(foe, hero, DAGGER) if pooled else FRESH


# --- 1. The declaration, on every later context -------------------------------


@pytest.mark.parametrize("pooled", [False, True])
@pytest.mark.parametrize(
    ("weapon", "sources", "cells", "d20s", "dice", "dealt", "said"),
    [
        # 2d6 + 3; the 10 is kept with Advantage and with Disadvantage.
        (GREATSWORD, (Unseen,), 1, (10, 4), (3, 4), 10, (STR, True, False, 5)),
        (RAPIER, (Hindered,), 1, (18, 10), (5,), 8, (DEX, False, True, 5)),
        (RAPIER, (Unseen, Hindered), 1, (10,), (5,), 8, (DEX, False, False, 5)),
        (GLAIVE, (), 2, (10,), (7,), 10, (STR, False, False, 10)),
        (LONGBOW, (), 6, (10,), (5,), 8, (DEX, False, False, 30)),
        # 200 feet is past the longbow's normal 150.
        (LONGBOW, (), 40, (18, 10), (5,), 8, (DEX, False, True, 200)),
    ],
)
@pytest.mark.parametrize("hits", [True, False])
def test_every_later_context_carries_the_declaration(
    pooled: bool,
    weapon: Weapon,
    sources: tuple[type[HookSource], ...],
    cells: int,
    d20s: tuple[int, ...],
    dice: tuple[int, ...],
    dealt: int,
    said: tuple[Ability, bool, bool, int],
    hits: bool,
) -> None:
    ability = said[0]
    hero = creature(
        "Hero",
        strength=16 if ability is STR else 13,
        dexterity=16 if ability is DEX else 10,
        weapon=weapon,
    )
    # 10 + 6 = 16: hits AC 15 and misses AC 17, unless the natural 18 was kept.
    foe = creature("Foe", cell=cells, ac=15 if hits else 17)
    world = seated(hero, foe)
    for source in (*sources, Graze):
        hero.attach(source(hero))
    read = facts("ability", "had_advantage", "had_disadvantage", "distance_ft")
    seen = watch(read, hero, foe)
    rng = ScriptedRng([*d20s, *(dice if hits else ())])

    result = resolve_attack(
        hero, foe, rng=rng, contexts=pool(pooled, hero, foe), world=world
    )

    assert result == (
        AttackResult(Outcome.HIT, dealt) if hits else AttackResult(Outcome.MISS, 3)
    )
    assert seen == [(name, said) for name in (HIT_HOOKS if hits else GRAZE_HOOKS)]
    assert rng.exhausted


CHANGES: Final[tuple[Change, ...]] = (
    lambda attack: attack.grant_advantage("late"),
    lambda attack: attack.impose_disadvantage("late"),
    lambda attack: attack.make_critical("late"),
    lambda attack: attack.swap_mastery(Mastery.PUSH),
    lambda attack: attack.add_mastery(Mastery.PUSH),
    lambda attack: attack.bonus.add(flat=1),
    lambda attack: attack.ac_bonus.add(flat=1),
    lambda attack: attack.veto("late"),
)


@pytest.mark.parametrize("pooled", [False, True])
@pytest.mark.parametrize(
    ("faces", "hooks"), [((10, 3, 4), HIT_HOOKS), ((3,), GRAZE_HOOKS)]
)
def test_a_declared_attack_can_no_longer_be_changed(
    pooled: bool, faces: tuple[int, ...], hooks: tuple[str, ...]
) -> None:
    def refusals(ctx: HitContext) -> int:
        for change in CHANGES:
            with pytest.raises(PhaseError):
                change(ctx.attack)
        return len(CHANGES)

    hero, foe, _ = duel()
    hero.attach(Graze(hero))
    seen = watch(refusals, hero, foe)
    resolve_attack(hero, foe, rng=ScriptedRng(faces), contexts=pool(pooled, hero, foe))
    assert seen == [(name, len(CHANGES)) for name in hooks]


@pytest.mark.parametrize("pooled", [False, True])
def test_a_second_attack_keeps_nothing_of_the_first(pooled: bool) -> None:
    def everything(attack: AttackDeclaredContext) -> None:
        attack.grant_advantage("first")
        attack.make_critical("first")
        attack.swap_mastery(Mastery.PUSH)
        attack.add_mastery(Mastery.SLOW)

    hero, foe, _ = duel()
    hero.attach(Declares(hero, everything))
    read = facts("had_advantage", "critical_if_hit", "masteries", *PART_OF, "spell")
    seen = watch(read, hero, foe)
    contexts = pool(pooled, hero, foe)
    spell = Cantrip()

    # A Critical Hit: 4d6 (1 + 2 + 3 + 4) + 3 = 13.
    first = resolve_attack(
        hero,
        foe,
        rng=ScriptedRng([4, 10, 1, 2, 3, 4]),
        contexts=contexts,
        attack_action=True,
        opportunity=True,
        spell=spell,
    )
    assert first == AttackResult(Outcome.CRITICAL_HIT, 13)
    changed = (True, True, {Mastery.PUSH, Mastery.SLOW}, True, True, False, spell)
    assert seen == [(name, changed) for name in HIT_HOOKS]

    seen.clear()
    # One d20, then 2d6 (3 + 4) + 3 = 10.
    second = resolve_attack(hero, foe, rng=ScriptedRng([10, 3, 4]), contexts=contexts)
    assert second == AttackResult(Outcome.HIT, 10)
    plain = (False, False, {Mastery.GRAZE}, False, False, False, None)
    assert seen == [(name, plain) for name in HIT_HOOKS]


@pytest.mark.parametrize("pooled", [False, True])
def test_a_nested_attack_leaves_the_outer_declaration_alone(pooled: bool) -> None:
    """The foe ripostes at 10 + 6 = 16 for 1d8 (5) + 3 = 8 between the outer
    roll and its hit, which the foe answers first."""
    hero = creature("Hero", strength=16, weapon=GREATSWORD)
    foe = creature("Foe", cell=1, dexterity=16, weapon=RAPIER)
    hero.attach(Unseen(hero))
    read = facts("attacker", "weapon", "ability", "had_advantage", "opportunity")
    seen = watch(read, hero)
    foe.attach(Riposte(foe, hero, [10, 5]))

    result = resolve_attack(
        hero, foe, rng=ScriptedRng([4, 10, 3, 4]), contexts=pool(pooled, hero, foe)
    )

    assert result == AttackResult(Outcome.HIT, 10)
    assert hero.hp == 60 - 8
    outer = (hero, GREATSWORD, STR, True, False)
    inner = (foe, RAPIER, DEX, False, True)
    assert seen == [
        ("on_attack_rolled", outer),
        ("on_hit_taken", inner),
        ("on_incoming_damage", inner),
        ("on_hit", outer),
        ("on_damage_roll", outer),
        ("on_attack_resolved", outer),
    ]


# --- 2. Whose damage it is ----------------------------------------------------


def dealt_by(ctx: Any) -> tuple[bool, bool]:
    return getattr(ctx, "attack", None) is not None, getattr(ctx, "is_hit", False)


@pytest.mark.parametrize("pooled", [False, True])
@pytest.mark.parametrize(
    ("natural", "said", "taken", "reaction_left"),
    [
        # 2d6 (3 + 5) + 3 = 11, halved to 5 by the Reaction.
        (10, (True, True), 5, False),
        # Graze's 3, whole.
        (3, (True, False), 3, True),
    ],
)
def test_damage_says_whether_a_hit_dealt_it(
    pooled: bool, natural: int, said: tuple[bool, bool], taken: int, reaction_left: bool
) -> None:
    """XPHB, Uncanny Dodge: "When an attacker that you can see hits you with an
    attack roll"."""
    hero, foe, _ = duel()
    hero.attach(Graze(hero))
    seen = watch(dealt_by, foe)
    dodge(foe, Policy())

    resolve_attack(
        hero, foe, rng=ScriptedRng([natural, 3, 5]), contexts=pool(pooled, hero, foe)
    )

    assert at(seen, "on_incoming_damage") == [said]
    assert foe.hp == 60 - taken
    assert foe.economy.can_spend(ActionCost.REACTION) is reaction_left


def test_a_saves_damage_is_no_attacks() -> None:
    """10 against DC 14 fails: all 9, and the Reaction stays, after a hit too:
    2d6 (3 + 5) + 3 = 11 halved to 5."""
    hero, foe, _ = duel()
    seen = watch(dealt_by, foe)
    dodge(foe, Policy())
    resolve_attack(hero, foe, rng=ScriptedRng([10, 3, 5]))
    foe.economy.grant(ActionCost.REACTION)

    rng = ScriptedRng([10])
    (result,) = force_save(hero, [foe], ability=DEX, dc=14, rng=rng, halves_damage=True)
    assert result.damage_share is DamageShare.ALL
    save_for_half(
        foe, {DamageType.FIRE: 9}, rng=rng, share=result.damage_share, attacker=hero
    )

    assert at(seen, "on_incoming_damage") == [(True, True), (False, False)]
    assert foe.hp == 60 - 5 - 9
    assert foe.economy.can_spend(ActionCost.REACTION)


# --- 3. A hit made critical ---------------------------------------------------


@pytest.mark.parametrize(
    ("natural", "ac", "dice", "expected"),
    [
        # 4d6 (1 + 2 + 3 + 4) + 3 = 13: the dice doubled, the 3 not.
        (10, 15, (1, 2, 3, 4), AttackResult(Outcome.CRITICAL_HIT, 13)),
        # 3 + 6 = 9.
        (3, 15, (), AttackResult(Outcome.MISS, 0)),
        # 1 + 6 = 7 would reach AC 5.
        (1, 5, (), AttackResult(Outcome.CRITICAL_MISS, 0)),
    ],
)
def test_make_critical_turns_a_hit_and_nothing_else(
    natural: int, ac: int, dice: tuple[int, ...], expected: AttackResult
) -> None:
    hero, foe, _ = duel(ac=ac)
    hero.attach(Declares(hero, lambda a: a.make_critical("test")))
    seen = watch(lambda ctx: getattr(ctx, "crit_threshold", None), hero, foe)
    rng = ScriptedRng([natural, *dice])

    assert resolve_attack(hero, foe, rng=rng) == expected
    assert rng.exhausted
    assert at(seen, "on_attack_rolled") == [20]
    assert hero.crit_threshold == 20


ADVANTAGE: Final = (2, 10)
"""Kept as 10, a hit; with Disadvantage it would be 2, a miss."""
DISADVANTAGE: Final = (20, 10)
"""Kept as 10; with Advantage it would be a Critical Hit."""
CRIT: Final = Outcome.CRITICAL_HIT
HIT: Final = Outcome.HIT


@pytest.mark.parametrize(
    ("condition", "weapon", "cells", "d20s", "dice", "outcome", "dealt"),
    [
        # Each deals its dice + 3.
        (Paralyzed, GREATSWORD, 1, ADVANTAGE, (1, 2, 3, 4), CRIT, 13),
        (Paralyzed, GLAIVE, 2, ADVANTAGE, (7,), HIT, 10),
        # No close-combat Disadvantage: the only enemy is Incapacitated.
        (Paralyzed, LONGBOW, 1, ADVANTAGE, (3, 5), CRIT, 11),
        (Paralyzed, LONGBOW, 6, ADVANTAGE, (3,), HIT, 6),
        (Unconscious, GREATSWORD, 1, ADVANTAGE, (1, 2, 3, 4), CRIT, 13),
        (Unconscious, LONGBOW, 1, ADVANTAGE, (3, 5), CRIT, 11),
        # Its own Advantage cancels Prone's Disadvantage: one d20.
        (Unconscious, GLAIVE, 2, (10,), (7,), HIT, 10),
        (Unconscious, LONGBOW, 6, (10,), (3,), HIT, 6),
        (Prone, GREATSWORD, 1, ADVANTAGE, (3, 4), HIT, 10),
        (Prone, GLAIVE, 2, DISADVANTAGE, (7,), HIT, 10),
        (Prone, LONGBOW, 6, DISADVANTAGE, (3,), HIT, 6),
        # Within 5 feet of an enemy that can act: cancels Prone's Advantage.
        (Prone, LONGBOW, 1, (10,), (3,), HIT, 6),
    ],
)
def test_a_condition_asks_how_far_the_attacker_is(
    condition: type[Effect],
    weapon: Weapon,
    cells: int,
    d20s: tuple[int, ...],
    dice: tuple[int, ...],
    outcome: Outcome,
    dealt: int,
) -> None:
    hero, foe, world = duel(weapon, cells=cells)
    foe.effects.apply(condition(foe))
    rng = ScriptedRng([*d20s, *dice])

    result = resolve_attack(hero, foe, rng=rng, world=world)

    assert result == AttackResult(outcome, dealt)
    assert rng.exhausted


# --- 4. Heavy -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("weapon", "strength", "dexterity", "advantage", "said"),
    [
        (GREATSWORD, 12, 18, False, (False, True)),
        (GREATSWORD, 13, 8, False, (False, False)),
        (LONGBOW, 18, 12, False, (False, True)),
        (LONGBOW, 8, 13, False, (False, False)),
        (RAPIER, 12, 12, False, (False, False)),
        (GREATSWORD, 12, 18, True, (False, False)),
        (LONGBOW, 18, 12, True, (False, False)),
    ],
)
def test_a_heavy_weapon_asks_for_a_score_of_13(
    weapon: Weapon,
    strength: int,
    dexterity: int,
    advantage: bool,
    said: tuple[bool, ...],
) -> None:
    """XPHB, Heavy: Strength for a Melee weapon, Dexterity for a Ranged one."""
    hero = creature("Hero", strength=strength, dexterity=dexterity, weapon=weapon)
    foe = creature("Foe", cell=6 if weapon.ranged else 1)
    world = seated(hero, foe)
    if advantage:
        hero.attach(Unseen(hero))
    seen = watch(facts("had_advantage", "had_disadvantage"), hero, foe)
    rng = ScriptedRng([2, 2] if any(said) else [2])

    resolve_attack(hero, foe, rng=rng, world=world)

    assert at(seen, "on_miss") == [said]
    assert rng.exhausted


# --- 5. What kind of attack it is ---------------------------------------------


@pytest.mark.parametrize(
    ("weapon", "cells", "said"),
    [
        (DAGGER, 1, (False, False, False)),
        (DAGGER, 4, (True, True, False)),
        (DART, 1, (True, True, False)),
        (LONGBOW, 6, (True, False, True)),
        (GREATSWORD, 1, (False, False, True)),
        (LONGSWORD, 1, (False, False, False)),
        (replace(LONGSWORD, damage=Dice(1, 10)), 1, (False, False, True)),
    ],
)
def test_an_attack_says_how_its_weapon_is_used(
    weapon: Weapon, cells: int, said: tuple[bool, ...]
) -> None:
    hero, foe, world = duel(weapon, cells=cells)
    seen = watch(facts("ranged", "thrown", "weapon.two_handed"), hero, foe)
    # The second face is the dart's, thrown within 5 feet of an enemy.
    resolve_attack(hero, foe, rng=ScriptedRng([2, 2]), world=world)
    assert at(seen, "on_miss") == [said]


@pytest.mark.parametrize(
    ("make", "flags"),
    [
        (lambda h, f, w: Attack(h, f, world=w), (True, False, False)),
        (lambda h, f, w: UnarmedStrike(h, f, world=w), (True, False, False)),
        (lambda h, f, w: LightAttack(h, f, weapon=DAGGER), (False, False, True)),
        (lambda h, f, w: OpportunityAttack(h, f, world=w), (False, True, False)),
    ],
)
def test_the_command_says_what_the_attack_is_part_of(
    make: Callable[[Creature, Creature, World], Action[Any]],
    flags: tuple[bool, bool, bool],
) -> None:
    hero = creature("Hero", dexterity=16, weapon=SHORTSWORD)
    hero.off_hand = DAGGER
    foe = creature("Foe", cell=1)
    world = seated(hero, foe)
    # The Light property's attack follows an Attack action, here a miss.
    if flags[2]:
        Attack(hero, foe, world=world).execute(rng=ScriptedRng([2]))
    seen = watch(facts(*PART_OF), hero, foe)
    make(hero, foe, world).execute(rng=ScriptedRng([2]))
    assert seen == [(name, flags) for name in MISS_HOOKS]


def test_a_dummys_routine_is_part_of_none_of_them() -> None:
    claw = DummyAttack(6, Dice(2, 8), DamageType.SLASHING, flat=4)
    dummy = TargetDummy(
        DummySpec(damage_per_round=(claw,)), name="Dummy", position=Cell(0, 0)
    )
    foe = creature("Foe", cell=1)
    world = seated(dummy, foe)
    seen = watch(facts(*PART_OF, "spell"), dummy, foe)
    # 2 + 6 = 8 misses AC 15.
    Routine(dummy, world=world).execute(rng=ScriptedRng([2]))
    assert at(seen, "on_miss") == [(False, False, False, None)]


# --- 6. Masteries -------------------------------------------------------------


def swap(attack: AttackDeclaredContext) -> None:
    attack.swap_mastery(Mastery.PUSH)


def add(attack: AttackDeclaredContext) -> None:
    attack.add_mastery(Mastery.SLOW)


@pytest.mark.parametrize(
    ("changes", "own", "used"),
    [
        ((), Mastery.GRAZE, {Mastery.GRAZE}),
        ((swap,), Mastery.GRAZE, {Mastery.PUSH}),
        ((add,), Mastery.GRAZE, {Mastery.GRAZE, Mastery.SLOW}),
        ((swap, add), Mastery.GRAZE, {Mastery.PUSH, Mastery.SLOW}),
        ((add, swap), Mastery.GRAZE, {Mastery.PUSH, Mastery.SLOW}),
        ((), None, set()),
        ((swap,), None, {Mastery.PUSH}),
        ((add,), None, {Mastery.SLOW}),
    ],
)
def test_a_mastery_is_swapped_or_added_beside(
    changes: tuple[Change, ...], own: Mastery | None, used: set[Mastery]
) -> None:
    hero, foe, _ = duel(replace(GREATSWORD, mastery=own))
    for change in changes:
        hero.attach(Declares(hero, change))
    seen = watch(facts("masteries"), hero, foe)
    resolve_attack(hero, foe, rng=ScriptedRng([10, 3, 4]))
    assert seen == [(name, used) for name in HIT_HOOKS]


# --- 7. What a save or a check is against -------------------------------------

GRAPPLE: Final = Against("grapple", frozenset({Condition.GRAPPLED}))
SHOVE_DOWN: Final = Against("shove_prone", frozenset({Condition.PRONE}))
SHOVE_PUSH: Final = Against("shove_push")

Option = type[Grapple] | type[ShoveDown] | type[ShovePush]


@pytest.mark.parametrize(
    ("option", "against"),
    [
        (Grapple, GRAPPLE),
        (ShoveDown, SHOVE_DOWN),
        (ShovePush, SHOVE_PUSH),
        (OpportunityGrapple, GRAPPLE),
        (OpportunityShoveDown, SHOVE_DOWN),
        (OpportunityShovePush, SHOVE_PUSH),
    ],
)
@pytest.mark.parametrize("natural", [13, 14])
def test_an_unarmed_option_names_what_its_save_is_against(
    option: Option, against: Against, natural: int
) -> None:
    """DC 8 + 3 + 3 = 14: a 13 fails and a 14 saves; one forced save each."""
    hero, foe, world = duel(SHORTSWORD)
    seen = watch(against_what, hero, foe)

    outcome = option(hero, foe, world=world).execute(rng=ScriptedRng([natural]))

    assert outcome is (SaveOutcome.FAILURE if natural == 13 else SaveOutcome.SUCCESS)
    assert seen == [(name, against) for name in SAVE_HOOKS]


def test_an_escape_is_against_the_grapple() -> None:
    hero, foe, world = duel(SHORTSWORD)
    Grapple(hero, foe, world=world).execute(rng=ScriptedRng([13]))
    seen = watch(against_what, hero, foe)

    assert EscapeGrapple(foe, hero).execute(rng=ScriptedRng([14]))

    held = Against(Grappled.ID, frozenset({Condition.GRAPPLED}))
    assert seen == [("on_ability_check", held)]


def test_a_dummys_save_is_against_its_routine() -> None:
    breath = DummyAttack(None, Dice(1, 6), DamageType.FIRE, save=DEX)
    dummy = TargetDummy(
        DummySpec(damage_per_round=(breath,), save_dc=14),
        name="Dummy",
        position=Cell(0, 0),
    )
    foe = creature("Foe", cell=1)
    world = seated(dummy, foe)
    seen = watch(against_what, dummy, foe)

    # 10 fails DC 14: the die's 4, whole.
    assert Routine(dummy, world=world).execute(rng=ScriptedRng([10, 4])) == 4
    assert seen == [
        *((name, Against("routine")) for name in SAVE_HOOKS),
        ("on_incoming_damage", None),
    ]


@pytest.mark.parametrize("when", list(SaveRepeat))
@pytest.mark.parametrize("spell", [None, Cantrip("Sleep", 1)])
@pytest.mark.parametrize(
    ("condition", "ends"),
    [
        (Stunned, {Condition.STUNNED, Condition.INCAPACITATED}),
        (Paralyzed, {Condition.PARALYZED, Condition.INCAPACITATED}),
        (
            Unconscious,
            {Condition.UNCONSCIOUS, Condition.INCAPACITATED, Condition.PRONE},
        ),
    ],
)
def test_a_repeat_save_is_against_the_effect_it_ends(
    when: SaveRepeat,
    spell: Cantrip | None,
    condition: type[Effect],
    ends: set[Condition],
) -> None:
    hero = creature("Hero")
    world = seated(hero)
    hero.effects.apply(
        condition(hero, repeat_save=RepeatSave(Ability.WISDOM, 13, when, spell))
    )
    seen = watch(against_what, hero)

    # 12 fails DC 13.
    take_turn(world, hero, 1, policy=Takes(None), rng=ScriptedRng([12]))

    against = Against(condition.ID, frozenset(ends), spell)
    assert seen == [("on_saving_throw", against), ("on_save_resolved", against)]


def test_an_unnamed_save_or_check_is_against_nothing() -> None:
    hero, foe = creature("Hero"), creature("Foe", cell=1)
    seen = watch(against_what, hero, foe)
    force_save(hero, [foe], ability=DEX, dc=10, rng=ScriptedRng([10]))
    ability_check(foe, STR, skill="athletics", dc=10, rng=ScriptedRng([10]))
    assert seen == [(name, Against()) for name in (*SAVE_HOOKS, "on_ability_check")]


# --- 8. Shove and Grapple force their save (debt #98) -------------------------


class Takes:
    """A policy that takes the first offer of one id, once."""

    def __init__(self, action_id: str | None) -> None:
        self.action_id = action_id

    def choose(
        self, actor: Creature, offers: Sequence[Action[Any]]
    ) -> Action[Any] | None:
        wanted, self.action_id = self.action_id, None
        return next((offer for offer in offers if wanted == offer.ID), None)


@pytest.mark.parametrize("natural", [10, 20])
@pytest.mark.parametrize(
    ("taken", "extended"),
    [("grapple", True), ("shove_prone", True), ("shove_push", True), (None, False)],
)
def test_forcing_the_save_extends_a_rage(
    natural: int, taken: str | None, extended: bool
) -> None:
    """XPHB, Rage: "Force an enemy to make a saving throw", whether the save
    fails or not. Entered on turn 1, it otherwise ends with turn 2."""
    hero = creature("Hero", strength=16, ac=None)
    hero.initiative = InitiativeKey(
        initiative=20, dexterity=10, player_character=True, tiebreak=0.5
    )
    foe = creature("Foe", cell=1)
    world = seated(hero, foe)
    hero.attach(Rage(hero, tables=TABLES))
    take_turn(world, hero, 1, policy=Takes(Rage.ID), rng=ScriptedRng([]))
    assert raging(hero)

    rng = ScriptedRng([] if taken is None else [natural])
    take_turn(world, hero, 2, policy=Takes(taken), rng=rng)

    assert rng.exhausted
    assert raging(hero) is extended


@pytest.mark.parametrize(("dice", "faces"), [(None, ()), ("1d4", (2,))])
def test_a_bonus_to_the_dc_raises_the_escape_dc_with_it(
    dice: str | None, faces: tuple[int, ...]
) -> None:
    """DC 14 + 2 = 16. XPHB, Unarmed Strike: "the DC for the saving throw and
    any escape attempts" is one number, so 15 fails both and 16 escapes."""
    hero, foe, world = duel(SHORTSWORD)
    hero.attach(Imposing(hero, 0 if dice else 2, dice))
    rng = ScriptedRng([*faces, 15])

    outcome = Grapple(hero, foe, world=world).execute(rng=rng)

    assert outcome is SaveOutcome.FAILURE
    assert rng.exhausted
    assert [grip.escape_dc for grip in grips(hero)] == [16]
    assert not EscapeGrapple(foe, hero).execute(rng=ScriptedRng([15]))
    foe.economy.grant(ActionCost.ACTION)
    assert EscapeGrapple(foe, hero).execute(rng=ScriptedRng([16]))
