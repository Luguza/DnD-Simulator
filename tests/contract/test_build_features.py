"""A build's features reach the fight: named in the build file, attached in
order, offering their Commands, and known to the APL (ROADMAP `w3o`;
`docs/decisions.md` § w3o)."""

from types import MappingProxyType
from typing import Any, Final

import pytest
import yaml

from dndsim.apl.apl import Apl, Entry
from dndsim.apl.expr import AplLoadError
from dndsim.builds.loader import (
    DEFAULT_APL,
    Build,
    Catalogue,
    arm_character,
    load_build,
    parse_build,
)
from dndsim.content.tables import ClassTable
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.core.log import LogLevel
from dndsim.core.rng import MersenneRng
from dndsim.creatures.character import BuildError
from dndsim.creatures.dummy import DummySpec, build_dummies
from dndsim.engine.attack import ATTACK
from dndsim.engine.turn import offers, take_turn
from dndsim.engine.world import World
from dndsim.features.base import Tables
from dndsim.features.classes.barbarian.rage import EnterRage, Rage
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.features.classes.rogue.uncanny_dodge import UncannyDodge
from dndsim.sim.runner import Iteration, iteration_seeds, run
from dndsim.sim.scenario import Scenario
from origin_fixtures import BARBARIAN, HUMAN, ROGUE, SAVAGE_ATTACKER, SOLDIER
from weapon_fixtures import BREASTPLATE, DAGGER, GREATSWORD, LEATHER_ARMOR, RAPIER

TABLES: Final[Tables] = MappingProxyType(
    {
        # XPHB Barbarian Features table, levels 1-20.
        ("Barbarian", None): ClassTable(
            "Barbarian",
            MappingProxyType(
                {
                    "Rages": (2, 2, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5)
                    + (6,) * 4,
                    "Rage Damage": (2,) * 8 + (3,) * 7 + (4,) * 5,
                }
            ),
            None,
        ),
        # XPHB Rogue Features table, levels 1-20.
        ("Rogue", None): ClassTable(
            "Rogue",
            MappingProxyType(
                {
                    "Sneak Attack": tuple(
                        Dice((level + 1) // 2, 6) for level in range(1, 21)
                    )
                }
            ),
            None,
        ),
    }
)

CATALOGUE: Final = Catalogue(
    classes={c.name: c for c in (BARBARIAN, ROGUE)},
    species={HUMAN.name: HUMAN},
    backgrounds={SOLDIER.name: SOLDIER},
    feats={SAVAGE_ATTACKER.name: SAVAGE_ATTACKER},
    weapons={w.name: w for w in (DAGGER, GREATSWORD, RAPIER)},
    armour={a.name: a for a in (BREASTPLATE, LEATHER_ARMOR)},
    tables=TABLES,
)

RAGE: Final = Rage.ID


def barbarian(**changes: Any) -> dict[str, Any]:
    """A level 2 Barbarian with a Greatsword and Rage, raging before it
    attacks; a change of `None` deletes the key."""
    written: dict[str, Any] = {
        "name": "Barbarian",
        "class": "Barbarian",
        "level": 2,
        "species": "Human",
        "size": "medium",
        "background": "Soldier",
        "abilities": {
            "strength": 15,
            "dexterity": 13,
            "constitution": 14,
            "intelligence": 8,
            "wisdom": 12,
            "charisma": 10,
        },
        "background_increases": {"strength": 2, "constitution": 1},
        "skills": ["perception", "survival"],
        "weapon_mastery": ["Greatsword", "Dagger"],
        "features": [RAGE],
        "equipment": {"weapon": "Greatsword", "armour": "Breastplate"},
        "apl": [{"action": RAGE}, {"action": "attack"}],
    }
    for key, value in changes.items():
        if value is None:
            written.pop(key, None)
        else:
            written[key] = value
    return written


def load(written: dict[str, Any]) -> Build:
    return load_build(parse_build(yaml.safe_dump(written)), CATALOGUE)


def rogue(features: list[str]) -> dict[str, Any]:
    return barbarian(
        **{
            "class": "Rogue",
            "level": 3,
            "subclass": "Thief",
            "skills": ["acrobatics", "perception", "stealth", "insight"],
            "weapon_mastery": ["Rapier", "Dagger"],
            "features": features,
            "equipment": {"weapon": "Rapier", "armour": "Leather Armor"},
            "apl": None,
        }
    )


# --- Naming a feature ------------------------------------------------------------


def test_a_build_attaches_the_features_it_names_in_the_order_written() -> None:
    character = load(rogue(["rogue.uncanny_dodge", "rogue.sneak_attack"])).character(
        Cell(0, 0)
    )
    assert [type(source) for source in character.command_sources] == [
        UncannyDodge,
        SneakAttack,
    ]
    sneak = character.command_sources[1]
    assert isinstance(sneak, SneakAttack) and sneak.dice == Dice(2, 6)


def test_each_character_gets_features_of_its_own() -> None:
    build = load(barbarian())
    one, two = build.character(Cell(0, 0)), build.character(Cell(0, 1))
    assert one.command_sources[0] is not two.command_sources[0]
    assert one.command_sources[0].creature is one  # type: ignore[attr-defined]


def test_an_unknown_feature_is_refused_with_the_closest_name() -> None:
    with pytest.raises(BuildError, match="did you mean 'barbarian.rage'"):
        load(barbarian(features=["barbarian.rag"]))


def test_a_feature_of_another_class_is_refused() -> None:
    with pytest.raises(BuildError, match="is a Rogue feature, and Barbarian is a"):
        load(barbarian(features=["rogue.sneak_attack"]))


def test_a_feature_named_twice_is_refused() -> None:
    with pytest.raises(BuildError, match="twice"):
        load(barbarian(features=[RAGE, RAGE]))


def test_the_template_is_not_a_feature() -> None:
    with pytest.raises(BuildError, match="unknown feature"):
        load(barbarian(features=["template.feature"]))


# --- The APL's vocabulary ---------------------------------------------------------


def test_an_apl_entry_no_attached_feature_provides_is_refused_at_load() -> None:
    with pytest.raises(AplLoadError, match="nor a feature attached provides"):
        load(barbarian(features=None))


def test_best_scored_needs_no_feature() -> None:
    assert load(barbarian(features=None, apl=None)).apl == DEFAULT_APL


def test_an_override_is_checked_against_the_builds_features() -> None:
    build = load(barbarian(apl=None))
    plain = load(barbarian(features=None, apl=None))
    rage = Apl([Entry(RAGE)], actions=build.provides)
    assert build.with_apl(rage).apl == rage
    with pytest.raises(AplLoadError, match="no Command and no feature of Barbarian"):
        plain.with_apl(rage)


# --- In the fight -------------------------------------------------------------------


def test_rage_is_offered_and_entered_through_its_apl_entry() -> None:
    build = load(barbarian())
    world = World()
    character = build.character(Cell(0, 0))
    (dummy,) = build_dummies(DummySpec(ac=15, hp=500, position=Cell(1, 0)))
    world.seat(character, "party")
    world.seat(dummy, "enemies")
    rng = MersenneRng(3)
    policy = arm_character(character, build.apl, world, rng=rng)
    character.economy.turn_started(character.speed_ft)
    assert any(isinstance(offer, EnterRage) for offer in offers(world, character))
    take_turn(world, character, 1, policy=policy, rng=rng)
    assert any(isinstance(effect, Raging) for effect in character.effects)
    assert character.resources.can_spend(RAGE, 1)
    assert not character.resources.can_spend(RAGE, 2)


def _hits(log: tuple[Any, ...]) -> int:
    return sum(
        1
        for record in log
        if record[0] == ATTACK and record[4] is not None and record[4].is_hit
    )


def test_a_fight_with_rage_attached_deals_its_damage_on_every_hit() -> None:
    """The with-and-without measurement `w3l` takes, through the build file:
    Rage draws nothing from the generator, so each seed rolls the same dice
    either way and differs by Rage Damage +2 on each hit."""
    dummy = DummySpec(ac=15, hp=10_000)
    seeds = iteration_seeds(5, 12)

    def fight(written: dict[str, Any]) -> tuple[Iteration, ...]:
        scenario = Scenario(
            builds=(parse_build(yaml.safe_dump(written)),),
            catalogue=CATALOGUE,
            dummy=dummy,
            max_rounds=4,
        )
        return run(scenario, seeds, jobs=1, log_level=LogLevel.FULL)

    raging = fight(barbarian())
    plain = fight(barbarian(features=None, apl=[{"action": "attack"}]))
    for with_rage, without in zip(raging, plain, strict=True):
        assert with_rage.log is not None
        hits = _hits(with_rage.log)
        assert with_rage.result.damage - without.result.damage == 2 * hits
    assert sum(_hits(i.log or ()) for i in raging) > 0
