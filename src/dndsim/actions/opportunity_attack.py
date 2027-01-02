"""The Opportunity Attack: one melee attack, made with the Reaction, against a
creature leaving your reach (XPHB, "Combat" -> Opportunity Attacks).

`OpportunityAttack` is the Command, the Damage option; `OpportunityGrapple`,
`OpportunityShoveDown` and `OpportunityShovePush` are the Unarmed Strike's
other options made as one. `OpportunityAttacks` is the rule a creature
carries, which the movement audience offers it (`engine/triggers.py`) and its
policy answers. `docs/decisions.md` § w2c2, § w3m, § w4m.
"""

from typing import ClassVar, Protocol

from dndsim.actions.attack import Attack
from dndsim.actions.base import Action
from dndsim.actions.unarmed import Grapple, ShoveDown, ShovePush
from dndsim.core.log import EventLog
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature, hands_for
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.engine.attack import (
    FRESH,
    AttackContexts,
    AttackResult,
    Trigger,
    within_reach,
)
from dndsim.engine.world import World
from dndsim.hooks.contexts import LeaveReachContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.definitions import ON_LEAVE_REACH
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import ActionCost, SaveOutcome

__all__ = [
    "OPTIONS",
    "OpportunityAttack",
    "OpportunityAttacks",
    "OpportunityGrapple",
    "OpportunityShoveDown",
    "OpportunityShovePush",
    "Options",
]


class OpportunityAttack(Attack):
    """`actor` attacks `target`, which is in its reach, with a melee
    weapon it holds that reaches `target`; when it holds none, with one it makes
    in a free hand; or with an Unarmed Strike when it can make none or only its
    fist reaches (`docs/decisions.md` § w2k, § w3v, § w4l).

    Refused against a creature on `actor`'s own side of `world`. It is a melee
    attack, so a Thrown melee weapon is swung and a Ranged weapon's wielder
    strikes unarmed. This is the Damage option; the other three are
    `OPTIONS`' remaining classes.
    `resolve()` carries it out without spending the Reaction, for the
    dispatcher that spends it (`docs/decisions.md` § w2c2, § w2f2).
    """

    __slots__ = ()

    ID: ClassVar[str] = "opportunity_attack"
    OPTION: ClassVar[str] = "damage"
    """The option's name, as `with: option:` writes it."""
    COST: ClassVar[ActionCost | None] = ActionCost.REACTION
    OPPORTUNITY: ClassVar[bool] = True

    def __init__(
        self,
        actor: Creature,
        target: Creature,
        *,
        world: World,
        contexts: AttackContexts = FRESH,
        trigger: Trigger | None = None,
        log: EventLog | None = None,
    ) -> None:
        super().__init__(
            actor,
            target,
            weapon=_swung(actor, target),
            contexts=contexts,
            trigger=trigger,
            log=log,
            world=world,
        )

    def _permits(self) -> bool:
        world, actor, target = self.world, self.actor, self.target
        return (
            world is not None
            and target in world
            and actor in world
            and world.side_of(target) != world.side_of(actor)
            and super()._permits()
        )

    def _reaches(self, weapon: Weapon) -> bool:
        return not weapon.ranged and within_reach(self.actor, self.target, weapon)

    def resolve(self, *, rng: Rng) -> AttackResult:
        """Make the attack with its Reaction already accounted for.

        Raises `ValueError` when `is_legal()` would have said no.
        """
        if not self.is_legal():
            raise ValueError(
                f"{self.actor.name} cannot make an opportunity attack against "
                f"{self.target.name} now; is_legal() answers first"
            )
        return self._perform(rng)


def _swung(actor: Creature, target: Creature) -> Weapon:
    """The first melee weapon `actor` holds that reaches `target`, the main
    hand's first; else an Unarmed Strike whose reach is lengthened to it; else
    the first weapon it holds; else the first melee weapon it can make now that
    reaches; else an Unarmed Strike."""
    weapon = _held(actor, target)
    if weapon is UNARMED_STRIKE and actor.makes:
        free = actor.free_hands
        for made in actor.makes:
            if (
                not made.ranged
                and hands_for(made) <= free
                and within_reach(actor, target, made)
            ):
                return made
    if (
        weapon is not UNARMED_STRIKE
        and actor.reach_with(UNARMED_STRIKE) > UNARMED_STRIKE.reach_ft
        and not within_reach(actor, target, weapon)
        and within_reach(actor, target, UNARMED_STRIKE)
    ):
        return UNARMED_STRIKE
    return weapon


def _held(actor: Creature, target: Creature) -> Weapon:
    main, off = actor.weapon, actor.off_hand
    if off is None or off.ranged:
        return UNARMED_STRIKE if main is None or main.ranged else main
    if main is None or main.ranged:
        return off
    if within_reach(actor, target, main) or not within_reach(actor, target, off):
        return main
    return off


class _Reacting(Action[SaveOutcome | None]):
    """An Unarmed Strike option made as an opportunity attack: the Reaction's,
    against an enemy in `world`; `resolve()` carries it out without spending
    the Reaction, for the dispatcher that spends it."""

    __slots__ = ()

    ID: ClassVar[str] = OpportunityAttack.ID
    OPTION: ClassVar[str]
    COST: ClassVar[ActionCost | None] = ActionCost.REACTION

    target: Creature
    world: World

    def _permits(self) -> bool:
        world, actor, target = self.world, self.actor, self.target
        return (
            target in world
            and actor in world
            and world.side_of(target) != world.side_of(actor)
            and super()._permits()  # type: ignore[safe-super]
        )

    def resolve(self, *, rng: Rng) -> SaveOutcome | None:
        """Make the option with its Reaction already accounted for.

        Raises `ValueError` when `is_legal()` would have said no.
        """
        if not self.is_legal():
            raise ValueError(
                f"{self.actor.name} cannot take {self.ID} against "
                f"{self.target.name} now; is_legal() answers first"
            )
        return self._perform(rng)


class OpportunityGrapple(_Reacting, Grapple):
    """`Grapple`, made as an opportunity attack."""

    __slots__ = ()

    OPTION: ClassVar[str] = "grapple"


class OpportunityShoveDown(_Reacting, ShoveDown):
    """`ShoveDown`, made as an opportunity attack."""

    __slots__ = ()

    OPTION: ClassVar[str] = "shove_prone"


class OpportunityShovePush(_Reacting, ShovePush):
    """`ShovePush`, made as an opportunity attack."""

    __slots__ = ()

    OPTION: ClassVar[str] = "shove_push"


OPTIONS: tuple[type[OpportunityAttack | _Reacting], ...] = (
    OpportunityAttack,
    OpportunityGrapple,
    OpportunityShoveDown,
    OpportunityShovePush,
)
"""Every option of an opportunity attack, each its own Command under the one
id and gate `OpportunityAttack.ID`, the Damage option first."""

_UNARMED: tuple[type[_Reacting], ...] = (
    OpportunityGrapple,
    OpportunityShoveDown,
    OpportunityShovePush,
)


class Options(Protocol):
    """The policy, asked which option of a gated reaction to take."""

    def named(self, gate_id: str) -> frozenset[str]:
        """The options any entry under `gate_id` names."""
        ...

    def option(self, gate_id: str, offered: frozenset[str]) -> str | None:
        """The first of `offered` an entry under `gate_id` names and whose
        `if:` passes, or `None`."""
        ...


class OpportunityAttacks(HookSource):
    """Offers its owner an opportunity attack against each creature that
    leaves its reach, gated on the owner's policy under `OpportunityAttack.ID`.

    With no `policy` it is the Damage option; with one, it is whichever legal
    option `policy` names first. `contexts` is the reaction's own attack pool,
    never the one the owner's turn uses (`docs/decisions.md` § w1f, § w2c2);
    `trigger` is handed to `resolve_attack()`. What it does is written to
    `world`'s log.
    """

    __slots__ = (
        "_creature",
        "_unarmed",
        "contexts",
        "policy",
        "rng",
        "trigger",
        "world",
    )

    ID: ClassVar[str] = "opportunity_attack"

    def __init__(
        self,
        owner: Creature,
        *,
        world: World,
        rng: Rng,
        contexts: AttackContexts = FRESH,
        trigger: Trigger | None = None,
        policy: Options | None = None,
    ) -> None:
        super().__init__(owner)
        self._creature = owner
        self.world = world
        self.rng = rng
        self.contexts = contexts
        self.trigger = trigger
        self.policy = policy
        named = frozenset() if policy is None else policy.named(OpportunityAttack.ID)
        self._unarmed = tuple(option for option in _UNARMED if option.OPTION in named)

    def offer(self, target: Creature) -> None:
        """Offer its owner the attack against `target`, which stays where it
        is: the same offer a step out of reach makes, answered by this rule
        alone."""
        square = target.position
        ctx = LeaveReachContext(
            creature=self._creature, mover=target, origin=square, destination=square
        )
        self._creature.dispatcher.dispatch(ON_LEAVE_REACH, ctx, only=(self,))
        ctx.close()

    @hook(
        "on_leave_reach",
        costs=ActionCost.REACTION,
        gate=OpportunityAttack.ID,
    )
    def swing(self, ctx: LeaveReachContext) -> R:
        """Takes an option against the mover; the dispatcher spends the
        Reaction on `APPLIED`."""
        world = self.world
        mover = world.holder(ctx.mover)
        if mover is None:
            return R.SKIPPED
        attack = OpportunityAttack(
            self._creature,
            mover,
            world=world,
            contexts=self.contexts,
            trigger=self.trigger,
            log=world.log,
        )
        policy = self.policy
        if policy is None or not self._unarmed:
            if not attack.is_legal():
                return R.SKIPPED
            attack.resolve(rng=self.rng)
            return R.APPLIED
        offers: list[OpportunityAttack | _Reacting] = [attack]
        offers += (
            option(self._creature, mover, world=world)  # type: ignore[call-arg]
            for option in self._unarmed
        )
        legal = {offer.OPTION: offer for offer in offers if offer.is_legal()}
        chosen = policy.option(OpportunityAttack.ID, frozenset(legal))
        if chosen is None:
            return R.SKIPPED
        legal[chosen].resolve(rng=self.rng)
        return R.APPLIED
