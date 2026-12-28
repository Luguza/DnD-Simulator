"""What `target` is when a policy is asked about an observer's handler.

The fight and its arithmetic are `observer_fixtures.Fight`; the near one's policy
is asked. Sources: ROADMAP `w3w`; DESIGN.md § The APL.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

import pytest

from dndsim.actions.dodge import Dodge
from dndsim.apl.apl import Apl, Entry
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.engine.d20 import ability_check
from dndsim.engine.damage import resolve_damage
from dndsim.engine.forced_movement import teleport
from dndsim.engine.observers import observe
from dndsim.engine.saves import saving_throw
from dndsim.engine.turn import roll_initiative, take_turn
from dndsim.hooks.contexts import CastSpellContext, TurnContext
from dndsim.hooks.definitions import ON_OBSERVED_CAST, ON_TURN_START
from dndsim.rules.enums import Ability, DamageType
from observer_fixtures import HIT, HP, MISS, Act, Fight, listen, ready

GATE: Final = "test.gated"
WIS: Final = Ability.WISDOM


def gated(
    fight: Fight, event: str, act: Act, *, if_: str | None = None
) -> list[Creature | None]:
    """Who `target` was each time the near one's gate for `event` let it act."""
    apl = Apl([Entry(GATE, if_=if_)], actions=[GATE]).bind(fight.near, fight.world)
    fight.near.dispatcher.bind(gate=apl)
    targets: list[Creature | None] = []

    def answer(ctx: object) -> object:
        targets.append(apl.namespace.target.creature)
        return act(ctx)

    listen(fight.near, event, answer, gate=GATE, radius_ft=10)
    return targets


def nothing(ctx: object) -> None:
    pass


class Passive:
    """Ends every turn at once."""

    def choose(self, actor: object, offers: object) -> None:
        return None


@pytest.mark.parametrize(
    ("event", "faces", "foe_hp"),
    [
        ("on_observed_attack_declared", MISS, HP),
        ("on_observed_attack_rolled", MISS, HP),
        ("on_observed_miss", MISS, HP),
        ("on_observed_attack_resolved", MISS, HP),
        ("on_observed_hit", HIT, HP),
        ("on_observed_damage", HIT, HP),
        ("on_observed_drop", HIT, 5),
    ],
)
def test_the_target_of_an_observed_attack_is_its_attacker(
    event: str, faces: tuple[int, ...], foe_hp: int
) -> None:
    fight = Fight(*faces, foe_hp=foe_hp)
    targets = gated(fight, event, nothing)
    fight.swing()
    assert targets == [fight.hero]


def _acts(fight: Fight) -> None:
    ready(fight.foe)
    Dodge(fight.foe).execute(rng=fight.rng)


@pytest.mark.parametrize(
    ("event", "faces", "run"),
    [
        pytest.param(
            "on_observed_test",
            (10,),
            lambda f: ability_check(f.foe, WIS, skill="medicine", dc=10, rng=f.rng),
            id="check",
        ),
        pytest.param(
            "on_observed_test_resolved",
            (10,),
            lambda f: saving_throw(f.foe, ability=WIS, dc=10, rng=f.rng),
            id="save",
        ),
        pytest.param(
            "on_observed_test",
            (10, 1),
            lambda f: roll_initiative(f.foe, rng=f.rng),
            id="initiative",
        ),
        pytest.param(
            "on_observed_turn_start",
            (),
            lambda f: take_turn(f.world, f.foe, 1, policy=Passive(), rng=f.rng),
            id="turn start",
        ),
        pytest.param(
            "on_observed_turn_end",
            (),
            lambda f: take_turn(f.world, f.foe, 1, policy=Passive(), rng=f.rng),
            id="turn end",
        ),
        pytest.param("on_observed_action", (), _acts, id="action"),
        pytest.param(
            "on_enter_radius",
            (),
            lambda f: teleport(f.world, f.foe, Cell(9, 0)),
            id="entry",
        ),
    ],
)
def test_the_target_of_what_a_creature_does_is_that_creature(
    event: str, faces: tuple[int, ...], run: Callable[[Fight], object]
) -> None:
    fight = Fight(*faces)
    targets = gated(fight, event, nothing)
    run(fight)
    assert targets == [fight.foe]


def test_a_condition_reads_the_observed_creature() -> None:
    fight = Fight()
    targets = gated(fight, "on_observed_turn_start", nothing, if_="target.hp < 30")
    take_turn(fight.world, fight.foe, 1, policy=Passive(), rng=fight.rng)
    fight.far.hp = 29
    take_turn(fight.world, fight.far, 1, policy=Passive(), rng=fight.rng)
    assert targets == [fight.far]


def test_damage_nobody_deals_has_no_attacker_left_over_as_its_target() -> None:
    """After the hero's attack, the foe burns for a reason of its own."""
    fight = Fight(*HIT)
    targets = gated(fight, "on_observed_damage", nothing)
    fight.swing()
    resolve_damage(fight.foe, {DamageType.FIRE: 5}, rng=fight.rng)
    assert targets[0] is fight.hero
    assert targets[1] is not fight.hero


def test_a_target_is_the_event_at_hands_and_not_the_last_ones() -> None:
    fight = Fight(*MISS)
    targets = gated(fight, "on_observed_turn_start", nothing)
    fight.swing()
    fight.near.dispatch(
        ON_TURN_START, TurnContext(creature=fight.near, time=fight.world.clock.now)
    )
    take_turn(fight.world, fight.far, 1, policy=Passive(), rng=fight.rng)
    assert targets == [fight.far]


@dataclass(frozen=True, slots=True)
class Burst:
    name: str = "burst"
    level: int = 1


def test_the_target_of_an_observed_cast_is_its_caster() -> None:
    """The review of #134, by hand: nothing casts yet."""
    fight = Fight(*MISS)
    targets = gated(fight, "on_observed_cast", nothing)
    fight.swing()
    ctx = CastSpellContext(
        caster=fight.foe, spell=Burst(), slot_level=1, chosen=(fight.hero,)
    )
    observe(ON_OBSERVED_CAST, ctx, fight.foe)
    assert targets == [fight.foe]
