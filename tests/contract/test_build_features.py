"""A build's features: named in its file, attached to its characters, offered
to its policy (ROADMAP `w3o`; `docs/decisions.md` § w3o)."""

from dataclasses import replace
from pathlib import Path
from typing import Any, ClassVar, Final

import pytest
import yaml

from dndsim.actions.base import Action
from dndsim.api import SimConfig, run_sim, run_trace
from dndsim.apl.apl import Apl, Entry
from dndsim.apl.expr import AplLoadError
from dndsim.builds.loader import Build, Catalogue, load_build, parse_build
from dndsim.core.errors import FeatureDeclarationError
from dndsim.core.geometry import Cell
from dndsim.core.rng import Rng
from dndsim.creatures.character import BuildError
from dndsim.creatures.creature import Creature
from dndsim.creatures.dummy import DummySpec
from dndsim.engine.attack import DAMAGE_ROLL
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.barbarian.rage import EnterRage, Rage
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.features.classes.rogue.uncanny_dodge import UncannyDodge
from dndsim.rules.enums import Ability, ActionCost
from origin_fixtures import (
    ALERT,
    BARBARIAN,
    BARBARIAN_TABLE,
    DRAGONBORN,
    FIGHTER,
    GREAT_WEAPON_MASTER,
    HUMAN,
    SAVAGE_ATTACKER,
    SOLDIER,
)
from weapon_fixtures import (
    BREASTPLATE,
    CHAIN_MAIL,
    GREATSWORD,
    HANDAXE,
    MAUL,
    PSYCHIC_BLADE,
)

BUILDS: Final = Path(__file__).parents[2] / "builds"
WRITTEN: Final[dict[str, Any]] = yaml.safe_load(
    (BUILDS / "barbarian_l2.yaml").read_text()
)
CATALOGUE: Final = Catalogue(
    classes={c.name: c for c in (BARBARIAN, FIGHTER)},
    species={HUMAN.name: HUMAN},
    backgrounds={SOLDIER.name: SOLDIER},
    feats={f.name: f for f in (ALERT, SAVAGE_ATTACKER)},
    weapons={w.name: w for w in (GREATSWORD, HANDAXE)},
    armour={a.name: a for a in (BREASTPLATE, CHAIN_MAIL)},
    made={PSYCHIC_BLADE.name: PSYCHIC_BLADE},
    tables={("Barbarian", None): BARBARIAN_TABLE},
)
DUMMY: Final = DummySpec(ac=12, hp=60)


def load(**changes: Any) -> Build:
    written = {**WRITTEN, **changes}
    return load_build(parse_build(yaml.safe_dump(written)), CATALOGUE)


class _First(Feature):
    ID = "test.builds_first"
    SOURCE_REF = ("test", "The first of two.")


class _Second(Feature):
    ID = "test.builds_second"
    SOURCE_REF = ("test", "The second of two.")


class _Later(Feature):
    ID = "test.builds_later"
    SOURCE_REF = ("test", "At level 3, you gain this.")
    LEVEL = 3


class _Makes(Feature):
    ID = "test.builds_makes"
    SOURCE_REF = ("test", "You can make the attack with a Psychic Blade.")
    MAKES: ClassVar[tuple[str, ...]] = ("Psychic Blade",)


class _Wait(Action[None]):
    ID: ClassVar[str] = "test.builds_wait"
    COST: ClassVar[ActionCost | None] = ActionCost.ACTION

    def _permits(self) -> bool:
        return True

    def _perform(self, rng: Rng) -> None:
        return None


class _Waits(Feature):
    ID = "test.builds_waits"
    SOURCE_REF = ("test", "You can wait as an action.")
    COMMANDS: ClassVar[tuple[str, ...]] = (_Wait.ID,)

    def commands(self, world: World) -> tuple[Action[Any], ...]:
        return (_Wait(self.creature),)


# -- loading ----------------------------------------------------------------


def test_the_barbarian_falls_out_of_its_choices_and_has_its_rage() -> None:
    """Strength 15 + 2 = 17; Constitution 14 + 1 = 15, +2. Hit points 12 + 2,
    then (7 + 2) = 23. AC: Breastplate 14 + Dexterity 13's +1 = 15. Rages at
    level 2: 2 (XPHB Barbarian Features table)."""
    build = load()
    character = build.character(Cell(0, 0))
    assert (character.max_hp, character.armour_class) == (23, 15)
    assert build.features == (Rage,)
    assert build.provides == {Rage.ID}
    (rage,) = [s for s in character.dispatcher.sources() if isinstance(s, Rage)]
    assert rage.creature is character
    assert character.resources.can_spend(Rage.ID)


def test_features_attach_in_the_order_written() -> None:
    names = ["test.builds_second", "barbarian.rage", "test.builds_first"]
    character = load(features=names).character(Cell(0, 0))
    attached = [s.ID for s in character.dispatcher.sources()]
    assert [i for i in attached if i in names] == names


BLADE_APL: Final = [{"action": "attack", "with": {"weapon": "Psychic Blade"}}]


def test_a_feature_s_weapon_is_its_character_s_to_make() -> None:
    """A Barbarian is trained with Simple weapons, which the blade is; its
    mastery is its owner's to use, beside the ones the build chose."""
    build = load(features=["test.builds_makes"], apl=BLADE_APL)
    character = build.character(Cell(0, 0))
    assert character.makes == (PSYCHIC_BLADE,)
    trained, mastered = (
        character.stats.trained_weapons,
        character.stats.mastered_weapons,
    )
    assert trained is not None and "Psychic Blade" in trained
    assert mastered == {*WRITTEN["weapon_mastery"], "Psychic Blade"}


def test_a_weapon_no_feature_of_the_build_makes_is_refused() -> None:
    with pytest.raises(AplLoadError, match="'Psychic Blade'"):
        load(features=[], apl=BLADE_APL)
    with pytest.raises(BuildError, match="unknown item 'Psychic Blade'"):
        kit = {**WRITTEN["equipment"], "carried": {"Psychic Blade": 1}}
        load(equipment=kit)
    with pytest.raises(BuildError, match="unknown weapon a feature makes"):
        load_build(
            parse_build(yaml.safe_dump({**WRITTEN, "features": ["test.builds_makes"]})),
            replace(CATALOGUE, made={}),
        )


def test_an_unknown_feature_is_refused_with_the_closest_name() -> None:
    with pytest.raises(BuildError, match="did you mean 'barbarian.rage'"):
        load(features=["barbarian.rag"])


def test_a_feature_named_twice_is_refused() -> None:
    with pytest.raises(BuildError, match="twice"):
        load(features=["barbarian.rage", "barbarian.rage"])


def test_a_feature_of_another_class_is_refused() -> None:
    with pytest.raises(BuildError, match="'rogue.sneak_attack' is a Rogue feature"):
        load(features=["rogue.sneak_attack"])


def test_a_feature_above_the_build_s_level_is_refused() -> None:
    with pytest.raises(BuildError, match="from level 3, and Barbarian is level 2"):
        load(features=["test.builds_later"])


class _Dragon(Feature):
    ID = "species.dragonborn.test_builds_dragon"
    SOURCE_REF = ("test", "Your choice affects this.")
    LINEAGES: ClassVar[tuple[str, ...]] = ("Black", "Red")


DRAGON: Final[dict[str, Any]] = {
    "species": "Dragonborn",
    "features": [_Dragon.ID],
    "apl": [{"action": "attack"}],
}


def _dragonborn(**changes: Any) -> Build:
    human = ("size", "species_skill", "origin_feat")
    written = {k: v for k, v in WRITTEN.items() if k not in human}
    catalogue = replace(CATALOGUE, species={DRAGONBORN.name: DRAGONBORN})
    spec = parse_build(yaml.safe_dump({**written, **DRAGON, **changes}))
    return load_build(spec, catalogue)


def test_a_feature_is_handed_the_lineage_it_asks_for() -> None:
    character = _dragonborn(lineage="Red").character(Cell(0, 0))
    (dragon,) = [s for s in character.dispatcher.sources() if isinstance(s, _Dragon)]
    assert dragon.lineage == "Red"


class _Raised(Feature):
    ID = "test.builds_raised"
    SOURCE_REF = ("test", "8 plus the modifier of the ability increased by this feat.")
    RAISED_BY = "Great Weapon Master"


def test_a_feature_is_handed_the_ability_its_feat_raised() -> None:
    master = {"level": 4, "feat": "Great Weapon Master"}
    written = {
        **WRITTEN,
        "level": 4,
        "subclass": "Path of the Berserker",
        "extra_skill": "nature",
        "weapon_mastery": ["Greatsword", "Handaxe", "Maul"],
        "feats": [master],
        "features": [_Raised.ID],
        "apl": [{"action": "attack"}],
    }
    feats = {**CATALOGUE.feats, GREAT_WEAPON_MASTER.name: GREAT_WEAPON_MASTER}
    catalogue = replace(
        CATALOGUE, feats=feats, weapons={**CATALOGUE.weapons, MAUL.name: MAUL}
    )
    build = load_build(parse_build(yaml.safe_dump(written)), catalogue)
    character = build.character(Cell(0, 0))
    (feature,) = (s for s in character.dispatcher.sources() if isinstance(s, _Raised))
    assert feature.raised is Ability.STRENGTH


def test_a_feature_given_no_raised_ability_says_so() -> None:
    owner = load().character(Cell(0, 0))
    feature = _Raised.for_owner(owner, tables={})
    with pytest.raises(FeatureDeclarationError, match="'Great Weapon Master'"):
        _ = feature.raised


def test_a_feature_of_another_lineage_is_refused() -> None:
    with pytest.raises(BuildError, match="is for Black or Red, and the lineage of"):
        _dragonborn(lineage="Gold")


def test_a_feature_of_another_species_is_refused() -> None:
    with pytest.raises(BuildError, match="of a species Barbarian does not have"):
        load(features=[_Dragon.ID])


def test_a_feature_of_a_feat_not_taken_is_refused() -> None:
    """The background's feat is had, and the Origin feat a Human chose is too."""
    with pytest.raises(BuildError, match="of a feat Barbarian does not have"):
        load(features=["barbarian.rage", "feat.great_weapon_master"])
    had = load(features=["barbarian.rage", "feat.savage_attacker"])
    assert [feature.ID for feature in had.features][1] == "feat.savage_attacker"


def test_an_apl_entry_no_attached_feature_provides_is_refused() -> None:
    with pytest.raises(AplLoadError, match="unknown APL action 'barbarian.rage'"):
        load(features=[])


def test_an_override_naming_an_unprovided_feature_is_refused() -> None:
    build = load(features=[], apl=[{"action": "attack"}])
    override = Apl([Entry("barbarian.rage")], actions=[Rage.ID])
    with pytest.raises(AplLoadError, match="'barbarian.rage', which neither"):
        build.with_apl(override)
    assert load().with_apl(override).apl == override


def test_what_a_feature_provides_is_its_commands_and_its_gates() -> None:
    assert Rage.provides() == {"barbarian.rage"}
    assert UncannyDodge.provides() == {"rogue.uncanny_dodge"}
    assert SneakAttack.provides() == frozenset()


# -- offering ---------------------------------------------------------------


def _seated(build: Build) -> tuple[World, Creature]:
    world = World()
    character = build.character(Cell(0, 0))
    world.seat(character, "party")
    return world, character


def test_offers_hold_each_feature_s_commands_while_legal() -> None:
    world, character = _seated(load(features=["barbarian.rage", "test.builds_waits"]))
    character.economy.turn_started(character.speed_ft)
    offered = [type(offer) for offer in offers(world, character)]
    assert EnterRage in offered
    assert _Wait in offered
    character.economy.spend(ActionCost.BONUS_ACTION)
    assert EnterRage not in [type(offer) for offer in offers(world, character)]


def test_rage_is_not_entered_in_heavy_armour() -> None:
    """XPHB 51: "You can enter it as a Bonus Action if you aren't wearing
    Heavy armor." Heavily Armored gives a Barbarian the training."""
    world, character = _seated(load())
    character.armour = CHAIN_MAIL
    character.economy.turn_started(character.speed_ft)
    assert EnterRage not in [type(offer) for offer in offers(world, character)]
    character.armour = BREASTPLATE
    assert EnterRage in [type(offer) for offer in offers(world, character)]


def test_a_creature_with_no_features_is_offered_none() -> None:
    world, character = _seated(load(features=[], apl=[{"action": "attack"}]))
    character.economy.turn_started(character.speed_ft)
    assert all(
        offer.ID not in {Rage.ID, _Wait.ID} for offer in offers(world, character)
    )


# -- fighting ---------------------------------------------------------------


def _config(**changes: Any) -> SimConfig:
    spec = parse_build(yaml.safe_dump({**WRITTEN, **changes}))
    return SimConfig(builds=[spec], catalogue=CATALOGUE, dummy=DUMMY)


def _first_damage(config: SimConfig, seed: int) -> int:
    trace = run_trace(config, seed)
    rolls = [r for r in trace.records if r[0] == DAMAGE_ROLL and r[1] == "Barbarian"]
    parts = rolls[0][4]
    assert isinstance(parts, tuple)
    return sum(amount for _, amount in parts)


def test_a_build_with_rage_rages_through_its_apl_and_hits_for_the_bonus() -> None:
    """The same seed with the feature attached and detached through the build:
    nothing Rage does draws on the generator, so the first hit's roll differs
    by the Rage Damage column at level 2, +2, and the Rage is on the log."""
    raging = _config()
    calm = _config(features=[], apl=[{"action": "attack"}])
    for seed in range(5):
        assert _first_damage(raging, seed) == _first_damage(calm, seed) + 2
    records = run_trace(raging, 0).records
    assert any(Raging.ID in repr(record) for record in records)


def test_a_build_with_rage_runs_per_seed_in_any_number_of_workers() -> None:
    """Its tables travel to the workers with the catalogue."""
    alone = run_sim(replace(_config(), seeds=(1, 2, 3)))
    pooled = run_sim(replace(_config(), seeds=(1, 2, 3), jobs=2))
    assert [seed.seed for seed in alone.per_seed] == [1, 2, 3]
    assert pooled.per_seed == alone.per_seed


@pytest.mark.parametrize(
    ("subclass", "feature"),
    [
        ("Path of the Berserker", "barbarian.berserker.frenzy"),
        ("Path of the World Tree", "barbarian.world_tree.vitality_of_the_tree"),
        ("Path of the Zealot", "barbarian.zealot.divine_fury"),
    ],
)
def test_a_subclass_s_feature_loads_by_the_name_the_xphb_prints(
    subclass: str, feature: str
) -> None:
    changes = {
        "level": 3,
        "extra_skill": "nature",
        "features": ["barbarian.rage", feature],
    }
    build = load(subclass=subclass, **changes)
    assert [f.ID for f in build.features] == ["barbarian.rage", feature]
    with pytest.raises(BuildError, match="Wild Heart Barbarian"):
        load(subclass="Path of the Wild Heart", **changes)


def test_a_wild_heart_s_entry_names_the_animal_and_a_wrong_one_is_refused() -> None:
    changes: dict[str, Any] = {
        "level": 3,
        "extra_skill": "nature",
        "subclass": "Path of the Wild Heart",
        "features": ["barbarian.rage", "barbarian.wild_heart.rage_of_the_wilds"],
    }

    def raging(**row: Any) -> dict[str, Any]:
        return {"apl": [{"action": "barbarian.rage", **row}, {"action": "attack"}]}

    load(**changes, **raging(**{"with": {"animal": "wolf"}}))
    with pytest.raises(AplLoadError, match="did you mean 'bear'"):
        load(**changes, **raging(**{"with": {"animal": "bearr"}}))
    with pytest.raises(AplLoadError, match="animal"):
        load(**changes, **raging())
