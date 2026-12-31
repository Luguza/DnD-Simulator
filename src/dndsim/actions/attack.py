"""The Attack action: one attack with a weapon (XPHB, "Actions" -> Attack), and
the Light property's Bonus Action attack (XPHB, "Equipment" -> Light)."""

from typing import ClassVar, NamedTuple

from dndsim.actions.base import Action
from dndsim.core.log import EventLog
from dndsim.core.rng import Rng
from dndsim.creatures.creature import HANDS, Creature, hands_for
from dndsim.creatures.effects import one_event
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.engine.attack import (
    FRESH,
    PREVENTED,
    AttackContexts,
    AttackResult,
    Trigger,
    resolve_attack,
    within_range,
    within_reach,
)
from dndsim.engine.world import World
from dndsim.rules.enums import ActionCost, ActionKind, WeaponProperty

__all__ = ["Attack", "LightAttack"]

_THROWN = WeaponProperty.THROWN
_LIGHT = WeaponProperty.LIGHT
_LOADING = WeaponProperty.LOADING
_LEFT_THE_HAND = -1


class _Plan(NamedTuple):
    """How the weapon comes to hand for one attack: the hand it is held in,
    `None` to draw it; whether it is thrown; the hands to stow first; how many
    of the Attack action's equips and unequips that takes; whether it takes
    the turn's object interaction too; and whether it is made for the attack
    and gone after it."""

    hand: int | None
    thrown: bool
    stow: tuple[int, ...] = ()
    swaps: int = 0
    interacts: bool = False
    made: bool = False


_UNARMED = _Plan(None, False)

_STOWS = ((1,), (0,), (1, 0))
"""Which hands may be emptied for a weapon, the first that will do."""


class Attack(Action[AttackResult]):
    """`actor` attacks `target` with `weapon`, or with what it holds in its
    main hand.

    One attack of the Attack action. The weapon is held, or carried and drawn,
    stowing what is held first when the hands are full. Each attack of the
    action equips or unequips one weapon, before or after it, and the turn's
    object interaction stows one more (`docs/decisions.md` § w3v). A Thrown
    weapon is drawn as part of its throw, leaves the hand, and the next carried
    of its name is drawn;
    an Ammunition weapon spends a piece and needs a hand free to load when it
    is one-handed, unless `actor` loads it freely (`docs/decisions.md` § w2k,
    § w4b). A weapon `actor` makes takes a hand that holds nothing, and is gone
    once the attack is made (`docs/decisions.md` § w4l). `contexts`, `trigger`,
    `log` and `world` are handed to `resolve_attack()`, which a ranged attack
    cannot be resolved without a `world` for (`docs/decisions.md` § w2f2).
    """

    __slots__ = (
        "contexts",
        "log",
        "target",
        "trigger",
        "weapon",
        "world",
    )

    ID: ClassVar[str] = "attack"
    COST: ClassVar[ActionCost | None] = ActionCost.ACTION
    KIND: ClassVar[ActionKind | None] = ActionKind.ATTACK
    ATTACKS: ClassVar[int] = 1
    REFUSED: ClassVar[AttackResult] = PREVENTED
    OPPORTUNITY: ClassVar[bool] = False
    """Whether it is an Opportunity Attack."""
    LIGHT: ClassVar[bool] = False
    """Whether it is the Light property's extra attack."""

    def __init__(
        self,
        actor: Creature,
        target: Creature,
        *,
        weapon: Weapon | None = None,
        contexts: AttackContexts = FRESH,
        trigger: Trigger | None = None,
        log: EventLog | None = None,
        world: World | None = None,
    ) -> None:
        super().__init__(actor)
        self.target = target
        self.weapon = weapon
        self.contexts = contexts
        self.trigger = trigger
        self.log = log
        self.world = world

    def _wielding(self) -> Weapon | None:
        return self.actor.weapon if self.weapon is None else self.weapon

    def _permits(self) -> bool:
        actor, target = self.actor, self.target
        weapon = self._wielding()
        return (
            weapon is not None
            and target is not actor
            and not target.dead
            and self._reaches(weapon)
            and self._plan(weapon) is not None
        )

    def _once(self) -> tuple[str, ...]:
        """With the Loading weapon it fires, one piece of whose ammunition is
        all an action fires (XPHB "Loading"), unless its owner
        `loads_freely`."""
        weapon = self._wielding()
        if (
            weapon is None
            or _LOADING not in weapon.properties
            or weapon.name in self.actor.loads_freely
        ):
            return super()._once()
        return (*super()._once(), weapon.name)

    def _reaches(self, weapon: Weapon) -> bool:
        return within_range(self.actor, self.target, weapon)

    def _hands(self) -> tuple[int, ...]:
        """The hands whose weapon this attack may be made with."""
        return (0, 1)

    def _plan(self, weapon: Weapon) -> _Plan | None:
        """How `weapon` comes to hand, or `None` when it cannot."""
        if weapon == UNARMED_STRIKE:
            return _UNARMED
        actor = self.actor
        thrown = _THROWN in weapon.properties and (
            weapon.ranged or not within_reach(actor, self.target, weapon)
        )
        kind = weapon.ammunition
        if kind is not None and actor.ammunition(kind) < 1:
            return None
        # Loading a one-handed weapon needs the other hand (XPHB "Ammunition").
        loads = (
            1
            if kind is not None
            and hands_for(weapon) == 1
            and weapon.name not in actor.loads_freely
            else 0
        )
        held = (actor.weapon, actor.off_hand)
        made = bool(actor.makes) and actor.makes_weapon(weapon)
        for hand in () if made else self._hands():
            holding = held[hand]
            if holding is weapon or holding == weapon:
                if loads and actor.hands_held + loads > HANDS:
                    other = 1 - hand
                    if held[other] is None:
                        return None
                    return self._priced(hand, thrown, (other,))
                return _Plan(hand, thrown)
        if not made and actor.stowed.get(weapon, 0) < 1:
            return None
        free = actor.free_hands if made else HANDS - actor.hands_held
        need = hands_for(weapon) + loads
        if free >= need:
            return self._priced(None, thrown, (), made)
        for stow in _STOWS:
            freed = free + sum(hands_for(held[hand]) for hand in stow)
            if freed >= need and all(held[hand] is not None for hand in stow):
                return self._priced(None, thrown, stow, made)
        return None

    def _priced(
        self,
        hand: int | None,
        thrown: bool,
        stow: tuple[int, ...],
        made: bool = False,
    ) -> _Plan | None:
        """The plan with what it takes to draw the weapon, unless it is held,
        thrown or `made`, and to stow `stow`; `None` when that is more than is
        left."""
        economy = self.actor.economy
        draws = 0 if thrown or made or hand is not None else 1
        needed = draws + len(stow)
        left = economy.swaps + (1 if self.attack_action else 0)
        if needed <= left:
            return _Plan(hand, thrown, stow, needed, made=made)
        # The interaction stows one weapon and draws none. It may be one an
        # earlier attack's swap stowed, which leaves that swap to draw with.
        stows = stow or economy.swap_stowed
        if not stows or needed > left + 1 or not economy.can_interact():
            return None
        return _Plan(hand, thrown, stow, left, True, made)

    def _perform(self, rng: Rng) -> AttackResult:
        actor = self.actor
        weapon = self._wielding()
        if weapon is None:
            raise ValueError(f"{actor.name} has no weapon to attack with")
        plan = self._plan(weapon)
        if plan is None:
            raise ValueError(f"{actor.name} cannot bring {weapon.name} to hand")
        if plan is _UNARMED:
            # What follows from it finds the swap it left.
            with one_event(actor):
                result = self._resolve(rng, weapon)
                if self.attack_action and result is not PREVENTED:
                    actor.economy.grant_swap()
            return result
        # What the attack costs, the piece shot and the weapon thrown, is gone
        # before anything that follows from it starts.
        with one_event(actor):
            return self._attack_with(rng, weapon, plan)

    def _attack_with(self, rng: Rng, weapon: Weapon, plan: _Plan) -> AttackResult:
        """Bring `weapon` to hand as `plan` says, attack, and pay for it."""
        actor = self.actor
        # In hand before the attack is declared; nothing is spent until it is
        # not vetoed, and a vetoed attack puts the hands back as they were.
        hand = plan.hand
        another = self._another(weapon, plan)
        held = (actor.weapon, actor.off_hand)
        for each in plan.stow:
            actor.stow(each)
        drawn = hand is None
        if hand is None:
            hand = actor.make(weapon) if plan.made else actor.draw(weapon)
        result = self._resolve(rng, weapon)
        if result is PREVENTED:
            if self._done is not None:
                # No piece was fired, so the action may still fire one.
                self._done.discard(weapon.name)
            if plan.made:
                self._vanish(weapon, hand)
            elif drawn:
                actor.stow(hand)
            for each in plan.stow:
                stowed = held[each]
                if stowed is not None:
                    actor.draw(stowed, each)
            return result
        economy = actor.economy
        if self.attack_action:
            economy.grant_swap()
        economy.take_swaps(plan.swaps)
        if plan.interacts:
            economy.interact()
        elif plan.stow:
            economy.swap_stowed = True
        if weapon.ammunition is not None:
            actor.spend_ammunition(weapon.ammunition)
        if self.LIGHT:
            economy.light_attack_made = True
            if economy.light_stowed is None and economy.light_attack in plan.stow:
                economy.light_stowed = held[economy.light_attack]
        elif self.attack_action and weapon.has(_LIGHT):
            first = economy.light_attack is None
            one = (first or not another) and not plan.thrown
            economy.light_attack = hand if one else _LEFT_THE_HAND
            economy.light_stowed = None
        elif not another:
            # Made by an attack that earns nothing, it is still the one.
            economy.light_attack = _LEFT_THE_HAND if plan.thrown else hand
            economy.light_stowed = None
        elif economy.light_stowed is None and economy.light_attack in plan.stow:
            economy.light_stowed = held[economy.light_attack]
        if plan.made:
            self._vanish(weapon, hand)
        elif plan.thrown and (actor.weapon, actor.off_hand)[hand] == weapon:
            actor.let_go(hand)
            # By name: a Versatile weapon held in two hands is not equal to
            # the one-handed copies carried (`docs/decisions.md` § w2k).
            spare = next(
                (
                    w
                    for w in actor.stowed
                    if w.name == weapon.name and actor.can_hold(w)
                ),
                None,
            )
            if spare is not None:
                actor.draw(spare)
        return result

    def _vanish(self, weapon: Weapon, hand: int) -> None:
        """End `weapon`, made in `hand`, unless something already has."""
        actor = self.actor
        if (actor.weapon, actor.off_hand)[hand] == weapon:
            actor.let_go(hand)

    def _another(self, weapon: Weapon, plan: _Plan) -> bool:
        """Whether `weapon`, brought to hand by `plan`, is another than the one
        Light weapon this turn's Attack action attacked with."""
        economy = self.actor.economy
        away = economy.light_stowed
        if plan.hand is not None:
            return away is not None or plan.hand != economy.light_attack
        if away is None or away.name != weapon.name:
            return True
        # By name, as a thrown weapon's spare is found.
        carried = self.actor.stowed.items()
        return sum(count for each, count in carried if each.name == away.name) > 1

    def _resolve(self, rng: Rng, weapon: Weapon) -> AttackResult:
        return resolve_attack(
            self.actor,
            self.target,
            rng=rng,
            weapon=weapon,
            contexts=self.contexts,
            trigger=self.trigger,
            log=self.log,
            world=self.world,
            attack_action=self.attack_action,
            opportunity=self.OPPORTUNITY,
            light=self.LIGHT,
        )


class LightAttack(Attack):
    """The Light property's extra attack: `actor` attacks `target` with
    `weapon`, a Light weapon other than the one this turn's Attack action
    attacked with, held, thrown, or drawn as an equip one of that action's
    attacks left. Its damage takes the ability
    modifier only when negative (`docs/decisions.md` § w2k)."""

    __slots__ = ()

    ID: ClassVar[str] = "light_attack"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION
    LIGHT: ClassVar[bool] = True

    def __init__(
        self,
        actor: Creature,
        target: Creature,
        *,
        weapon: Weapon,
        contexts: AttackContexts = FRESH,
        trigger: Trigger | None = None,
        log: EventLog | None = None,
        world: World | None = None,
    ) -> None:
        super().__init__(
            actor,
            target,
            weapon=weapon,
            contexts=contexts,
            trigger=trigger,
            log=log,
            world=world,
        )

    def _permits(self) -> bool:
        weapon = self.weapon
        return (
            weapon is not None
            and weapon.has(_LIGHT)
            and self.actor.economy.light_attack is not None
            and not self.actor.economy.light_attack_made
            and super()._permits()
            and self._draws_another(weapon)
        )

    def _hands(self) -> tuple[int, ...]:
        economy = self.actor.economy
        if economy.light_stowed is not None:
            return super()._hands()
        used = economy.light_attack
        return tuple(hand for hand in (0, 1) if hand != used)

    def _draws_another(self, weapon: Weapon) -> bool:
        plan = self._plan(weapon)
        return plan is not None and self._another(weapon, plan)
