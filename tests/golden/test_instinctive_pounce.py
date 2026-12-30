"""Instinctive Pounce (XPHB 53): "As part of the Bonus Action you take to enter your
Rage, you can move up to half your Speed."

The Barbarian has a Speed of 30 feet, half of which is 15, and an enemy 25 feet away.
"""

from mastery_fixtures import FOES, HERO, seated

from dndsim.apl.apl import Apl, Entry
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.active_rage import active_rage
from dndsim.features.classes.barbarian.instinctive_pounce import InstinctivePounce
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.rogue.aiming import Planted
from dndsim.hooks.contexts import LeaveReachContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import ActionCost
from interaction_fixtures import TABLES, creature

CLOSER = "toward farthest of enemies until in_reach"
"""To the enemy 25 feet away, whoever stands nearer."""


class Watch(HookSource):
    """Counts the offers of an Opportunity Attack its owner gets."""

    ID = "test.watch"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.offers = 0

    @hook("on_leave_reach")
    def offered(self, ctx: LeaveReachContext) -> R:
        self.offers += 1
        return R.SKIPPED


def field() -> tuple[World, Creature, Creature]:
    """The Barbarian's turn."""
    hero = creature("Barbarian", strength=16, ac=None, level=7)
    enemy = creature("Enemy", cell=5)
    hero.initiative, enemy.initiative = HERO, FOES
    world = seated([hero], [enemy], ScriptedRng([]))
    hero.attach(Rage(hero, tables=TABLES))
    hero.attach(InstinctivePounce(hero))
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, enemy


def rages(world: World, hero: Creature, where: str | None = CLOSER) -> None:
    """Takes the Bonus Action, the policy walking `where`."""
    with_ = () if where is None else (("pounce", where),)
    apl = Apl(
        [Entry(Rage.ID, with_=with_)],
        actions=[Rage.ID],
        params={Rage.ID: InstinctivePounce.PARAMS},
    )
    command = apl.bind(hero, world).choose(hero, offers(world, hero))
    assert command is not None
    assert command.ID == Rage.ID
    command.execute(rng=ScriptedRng([]))


def test_entering_a_rage_walks_half_the_speed() -> None:
    world, hero, enemy = field()
    rages(world, hero)
    # 25 - 15 = 10 feet away, and the turn's own 30 feet are left.
    assert hero.distance_to(enemy) == 10
    assert hero.economy.movement_ft == 30
    assert active_rage(hero) is not None
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)


def test_the_walk_provokes() -> None:
    world, hero, _ = field()
    beside = creature("Beside", cell=-1)
    beside.initiative = FOES
    world.seat(beside, "foes")
    watch = Watch(beside)
    beside.attach(watch)
    rages(world, hero)
    # Out of its reach once.
    assert watch.offers == 1


def test_it_can_stay() -> None:
    # `hold`, written or by default: 25 feet away still.
    for where in ("hold", None):
        world, hero, enemy = field()
        rages(world, hero, where)
        assert hero.distance_to(enemy) == 25
        assert active_rage(hero) is not None


def test_extending_a_rage_does_not_walk() -> None:
    world, hero, enemy = field()
    rages(world, hero, "hold")
    hero.economy.grant(ActionCost.BONUS_ACTION)
    # The Rage is not entered but extended: 25 feet away still.
    rages(world, hero)
    assert hero.distance_to(enemy) == 25


def test_at_speed_0_it_walks_nowhere() -> None:
    world, hero, enemy = field()
    hero.effects.apply(Planted(hero, duration=Duration.until_end_of_current_turn()))
    # Half of 0 feet.
    rages(world, hero)
    assert hero.distance_to(enemy) == 25
