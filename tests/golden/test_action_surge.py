"""Action Surge (XPHB 91): "On your turn, you can take one additional action, except the
Magic action. Once you use this feature, you can't do so again until you finish a Short
or Long Rest. Starting at level 17, you can use it twice before a rest but only once on
a turn."

The Fighter has Strength 16 and is level 5 unless told otherwise: a greatsword at +6
for 2d6 + 3 against AC 15 and 60 hit points, twice in an Attack action with Extra
Attack (XPHB 92).
"""

import pytest
from gate_fixtures import arm, hero_of, takes
from mastery_fixtures import FOES, HERO, at, seated

from dndsim.apl.apl import Apl, Entry
from dndsim.core.timeline import Duration, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.fighter.action_surge import ActionSurge
from dndsim.features.classes.fighter.extra_attack import ExtraAttack
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost, ActionKind, RecoveryTrigger
from interaction_fixtures import dummy
from weapon_fixtures import GREATSWORD

SURGE = ActionSurge.ID
ACTION = ActionCost.ACTION


def fight(level: int = 5) -> tuple[World, Creature, Creature, Apl]:
    """The Fighter's turn; its policy surges, and then attacks."""
    hero, foe = hero_of(level, strength=16, weapon=GREATSWORD), dummy()
    foe.initiative = FOES
    world = seated([hero], [foe])
    entries = [Entry(SURGE), Entry("attack", target="first of enemies", move="hold")]
    policy = arm(hero, world, entries, ExtraAttack, ActionSurge)
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe, policy


def test_one_more_attack_action_with_all_its_attacks() -> None:
    world, hero, foe, policy = fight()
    assert takes(world, hero, policy) == SURGE
    # Two Attack actions of two attacks, each 9 + 6 = 15 for 1 + 1 + 3 = 5.
    for _ in range(4):
        assert takes(world, hero, policy, 9, 1, 1) == "attack"
    assert foe.hp == 40
    assert takes(world, hero, policy) is None
    # It cost no Bonus Action.
    assert hero.economy.can_spend(ActionCost.BONUS_ACTION)


def test_the_additional_action_is_not_the_magic_action() -> None:
    world, hero, _, policy = fight()
    takes(world, hero, policy)
    economy = hero.economy
    # Two Actions, of which the turn's own may be the Magic action.
    assert economy.can_spend(ACTION, ActionKind.MAGIC)
    economy.spend(ACTION, ActionKind.MAGIC)
    assert not economy.can_spend(ACTION, ActionKind.MAGIC)
    assert economy.can_spend(ACTION, ActionKind.ATTACK)
    assert economy.can_spend(ACTION, ActionKind.DASH)


def test_once_until_a_rest() -> None:
    world, hero, _, policy = fight()
    takes(world, hero, policy)
    assert hero.resources[SURGE].current == 0
    for rest in (RecoveryTrigger.SHORT_REST, RecoveryTrigger.LONG_REST):
        hero.resources.recover(rest)
        # The one use.
        assert hero.resources[SURGE].current == 1
        hero.resources.spend(SURGE)
    # None is left for the next turn.
    at(world, 1, HERO, TurnPhase.END)
    at(world, 2, HERO)
    hero.economy.turn_started(hero.speed_ft)
    assert takes(world, hero, policy, 9, 1, 1) == "attack"


def test_twice_from_level_17_and_once_on_a_turn() -> None:
    world, hero, _, policy = fight(17)
    # Proficiency +6: 6 + 9 = 15 hits.
    assert takes(world, hero, policy) == SURGE
    assert hero.resources[SURGE].current == 1
    assert takes(world, hero, policy, 6, 1, 1) == "attack"
    at(world, 1, HERO, TurnPhase.END)
    at(world, 2, HERO)
    hero.economy.turn_started(hero.speed_ft)
    assert takes(world, hero, policy) == SURGE
    assert hero.resources[SURGE].current == 0


def test_not_on_another_s_turn() -> None:
    world, hero, _, _ = fight()
    [surge] = hero_surges(world, hero)
    assert surge
    at(world, 1, FOES)
    # "On your turn".
    assert hero_surges(world, hero) == [False]


def hero_surges(world: World, hero: Creature) -> list[bool]:
    """Whether each Command Action Surge offers is legal now."""
    return [
        command.is_legal()
        for source in hero.dispatcher.sources()
        if isinstance(source, ActionSurge)
        for command in source.commands(world)
    ]


@pytest.mark.parametrize(("extra", "attacks"), [(True, 2), (False, 1)])
def test_the_profile_is_one_attack_action_more(extra: bool, attacks: int) -> None:
    # As many attacks as the Attack action is, this turn.
    hero = hero_of(5)
    if extra:
        hero.attach(ExtraAttack(hero))
    assert ActionSurge.BUFF_PROFILE is not None
    assert ActionSurge.BUFF_PROFILE.of(ActionSurge(hero)) == Perturbation(
        extra_attacks=attacks, duration=Duration.until_end_of_current_turn()
    )
