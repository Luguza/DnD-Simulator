"""`on_action`, `on_action_taken` and `on_observed_action`: when an action is
announced, what refusing it costs, and what is no action.

The fight and its arithmetic are `observer_fixtures.Fight`; a second natural 3 is
a second miss. Sources: ROADMAP `w3w`; `docs/hooks.md` `ActionContext`; XPHB
(2024) "Actions", "Bonus Actions", "Reactions", "Extra Attack", "Daze".
"""

from collections.abc import Callable, Sequence
from typing import Any, Final

import pytest

from dndsim.actions.attack import Attack, LightAttack
from dndsim.actions.base import Action
from dndsim.actions.dash import Dash
from dndsim.actions.disengage import Disengage
from dndsim.actions.dodge import Dodge
from dndsim.actions.move import Move
from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.actions.routine import Routine
from dndsim.actions.stabilize import Stabilize
from dndsim.actions.stand_up import StandUp
from dndsim.actions.unarmed import (
    EscapeGrapple,
    Grapple,
    ReleaseGrapple,
    ShoveDown,
    ShovePush,
    UnarmedStrike,
)
from dndsim.conditions.incapacitated import Incapacitated
from dndsim.conditions.prone import Prone
from dndsim.core.dice import Dice
from dndsim.core.errors import FeatureContractError
from dndsim.core.geometry import Cell
from dndsim.core.rng import Rng, ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.dummy import DummyAttack, DummySpec, TargetDummy
from dndsim.engine.attack import AttackResult
from dndsim.engine.damage import resolve_damage
from dndsim.engine.triggers import walk_provoking
from dndsim.engine.turn import take_turn
from dndsim.hooks.contexts import (
    Amount,
    DealDamage,
    MakeAttack,
)
from dndsim.hooks.decorator import R
from dndsim.hooks.registry import Phase
from dndsim.rules.enums import ActionCost, ActionKind, DamageType, Outcome
from interaction_fixtures import Policy, creature
from observer_fixtures import HIT, HP, Fight, ask, cells, line, listen, ready, skip
from weapon_fixtures import DAGGER, HANDAXE

ACTION: Final = ActionCost.ACTION
BONUS: Final = ActionCost.BONUS_ACTION
REACTION: Final = ActionCost.REACTION
FIRE: Final = DamageType.FIRE
EVENTS: Final = ("on_action", "on_action_taken")

Notes = list[tuple[object, ...]]


def announced(one: Creature, *onlookers: Creature) -> Notes:
    """What `one`'s actions are announced as from here on: `(hook, action, kind,
    cost)`, and at each of `onlookers` its name in place of the hook's."""
    notes: Notes = []

    def note(label: str) -> Callable[[Any], R]:
        def act(ctx: Any) -> R:
            assert ctx.creature is one
            notes.append((label, ctx.action, ctx.kind, ctx.cost))
            return R.SKIPPED

        return act

    for event in EVENTS:
        listen(one, event, note(event))
    for other in onlookers:
        listen(other, "on_observed_action", note(other.name))
    return notes


def both(*what: object) -> Notes:
    return [(event, *what) for event in EVENTS]


def refuse(one: Creature, *, name: str = "test.refuses") -> None:
    listen(one, "on_action", lambda ctx: ctx.veto("no"), name=name, phase=Phase.EARLY)


def attack(fight: Fight) -> Attack:
    return Attack(fight.hero, fight.foe, log=fight.log, world=fight.world)


# --- One action -------------------------------------------------------------------


def test_an_action_is_announced_before_and_after_it_and_to_everyone_else() -> None:
    fight = Fight(3)
    ready(fight.hero)
    notes = announced(fight.hero, fight.foe, fight.near, fight.far)
    listen(fight.hero, "on_miss", lambda ctx: notes.append(("miss",)))

    attack(fight).execute(rng=fight.rng)

    what = ("attack", ActionKind.ATTACK, ACTION)
    assert notes == [
        ("on_action", *what),
        ("miss",),
        ("on_action_taken", *what),
        ("foe", *what),
        ("near", *what),
        ("far", *what),
    ]


Made = Callable[[Fight], Action[Any]]


def _escape(fight: Fight) -> Action[Any]:
    """The foe grapples the hero, which rolls a 1."""
    ready(fight.foe)
    Grapple(fight.foe, fight.hero, world=fight.world).execute(rng=ScriptedRng([1]))
    return EscapeGrapple(fight.hero, fight.foe)


def _stabilize(fight: Fight) -> Action[Any]:
    dying = creature("dying", player_character=True)
    dying.position = Cell(0, 1)
    dying.hp = 0
    fight.world.seat(dying, "heroes")
    return Stabilize(fight.hero, dying)


ACTIONS: Final[list[tuple[Made, tuple[int, ...], str, ActionKind | None, Any]]] = [
    (attack, (3,), "attack", ActionKind.ATTACK, AttackResult(None, 0)),
    (
        lambda f: UnarmedStrike(f.hero, f.foe, world=f.world),
        (3,),
        "unarmed_strike",
        ActionKind.ATTACK,
        AttackResult(None, 0),
    ),
    (
        lambda f: ShoveDown(f.hero, f.foe, world=f.world),
        (1,),
        "shove_prone",
        ActionKind.ATTACK,
        None,
    ),
    (
        lambda f: ShovePush(f.hero, f.foe, world=f.world),
        (1,),
        "shove_push",
        ActionKind.ATTACK,
        None,
    ),
    (lambda f: Dash(f.hero), (), "dash", ActionKind.DASH, None),
    (lambda f: Dodge(f.hero), (), "dodge", ActionKind.DODGE, None),
    (lambda f: Disengage(f.hero), (), "disengage", ActionKind.DISENGAGE, None),
    (_stabilize, (10,), "stabilize", ActionKind.HELP, False),
    (_escape, (10,), "escape_grapple", None, False),
]


@pytest.mark.parametrize(
    ("make", "faces", "action", "what", "refused"),
    ACTIONS,
    ids=[row[2] for row in ACTIONS],
)
def test_every_action_is_announced_once_as_what_it_is(
    make: Made, faces: tuple[int, ...], action: str, what: object, refused: object
) -> None:
    fight = Fight(*faces)
    ready(fight.hero)
    command = make(fight)
    notes = announced(fight.hero)
    command.execute(rng=fight.rng)
    assert notes == both(action, what, ACTION)
    assert fight.rng.exhausted


@pytest.mark.parametrize(
    ("make", "faces", "action", "what", "refused"),
    ACTIONS,
    ids=[row[2] for row in ACTIONS],
)
def test_a_refused_action_is_spent_and_does_nothing(
    make: Made, faces: tuple[int, ...], action: str, what: object, refused: object
) -> None:
    fight = Fight()
    ready(fight.hero)
    command = make(fight)
    refuse(fight.hero)
    notes = announced(fight.hero, fight.near)
    written = len(fight.log)
    movement = fight.hero.economy.movement_ft

    assert command.execute(rng=fight.rng) == refused

    assert notes == []
    assert len(fight.log) == written
    assert (fight.hero.economy.actions, fight.hero.economy.attacks) == (0, 0)
    assert fight.hero.economy.movement_ft == movement
    assert fight.foe.hp == HP


def test_a_refused_routine() -> None:
    """The dummy's own Command is an action like any other, of no kind."""
    spec = DummySpec(
        damage_per_round=(DummyAttack(5, Dice(1, 6), DamageType.SLASHING),)
    )
    dummy, victim = (
        TargetDummy(spec, name="dummy", position=Cell(1, 0)),
        creature("victim"),
    )
    world = line(ScriptedRng([]), victim, dummy)
    ready(dummy)
    refuse(dummy)
    assert Routine(dummy, world=world).execute(rng=ScriptedRng([])) == 0
    assert dummy.economy.actions == 0


def test_a_veto_after_the_action_is_refused() -> None:
    fight = Fight()
    ready(fight.hero)
    listen(fight.hero, "on_action_taken", lambda ctx: ctx.veto("no"), phase=Phase.EARLY)
    with pytest.raises(FeatureContractError):
        Dodge(fight.hero).execute(rng=fight.rng)


# --- The Attack action ------------------------------------------------------------


def two_attacks(fight: Fight) -> None:
    fight.hero.economy.allow_attacks(2)
    ready(fight.hero)


def test_two_attacks_are_one_action() -> None:
    fight = Fight(3, 3)
    two_attacks(fight)
    notes = announced(fight.hero, fight.far)
    listen(fight.hero, "on_miss", lambda ctx: notes.append(("miss",)))
    attack(fight).execute(rng=fight.rng)
    assert [note[0] for note in notes] == ["on_action", "miss"]
    attack(fight).execute(rng=fight.rng)
    assert [note[0] for note in notes] == [
        "on_action",
        "miss",
        "miss",
        "on_action_taken",
        "far",
    ]


def test_two_actions_of_two_attacks_are_two() -> None:
    fight = Fight(3, 3, 3, 3)
    two_attacks(fight)
    fight.hero.economy.grant(ACTION)
    notes = announced(fight.hero)
    for _ in range(4):
        attack(fight).execute(rng=fight.rng)
    assert notes == both("attack", ActionKind.ATTACK, ACTION) * 2


def test_a_refused_attack_action_loses_all_its_attacks() -> None:
    fight = Fight()
    two_attacks(fight)
    refuse(fight.hero)
    assert attack(fight).execute(rng=fight.rng) == AttackResult(None, 0)
    economy = fight.hero.economy
    assert (economy.actions, economy.attacks, economy.bonus_actions) == (0, 0, 1)
    assert not attack(fight).is_legal()


class Takes:
    """Takes the first `count` offers of `action`, then nothing."""

    def __init__(self, action: str, count: int) -> None:
        self.action = action
        self.left = count

    def choose(
        self, actor: Creature, offers: Sequence[Action[Any]]
    ) -> Action[Any] | None:
        if not self.left:
            return None
        self.left -= 1
        return next(one for one in offers if self.action == one.ID)


@pytest.mark.parametrize("attacks", [1, 2])
def test_an_attack_action_is_over_with_its_turn(attacks: int) -> None:
    """One attack of two, and then the end of the turn; or both."""
    fight = Fight(*([3] * attacks))
    two_attacks(fight)
    notes = announced(fight.hero, fight.far)
    listen(fight.hero, "on_miss", lambda ctx: notes.append(("on_miss",)))
    listen(fight.hero, "on_turn_end", lambda ctx: notes.append(("on_turn_end",)))
    take_turn(
        fight.world, fight.hero, 1, policy=Takes("attack", attacks), rng=fight.rng
    )
    what = ("attack", ActionKind.ATTACK, ACTION)
    assert notes == [
        ("on_action", *what),
        *[("on_miss",)] * attacks,
        ("on_action_taken", *what),
        ("far", *what),
        ("on_turn_end",),
    ]


# --- What is no action ------------------------------------------------------------


def test_moving_standing_up_and_letting_go_are_no_actions() -> None:
    fight = Fight()
    ready(fight.hero, fight.foe)
    fight.foe.position = Cell(3, 0)
    fight.hero.effects.apply(Prone(fight.hero))
    notes = announced(fight.hero)
    refuse(fight.hero)
    StandUp(fight.hero).execute(rng=fight.rng)
    Move(fight.hero, fight.foe, world=fight.world).execute(rng=fight.rng)
    assert fight.hero.distance_to(fight.foe) == 5
    fight.foe.position, fight.hero.position = Cell(1, 0), Cell(0, 0)
    Grapple(fight.foe, fight.hero, world=fight.world).execute(rng=ScriptedRng([1]))
    assert len(list(fight.hero.effects)) == 1
    seen = announced(fight.foe)
    ReleaseGrapple(fight.foe, fight.hero).execute(rng=fight.rng)
    assert len(list(fight.hero.effects)) == 0
    assert notes == seen == []


class Feint(Action[None]):
    """A Bonus Action others are folded into."""

    __slots__ = ("folded",)

    ID = "test.feint"
    COST = ActionCost.BONUS_ACTION

    def __init__(self, actor: Creature, folded: Action[Any]) -> None:
        super().__init__(actor)
        self.folded = folded

    def _permits(self) -> bool:
        return True

    def _perform(self, rng: Rng) -> None:
        self.fold(self.folded, rng=rng)


def test_a_dash_folded_into_an_action_is_an_action() -> None:
    fight = Fight()
    ready(fight.hero)
    notes = announced(fight.hero, fight.far)
    Feint(fight.hero, Dash(fight.hero)).execute(rng=fight.rng)
    dash = ("dash", ActionKind.DASH, None)
    feint = ("test.feint", None, BONUS)
    assert notes == [
        ("on_action", *feint),
        ("on_action", *dash),
        ("on_action_taken", *dash),
        ("far", *dash),
        ("on_action_taken", *feint),
        ("far", *feint),
    ]
    assert fight.hero.economy.movement_ft == 60


def test_a_refused_folded_dash_leaves_the_action_it_was_part_of() -> None:
    fight = Fight()
    ready(fight.hero)

    def no_dash(ctx: Any) -> R:
        if ctx.kind is not ActionKind.DASH:
            return R.SKIPPED
        ctx.veto("no")
        return R.APPLIED

    listen(fight.hero, "on_action", no_dash, phase=Phase.EARLY)
    notes = announced(fight.hero)
    Feint(fight.hero, Dash(fight.hero)).execute(rng=fight.rng)
    assert notes == both("test.feint", None, BONUS)
    assert fight.hero.economy.movement_ft == 30


def test_an_attack_folded_into_an_action_is_not_one() -> None:
    fight = Fight(3)
    ready(fight.hero)
    notes = announced(fight.hero)
    Feint(fight.hero, attack(fight)).execute(rng=fight.rng)
    assert notes == both("test.feint", None, BONUS)
    assert fight.hero.economy.actions == 1
    assert fight.rng.exhausted


def test_a_light_attack_is_a_bonus_action_of_no_kind() -> None:
    fight = Fight(3, 3)
    fight.hero.weapon, fight.hero.off_hand = HANDAXE, DAGGER
    ready(fight.hero)
    notes = announced(fight.hero)
    Attack(fight.hero, fight.foe, weapon=HANDAXE, world=fight.world).execute(
        rng=fight.rng
    )
    LightAttack(fight.hero, fight.foe, weapon=DAGGER, world=fight.world).execute(
        rng=fight.rng
    )
    assert notes == both("attack", ActionKind.ATTACK, ACTION) + both(
        "light_attack", None, BONUS
    )


def test_a_follow_up_attack_is_no_action() -> None:
    fight = Fight(3, 3)
    ready(fight.hero)
    notes = announced(fight.hero)
    listen(fight.hero, "on_miss", _once(ask(MakeAttack(fight.hero, fight.foe))))
    attack(fight).execute(rng=fight.rng)
    assert notes == both("attack", ActionKind.ATTACK, ACTION)
    assert fight.rng.exhausted


def _once(act: Callable[[Any], object]) -> Callable[[Any], object]:
    left = [act]
    return lambda ctx: left.pop()(ctx) if left else R.SKIPPED


# --- A Reaction a handler takes ---------------------------------------------------


def guard(*faces: int) -> Fight:
    """The foe is about to leave the hero's reach, and the hero may strike it."""
    fight = Fight(*faces)
    fight.hero.dispatcher.bind(gate=Policy())
    fight.hero.attach(OpportunityAttacks(fight.hero, world=fight.world, rng=fight.rng))
    ready(fight.foe)
    return fight


def guarded(*faces: int) -> tuple[Fight, Notes]:
    """`guard()`, and what the hero's actions are announced as."""
    fight = guard(*faces)
    return fight, announced(fight.hero, fight.foe, fight.far)


def test_an_opportunity_attack_is_a_reaction_of_no_kind() -> None:
    fight, notes = guarded(3)
    listen(fight.hero, "on_miss", lambda ctx: notes.append(("miss",)))
    walk_provoking(fight.foe, cells(2), fight.world)
    what = ("opportunity_attack", None, REACTION)
    assert notes == [
        ("on_action", *what),
        ("miss",),
        ("on_action_taken", *what),
        ("foe", *what),
        ("far", *what),
    ]
    assert fight.hero.economy.reactions == 0


def test_a_refused_opportunity_attack_keeps_its_reaction() -> None:
    fight, notes = guarded()
    refuse(fight.hero)
    walk_provoking(fight.foe, cells(2), fight.world)
    assert notes == []
    assert fight.hero.economy.reactions == 1
    assert fight.foe.position == Cell(2, 0)


def shielded(fight: Fight, act: Callable[[Any], object]) -> Notes:
    """The foe's Reaction, `act`, to damage."""
    listen(fight.foe, "on_incoming_damage", act, name="test.shield", costs=REACTION)
    return announced(fight.foe, fight.near)


def halve(ctx: Any) -> None:
    ctx.halve("shield")


def burn(fight: Fight, amount: int = 10) -> int:
    return resolve_damage(fight.foe, {FIRE: amount}, rng=fight.rng, attacker=fight.hero)


def test_a_reaction_that_applied_is_announced_after_it() -> None:
    fight = Fight()
    notes = shielded(fight, halve)
    assert burn(fight) == 5
    what = ("test.shield", None, REACTION)
    assert notes == [("on_action", *what), ("on_action_taken", *what), ("near", *what)]


def test_a_reaction_that_skipped_was_not_taken() -> None:
    fight = Fight()
    notes = shielded(fight, skip)
    assert burn(fight) == 10
    assert notes == [("on_action", "test.shield", None, REACTION)]
    assert fight.foe.economy.reactions == 1


def test_a_refused_reaction_does_not_run_and_is_kept() -> None:
    fight = Fight()
    ran: list[object] = []
    notes = shielded(fight, ran.append)
    refuse(fight.foe)
    assert burn(fight) == 10
    assert ran == notes == []
    assert fight.foe.economy.reactions == 1


def test_a_reaction_already_spent_is_not_announced_again() -> None:
    fight = Fight()
    notes = shielded(fight, halve)
    burn(fight)
    del notes[:]
    assert burn(fight) == 10
    assert notes == []


def test_a_handler_of_on_action_that_costs_a_reaction_does_not_ask_itself() -> None:
    fight = Fight()
    ready(fight.hero)
    asked: list[str] = []
    listen(
        fight.hero, "on_action", lambda ctx: asked.append(ctx.action), costs=REACTION
    )
    Dodge(fight.hero).execute(rng=fight.rng)
    assert asked == ["dodge"]
    assert fight.hero.economy.reactions == 0


def test_a_reaction_spent_on_the_announcement_of_another_leaves_none() -> None:
    """The foe has one Reaction, and spends it answering that it is about to
    take one: the first is not taken."""
    fight = Fight()
    ran: list[object] = []
    listen(fight.foe, "on_incoming_damage", ran.append, costs=REACTION)
    listen(fight.foe, "on_action", lambda ctx: None, costs=REACTION)
    assert burn(fight) == 10
    assert ran == []
    assert fight.foe.economy.reactions == 0


def test_a_creature_mid_reaction_has_no_other_to_take() -> None:
    """The hero's Opportunity Attack misses, the foe ripostes at 12 + 3 for 1d4
    (2), and the hero, whose Reaction that attack is, cannot halve it."""
    fight = guard(3, 12, 2)
    fight.foe.weapon = DAGGER
    listen(
        fight.foe,
        "on_observed_miss",
        ask(MakeAttack(fight.foe, fight.hero)),
        costs=REACTION,
    )
    listen(fight.hero, "on_incoming_damage", halve, costs=REACTION)
    walk_provoking(fight.foe, cells(2), fight.world)
    assert fight.hero.hp == HP - 2
    assert fight.hero.economy.reactions == 0


# --- Stopped by what the announcement does --------------------------------------------


def stun(one: Creature) -> None:
    listen(one, "on_action", lambda ctx: ctx.apply_effect(one, Incapacitated(one)))


def test_an_action_is_stopped_by_incapacitation_at_its_announcement() -> None:
    fight = Fight()
    two_attacks(fight)
    stun(fight.hero)
    notes = announced(fight.hero)
    assert attack(fight).execute(rng=fight.rng) == AttackResult(None, 0)
    assert [note[0] for note in notes] == ["on_action"]
    assert (fight.hero.economy.actions, fight.hero.economy.attacks) == (0, 0)


def test_a_reaction_is_stopped_by_incapacitation_at_its_announcement() -> None:
    """XPHB Rules Glossary "Incapacitated": no Reaction either."""
    fight = Fight()
    shielded(fight, halve)
    stun(fight.foe)
    assert burn(fight) == 10
    assert fight.foe.economy.reactions == 1


def test_an_opportunity_attack_is_stopped_by_incapacitation() -> None:
    fight, notes = guarded()
    stun(fight.hero)
    walk_provoking(fight.foe, cells(2), fight.world)
    assert [note[0] for note in notes] == ["on_action"]
    assert fight.foe.position == Cell(2, 0)


def test_an_attack_whose_target_an_announcement_moved_away_is_not_made() -> None:
    fight = Fight()
    ready(fight.hero)

    def away(ctx: Any) -> None:
        fight.foe.position = Cell(5, 5)

    listen(fight.hero, "on_action", away)
    assert attack(fight).execute(rng=fight.rng) == AttackResult(None, 0)
    assert fight.hero.economy.actions == 0


@pytest.mark.parametrize("watched", [False, True])
def test_a_follow_up_waits_for_the_event_a_reaction_was_taken_in(watched: bool) -> None:
    """What the hero's Reaction asks for as the foe leaves its reach happens
    after the hero's other source has seen the foe go, whether or not anybody
    is told of the Reaction."""
    fight = Fight()
    ready(fight.foe)
    listen(
        fight.hero,
        "on_leave_reach",
        ask(DealDamage(fight.foe, Amount(flat=5), FIRE, fight.hero)),
        costs=REACTION,
    )
    seen: list[int] = []
    listen(fight.hero, "on_leave_reach", lambda ctx: seen.append(fight.foe.hp))
    if watched:
        listen(fight.far, "on_observed_action", skip)
    walk_provoking(fight.foe, cells(2), fight.world)
    assert (seen, fight.foe.hp) == ([HP], HP - 5)


def test_a_sentinel_answers_an_observed_action() -> None:
    """The near one, beside the foe, strikes when it Disengages: 12 + 3 hits
    for 1d4 (2)."""
    fight = Fight(12, 2)
    ready(fight.foe)
    fight.near.position = Cell(1, 1)
    fight.near.weapon = DAGGER
    listen(
        fight.near,
        "on_observed_action",
        lambda ctx: (
            ctx.follow_up(MakeAttack(fight.near, ctx.creature))
            if ctx.kind is ActionKind.DISENGAGE
            else R.SKIPPED
        ),
        costs=REACTION,
    )
    Disengage(fight.foe).execute(rng=fight.rng)
    assert fight.foe.hp == HP - 2
    assert fight.near.economy.reactions == 0


def test_an_attack_that_drops_its_attacker_was_still_taken() -> None:
    fight = Fight(3)
    ready(fight.hero)
    notes = announced(fight.hero)
    listen(
        fight.foe,
        "on_observed_miss",
        ask(DealDamage(fight.hero, Amount(flat=HP), FIRE, fight.foe)),
    )
    attack(fight).execute(rng=fight.rng)
    assert fight.hero.dead
    assert notes == both("attack", ActionKind.ATTACK, ACTION)


def test_an_outcome_is_the_same_with_an_action_listened_to() -> None:
    fight = Fight(*HIT)
    ready(fight.hero)
    announced(fight.hero, fight.far)
    assert attack(fight).execute(rng=fight.rng) == AttackResult(Outcome.HIT, 10)
