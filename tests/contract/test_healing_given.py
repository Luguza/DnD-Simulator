"""`on_healing_given`: the healer's side of healing, before the recipient's.

The hero (initiative 20) heals the foe; both have 60 hit points at most. Sources:
ROADMAP `w3w` (#17); `docs/hooks.md` `HealContext`; XPHB (2024) "Damage and
Healing" -> Healing; "Disciple of Life", "Supreme Healing".
"""

from dataclasses import dataclass
from typing import Any

import pytest

from dndsim.creatures.creature import Creature
from dndsim.engine.healing import HEAL, heal
from dndsim.hooks.contexts import Amount, Combatant, Heal, Spell
from dndsim.hooks.decorator import R
from dndsim.hooks.registry import Phase
from observer_fixtures import Act, Fight, ask, listen


@dataclass(frozen=True)
class Cure:
    """Cure Wounds."""

    name: str = "cure wounds"
    level: int = 1


def heard(fight: Fight) -> list[tuple[str, str, Combatant | None]]:
    """Notes `(whose hook, hook, healer)` from here on."""
    notes: list[tuple[str, str, Combatant | None]] = []

    def note(one: Creature, event: str) -> Act:
        def act(ctx: Any) -> R:
            notes.append((one.name, event, ctx.healer))
            return R.SKIPPED

        return act

    for one in fight.everyone:
        for event in ("on_healing_given", "on_heal"):
            listen(one, event, note(one, event))
    return notes


def test_the_healer_is_asked_before_who_it_heals() -> None:
    fight = Fight()
    fight.foe.hp = 10
    notes = heard(fight)
    assert heal(fight.foe, rng=fight.rng, flat=5, healer=fight.hero) == 5
    assert notes == [
        ("hero", "on_healing_given", fight.hero),
        ("foe", "on_heal", fight.hero),
    ]


def test_a_creature_that_heals_itself_is_its_healer() -> None:
    fight = Fight()
    fight.foe.hp = 10
    notes = heard(fight)
    heal(fight.foe, rng=fight.rng, flat=5, healer=fight.foe)
    assert notes == [
        ("foe", "on_healing_given", fight.foe),
        ("foe", "on_heal", fight.foe),
    ]


def test_healing_nobody_gives() -> None:
    fight = Fight()
    fight.foe.hp = 10
    notes = heard(fight)
    heal(fight.foe, rng=fight.rng, flat=5)
    assert notes == [("foe", "on_heal", None)]


def test_a_follow_up_heals_as_its_healer() -> None:
    fight = Fight(3)
    notes = heard(fight)
    listen(fight.hero, "on_attack_resolved", ask(Heal(fight.foe, Amount(flat=5), None)))
    listen(
        fight.hero,
        "on_attack_resolved",
        ask(Heal(fight.foe, Amount(flat=5), fight.near)),
    )
    fight.foe.hp = 10
    fight.swing()
    assert fight.foe.hp == 20
    assert notes == [
        ("foe", "on_heal", None),
        ("near", "on_healing_given", fight.near),
        ("foe", "on_heal", fight.near),
    ]


@pytest.mark.parametrize(
    ("act", "faces", "regained"),
    [
        pytest.param(lambda ctx: None, (1, 2), 6, id="2d8 + 3"),
        pytest.param(lambda ctx: ctx.healing.floor_dice(4), (1, 6), 13, id="4 + 6 + 3"),
        pytest.param(
            lambda ctx: ctx.healing.reroll_dice(1),
            (1, 5, 6),
            14,
            id="5 + 6 + 3",
        ),
        pytest.param(lambda ctx: ctx.healing.maximise_dice(), (), 19, id="8 + 8 + 3"),
        pytest.param(
            lambda ctx: ctx.healing.add(flat=2 + ctx.slot_level),
            (1, 2),
            9,
            id="and 3",
        ),
    ],
)
def test_what_the_healer_makes_of_its_dice(
    act: Act, faces: tuple[int, ...], regained: int
) -> None:
    fight = Fight(*faces)
    fight.foe.hp = 10
    listen(fight.hero, "on_healing_given", act)
    assert (
        heal(
            fight.foe,
            rng=fight.rng,
            dice="2d8",
            flat=3,
            healer=fight.hero,
            spell=Cure(),
            slot_level=1,
        )
        == regained
    )
    assert fight.foe.hp == 10 + regained
    assert fight.records(HEAL) == [(HEAL, "hero", "foe", regained)]
    assert fight.rng.exhausted


@pytest.mark.parametrize(("spell", "slot_level"), [(Cure(), 3), (None, None)])
def test_both_are_told_the_spell_and_its_slot(
    spell: Spell | None, slot_level: int | None
) -> None:
    fight = Fight()
    fight.foe.hp = 10
    seen: list[tuple[Spell | None, int | None]] = []
    listen(
        fight.hero,
        "on_healing_given",
        lambda ctx: seen.append((ctx.spell, ctx.slot_level)),
    )
    listen(fight.foe, "on_heal", lambda ctx: seen.append((ctx.spell, ctx.slot_level)))
    heal(
        fight.foe,
        rng=fight.rng,
        flat=5,
        healer=fight.hero,
        spell=spell,
        slot_level=slot_level,
    )
    assert seen == [(spell, slot_level)] * 2


def test_healing_the_healer_vetoes_does_not_happen() -> None:
    fight = Fight()
    fight.foe.hp = 10
    notes: list[object] = []
    listen(
        fight.hero, "on_healing_given", lambda ctx: ctx.veto("no"), phase=Phase.EARLY
    )
    listen(fight.foe, "on_heal", notes.append)
    assert heal(fight.foe, rng=fight.rng, flat=5, healer=fight.hero) == 0
    assert (fight.foe.hp, notes) == (10, [])


def test_the_dead_are_not_healed() -> None:
    fight = Fight()
    fight.foe.hp = 0
    fight.foe.die()
    notes = heard(fight)
    assert heal(fight.foe, rng=fight.rng, flat=5, healer=fight.hero) == 0
    assert notes == []
