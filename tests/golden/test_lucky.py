"""Lucky (XPHB 201): "Luck Points. You have a number of Luck Points equal to your
Proficiency Bonus and can spend the points on the benefits below. You regain your
expended Luck Points when you finish a Long Rest. Advantage. When you roll a d20 for a
D20 Test, you can spend 1 Luck Point to give yourself Advantage on the roll.
Disadvantage. When a creature rolls a d20 for an attack roll against you, you can spend
1 Luck Point to impose Disadvantage on that roll."

The hero is level 5: three points. It and the foe have Strength 16, a longsword and AC
15: +6, so an 8 misses and a 9 hits, for 1d8 + 3. Two d20s in a script are a roll with
Advantage or Disadvantage.
"""

from gate_fixtures import arm, hero_of
from mastery_fixtures import fighter, seated

from dndsim.apl.apl import Entry
from dndsim.conditions.paralyzed import Paralyzed
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.engine.d20 import ability_check
from dndsim.engine.dying import death_save
from dndsim.engine.saves import saving_throw
from dndsim.engine.turn import roll_initiative
from dndsim.features.feats.lucky import Lucky
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import ConcentrationCheckContext
from dndsim.hooks.definitions import ON_CONCENTRATION_CHECK
from dndsim.rules.enums import Ability, Outcome, RecoveryTrigger
from golden_harness import ScriptedRngFactory, Strike
from interaction_fixtures import Hindered, Unseen
from weapon_fixtures import LONGSWORD


def fight(*spends: str, level: int = 5) -> tuple[Creature, Creature]:
    """The hero, whose policy spends points on these kinds of roll, and the foe."""
    hero = hero_of(level, strength=16, weapon=LONGSWORD)
    foe = fighter("Foe", LONGSWORD, strength=16, cell=1)
    entries = [Entry(f"feat.lucky.{kind}") for kind in spends]
    arm(hero, seated([hero], [foe]), entries, Lucky)
    return hero, foe


def points(hero: Creature) -> int:
    return hero.resources[Lucky.ID].current


def test_advantage_on_attack_rolls_while_the_points_last(strike: Strike) -> None:
    hero, foe = fight("attack")
    for _ in range(3):
        # The 9 of 8 and 9 hits, for 5 + 3 = 8.
        assert strike(hero, foe, [8, 9, 5]).damage_dealt == 8
    assert points(hero) == 0
    # One d20.
    assert strike(hero, foe, [8]).outcome is Outcome.MISS


def test_disadvantage_on_attack_rolls_against_the_owner(strike: Strike) -> None:
    hero, foe = fight("attacked")
    # The 8 of 20 and 8 misses; 3 - 1 points.
    assert strike(foe, hero, [20, 8]).outcome is Outcome.MISS
    assert points(hero) == 2
    # Its own attack is a roll of another kind: one d20, for 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8


def test_points_by_proficiency_bonus_and_back_after_a_long_rest(
    strike: Strike,
) -> None:
    hero, foe = fight("attack", level=9)
    # +4 at level 9.
    assert points(hero) == 4
    strike(hero, foe, [1, 2])
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    # 4 - 1.
    assert points(hero) == 3
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    # All four.
    assert points(hero) == 4


def test_a_point_cancels_disadvantage(strike: Strike) -> None:
    hero, foe = fight("attack")
    hero.attach(Hindered(hero))
    # One d20, for 5 + 3 = 8, and 3 - 1 points.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert points(hero) == 2


def test_none_is_spent_where_there_is_an_edge_already(strike: Strike) -> None:
    hero, foe = fight("attack", "attacked")
    hero.attach(Unseen(hero))
    foe.attach(Hindered(foe))
    # The 9 of 8 and 9 hits, for 5 + 3 = 8, and the 8 misses.
    assert strike(hero, foe, [8, 9, 5]).damage_dealt == 8
    assert strike(foe, hero, [8, 9]).outcome is Outcome.MISS
    hero.attach(Hindered(hero))
    # Cancelled, which one more source does not change: one d20.
    assert strike(hero, foe, [8]).outcome is Outcome.MISS
    # All three.
    assert points(hero) == 3


def test_a_saving_throw(scripted_rng: ScriptedRngFactory) -> None:
    hero, _ = fight("save")
    rng = scripted_rng([4, 13])
    # The higher of 4 and 13, + 0; 3 - 1 points.
    assert saving_throw(hero, ability=Ability.WISDOM, dc=10, rng=rng).total == 13
    assert points(hero) == 2


def test_none_on_a_save_it_fails_whatever_is_rolled(
    scripted_rng: ScriptedRngFactory,
) -> None:
    hero, _ = fight("save")
    hero.effects.apply(Paralyzed(hero, duration=Duration.minutes(1)))
    saving_throw(hero, ability=Ability.DEXTERITY, dc=10, rng=scripted_rng([4]))
    # All three; and one on a Wisdom save, which it can make.
    assert points(hero) == 3
    saving_throw(hero, ability=Ability.WISDOM, dc=10, rng=scripted_rng([4, 13]))
    assert points(hero) == 2


def test_an_ability_check(scripted_rng: ScriptedRngFactory) -> None:
    hero, _ = fight("check")
    rng = scripted_rng([4, 13])
    check = ability_check(hero, Ability.WISDOM, skill="insight", dc=10, rng=rng)
    # The higher of 4 and 13, + 0; 3 - 1 points.
    assert (check.total, points(hero)) == (13, 2)


def test_an_initiative_roll(scripted_rng: ScriptedRngFactory) -> None:
    hero, _ = fight("initiative")
    # The higher of 4 and 13, + 0, and the tiebreak; 3 - 1 points.
    assert roll_initiative(hero, rng=scripted_rng([4, 13, 1])).initiative == 13
    assert points(hero) == 2


def test_a_death_saving_throw(scripted_rng: ScriptedRngFactory) -> None:
    hero, _ = fight("death_save")
    hero.hp = 0
    # The 12 of 3 and 12 is a success, and the 3 no failure.
    result = death_save(hero, rng=scripted_rng([3, 12]))
    assert (result.successes, result.failures) == (1, 0)
    # 3 - 1.
    assert points(hero) == 2


def test_a_concentration_check() -> None:
    hero, _ = fight("concentration")
    # Nothing rolls one yet.
    check = ConcentrationCheckContext(creature=hero, dc=10, damage_taken=5)
    hero.dispatch(ON_CONCENTRATION_CHECK, check)
    assert check.had_advantage
    # 3 - 1.
    assert points(hero) == 2


def test_none_without_the_policy_s_word(strike: Strike) -> None:
    hero, foe = fight()
    # One d20 each.
    assert strike(hero, foe, [8]).outcome is Outcome.MISS
    assert strike(foe, hero, [8]).outcome is Outcome.MISS
    # All three.
    assert points(hero) == 3


def test_the_profile() -> None:
    assert Perturbation(advantage=True, their_disadvantage=True) == Lucky.BUFF_PROFILE
