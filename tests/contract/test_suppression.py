"""An effect held and doing nothing: an immunity to a condition already had,
and what needs its target to be seen (`docs/decisions.md` § w3v; debt #49 in
`ROADMAP.md`).

Creatures are level 5, 10 in every score but Strength 16, natural AC 15. A
check or an attack at Disadvantage throws two d20s, and `dice()` counts them.

Sources: XPHB Rules Glossary "Petrified", "Immunity", "Invisible", "Blinded",
"Blindsight"; "Equipment" -> Shield.
"""

from collections.abc import Sequence
from types import MappingProxyType
from typing import Any, ClassVar, Final

import pytest

from dndsim.actions.base import Action
from dndsim.actions.move import Move
from dndsim.conditions.blinded import Blinded
from dndsim.conditions.exhaustion import Exhaustion
from dndsim.conditions.frightened import Frightened
from dndsim.conditions.invisible import Invisible
from dndsim.conditions.petrified import Petrified
from dndsim.conditions.poisoned import Poisoned
from dndsim.conditions.prone import Prone
from dndsim.conditions.stunned import Stunned
from dndsim.conditions.unconscious import Unconscious
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration, InitiativeKey
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect, RepeatSave
from dndsim.creatures.stats import Armour, StatBlock
from dndsim.engine.d20 import ability_check
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.hooks.contexts import AbilityCheckContext
from dndsim.hooks.contexts import Effect as AnyEffect
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.definitions import ON_ABILITY_CHECK
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, SaveRepeat
from dndsim.rules.enums import Condition as Name
from interaction_fixtures import Hindered

SCORES: Final = MappingProxyType(
    {**dict.fromkeys(Ability, 10), Ability.STRENGTH: 16}  # +3
)


def creature(name: str = "hero", x: int = 0, *, initiative: int = 10) -> Creature:
    return Creature(
        name=name,
        stats=StatBlock(abilities=SCORES, max_hp=60, level=5),
        position=Cell(x, 0),
        armour=Armour.natural(15),
        initiative=InitiativeKey(
            initiative=initiative, dexterity=10, player_character=False, tiebreak=0.0
        ),
    )


def give(effect: Effect) -> None:
    assert isinstance(effect.owner, Creature)
    assert effect.owner.effects.apply(effect) is effect


def end(effect: Effect) -> None:
    assert isinstance(effect.owner, Creature)
    effect.owner.effects.remove(effect)


def dice(subject: Creature) -> int:
    """How many d20s a Strength check of `subject`'s throws."""
    rng = ScriptedRng([10, 10])
    ability_check(subject, Ability.STRENGTH, skill="Athletics", dc=10, rng=rng)
    return 2 - rng.remaining


class Idle:
    """A `Policy` that ends every turn at once."""

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        return None


class Calm(Effect):
    """Suppresses every other effect of the classes in `of`."""

    __slots__ = ("of",)

    ID = "test.calm"

    def __init__(self, owner: Creature, *of: type[Effect]) -> None:
        super().__init__(owner)
        self.of = of

    def suppresses(self, other: AnyEffect) -> bool:
        return isinstance(other, self.of)


class Hampered(Effect):
    """Disadvantage on checks, from a creature that sees its target."""

    __slots__ = ()

    ID = "test.hampered"
    REQUIRES_SIGHT: ClassVar[bool] = True

    @hook("on_ability_check")
    def hamper(self, ctx: AbilityCheckContext) -> R:
        ctx.impose_disadvantage(self.ID)
        return R.APPLIED


# --- Immunity to a condition --------------------------------------------------


def test_petrified_stops_poisoned_until_it_ends() -> None:
    hero = creature()
    poison, stone = Poisoned(hero), Petrified(hero)
    give(poison)
    assert dice(hero) == 2

    give(stone)
    assert dice(hero) == 1
    assert hero.conditions == {Name.PETRIFIED, Name.INCAPACITATED}
    assert not hero.has_condition(Name.POISONED)
    assert poison in list(hero.effects)

    end(stone)
    assert dice(hero) == 2
    assert hero.conditions == {Name.POISONED}
    assert hero.has_condition(Name.POISONED)


def test_petrified_still_refuses_a_poisoned_that_arrives_and_no_other() -> None:
    hero = creature()
    give(Petrified(hero))
    assert hero.effects.apply(Poisoned(hero)) is None
    give(Prone(hero))
    assert hero.has_condition(Name.PRONE)


def test_a_suppressed_effects_deadline_runs() -> None:
    """One round of poison under a longer Petrified: gone when it ends."""
    hero = creature()
    world = World()
    world.seat(hero, "heroes")
    take_turn(world, hero, 1, policy=Idle(), rng=ScriptedRng([]))
    stone = Petrified(hero)
    give(Poisoned(hero, duration=Duration.rounds(1)))
    give(stone)
    for number in (2, 3):
        take_turn(world, hero, number, policy=Idle(), rng=ScriptedRng([]))
    assert list(hero.effects) == [stone]


def test_a_suppressed_effects_repeat_save_is_rolled() -> None:
    hero = creature()
    world = World()
    world.seat(hero, "heroes")
    save = RepeatSave(Ability.CONSTITUTION, 15, SaveRepeat.TURN_END)
    stone = Petrified(hero)
    give(Poisoned(hero, repeat_save=save))
    give(stone)
    rng = ScriptedRng([20])
    take_turn(world, hero, 1, policy=Idle(), rng=rng)
    assert rng.exhausted
    assert list(hero.effects) == [stone]


# --- What a suppressed effect stops doing -------------------------------------


def test_a_suppressed_condition_neither_roots_nor_incapacitates() -> None:
    """Stunned Incapacitates and Petrified also sets Speed to 0."""
    hero = creature()
    calm = Calm(hero, Petrified, Stunned)
    give(Petrified(hero))
    give(Stunned(hero))
    assert (hero.speed_ft, hero.incapacitated) == (0, True)
    give(calm)
    assert (hero.speed_ft, hero.incapacitated) == (30, False)
    assert hero.conditions == frozenset()
    end(calm)
    assert (hero.speed_ft, hero.incapacitated) == (0, True)
    assert hero.conditions == {Name.PETRIFIED, Name.STUNNED, Name.INCAPACITATED}


def test_a_suppressed_exhaustion_takes_nothing_off_speed() -> None:
    """One level: 5 feet."""
    hero = creature()
    calm = Calm(hero, Exhaustion)
    give(Exhaustion(hero))
    assert hero.speed_ft == 25
    give(calm)
    assert hero.speed_ft == 30
    end(calm)
    assert hero.speed_ft == 25


def test_a_suppressed_prone_does_not_crawl() -> None:
    """Three squares to a goblin 20 feet off: 30 feet crawling, 15 not."""
    hero, goblin = creature(), creature("goblin", 4)
    world = World()
    world.seat(hero, "heroes")
    world.seat(goblin, "monsters")
    calm = Calm(hero, Prone)
    give(Prone(hero))

    def left() -> int:
        hero.position = Cell(0, 0)
        hero.economy.turn_started(30)
        Move(hero, goblin, world=world).execute(rng=ScriptedRng([]))
        return hero.economy.movement_ft

    assert left() == 0
    give(calm)
    assert left() == 15
    end(calm)
    assert left() == 0


def test_a_suppressed_fear_allows_an_approach() -> None:
    hero, dragon = creature(), creature("dragon", 4)
    world = World()
    world.seat(hero, "heroes")
    world.seat(dragon, "monsters")
    hero.economy.turn_started(30)
    calm = Calm(hero, Frightened)
    give(Frightened(hero, caster=dragon))
    assert not Move(hero, dragon, world=world).is_legal()
    give(calm)
    assert Move(hero, dragon, world=world).is_legal()
    end(calm)
    assert not Move(hero, dragon, world=world).is_legal()


def test_a_suppressed_unconscious_gives_the_shield_back() -> None:
    """15 and the Shield's 2."""
    hero = creature()
    hero.shield = True
    calm = Calm(hero, Unconscious)
    sleep = Unconscious(hero)
    assert hero.armour_class == 17
    give(sleep)
    assert hero.armour_class == 15
    give(calm)
    assert hero.armour_class == 17
    end(calm)
    assert hero.armour_class == 15
    end(sleep)
    assert hero.armour_class == 17


def test_the_dispatcher_leaves_out_the_suppressed_alone() -> None:
    hero = creature()
    poison, stone, other = Poisoned(hero), Petrified(hero), Hampered(hero)

    def sources() -> list[HookSource]:
        return [b.source for b in hero.dispatcher.handlers(ON_ABILITY_CHECK)]

    give(poison)
    assert hero.dispatcher.responsive(ON_ABILITY_CHECK)
    give(stone)
    assert sources() == []
    assert not hero.dispatcher.responsive(ON_ABILITY_CHECK)
    give(other)
    assert sources() == [other]
    assert hero.dispatcher.responsive(ON_ABILITY_CHECK)
    end(stone)
    assert sources() == [poison, other]


def test_a_source_that_is_no_effect_is_never_suppressed() -> None:
    hero = creature()
    trait = Hindered(hero)
    hero.attach(trait)
    give(Calm(hero, Effect))
    assert not hero.effects.suppressed(trait)


# --- Suppressors among themselves ---------------------------------------------


def test_a_suppressed_suppressor_suppresses_nothing() -> None:
    """Poisoned, under Petrified, under a Calm, under another."""
    hero = creature()
    give(Poisoned(hero))
    give(Petrified(hero))
    assert dice(hero) == 1
    calm = Calm(hero, Petrified)
    give(calm)
    assert dice(hero) == 2
    assert hero.conditions == {Name.POISONED}
    end(calm)
    assert dice(hero) == 1


def test_one_of_two_suppressors_is_enough() -> None:
    hero = creature()
    calm, stone = Calm(hero, Poisoned), Petrified(hero)
    give(Poisoned(hero))
    give(calm)
    give(stone)
    assert dice(hero) == 1
    end(stone)
    assert dice(hero) == 1
    end(calm)
    assert dice(hero) == 2


class Aura(Effect):
    """Suppresses Poisoned while its caster is within 10 feet."""

    __slots__ = ()

    ID = "test.aura"

    def suppresses(self, other: AnyEffect) -> bool:
        caster = self.caster
        return (
            Name.POISONED in other.CONDITIONS
            and caster is not None
            and caster.distance_to(self.owner) <= 10
        )


def test_an_aura_switches_as_creatures_move() -> None:
    """2 squares are 10 feet and 3 are 15."""
    hero, paladin = creature(), creature("paladin", 2)
    give(Poisoned(hero))
    give(Aura(hero, caster=paladin))
    assert dice(hero) == 1
    paladin.position = Cell(3, 0)
    assert dice(hero) == 2
    hero.position = Cell(1, 0)
    assert dice(hero) == 1


# --- Invisible, and what requires its target to be seen -----------------------


class Sees(Effect):
    """Sight of the Invisible to 10 feet."""

    __slots__ = ()

    ID = "test.sees"

    @property
    def sees_invisible_ft(self) -> int:
        return 10


class Echo(Effect):
    """Blindsight to 10 feet."""

    __slots__ = ()

    ID = "test.echo"

    @property
    def blindsight_ft(self) -> int:
        return 10


def test_invisible_stops_what_an_unseeing_caster_put_on_it() -> None:
    hero, mage = creature(), creature("mage", 1)
    unseen = Invisible(hero)
    give(Hampered(hero, caster=mage))
    assert dice(hero) == 2
    give(unseen)
    assert dice(hero) == 1
    end(unseen)
    assert dice(hero) == 2


@pytest.mark.parametrize("sense", [Sees, Echo])
def test_a_casters_sense_decides_for_as_long_as_it_has_it(
    sense: type[Effect],
) -> None:
    hero, mage = creature(), creature("mage", 2)
    give(Hampered(hero, caster=mage))
    give(Invisible(hero))
    assert dice(hero) == 1
    seeing = sense(mage)
    give(seeing)
    assert dice(hero) == 2
    mage.position = Cell(3, 0)
    assert dice(hero) == 1
    hero.position = Cell(1, 0)
    assert dice(hero) == 2
    end(seeing)
    assert dice(hero) == 1


def test_a_blinded_caster_sees_by_blindsight_and_not_by_see_invisible() -> None:
    hero, mage = creature(), creature("mage", 2)
    give(Hampered(hero, caster=mage))
    give(Invisible(hero))
    give(Sees(mage))
    give(Blinded(mage))
    assert dice(hero) == 1
    give(Echo(mage))
    assert dice(hero) == 2


def test_a_blinded_caster_changes_nothing_for_a_visible_target() -> None:
    """The rule is Invisible's own."""
    hero, mage = creature(), creature("mage", 1)
    give(Hampered(hero, caster=mage))
    give(Blinded(mage))
    assert dice(hero) == 2


def test_a_creature_sees_itself_and_nobody_is_no_unseeing_creator() -> None:
    for caster in (True, False):
        hero = creature()
        give(Hampered(hero, caster=hero if caster else None))
        give(Invisible(hero))
        assert dice(hero) == 2


def test_invisible_leaves_alone_what_needs_no_sight() -> None:
    hero, mage = creature(), creature("mage", 1)
    give(Poisoned(hero, caster=mage))
    give(Invisible(hero))
    assert dice(hero) == 2


def test_a_suppressed_invisible_hides_nobody() -> None:
    hero, mage = creature(), creature("mage", 1)
    calm = Calm(hero, Invisible)
    give(Hampered(hero, caster=mage))
    give(Invisible(hero))
    give(calm)
    assert mage.can_see(hero)
    assert dice(hero) == 2
    end(calm)
    assert not mage.can_see(hero)
    assert dice(hero) == 1


class BlindedBySight(Blinded):
    """Blinded by a creature that must see its target."""

    __slots__ = ()

    REQUIRES_SIGHT: ClassVar[bool] = True


def test_invisible_gives_sight_back_to_one_blinded_by_who_cannot_see_it() -> None:
    hero, mage = creature(), creature("mage", 1)
    give(BlindedBySight(hero, caster=mage))
    assert not hero.can_see(mage)
    give(Invisible(hero))
    assert hero.can_see(mage)
    assert not hero.has_condition(Name.BLINDED)


def test_two_that_blinded_each_other_unseen_get_one_answer_every_time() -> None:
    """Each one's sight turns on the other's: XPHB settles neither, so only
    that the question ends, and the same way whoever is asked first."""

    def answers(*, swapped: bool) -> tuple[int, ...]:
        hero, mage = creature(), creature("mage", 1)
        for one, other in ((hero, mage), (mage, hero)):
            one.sees_invisible_ft = 60
            give(BlindedBySight(one, caster=other))
        for one in (hero, mage):
            give(Invisible(one))
        pair = (mage, hero) if swapped else (hero, mage)
        asked = {
            one.name: (one.can_see(other), one.has_condition(Name.BLINDED), dice(one))
            for one, other in (pair, pair[::-1])
        }
        assert hero.can_see(mage) is asked["hero"][0]
        return (*asked["hero"], *asked["mage"])

    first = answers(swapped=False)
    assert first == answers(swapped=False) == answers(swapped=True)
