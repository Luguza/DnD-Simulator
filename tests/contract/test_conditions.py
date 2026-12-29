"""The condition contract: what each of the 15 glossary entries does to a roll.

Every number below is derived from the quoted Rules Glossary clause.

Both creatures in every case are built from one helper: a level-5 martial with
Strength 18 (+4), Dexterity 14 (+2), proficiency +3, a greatsword and AC 15. So
an attack swings at natural + 7 against 15, a hit deals 2d6 + 4, a Dexterity
save adds +2 and a Strength save adds +4.

Three clauses are driven by dispatching their hook on the creature and reading
the context the handlers were handed — the Initiative roll, the ability check
and the Long Rest. Everything else goes through `resolve_attack()`,
`saving_throw()` or `EffectStore.apply()`.

Sources: XPHB (2024) Rules Glossary, the 15 condition entries and "Advantage",
"Resistance", "Round Down"; `docs/decisions.md` § w1h; ROADMAP w1h.
"""

import tokenize
from pathlib import Path
from types import MappingProxyType
from typing import Final

import pytest

from dndsim import core, engine, hooks
from dndsim.conditions.base import Condition, SourcedCondition
from dndsim.conditions.blinded import Blinded
from dndsim.conditions.charmed import Charmed
from dndsim.conditions.deafened import Deafened
from dndsim.conditions.exhaustion import Exhaustion
from dndsim.conditions.frightened import Frightened
from dndsim.conditions.grappled import Grappled
from dndsim.conditions.incapacitated import Incapacitated
from dndsim.conditions.invisible import Invisible
from dndsim.conditions.paralyzed import Paralyzed
from dndsim.conditions.petrified import Petrified
from dndsim.conditions.poisoned import Poisoned
from dndsim.conditions.prone import Prone
from dndsim.conditions.registry import CONDITIONS
from dndsim.conditions.restrained import Restrained
from dndsim.conditions.stunned import Stunned
from dndsim.conditions.unconscious import Unconscious
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect, RepeatSave
from dndsim.creatures.stats import Armour, StatBlock
from dndsim.engine.attack import PREVENTED, resolve_attack
from dndsim.engine.damage import resolve_damage
from dndsim.engine.healing import heal
from dndsim.engine.saves import saving_throw
from dndsim.engine.world import World
from dndsim.hooks import contexts
from dndsim.hooks.contexts import (
    AbilityCheckContext,
    ConditionContext,
    D20TestContext,
    InitiativeContext,
    RestContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.definitions import (
    ON_ABILITY_CHECK,
    ON_INITIATIVE_ROLL,
    ON_LONG_REST,
)
from dndsim.hooks.registry import Scope, all_hooks
from dndsim.hooks.source import HookSource
from dndsim.rules import enums
from dndsim.rules.enums import (
    Ability,
    ActionCost,
    DamageType,
    Outcome,
    SaveOutcome,
    SaveRepeat,
)
from weapon_fixtures import GREATSWORD, LONGBOW

SCORES: Final = MappingProxyType(
    {
        Ability.STRENGTH: 18,  # +4
        Ability.DEXTERITY: 14,  # +2
        Ability.CONSTITUTION: 10,
        Ability.INTELLIGENCE: 10,
        Ability.WISDOM: 10,
        Ability.CHARISMA: 10,
    }
)

AC: Final = 15
HP: Final = 40

HIT: Final = 10
"""A natural 10: 10 + 4 (Strength 18) + 3 (proficiency at level 5) = 17, which
clears AC 15 without being a 20."""

LOW: Final = 3
"""A natural 3: 3 + 7 = 10, short of AC 15 and not the automatic 1."""

HIGH: Final = 17
"""A natural 17: 17 + 7 = 24. Scripted beside `LOW`, the pair resolves to a hit
under advantage and a miss under disadvantage, and neither way is the number a
single die would have given."""

DAMAGE: Final = 13
"""2d6 rolled 5 + 4 = 9, plus the +4 Strength modifier."""

DEX: Final = Ability.DEXTERITY

ORIGIN: Final = Cell(0, 0)
EAST: Final = Cell(1, 0)
NORTH: Final = Cell(0, 1)
"""Three cells, each pair of them five feet apart — inside a greatsword's
reach, which is the only distance an attack here is made at."""


def combatant(name: str, *, cell: Cell = ORIGIN) -> Creature:
    """A level-5 martial with a greatsword, natural AC 15 and 40 hit points."""
    return Creature(
        name=name,
        stats=StatBlock(abilities=SCORES, max_hp=HP, level=5),
        position=cell,
        weapon=GREATSWORD,
        armour=Armour.natural(AC),
    )


def no_dice() -> ScriptedRng:
    """A generator scripted with nothing, which raises if anything is rolled."""
    return ScriptedRng([])


def impose(victim: Creature, condition: Condition) -> Effect:
    """Apply `condition` and return what is in force, refusing a no-op."""
    worn = victim.effects.apply(condition)
    assert worn is not None
    return worn


def attached(victim: Creature) -> list[str]:
    return [effect.name for effect in victim.effects]


def roll_initiative(victim: Creature) -> InitiativeContext:
    """Offer the Initiative roll's hook and hand back what the handlers saw."""
    ctx = InitiativeContext(creature=victim)
    victim.dispatch(ON_INITIATIVE_ROLL, ctx)
    ctx.close()
    return ctx


def make_check(victim: Creature, ability: Ability = DEX) -> AbilityCheckContext:
    """The same, for an ability check."""
    ctx = AbilityCheckContext(creature=victim, ability=ability)
    victim.dispatch(ON_ABILITY_CHECK, ctx)
    ctx.close()
    return ctx


def long_rest(victim: Creature) -> None:
    ctx = RestContext(creature=victim, is_long_rest=True)
    victim.dispatch(ON_LONG_REST, ctx)
    ctx.close()


# --- The attack-roll swings -------------------------------------------------

DISADVANTAGES_ITS_OWN_ATTACKS: Final = [
    Blinded,  # "your attack rolls have Disadvantage"
    Poisoned,  # "You have Disadvantage on attack rolls and ability checks"
    Prone,  # "You have Disadvantage on attack rolls"
    Restrained,  # "your attack rolls have Disadvantage"
    Unconscious,  # "You have the Incapacitated and Prone conditions"
]

IS_ATTACKED_WITH_ADVANTAGE: Final = [
    Blinded,  # "Attack rolls against you have Advantage"
    Paralyzed,  # "Attack rolls against you have Advantage"
    Prone,  # "An attack roll against you has Advantage if the attacker is
    # within 5 feet of you"
    Restrained,  # "Attack rolls against you have Advantage"
    Stunned,  # "Attack rolls against you have Advantage"
    Unconscious,  # "Attack rolls against you have Advantage"
]


@pytest.mark.parametrize("condition", DISADVANTAGES_ITS_OWN_ATTACKS)
def test_the_afflicted_creatures_own_attack_rolls_have_disadvantage(
    condition: type[Condition],
) -> None:
    """Scripted 17 then 3 resolves on the 3: 3 + 7 = 10, short of AC 15.

    A single die would take the 17 for 24 and hit, and the exhausted script is
    what says two d20s were drawn rather than one.
    """
    swinger, target = combatant("swinger"), combatant("target", cell=EAST)
    # Unconscious drops the weapon (`docs/decisions.md` § w2b); the roll is
    # what is under test.
    weapon = swinger.weapon
    impose(swinger, condition(swinger))
    rng = ScriptedRng([HIGH, LOW])

    outcome, damage = resolve_attack(swinger, target, rng=rng, weapon=weapon)

    assert outcome is Outcome.MISS
    assert damage == 0
    assert target.hp == HP
    assert rng.exhausted


@pytest.mark.parametrize("condition", IS_ATTACKED_WITH_ADVANTAGE)
def test_an_attack_on_the_afflicted_creature_has_advantage(
    condition: type[Condition],
) -> None:
    """Scripted 3 then 17 resolves on the 17: 17 + 7 = 24 against AC 15 hits,
    where the 3 alone would total 10 and miss. 2d6 (5 + 4 = 9) + 4 = 13, and
    from 5 feet Paralyzed and Unconscious make it a Critical Hit: 4d6 + 4 = 22."""
    swinger, target = combatant("swinger"), combatant("target", cell=EAST)
    impose(target, condition(target))
    critical = condition in (Paralyzed, Unconscious)
    rng = ScriptedRng([LOW, HIGH, *(5, 4) * (2 if critical else 1)])

    outcome, damage = resolve_attack(swinger, target, rng=rng)

    assert outcome is (Outcome.CRITICAL_HIT if critical else Outcome.HIT)
    assert damage == (22 if critical else DAMAGE)
    assert target.hp == HP - damage
    assert rng.exhausted


def test_being_incapacitated_alone_does_not_swing_an_attack_roll() -> None:
    """Incapacitated's four clauses are all about acting, not about being hit.

    So an attack on an Incapacitated creature is a flat roll — one d20, natural
    10 + 7 = 17 against AC 15, for 2d6 (5 + 4) + 4 = 13 — and the advantage the
    case above found under Paralyzed, Stunned and Unconscious is each of those
    conditions' own clause rather than something inherited from this one.
    """
    swinger, target = combatant("swinger"), combatant("target", cell=EAST)
    impose(target, Incapacitated(target))
    rng = ScriptedRng([HIT, 5, 4])

    outcome, damage = resolve_attack(swinger, target, rng=rng)

    assert outcome is Outcome.HIT
    assert damage == DAMAGE
    assert rng.exhausted


def test_an_invisible_creatures_own_attack_rolls_have_advantage() -> None:
    """ "your attack rolls have Advantage": scripted 3 then 17 resolves on the
    17 for 24 against AC 15, and the hit deals 2d6 (5 + 4) + 4 = 13."""
    swinger, target = combatant("unseen"), combatant("target", cell=EAST)
    impose(swinger, Invisible(swinger))
    rng = ScriptedRng([LOW, HIGH, 5, 4])

    outcome, damage = resolve_attack(swinger, target, rng=rng)

    assert outcome is Outcome.HIT
    assert damage == DAMAGE
    assert rng.exhausted


def test_an_attack_on_an_invisible_creature_has_disadvantage() -> None:
    """The other half of the same sentence: scripted 17 then 3 resolves on the
    3 for 3 + 7 = 10 against AC 15."""
    swinger, target = combatant("swinger"), combatant("unseen", cell=EAST)
    impose(target, Invisible(target))
    rng = ScriptedRng([HIGH, LOW])

    outcome, damage = resolve_attack(swinger, target, rng=rng)

    assert outcome is Outcome.MISS
    assert damage == 0
    assert target.hp == HP
    assert rng.exhausted


def test_a_petrified_creature_is_attacked_with_advantage_and_resists_it() -> None:
    """Both of Petrified's roll-facing clauses on one attack.

    "Attack rolls against you have Advantage": scripted 3 then 17 resolves on
    the 17 for 24 against AC 15. "You have Resistance to all damage": the
    2d6 (5 + 4) + 4 = 13 slashing is halved to 13 // 2 = 6 (XPHB, "Round
    Down"), so the statue loses 6 where an unresisting target loses 13.
    """
    swinger, statue = combatant("swinger"), combatant("statue", cell=EAST)
    impose(statue, Petrified(statue))
    rng = ScriptedRng([LOW, HIGH, 5, 4])

    outcome, damage = resolve_attack(swinger, statue, rng=rng)

    assert outcome is Outcome.HIT
    assert damage == 6
    assert statue.hp == HP - 6
    assert rng.exhausted


def test_a_frightened_creature_attacks_with_disadvantage() -> None:
    """ "You have Disadvantage on ability checks and attack rolls while the
    source of fear is within line of sight." Scripted 17 then 3 resolves on
    the 3: 3 + 7 = 10 against AC 15."""
    victim, dragon = combatant("victim"), combatant("dragon", cell=EAST)
    impose(victim, Frightened(victim, caster=dragon))
    rng = ScriptedRng([HIGH, LOW])

    outcome, damage = resolve_attack(victim, dragon, rng=rng)

    assert outcome is Outcome.MISS
    assert damage == 0
    assert rng.exhausted


# --- The two conditions written about the creature that imposed them --------


def test_a_grappled_creature_attacks_anyone_but_the_grappler_with_disadvantage() -> (
    None
):
    """ "You have Disadvantage on attack rolls against any target other than the
    grappler." Scripted 17 then 3 resolves on the 3 for 10 against AC 15."""
    victim = combatant("victim")
    grappler = combatant("grappler", cell=EAST)
    bystander = combatant("bystander", cell=NORTH)
    impose(victim, Grappled(victim, caster=grappler))
    rng = ScriptedRng([HIGH, LOW])

    outcome, damage = resolve_attack(victim, bystander, rng=rng)

    assert outcome is Outcome.MISS
    assert damage == 0
    assert bystander.hp == HP
    assert rng.exhausted


def test_a_grappled_creature_attacks_the_grappler_with_no_disadvantage() -> None:
    """The exception the same sentence names. One d20, not two: the scripted 17
    is the roll, for 17 + 7 = 24 against AC 15, and 2d6 (5 + 4) + 4 = 13."""
    victim = combatant("victim")
    grappler = combatant("grappler", cell=EAST)
    impose(victim, Grappled(victim, caster=grappler))
    rng = ScriptedRng([HIGH, 5, 4])

    outcome, damage = resolve_attack(victim, grappler, rng=rng)

    assert outcome is Outcome.HIT
    assert damage == DAMAGE
    assert grappler.hp == HP - DAMAGE
    assert rng.exhausted


def test_a_charmed_creature_cannot_attack_the_charmer() -> None:
    """ "You can't attack the charmer." Not a miss — an attack that does not
    happen, so `outcome` is None and no d20 is drawn (the empty script raises
    if one is)."""
    victim = combatant("victim")
    charmer = combatant("charmer", cell=EAST)
    impose(victim, Charmed(victim, caster=charmer))

    result = resolve_attack(victim, charmer, rng=no_dice())

    assert result is PREVENTED
    assert result.outcome is None
    assert result.damage_dealt == 0
    assert charmer.hp == HP


def test_a_charmed_creature_may_attack_anybody_else() -> None:
    """The clause names the charmer and nobody else: the same victim swings at
    a stranger for natural 10 + 7 = 17 against AC 15 and 2d6 (5 + 4) + 4 = 13,
    on one undisturbed d20."""
    victim = combatant("victim")
    charmer = combatant("charmer", cell=EAST)
    stranger = combatant("stranger", cell=NORTH)
    impose(victim, Charmed(victim, caster=charmer))
    rng = ScriptedRng([HIT, 5, 4])

    outcome, damage = resolve_attack(victim, stranger, rng=rng)

    assert outcome is Outcome.HIT
    assert damage == DAMAGE
    assert stranger.hp == HP - DAMAGE
    assert rng.exhausted


# --- Saving throws ----------------------------------------------------------


def test_a_restrained_creatures_dexterity_saves_have_disadvantage() -> None:
    """ "You have Disadvantage on Dexterity saving throws." Scripted 7 then 18
    resolves on the 7: 7 + 2 (Dexterity 14) = 9, which fails DC 11."""
    victim = combatant("victim")
    impose(victim, Restrained(victim))
    rng = ScriptedRng([7, 18])

    result = saving_throw(victim, ability=DEX, dc=11, rng=rng)

    assert result.total == 9
    assert result.outcome is SaveOutcome.FAILURE
    assert rng.exhausted


def test_a_restrained_creatures_other_saves_are_untouched() -> None:
    """The clause names one ability. The same creature's Strength save draws
    one d20 — the scripted 18 is never reached — for 7 + 4 (Strength 18) = 11,
    which makes DC 11 where the Dexterity save above failed it."""
    victim = combatant("victim")
    impose(victim, Restrained(victim))
    rng = ScriptedRng([7, 18])

    result = saving_throw(victim, ability=Ability.STRENGTH, dc=11, rng=rng)

    assert result.total == 11
    assert result.outcome is SaveOutcome.SUCCESS
    assert rng.remaining == 1


# --- Ability checks ---------------------------------------------------------


def test_a_poisoned_creatures_ability_checks_have_disadvantage() -> None:
    """The check half of "You have Disadvantage on attack rolls and ability
    checks"."""
    victim = combatant("victim")
    impose(victim, Poisoned(victim))

    ctx = make_check(victim)

    assert ctx.had_disadvantage
    assert ctx.disadvantage_sources == ("poisoned: poisoned",)


def test_a_frightened_creatures_ability_checks_have_disadvantage() -> None:
    """The check half of "You have Disadvantage on ability checks and attack
    rolls while the source of fear is within line of sight"."""
    victim, dragon = combatant("victim"), combatant("dragon", cell=EAST)
    impose(victim, Frightened(victim, caster=dragon))

    ctx = make_check(victim)

    assert ctx.had_disadvantage
    assert ctx.disadvantage_sources == ("frightened: frightened",)


# --- The Initiative roll ----------------------------------------------------

SURPRISED_ON_INITIATIVE: Final = [
    Incapacitated,  # "If you're Incapacitated when you roll Initiative, you
    # have Disadvantage on the roll"
    Paralyzed,  # each of the four below says "You have the Incapacitated
    Petrified,  # condition", so the clause above is theirs too
    Stunned,
    Unconscious,
]


@pytest.mark.parametrize("condition", SURPRISED_ON_INITIATIVE)
def test_an_incapacitated_creature_rolls_initiative_with_disadvantage(
    condition: type[Condition],
) -> None:
    """Incapacitated, and each condition that includes it through its base's
    handler, rolls Initiative with Disadvantage."""
    victim = combatant("victim")
    impose(victim, condition(victim))

    ctx = roll_initiative(victim)

    assert ctx.had_disadvantage
    assert not ctx.had_advantage


def test_an_invisible_creature_rolls_initiative_with_advantage() -> None:
    """ "If you're Invisible when you roll Initiative, you have Advantage on the
    roll"."""
    victim = combatant("victim")
    impose(victim, Invisible(victim))

    ctx = roll_initiative(victim)

    assert ctx.had_advantage
    assert ctx.advantage_sources == ("invisible: invisible",)


# --- Exhaustion -------------------------------------------------------------


def test_exhaustion_is_the_exception_and_a_second_application_is_a_level() -> None:
    """ "This condition is cumulative. Each time you receive it, you gain 1
    Exhaustion level" — the glossary's declared exception to "A condition
    doesn't stack with itself".

    Three applications are one condition at level 3, which the roll is what
    proves: 13 + 2 (Dexterity 14) - 2 * 3 = 9. A second condition beside the
    first would be two reductions of some other size, and a refusal to
    accumulate would leave 13 + 2 - 2 = 13.
    """
    weary = combatant("weary")
    first = impose(weary, Exhaustion(weary))

    assert weary.effects.apply(Exhaustion(weary)) is None
    assert weary.effects.apply(Exhaustion(weary)) is None
    assert list(weary.effects) == [first]

    result = saving_throw(weary, ability=DEX, dc=11, rng=ScriptedRng([13]))
    assert result.total == 9


@pytest.mark.parametrize(("levels", "total"), [(1, 13), (2, 11), (3, 9)])
def test_a_d20_test_is_reduced_by_two_times_the_exhaustion_level(
    levels: int, total: int
) -> None:
    """ "When you make a D20 Test, the roll is reduced by 2 times your
    Exhaustion level": 13 + 2 (Dexterity 14) - 2 * level, so 13, 11 and 9.

    DC 13 is cleared at one level and missed at two.
    """
    weary = combatant("weary")
    for _ in range(levels):
        weary.effects.apply(Exhaustion(weary))

    result = saving_throw(weary, ability=DEX, dc=13, rng=ScriptedRng([13]))

    assert result.total == total
    assert result.outcome is (
        SaveOutcome.SUCCESS if total >= 13 else SaveOutcome.FAILURE
    )


def test_exhaustion_reduces_the_attack_roll_too() -> None:
    """An attack roll is a D20 Test: natural 10 + 7 - 2 = 15 meets AC 15 at one
    level, and 10 + 7 - 4 = 14 misses it at two. 2d6 (5 + 4) + 4 = 13 — the
    reduction is on the roll and not on the damage."""
    swinger, target = combatant("weary"), combatant("target", cell=EAST)
    impose(swinger, Exhaustion(swinger))

    first = resolve_attack(swinger, target, rng=ScriptedRng([HIT, 5, 4]))
    assert first == (Outcome.HIT, DAMAGE)

    swinger.effects.apply(Exhaustion(swinger))
    second = resolve_attack(swinger, target, rng=ScriptedRng([HIT]))
    assert second == (Outcome.MISS, 0)


def test_exhaustion_reaches_every_d20_test_the_registry_defines() -> None:
    """The clause is about D20 Tests and not about a list of six rolls.

    Which hooks those are is the registry's answer: a hook that hands out a
    `D20TestContext` is a D20 Test. Those that are not the *owner's* test are
    the defender's end of an attack declaration and what an observer is told —
    the roll there is another creature's, and reducing it would exhaust the
    wrong one.
    """
    d20_tests = {
        spec.name
        for spec in all_hooks()
        if issubclass(getattr(contexts, spec.context), D20TestContext)
    }
    somebody_elses = {"on_incoming_attack_declared"} | {
        spec.name for spec in all_hooks() if spec.scope is Scope.OBSERVER
    }
    declared = {handler.spec.name for handler in Exhaustion.HANDLERS}

    assert d20_tests - somebody_elses <= declared
    assert declared & somebody_elses == set()


def test_a_long_rest_removes_one_exhaustion_level() -> None:
    """ "Finishing a Long Rest removes 1 of your Exhaustion levels." From level
    2 that leaves level 1, so the save the level-2 case failed now reads
    13 + 2 - 2 = 13 and clears DC 13."""
    weary = combatant("weary")
    weary.effects.apply(Exhaustion(weary))
    weary.effects.apply(Exhaustion(weary))

    long_rest(weary)

    assert attached(weary) == ["exhaustion"]
    result = saving_throw(weary, ability=DEX, dc=13, rng=ScriptedRng([13]))
    assert result.total == 13


@pytest.mark.parametrize("player_character", [True, False])
def test_a_creature_dies_at_its_sixth_exhaustion_level(player_character: bool) -> None:
    """ "You die if your Exhaustion level is 6." """
    weary = Creature(
        name="weary",
        stats=StatBlock(abilities=SCORES, max_hp=HP, level=5),
        position=ORIGIN,
        player_character=player_character,
    )
    world = World(rng=no_dice())
    world.seat(weary, "heroes")
    for _ in range(5):
        weary.effects.apply(Exhaustion(weary))
    assert not weary.dead
    assert weary.hp == HP

    weary.effects.apply(Exhaustion(weary))

    assert weary.dead


def test_the_condition_ends_when_its_last_level_is_removed() -> None:
    """ "When your Exhaustion level reaches 0, the condition ends." Nothing is
    attached and nothing is reduced: 13 + 2 = 15."""
    weary = combatant("weary")
    weary.effects.apply(Exhaustion(weary))

    long_rest(weary)

    assert attached(weary) == []
    result = saving_throw(weary, ability=DEX, dc=13, rng=ScriptedRng([13]))
    assert result.total == 15


# --- Immunity, and what one condition leaves behind -------------------------


def test_a_petrified_creature_cannot_be_poisoned() -> None:
    """ "You have Immunity to the Poisoned condition": the application lands
    nothing, so the statue's attack roll is not given the Disadvantage the
    Poisoned condition would have imposed — natural 10 + 7 = 17 on one d20
    hits AC 15 for 2d6 (5 + 4) + 4 = 13."""
    statue, target = combatant("statue"), combatant("target", cell=EAST)
    impose(statue, Petrified(statue))

    assert statue.effects.apply(Poisoned(statue)) is None
    assert attached(statue) == ["petrified"]

    rng = ScriptedRng([HIT, 5, 4])
    assert resolve_attack(statue, target, rng=rng) == (Outcome.HIT, DAMAGE)
    assert rng.exhausted


def test_the_same_poison_lands_on_a_creature_that_is_not_petrified() -> None:
    """The control for the case above, which a store that refused every
    Poisoned condition would also pass."""
    victim, target = combatant("victim"), combatant("target", cell=EAST)

    assert victim.effects.apply(Poisoned(victim)) is not None
    assert attached(victim) == ["poisoned"]

    rng = ScriptedRng([HIGH, LOW])
    assert resolve_attack(victim, target, rng=rng) == (Outcome.MISS, 0)
    assert rng.exhausted


def test_unconscious_leaves_prone_attached_when_it_ends() -> None:
    """ "When this condition ends, you remain Prone." Unconscious is gone and
    Prone is on, so the creature's own attacks still have Disadvantage:
    scripted 17 then 3 resolves on the 3 for 3 + 7 = 10 against AC 15."""
    sleeper, target = combatant("sleeper"), combatant("target", cell=EAST)
    worn = impose(sleeper, Unconscious(sleeper))

    sleeper.effects.remove(worn)
    sleeper.pick_up_weapon()

    assert attached(sleeper) == ["prone"]
    rng = ScriptedRng([HIGH, LOW])
    assert resolve_attack(sleeper, target, rng=rng) == (Outcome.MISS, 0)
    assert rng.exhausted


# --- Unconscious: "you drop whatever you're holding" (debt #48) ---------------


def test_unconscious_drops_whatever_is_held_where_it_falls() -> None:
    sleeper = combatant("sleeper", cell=NORTH)
    impose(sleeper, Unconscious(sleeper))
    assert sleeper.weapon is None
    assert sleeper.dropped == ((GREATSWORD, NORTH),)


def test_unconscious_with_empty_hands_drops_nothing() -> None:
    sleeper = combatant("sleeper")
    sleeper.weapon = None
    impose(sleeper, Unconscious(sleeper))
    assert (sleeper.weapon, sleeper.dropped) == (None, ())


def test_the_drop_clause_is_no_longer_declared_a_gap() -> None:
    assert not any("#48" in entry for entry in Unconscious.NEEDS_HOOK)
    assert not any("drop whatever" in entry for entry in Unconscious.NEEDS_HOOK)


def test_a_player_character_dropped_to_zero_drops_its_weapon() -> None:
    """40 damage on 40 hit points: 0 left over, short of the maximum, so
    Unconscious rather than dead — and the greatsword is on the floor."""
    hero = player_character("hero")
    resolve_damage(hero, {DamageType.SLASHING: HP}, rng=no_dice())
    assert hero.hp == 0 and not hero.dead
    assert (hero.weapon, hero.dropped) == (None, ((GREATSWORD, ORIGIN),))


def test_unconscious_is_gained_and_lost_by_name_across_two_sources() -> None:
    """A spell's Unconscious, then the drop's `Downed`: one gain. The spell
    ending leaves the drop's Unconscious and changes nothing. Healing ends that
    one: Prone is gained and Unconscious is lost."""
    hero = player_character("hero")
    watcher = ConditionWatcher(hero)
    hero.attach(watcher)

    spell = impose(hero, Unconscious(hero))
    resolve_damage(hero, {DamageType.SLASHING: HP}, rng=no_dice())
    assert watcher.seen == ["gained:unconscious"]

    hero.effects.remove(spell)
    assert watcher.seen == ["gained:unconscious"]

    heal(hero, rng=no_dice(), flat=5)
    assert watcher.seen == ["gained:unconscious", "gained:prone", "lost:unconscious"]
    assert attached(hero) == ["prone"]


def test_a_healed_character_picks_its_weapon_up_and_swings_it() -> None:
    """Healed to 5 and Prone, it picks the greatsword up from where it fell
    and attacks at Disadvantage: scripted 17 then 3 resolves on the 3, 3 + 7 =
    10 against AC 15, a miss — with the greatsword, not a refusal."""
    hero, target = player_character("hero"), combatant("target", cell=EAST)
    resolve_damage(hero, {DamageType.SLASHING: HP}, rng=no_dice())
    heal(hero, rng=no_dice(), flat=5)
    assert hero.weapon is None

    hero.pick_up_weapon()

    rng = ScriptedRng([HIGH, LOW])
    assert resolve_attack(hero, target, rng=rng) == (Outcome.MISS, 0)
    assert rng.exhausted


def test_deafened_changes_nothing_a_combat_round_can_see() -> None:
    """Deafened's one clause is an ability check that requires hearing, and
    nothing in a combat round is decided by hearing.

    One d20, natural 10 + 7 = 17 against AC 15, and 2d6 (5 + 4) + 4 = 13.
    """
    victim, target = combatant("victim"), combatant("target", cell=EAST)
    impose(victim, Deafened(victim))

    rng = ScriptedRng([HIT, 5, 4])
    assert resolve_attack(victim, target, rng=rng) == (Outcome.HIT, DAMAGE)
    assert rng.exhausted
    assert not make_check(victim).had_disadvantage


# --- The structural properties ----------------------------------------------


def test_every_condition_name_has_exactly_one_implementation() -> None:
    """The glossary "defines these conditions" and names fifteen; `CONDITIONS`
    is the one place a name is tied to the behaviour."""
    assert set(CONDITIONS) == set(enums.Condition)
    assert len(CONDITIONS) == 15
    assert len(set(CONDITIONS.values())) == 15
    assert all(cls.CONDITION is name for name, cls in CONDITIONS.items())


@pytest.mark.parametrize("condition", [Charmed, Frightened, Grappled])
def test_a_condition_written_about_its_imposer_refuses_to_arrive_without_one(
    condition: type[SourcedCondition],
) -> None:
    """Charmed, Frightened and Grappled raise when built without a caster
    (`docs/decisions.md` § w1h)."""
    victim = combatant("victim")

    with pytest.raises(ValueError, match="no caster"):
        condition(victim)


@pytest.mark.parametrize("condition", [Charmed, Frightened, Grappled])
def test_a_condition_written_about_its_imposer_takes_a_repeat_save(
    condition: type[SourcedCondition],
) -> None:
    victim, imposer = combatant("victim"), combatant("imposer", cell=EAST)
    save = RepeatSave(Ability.WISDOM, 13, SaveRepeat.TURN_END)
    worn = condition(victim, caster=imposer, repeat_save=save)
    assert worn.repeat_save == save


# --- A condition applied while it is held (`docs/decisions.md` § w4i) ---------

HELD_ONCE_AN_APPLICATION: Final = [
    condition
    for condition in CONDITIONS.values()
    if condition not in (Exhaustion, Grappled)
]


def times(victim: Creature, condition: type[Condition], count: int) -> list[Effect]:
    """`count` applications of `condition`, all by one imposer standing east."""
    imposer = combatant("imposer", cell=EAST)
    return [impose(victim, condition(victim, caster=imposer)) for _ in range(count)]


@pytest.mark.parametrize("last", [0, 1], ids=["first-outlasts", "second-outlasts"])
@pytest.mark.parametrize("condition", HELD_ONCE_AN_APPLICATION)
def test_a_condition_is_held_until_its_last_application_ends(
    condition: type[Condition], last: int
) -> None:
    victim = combatant("victim")
    watcher = ConditionWatcher(victim)
    victim.attach(watcher)
    name = condition.CONDITION.value

    held = times(victim, condition, 2)
    assert held[0] is not held[1]
    assert list(victim.effects) == held

    victim.effects.remove(held[1 - last])
    assert victim.has_condition(condition.CONDITION)
    assert watcher.seen == [f"gained:{name}"]

    victim.effects.remove(held[last])
    assert not victim.has_condition(condition.CONDITION)
    assert [seen for seen in watcher.seen if seen.endswith(name)] == [
        f"gained:{name}",
        f"lost:{name}",
    ]


def test_each_application_keeps_its_own_caster_and_repeat_save() -> None:
    victim = combatant("victim")
    casters = combatant("one", cell=EAST), combatant("two", cell=NORTH)
    saves = (
        RepeatSave(Ability.WISDOM, 13, SaveRepeat.TURN_END),
        RepeatSave(Ability.CONSTITUTION, 17, SaveRepeat.TURN_START),
    )
    for caster, save in zip(casters, saves, strict=True):
        impose(victim, Poisoned(victim, caster=caster, repeat_save=save))

    first, second = victim.effects
    assert (first.caster, second.caster) == casters
    assert (first.repeat_save, second.repeat_save) == saves


def rolls_under(condition: type[Condition], count: int) -> dict[str, object]:
    """What a creature holding `count` applications of `condition` rolls, and
    is dealt, each on a fresh creature. A roll is given with the dice it left."""
    seen: dict[str, object] = {}

    def fresh() -> tuple[Creature, ScriptedRng]:
        victim = combatant("victim")
        times(victim, condition, count)
        return victim, ScriptedRng([LOW, HIGH, *(5, 4) * 4])

    victim, rng = fresh()
    seen["own attack"] = (
        *resolve_attack(
            victim, combatant("target", cell=EAST), rng=rng, weapon=GREATSWORD
        ),
        rng.remaining,
    )
    for label, cell, weapon in (
        ("near", EAST, GREATSWORD),
        ("far", Cell(6, 0), LONGBOW),
    ):
        victim, rng = fresh()
        swinger = combatant("swinger", cell=cell)
        world = World(rng=rng)
        world.seat(swinger, "monsters")
        world.seat(victim, "heroes")
        result = resolve_attack(swinger, victim, rng=rng, weapon=weapon, world=world)
        seen[f"{label} attack"] = (*result, victim.hp, rng.remaining)
    for ability in Ability:
        victim, rng = fresh()
        save = saving_throw(victim, ability=ability, dc=15, rng=rng)
        seen[f"{ability} save"] = (save.outcome, save.total, rng.remaining)
        check = make_check(victim, ability)
        seen[f"{ability} check"] = (check.had_advantage, check.had_disadvantage)
    victim, rng = fresh()
    initiative = roll_initiative(victim)
    seen["initiative"] = (initiative.had_advantage, initiative.had_disadvantage)
    seen["can do"] = (victim.speed_ft, victim.incapacitated, victim.dead)
    victim.economy.turn_started(victim.speed_ft)
    seen["can spend"] = [victim.economy.can_spend(cost) for cost in ActionCost]
    resolve_damage(victim, {DamageType.SLASHING: 13}, rng=rng)
    seen["damaged to"] = victim.hp
    return seen


@pytest.mark.parametrize("condition", HELD_ONCE_AN_APPLICATION)
def test_two_applications_do_what_one_does(condition: type[Condition]) -> None:
    """ "A condition doesn't stack with itself"."""
    assert rolls_under(condition, 2) == rolls_under(condition, 1)


def test_two_petrified_halve_damage_once() -> None:
    """13 halved is 6, not 3: 40 - 6 = 34."""
    statue = combatant("statue")
    times(statue, Petrified, 2)
    resolve_damage(statue, {DamageType.SLASHING: 13}, rng=no_dice())
    assert statue.hp == 34


def test_a_creature_charmed_by_two_may_attack_neither() -> None:
    """The first charm over, its charmer is attacked on one d20, 10 + 7 against
    AC 15, and the other still is not."""
    victim = combatant("victim")
    one, two = combatant("one", cell=EAST), combatant("two", cell=NORTH)
    charm = impose(victim, Charmed(victim, caster=one))
    impose(victim, Charmed(victim, caster=two))
    for charmer in (one, two):
        assert resolve_attack(victim, charmer, rng=no_dice()) is PREVENTED

    victim.effects.remove(charm)

    rng = ScriptedRng([HIT, 5, 4])
    assert resolve_attack(victim, one, rng=rng) == (Outcome.HIT, DAMAGE)
    assert resolve_attack(victim, two, rng=no_dice()) is PREVENTED


@pytest.mark.parametrize(
    ("hidden", "afraid"),
    [((), True), ((0,), True), ((1,), True), ((0, 1), False)],
    ids=["both-seen", "second-seen", "first-seen", "neither-seen"],
)
def test_a_creature_frightened_by_two_has_disadvantage_while_it_sees_either(
    hidden: tuple[int, ...], afraid: bool
) -> None:
    victim = combatant("victim")
    sources = combatant("one", cell=EAST), combatant("two", cell=NORTH)
    fears = [impose(victim, Frightened(victim, caster=each)) for each in sources]
    for index in hidden:
        impose(sources[index], Invisible(sources[index]))
    assert make_check(victim).had_disadvantage is afraid

    victim.effects.remove(fears[0])
    assert make_check(victim).had_disadvantage is (1 not in hidden)


def test_grappled_is_held_once_per_grappler() -> None:
    victim = combatant("victim")
    one, two = combatant("one", cell=EAST), combatant("two", cell=NORTH)
    first = impose(victim, Grappled(victim, caster=one))

    assert victim.effects.apply(Grappled(victim, caster=one)) is first
    second = impose(victim, Grappled(victim, caster=two))

    assert list(victim.effects) == [first, second]


@pytest.mark.parametrize("last", [0, 1], ids=["first-outlasts", "second-outlasts"])
def test_two_unconscious_leave_one_prone_when_the_last_ends(last: int) -> None:
    sleeper = combatant("sleeper")
    held = times(sleeper, Unconscious, 2)

    sleeper.effects.remove(held[1 - last])
    assert list(sleeper.effects) == [held[last]]

    sleeper.effects.remove(held[last])
    assert attached(sleeper) == ["prone"]


def test_a_composed_condition_inherits_its_bases_handlers() -> None:
    """Paralyzed, Petrified, Stunned and Unconscious each say "You have the
    Incapacitated condition", and Unconscious also has Prone's — so each holds
    every hook its bases declared and not only its own."""
    incapacitated = {handler.spec.name for handler in Incapacitated.HANDLERS}
    prone = {handler.spec.name for handler in Prone.HANDLERS}

    for composed in (Paralyzed, Petrified, Stunned, Unconscious):
        assert incapacitated <= {h.spec.name for h in composed.HANDLERS}
    assert prone <= {handler.spec.name for handler in Unconscious.HANDLERS}


def test_a_composed_condition_inherits_its_bases_declared_gaps() -> None:
    """A composed condition's `NEEDS_HOOK` and `APPROXIMATED` include its
    bases' entries as well as its own (`docs/decisions.md` § w1h)."""
    for composed in (Paralyzed, Petrified, Stunned, Unconscious):
        assert set(Incapacitated.NEEDS_HOOK) <= set(composed.NEEDS_HOOK)
    assert set(Prone.NEEDS_HOOK) <= set(Unconscious.NEEDS_HOOK)
    assert set(Prone.APPROXIMATED) <= set(Unconscious.APPROXIMATED)
    assert Incapacitated.NEEDS_HOOK


# --- No condition named in the engine ---------------------------------------

CONDITION_WORDS: Final = frozenset(member.value for member in enums.Condition)

UNCONSCIOUS_EXEMPTION: Final = frozenset({("healing.py", "unconscious")})


def _identifiers(path: Path) -> set[str]:
    """Every identifier in `path`, lowercased, with comments and strings left
    out: the claim below is about code, not about the prose beside it."""
    with path.open("rb") as handle:
        return {
            token.string.lower()
            for token in tokenize.tokenize(handle.readline)
            if token.type == tokenize.NAME
        }


def test_no_condition_is_named_anywhere_in_the_engine() -> None:
    """No identifier in `engine/`, `hooks/` or `core/` names a condition, apart
    from `Unconscious` in `engine/healing.py` (`docs/decisions.md` § w1h,
    § w1j)."""
    roots = (engine.__file__, hooks.__file__, core.__file__)
    named = {
        (path.name, identifier)
        for root in roots
        for path in sorted(Path(root).parent.glob("*.py"))
        for identifier in _identifiers(path)
        for word in CONDITION_WORDS
        if word in identifier
    } - UNCONSCIOUS_EXEMPTION

    assert named == set()


def player_character(name: str) -> Creature:
    """`combatant()`, but one who makes death saving throws at 0 hit points."""
    return Creature(
        name=name,
        stats=StatBlock(abilities=SCORES, max_hp=HP, level=5),
        position=ORIGIN,
        weapon=GREATSWORD,
        armour=Armour.natural(AC),
        player_character=True,
    )


class ConditionWatcher(HookSource):
    """Records each condition gained and lost, by name, in order."""

    __slots__ = ("seen",)

    ID = "test.condition_watcher"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.seen: list[str] = []

    @hook("on_condition_gained")
    def gained(self, ctx: ConditionContext) -> R:
        self.seen.append(f"gained:{ctx.condition.value}")
        return R.APPLIED

    @hook("on_condition_lost")
    def lost(self, ctx: ConditionContext) -> R:
        self.seen.append(f"lost:{ctx.condition.value}")
        return R.APPLIED


# --- Speed and incapacitation (`docs/decisions.md` § w2c) -----------------------------


@pytest.mark.parametrize(
    "condition", [Grappled, Paralyzed, Petrified, Restrained, Unconscious]
)
def test_a_speed_zero_condition_sets_speed_to_zero(condition: type[Condition]) -> None:
    """ "Your Speed is 0 and can't increase." — on a Speed of 30."""
    victim, grappler = combatant("victim"), combatant("grappler", cell=EAST)
    assert victim.speed_ft == 30
    if issubclass(condition, SourcedCondition):
        worn = impose(victim, condition(victim, caster=grappler))
    else:
        worn = impose(victim, condition(victim))
    assert victim.speed_ft == 0
    victim.effects.remove(worn)
    assert victim.speed_ft == 30


@pytest.mark.parametrize(
    "condition",
    [Blinded, Deafened, Incapacitated, Invisible, Poisoned, Prone, Stunned],
)
def test_the_other_conditions_leave_speed_alone(condition: type[Condition]) -> None:
    victim = combatant("victim")
    impose(victim, condition(victim))
    assert victim.speed_ft == 30


@pytest.mark.parametrize(("levels", "speed"), [(1, 25), (2, 20), (3, 15), (5, 5)])
def test_exhaustion_reduces_speed_by_five_feet_a_level(levels: int, speed: int) -> None:
    """ "Your Speed is reduced by a number of feet equal to 5 times your
    Exhaustion level." 30 - 5 x level."""
    victim = combatant("victim")
    for _ in range(levels):
        victim.effects.apply(Exhaustion(victim))
    assert victim.speed_ft == speed


def test_exhaustion_cannot_take_speed_below_zero() -> None:
    """Speed 10 at Exhaustion 3: 10 - 15 floors at 0."""
    victim = Creature(
        name="slow",
        stats=StatBlock(abilities=SCORES, max_hp=HP, speed_ft=10),
        position=ORIGIN,
    )
    for _ in range(3):
        victim.effects.apply(Exhaustion(victim))
    assert victim.speed_ft == 0


def test_speed_zero_wins_over_a_reduction() -> None:
    victim, grappler = combatant("victim"), combatant("grappler", cell=EAST)
    victim.effects.apply(Exhaustion(victim))
    impose(victim, Grappled(victim, caster=grappler))
    assert victim.speed_ft == 0


@pytest.mark.parametrize(
    ("condition", "incapacitates"),
    [
        (Incapacitated, True),
        (Paralyzed, True),
        (Petrified, True),
        (Stunned, True),
        (Unconscious, True),
        (Blinded, False),
        (Poisoned, False),
        (Prone, False),
        (Restrained, False),
    ],
)
def test_incapacitated_and_the_four_that_include_it_incapacitate(
    condition: type[Condition], incapacitates: bool
) -> None:
    victim = combatant("victim")
    worn = impose(victim, condition(victim))
    assert victim.incapacitated is incapacitates
    victim.effects.remove(worn)
    assert not victim.incapacitated


def test_the_speed_and_incapacitation_gaps_are_no_longer_declared() -> None:
    """No condition names the Speed or incapacitation gaps `docs/decisions.md`
    § w2c closed."""
    for condition in CONDITIONS.values():
        for entry in condition.NEEDS_HOOK + condition.APPROXIMATED:
            assert "#41" not in entry and "#47" not in entry, (condition, entry)


def test_the_automatic_failures_are_no_longer_declared_gaps() -> None:
    for condition in CONDITIONS.values():
        for entry in condition.NEEDS_HOOK:
            assert "#37" not in entry and "#38" not in entry, (condition, entry)
