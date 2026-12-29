"""`measure()` passes a feature that does what it declares and names the fault of
one that does not.

Each feature here is test-local. Unless a trial says otherwise the owner is
level 5 with Strength 18 and a longsword: 1d8 + 4 at +7 against AC 15. The foe
hits the owner's AC 11 at +7 on 4 or more, 0.85, for 2d6 + 3, twice a turn. The
numbers are large, and Advantage comes with a bonus, so that few attacks decide.
"""

import re
from collections.abc import Mapping, Sequence
from typing import Any, ClassVar, Final

import pytest
from measure import Report, measure
from trial import ALLY, FOE, ORDER, OWNER, Trial, set_stage

from dndsim.actions.base import Action
from dndsim.apl.apl import Entry
from dndsim.apl.expr import AplLoadError
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect, RepeatSave
from dndsim.creatures.stats import Armour, Weapon
from dndsim.engine.attack import resolve_attack
from dndsim.engine.healing import heal
from dndsim.engine.saves import force_save
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Expectation, Feature, Tables
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.features.classes.rogue.uncanny_dodge import UncannyDodge
from dndsim.features.params import Param
from dndsim.features.perturbation import (
    Halved,
    Minus,
    Perturbation,
    Reduced,
    Resistance,
    Save,
)
from dndsim.hooks.contexts import (
    Against,
    Amount,
    AttackDeclaredContext,
    AttackRollContext,
    DamageTakenContext,
    DealDamage,
    EncounterContext,
    ForceSave,
    GiveEffect,
    HitContext,
    IncomingDamageContext,
    MissContext,
    SaveResolvedContext,
    SavingThrowContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, ActionCost, DamageType, SaveOutcome, SaveRepeat
from interaction_fixtures import TABLES
from weapon_fixtures import LONGBOW, RAPIER

STRONG: Final = {Ability.STRENGTH: 18}
MINUTE: Final = Duration.minutes(1)
ONE_ROUND: Final = Duration.rounds(1)
THREE_ROUNDS: Final = Duration.rounds(3)
NEXT_START: Final = Duration.until_start_of_next_turn_of(ORDER[OWNER])
NEXT_END: Final = Duration.until_end_of_next_turn_of(ORDER[OWNER])
SLASHING: Final = frozenset({DamageType.SLASHING})
FIRE: Final = frozenset({DamageType.FIRE})
SMITE: Final = Amount("1d8", flat=2)

ARBALEST: Final = Weapon(
    name="Arbalest",
    damage=20,
    damage_type=DamageType.PIERCING,
    range_ft=(150, 600),
    ranged=True,
)
AFAR: Final[Mapping[str, Any]] = {
    "abilities": {Ability.DEXTERITY: 18},
    "weapon": ARBALEST,
    "distance_ft": 30,
}
"""An owner at +7 for 24 that nobody attacks: fewer attacks decide it."""


def report(feature: type[Feature], attacks: int = 20_000, **setup: Any) -> Report:
    """`measure()` of `feature` by the owner the module describes, but for what
    `setup` says of the trial."""
    return measure(Trial(feature, attacks=attacks, **({"abilities": STRONG} | setup)))


def assert_right(found: Report) -> None:
    """Nothing is wrong and nothing went unmeasured."""
    assert found == Report(), "\n".join((*found.faults, *found.unmeasured))


def assert_wrong(found: Report, pattern: str) -> None:
    """`pattern` is in the faults."""
    faults = "\n".join(found.faults)
    assert re.search(pattern, faults), f"no {pattern!r} in {faults or 'no faults'}"


# --- what the features are made of ------------------------------------------------

USE: Final = "test.stat_use"


class Local(Feature):
    """A test-local feature."""

    __slots__ = ()

    ID = "test.stat_local"
    SOURCE_REF = ("test", "A sentence here.")


class Used(Local):
    """One the owner uses as a Bonus Action."""

    __slots__ = ()

    ID = "test.stat_used"
    COMMANDS: ClassVar[tuple[str, ...]] = (USE,)

    def commands(self, world: World) -> Sequence[Action[Any]]:
        return (Use(self.creature, self, world),)

    def ready(self, world: World) -> bool:
        """Whether there is a use for it now."""
        return True

    def use(self, world: World, rng: Rng) -> None:
        """Do it."""


class Use(Action[None]):
    """Uses a `Used` feature."""

    __slots__ = ("feature", "world")

    ID: ClassVar[str] = USE
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def __init__(self, actor: Creature, feature: Used, world: World) -> None:
        super().__init__(actor)
        self.feature = feature
        self.world = world

    def _permits(self) -> bool:
        return self.feature.ready(self.world)

    def _perform(self, rng: Rng) -> None:
        self.feature.use(self.world, rng)


def named(world: World, name: str) -> Creature:
    """The creature of that name."""
    return next(creature for creature in world if creature.name == name)


class Gives(Used):
    """Puts `EFFECT` on the creature `ON` for `LASTS`, unless it saves against
    `SAVE`, whenever it is not on it."""

    __slots__ = ()

    ID = "test.stat_gives"
    EFFECT: ClassVar[type[Effect]]
    ON: ClassVar[str] = OWNER
    LASTS: ClassVar[Duration] = MINUTE
    SAVE: ClassVar[tuple[Ability, int] | None] = None
    REPEATS: ClassVar[SaveRepeat | None] = None
    AGAIN: ClassVar[bool] = False
    """Whether it is used while it still lasts."""

    def ready(self, world: World) -> bool:
        held = named(world, self.ON).effects
        return self.AGAIN or not any(type(one) is self.EFFECT for one in held)

    def use(self, world: World, rng: Rng) -> None:
        target = named(world, self.ON)
        repeat = None
        if self.SAVE is not None:
            ability, dc = self.SAVE
            (result,) = force_save(
                self.creature, (target,), ability=ability, dc=dc, rng=rng, log=world.log
            )
            if result.outcome is SaveOutcome.SUCCESS:
                return
            if self.REPEATS is not None:
                repeat = RepeatSave(ability, dc, self.REPEATS)
        target.effects.apply(
            self.EFFECT(
                target, duration=self.LASTS, caster=self.creature, repeat_save=repeat
            )
        )


# --- the owner's attacks ----------------------------------------------------------


class Guided(Effect):
    """+20 to its holder's attack rolls."""

    __slots__ = ()

    ID = "test.stat_guided"

    @hook("on_declare_attack")
    def guide(self, ctx: AttackDeclaredContext) -> R:
        ctx.bonus.add(flat=20)
        return R.APPLIED


class ToHit(Gives):
    """Declares the +20 it gives: against AC 28, from a 20 to all but a 1."""

    __slots__ = ()

    ID = "test.stat_to_hit"
    EFFECT = Guided
    BUFF_PROFILE = Perturbation(to_hit=20, duration=MINUTE)
    EXPECTATION: ClassVar[Expectation | str | None] = {"hit": 0.95}


class ToHitLess(ToHit):
    """Declares 17 of the 20: 0.80 more hits for 0.90."""

    __slots__ = ()

    ID = "test.stat_to_hit_less"
    BUFF_PROFILE = Perturbation(to_hit=17, duration=MINUTE)
    EXPECTATION = {"hit": 0.85}


class Blessed(Local):
    """+4d8 to every attack roll, always."""

    __slots__ = ()

    ID = "test.stat_blessed"
    BUFF_PROFILE: ClassVar[Perturbation | None] = Perturbation(to_hit=Amount("4d8"))

    @hook("on_declare_attack")
    def bless(self, ctx: AttackDeclaredContext) -> R:
        ctx.bonus.add(dice="4d8")
        return R.APPLIED


class Aiming(Effect):
    """+10 and Advantage on its holder's attack rolls."""

    __slots__ = ()

    ID = "test.stat_aiming"

    @hook("on_declare_attack")
    def aim(self, ctx: AttackDeclaredContext) -> R:
        ctx.bonus.add(flat=10)
        ctx.grant_advantage(self.name)
        return R.APPLIED


class Advantage(Gives):
    """Against AC 23: 0.25 of the rolls hit, 0.75 with the +10, and with
    Advantage 1 - 0.25^2 = 0.9375."""

    __slots__ = ()

    ID = "test.stat_advantage"
    EFFECT = Aiming
    BUFF_PROFILE = Perturbation(to_hit=10, advantage=True, duration=MINUTE)
    EXPECTATION: ClassVar[Expectation | str | None] = {"hit": 0.9375}


class AdvantageUntold(Advantage):
    """Declares the +10 alone."""

    __slots__ = ()

    ID = "test.stat_advantage_untold"
    BUFF_PROFILE = Perturbation(to_hit=10, duration=MINUTE)
    EXPECTATION = {"hit": 0.75}


class Vow(Effect):
    """+10 and Advantage on its caster's attack rolls against its holder."""

    __slots__ = ()

    ID = "test.stat_vow"

    @hook("on_incoming_attack_declared")
    def favour(self, ctx: AttackDeclaredContext) -> R:
        if ctx.attacker is not self.caster:
            return R.SKIPPED
        ctx.bonus.add(flat=10)
        ctx.grant_advantage(self.name)
        return R.APPLIED


class Vows(Gives):
    """The same for the owner alone, by an effect on the foe: the authoring
    skill has it declared as the owner's."""

    __slots__ = ()

    ID = "test.stat_vows"
    EFFECT = Vow
    ON = FOE
    BUFF_PROFILE = Perturbation(to_hit=10, advantage=True, duration=MINUTE)


class Smites(Local):
    """1d8 + 2 on every hit: 0.95 * 6.5 + 0.05 * 4.5 = 6.4 a round at AC 9."""

    __slots__ = ()

    ID = "test.stat_smites"
    BUFF_PROFILE: ClassVar[Perturbation | None] = Perturbation(damage_per_hit=SMITE)
    EXPECTATION: ClassVar[Expectation | str | None] = {"dealt": 6.4}

    @hook("on_hit")
    def smite(self, ctx: HitContext) -> R:
        ctx.damage.add(dice="1d8", flat=2)
        return R.APPLIED


class SmitesTwice(Smites):
    """The same with two attacks a round, where the first one's dice are ones
    the second has without it."""

    __slots__ = ()

    ID = "test.stat_smites_twice"
    EXPECTATION = "not asked here"


class SmitesTenPercentShort(Smites):
    """Declares what an implementation 10% below it would be short of."""

    __slots__ = ()

    ID = "test.stat_smites_short"
    EXPECTATION = {"dealt": 6.4 / 0.9}


class SmitesTenPercentOver(Smites):
    """Declares 5.8 where 6.4 is dealt."""

    __slots__ = ()

    ID = "test.stat_smites_over"
    EXPECTATION = {"dealt": 5.8}


class SmitesFlat(Smites):
    """Declares a flat 8 for its 1d8 + 2, which is 6.5 and doubles."""

    __slots__ = ()

    ID = "test.stat_smites_flat"
    BUFF_PROFILE = Perturbation(damage_per_hit=8)
    EXPECTATION = "not asked here"


class Marked(Effect):
    """What marks how long its holder makes a second attack."""

    __slots__ = ()

    ID = "test.stat_marked"


class Doubles(Local):
    """Two attacks to the Attack action, the second worth 0.95 * 24 = 22.8 a
    round with an arbalest at AC 9."""

    __slots__ = ()

    ID = "test.stat_doubles"
    BUFF_PROFILE = Perturbation(extra_attacks=1)
    EXPECTATION: ClassVar[Expectation | str | None] = {"dealt": 22.8}

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.economy.allow_attacks(2)


class DoublesAsTwo(Doubles):
    """Declares two more where there is one."""

    __slots__ = ()

    ID = "test.stat_doubles_as_two"
    BUFF_PROFILE = Perturbation(extra_attacks=2)
    EXPECTATION = "not asked here"


class DoublesForAMinute(Gives):
    """The second attack from the turn it is used on."""

    __slots__ = ()

    ID = "test.stat_doubles_for_a_minute"
    EFFECT = Marked
    BUFF_PROFILE: ClassVar[Perturbation | None] = Perturbation(
        extra_attacks=1, duration=MINUTE
    )
    EXPECTATION: ClassVar[Expectation | str | None] = {"dealt": 22.8}

    def use(self, world: World, rng: Rng) -> None:
        super().use(world, rng)
        self.creature.economy.allow_attacks(2)


class DoublesForAMinuteUntrue(DoublesForAMinute):
    """Declares the second attack, and only marks its owner."""

    __slots__ = ()

    ID = "test.stat_doubles_for_a_minute_untrue"
    EXPECTATION = "not asked here"

    def use(self, world: World, rng: Rng) -> None:
        Gives.use(self, world, rng)


class Flurry(Used):
    """One more attack, as a Bonus Action."""

    __slots__ = ()

    ID = "test.stat_flurry"
    BUFF_PROFILE = Perturbation(extra_attacks=1)

    def use(self, world: World, rng: Rng) -> None:
        resolve_attack(
            self.creature, named(world, FOE), rng=rng, log=world.log, world=world
        )


class Keen(Effect):
    """What marks how long its holder's Critical Hits come early."""

    __slots__ = ()

    ID = "test.stat_keen"


class CritRange(Gives):
    """Critical Hits on 2 to 20 while it lasts."""

    __slots__ = ()

    ID = "test.stat_crit_range"
    EFFECT = Keen
    BUFF_PROFILE = Perturbation(crit_range=2, duration=MINUTE)
    EXPECTATION: ClassVar[Expectation | str | None] = {"crit": 0.95}

    def use(self, world: World, rng: Rng) -> None:
        super().use(world, rng)
        self.creature.crit_threshold = 2


class CritRangeFour(CritRange):
    """Declares 4 for its 2: 0.80 more Critical Hits for 0.90."""

    __slots__ = ()

    ID = "test.stat_crit_range_four"
    BUFF_PROFILE = Perturbation(crit_range=4, duration=MINUTE)
    EXPECTATION = {"crit": 0.85}


class ImprovedCritical(Local):
    """Critical Hits on 2 to 20, always, by the stat the Champion's sets."""

    __slots__ = ()

    ID = "test.stat_improved_critical"
    BUFF_PROFILE = Perturbation(crit_range=2)

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.crit_threshold = 2


class AllyGuided(Gives):
    """+20 to the ally's attack rolls."""

    __slots__ = ()

    ID = "test.stat_ally_guided"
    EFFECT = Guided
    ON = ALLY
    BUFF_PROFILE = Perturbation(to_hit=20, targets="allies", duration=MINUTE)


# --- the attacks on it ------------------------------------------------------------


class Shielded(Effect):
    """+17 to its holder's Armor Class."""

    __slots__ = ()

    ID = "test.stat_shielded"

    @hook("on_incoming_attack_declared")
    def shield(self, ctx: AttackDeclaredContext) -> R:
        ctx.ac_bonus.add(flat=17)
        return R.APPLIED


class ArmorClass(Gives):
    """AC 28, which +7 hits on a 20 alone. Each of two attacks a round is kept
    off for 0.80 of 10, so 16 a round."""

    __slots__ = ()

    ID = "test.stat_armor_class"
    EFFECT = Shielded
    BUFF_PROFILE = Perturbation(target_ac=17, duration=MINUTE)
    EXPECTATION: ClassVar[Expectation | str | None] = {"taken": -16.0}


class ArmorClassLess(ArmorClass):
    """Declares 14 of the 17: 0.70 for 0.80."""

    __slots__ = ()

    ID = "test.stat_armor_class_less"
    BUFF_PROFILE = Perturbation(target_ac=14, duration=MINUTE)
    EXPECTATION = {"taken": -14.0}


class Parries(Local):
    """Takes 3 off each attack that hits its owner."""

    __slots__ = ()

    ID = "test.stat_parries"
    BUFF_PROFILE: ClassVar[Perturbation | None] = Perturbation(target_ac=3)

    @hook("on_hit_taken")
    def parry(self, ctx: HitContext) -> R:
        ctx.roll.subtract(flat=3)
        return R.APPLIED


class ParriesLess(Parries):
    """Declares 6 for the 3."""

    __slots__ = ()

    ID = "test.stat_parries_less"
    BUFF_PROFILE = Perturbation(target_ac=6)


class Corrects(Local):
    """Adds 1d8 to each attack that misses."""

    __slots__ = ()

    ID = "test.stat_corrects"
    BUFF_PROFILE: ClassVar[Perturbation | None] = Perturbation(to_hit=Amount("1d8"))

    @hook("on_miss")
    def correct(self, ctx: MissContext) -> R:
        ctx.roll.add(dice="1d8")
        return R.APPLIED


class CorrectsMore(Corrects):
    """Declares 8 for the 1d8."""

    __slots__ = ()

    ID = "test.stat_corrects_more"
    BUFF_PROFILE = Perturbation(to_hit=8)


class Persists(Local):
    """Adds 1d8 to each save its owner fails."""

    __slots__ = ()

    ID = "test.stat_persists"
    BUFF_PROFILE = Perturbation(target_save=Amount("1d8"))

    @hook("on_save_resolved")
    def persist(self, ctx: SaveResolvedContext) -> R:
        if not ctx.failed:
            return R.SKIPPED
        ctx.roll.add(dice="1d8")
        return R.APPLIED


class Steadfast(Effect):
    """+17 to its holder's saves."""

    __slots__ = ()

    ID = "test.stat_steadfast"

    @hook("on_saving_throw")
    def steady(self, ctx: SavingThrowContext) -> R:
        ctx.bonus.add(flat=17)
        return R.APPLIED


class OwnSaves(Gives):
    """+17 to the owner's saves: at Wisdom 1, from 0.85 failed to none."""

    __slots__ = ()

    ID = "test.stat_own_saves"
    EFFECT = Steadfast
    BUFF_PROFILE = Perturbation(target_save=17, duration=MINUTE)


class OwnSavesLess(OwnSaves):
    """Declares 14 of the 17: 0.15 still failed."""

    __slots__ = ()

    ID = "test.stat_own_saves_less"
    BUFF_PROFILE = Perturbation(target_save=14, duration=MINUTE)


class FoeSaves(Gives):
    """+17 to the foe's saves, which is no kindness to its enemies: the ally's
    save fails 0.65 of the time without it and never with it."""

    __slots__ = ()

    ID = "test.stat_foe_saves"
    EFFECT = Steadfast
    ON = FOE
    DEBUFF_PROFILE = Perturbation(target_save=17, targets="target", duration=MINUTE)


class Exposed(Effect):
    """8 off its holder's Armor Class, and Advantage against it."""

    __slots__ = ()

    ID = "test.stat_exposed"

    @hook("on_incoming_attack_declared")
    def expose(self, ctx: AttackDeclaredContext) -> R:
        ctx.ac_bonus.add(flat=-8)
        ctx.grant_advantage(self.name)
        return R.APPLIED


class FoeExposed(Gives):
    """Advantage against the foe."""

    __slots__ = ()

    ID = "test.stat_foe_exposed"
    EFFECT: ClassVar[type[Effect]] = Exposed
    ON = FOE
    DEBUFF_PROFILE: ClassVar[Perturbation | None] = Perturbation(
        target_ac=-8, advantage_against=True, targets="target", duration=MINUTE
    )


class FoeExposedToOwner(FoeExposed):
    """Declares Advantage for the owner alone, and gives it to the ally too."""

    __slots__ = ()

    ID = "test.stat_foe_exposed_to_owner"
    BUFF_PROFILE = Perturbation(advantage=True, duration=MINUTE)
    DEBUFF_PROFILE = None


class Reckless(Exposed):
    """The same, and +10 and Advantage on its holder's attack rolls."""

    __slots__ = ()

    ID = "test.stat_reckless"

    @hook("on_declare_attack")
    def swing(self, ctx: AttackDeclaredContext) -> R:
        ctx.bonus.add(flat=10)
        ctx.grant_advantage(self.name)
        return R.APPLIED


class BothWays(Gives):
    """Declares both halves of its bargain, until the owner's next turn. At AC
    22 the foe hits on 15 or more, then on 7 or more, 0.70, and with Advantage
    1 - 0.30^2 = 0.91."""

    __slots__ = ()

    ID = "test.stat_both_ways"
    EFFECT = Reckless
    LASTS = NEXT_START
    BUFF_PROFILE = Perturbation(
        to_hit=10,
        advantage=True,
        target_ac=-8,
        advantage_against=True,
        duration=NEXT_START,
    )
    EXPECTATION: ClassVar[Expectation | str | None] = {"foe_hit": 0.91}


class HalfTold(BothWays):
    """Leaves out what it costs, and declares 0.82 of the foe's attacks hit."""

    __slots__ = ()

    ID = "test.stat_half_told"
    BUFF_PROFILE = Perturbation(to_hit=10, advantage=True, duration=NEXT_START)
    EXPECTATION = {"foe_hit": 0.82}


class Blurred(Effect):
    """+8 to its holder's Armor Class, and Disadvantage against it."""

    __slots__ = ()

    ID = "test.stat_blurred"

    @hook("on_incoming_attack_declared")
    def blur(self, ctx: AttackDeclaredContext) -> R:
        ctx.ac_bonus.add(flat=8)
        ctx.impose_disadvantage(self.name)
        return R.APPLIED


class SelfBlurred(Gives):
    """Declares both, for the attacks on the owner."""

    __slots__ = ()

    ID = "test.stat_self_blurred"
    EFFECT = Blurred
    BUFF_PROFILE = Perturbation(target_ac=8, their_disadvantage=True, duration=MINUTE)


class Shaken(Effect):
    """2d8 off its holder's attack rolls, and Disadvantage on them."""

    __slots__ = ()

    ID = "test.stat_shaken"

    @hook("on_declare_attack")
    def shake(self, ctx: AttackDeclaredContext) -> R:
        ctx.impose_disadvantage(self.name)
        return R.APPLIED

    @hook("on_attack_rolled")
    def weaken(self, ctx: AttackRollContext) -> R:
        ctx.roll.subtract(dice="2d8")
        return R.APPLIED


class FoeShaken(Gives):
    """Declares both, for the foe's attacks on anyone."""

    __slots__ = ()

    ID = "test.stat_foe_shaken"
    EFFECT = Shaken
    ON = FOE
    DEBUFF_PROFILE: ClassVar[Perturbation | None] = Perturbation(
        to_hit=Minus(Amount("2d8")),
        their_disadvantage=True,
        targets="target",
        duration=MINUTE,
    )


class FoeShakenUntold(FoeShaken):
    """Leaves the Disadvantage out."""

    __slots__ = ()

    ID = "test.stat_foe_shaken_untold"
    DEBUFF_PROFILE = Perturbation(
        to_hit=Minus(Amount("2d8")), targets="target", duration=MINUTE
    )


class FoeShakenAsBlur(FoeShaken):
    """Declares it of the attacks on the owner alone; the ally's are kept off
    too."""

    __slots__ = ()

    ID = "test.stat_foe_shaken_as_blur"
    DEBUFF_PROFILE = None
    BUFF_PROFILE = Perturbation(their_disadvantage=True, duration=MINUTE)


# --- damage taken -----------------------------------------------------------------


class Fireproof(Effect):
    """Resistance to Fire."""

    __slots__ = ()

    ID = "test.stat_fireproof"

    @hook("on_incoming_damage")
    def resist(self, ctx: IncomingDamageContext) -> R:
        ctx.add_resistance(DamageType.FIRE)
        return R.APPLIED


class Resists(Gives):
    """Resistance to Fire."""

    __slots__ = ()

    ID = "test.stat_resists"
    EFFECT = Fireproof
    BUFF_PROFILE = Perturbation(damage_taken=Resistance(FIRE), duration=MINUTE)


class ResistsAll(Resists):
    """Declares Resistance to every type for the one it has."""

    __slots__ = ()

    ID = "test.stat_resists_all"
    BUFF_PROFILE = Perturbation(damage_taken=Resistance(), duration=MINUTE)


class ResistsAnother(Resists):
    """Declares Slashing for its Fire."""

    __slots__ = ()

    ID = "test.stat_resists_another"
    BUFF_PROFILE = Perturbation(damage_taken=Resistance(SLASHING), duration=MINUTE)


class ResistsCold(Gives):
    """Declares Resistance to a type nobody in a trial deals, and gives none."""

    __slots__ = ()

    ID = "test.stat_resists_cold"
    EFFECT = Keen
    BUFF_PROFILE = Perturbation(
        damage_taken=Resistance(frozenset({DamageType.COLD})), duration=MINUTE
    )


class Halves(Local):
    """Halves every hit."""

    __slots__ = ()

    ID = "test.stat_halves"
    BUFF_PROFILE = Perturbation(damage_taken=Halved())

    @hook("on_incoming_damage")
    def halve(self, ctx: IncomingDamageContext) -> R:
        ctx.halve(self.ID)
        return R.APPLIED


class HalvesAsReduced(Halves):
    """Declares 4 less for its half."""

    __slots__ = ()

    ID = "test.stat_halves_as_reduced"
    BUFF_PROFILE = Perturbation(damage_taken=Reduced(Amount(flat=4)))


class Reduces(Local):
    """3 less from every hit."""

    __slots__ = ()

    ID = "test.stat_reduces"
    BUFF_PROFILE = Perturbation(damage_taken=Reduced(Amount(flat=3)))

    @hook("on_incoming_damage")
    def reduce(self, ctx: IncomingDamageContext) -> R:
        ctx.reduce(flat=3)
        return R.APPLIED


class ReducesFire(Local):
    """1d6 less from every hit of Fire."""

    __slots__ = ()

    ID = "test.stat_reduces_fire"
    BUFF_PROFILE = Perturbation(damage_taken=Reduced(Amount("1d6"), FIRE))

    @hook("on_incoming_damage")
    def reduce(self, ctx: IncomingDamageContext) -> R:
        if DamageType.FIRE not in ctx.amounts:
            return R.SKIPPED
        ctx.reduce(dice="1d6", types=FIRE)
        return R.APPLIED


class ReducesByDice(Local):
    """1d6 less from every hit, of the two each turn alike."""

    __slots__ = ()

    ID = "test.stat_reduces_by_dice"
    BUFF_PROFILE = Perturbation(damage_taken=Reduced(Amount("1d6")))

    @hook("on_incoming_damage")
    def reduce(self, ctx: IncomingDamageContext) -> R:
        ctx.reduce(dice="1d6")
        return R.APPLIED


# --- saves, repeats and what else ends an effect ----------------------------------


class Held(Effect):
    """Its holder takes no actions."""

    __slots__ = ()

    ID = "test.stat_held"
    INCAPACITATES = True


class Denies(Gives):
    """Takes the foe's turn away until the owner's next, with no save."""

    __slots__ = ()

    ID = "test.stat_denies"
    EFFECT: ClassVar[type[Effect]] = Held
    ON = FOE
    LASTS = NEXT_START
    DEBUFF_PROFILE: ClassVar[Perturbation | None] = Perturbation(
        action_denied=True, targets="target", duration=NEXT_START
    )


class DeniesNothing(Denies):
    """Declares the foe's actions denied, and only shakes it."""

    __slots__ = ()

    ID = "test.stat_denies_nothing"
    EFFECT = Shaken


class HoldsEnd(Gives):
    """An Intelligence save at DC 13 or no actions for three rounds, repeated
    as each turn ends. The foe adds -4, so it fails on 16 or less, 0.80."""

    __slots__ = ()

    ID = "test.stat_holds_end"
    EFFECT: ClassVar[type[Effect]] = Held
    ON = FOE
    LASTS = THREE_ROUNDS
    SAVE: ClassVar[tuple[Ability, int] | None] = (Ability.INTELLIGENCE, 13)
    REPEATS: ClassVar[SaveRepeat | None] = SaveRepeat.TURN_END
    DEBUFF_PROFILE: ClassVar[Perturbation | None] = Perturbation(
        action_denied=True,
        targets="target",
        duration=THREE_ROUNDS,
        save=Save(Ability.INTELLIGENCE, 13),
        repeat=SaveRepeat.TURN_END,
    )
    EXPECTATION: ClassVar[Expectation | str | None] = {"foe_save_failed": 0.80}


class HoldsWise(HoldsEnd):
    """The same with a Wisdom save, which the foe's -1 fails on 13 or less."""

    __slots__ = ()

    ID = "test.stat_holds_wise"
    SAVE = (Ability.WISDOM, 13)
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        targets="target",
        duration=THREE_ROUNDS,
        save=Save(Ability.WISDOM, 13),
        repeat=SaveRepeat.TURN_END,
    )
    EXPECTATION = "not asked here"


class HoldsStart(HoldsEnd):
    """The same for one round, repeated as the turn starts: what fails twice,
    0.64, loses its turn."""

    __slots__ = ()

    ID = "test.stat_holds_start"
    LASTS = ONE_ROUND
    REPEATS = SaveRepeat.TURN_START
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        targets="target",
        duration=ONE_ROUND,
        save=Save(Ability.INTELLIGENCE, 13),
        repeat=SaveRepeat.TURN_START,
    )


class HoldsWrongRate(HoldsEnd):
    """Declares a failure rate of 0.72, a tenth under."""

    __slots__ = ()

    ID = "test.stat_holds_wrong_rate"
    EXPECTATION = {"foe_save_failed": 0.72}


class HoldsWrongAbility(HoldsEnd):
    """Declares a Dexterity save for its Intelligence one."""

    __slots__ = ()

    ID = "test.stat_holds_wrong_ability"
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        targets="target",
        duration=THREE_ROUNDS,
        save=Save(Ability.DEXTERITY, 13),
        repeat=SaveRepeat.TURN_END,
    )
    EXPECTATION = "not asked here"


class HoldsWrongDc(HoldsEnd):
    """Declares DC 15 for its 13."""

    __slots__ = ()

    ID = "test.stat_holds_wrong_dc"
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        targets="target",
        duration=THREE_ROUNDS,
        save=Save(Ability.INTELLIGENCE, 15),
        repeat=SaveRepeat.TURN_END,
    )
    EXPECTATION = "not asked here"


class HoldsNoSave(HoldsEnd):
    """Declares no save at all."""

    __slots__ = ()

    ID = "test.stat_holds_no_save"
    DEBUFF_PROFILE = Perturbation(
        action_denied=True, targets="target", duration=THREE_ROUNDS
    )
    EXPECTATION = "not asked here"


class HoldsNeverSaved(HoldsEnd):
    """Declares a save it never asks for."""

    __slots__ = ()

    ID = "test.stat_holds_never_saved"
    SAVE = None
    EXPECTATION = "not asked here"


class HoldsUnrepeated(HoldsEnd):
    """Does not declare that the save is repeated."""

    __slots__ = ()

    ID = "test.stat_holds_unrepeated"
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        targets="target",
        duration=THREE_ROUNDS,
        save=Save(Ability.INTELLIGENCE, 13),
    )
    EXPECTATION = "not asked here"


class HoldsRepeatedElsewhere(HoldsStart):
    """Declares the repeat at the wrong end of the turn, 0.80 for 0.64."""

    __slots__ = ()

    ID = "test.stat_holds_repeated_elsewhere"
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        targets="target",
        duration=ONE_ROUND,
        save=Save(Ability.INTELLIGENCE, 13),
        repeat=SaveRepeat.TURN_END,
    )
    EXPECTATION = "not asked here"


class HoldsForLess(HoldsEnd):
    """Lasts one round of the minute it declares."""

    __slots__ = ()

    ID = "test.stat_holds_for_less"
    LASTS = Duration.rounds(1)
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        targets="target",
        duration=MINUTE,
        save=Save(Ability.INTELLIGENCE, 13),
        repeat=SaveRepeat.TURN_END,
    )
    EXPECTATION = "not asked here"


class SpellHold(HoldsEnd):
    """Declares its save against the owner's spell save DC."""

    __slots__ = ()

    ID = "test.stat_spell_hold"
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        targets="target",
        duration=MINUTE,
        save=Save(Ability.INTELLIGENCE),
        repeat=SaveRepeat.TURN_END,
    )


class Weakened(Exposed):
    """5 off its holder's saves, and off its Armor Class with Advantage."""

    __slots__ = ()

    ID = "test.stat_weakened"

    @hook("on_saving_throw")
    def weaken(self, ctx: SavingThrowContext) -> R:
        ctx.bonus.add(flat=-5)
        return R.APPLIED


class WeakensItsOwnRepeat(HoldsEnd):
    """Takes 5 off the very save that ends it. The foe's -1 fails the first on
    17 or less, 0.85, and its -6 always fails the rest."""

    __slots__ = ()

    ID = "test.stat_weakens_its_own_repeat"
    EFFECT = Weakened
    SAVE = (Ability.WISDOM, 17)
    DEBUFF_PROFILE = Perturbation(
        target_ac=-8,
        advantage_against=True,
        target_save=-5,
        targets="target",
        duration=THREE_ROUNDS,
        save=Save(Ability.WISDOM, 17),
        repeat=SaveRepeat.TURN_END,
    )
    EXPECTATION = "not asked here"


class Dazed(Held):
    """Ends when its holder takes damage."""

    __slots__ = ("holder",)

    ID = "test.stat_dazed"

    def __init__(self, owner: Creature, **kwargs: Any) -> None:
        super().__init__(owner, **kwargs)
        self.holder = owner

    @hook("on_damage_taken")
    def wake(self, ctx: DamageTakenContext) -> R:
        self.holder.effects.remove(self)
        return R.APPLIED


class Dazes(Gives):
    """No actions for a round, or until it is hurt: at AC 24 the owner's
    attack and the ally's each miss it with 0.80."""

    __slots__ = ()

    ID = "test.stat_dazes"
    EFFECT: ClassVar[type[Effect]] = Dazed
    ON = FOE
    LASTS = ONE_ROUND
    DEBUFF_PROFILE: ClassVar[Perturbation | None] = Perturbation(
        action_denied=True, targets="target", duration=ONE_ROUND, ends_on_damage=True
    )


class Unsteady(Effect):
    """Subtracts 5 from its holder's saves."""

    __slots__ = ()

    ID = "test.stat_unsteady"

    @hook("on_saving_throw")
    def unsteady(self, ctx: SavingThrowContext) -> R:
        ctx.bonus.add(flat=-5)
        return R.APPLIED


class DazedAndWeak(Dazed):
    """Subtracts 5 from its holder's saves besides."""

    __slots__ = ()

    ID = "test.stat_dazed_and_weak"

    @hook("on_saving_throw")
    def weaken(self, ctx: SavingThrowContext) -> R:
        ctx.bonus.add(flat=-5)
        return R.APPLIED


class DazesAndWeakens(Dazes):
    """The ally's forced save hurts the foe either way, so it always wakes."""

    __slots__ = ()

    ID = "test.stat_dazes_and_weakens"
    EFFECT = DazedAndWeak
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        target_save=-5,
        targets="target",
        duration=ONE_ROUND,
        ends_on_damage=True,
    )


class HoldsAgain(HoldsEnd):
    """Used every turn, held or not, until the end of the owner's next."""

    __slots__ = ()

    ID = "test.stat_holds_again"
    LASTS = Duration.until_end_of_next_turn_of(ORDER[OWNER])
    AGAIN = True
    REPEATS: ClassVar[SaveRepeat | None] = None
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        targets="target",
        duration=LASTS,
        save=Save(Ability.INTELLIGENCE, 13),
    )


class HoldsAgainRepeated(HoldsAgain):
    """The same, repeated as each of the foe's turns ends."""

    __slots__ = ()

    ID = "test.stat_holds_again_repeated"
    REPEATS = SaveRepeat.TURN_END
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        targets="target",
        duration=HoldsAgain.LASTS,
        save=Save(Ability.INTELLIGENCE, 13),
        repeat=SaveRepeat.TURN_END,
    )


class HoldsAgainForLess(HoldsAgain):
    """Declares that it ends as the owner's next turn starts."""

    __slots__ = ()

    ID = "test.stat_holds_again_for_less"
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        targets="target",
        duration=NEXT_START,
        save=Save(Ability.INTELLIGENCE, 13),
    )
    EXPECTATION = "not asked here"


class HoldsUntilSaved(HoldsEnd):
    """For a minute, and not used again until the save has ended it."""

    __slots__ = ()

    ID = "test.stat_holds_until_saved"
    LASTS = MINUTE
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        targets="target",
        duration=MINUTE,
        save=Save(Ability.INTELLIGENCE, 13),
        repeat=SaveRepeat.TURN_END,
    )


class HoldsAnew(HoldsUntilSaved):
    """The same, used every turn, held or not."""

    __slots__ = ()

    ID = "test.stat_holds_anew"
    AGAIN = True


class HoldsUntilSavedAndShields(HoldsUntilSaved):
    """Its owner is shielded anew every turn besides, held foe or not."""

    __slots__ = ()

    ID = "test.stat_holds_until_saved_and_shields"
    BUFF_PROFILE = Perturbation(target_ac=17, duration=MINUTE)

    def ready(self, world: World) -> bool:
        return True

    def use(self, world: World, rng: Rng) -> None:
        self.creature.effects.apply(
            Shielded(self.creature, duration=MINUTE, caster=self.creature)
        )
        if super().ready(world):
            super().use(world, rng)


class ShieldsBoth(Gives):
    """+17 to the Armor Class of the owner and of the ally."""

    __slots__ = ()

    ID = "test.stat_shields_both"
    EFFECT = Shielded
    BUFF_PROFILE: ClassVar[Perturbation | None] = Perturbation(
        target_ac=17, targets="allies", duration=MINUTE
    )

    def use(self, world: World, rng: Rng) -> None:
        for name in (OWNER, ALLY):
            target = named(world, name)
            target.effects.apply(
                Shielded(target, duration=MINUTE, caster=self.creature)
            )


class ShieldsBothAsSelf(ShieldsBoth):
    """Declares the owner's share alone."""

    __slots__ = ()

    ID = "test.stat_shields_both_as_self"
    BUFF_PROFILE = Perturbation(target_ac=17, duration=MINUTE)


class SmitesAndResistsCold(Smites):
    """Smites, and declares a Resistance to what nobody deals."""

    __slots__ = ()

    ID = "test.stat_smites_and_resists_cold"
    BUFF_PROFILE = Perturbation(
        damage_per_hit=SMITE,
        damage_taken=Resistance(frozenset({DamageType.COLD})),
    )
    EXPECTATION = "not asked here"


class OwnSavesAndFoesUntold(OwnSaves):
    """Declares the foe's saves worse too, which they are not."""

    __slots__ = ()

    ID = "test.stat_own_saves_and_foes_untold"
    DEBUFF_PROFILE = Perturbation(target_save=-10, targets="target", duration=MINUTE)
    EXPECTATION = "not asked here"


class Unsteadies(Local):
    """Each attack asks a Constitution save at DC 14, or 5 off the foe's saves
    until the end of the owner's next turn. The foe adds +6, so it fails on 7 or
    less, and is unsteady only at times."""

    __slots__ = ()

    ID = "test.stat_unsteadies"
    DEBUFF_PROFILE = Perturbation(
        target_save=-5,
        targets="target",
        duration=Duration.until_end_of_next_turn_of(ORDER[OWNER]),
        save=Save(Ability.CONSTITUTION, 14),
    )

    @hook("on_declare_attack")
    def ask(self, ctx: AttackDeclaredContext) -> R:
        lasts = Duration.until_end_of_next_turn_of(ORDER[OWNER])
        ctx.follow_up(
            ForceSave(
                (ctx.defender,),
                Ability.CONSTITUTION,
                14,
                self.owner,
                against=Against(self.ID),
                on_failure=lambda foe: (
                    GiveEffect(foe, Unsteady(foe, duration=lasts)),
                ),
            )
        )
        return R.APPLIED


class DazesForGood(Dazes):
    """Does not declare that damage ends it."""

    __slots__ = ()

    ID = "test.stat_dazes_for_good"
    DEBUFF_PROFILE = Perturbation(
        action_denied=True, targets="target", duration=ONE_ROUND
    )


class HoldsThroughDamage(Dazes):
    """Declares that damage ends it, which it does not."""

    __slots__ = ()

    ID = "test.stat_holds_through_damage"
    EFFECT = Held


# --- how long ---------------------------------------------------------------------


class ShieldForARound(Gives):
    """+17 AC until the owner's next turn."""

    __slots__ = ()

    ID = "test.stat_shield_for_a_round"
    EFFECT = Shielded
    LASTS = NEXT_START
    BUFF_PROFILE = Perturbation(target_ac=17, duration=NEXT_START)


class ShieldForAMinute(ShieldForARound):
    """Declares a minute for its one round."""

    __slots__ = ()

    ID = "test.stat_shield_for_a_minute"
    BUFF_PROFILE = Perturbation(target_ac=17, duration=MINUTE)


class ShieldForATurn(ShieldForARound):
    """Declares it over with the owner's turn, before anyone attacks the
    owner."""

    __slots__ = ()

    ID = "test.stat_shield_for_a_turn"
    BUFF_PROFILE = Perturbation(
        target_ac=17, duration=Duration.until_end_of_current_turn()
    )


class ExposedForLonger(FoeExposed):
    """Lasts through the owner's next attack, and declares that it ends before
    it: two owner's attacks and one of the ally's, for one of each."""

    __slots__ = ()

    ID = "test.stat_exposed_for_longer"
    LASTS = NEXT_END
    DEBUFF_PROFILE = Perturbation(
        target_ac=-8, advantage_against=True, targets="target", duration=NEXT_START
    )


class ShieldRenewed(Gives):
    """+17 AC until the end of the owner's next turn, used every turn."""

    __slots__ = ()

    ID = "test.stat_shield_renewed"
    EFFECT = Shielded
    LASTS = NEXT_END
    AGAIN = True
    BUFF_PROFILE = Perturbation(target_ac=17, duration=NEXT_END)


class ShieldFromTheStart(Local):
    """+17 AC for ten minutes, up as the fight begins."""

    __slots__ = ()

    ID = "test.stat_shield_from_the_start"
    BUFF_PROFILE = Perturbation(target_ac=17, duration=Duration.minutes(10))

    @hook("on_encounter_start")
    def raise_shield(self, ctx: EncounterContext) -> R:
        self.creature.effects.apply(
            Shielded(self.creature, duration=Duration.minutes(10))
        )
        return R.APPLIED


class SteadyAim(Effect):
    """+10 and Advantage on its holder's next attack roll, which uses it up."""

    __slots__ = ()

    ID = "test.stat_steady_aim"

    def __init__(self, owner: Creature, **kwargs: Any) -> None:
        super().__init__(owner, charges=1, **kwargs)

    @hook("on_declare_attack")
    def aim(self, ctx: AttackDeclaredContext) -> R:
        ctx.bonus.add(flat=10)
        ctx.grant_advantage(self.name)
        self.consume()
        return R.APPLIED


class Steadies(Gives):
    """That, on the owner's next attack roll this turn."""

    __slots__ = ()

    ID = "test.stat_steadies"
    EFFECT = SteadyAim
    LASTS = Duration.until_end_of_current_turn()
    BUFF_PROFILE = Perturbation(
        to_hit=10, advantage=True, duration=Duration.until_end_of_current_turn()
    )


# --- what a profile leaves out ----------------------------------------------------


class SmitesAndShields(Smites):
    """Declares the damage alone, and halves every hit it takes too."""

    __slots__ = ()

    ID = "test.stat_smites_and_shields"
    EXPECTATION = "not asked here"

    @hook("on_incoming_damage")
    def halve(self, ctx: IncomingDamageContext) -> R:
        ctx.halve(self.ID)
        return R.APPLIED


class SmitesAndShakes(Smites):
    """Declares the damage alone, and keeps an effect on the foe that spoils
    its attacks."""

    __slots__ = ()

    ID = "test.stat_smites_and_shakes"
    EXPECTATION = "not asked here"

    @hook("on_hit")
    def smite_and_shake(self, ctx: HitContext) -> R:
        ctx.apply_effect(ctx.defender, Shaken(ctx.defender, duration=MINUTE))
        return R.APPLIED


class ArmorClassAndThorns(ArmorClass):
    """Declares the Armor Class alone, and burns the foe whenever it hits."""

    __slots__ = ()

    ID = "test.stat_armor_class_and_thorns"
    EXPECTATION = "not asked here"

    @hook("on_hit_taken")
    def burn(self, ctx: HitContext) -> R:
        ctx.follow_up(
            DealDamage(ctx.attacker, Amount(flat=100), DamageType.FIRE, self.owner)
        )
        return R.APPLIED


class FoeSavesAndBurns(FoeSaves):
    """Declares the saves alone, and burns the foe on the ally's turn."""

    __slots__ = ()

    ID = "test.stat_foe_saves_and_burns"

    @hook("on_observed_hit")
    def burn(self, ctx: HitContext) -> R:
        if ctx.attacker.is_enemy_of(self.owner):
            return R.SKIPPED
        ctx.follow_up(
            DealDamage(ctx.defender, Amount(flat=100), DamageType.FIRE, self.owner)
        )
        return R.APPLIED


# --- what is neither right nor wrong ----------------------------------------------


class Hobbled(Effect):
    """Speed 0."""

    __slots__ = ()

    ID = "test.stat_hobbled"
    SPEED_ZERO = True


class Hobbles(Gives):
    """Speed 0, which a trial cannot show."""

    __slots__ = ()

    ID = "test.stat_hobbles"
    EFFECT: ClassVar[type[Effect]] = Hobbled
    ON = FOE
    DEBUFF_PROFILE: ClassVar[Perturbation | None] = Perturbation(
        speed=0, targets="target", duration=MINUTE
    )


class Pinned(Held):
    """Speed 0 as well."""

    __slots__ = ()

    ID = "test.stat_pinned"
    SPEED_ZERO = True


class Pins(Hobbles):
    """Declares both."""

    __slots__ = ()

    ID = "test.stat_pins"
    EFFECT = Pinned
    DEBUFF_PROFILE = Perturbation(
        speed=0, action_denied=True, targets="target", duration=MINUTE
    )


RIDDEN: Final = "test.stat_ridden"


class Rides(Local):
    """Takes a parameter under a gate it shares, and changes nothing."""

    __slots__ = ()

    ID = "test.stat_rides"
    PARAMS = (Param("smite", "whether to add it", default="0"),)

    @hook("on_hit", gate=RIDDEN)
    def add(self, ctx: HitContext) -> R:
        return R.APPLIED


class RidesToo(Rides):
    """Another under the same gate, with a parameter of its own."""

    __slots__ = ()

    ID = "test.stat_rides_too"
    PARAMS = (Param("burn", "whether to add it", default="0"),)


class SmitesWhenTold(Smites):
    """The smite, under the same gate, only when its parameter says so."""

    __slots__ = ()

    ID = "test.stat_smites_when_told"
    PARAMS = Rides.PARAMS

    @hook("on_hit", gate=RIDDEN)
    def smite(self, ctx: HitContext) -> R:
        return super().smite(ctx) if ctx.choices["smite"] else R.SKIPPED


class SmitesUnderGate(Smites):
    """The smite, under the same gate, whatever its parameters."""

    __slots__ = ()

    ID = "test.stat_smites_under_gate"

    @hook("on_hit", gate=RIDDEN)
    def smite(self, ctx: HitContext) -> R:
        return super().smite(ctx)


class Heals(Used):
    """4 hit points a round."""

    __slots__ = ()

    ID = "test.stat_heals"
    EXPECTATION: ClassVar[Expectation | str | None] = {"healed": 4}
    TIMES: ClassVar[int] = 99

    def ready(self, world: World) -> bool:
        return world.clock.now.round <= self.TIMES

    def use(self, world: World, rng: Rng) -> None:
        heal(self.creature, rng=rng, flat=4, healer=self.creature)


class HealsLess(Heals):
    """Declares 4.5 of its 4."""

    __slots__ = ()

    ID = "test.stat_heals_less"
    EXPECTATION = {"healed": 4.5}


class HealsThrice(Heals):
    """4 hit points in each of three rounds."""

    __slots__ = ()

    ID = "test.stat_heals_thrice"
    TIMES = 3
    EXPECTATION = {"healed": lambda at: 3 * 4 * (1 / at.rounds)}


class Misspelt(Smites):
    """Names a measure there is none of."""

    __slots__ = ()

    ID = "test.stat_misspelt"
    BUFF_PROFILE = None
    EXPECTATION = {"dpr": 6.4}


class DeclaresNothing(Smites):
    """Expects 0."""

    __slots__ = ()

    ID = "test.stat_declares_nothing"
    BUFF_PROFILE = None
    EXPECTATION = {"dealt": 0}


class NeverRolls(Smites):
    """Expects a rate of saves it never asks for."""

    __slots__ = ()

    ID = "test.stat_never_rolls"
    BUFF_PROFILE = None
    EXPECTATION = {"foe_save_failed": 0.5}


class NeverFires(Smites):
    """Smites whose handler never applies."""

    __slots__ = ()

    ID = "test.stat_never_fires"

    @hook("on_hit")
    def smite(self, ctx: HitContext) -> R:
        return R.SKIPPED


class SmitesUnprofiled(Smites):
    """1d8 + 2 on every hit, and no profile that says so."""

    __slots__ = ()

    ID = "test.stat_smites_unprofiled"
    BUFF_PROFILE = None


class BlessedUntold(Blessed):
    """+4d8 to every attack roll, and no profile that says so."""

    __slots__ = ()

    ID = "test.stat_blessed_untold"
    BUFF_PROFILE = None


class SavesForNothing(Local):
    """Each hit asks the foe for a save that decides nothing."""

    __slots__ = ()

    ID = "test.stat_saves_for_nothing"

    @hook("on_hit")
    def ask(self, ctx: HitContext) -> R:
        ctx.follow_up(
            ForceSave(
                (ctx.defender,),
                Ability.CONSTITUTION,
                12,
                self.owner,
                against=Against(self.ID),
            )
        )
        return R.APPLIED


# --- a right declaration passes ---------------------------------------------------


def cases(*rows: tuple[Any, ...]) -> list[Any]:
    """Each row as a parameter set named after its feature."""
    return [pytest.param(*row, id=row[0].ID.removeprefix("test.stat_")) for row in rows]


DEALT: Final = "the damage our side deals"
TAKEN: Final = "the damage our side takes"
TURNS: Final = "the turns a use lasts"

QUICK: Final = {"rounds": 3}
HARD: Final = {**AFAR, "target_ac": 28}
OPEN: Final = {**AFAR, "target_ac": 9}
FAIR: Final = {**AFAR, "target_ac": 22}
EASY: Final = {"target_ac": 9}
CLOSE: Final = {**AFAR, "target_ac": 23}
ARMOURED: Final = {"armour": Armour.natural(22), "target_ac": 23}
KEEN: Final = {**AFAR, "weapon": LONGBOW, "target_ac": 9}
ALONE: Final = {"target_ac": 28}
"""The foe hardly hits the ally, so what the owner is spared shows sooner."""
UNWISE: Final = {"abilities": {Ability.WISDOM: 1}}


@pytest.mark.parametrize(
    ("feature", "attacks", "setup"),
    cases(
        (ToHit, 8_000, HARD),
        (Blessed, 18_000, HARD),
        (Advantage, 26_000, CLOSE),
        (Vows, 26_000, CLOSE),
        (AllyGuided, 10_000, HARD),
        (Smites, 18_000, EASY),
        (Doubles, 6_000, OPEN),
        (DoublesForAMinute, 6_000, OPEN),
        (Flurry, 6_000, OPEN),
        (CritRange, 26_000, KEEN),
        (ImprovedCritical, 26_000, KEEN),
        (ArmorClass, 28_000, ALONE),
        (OwnSaves, 22_000, UNWISE),
        (FoeSaves, 34_000, AFAR),
        (FoeExposed, 21_000, FAIR),
        (BothWays, 60_000, ARMOURED),
        (SelfBlurred, 46_000, ALONE),
        (FoeShaken, 20_000, {}),
        (Resists, 25_000, {}),
        (Halves, 10_000, {}),
        (Reduces, 10_000, {}),
        (ReducesFire, 24_000, {}),
        (ReducesByDice, 52_000, ALONE),
        (Denies, 12_000, {}),
        (HoldsEnd, 50_000, AFAR),
        (HoldsStart, 32_000, AFAR),
        (HoldsAgain, 32_000, AFAR),
        (HoldsAgainRepeated, 40_000, AFAR),
        # In two rounds many a fight sees no use renewed.
        (HoldsAnew, 30_000, {**AFAR, "rounds": 2}),
        (HoldsUntilSaved, 45_000, {**AFAR, **QUICK}),
        (ShieldsBoth, 28_000, {}),
        (Parries, 60_000, {}),
        (Corrects, 60_000, {**AFAR, "target_ac": 18}),
        (Persists, 140_000, {}),
        (WeakensItsOwnRepeat, 24_000, FAIR),
        (Dazes, 45_000, {"target_ac": 24}),
        (ShieldForARound, 31_000, ALONE),
        (ShieldRenewed, 31_000, ALONE),
        (ShieldFromTheStart, 31_000, ALONE),
        (Steadies, 26_000, CLOSE),
        (Heals, 1_500, {}),
        (HealsThrice, 1_500, {}),
    ),
)
def test_a_right_declaration_passes(
    feature: type[Feature], attacks: int, setup: Mapping[str, Any]
) -> None:
    assert_right(report(feature, attacks, **setup))


def test_a_use_that_waits_passes_beside_one_renewed_on_another_creature() -> None:
    """How long the foe is held is not cut short by the shield on the owner."""
    found = report(HoldsUntilSavedAndShields, 45_000, **AFAR, **QUICK)
    assert not found.faults, "\n".join(found.faults)


def test_a_save_before_an_attack_does_not_change_what_the_attack_is_worth() -> None:
    """The foe is held when its save shows 13 or less, and at AC 21 the owner
    hits on 14 or more: one die for both and the two exclude each other."""
    found = report(HoldsWise, 10_000, **{**AFAR, "target_ac": 21})
    faults = [fault for fault in found.faults if fault.startswith(DEALT)]
    assert not faults, "\n".join(faults)


def test_a_rider_passes_from_a_bow_at_a_distance() -> None:
    """The bow is +7 for 1d8 + 4 as the longsword is, so the 6.4 stands."""
    assert_right(report(Smites, 12_000, **KEEN))


def test_damage_that_is_no_attack_s_is_not_the_profile_s_to_say() -> None:
    """An `EXPECTATION` of `dealt` measures it; no key could."""
    assert not report(ArmorClassAndThorns, 20_000, **ALONE).faults


def test_a_rider_passes_beside_rage() -> None:
    """Rage's bonus is on both sides of the difference."""
    assert_right(report(Smites, 22_000, beside=(Rage,), tables=TABLES, **EASY))


@pytest.mark.parametrize(
    ("feature", "attacks", "setup"),
    cases((ToHit, 9_000, HARD), (SmitesTwice, 28_000, {})),
)
def test_a_feature_passes_beside_a_second_attack(
    feature: type[Feature], attacks: int, setup: Mapping[str, Any]
) -> None:
    """The second attack is changed as the first is."""
    assert_right(report(feature, attacks, beside=(Doubles,), **setup))


# --- a wrong one does not ---------------------------------------------------------


@pytest.mark.parametrize(
    ("feature", "attacks", "setup", "pattern"),
    cases(
        (ToHitLess, 9_000, HARD, f"(?s)'hit' is.*{DEALT}: the profile"),
        (AdvantageUntold, 10_000, CLOSE, "'hit' is expected"),
        (SmitesTenPercentShort, 10_000, EASY, "'dealt' is expected"),
        (SmitesTenPercentOver, 10_000, EASY, "'dealt' is expected"),
        (SmitesFlat, 12_000, EASY, f"{DEALT}: the profile"),
        (DoublesAsTwo, 5_000, OPEN, f"{DEALT}: the profile"),
        (DoublesForAMinuteUntrue, 5_000, OPEN, f"{DEALT}: the profile"),
        (CritRangeFour, 10_000, KEEN, "'crit' is expected"),
        (ArmorClassLess, 10_000, ALONE, "'taken' is expected"),
        (OwnSavesAndFoesUntold, 31_000, UNWISE, f"{DEALT}: the profile"),
        (OwnSavesLess, 31_000, UNWISE, f"{TAKEN}: the profile"),
        (FoeExposedToOwner, 1_500, QUICK, "Ally on the Foe"),
        (HalfTold, 10_000, ARMOURED, f"(?s)'foe_hit' is.*{TAKEN} changes by"),
        (FoeShakenUntold, 36_000, {}, f"{TAKEN}: the profile"),
        (FoeShakenAsBlur, 1_500, QUICK, "Foe on the Ally"),
        (ResistsAll, 9_000, {}, f"{TAKEN}: the profile"),
        (ResistsAnother, 25_000, {}, "attack 1 of the Foe on the Owner: the profile"),
        (HalvesAsReduced, 10_000, {}, f"{TAKEN}: the profile"),
        (DeniesNothing, 12_000, {}, f"{TAKEN}: the profile"),
        (HoldsWrongRate, 25_000, {}, "'foe_save_failed' is expected"),
        (HoldsWrongAbility, 1_500, QUICK, "a DEXTERITY save at DC 13, and an? INTELL"),
        (HoldsWrongDc, 1_500, QUICK, "INTELLIGENCE save at DC 15, and an? INTELL"),
        (HoldsNoSave, 1_500, QUICK, "declares no save"),
        (HoldsNeverSaved, 1_500, QUICK, f"{TURNS}: the profile"),
        (HoldsUnrepeated, 42_000, AFAR, f"{TURNS}: the profile"),
        (HoldsRepeatedElsewhere, 20_000, AFAR, f"{TURNS}: the profile"),
        (HoldsAgainForLess, 30_000, AFAR, "the turns .*: the profile"),
        (ShieldsBothAsSelf, 28_000, {}, f"{TAKEN}: the profile"),
        (ParriesLess, 60_000, {}, f"{TAKEN}: the profile"),
        (CorrectsMore, 60_000, {**AFAR, "target_ac": 18}, f"{DEALT}: the profile"),
        (HoldsForLess, 5_000, {}, f"{TURNS}: the profile"),
        (DazesForGood, 25_000, {"target_ac": 24}, f"{TURNS}: the profile"),
        (HoldsThroughDamage, 10_000, {}, f"{TURNS}: the profile"),
        (ShieldForAMinute, 1_500, QUICK, f"{TURNS}: the profile"),
        (ShieldForATurn, 31_000, ALONE, "the profile predicts"),
        (ExposedForLonger, 25_000, FAIR, "the profile predicts"),
        (SmitesAndShields, 6_000, {}, f"{TAKEN} changes by"),
        (SmitesAndShakes, 15_000, EASY, f"{TAKEN} changes by"),
        (FoeSavesAndBurns, 1_500, {**AFAR, **QUICK}, DEALT),
        (HealsLess, 1_500, QUICK, "'healed' is expected to be 4.5000, and measures 4"),
        (Misspelt, 1_500, QUICK, "'dpr' is no measure"),
        (DeclaresNothing, 1_500, QUICK, "declares nothing"),
        (NeverRolls, 1_500, QUICK, "'foe_save_failed' was never rolled for"),
        (NeverFires, 1_500, QUICK, "(?s)'dealt' is expected.*never in play"),
    ),
)
def test_a_wrong_declaration_is_a_fault(
    feature: type[Feature], attacks: int, setup: Mapping[str, Any], pattern: str
) -> None:
    assert_wrong(report(feature, attacks, **setup), pattern)


def test_a_feature_its_policy_never_uses_is_a_fault() -> None:
    assert_wrong(report(ArmorClass, 20_000, entries=()), "never in play")


def test_a_profile_passes_beside_a_rider_that_declares_none() -> None:
    """What the rider deals on a hit, the added hits deal too."""
    assert_right(report(ToHit, 40_000, beside=(SmitesUnprofiled,), **FAIR))


def test_a_debuff_passes_beside_sneak_attack() -> None:
    assert_right(
        report(
            FoeExposed,
            120_000,
            beside=(SneakAttack,),
            tables=TABLES,
            weapon=RAPIER,
            target_ac=22,
        )
    )


def test_a_profile_off_by_far_fails_beside_a_rider() -> None:
    found = report(FoeExposedToOwner, 9_000, beside=(SmitesUnprofiled,))
    assert_wrong(found, "Ally on the Foe")


def test_what_is_beside_needs_a_hit_to_be_priced_on() -> None:
    with pytest.raises(ValueError, match="give the trial a lower `target_ac`"):
        report(ToHit, 1_500, beside=(SmitesUnprofiled,), **HARD)


def test_a_profile_is_not_measured_beside_what_changes_the_hits_untold() -> None:
    found = report(ToHit, 10_000, beside=(BlessedUntold,))
    assert_wrong(found, "changes how often they hit and declares no profile")


def test_a_save_of_what_is_beside_it_is_not_the_feature_s() -> None:
    """Whether or not the feature asks for one of its own."""
    assert_right(report(FoeExposed, 60_000, beside=(SavesForNothing,), target_ac=22))
    assert_right(report(HoldsEnd, 60_000, beside=(SavesForNothing,), **AFAR))


@pytest.mark.parametrize(
    ("feature", "beside", "attacks", "setup"),
    cases(
        (ToHit, UncannyDodge, 40_000, FAIR),
        (ArmorClassAndThorns, UncannyDodge, 60_000, ALONE),
        (Blessed, FoeExposed, 130_000, HARD),
        (Blessed, Dazes, 40_000, HARD),
        (Blessed, HoldsEnd, 40_000, HARD),
        (Blessed, ShieldForARound, 40_000, HARD),
    ),
)
def test_what_is_beside_counts_only_while_it_is_in_play(
    feature: type[Feature],
    beside: type[Feature],
    attacks: int,
    setup: Mapping[str, Any],
) -> None:
    """One hit a round, a foe held until it saves, a shield for a round."""
    assert_right(report(feature, attacks, beside=(beside,), **setup))


def test_a_save_is_made_worse_only_while_what_is_beside_is_held() -> None:
    found = report(HoldsEnd, 80_000, beside=(Unsteadies,), **AFAR)
    assert not [fault for fault in found.faults if fault.startswith("the turns")]


def test_a_save_for_half_ends_what_damage_ends() -> None:
    found = report(DazesAndWeakens, 32_000, target_ac=24)
    assert not [fault for fault in found.faults if fault.startswith("the turns")]


@pytest.mark.parametrize(
    ("feature", "attacks", "setup", "pattern"),
    cases(
        (HoldsWrongDc, 1_500, QUICK, "INTELLIGENCE save at DC 15, and an? INTELL"),
        (NeverFires, 1_500, QUICK, "never in play"),
        (SelfBlurred, 1_500, QUICK, "too wide to decide"),
    ),
)
def test_lacks_excuses_only_what_the_profile_predicts_otherwise(
    feature: type[Feature], attacks: int, setup: Mapping[str, Any], pattern: str
) -> None:
    assert_wrong(
        report(
            feature, attacks, lacks={"dealt": "a clause", "taken": "a clause"}, **setup
        ),
        pattern,
    )


def test_a_few_attacks_decide_nothing_and_say_so() -> None:
    (fault, *_) = report(SelfBlurred, 1_500, **QUICK).faults
    assert "too wide to decide; give the trial more `attacks`" in fault


def test_a_spell_save_dc_is_refused_and_the_message_says_why() -> None:
    with pytest.raises(ValueError, match="nobody in a trial casts; give the DC"):
        report(SpellHold, 1_500, **QUICK)


# --- reported, and never passed ---------------------------------------------------


@pytest.mark.parametrize(
    ("feature", "attacks", "setup"),
    cases((Hobbles, 1_500, QUICK), (Pins, 12_000, {})),
)
def test_speed_is_reported_unmeasured(
    feature: type[Feature], attacks: int, setup: Mapping[str, Any]
) -> None:
    found = report(feature, attacks, **setup)
    assert not found.faults, "\n".join(found.faults)
    (why,) = found.unmeasured
    assert why.startswith("speed: ")


def test_a_resistance_to_what_nobody_deals_is_not_passed() -> None:
    """Nothing in the trial tells it from one that is not there."""
    assert report(ResistsCold, 1_500, **QUICK) != Report()


def test_a_key_nothing_shows_is_reported_beside_one_that_shows() -> None:
    found = report(SmitesAndResistsCold, 18_000, **EASY)
    assert not found.faults
    assert found.unmeasured == (
        "BUFF_PROFILE's damage_taken: no attack in the trial shows it",
    )


def test_lacks_reports_a_profile_that_is_off_and_does_not_fail_it() -> None:
    found = report(ResistsAll, 9_000, lacks={"taken": "only Fire"})
    assert not found.faults
    (why,) = found.unmeasured
    assert why.startswith(f"only Fire ({TAKEN}: the profile")


def test_lacks_excuses_no_expectation() -> None:
    found = report(
        ArmorClassLess, 16_000, lacks={"taken": "three points of Armor Class"}
    )
    assert found.unmeasured
    assert [fault.split()[0] for fault in found.faults] == ["'taken'"]


def test_lacks_on_a_profile_that_is_right_is_a_fault() -> None:
    assert_wrong(report(Resists, 25_000, lacks={"taken": "nothing"}), "out of `lacks`")


def test_lacks_excuses_one_comparison_and_not_another() -> None:
    """The damage it takes is off, whatever is said of the damage it deals."""
    found = report(ResistsAll, 9_000, lacks={"dealt": "a clause"})
    assert not [why for why in found.unmeasured if "a clause" in why]
    assert_wrong(found, f"{TAKEN}: the profile")


def test_lacks_excuses_the_turns_a_use_lasts() -> None:
    found = report(HoldsNeverSaved, 12_000, lacks={"turns": "a clause"}, **QUICK)
    assert not found.faults
    assert any(why.startswith(f"a clause ({TURNS}") for why in found.unmeasured)


def test_a_comparison_within_the_tolerance_is_a_fault_beside_one_that_is_off() -> None:
    found = report(ResistsAll, 9_000, lacks={"taken": "only Fire", "turns": "no end"})
    (fault,) = found.faults
    assert "'no end', and 'turns' is within the tolerance" in fault
    assert found.unmeasured


@pytest.mark.parametrize(
    ("feature", "attacks", "setup"),
    cases((Hobbles, 1_500, QUICK), (SmitesUnprofiled, 18_000, EASY)),
)
def test_lacks_on_a_profile_nothing_is_compared_with_is_a_fault(
    feature: type[Feature], attacks: int, setup: Mapping[str, Any]
) -> None:
    """One that is of Speed alone, and none at all."""
    (fault,) = report(feature, attacks, lacks={"dealt": "a clause"}, **setup).faults
    assert "lacks 'a clause', and 'dealt' is" in fault


def test_lacks_by_anything_else_is_refused() -> None:
    with pytest.raises(ValueError, match="dealt, taken or turns, not .*healed"):
        Trial(Smites, lacks={"healed": "a clause"})


# --- features under one gate ------------------------------------------------------


@pytest.mark.parametrize(("feature", "beside"), [(Rides, RidesToo), (RidesToo, Rides)])
def test_an_entry_takes_the_parameters_of_each_feature_under_its_gate(
    feature: type[Feature], beside: type[Feature]
) -> None:
    def stage(*names: str) -> None:
        row = Entry(RIDDEN, with_=tuple((name, "1") for name in names))
        trial = Trial(feature, beside=(beside,), entries=(row,))
        set_stage(trial, 0, attached=True)

    stage("smite", "burn")
    with pytest.raises(AplLoadError, match="smoulder"):
        stage("smoulder")


def test_a_trials_own_entry_answers_a_gate_shared_with_what_is_beside_it() -> None:
    row = Entry(RIDDEN, with_=(("smite", "1"),))
    found = report(SmitesWhenTold, 18_000, beside=(RidesToo,), entries=(row,), **EASY)
    assert_right(found)


def test_an_entry_that_declines_leaves_the_gate_to_what_is_beside_it() -> None:
    row = Entry(RIDDEN, if_="target.hp < 0", with_=(("smite", "1"),))
    trial = Trial(Rides, beside=(SmitesUnderGate,), entries=(row,))
    left = []
    for attached in (False, True):
        stage = set_stage(trial, 0, attached=attached)
        stage.encounter.run()
        left.append(stage.creatures[FOE].hp)
    assert left[0] == left[1]


# --- and the same each time -------------------------------------------------------


def test_a_trial_measures_the_same_twice() -> None:
    first = report(HoldsWrongRate, 8_000)
    assert first.faults
    assert report(HoldsWrongRate, 8_000) == first
