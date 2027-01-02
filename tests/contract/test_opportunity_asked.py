"""An Opportunity Attack a handler asks for, on a creature that has not left its
owner's reach (`docs/decisions.md` § w4m).

Every creature is level 1 (Proficiency Bonus +2), Strength 16 (+3), Dexterity 14
(+2) and every other score 10, with 20 hit points and no armour: AC 12. A natural
15 with a Greatsword hits, and dice of 4 and 4 deal 11. A Grapple's DC is
8 + 3 + 2 = 13, which a natural 5 and the target's +3 fail.

Source: XPHB (2024) "Combat" -> Opportunity Attacks; "Sentinel" (Guardian).
"""

from types import MappingProxyType
from typing import Final

import pytest

from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.apl.apl import Apl
from dndsim.conditions.grappled import Grappled
from dndsim.core.errors import EngineAssemblyError
from dndsim.core.geometry import Cell
from dndsim.core.log import EventLog
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import StatBlock, Weapon
from dndsim.engine.attack import ATTACK, resolve_attack
from dndsim.engine.world import World
from dndsim.features.classes.monk.open_hand.addled import Addled
from dndsim.hooks.contexts import (
    ActionContext,
    AttackDeclaredContext,
    AttackResolvedContext,
    Combatant,
    FollowUp,
    LeaveReachContext,
    MakeOpportunityAttack,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, ActionCost, Outcome
from weapon_fixtures import GREATSWORD

HP: Final = 20
MISS: Final = 2
SWING: Final = "- {action: opportunity_attack}"
BESIDE: Final = Cell(0, 0)
GRAPPLE: Final = "- {action: opportunity_attack, with: {option: grapple}}"


class Guards(HookSource):
    """Asks for the attack when a creature hits anybody but its owner."""

    __slots__ = ()

    ID = "test.guards"

    @hook("on_observed_attack_resolved")
    def punish(self, ctx: AttackResolvedContext) -> R:
        request: FollowUp = MakeOpportunityAttack(self.owner, ctx.attacker)
        ctx.follow_up(request)
        return R.APPLIED


class Notes(HookSource):
    """Records what its owner attacks with an Opportunity Attack, and the actions
    it takes; with `refuses`, refuses each."""

    __slots__ = ("actions", "declared", "refuses")

    ID = "test.notes"

    def __init__(self, owner: Creature, *, refuses: bool = False) -> None:
        super().__init__(owner)
        self.declared: list[tuple[Combatant, bool]] = []
        self.actions: list[tuple[str, ActionCost | None]] = []
        self.refuses = refuses

    @hook("on_declare_attack")
    def declare(self, ctx: AttackDeclaredContext) -> R:
        self.declared.append((ctx.defender, ctx.opportunity))
        return R.APPLIED

    @hook("on_action", phase=Phase.EARLY)
    def refuse(self, ctx: ActionContext) -> R:
        if not self.refuses:
            return R.SKIPPED
        ctx.veto("no")
        return R.APPLIED

    @hook("on_action_taken")
    def take(self, ctx: ActionContext) -> R:
        self.actions.append((ctx.action, ctx.cost))
        return R.APPLIED


def creature(name: str, cell: Cell, weapon: Weapon | None) -> Creature:
    scores = {
        **dict.fromkeys(Ability, 10),
        Ability.STRENGTH: 16,
        Ability.DEXTERITY: 14,
    }
    return Creature(
        name=name,
        stats=StatBlock(abilities=MappingProxyType(scores), max_hp=HP),
        position=cell,
        weapon=weapon,
    )


class Fight:
    """A foe beside a friend it attacks, and the friend's guard at `guard`, which
    answers `apl`, or carries no opportunity attack when that is `None`."""

    def __init__(
        self,
        *after: int,
        apl: str | None = SWING,
        guard: Cell = BESIDE,
        weapon: Weapon | None = GREATSWORD,
        refuses: bool = False,
    ) -> None:
        self.after = ScriptedRng(after)
        self.log = EventLog()
        self.world = World(log=self.log, rng=self.after)
        self.guard = creature("guard", guard, weapon)
        self.foe = creature("foe", Cell(1, 0), GREATSWORD)
        self.friend = creature("friend", Cell(2, 0), GREATSWORD)
        for one, side in (
            (self.guard, "ours"),
            (self.foe, "theirs"),
            (self.friend, "ours"),
        ):
            self.world.seat(one, side)
        self.notes = Notes(self.guard, refuses=refuses)
        self.guard.attach(self.notes)
        self.guard.attach(Guards(self.guard))
        if apl is not None:
            policy = Apl.from_yaml(apl).bind(self.guard, self.world)
            self.guard.dispatcher.bind(gate=policy)
            self.guard.attach(
                OpportunityAttacks(
                    self.guard,
                    world=self.world,
                    rng=self.after,
                    trigger=policy.namespace.trigger,
                    policy=policy,
                )
            )

    def provoke(self) -> None:
        """The foe attacks the friend, and misses."""
        resolve_attack(
            self.foe,
            self.friend,
            rng=ScriptedRng([MISS]),
            log=self.log,
            world=self.world,
        )

    @property
    def answers(self) -> list[tuple[object, ...]]:
        return [r for r in self.log if r[0] == ATTACK and r[1] == "guard"]


def test_the_attack_asked_for_is_an_opportunity_attack() -> None:
    """15 + 3 + 2 hits for 4 + 4 + 3 = 11, and the Reaction is spent on it."""
    fight = Fight(15, 4, 4)
    fight.provoke()
    assert fight.answers == [
        (ATTACK, "guard", "foe", "Greatsword", Outcome.HIT, 11),
    ]
    assert fight.notes.declared == [(fight.foe, True)]
    assert fight.notes.actions == [("opportunity_attack", ActionCost.REACTION)]
    assert fight.guard.economy.reactions == 0
    assert fight.foe.position == Cell(1, 0)
    assert fight.after.exhausted


def test_there_is_one_reaction_for_it() -> None:
    fight = Fight(15, 4, 4)
    fight.provoke()
    fight.provoke()
    assert len(fight.answers) == 1


def test_the_policy_chooses_the_option() -> None:
    fight = Fight(5, apl=GRAPPLE, weapon=None)
    fight.provoke()
    assert any(isinstance(effect, Grappled) for effect in fight.foe.effects)
    assert fight.guard.economy.reactions == 0
    assert fight.after.exhausted


@pytest.mark.parametrize(
    ("apl", "answers"),
    [
        ('- {action: opportunity_attack, if: "target.hp_pct < 0.5"}', 0),
        ('- {action: opportunity_attack, if: "target.hp_pct > 0.5"}', 1),
        ("- {action: attack}", 0),
    ],
)
def test_the_policy_says_whether_to_make_it(apl: str, answers: int) -> None:
    """`target` is the creature attacked, which is at full hit points."""
    fight = Fight(*(15, 4, 4) * answers, apl=apl)
    fight.provoke()
    assert len(fight.answers) == answers
    assert fight.guard.economy.reactions == 1 - answers


def test_a_creature_out_of_reach_is_not_attacked() -> None:
    fight = Fight(guard=Cell(-1, 0))
    fight.provoke()
    assert fight.answers == []
    assert fight.guard.economy.reactions == 1


def test_a_guard_that_cannot_make_opportunity_attacks_makes_none() -> None:
    """XPHB 107, Addle: "The target can't make Opportunity Attacks"."""
    fight = Fight()
    fight.guard.effects.apply(Addled(fight.guard))
    fight.provoke()
    assert fight.answers == []
    assert fight.guard.economy.reactions == 1


def test_what_answers_the_offer_sees_that_the_target_stays() -> None:
    fight = Fight(15, 4, 4)
    seen: list[tuple[object, object, object]] = []

    class Sees(HookSource):
        __slots__ = ()
        ID = "test.sees"

        @hook("on_leave_reach")
        def see(self, ctx: LeaveReachContext) -> R:
            seen.append((ctx.mover, ctx.origin, ctx.destination))
            return R.SKIPPED

    fight.guard.attach(Sees(fight.guard))
    fight.provoke()
    assert seen == [(fight.foe, Cell(1, 0), Cell(1, 0))]


def test_an_action_refused_makes_no_attack_and_keeps_the_reaction() -> None:
    fight = Fight(refuses=True)
    fight.provoke()
    assert fight.answers == []
    assert fight.guard.economy.reactions == 1


def test_a_creature_that_carries_no_opportunity_attack_makes_none() -> None:
    fight = Fight(apl=None)
    fight.provoke()
    assert fight.answers == []


@pytest.mark.parametrize("gone", ["guard", "foe"])
def test_neither_a_fallen_guard_nor_a_dead_target_has_one(gone: str) -> None:
    fight = Fight()
    if gone == "guard":
        fight.guard.hp = 0
    else:
        fight.foe.die()
    fight.world.aftermath.ask("test", MakeOpportunityAttack(fight.guard, fight.foe))
    fight.world.aftermath.settle()
    assert fight.answers == []


def test_a_creature_outside_the_encounter_is_an_error() -> None:
    fight = Fight()
    stranger = creature("stranger", Cell(0, 1), None)
    fight.world.aftermath.ask("test", MakeOpportunityAttack(fight.guard, stranger))
    with pytest.raises(EngineAssemblyError, match="stranger"):
        fight.world.aftermath.settle()
