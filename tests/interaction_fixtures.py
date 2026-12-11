"""The interaction matrix's creatures and stand-in sources
(`docs/decisions.md` § w3h).

Every stand-in is a `HookSource` that does one thing a real feature does, on
the hook that feature would use, so a combination can be built before the
feature exists. The creatures carry the numbers each test's comment works
from.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from dndsim.content.tables import ClassTable
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMOURED, Armour, StatBlock, Weapon
from dndsim.features.base import Tables
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.features.classes.rogue.uncanny_dodge import UncannyDodge
from dndsim.hooks.contexts import (
    AttackDeclaredContext,
    Context,
    DamageRollContext,
    HitContext,
    IncomingDamageContext,
    MissContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, ActionCost, DamageType
from weapon_fixtures import GREATSWORD

__all__ = [
    "TABLES",
    "AcBonus",
    "Advantage",
    "AttackBonus",
    "DamageBonus",
    "Disadvantage",
    "Halve",
    "Immune",
    "MissDamage",
    "Policy",
    "Reduce",
    "Resist",
    "Rider",
    "Vulnerable",
    "creature",
    "dodger",
    "dummy",
    "rage",
    "sneak",
]

TABLES: Final[Tables] = MappingProxyType(
    {
        # XPHB Barbarian Features table.
        ("Barbarian", None): ClassTable(
            "Barbarian",
            MappingProxyType(
                {
                    "Rages": (2, 2, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5)
                    + (6,) * 4,
                    "Rage Damage": (2,) * 8 + (3,) * 7 + (4,) * 5,
                }
            ),
            None,
        ),
        # XPHB Rogue Features table: Sneak Attack is ceil(level / 2) d6.
        ("Rogue", None): ClassTable(
            "Rogue",
            MappingProxyType(
                {"Sneak Attack": tuple(Dice((lv + 1) // 2, 6) for lv in range(1, 21))}
            ),
            None,
        ),
    }
)


def creature(
    name: str = "Hero",
    *,
    strength: int = 16,
    dexterity: int = 10,
    level: int = 5,
    max_hp: int = 60,
    weapon: Weapon | None = GREATSWORD,
    ac: int | None = None,
    cells: int = 0,
    player_character: bool = False,
) -> Creature:
    """A creature whose other scores are 10, at `(cells, 0)`, unarmoured unless
    given an `ac`: natural armour is Heavy armour's shape, which Rage refuses."""
    scores: Mapping[Ability, int] = dict.fromkeys(Ability, 10) | {
        Ability.STRENGTH: strength,
        Ability.DEXTERITY: dexterity,
    }
    return Creature(
        name=name,
        stats=StatBlock(
            abilities=MappingProxyType(dict(scores)), max_hp=max_hp, level=level
        ),
        position=Cell(cells, 0),
        weapon=weapon,
        armour=UNARMOURED if ac is None else Armour.natural(ac),
        player_character=player_character,
    )


def dummy(*, ac: int = 15, max_hp: int = 60, cells: int = 1) -> Creature:
    """An unarmed target with every score 10."""
    return creature(
        "Dummy", strength=10, max_hp=max_hp, weapon=None, ac=ac, cells=cells
    )


def rage(target: Creature) -> Rage:
    """Attach Rage to `target` and enter it with a Bonus Action granted for it."""
    feature = Rage(target, tables=TABLES)
    target.attach(feature)
    target.economy.grant(ActionCost.BONUS_ACTION)
    feature.enter().execute(rng=ScriptedRng([]))
    return feature


class Policy:
    """Answers every gate `allows`."""

    def __init__(self, *, allows: bool = True) -> None:
        self.allows_ = allows

    def allows(self, gate_id: str, source: HookSource, ctx: Context) -> bool:
        return self.allows_


def dodger(target: Creature, *, allows: bool = True) -> Creature:
    """Give `target` Uncanny Dodge and a policy that always takes it."""
    target.dispatcher.bind(gate=Policy(allows=allows))
    target.attach(UncannyDodge(target))
    return target


def sneak(attacker: Creature) -> Creature:
    """Give `attacker` Sneak Attack off `TABLES`."""
    attacker.attach(SneakAttack(attacker, tables=TABLES))
    return attacker


# --- the attacker's side ------------------------------------------------------


class Advantage(HookSource):
    """Its owner's attacks have Advantage."""

    __slots__ = ()

    ID = "test.advantage"

    @hook("on_declare_attack")
    def grant(self, ctx: AttackDeclaredContext) -> R:
        ctx.grant_advantage(self.ID)
        return R.APPLIED


class Disadvantage(HookSource):
    """Its owner's attacks have Disadvantage."""

    __slots__ = ()

    ID = "test.disadvantage"

    @hook("on_declare_attack")
    def impose(self, ctx: AttackDeclaredContext) -> R:
        ctx.impose_disadvantage(self.ID)
        return R.APPLIED


class AttackBonus(HookSource):
    """1d4 on its owner's attack rolls, as Bless gives."""

    __slots__ = ()

    ID = "test.attack_bonus"

    @hook("on_declare_attack")
    def bless(self, ctx: AttackDeclaredContext) -> R:
        ctx.bonus.add(dice="1d4")
        return R.APPLIED


class Rider(HookSource):
    """1d6 Fire on its owner's hits."""

    __slots__ = ()

    ID = "test.rider"

    @hook("on_hit")
    def burn(self, ctx: HitContext) -> R:
        ctx.damage.add(dice="1d6", damage_type=DamageType.FIRE)
        return R.APPLIED


class DamageBonus(HookSource):
    """+3 untyped damage on its owner's hits, which takes the weapon's type."""

    __slots__ = ()

    ID = "test.damage_bonus"

    @hook("on_damage_roll")
    def add(self, ctx: DamageRollContext) -> R:
        ctx.damage.add(flat=3)
        return R.APPLIED


class MissDamage(HookSource):
    """1d6 damage of the weapon's type on its owner's misses."""

    __slots__ = ()

    ID = "test.miss_damage"

    @hook("on_miss")
    def graze(self, ctx: MissContext) -> R:
        ctx.damage.add(dice="1d6")
        return R.APPLIED


# --- the defender's side ------------------------------------------------------


class AcBonus(HookSource):
    """+5 AC against attacks on its owner."""

    __slots__ = ()

    ID = "test.ac_bonus"

    @hook("on_incoming_attack_declared")
    def shield(self, ctx: AttackDeclaredContext) -> R:
        ctx.ac_bonus.add(flat=5)
        return R.APPLIED


class _Typed(HookSource):
    """A defence against one damage type."""

    __slots__ = ("damage_type",)

    def __init__(self, owner: Creature, damage_type: DamageType) -> None:
        super().__init__(owner)
        self.damage_type = damage_type


class Resist(_Typed):
    """Resistance to one damage type."""

    __slots__ = ()

    ID = "test.resist"

    @hook("on_incoming_damage")
    def resist(self, ctx: IncomingDamageContext) -> R:
        ctx.add_resistance(self.damage_type)
        return R.APPLIED


class Vulnerable(_Typed):
    """Vulnerability to one damage type."""

    __slots__ = ()

    ID = "test.vulnerable"

    @hook("on_incoming_damage")
    def expose(self, ctx: IncomingDamageContext) -> R:
        ctx.add_vulnerability(self.damage_type)
        return R.APPLIED


class Immune(_Typed):
    """Immunity to one damage type."""

    __slots__ = ()

    ID = "test.immune"

    @hook("on_incoming_damage")
    def ignore(self, ctx: IncomingDamageContext) -> R:
        ctx.add_immunity(self.damage_type)
        return R.APPLIED


class Reduce(HookSource):
    """Reduces every instance of damage its owner takes by 3, as Heavy Armor
    Master does."""

    __slots__ = ()

    ID = "test.reduce"

    @hook("on_incoming_damage")
    def reduce(self, ctx: IncomingDamageContext) -> R:
        ctx.reduce(flat=3)
        return R.APPLIED


class Halve(HookSource):
    """Halves every instance of damage its owner takes."""

    __slots__ = ()

    ID = "test.halve"

    @hook("on_incoming_damage")
    def halve(self, ctx: IncomingDamageContext) -> R:
        ctx.halve(self.ID)
        return R.APPLIED
