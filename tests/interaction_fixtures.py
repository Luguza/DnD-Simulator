"""The combatants and test-local sources `tests/interaction/` combines.

Every creature has 10 in each ability it does not name. The XPHB columns are
copied from the Barbarian and Rogue Features tables for levels 1-20.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any, Final

from dndsim.content.tables import ClassTable
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMOURED, Armour, StatBlock, Weapon
from dndsim.features.base import Tables
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.features.classes.rogue.uncanny_dodge import UncannyDodge
from dndsim.hooks.contexts import (
    NO_CHOICES,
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
from weapon_fixtures import GREATSWORD, RAPIER

WEAPON: Final = "engine.attack"
RAGING: Final = Raging.ID
SNEAK: Final = SneakAttack.ID
DODGE: Final = UncannyDodge.ID
HIT: Final = (10, 3, 4)
"""The Fighter's faces for 17 to hit and 3 + 4 + 4 = 11 Slashing."""
STR_CON: Final = frozenset({Ability.STRENGTH, Ability.CONSTITUTION})

TABLES: Final[Tables] = MappingProxyType(
    {
        ("Barbarian", None): ClassTable(
            "Barbarian",
            MappingProxyType(
                {
                    "Rages": (2, 2, 3, 3, 3, 4, 4, 4, 4, 4)
                    + (4, 5, 5, 5, 5, 5, 6, 6, 6, 6),
                    "Rage Damage": (2,) * 8 + (3,) * 7 + (4,) * 5,
                }
            ),
            None,
        ),
        ("Fighter", None): ClassTable(
            "Fighter",
            MappingProxyType({"Second Wind": (2,) * 3 + (3,) * 6 + (4,) * 11}),
            None,
        ),
        ("Fighter", "Psi Warrior"): ClassTable(
            "Fighter (Psi Warrior)",
            MappingProxyType(
                {
                    "Die Size": (0, 0)
                    + (Dice(1, 6),) * 2
                    + (Dice(1, 8),) * 6
                    + (Dice(1, 10),) * 6
                    + (Dice(1, 12),) * 4,
                    "Number": (0, 0)
                    + (4,) * 2
                    + (6,) * 4
                    + (8,) * 4
                    + (10,) * 4
                    + (12,) * 4,
                }
            ),
            None,
        ),
        ("Rogue", None): ClassTable(
            "Rogue",
            MappingProxyType(
                {"Sneak Attack": tuple(Dice((lv + 1) // 2, 6) for lv in range(1, 21))}
            ),
            None,
        ),
    }
)


class Policy:
    """Answers every gate the same way."""

    def __init__(self, *, allows: bool = True) -> None:
        self.takes = allows

    def answer(
        self, gate_id: str, source: HookSource, ctx: Context
    ) -> Mapping[str, Any] | None:
        return NO_CHOICES if self.takes else None


class Unseen(HookSource):
    """Advantage on its owner's attacks."""

    __slots__ = ()

    ID = "test.unseen"

    @hook("on_declare_attack")
    def advantage(self, ctx: AttackDeclaredContext) -> R:
        ctx.grant_advantage(self.ID)
        return R.APPLIED


class Hindered(HookSource):
    """Disadvantage on its owner's attacks."""

    __slots__ = ()

    ID = "test.hindered"

    @hook("on_declare_attack")
    def disadvantage(self, ctx: AttackDeclaredContext) -> R:
        ctx.impose_disadvantage(self.ID)
        return R.APPLIED


class Flaming(HookSource):
    """1d6 Fire on each hit, dice a Critical Hit doubles."""

    __slots__ = ()

    ID = "test.flaming"

    @hook("on_hit")
    def burn(self, ctx: HitContext) -> R:
        ctx.damage.add(dice="1d6", damage_type=DamageType.FIRE)
        return R.APPLIED


class Searing(HookSource):
    """2 flat Fire on each damage roll, which a Critical Hit leaves alone."""

    __slots__ = ()

    ID = "test.searing"

    @hook("on_damage_roll")
    def sear(self, ctx: DamageRollContext) -> R:
        ctx.damage.add(flat=2, damage_type=DamageType.FIRE)
        return R.APPLIED


class Graze(HookSource):
    """3 flat of the weapon's type on a miss."""

    __slots__ = ()

    ID = "test.graze"

    @hook("on_miss")
    def graze(self, ctx: MissContext) -> R:
        ctx.damage.add(flat=3)
        return R.APPLIED


class Resists(HookSource):
    """Resistance to one type."""

    __slots__ = ("damage_type",)

    ID = "test.resists"

    def __init__(self, owner: Creature, damage_type: DamageType) -> None:
        super().__init__(owner)
        self.damage_type = damage_type

    @hook("on_incoming_damage")
    def resist(self, ctx: IncomingDamageContext) -> R:
        ctx.add_resistance(self.damage_type)
        return R.APPLIED


class Vulnerable(HookSource):
    """Vulnerability to one type."""

    __slots__ = ("damage_type",)

    ID = "test.vulnerable"

    def __init__(self, owner: Creature, damage_type: DamageType) -> None:
        super().__init__(owner)
        self.damage_type = damage_type

    @hook("on_incoming_damage")
    def vulnerable(self, ctx: IncomingDamageContext) -> R:
        ctx.add_vulnerability(self.damage_type)
        return R.APPLIED


class Immune(HookSource):
    """Immunity to one type."""

    __slots__ = ("damage_type",)

    ID = "test.immune"

    def __init__(self, owner: Creature, damage_type: DamageType) -> None:
        super().__init__(owner)
        self.damage_type = damage_type

    @hook("on_incoming_damage")
    def immune(self, ctx: IncomingDamageContext) -> R:
        ctx.add_immunity(self.damage_type)
        return R.APPLIED


class Reduces(HookSource):
    """Reduces each instance of damage by a flat amount."""

    __slots__ = ("flat",)

    ID = "test.reduces"

    def __init__(self, owner: Creature, flat: int) -> None:
        super().__init__(owner)
        self.flat = flat

    @hook("on_incoming_damage")
    def reduce(self, ctx: IncomingDamageContext) -> R:
        ctx.reduce(flat=self.flat)
        return R.APPLIED


class Halves(HookSource):
    """Halves each instance of damage."""

    __slots__ = ()

    ID = "test.halves"

    @hook("on_incoming_damage")
    def halve(self, ctx: IncomingDamageContext) -> R:
        ctx.halve("test.halves")
        return R.APPLIED


def creature(
    name: str,
    *,
    cell: int = 0,
    strength: int = 10,
    dexterity: int = 10,
    hp: int = 60,
    level: int = 5,
    ac: int | None = 15,
    weapon: Weapon | None = None,
    saves: frozenset[Ability] = frozenset(),
    player_character: bool = False,
) -> Creature:
    """A creature at `Cell(cell, 0)` in natural armour of `ac`, or in none when
    `ac` is `None`."""
    # Trap: Rage cannot be entered in natural armour (`Rage.APPROXIMATED`).
    scores = dict.fromkeys(Ability, 10) | {
        Ability.STRENGTH: strength,
        Ability.DEXTERITY: dexterity,
    }
    return Creature(
        name=name,
        stats=StatBlock(
            abilities=MappingProxyType(scores),
            max_hp=hp,
            level=level,
            saving_throws=saves,
        ),
        position=Cell(cell, 0),
        weapon=weapon,
        armour=UNARMOURED if ac is None else Armour.natural(ac),
        player_character=player_character,
    )


def fighter() -> Creature:
    """Strength 18 (+4), proficiency +3: a greatsword at +7 for 2d6 + 4."""
    return creature("Fighter", strength=18, weapon=GREATSWORD)


def dummy(*, hp: int = 60, ac: int = 15) -> Creature:
    """AC 15 and 60 hit points, one cell east of the attacker."""
    return creature("Dummy", cell=1, hp=hp, ac=ac)


def sneak(owner: Creature) -> SneakAttack:
    """Sneak Attack at `owner`'s level: 3d6 at 5."""
    feature = SneakAttack(owner, tables=TABLES)
    owner.attach(feature)
    return feature


def dodge(owner: Creature, policy: Policy) -> UncannyDodge:
    """Uncanny Dodge, its gate answered by `policy`."""
    owner.dispatcher.bind(gate=policy)
    feature = UncannyDodge(owner, tables=TABLES)
    owner.attach(feature)
    return feature


def rage(owner: Creature) -> Rage:
    """Rage, entered with a Bonus Action handed over for it: +2 at level 5."""
    feature = Rage(owner, tables=TABLES)
    owner.attach(feature)
    owner.economy.grant(ActionCost.BONUS_ACTION)
    feature.enter().execute(rng=ScriptedRng([]))
    return feature


def raging(owner: Creature) -> bool:
    """Whether `owner` is in a Rage."""
    return any(isinstance(effect, Raging) for effect in owner.effects)


def rogue(*, advantage: bool = True) -> Creature:
    """Dexterity 16 (+3), proficiency +3: a rapier at +6 for 1d8 + 3 Piercing,
    Sneak Attack 3d6, and Advantage unless told otherwise."""
    attacker = creature("Rogue", dexterity=16, weapon=RAPIER)
    sneak(attacker)
    if advantage:
        attacker.attach(Unseen(attacker))
    return attacker


def rager(*, temp_hp: int = 0) -> Creature:
    """Strength 16, proficient in Strength and Constitution saves, unarmoured,
    60 hit points, in a Rage, one cell east of the attacker."""
    target = creature("Rager", cell=1, strength=16, ac=None, saves=STR_CON)
    rage(target)
    target.temp_hp = temp_hp
    return target
