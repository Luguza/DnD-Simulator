"""Lucky, an Origin feat (XPHB 201). `luck_points.py` is what it spends."""

from typing import Any, ClassVar, Final

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.feats.luck_points import (
    LUCK,
    give_advantage,
    impose_disadvantage,
    luck_points,
)
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import (
    AbilityCheckContext,
    AttackDeclaredContext,
    ConcentrationCheckContext,
    DeathSaveContext,
    InitiativeContext,
    SavingThrowContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, Condition

__all__ = ["Lucky"]

_HELPLESS: Final = frozenset(
    {
        Condition.PARALYZED,
        Condition.PETRIFIED,
        Condition.STUNNED,
        Condition.UNCONSCIOUS,
    }
)


class Lucky(Feature):
    """A Luck Point for an edge on a roll, each kind of roll with a gate of its own,
    once whatever gives it one for nothing has."""

    __slots__ = ()

    ID = LUCK
    SOURCE_REF = (
        "XPHB 201",
        "Luck Points. You have a number of Luck Points equal to your Proficiency "
        "Bonus and can spend the points on the benefits below. You regain your "
        "expended Luck Points when you finish a Long Rest. Advantage. When you roll a "
        "d20 for a D20 Test, you can spend 1 Luck Point to give yourself Advantage on "
        "the roll. Disadvantage. When a creature rolls a d20 for an attack roll "
        "against you, you can spend 1 Luck Point to impose Disadvantage on that roll.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "a point for Advantage is spent before the target of an attack grants any, and "
        "one on either side before an onlooker gives or imposes an edge: it is then "
        "spent on a roll that had it, where a player would keep it "
        "(UNSEEN-DISADVANTAGE)",
    )
    # On one attack roll for a point, yours or one against you; no key is a point.
    BUFF_PROFILE = Perturbation(advantage=True, their_disadvantage=True)
    EXPECTATION = {
        # Three points at least, spent on a fight's first three attack rolls: the
        # owner's and the foe's two. A hit in h becomes one in h * (2 - h) or h * h,
        # and a Critical Hit in 1/20 one in 39/400 or 1/400.
        "hit": lambda at: _own(at) + _own(at) * (1 - _own(at)) / at.rounds,
        "foe_hit": lambda at: _foe(at) - _foe(at) * (1 - _foe(at)) / at.rounds,
        "dealt": lambda at: (
            (_own(at) * (1 - _own(at)) * (4.5 + at.strength) + 19 / 400 * 4.5)
            / at.rounds
        ),
        "taken": lambda at: (
            -2
            * (
                _foe(at) * (1 - _foe(at)) * (3.5 * at.foe_dice + at.foe_flat)
                + 19 / 400 * 3.5 * at.foe_dice
            )
            / at.rounds
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.resources.add(luck_points(owner.proficiency_bonus))

    @hook("on_declare_attack", order=1, gate="feat.lucky.attack")
    def attack(self, ctx: AttackDeclaredContext) -> R:
        """Advantage on an attack roll."""
        return give_advantage(self.creature, ctx)

    @hook("on_incoming_attack_declared", order=1, gate="feat.lucky.attacked")
    def attacked(self, ctx: AttackDeclaredContext) -> R:
        """Disadvantage on one against the owner."""
        return impose_disadvantage(self.creature, ctx)

    @hook("on_saving_throw", order=1, gate="feat.lucky.save")
    def save(self, ctx: SavingThrowContext) -> R:
        """Advantage on a saving throw that is not failed whatever is rolled."""
        physical = ctx.ability in (Ability.STRENGTH, Ability.DEXTERITY)
        if physical and not _HELPLESS.isdisjoint(self.creature.conditions):
            return R.SKIPPED
        return give_advantage(self.creature, ctx)

    @hook("on_concentration_check", order=1, gate="feat.lucky.concentration")
    def concentration(self, ctx: ConcentrationCheckContext) -> R:
        """On one to keep Concentration."""
        return give_advantage(self.creature, ctx)

    @hook("on_death_save", order=1, gate="feat.lucky.death_save")
    def death_save(self, ctx: DeathSaveContext) -> R:
        """On a Death Saving Throw."""
        return give_advantage(self.creature, ctx)

    @hook("on_ability_check", order=1, gate="feat.lucky.check")
    def check(self, ctx: AbilityCheckContext) -> R:
        """On an ability check."""
        return give_advantage(self.creature, ctx)

    @hook("on_initiative_roll", order=1, gate="feat.lucky.initiative")
    def initiative(self, ctx: InitiativeContext) -> R:
        """On an Initiative roll."""
        return give_advantage(self.creature, ctx)


def _own(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _foe(at: Any) -> float:
    return float(21 - at.own_ac + at.foe_to_hit) / 20
