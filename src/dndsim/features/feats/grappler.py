"""Grappler, a General feat (XPHB 204)."""

from typing import Any, ClassVar

from dndsim.actions.unarmed import Grappling, grips
from dndsim.conditions.grappled import Grappled
from dndsim.core.timeline import Duration, Reset
from dndsim.creatures.creature import HANDS, Creature
from dndsim.creatures.effects import Effect
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.saves import save_bonus, save_dc
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import (
    Against,
    AttackDeclaredContext,
    Combatant,
    ForceSave,
    GiveEffect,
    HitContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import SIZE_ORDER
from dndsim.rules.enums import Ability, MovementRule

__all__ = ["FastWrestler", "Grappler"]

_SAVES = (Ability.STRENGTH, Ability.DEXTERITY)


class FastWrestler(Effect):
    """Drags a creature of its owner's size or smaller at no extra cost."""

    __slots__ = ()

    ID = "feat.fast_wrestler"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 204",
        "You don't have to spend extra movement to move a creature Grappled by you "
        "if the creature is your size or smaller.",
    )
    MOVEMENT_RULES = frozenset({MovementRule.DRAGS_FREELY})


class Grappler(Feature):
    """A Grapple on top of an Unarmed Strike's damage, Advantage against whom the
    owner grapples, and `FastWrestler`. The Builder applies the Ability Score
    Increase."""

    __slots__ = ()

    ID = "feat.grappler"
    SOURCE_REF = (
        "XPHB 204, 377",
        "Ability Score Increase. Increase your Strength or Dexterity score by 1, to "
        "a maximum of 20. Punch and Grab. When you hit a creature with an Unarmed "
        "Strike as part of the Attack action on your turn, you can use both the "
        "Damage and the Grapple option. You can use this benefit only once per "
        "turn. Attack Advantage. You have Advantage on attack rolls against a "
        "creature Grappled by you. Fast Wrestler. You don't have to spend extra "
        "movement to move a creature Grappled by you if the creature is your size "
        "or smaller. Unarmed Strike, Grapple: The target must succeed on a Strength "
        "or Dexterity saving throw (it chooses which), or it has the Grappled "
        "condition. The DC for the saving throw and any escape attempts equals 8 "
        "plus your Strength modifier and Proficiency Bonus. This grapple is "
        "possible only if the target is no more than one size larger than you and "
        "if you have a hand free to grab it.",
    )
    # Against the creature grappled alone, on each attack roll as it is made.
    BUFF_PROFILE = Perturbation(advantage=True)
    # The target saves with Dexterity if that is better, and stays grappled until
    # it escapes, which no key says. `their_disadvantage` is only against others
    # than the grappler, so that is not claimed.
    DEBUFF_PROFILE = Perturbation(
        speed=0,
        targets="target",
        duration=Duration.minutes(1),
        save=lambda f: Save(Ability.STRENGTH, save_dc(f.creature, Ability.STRENGTH)),
    )
    EXPECTATION = {
        "foe_save_failed": lambda at: _fail(at),
        # Two d20s for one while the foe is held, for a flat 1 and Strength.
        "hit": lambda at: _hit(at) + _held(at, 0) * _hit(at) * (1 - _hit(at)),
        "dealt": lambda at: (
            _held(at, 0) * _hit(at) * (1 - _hit(at)) * (1 + at.strength)
        ),
        # Held, the foe attacks the ally twice with Disadvantage: h - h * h fewer
        # hits, and 1/400 for 1/20 of the Critical Hits. The ally has the foe's AC.
        "taken": lambda at: (
            -2
            * _held(at, 1)
            * (
                (3.5 * at.foe_dice + at.foe_flat) * _foe_hit(at) * (1 - _foe_hit(at))
                + 3.5 * at.foe_dice * 19 / 400
            )
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.effects.apply(FastWrestler(owner))

    def _holds(self, target: Combatant) -> bool:
        return any(grip.target is target for grip in grips(self.creature))

    @hook("on_declare_attack")
    def attack_advantage(self, ctx: AttackDeclaredContext) -> R:
        """Attack Advantage."""
        if not self._holds(ctx.defender):
            return R.SKIPPED
        ctx.grant_advantage(self.ID)
        return R.APPLIED

    def _can_grab(self, target: Combatant) -> bool:
        """What the Grapple option asks, and that `target` is not held yet."""
        me = self.creature
        return (
            SIZE_ORDER[target.size] <= SIZE_ORDER[me.size] + 1
            and me.hands_held + len(grips(me)) < HANDS
            and me.distance_to(target) <= me.reach_with(UNARMED_STRIKE)
            and not self._holds(target)
        )

    @hook("on_hit", once_per=Reset.TURN, gate=ID)
    def punch_and_grab(self, ctx: HitContext) -> R:
        """Punch and Grab: the damage is the hit's, and the save follows it."""
        wrestler, target, attack = self.creature, ctx.defender, ctx.attack
        if ctx.weapon != UNARMED_STRIKE or not isinstance(target, Creature):
            return R.SKIPPED
        on_my_turn = attack.attack_action and wrestler.on_own_turn
        if not (on_my_turn and self._can_grab(target)):
            return R.SKIPPED
        dc = save_dc(wrestler, Ability.STRENGTH)

        def seize(_: Combatant) -> tuple[GiveEffect, ...]:
            # Something else the hit started may have moved it away.
            if not self._can_grab(target):
                return ()
            held = Grappled(target, caster=wrestler)
            grip = Grappling(wrestler, target=target, escape_dc=dc)
            return GiveEffect(target, held), GiveEffect(wrestler, grip)

        # A tie goes to Strength, as in the Grapple option's own Command.
        ability = max(_SAVES, key=lambda each: save_bonus(target, each))
        why = Against(self.ID, Grappled.CONDITIONS)
        ctx.follow_up(ForceSave((target,), ability, dc, wrestler, why, seize))
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _foe_hit(at: Any) -> float:
    return float(21 - at.target_ac + at.foe_to_hit) / 20


def _fail(at: Any) -> float:
    """How often the foe, whose Strength save is its better one, fails."""
    dc = 8 + at.strength + at.proficiency
    return float(dc - 1 - at.foe_saves["strength"]) / 20


def _held(at: Any, attacks: int) -> float:
    """The share of the rounds in which the foe is held once the owner has made
    `attacks` of that round's one."""
    free = 1 - _hit(at) * _fail(at)
    return float(sum(1 - free ** (n + attacks) for n in range(at.rounds)) / at.rounds)
