"""The hooks of a cast and of a spell's damage, dispatched by hand: `w5a` is
what casts.

Sources: ROADMAP `w3w` (`SPELLDMG`, `OBS-CAST`, #45); `docs/hooks.md`
`CastSpellContext`, `SpellDamageRollContext`; XPHB (2024) Rules Glossary
"Charmed"; Sorcerer "Empowered Spell", "Elemental Affinity".
"""

from dataclasses import dataclass
from typing import Any, Final

import pytest

from dndsim.conditions.charmed import Charmed
from dndsim.core.errors import FeatureContractError
from dndsim.creatures.creature import Creature
from dndsim.engine.observers import observe
from dndsim.engine.saves import force_save
from dndsim.hooks.contexts import (
    Amount,
    CastSpellContext,
    DamageBag,
    DealDamage,
    ForceSave,
    SpellDamageRollContext,
    SpellDamageRolledContext,
)
from dndsim.hooks.definitions import (
    ON_CAST_SPELL,
    ON_OBSERVED_CAST,
    ON_SPELL_DAMAGE_ROLL,
    ON_SPELL_DAMAGE_ROLLED,
)
from dndsim.hooks.registry import Phase
from dndsim.rules.enums import Ability, DamageShare, DamageType, SaveOutcome
from observer_fixtures import Act, Fight, listen

DEX: Final = Ability.DEXTERITY
FIRE: Final = DamageType.FIRE
COLD: Final = DamageType.COLD


@dataclass(frozen=True)
class Burst:
    name: str = "burst"
    level: int = 1


def cast_at(fight: Fight, *targets: Creature) -> CastSpellContext:
    ctx = CastSpellContext(
        caster=fight.hero, spell=Burst(), slot_level=1, chosen=targets
    )
    fight.hero.dispatch(ON_CAST_SPELL, ctx)
    observe(ON_OBSERVED_CAST, ctx, fight.hero)
    return ctx


def test_a_charmed_caster_spares_its_charmer_alone() -> None:
    fight = Fight()
    fight.hero.effects.apply(Charmed(fight.hero, caster=fight.foe))
    ctx = cast_at(fight, fight.near, fight.foe, fight.far)
    assert ctx.targets == (fight.near, fight.far)
    assert ctx.chosen == (fight.near, fight.foe, fight.far)
    assert len(ctx.dropped_by) == 1
    assert not ctx.vetoed


def test_a_charmed_caster_may_cast_at_anyone_else() -> None:
    fight = Fight()
    fight.hero.effects.apply(Charmed(fight.hero, caster=fight.foe))
    ctx = cast_at(fight, fight.near, fight.far)
    assert ctx.targets == (fight.near, fight.far)
    assert ctx.dropped_by == ()


def test_a_charmed_caster_with_no_other_target_has_none() -> None:
    fight = Fight()
    fight.hero.effects.apply(Charmed(fight.hero, caster=fight.foe))
    assert cast_at(fight, fight.foe).targets == ()


def test_an_observer_takes_a_target_out() -> None:
    fight = Fight()
    listen(
        fight.far, "on_observed_cast", lambda ctx: ctx.drop_target(fight.foe, "thief")
    )
    assert cast_at(fight, fight.foe, fight.near).targets == (fight.near,)


def test_an_observer_vetoes_a_cast() -> None:
    fight = Fight()
    heard: list[object] = []
    listen(
        fight.near, "on_observed_cast", lambda ctx: ctx.veto("no"), phase=Phase.EARLY
    )
    listen(fight.far, "on_observed_cast", heard.append)
    assert cast_at(fight, fight.foe).vetoed
    assert heard == []


def test_a_creature_the_spell_was_not_cast_at_cannot_be_dropped() -> None:
    fight = Fight()
    listen(fight.hero, "on_cast_spell", lambda ctx: ctx.drop_target(fight.far, "no"))
    with pytest.raises(ValueError, match="far"):
        cast_at(fight, fight.foe)


def damage(fight: Fight) -> dict[DamageType, int]:
    """2d6 + 1 Fire at the foe and the far one, rolled between the caster's
    hooks."""
    bag = DamageBag()
    fields: dict[str, Any] = {
        "caster": fight.hero,
        "spell": Burst(),
        "slot_level": 1,
        "targets": (fight.foe, fight.far),
    }
    ctx = SpellDamageRollContext(damage=bag, **fields)
    ctx.stamp("engine.spell", None)
    bag.add(dice="2d6", flat=1, damage_type=FIRE)
    ctx.stamp(None, None)
    fight.hero.dispatch(ON_SPELL_DAMAGE_ROLL, ctx)
    ctx.close()
    thrown = bag.throw(fight.rng, critical=False)
    fight.hero.dispatch(
        ON_SPELL_DAMAGE_ROLLED, SpellDamageRolledContext(thrown=thrown, **fields)
    )
    return thrown.amounts()


def _reroll_ones(ctx: Any) -> None:
    for die in ctx.thrown.dice:
        if die.face == 1:
            ctx.thrown.reroll(die)


@pytest.mark.parametrize(
    ("event", "act", "faces", "amounts"),
    [
        pytest.param(
            "on_spell_damage_roll", lambda ctx: None, (1, 4), {FIRE: 6}, id="2d6 + 1"
        ),
        pytest.param(
            "on_spell_damage_roll",
            lambda ctx: ctx.damage.add(flat=3, damage_type=FIRE),
            (1, 4),
            {FIRE: 9},
            id="and 3",
        ),
        pytest.param(
            "on_spell_damage_roll",
            lambda ctx: ctx.damage.maximise_dice(),
            (),
            {FIRE: 13},
            id="6 + 6 + 1",
        ),
        pytest.param(
            "on_spell_damage_roll",
            lambda ctx: ctx.damage.retype(COLD, ctx.damage.parts[0]),
            (1, 4),
            {COLD: 6},
            id="as Cold",
        ),
        pytest.param(
            "on_spell_damage_rolled",
            _reroll_ones,
            (1, 4, 5),
            {FIRE: 10},
            id="the 1 again, 5 + 4 + 1",
        ),
    ],
)
def test_what_a_caster_makes_of_its_damage(
    event: str,
    act: Act,
    faces: tuple[int, ...],
    amounts: dict[DamageType, int],
) -> None:
    fight = Fight(*faces)
    listen(fight.hero, event, act)
    listen(fight.foe, event, lambda ctx: pytest.fail("not the caster's"))
    assert damage(fight) == amounts
    assert fight.rng.exhausted


def test_a_charmed_creatures_breath_spares_its_charmer() -> None:
    """The review of #134: an ability that is no spell. The charmer rolls
    nothing, and the 9 of the ally beside it fails DC 15."""
    fight = Fight(9)
    fight.hero.effects.apply(Charmed(fight.hero, caster=fight.foe))
    targets = (fight.foe, fight.near)
    spared, burned = force_save(
        fight.hero, targets, ability=DEX, dc=15, rng=fight.rng, halves_damage=True
    )
    assert (spared.targeted, spared.damage_share) == (False, DamageShare.NONE)
    assert (burned.targeted, burned.damage_share) == (True, DamageShare.ALL)


@pytest.mark.parametrize("second", ["foe", "far"])
def test_two_charms_take_each_charmer_out_once(second: str) -> None:
    """Two by the foe, or one by the foe and one by the far. Whoever is not a
    charmer rolls a 9 against DC 15."""
    fight = Fight(*(9, 9) if second == "foe" else (9,))
    charmers = (fight.foe, getattr(fight, second))
    for charmer in charmers:
        fight.hero.effects.apply(Charmed(fight.hero, caster=charmer))
    targets = (fight.foe, fight.near, fight.far)
    others = tuple(each for each in targets if each not in charmers)

    assert cast_at(fight, *targets).targets == others
    results = force_save(
        fight.hero, targets, ability=DEX, dc=15, rng=fight.rng, damaging=True
    )
    assert [each.targeted for each in results] == [each in others for each in targets]
    assert fight.rng.exhausted


def test_a_charmed_creature_may_still_shove_its_charmer() -> None:
    fight = Fight(9)
    fight.hero.effects.apply(Charmed(fight.hero, caster=fight.foe))
    (result,) = force_save(fight.hero, (fight.foe,), ability=DEX, dc=15, rng=fight.rng)
    assert result.targeted
    assert result.outcome is SaveOutcome.FAILURE


def test_a_target_taken_out_of_a_follow_ups_save_has_no_consequence() -> None:
    """Neither the failure's nor the success's: it was never targeted."""
    fight = Fight()
    listen(
        fight.hero,
        "on_forced_save",
        lambda ctx: ctx.drop_target(fight.foe, "spared"),
    )
    hurt = (DealDamage(fight.foe, Amount(flat=5), FIRE, by=fight.hero),)
    with fight.world.aftermath:
        fight.world.aftermath.ask(
            "test.rider",
            ForceSave(
                (fight.foe,),
                DEX,
                15,
                by=fight.hero,
                on_failure=lambda _: hurt,
                on_success=lambda _: hurt,
                damaging=True,
            ),
        )
    assert fight.foe.hp == fight.foe.max_hp


def _rider(fight: Fight, *, damaging: bool) -> None:
    """The hero's save against the foe: 10 fire on a failure, 5 on a success."""

    def burn(amount: int) -> tuple[DealDamage]:
        return (DealDamage(fight.foe, Amount(flat=amount), FIRE, by=fight.hero),)

    with fight.world.aftermath:
        fight.world.aftermath.ask(
            "test.rider",
            ForceSave(
                (fight.foe,),
                DEX,
                15,
                by=fight.hero,
                on_failure=lambda _: burn(10),
                on_success=lambda _: burn(5),
                damaging=damaging,
            ),
        )


def test_a_charmed_creatures_damaging_follow_up_spares_its_charmer() -> None:
    """The review of #134: nothing rolled, and no damage."""
    fight = Fight()
    fight.hero.effects.apply(Charmed(fight.hero, caster=fight.foe))
    _rider(fight, damaging=True)
    assert fight.foe.hp == fight.foe.max_hp


def test_a_follow_ups_save_that_deals_damage_has_to_say_so() -> None:
    with pytest.raises(FeatureContractError, match="damaging=True"):
        _rider(Fight(9), damaging=False)


def test_damage_that_targets_nobody_still_reaches_the_charmer() -> None:
    """`Charmed.APPROXIMATED`: retaliation is not told from an ability."""
    fight = Fight()
    fight.hero.effects.apply(Charmed(fight.hero, caster=fight.foe))
    with fight.world.aftermath:
        fight.world.aftermath.ask(
            "test.thorns",
            DealDamage(fight.foe, Amount(flat=10), FIRE, by=fight.hero),
        )
    assert fight.foe.hp == fight.foe.max_hp - 10
    assert any("on its own" in entry for entry in Charmed.APPROXIMATED)
