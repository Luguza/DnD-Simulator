"""An opportunity attack's options under its one gate id: the Damage option,
and the Unarmed Strike's Grapple and two Shoves made as one.

Every creature is level 1 (Proficiency Bonus +2), Strength 16 (+3), Dexterity
14 (+2), every other score 10, 20 hit points and no armour, so AC 10 + 2 = 12.
A Grapple's or Shove's DC is 8 + 3 + 2 = 13; the runner saves with Strength,
its better save at +3, so a natural 5 fails (8) and a natural 15 succeeds
(18). An Unarmed Strike swings at natural + 3 + 2 and deals 1 + 3 = 4; a
greatsword hit rolled 4 and 4 deals 4 + 4 + 3 = 11.

Sources: XPHB (2024) "Combat" -> Opportunity Attacks; "Unarmed Strike";
"Grappling"; ROADMAP `w3m` and debt 76 of § The W0 debt register;
`docs/decisions.md` § w3m.
"""

from types import MappingProxyType
from typing import Final

import pytest

from dndsim.actions.move import Move
from dndsim.actions.opportunity_attack import (
    OPTIONS,
    OpportunityAttack,
    OpportunityAttacks,
)
from dndsim.apl.apl import COMMAND_IDS, OPPORTUNITY_OPTIONS, Apl
from dndsim.apl.expr import AplLoadError
from dndsim.conditions.grappled import Grappled
from dndsim.conditions.prone import Prone
from dndsim.core.geometry import Cell
from dndsim.core.log import EventLog
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import StatBlock, Weapon
from dndsim.engine.attack import ATTACK
from dndsim.engine.world import World
from dndsim.rules.enums import Ability, Outcome
from weapon_fixtures import GREATSWORD

SCORES: Final = MappingProxyType(
    {
        **dict.fromkeys(Ability, 10),
        Ability.STRENGTH: 16,
        Ability.DEXTERITY: 14,
    }
)
HP: Final = 20
FAILS: Final = 5
SAVES: Final = 15
HIT: Final = 15

GRAPPLE: Final = "- {action: opportunity_attack, with: {option: grapple}}"


def creature(name: str, cell: Cell, weapon: Weapon | None) -> Creature:
    return Creature(
        name=name,
        stats=StatBlock(abilities=SCORES, max_hp=HP),
        position=cell,
        weapon=weapon,
    )


def chase(
    apl: str, rolls: list[int], *, weapon: Weapon | None = None
) -> tuple[World, Creature, Creature, Creature, ScriptedRng]:
    """A runner at (1, 0) walking to its enemy at (8, 0), past a guard at
    (0, 0) armed with `weapon` and answering `apl`, whose five feet the
    first step leaves."""
    rng = ScriptedRng(rolls)
    world = World(log=EventLog())
    guard = creature("guard", Cell(0, 0), weapon)
    runner = creature("runner", Cell(1, 0), GREATSWORD)
    quarry = creature("quarry", Cell(8, 0), GREATSWORD)
    world.seat(guard, "monsters")
    world.seat(runner, "heroes")
    world.seat(quarry, "monsters")
    runner.economy.turn_started(runner.speed_ft)
    policy = Apl.from_yaml(apl).bind(guard, world)
    guard.dispatcher.bind(gate=policy)
    guard.attach(
        OpportunityAttacks(
            guard, world=world, rng=rng, trigger=policy.namespace.trigger, policy=policy
        )
    )
    return world, guard, runner, quarry, rng


def attacks(world: World) -> list[tuple[object, ...]]:
    assert world.log is not None
    return [record for record in world.log if record[0] == ATTACK]


def holds(creature: Creature, kind: type) -> bool:
    return any(isinstance(effect, kind) for effect in creature.effects)


def test_a_grapple_made_as_an_opportunity_attack_stops_the_walk() -> None:
    """A failed save grapples the runner where it stands: Speed 0 ends the
    walk before its first step, and the guard's Reaction is spent."""
    world, guard, runner, quarry, rng = chase(GRAPPLE, [FAILS])

    Move(runner, quarry, world=world).execute(rng=rng)

    assert holds(runner, Grappled)
    assert runner.position == Cell(1, 0)
    assert guard.economy.reactions == 0
    assert attacks(world) == []
    assert rng.exhausted


def test_a_saved_grapple_spends_the_reaction_and_the_walk_goes_on() -> None:
    world, guard, runner, quarry, rng = chase(GRAPPLE, [SAVES])

    Move(runner, quarry, world=world).execute(rng=rng)

    assert not holds(runner, Grappled)
    assert runner.position != Cell(1, 0)
    assert guard.economy.reactions == 0
    assert rng.exhausted


def test_a_shove_to_prone_ends_the_route_it_was_planned_for() -> None:
    """The route was costed walking; a Prone mover crawls, so the walk stops
    rather than finishing the old route at the old price."""
    world, guard, runner, quarry, rng = chase(
        "- {action: opportunity_attack, with: {option: shove_prone}}", [FAILS]
    )

    Move(runner, quarry, world=world).execute(rng=rng)

    assert holds(runner, Prone)
    assert runner.position == Cell(1, 0)
    assert runner.economy.movement_ft == 30
    assert guard.economy.reactions == 0


def test_a_push_ends_the_walk_where_it_leaves_the_mover() -> None:
    """The push is 5 feet directly away from the guard, east to (2, 0); the
    walk does not carry on from the square it was pushed off."""
    world, guard, runner, quarry, rng = chase(
        "- {action: opportunity_attack, with: {option: shove_push}}", [FAILS]
    )

    Move(runner, quarry, world=world).execute(rng=rng)

    assert runner.position == Cell(2, 0)
    assert runner.economy.movement_ft == 30
    assert guard.economy.reactions == 0


def test_an_option_that_is_not_legal_falls_through_to_the_next_entry() -> None:
    """A greatsword fills both hands, so the Grapple is not offered and the
    Damage option below it is taken."""
    world, guard, runner, quarry, rng = chase(
        GRAPPLE + "\n- {action: opportunity_attack}", [HIT, 4, 4], weapon=GREATSWORD
    )

    Move(runner, quarry, world=world).execute(rng=rng)

    assert attacks(world) == [
        (ATTACK, "guard", "runner", "Greatsword", Outcome.HIT, 11)
    ]
    assert not holds(runner, Grappled)
    assert rng.exhausted


def test_an_option_no_entry_names_is_off_the_damage_option_included() -> None:
    """Only the Grapple is named, and it is not legal: nothing is taken and
    the Reaction is kept."""
    world, guard, runner, quarry, _ = chase(GRAPPLE, [], weapon=GREATSWORD)

    Move(runner, quarry, world=world).execute(rng=ScriptedRng([]))

    assert attacks(world) == []
    assert guard.economy.reactions == 1


def test_the_first_entry_whose_if_passes_is_the_option_taken() -> None:
    """The runner is at full hit points, so the Shove's `if:` fails and the
    bare entry, the Damage option, strikes unarmed: 15 + 5 hits, for 4."""
    world, guard, runner, quarry, rng = chase(
        "- action: opportunity_attack\n"
        "  with: {option: shove_prone}\n"
        '  if: "target.hp_pct < 0.5"\n'
        "- {action: opportunity_attack}",
        [HIT],
    )

    Move(runner, quarry, world=world).execute(rng=rng)

    assert attacks(world) == [
        (ATTACK, "guard", "runner", "Unarmed Strike", Outcome.HIT, 4)
    ]
    assert runner.hp == HP - 4
    assert not holds(runner, Prone)


def test_the_option_vocabulary_is_closed_and_suggests() -> None:
    with pytest.raises(AplLoadError, match="did you mean 'grapple'"):
        Apl.from_yaml("- {action: opportunity_attack, with: {option: grapel}}")


def test_only_the_opportunity_attack_takes_an_option() -> None:
    with pytest.raises(AplLoadError, match="names an option"):
        Apl.from_yaml("- {action: attack, with: {option: grapple}}")


def test_each_option_is_its_own_offer_under_the_one_gate() -> None:
    """The seam `best_scored` offers over: one Command per option, each with
    the one id and gate `opportunity_attack`, named by its own option."""
    assert {option.OPTION for option in OPTIONS} == set(OPPORTUNITY_OPTIONS)
    assert OPPORTUNITY_OPTIONS == ("damage", "grapple", "shove_prone", "shove_push")
    assert {option.ID for option in OPTIONS} == {OpportunityAttack.ID}
    assert OpportunityAttack.ID in COMMAND_IDS
    apl = Apl.from_yaml(
        GRAPPLE
        + "\n- {action: opportunity_attack, with: {option: shove_push}}"
        + "\n- {action: dodge}"
    )
    assert apl.named(OpportunityAttack.ID) == {"grapple", "shove_push"}
    assert apl.named(OpportunityAttack.ID + "x") == frozenset()
    assert Apl.from_yaml(apl.to_yaml()) == apl


def test_the_bare_entry_and_the_named_damage_option_are_one_option() -> None:
    bare = Apl.from_yaml("- {action: opportunity_attack}")
    named = Apl.from_yaml("- {action: opportunity_attack, with: {option: damage}}")
    assert bare.named(OpportunityAttack.ID) == named.named(OpportunityAttack.ID)
    assert bare.named(OpportunityAttack.ID) == {"damage"}
