"""Zealous Presence (XPHB 57): "As a Bonus Action, you unleash a battle cry infused with
divine energy. Up to ten other creatures of your choice within 60 feet of you gain
Advantage on attack rolls and saving throws until the start of your next turn. Once
you use this feature, you can't use it again until you finish a Long Rest unless you
expend a use of your Rage (no action required) to restore your use of it."

The Barbarian is level 10, with 4 Rages (XPHB 51). Its ally has Strength 16 and a
longsword: +6 against the foe's AC 15, so an 8 misses and a 9 hits, for 1d8 + 3. Two
d20s in a script are a roll with Advantage, the higher counting.
"""

import pytest
from mastery_fixtures import FOES, HERO, LATER, at

from dndsim.apl.apl import Apl, Entry
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.engine.dying import death_save
from dndsim.engine.saves import saving_throw
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.barbarian.zealot.battle_cry import RestoreBattleCry
from dndsim.features.classes.barbarian.zealot.zealous_presence import ZealousPresence
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import ConcentrationCheckContext
from dndsim.hooks.definitions import ON_CONCENTRATION_CHECK
from dndsim.rules.enums import Ability, ActionCost, Outcome, RecoveryTrigger
from golden_harness import ScriptedRngFactory, Strike
from interaction_fixtures import TABLES, creature
from weapon_fixtures import GREATSWORD, LONGSWORD

CRY, RESTORE = ZealousPresence.ID, RestoreBattleCry.ID


def fight() -> tuple[World, Creature, Creature, Creature]:
    """The Barbarian on its turn, its ally, and the foe between them."""
    hero = creature("Hero", strength=16, level=10, ac=None, weapon=GREATSWORD)
    ally = creature(
        "Ally", cell=2, strength=16, weapon=LONGSWORD, player_character=True
    )
    foe = creature("Foe", cell=1, strength=16, weapon=LONGSWORD)
    hero.initiative, ally.initiative, foe.initiative = HERO, LATER, FOES
    world = World()
    world.seat(hero, "heroes")
    world.seat(ally, "heroes")
    world.seat(foe, "foes")
    at(world, 1, HERO)
    for feature in (Rage, ZealousPresence):
        hero.attach(feature(hero, tables=TABLES))
    return world, hero, ally, foe


def take(
    world: World, hero: Creature, action: str = CRY, creatures: str = "allies"
) -> bool:
    """On a new turn's budget, have the policy take `action`; whether it could."""
    hero.economy.turn_started(hero.speed_ft)
    policy = Apl(
        [Entry(action, with_=(("creatures", creatures),), move="hold")],
        actions=[CRY, RESTORE],
        params=dict.fromkeys((CRY, RESTORE), ZealousPresence.PARAMS),
    ).bind(hero, world)
    command = policy.choose(hero, offers(world, hero))
    if command is None:
        return False
    command.execute(rng=ScriptedRng([]))
    return True


def test_an_ally_attacks_with_advantage(strike: Strike) -> None:
    world, hero, ally, foe = fight()
    assert strike(ally, foe, [8]).outcome is Outcome.MISS
    assert take(world, hero)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    # The 9 of 2 and 9: 9 + 6 = 15 hits, for 5 + 3 = 8; and every attack.
    assert strike(ally, foe, [2, 9, 5]).damage_dealt == 8
    # The 20 of 20 and 2: 4 + 5 + 3 = 12.
    assert strike(ally, foe, [20, 2, 4, 5]).damage_dealt == 12


def test_neither_the_barbarian_nor_a_foe_has_it(strike: Strike) -> None:
    world, hero, ally, foe = fight()
    take(world, hero)
    # One d20 each: 7 + 3 + 4 = 14, and 8 + 6 = 14.
    assert strike(hero, foe, [7]).outcome is Outcome.MISS
    assert strike(foe, ally, [8]).outcome is Outcome.MISS


def test_every_saving_throw_has_advantage(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, ally, _ = fight()
    take(world, hero)
    # The higher of 4 and 13, with Wisdom 10.
    rng = scripted_rng([4, 13])
    assert saving_throw(ally, ability=Ability.WISDOM, dc=10, rng=rng).total == 13
    # Constitution saves for Concentration, which nothing rolls yet.
    check = ConcentrationCheckContext(creature=ally, dc=10, damage_taken=5)
    ally.dispatch(ON_CONCENTRATION_CHECK, check)
    assert check.had_advantage
    # A death saving throw: the 12 of 3 and 12 is a success, and the 3 none.
    ally.hp = 0
    result = death_save(ally, rng=scripted_rng([3, 12]))
    assert (result.successes, result.failures) == (1, 0)


def test_it_ends_as_the_barbarian_s_next_turn_starts(strike: Strike) -> None:
    world, hero, ally, foe = fight()
    take(world, hero)
    at(world, 1, LATER)
    assert strike(ally, foe, [2, 8]).outcome is Outcome.MISS
    at(world, 2, HERO)
    # One d20: 8 + 6 = 14.
    assert strike(ally, foe, [8]).outcome is Outcome.MISS


@pytest.mark.parametrize(("cell", "faces"), [(12, [2, 9, 5]), (13, [9, 5])])
def test_within_60_feet(strike: Strike, cell: int, faces: list[int]) -> None:
    world, hero, ally, foe = fight()
    ally.position, foe.position = Cell(cell, 0), Cell(cell, 1)
    take(world, hero)
    # 12 squares are 60 feet, and 13 are 65: two d20s, and one. 9 + 6 = 15 hits.
    assert strike(ally, foe, faces).damage_dealt == 8


def test_ten_creatures_and_the_policy_says_which(strike: Strike) -> None:
    world, hero, ally, foe = fight()
    others = [creature(f"Ally {n}", cell=n, strength=16) for n in range(3, 13)]
    for one in others:
        world.seat(one, "heroes")
    take(world, hero)
    # Eleven allies within 60 feet: the first and nine of the other ten.
    assert len(ally.effects) == 1
    assert [len(one.effects) for one in others] == [1] * 9 + [0]

    world, hero, ally, foe = fight()
    take(world, hero, creatures="enemies")
    # The foe, for once, and not the ally: 2 and 9, then an 8.
    assert strike(foe, ally, [2, 9, 5]).damage_dealt == 8
    assert strike(ally, foe, [8]).outcome is Outcome.MISS


def test_one_use_and_a_rage_restores_it() -> None:
    world, hero, _, _ = fight()
    # Nothing to restore yet.
    assert not take(world, hero, RESTORE)
    assert take(world, hero)
    assert not take(world, hero)
    assert take(world, hero, RESTORE)
    # No action, and one Rage of the 4.
    assert hero.economy.actions == 1
    assert hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert hero.resources[Rage.ID].current == 3
    assert not take(world, hero, RESTORE)
    assert take(world, hero)
    hero.resources.spend(Rage.ID, 3)
    assert not take(world, hero, RESTORE)
    # A Short Rest gives back a Rage and not the battle cry; a Long Rest gives both.
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert not take(world, hero)
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert take(world, hero)


def test_the_profile() -> None:
    _, hero, _, _ = fight()
    # At most ten allies within 60 feet, until the Barbarian's next turn.
    held = next(s for s in hero.dispatcher.sources() if isinstance(s, ZealousPresence))
    assert ZealousPresence.BUFF_PROFILE.of(held) == Perturbation(
        advantage=True,
        targets="allies.within(60)",
        max_targets=10,
        duration=Duration.until_start_of_next_turn_of(HERO),
    )
