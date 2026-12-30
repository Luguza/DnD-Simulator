"""Grappler (XPHB 204): "Punch and Grab. When you hit a creature with an Unarmed Strike
as part of the Attack action on your turn, you can use both the Damage and the Grapple
option. You can use this benefit only once per turn. Attack Advantage. You have
Advantage on attack rolls against a creature Grappled by you. Fast Wrestler. You don't
have to spend extra movement to move a creature Grappled by you if the creature is your
size or smaller." The Grapple option (XPHB 377): "a Strength or Dexterity saving throw
(it chooses which) ... The DC for the saving throw and any escape attempts equals 8 plus
your Strength modifier and Proficiency Bonus. This grapple is possible only if the
target is no more than one size larger than you and if you have a hand free to grab
it."

The hero has Strength 16: an Unarmed Strike at +6 against AC 15, so an 8 misses and a 9
hits, for 1 + 3 = 4, and a DC of 8 + 3 + 3 = 14. The foe has 10 in each score, so a 13
fails and a 14 succeeds. It stands 5 feet away.
"""

from mastery_fixtures import FOES, HERO, at, fighter, give, seated

from dndsim.actions.move import Move
from dndsim.actions.unarmed import Grapple, UnarmedStrike, grips
from dndsim.core.geometry import Cell
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.engine.world import World
from dndsim.features.feats.grappler import Grappler
from dndsim.features.perturbation import Perturbation, Save
from dndsim.rules.enums import Ability, Condition, SaveOutcome, Size
from golden_harness import ScriptedRngFactory, Strike
from weapon_fixtures import DAGGER, LONGSWORD


def fight(
    scripted_rng: ScriptedRngFactory,
    *saves: int,
    held: tuple[Weapon, ...] = (),
    size: Size = Size.MEDIUM,
    dexterity: int = 10,
    declines: bool = False,
) -> tuple[World, Creature, Creature]:
    """The hero's turn begun, with three attacks in its Attack action; `saves` are
    the d20s of what follows an attack."""
    hero = fighter("Hero", *held, seat=HERO, strength=16)
    foe = fighter("Foe", cell=1, size=size, dexterity=dexterity)
    world = seated([hero], [foe], scripted_rng(saves))
    give(hero, world, Grappler, declines=declines)
    hero.economy.allow_attacks(3)
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe


def punch(
    world: World, hero: Creature, foe: Creature, rng: ScriptedRngFactory, *faces: int
) -> int:
    strike = UnarmedStrike(hero, foe, world=world)
    return strike.execute(rng=rng(faces)).damage_dealt


def test_a_punch_damages_and_grabs(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, foe = fight(scripted_rng, 13)
    # 1 + 3 = 4; the save's 13 is below 14, which is the escape DC too.
    assert punch(world, hero, foe, scripted_rng, 9) == 4
    assert foe.has_condition(Condition.GRAPPLED)
    (grip,) = grips(hero)
    assert (grip.target, grip.escape_dc) == (foe, 14)
    # Two d20s against it now, one of which hits, and no save: 4.
    assert punch(world, hero, foe, scripted_rng, 2, 9) == 4


def test_a_critical_hit_deals_no_more(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, foe = fight(scripted_rng, 14)
    # The strike has no die to double: 1 + 3 = 4.
    assert punch(world, hero, foe, scripted_rng, 20) == 4


def test_a_save_escapes_it_and_it_is_used_up_for_the_turn(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, foe = fight(scripted_rng, 14, 13)
    # 14 succeeds, and the next hit that turn, for 4, asks for no save.
    punch(world, hero, foe, scripted_rng, 9)
    assert not foe.has_condition(Condition.GRAPPLED)
    assert punch(world, hero, foe, scripted_rng, 9) == 4
    assert not foe.has_condition(Condition.GRAPPLED)
    at(world, 2, HERO)
    hero.economy.turn_started(hero.speed_ft)
    punch(world, hero, foe, scripted_rng, 9)
    assert foe.has_condition(Condition.GRAPPLED)


def test_the_target_saves_with_its_better_ability(
    scripted_rng: ScriptedRngFactory,
) -> None:
    # Dexterity 14: 12 + 2 = 14 succeeds.
    world, hero, foe = fight(scripted_rng, 12, dexterity=14)
    punch(world, hero, foe, scripted_rng, 9)
    assert not foe.has_condition(Condition.GRAPPLED)


def test_no_grab_where_the_option_or_the_benefit_does_not_reach(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    # Nobody rolls a save: a miss, declined, no hand free, two sizes larger.
    world, hero, foe = fight(scripted_rng)
    assert punch(world, hero, foe, scripted_rng, 8) == 0
    for world, hero, foe in (
        fight(scripted_rng, declines=True),
        fight(scripted_rng, held=(LONGSWORD, DAGGER)),
        fight(scripted_rng, size=Size.HUGE),
    ):
        # 1 + 3 = 4.
        assert punch(world, hero, foe, scripted_rng, 9) == 4
        assert not grips(hero)
    # With a weapon, outside the Attack action, and on another's turn.
    world, hero, foe = fight(scripted_rng, held=(DAGGER,))
    strike(hero, foe, [9, 2], attack_action=True)
    strike(hero, foe, [9], weapon=UNARMED_STRIKE)
    at(world, 1, FOES)
    strike(hero, foe, [9], weapon=UNARMED_STRIKE, attack_action=True)
    assert not grips(hero)


def test_advantage_against_whom_the_owner_grapples_alone(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    world, hero, foe = fight(scripted_rng, held=(LONGSWORD,))
    other = fighter("Other", cell=-1)
    world.seat(other, "foes")
    grapple = Grapple(hero, foe, world=world)
    assert grapple.execute(rng=scripted_rng([13])) is SaveOutcome.FAILURE
    # Two d20s, of which 9 hits: 5 + 3 = 8. One against the other: 2 misses.
    assert strike(hero, foe, [2, 9, 5]).damage_dealt == 8
    assert strike(hero, other, [2]).damage_dealt == 0


def test_dragging_costs_nothing_extra(scripted_rng: ScriptedRngFactory) -> None:
    # Four squares, 20 feet of the 30, for its own size. One size larger costs 5 feet
    # more a square, so three of them take all 30.
    for size, walked, left in ((Size.MEDIUM, 4, 10), (Size.LARGE, 3, 0)):
        world, hero, foe = fight(scripted_rng, 13, size=size)
        far = fighter("Far", cell=-5)
        world.seat(far, "foes")
        punch(world, hero, foe, scripted_rng, 9)
        Move(hero, far, world=world).execute(rng=scripted_rng([]))
        assert hero.position.x == -walked
        assert foe.position == Cell(hero.position.x + 1, hero.position.y)
        assert hero.economy.movement_ft == left


def test_the_profiles(scripted_rng: ScriptedRngFactory) -> None:
    _, hero, _ = fight(scripted_rng)
    feat = Grappler(hero)
    assert Grappler.BUFF_PROFILE is not None
    assert Grappler.BUFF_PROFILE.of(feat) == Perturbation(advantage=True)
    assert Grappler.DEBUFF_PROFILE is not None
    # 8 + 3 + 3 = 14, and a Speed of 0.
    assert Grappler.DEBUFF_PROFILE.of(feat) == Perturbation(
        speed=0,
        targets="target",
        duration=Duration.minutes(1),
        save=Save(Ability.STRENGTH, 14),
    )
