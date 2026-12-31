"""Commander's Strike (XPHB 94): "When you take the Attack action on your turn, you can
replace one of your attacks to direct one of your companions to strike. When you do so,
choose a willing creature who can see or hear you and expend one Superiority Die. That
creature can immediately use its Reaction to make one attack with a weapon or an Unarmed
Strike, adding the Superiority Die to the attack's damage roll on a hit."

The Battle Master is level 5 at 0, with two attacks and four d8s. The foe at 1 has AC 15
and 60 hit points. The ally at 2 is level 5 with Strength 14: a longsword at +5 for
1d8 + 2, so a 9 misses and a 10 hits. Its attack is on the world's dice.
"""

import pytest
from battle_master_fixtures import battle_master, dice, fight, one, take
from mastery_fixtures import LATER

from dndsim.actions.attack import Attack
from dndsim.conditions.blinded import Blinded
from dndsim.conditions.deafened import Deafened
from dndsim.conditions.incapacitated import Incapacitated
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.world import World
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    SUPERIORITY,
    CombatSuperiority,
)
from dndsim.features.classes.fighter.battle_master.commanders_strike import (
    CommandersStrike,
)
from dndsim.features.classes.fighter.battle_master.trip_attack import TripAttack
from dndsim.hooks.contexts import ActionContext, AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, ActionCost
from golden_harness import Strike
from interaction_fixtures import Policy
from weapon_fixtures import HANDAXE, LONGBOW, LONGSWORD


class NoReaction(HookSource):
    """Refuses its owner every Reaction."""

    __slots__ = ()

    ID = "test.no_reaction"

    @hook("on_action", phase=Phase.EARLY)
    def refuse(self, ctx: ActionContext) -> R:
        if ctx.cost is not ActionCost.REACTION:
            return R.SKIPPED
        ctx.veto("no Reaction")
        return R.APPLIED


class Pacified(HookSource):
    """Calls off its owner's attacks."""

    __slots__ = ()

    ID = "test.pacified"

    @hook("on_declare_attack", phase=Phase.EARLY)
    def pacify(self, ctx: AttackDeclaredContext) -> R:
        ctx.veto("pacified")
        return R.APPLIED


def commanding(
    *rolls: int, weapon: Weapon | None = LONGSWORD, cell: int = 2, level: int = 5
) -> tuple[World, Creature, Creature, Creature]:
    strong = {Ability.STRENGTH: 14}
    ally = one("Ally", cell=cell, seat=LATER, scores=strong, weapon=weapon)
    hero = battle_master(level=level)
    world, hero, foe = fight(CommandersStrike, rolls=rolls, hero=hero, allies=[ally])
    hero.economy.allow_attacks(2)
    return world, hero, ally, foe


def test_the_ally_attacks_with_the_die(strike: Strike) -> None:
    world, hero, ally, foe = commanding(10, 6, 5)
    assert take(world, hero, CommandersStrike)
    # 10 + 5 = 15 hits for 6 + 2 + 5 = 13.
    assert foe.hp == 47
    assert dice(hero) == 3
    assert not ally.economy.can_spend(ActionCost.REACTION)
    # On that attack only: 6 + 2 = 8.
    assert strike(ally, foe, [10, 6]).damage_dealt == 8


def test_it_replaces_one_of_two_attacks() -> None:
    world, hero, _, foe = commanding(10, 6, 5)
    assert take(world, hero, CommandersStrike)
    assert not hero.economy.can_spend(ActionCost.ACTION)
    assert hero.economy.attacks == 1
    # 60 - 13 = 47, and the other attack's 5 + 3 = 8.
    Attack(hero, foe, world=world).execute(rng=ScriptedRng([9, 5]))
    assert foe.hp == 39
    assert hero.economy.attacks == 0


def test_a_critical_hit_doubles_the_die() -> None:
    world, hero, _, foe = commanding(20, 1, 2, 5, 6)
    take(world, hero, CommandersStrike)
    # 1 + 2 + 2 = 5, and 5 + 6 = 11.
    assert foe.hp == 44


def test_a_d10_from_level_10() -> None:
    world, hero, _, foe = commanding(10, 6, 10, level=10)
    take(world, hero, CommandersStrike)
    # 6 + 2 + 10 = 18.
    assert foe.hp == 42


def test_a_miss_spends_the_die_and_the_reaction() -> None:
    world, hero, ally, foe = commanding(9)
    assert take(world, hero, CommandersStrike)
    assert (foe.hp, dice(hero)) == (60, 3)
    # Once a round for one ally: it has no Reaction left.
    assert not ally.economy.can_spend(ActionCost.REACTION)
    assert not take(world, hero, CommandersStrike)


def test_an_unarmed_strike_when_it_holds_nothing() -> None:
    world, hero, _, foe = commanding(10, 5, weapon=None)
    assert take(world, hero, CommandersStrike)
    # 1 + 2 + 5 = 8.
    assert foe.hp == 52


def test_a_weapon_may_be_thrown() -> None:
    world, hero, ally, foe = commanding(10, 6, 5, weapon=HANDAXE, cell=4)
    # Over 15 feet: 6 + 2 + 5 = 13, and the hand is empty.
    assert take(world, hero, CommandersStrike)
    assert foe.hp == 47
    assert ally.held == ()


@pytest.mark.parametrize(
    ("weapon", "cell"),
    # 10 feet from the foe; and with no arrows.
    [(LONGSWORD, 3), (LONGBOW, 3)],
)
def test_nothing_is_spent_when_the_ally_cannot_attack(
    weapon: Weapon, cell: int
) -> None:
    world, hero, ally, _ = commanding(weapon=weapon, cell=cell)
    assert not take(world, hero, CommandersStrike)
    assert dice(hero) == 4
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert ally.economy.can_spend(ActionCost.REACTION)


def test_the_die_and_the_reaction_are_kept_for_a_target_it_cannot_attack() -> None:
    world, hero, ally, _ = commanding()
    world.seat(one("Far", cell=9), "foes")
    assert take(world, hero, CommandersStrike, target="farthest of enemies")
    assert dice(hero) == 4
    assert ally.economy.can_spend(ActionCost.REACTION)
    # The attack it replaced is forgone.
    assert hero.economy.attacks == 1


def test_an_ally_that_cannot_attack_gives_way_to_one_that_can() -> None:
    world, hero, ally, foe = commanding(12, 5)
    ally.economy.spend(ActionCost.REACTION)
    second = one("Second", seat=LATER)
    second.position = Cell(1, 1)
    world.seat(second, "heroes")
    assert take(world, hero, CommandersStrike)
    # Its Unarmed Strike, at +3 with Strength 10: 15 hits for 1 + 0 + 5 = 6.
    assert foe.hp == 54
    assert not second.economy.can_spend(ActionCost.REACTION)


def test_an_ally_that_neither_sees_nor_hears() -> None:
    # Nothing is taken, so all four dice are left.
    world, hero, ally, _ = commanding()
    ally.effects.apply(Deafened(ally))
    ally.effects.apply(Blinded(ally))
    assert not take(world, hero, CommandersStrike)
    assert dice(hero) == 4


def test_an_incapacitated_ally() -> None:
    world, hero, ally, _ = commanding()
    ally.effects.apply(Incapacitated(ally))
    assert not take(world, hero, CommandersStrike)


def test_a_reaction_refused_costs_neither_it_nor_the_die() -> None:
    # No attack: 60 hit points and all four dice are left.
    world, hero, ally, foe = commanding()
    ally.attach(NoReaction(ally))
    assert take(world, hero, CommandersStrike)
    assert (foe.hp, dice(hero)) == (60, 4)
    assert ally.economy.can_spend(ActionCost.REACTION)


def test_an_attack_called_off_leaves_no_die_behind(strike: Strike) -> None:
    world, hero, ally, foe = commanding()
    pacified = Pacified(ally)
    ally.attach(pacified)
    assert take(world, hero, CommandersStrike)
    ally.detach(pacified)
    # 6 + 2 = 8.
    assert strike(ally, foe, [10, 6]).damage_dealt == 8


def test_the_ally_may_use_a_maneuver_of_its_own() -> None:
    world, hero, ally, foe = commanding(10, 6, 5, 7, 20)
    ally.dispatcher.bind(gate=Policy())
    for feature in (CombatSuperiority, TripAttack):
        ally.attach(feature(ally))
    assert take(world, hero, CommandersStrike)
    # The commander's die is no maneuver of the ally's: 6 + 2, 5 and 7 are 20.
    assert foe.hp == 40
    assert (dice(hero), dice(ally)) == (3, 3)


def test_not_without_a_die() -> None:
    world, hero, _, _ = commanding()
    hero.resources.spend(SUPERIORITY, 4)
    assert not take(world, hero, CommandersStrike)
