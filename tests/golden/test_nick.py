"""Nick (XPHB 214): "When you make the extra attack of the Light property, you can
make it as part of the Attack action instead of as a Bonus Action. You can make this
extra attack only once per turn." The extra attack is the Nick weapon's.

The hero has Dexterity 16: a shortsword (Vex) and a dagger (Nick) at +6 against
AC 15, for 1d6 + 3, and for 1d4 without the modifier in the extra attack.
"""

from mastery_fixtures import HERO, fighter, seated

from dndsim.actions.attack import Attack
from dndsim.conditions.charmed import Charmed
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.attack import PREVENTED
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.mastery.nick import Nick, NickAttack
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import ActionCost
from golden_harness import ScriptedRngFactory
from weapon_fixtures import DAGGER, SHORTSWORD


class Seen(HookSource):
    """Records whether each of its owner's attacks is part of the Attack action
    and the Light property's."""

    ID = "test.seen"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.attacks: list[tuple[bool, bool]] = []

    @hook("on_declare_attack")
    def declared(self, ctx: AttackDeclaredContext) -> R:
        self.attacks.append((ctx.attack_action, ctx.light))
        return R.SKIPPED


def fight(
    dexterity: int = 16, strength: int = 10, *, masters: bool = True
) -> tuple[World, Creature, Creature, Creature]:
    """The hero with a foe on either side, its turn begun."""
    hero = fighter(
        "Hero",
        SHORTSWORD,
        DAGGER,
        seat=HERO,
        dexterity=dexterity,
        strength=strength,
        masters=masters,
    )
    one, two = fighter("One", cell=1), fighter("Two", cell=-1)
    world = seated([hero], [one, two])
    hero.attach(Nick(hero))
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, one, two


def nicks(world: World, hero: Creature) -> list[NickAttack]:
    return [one for one in offers(world, hero) if isinstance(one, NickAttack)]


def attack(
    world: World, hero: Creature, foe: Creature, weapon: Weapon = SHORTSWORD
) -> Attack:
    return Attack(hero, foe, weapon=weapon, world=world)


def test_the_extra_attack_costs_no_bonus_action_and_is_made_once(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, one, two = fight()
    seen = Seen(hero)
    hero.attach(seen)
    assert nicks(world, hero) == []
    # 9 + 6 = 15 hits; 4 + 3 = 7.
    attack(world, hero, one).execute(rng=scripted_rng([9, 4]))
    assert one.hp == 60 - 7
    offered = nicks(world, hero)
    assert [(nick.target, nick.weapon) for nick in offered] == [
        (one, DAGGER),
        (two, DAGGER),
    ]
    # 1d4 alone.
    assert offered[1].execute(rng=scripted_rng([9, 3])).damage_dealt == 3
    assert hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert seen.attacks == [(True, False), (True, True)]
    # Neither this one nor the Bonus Action's.
    assert not {"mastery.nick", "light_attack"} & {o.ID for o in offers(world, hero)}


def test_a_critical_hit_doubles_the_die(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, one, _ = fight()
    attack(world, hero, one).execute(rng=scripted_rng([8]))
    # 2d4: 3 + 2 = 5.
    nick = nicks(world, hero)[0]
    assert nick.execute(rng=scripted_rng([20, 3, 2])).damage_dealt == 5


def test_a_negative_modifier_is_added(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, one, _ = fight(dexterity=8, strength=8)
    attack(world, hero, one).execute(rng=scripted_rng([2]))
    # 13 + 3 - 1 = 15 hits; 3 - 1 = 2.
    nick = nicks(world, hero)[0]
    assert nick.execute(rng=scripted_rng([13, 3])).damage_dealt == 2


def test_the_extra_attack_is_the_nick_weapon_s(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, one, _ = fight()
    # The dagger first leaves the shortsword, for a Bonus Action.
    attack(world, hero, one, DAGGER).execute(rng=scripted_rng([8]))
    assert nicks(world, hero) == []
    assert "light_attack" in {offer.ID for offer in offers(world, hero)}


def test_a_nick_weapon_not_mastered_has_no_nick(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, one, _ = fight(masters=False)
    attack(world, hero, one).execute(rng=scripted_rng([8]))
    assert nicks(world, hero) == []


def test_a_prevented_extra_attack_is_not_offered_again(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, one, _ = fight()
    attack(world, hero, one).execute(rng=scripted_rng([8]))
    hero.effects.apply(Charmed(hero, caster=one))
    nick = nicks(world, hero)[0]
    assert nick.target is one
    assert nick.execute(rng=scripted_rng([])) is PREVENTED
    assert nicks(world, hero) == []
