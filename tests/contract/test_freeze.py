"""The freeze: the hook registry and the perturbation vocabulary, held to the
copies written here (`docs/decisions.md` § w3f).

A change to either fails this file until its copy is changed too, which is a
deliberate core change and never part of a content batch.
"""

from dataclasses import fields
from typing import Final

from dndsim.features.perturbation import (
    DEFENSIVE_KEYS,
    OFFENSIVE_KEYS,
    STRUCTURAL_FIELDS,
    Perturbation,
)
from dndsim.hooks.registry import all_hooks

# name, scope, group, context
FROZEN_HOOKS: Final = """
on_encounter_start global timeline EncounterContext
on_encounter_end global timeline EncounterContext
on_initiative_roll self timeline InitiativeContext
on_round_start global timeline RoundContext
on_round_end global timeline RoundContext
on_turn_start self timeline TurnContext
on_turn_end self timeline TurnContext
on_short_rest self timeline RestContext
on_long_rest self timeline RestContext
on_observed_turn_start observer timeline TurnContext
on_observed_turn_end observer timeline TurnContext
on_declare_attack self attack AttackDeclaredContext
on_incoming_attack_declared target attack AttackDeclaredContext
on_attack_rolled self attack AttackRollContext
on_hit self attack HitContext
on_hit_taken target attack HitContext
on_miss self attack MissContext
on_attack_resolved self attack AttackResolvedContext
on_observed_attack_declared observer attack AttackDeclaredContext
on_observed_attack_rolled observer attack AttackRollContext
on_observed_hit observer attack HitContext
on_observed_miss observer attack MissContext
on_observed_attack_resolved observer attack AttackResolvedContext
on_damage_roll self damage DamageRollContext
on_damage_rolled self damage DamageRolledContext
on_incoming_damage target damage IncomingDamageContext
on_damage_taken target damage DamageTakenContext
on_reduced_to_zero target damage ReducedToZeroContext
on_kill self damage KillContext
on_spell_damage_roll self damage SpellDamageRollContext
on_spell_damage_rolled self damage SpellDamageRolledContext
on_observed_damage observer damage IncomingDamageContext
on_observed_drop observer damage ReducedToZeroContext
on_heal target healing_and_dying HealContext
on_temp_hp_gained target healing_and_dying TempHpContext
on_death_save self healing_and_dying DeathSaveContext
on_stabilize self healing_and_dying StabilizeContext
on_healing_given self healing_and_dying HealContext
on_ability_check self checks_and_saves AbilityCheckContext
on_check_resolved self checks_and_saves CheckResolvedContext
on_forced_save self checks_and_saves ForcedSaveContext
on_saving_throw target checks_and_saves SavingThrowContext
on_save_resolved target checks_and_saves SaveResolvedContext
on_observed_test observer checks_and_saves CreatureTestContext
on_observed_test_resolved observer checks_and_saves D20ResolvedContext
on_cast_spell self casting CastSpellContext
on_concentration_start self casting ConcentrationContext
on_concentration_check self casting ConcentrationCheckContext
on_observed_cast observer casting CastSpellContext
on_condition_gained self effects ConditionContext
on_condition_lost self effects ConditionContext
on_effect_applied self effects EffectContext
on_effect_expired self effects EffectContext
on_move self movement_and_resources MoveContext
on_leave_reach observer movement_and_resources LeaveReachContext
on_resource_spent self movement_and_resources ResourceSpentContext
on_action self movement_and_resources ActionContext
on_action_taken self movement_and_resources ActionContext
on_observed_action observer movement_and_resources ActionContext
on_enter_radius observer movement_and_resources EnterRadiusContext
"""

FROZEN_OFFENSIVE: Final = (
    "to_hit",
    "advantage",
    "damage_per_hit",
    "extra_attacks",
    "crit_range",
)

FROZEN_DEFENSIVE: Final = (
    "target_ac",
    "target_save",
    "advantage_against",
    "their_disadvantage",
    "damage_taken",
    "action_denied",
    "speed",
)

FROZEN_STRUCTURE: Final = (
    "targets",
    "max_targets",
    "duration",
    "concentration",
    "save",
    "repeat",
    "ends_on_damage",
)


def test_the_hook_registry_is_frozen() -> None:
    registered = [
        f"{spec.name} {spec.scope.value} {spec.group.value} {spec.context}"
        for spec in all_hooks()
    ]
    assert registered == FROZEN_HOOKS.split("\n")[1:-1]


def test_the_perturbation_vocabulary_is_frozen() -> None:
    assert OFFENSIVE_KEYS == FROZEN_OFFENSIVE
    assert DEFENSIVE_KEYS == FROZEN_DEFENSIVE
    assert STRUCTURAL_FIELDS == FROZEN_STRUCTURE
    assert [field.name for field in fields(Perturbation)] == [
        *FROZEN_OFFENSIVE,
        *FROZEN_DEFENSIVE,
        *FROZEN_STRUCTURE,
    ]
