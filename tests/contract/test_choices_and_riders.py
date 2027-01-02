"""What a policy entry's `with:` hands to the handler or Command it lets act,
and a feature that adds to another feature's Command.

Creatures are `interaction_fixtures.creature()`: level 5 (+3 proficiency), AC 15,
60 hit points, 10 in every score a case does not name. The hero has Strength 16
(+3) and a greatsword, so `HIT` is a natural 15, 15 + 3 + 3 = 21 against 15.

Sources: ROADMAP `w3u`; XPHB 51 (Rage); `docs/decisions.md` § w3u.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, ClassVar, Final

import pytest
import yaml

from dndsim.actions.attack import Attack
from dndsim.actions.base import Action, Rider
from dndsim.actions.dash import Dash
from dndsim.actions.disengage import Disengage, disengaged
from dndsim.actions.dodge import Dodge
from dndsim.api import SimConfig, run_sim
from dndsim.apl.apl import Apl, Entry
from dndsim.apl.expr import AplLoadError
from dndsim.builds.loader import (
    Build,
    Catalogue,
    arm_character,
    load_build,
    parse_build,
)
from dndsim.core.errors import EngineAssemblyError, FeatureContractError
from dndsim.core.geometry import Cell
from dndsim.core.rng import MersenneRng, Rng, ScriptedRng
from dndsim.creatures.character import BuildError
from dndsim.creatures.creature import Creature
from dndsim.creatures.dummy import DummySpec
from dndsim.engine.turn import offers, take_turn
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.barbarian.rage import EnterRage, Rage
from dndsim.features.params import Param
from dndsim.hooks.contexts import (
    Amount,
    AttackDeclaredContext,
    GiveTempHp,
    HitContext,
    Referee,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, ActionCost
from interaction_fixtures import TABLES, creature, raging
from origin_fixtures import (
    ALERT,
    BARBARIAN,
    BARBARIAN_TABLE,
    HUMAN,
    SAVAGE_ATTACKER,
    SOLDIER,
)
from weapon_fixtures import BREASTPLATE, GREATSWORD, HANDAXE

HIT: Final = (15, 3, 4)
"""3 + 4 + 3 = 10 Slashing."""

WRITTEN: Final[dict[str, Any]] = yaml.safe_load(
    (Path(__file__).parents[2] / "builds" / "barbarian_l2.yaml").read_text()
)
CATALOGUE: Final = Catalogue(
    classes={BARBARIAN.name: BARBARIAN},
    species={HUMAN.name: HUMAN},
    backgrounds={SOLDIER.name: SOLDIER},
    feats={f.name: f for f in (ALERT, SAVAGE_ATTACKER)},
    weapons={w.name: w for w in (GREATSWORD, HANDAXE)},
    armour={BREASTPLATE.name: BREASTPLATE},
    tables={("Barbarian", None): BARBARIAN_TABLE},
)

ATTACK_ROW: Final = {"action": "attack"}


# --- Features -----------------------------------------------------------------


class Smite(Feature):
    """Records what each entry chose when its owner hits."""

    ID = "test.choices_smite"
    SOURCE_REF = ("test", "When you hit, choose.")
    PARAMS: ClassVar[tuple[Param, ...]] = (
        Param("level", "a number", default="1"),
        Param("kind", "a name", options=("fire", "cold", "radiant"), default="fire"),
        Param("who", "some creatures", selects=True, default="enemies"),
    )
    RESULT: ClassVar[R] = R.APPLIED

    def __init__(self, owner: Creature, **kwargs: Any) -> None:
        super().__init__(owner, **kwargs)
        self.seen: list[dict[str, Any]] = []

    @hook("on_hit", gate=ID)
    def smite(self, ctx: HitContext) -> R:
        self.seen.append(dict(ctx.choices))
        return self.RESULT


class SkippingSmite(Smite):
    ID = "test.choices_skipping_smite"
    SOURCE_REF = ("test", "When you hit, choose, and do nothing.")
    RESULT: ClassVar[R] = R.SKIPPED

    @hook("on_hit", gate=ID)
    def smite(self, ctx: HitContext) -> R:
        self.seen.append(dict(ctx.choices))
        return self.RESULT


class Plain(Feature):
    """A gated handler of a feature with no parameters."""

    ID = "test.choices_plain"
    SOURCE_REF = ("test", "When you hit, do it.")

    def __init__(self, owner: Creature, **kwargs: Any) -> None:
        super().__init__(owner, **kwargs)
        self.seen: list[Mapping[str, Any]] = []

    @hook("on_hit", gate=ID)
    def smite(self, ctx: HitContext) -> R:
        self.seen.append(ctx.choices)
        return R.APPLIED


class Nosy(HookSource):
    """Reads `ctx.choices` with no gate."""

    __slots__ = ()

    ID = "test.choices_nosy"

    @hook("on_hit")
    def read(self, ctx: HitContext) -> R:
        dict(ctx.choices)
        return R.APPLIED


class NosyOncePer(HookSource):
    """Reads `ctx.choices` behind a cost, which is not a gate."""

    __slots__ = ()

    ID = "test.choices_nosy_cost"

    @hook("on_hit", costs=ActionCost.REACTION)
    def read(self, ctx: HitContext) -> R:
        dict(ctx.choices)
        return R.APPLIED


class Quiver(Action[None]):
    """A free Command that records what it was chosen with."""

    ID: ClassVar[str] = "test.choices_ready"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION
    TAKEN: ClassVar[list[dict[str, Any]]] = []

    def _permits(self) -> bool:
        return True

    def _perform(self, rng: Rng) -> None:
        self.TAKEN.append(dict(self.choices))
        self.take_riders(rng)


class Readies(Feature):
    """Offers `Quiver`, with parameters named as the engine's own are."""

    ID = "test.choices_readies"
    SOURCE_REF = ("test", "As a Bonus Action, make ready.")
    COMMANDS: ClassVar[tuple[str, ...]] = (Quiver.ID,)
    PARAMS: ClassVar[tuple[Param, ...]] = (
        Param("option", "how", options=("high", "low")),
        Param("weapon", "how many", default="2"),
    )

    def commands(self, world: World) -> Sequence[Action[Any]]:
        return (Quiver(self.creature),)


class RidesReady(Feature):
    """Takes a name `Readies` already has, on its Command."""

    ID = "test.choices_rides_ready"
    SOURCE_REF = ("test", "When you make ready, more.")
    RIDES: ClassVar[tuple[str, ...]] = (Quiver.ID,)
    PARAMS: ClassVar[tuple[Param, ...]] = (Param("weapon", "again", default="1"),)


RIDDEN: Final[list[tuple[str, bool, bool]]] = []
"""Each ride: the rider, whether its owner was Raging, and whether the Command
was a Rage's."""


class RageRider(Feature):
    """Records its ride and what the policy chose."""

    ID = "test.choices_rage_rider"
    SOURCE_REF = ("test", "When you activate your Rage, choose an aspect.")
    RIDES: ClassVar[tuple[str, ...]] = ("barbarian.rage",)
    PARAMS: ClassVar[tuple[Param, ...]] = (
        Param("aspect", "the animal", options=("bear", "eagle"), default="bear"),
    )
    CHOSEN: ClassVar[list[dict[str, Any]]] = []

    def ride(self, command: Action[Any], referee: Referee, rng: Rng) -> None:
        RIDDEN.append((self.ID, raging(self.creature), command.ID == Rage.ID))
        self.CHOSEN.append(dict(command.choices))


class SecondRageRider(Feature):
    """Asks for temporary hit points, and records whether it has them yet."""

    ID = "test.choices_second_rider"
    SOURCE_REF = ("test", "When you activate your Rage, you gain 5 Temp HP.")
    RIDES: ClassVar[tuple[str, ...]] = ("barbarian.rage",)

    def ride(self, command: Action[Any], referee: Referee, rng: Rng) -> None:
        RIDDEN.append((self.ID, raging(self.creature), command.ID == Rage.ID))
        referee.ask(self.ID, GiveTempHp(self.creature, Amount(flat=5)))


class EagleRider(Feature):
    """Folds a Dash and a Disengage into the Rage."""

    ID = "test.choices_eagle"
    SOURCE_REF = ("test", "You can take the Disengage and Dash actions as part of it.")
    RIDES: ClassVar[tuple[str, ...]] = ("barbarian.rage",)

    def ride(self, command: Action[Any], referee: Referee, rng: Rng) -> None:
        command.fold(Dash(self.creature), rng=rng)
        command.fold(Disengage(self.creature), rng=rng)


class FreeRage(EnterRage):
    """A Rage entered for no action, as its own Command."""

    __slots__ = ()

    ID: ClassVar[str] = "test.choices_free_rage"
    COST: ClassVar[ActionCost | None] = None


class RagesFreely(Feature):
    """Offers `FreeRage`, a subclass of the Command Rage offers."""

    ID = "test.choices_rages_freely"
    SOURCE_REF = ("test", "When you roll Initiative, you can enter your Rage.")
    COMMANDS: ClassVar[tuple[str, ...]] = (FreeRage.ID,)

    def commands(self, world: World) -> Sequence[Action[Any]]:
        held = self.creature.dispatcher.sources()
        return tuple(
            FreeRage(self.creature, rage) for rage in held if isinstance(rage, Rage)
        )


class QuickQuiver(Quiver):
    """`Quiver`, for no action, once."""

    ID: ClassVar[str] = "test.choices_quick_ready"
    COST: ClassVar[ActionCost | None] = None

    def _permits(self) -> bool:
        return not self.TAKEN


class ReadiesQuickly(Feature):
    """Offers `QuickQuiver`, with a parameter of its own."""

    ID = "test.choices_readies_quickly"
    SOURCE_REF = ("test", "You can make ready for no action.")
    COMMANDS: ClassVar[tuple[str, ...]] = (QuickQuiver.ID,)
    PARAMS: ClassVar[tuple[Param, ...]] = (Param("speed", "how fast", default="3"),)

    def commands(self, world: World) -> Sequence[Action[Any]]:
        return (QuickQuiver(self.creature),)


class ReadiesAlike(ReadiesQuickly):
    """The same, with a name `Readies` has."""

    ID = "test.choices_readies_alike"
    SOURCE_REF = ("test", "You can make ready for no action, again.")
    PARAMS: ClassVar[tuple[Param, ...]] = (Param("weapon", "again", default="1"),)


class RidesNothing(Feature):
    """Rides a Command that nothing in this file's builds offers."""

    ID = "test.choices_rides_nothing"
    SOURCE_REF = ("test", "When you do what you cannot.")
    RIDES: ClassVar[tuple[str, ...]] = ("test.choices_never_offered",)


@pytest.fixture(autouse=True)
def _forget() -> None:
    RIDDEN.clear()
    RageRider.CHOSEN.clear()
    Quiver.TAKEN.clear()


# --- The fight ----------------------------------------------------------------


def duel(*faces: int, foes: int = 1) -> tuple[World, Creature, list[Creature]]:
    """The hero, its turn started, west of `foes` creatures in a line."""
    world = World(rng=ScriptedRng(faces))
    hero = creature("hero", strength=16, ac=None, weapon=GREATSWORD)
    enemies = [creature(f"foe {n}", cell=n) for n in range(1, foes + 1)]
    world.seat(hero, "heroes")
    for enemy in enemies:
        world.seat(enemy, "monsters")
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, enemies


def gated(
    world: World, hero: Creature, *entries: Entry, feature: type[Feature] = Smite
) -> Any:
    """`feature` on `hero`, its gate answered by a list of `entries`."""
    apl = Apl(entries, actions=[feature.ID], params={feature.ID: feature.PARAMS})
    hero.dispatcher.bind(gate=apl.bind(hero, world))
    attached = feature(hero)
    hero.attach(attached)
    return attached


def strike(world: World, hero: Creature, foe: Creature) -> None:
    Attack(hero, foe, world=world).execute(rng=ScriptedRng(HIT))
    hero.economy.grant(ActionCost.ACTION)


def written(*pairs: tuple[str, str], if_: str | None = None) -> Entry:
    return Entry(Smite.ID, if_=if_, with_=pairs)


def rager(world: World, hero: Creature, *riders: type[Feature]) -> Rage:
    """Rage on `hero`, and each of `riders` after it."""
    rage = Rage(hero, tables=TABLES)
    hero.attach(rage)
    for rider in riders:
        hero.attach(rider(hero))
    return rage


def load(**changes: Any) -> Build:
    row = {**WRITTEN, **changes}
    row = {key: value for key, value in row.items() if value is not None}
    return load_build(parse_build(yaml.safe_dump(row)), CATALOGUE)


# --- A gated handler reads its entry -------------------------------------------


def test_the_first_passing_entry_answers_with_its_own_parameters() -> None:
    """The foe has 60 hit points, then 60 - 10 = 50: the first entry's `if:`
    fails on the first hit and passes on the second."""
    world, hero, (foe,) = duel()
    smite = gated(
        world,
        hero,
        written(("level", "3"), ("kind", "cold"), if_="target.hp < 60"),
        written(("level", "2")),
        written(("level", "9")),
    )
    strike(world, hero, foe)
    strike(world, hero, foe)
    assert [(s["level"], s["kind"]) for s in smite.seen] == [(2, "fire"), (3, "cold")]


def test_no_passing_entry_and_no_entry_leave_the_handler_unrun() -> None:
    world, hero, (foe,) = duel()
    smite = gated(world, hero, written(if_="target.hp < 1"), Entry("attack"))
    strike(world, hero, foe)
    assert smite.seen == []


def test_answer_is_none_or_the_parameters_by_name() -> None:
    world, hero, (foe,) = duel()
    apl = Apl(
        [written(("level", "target.hp"), if_="target.hp >= 60")],
        actions=[Smite.ID],
        params={Smite.ID: Smite.PARAMS},
    ).bind(hero, world)
    source = Smite(hero)
    ctx = AttackDeclaredContext(
        attacker=hero, defender=foe, weapon=None, ability=Ability.STRENGTH, ranged=False
    )
    answer = apl.answer(Smite.ID, source, ctx)
    assert answer is not None
    assert dict(answer) == {"level": 60, "kind": "fire", "who": (foe,)}
    foe.hp = 59
    assert apl.answer(Smite.ID, source, ctx) is None
    assert apl.answer("test.choices_unmentioned", source, ctx) is None


def test_a_parameter_is_evaluated_when_the_gate_is_asked() -> None:
    """The greatsword's 10 has not landed when `on_hit` is dispatched: 60, then
    50."""
    world, hero, (foe,) = duel()
    smite = gated(world, hero, written(("level", "target.hp")))
    strike(world, hero, foe)
    strike(world, hero, foe)
    assert [s["level"] for s in smite.seen] == [60, 50]


def test_an_entry_without_parameters_gives_an_empty_mapping() -> None:
    world, hero, (foe,) = duel()
    plain = gated(world, hero, Entry(Plain.ID), feature=Plain)
    strike(world, hero, foe)
    (chosen,) = plain.seen
    assert isinstance(chosen, Mapping)
    assert dict(chosen) == {}


@pytest.mark.parametrize("nosy", [Nosy, NosyOncePer])
def test_a_handler_with_no_gate_has_no_choices(nosy: type[HookSource]) -> None:
    world, hero, (foe,) = duel()
    hero.attach(nosy(hero))
    with pytest.raises(FeatureContractError, match="choices"):
        strike(world, hero, foe)


@pytest.mark.parametrize("feature", [Smite, SkippingSmite])
@pytest.mark.parametrize("nosy", [Nosy, NosyOncePer])
def test_an_ungated_handler_does_not_read_the_gated_one_s_choices(
    feature: type[Smite], nosy: type[HookSource]
) -> None:
    """Attached after it, so run right after it."""
    world, hero, (foe,) = duel()
    smite = gated(world, hero, Entry(feature.ID), feature=feature)
    hero.attach(nosy(hero))
    with pytest.raises(FeatureContractError, match="choices"):
        strike(world, hero, foe)
    assert len(smite.seen) == 1


def test_two_gated_handlers_in_one_dispatch_each_read_their_own() -> None:
    world, hero, (foe,) = duel()
    apl = Apl(
        [
            Entry(SkippingSmite.ID, with_=(("level", "7"),)),
            Entry(Smite.ID, with_=(("level", "4"),)),
            Entry(Plain.ID),
        ],
        actions=[Smite.ID, SkippingSmite.ID, Plain.ID],
        params={Smite.ID: Smite.PARAMS, SkippingSmite.ID: Smite.PARAMS},
    )
    hero.dispatcher.bind(gate=apl.bind(hero, world))
    one, two, three = SkippingSmite(hero), Smite(hero), Plain(hero)
    for source in (one, two, three):
        hero.attach(source)
    strike(world, hero, foe)
    assert [s["level"] for s in (*one.seen, *two.seen)] == [7, 4]
    assert [dict(s) for s in three.seen] == [{}]


# --- What a parameter is -------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "value"),
    [("2 + 3", 5), ("self.hp", 60), ("target.hp > 60", False), ("not trigger.crit", 1)],
)
def test_an_expression_is_a_number_or_a_truth_value(text: str, value: object) -> None:
    world, hero, (foe,) = duel()
    smite = gated(world, hero, written(("level", text)))
    strike(world, hero, foe)
    assert smite.seen[0]["level"] == value


@pytest.mark.parametrize(
    ("text", "picked"),
    [
        ("enemies", (1, 2, 3)),
        ("enemies.within(10)", (1, 2)),
        ("enemies.in_reach", (1,)),
        ("allies.down", ()),
        ("nearest of enemies", (1,)),
        ("farthest of enemies", (3,)),
        ("lowest_hp of enemies.within(0)", ()),
    ],
)
def test_a_selector_is_always_a_tuple_of_creatures(
    text: str, picked: tuple[int, ...]
) -> None:
    """Foes 5, 10 and 15 feet away."""
    world, hero, foes = duel(foes=3)
    smite = gated(world, hero, written(("who", text)))
    strike(world, hero, foes[0])
    chosen = smite.seen[0]["who"]
    assert isinstance(chosen, tuple)
    assert sorted(c.name for c in chosen) == [f"foe {n}" for n in picked]


def test_a_default_fills_in_what_an_entry_leaves_out() -> None:
    world, hero, (foe,) = duel()
    smite = gated(world, hero, written(("kind", "radiant")))
    strike(world, hero, foe)
    assert smite.seen == [{"level": 1, "kind": "radiant", "who": (foe,)}]


def compiled(*params: Param, **pairs: str) -> Apl:
    return Apl(
        [Entry("test.any", with_=tuple(pairs.items()))],
        actions=["test.any"],
        params={"test.any": params},
    )


@pytest.mark.parametrize(
    "param",
    [
        Param("much", "a number"),
        Param("which", "a name", options=("one", "two")),
        Param("whom", "creatures", selects=True),
    ],
)
def test_a_parameter_with_no_default_must_be_written(param: Param) -> None:
    with pytest.raises(AplLoadError, match=param.name):
        compiled(param)


def test_an_unknown_parameter_is_refused_with_the_closest() -> None:
    with pytest.raises(AplLoadError, match="did you mean 'level'"):
        compiled(Param("level", "a number", default="1"), levle="2")


def test_an_unknown_option_is_refused_with_the_closest() -> None:
    with pytest.raises(AplLoadError, match="did you mean 'radiant'"):
        compiled(Param("kind", "a name", options=("fire", "radiant")), kind="radient")


@pytest.mark.parametrize(
    ("param", "text"),
    [
        (Param("much", "a number"), "self.hq"),
        (Param("much", "a number"), "enemies"),
        (Param("much", "a number"), "nearest of enemies"),
        (Param("whom", "creatures", selects=True), "3"),
        (Param("whom", "creatures", selects=True), "nearest of enemis"),
        (Param("which", "a name", options=("one", "two")), "1"),
    ],
)
def test_a_value_of_the_wrong_kind_is_refused_at_load(param: Param, text: str) -> None:
    with pytest.raises(AplLoadError):
        compiled(param, **{param.name: text})


@pytest.mark.parametrize("action", ["attack", "dodge", "opportunity_attack"])
def test_an_engine_command_takes_no_undeclared_parameter(action: str) -> None:
    with pytest.raises(AplLoadError):
        Apl([Entry(action, with_=(("level", "1"),))])


def test_a_default_that_does_not_compile_is_refused_at_load() -> None:
    with pytest.raises(AplLoadError):
        compiled(Param("much", "a number", default="self.hq"))


# --- A Command reads its entry -------------------------------------------------


def _turn(build: Build, *, foe_cell: int = 1, turns: int = 1) -> tuple[World, Creature]:
    """`turns` turns of `build`'s character beside a foe, by its own list."""
    rng = MersenneRng(1)
    world = World(rng=rng)
    character = build.character(Cell(0, 0))
    world.seat(character, "heroes")
    world.seat(creature("foe", cell=foe_cell, hp=500), "monsters")
    policy = arm_character(character, build.apl, world, rng=rng)
    for number in range(1, turns + 1):
        take_turn(world, character, number, policy=policy, rng=rng)
    return world, character


def test_a_command_the_policy_takes_has_its_choices() -> None:
    """Its parameters are named as the engine's `option` and `weapon` are, and
    are the feature's: a name of its own and an expression."""
    build = load(
        features=[Readies.ID],
        apl=[
            {
                "action": Quiver.ID,
                "if": "self.hp < 1",
                "with": {"option": "high", "weapon": "7"},
            },
            {"action": Quiver.ID, "with": {"option": "low", "weapon": "1 + 3"}},
            {**ATTACK_ROW, "with": {"weapon": "Greatsword"}},
        ],
    )
    _turn(build)
    assert Quiver.TAKEN == [{"option": "low", "weapon": 4}]


def test_a_command_s_default_is_filled_in() -> None:
    build = load(
        features=[Readies.ID], apl=[{"action": Quiver.ID, "with": {"option": "high"}}]
    )
    _turn(build)
    assert Quiver.TAKEN == [{"option": "high", "weapon": 2}]


def test_a_command_nobody_chose_for_has_an_empty_mapping() -> None:
    assert dict(Dodge(creature("anyone")).choices) == {}


def test_a_feature_s_option_is_not_an_opportunity_attack_s() -> None:
    with pytest.raises(AplLoadError):
        load(
            features=[Readies.ID],
            apl=[{"action": Quiver.ID, "with": {"option": "damage"}}],
        )


# --- A build knows its features' parameters ------------------------------------


def test_params_are_taken_under_commands_gates_and_ridden_ids() -> None:
    build = load(features=[Rage.ID, Smite.ID, Readies.ID, RageRider.ID])
    assert {a: tuple(p.name for p in ps) for a, ps in build.params.items() if ps} == {
        "barbarian.rage": ("aspect",),
        Smite.ID: ("level", "kind", "who"),
        Quiver.ID: ("option", "weapon"),
    }


def test_a_rider_s_parameter_is_unknown_without_the_rider() -> None:
    apl = [{"action": Rage.ID, "with": {"aspect": "eagle"}}, ATTACK_ROW]
    load(features=[Rage.ID, RageRider.ID], apl=apl)
    with pytest.raises(AplLoadError, match="aspect"):
        load(features=[Rage.ID], apl=apl)


def test_a_rider_s_own_id_is_not_an_action() -> None:
    with pytest.raises(AplLoadError):
        load(features=[Rage.ID, RageRider.ID], apl=[{"action": RageRider.ID}])


@pytest.mark.parametrize(
    "order", [[Readies.ID, RidesReady.ID], [RidesReady.ID, Readies.ID]]
)
def test_two_features_giving_one_name_on_one_action_are_refused(
    order: list[str],
) -> None:
    with pytest.raises(BuildError, match="weapon"):
        load(features=order, apl=[ATTACK_ROW])


def test_the_same_clash_is_refused_in_a_build_that_writes_no_apl() -> None:
    with pytest.raises(BuildError, match="weapon"):
        load(features=[Readies.ID, RidesReady.ID], apl=None)


def names(build: Build, action: str) -> set[str]:
    return {param.name for param in build.params[action]}


def test_a_subclass_s_id_takes_what_the_command_it_subclasses_takes() -> None:
    """Its own feature's parameter, and the parent's feature's; the parent does
    not take the subclass's."""
    build = load(features=[Readies.ID, ReadiesQuickly.ID], apl=[ATTACK_ROW])
    assert names(build, QuickQuiver.ID) == {"option", "weapon", "speed"}
    assert names(build, Quiver.ID) == {"option", "weapon"}


def test_the_parent_s_parameters_reach_the_subclass_with_defaults() -> None:
    build = load(
        features=[Readies.ID, ReadiesQuickly.ID],
        apl=[{"action": QuickQuiver.ID, "with": {"option": "low"}}],
    )
    _turn(build)
    assert Quiver.TAKEN == [{"option": "low", "weapon": 2, "speed": 3}]


def test_a_parent_s_parameter_with_no_default_is_owed_on_the_subclass() -> None:
    with pytest.raises(AplLoadError, match="option"):
        load(
            features=[Readies.ID, ReadiesQuickly.ID],
            apl=[{"action": QuickQuiver.ID}],
        )


@pytest.mark.parametrize(
    ("with_", "aspect"), [({"aspect": "eagle"}, "eagle"), ({}, "bear")]
)
def test_a_rider_s_parameter_is_taken_on_a_subclass(
    with_: dict[str, str], aspect: str
) -> None:
    build = load(
        features=[Rage.ID, RagesFreely.ID, RageRider.ID],
        apl=[{"action": FreeRage.ID, "if": "self.hp > 0", "with": with_}],
    )
    assert names(build, FreeRage.ID) == {"aspect"}
    world = World(rng=ScriptedRng([]))
    character = build.character(Cell(0, 0))
    world.seat(character, "heroes")
    character.economy.turn_started(30)
    policy = build.apl.bind(character, world)
    command = policy.choose(character, offers(world, character))
    assert isinstance(command, FreeRage)
    command.execute(rng=ScriptedRng([]))
    assert [{"aspect": aspect}] == RageRider.CHOSEN


@pytest.mark.parametrize("apl", [None, [ATTACK_ROW]])
@pytest.mark.parametrize(
    "features",
    [
        [Readies.ID, ReadiesAlike.ID],
        [ReadiesAlike.ID, Readies.ID],
        [ReadiesAlike.ID, RidesReady.ID],
    ],
)
def test_a_clash_on_a_subclass_s_id_is_refused(
    features: list[str], apl: list[dict[str, str]] | None
) -> None:
    with pytest.raises(BuildError, match="weapon"):
        load(features=features, apl=apl)


def test_a_rider_loads_when_only_a_subclass_of_its_command_is_offered() -> None:
    build = load(features=[RidesReady.ID, ReadiesQuickly.ID], apl=[ATTACK_ROW])
    assert names(build, QuickQuiver.ID) == {"weapon", "speed"}


def test_a_rider_of_a_subclass_is_refused_when_only_its_parent_is_offered() -> None:
    class RidesQuick(Feature):
        ID = "test.choices_rides_quick"
        SOURCE_REF = ("test", "When you make ready for no action.")
        RIDES: ClassVar[tuple[str, ...]] = (QuickQuiver.ID,)

    with pytest.raises(BuildError, match="quick_ready"):
        load(features=[Readies.ID, RidesQuick.ID], apl=[ATTACK_ROW])


def test_with_apl_compiles_against_the_build_s_own_features() -> None:
    """An `Apl` built with looser declarations is held to the build's, and the
    defaults the build's features declare are filled in."""
    build = load(features=[Rage.ID, RageRider.ID], apl=[ATTACK_ROW])
    bare = Apl([Entry(Rage.ID), Entry("attack")], actions=[Rage.ID])
    _turn(build.with_apl(bare))
    assert RageRider.CHOSEN == [{"aspect": "bear"}]

    loose = Apl(
        [Entry(Rage.ID, with_=(("aspect", "3"),))],
        actions=[Rage.ID],
        params={Rage.ID: (Param("aspect", "a number"),)},
    )
    with pytest.raises(AplLoadError, match="aspect"):
        build.with_apl(loose)


def test_an_override_in_a_run_may_pass_a_rider_s_parameter() -> None:
    spec = parse_build(yaml.safe_dump({**WRITTEN, "features": [Rage.ID, RageRider.ID]}))
    override = Apl(
        [Entry(Rage.ID, with_=(("aspect", "eagle"),)), Entry("attack")],
        actions=[Rage.ID],
        params={Rage.ID: RageRider.PARAMS},
    )
    config = SimConfig(
        builds=[spec],
        catalogue=CATALOGUE,
        dummy=DummySpec(ac=12, hp=20),
        apl={"Barbarian": override},
        seeds=(1,),
    )
    run_sim(config)
    assert RageRider.CHOSEN
    assert all(chosen == {"aspect": "eagle"} for chosen in RageRider.CHOSEN)


# --- A rider adds to the Command it names --------------------------------------


def test_a_rider_runs_when_the_rage_is_entered_with_the_rage_already_there() -> None:
    world, hero, _ = duel()
    rage = rager(world, hero, RageRider)
    rage.enter().execute(rng=ScriptedRng([]))
    assert RIDDEN == [(RageRider.ID, True, True)]


def test_a_rider_does_not_run_when_the_rage_is_extended() -> None:
    world, hero, _ = duel()
    rage = rager(world, hero, RageRider)
    rage.enter().execute(rng=ScriptedRng([]))
    hero.economy.grant(ActionCost.BONUS_ACTION)
    rage.enter().execute(rng=ScriptedRng([]))
    assert len(RIDDEN) == 1


def test_riders_ride_in_attachment_order_even_before_the_feature_they_ride() -> None:
    world, hero, _ = duel()
    hero.attach(SecondRageRider(hero))
    rage = rager(world, hero, RageRider)
    rage.enter().execute(rng=ScriptedRng([]))
    assert [ridden[0] for ridden in RIDDEN] == [SecondRageRider.ID, RageRider.ID]


def test_a_follow_up_a_rider_asks_for_happens() -> None:
    world, hero, _ = duel()
    rage = rager(world, hero, SecondRageRider)
    rage.enter().execute(rng=ScriptedRng([]))
    assert hero.temp_hp == 5


def test_a_rider_adds_to_no_other_command() -> None:
    world, hero, (foe,) = duel()
    rager(world, hero, RageRider)
    Dodge(hero).execute(rng=ScriptedRng([]))
    hero.economy.grant(ActionCost.ACTION)
    strike(world, hero, foe)
    assert RIDDEN == []


def test_a_rider_rides_a_subclass_of_the_command_too() -> None:
    world, hero, _ = duel()
    rage = rager(world, hero, RageRider)
    FreeRage(hero, rage).execute(rng=ScriptedRng([]))
    assert RIDDEN == [(RageRider.ID, True, False)]
    # Its cost is its own: the Bonus Action is still in hand.
    assert (hero.economy.actions, hero.economy.bonus_actions) == (1, 1)


def test_ids_are_a_command_s_own_and_its_parents() -> None:
    assert {"barbarian.rage"} == EnterRage.IDS
    assert {"barbarian.rage", FreeRage.ID} == FreeRage.IDS


def test_the_policy_s_choice_reaches_the_rider() -> None:
    build = load(
        features=[Rage.ID, RageRider.ID, SecondRageRider.ID],
        apl=[{"action": Rage.ID, "with": {"aspect": "eagle"}}, ATTACK_ROW],
    )
    _, character = _turn(build)
    assert RageRider.CHOSEN == [{"aspect": "eagle"}]
    assert character.temp_hp == 5


def test_a_ridden_command_in_no_encounter_raises() -> None:
    hero = creature("hero", strength=16, ac=None)
    rage = Rage(hero, tables=TABLES)
    hero.attach(rage)
    hero.attach(RageRider(hero))
    hero.economy.turn_started(30)
    with pytest.raises(EngineAssemblyError, match=r"barbarian\.rage"):
        rage.enter().execute(rng=ScriptedRng([]))


def test_an_unridden_command_in_no_encounter_does_not() -> None:
    hero = creature("hero", strength=16, ac=None)
    rage = Rage(hero, tables=TABLES)
    hero.attach(rage)
    hero.economy.turn_started(30)
    rage.enter().execute(rng=ScriptedRng([]))
    assert raging(hero)


def test_a_rider_with_nothing_to_ride_is_refused_at_load() -> None:
    with pytest.raises(BuildError, match="never_offered"):
        load(features=[Rage.ID, RidesNothing.ID])
    with pytest.raises(BuildError, match=r"barbarian\.rage"):
        load(features=[RageRider.ID], apl=[ATTACK_ROW])


def test_a_rider_may_be_named_before_the_feature_it_rides() -> None:
    build = load(features=[RageRider.ID, Rage.ID])
    assert build.features == (RageRider, Rage)


def test_a_rider_that_adds_nothing_says_so() -> None:
    class Idle(Rider):
        __slots__ = ()

        ID = "test.choices_idle"
        RIDES: ClassVar[tuple[str, ...]] = ("barbarian.rage",)

    world, hero, _ = duel()
    rage = rager(world, hero)
    hero.attach(Idle(hero))
    with pytest.raises(NotImplementedError):
        rage.enter().execute(rng=ScriptedRng([]))


# --- One Command folded into another -------------------------------------------


def test_a_folded_dash_and_disengage_cost_nothing() -> None:
    """30 feet and the Dash's 30; the Rage's Bonus Action is all that is
    spent."""
    world, hero, _ = duel()
    rage = rager(world, hero, EagleRider)
    rage.enter().execute(rng=ScriptedRng([]))
    economy = hero.economy
    assert (economy.actions, economy.bonus_actions, economy.reactions) == (1, 0, 1)
    assert economy.movement_ft == 60
    assert disengaged(hero)


def test_a_command_folds_with_no_action_left() -> None:
    world, hero, _ = duel()
    hero.economy.spend(ActionCost.ACTION)
    rage = rager(world, hero, EagleRider)
    rage.enter().execute(rng=ScriptedRng([]))
    assert hero.economy.actions == 0
    assert hero.economy.movement_ft == 60


def test_a_command_that_cannot_be_done_folds_to_none() -> None:
    """An attack at 10 feet, out of the greatsword's reach."""
    world, hero, (_, far) = duel(foes=2)
    host = Dodge(hero)
    assert host.fold(Attack(hero, far, world=world), rng=ScriptedRng([])) is None
    assert far.hp == 60


def test_a_fold_returns_what_the_command_does() -> None:
    world, hero, (foe,) = duel()
    result = Dodge(hero).fold(Attack(hero, foe, world=world), rng=ScriptedRng(HIT))
    assert result is not None
    assert foe.hp == 60 - 10
    assert (hero.economy.actions, hero.economy.attacks) == (1, 0)


def test_a_downed_actor_folds_nothing() -> None:
    world, hero, _ = duel()
    host = Dodge(hero)
    hero.die()
    assert host.fold(Dash(hero), rng=ScriptedRng([])) is None
    assert hero.economy.movement_ft == 30


def test_a_rage_is_offered_beside_its_rider_once() -> None:
    world, hero, _ = duel()
    rager(world, hero, RageRider, SecondRageRider)
    assert [o.ID for o in offers(world, hero)].count(Rage.ID) == 1
