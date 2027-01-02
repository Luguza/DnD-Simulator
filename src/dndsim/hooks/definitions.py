"""The 60 hooks: the closed list every feature plugs into.

Each constant is the `HookSpec` the engine dispatches on (`dispatch(ON_HIT, ctx)`);
feature authors write the name (`@hook("on_hit")`). A reaction with no hook here
is a `NEEDS_HOOK` (ROADMAP § Standing rules). The scope of each hook, and the
four `SELF`/`TARGET` pairs, are `docs/decisions.md` § w0e; who an `on_observed_*`
hook reaches is § w3w; the list itself is DESIGN.md § The closed hook list.
"""

from typing import Final

from dndsim.hooks.registry import HookGroup, HookSpec, Scope, define_hook

__all__ = [
    "ON_ABILITY_CHECK",
    "ON_ACTION",
    "ON_ACTION_TAKEN",
    "ON_ATTACK_RESOLVED",
    "ON_ATTACK_ROLLED",
    "ON_CAST_SPELL",
    "ON_CHECK_RESOLVED",
    "ON_CONCENTRATION_CHECK",
    "ON_CONCENTRATION_START",
    "ON_CONDITION_GAINED",
    "ON_CONDITION_LOST",
    "ON_DAMAGE_ROLL",
    "ON_DAMAGE_ROLLED",
    "ON_DAMAGE_TAKEN",
    "ON_DEATH_SAVE",
    "ON_DECLARE_ATTACK",
    "ON_EFFECT_APPLIED",
    "ON_EFFECT_EXPIRED",
    "ON_ENCOUNTER_END",
    "ON_ENCOUNTER_START",
    "ON_ENTER_RADIUS",
    "ON_FORCED_SAVE",
    "ON_HEAL",
    "ON_HEALING_GIVEN",
    "ON_HIT",
    "ON_HIT_TAKEN",
    "ON_INCOMING_ATTACK_DECLARED",
    "ON_INCOMING_DAMAGE",
    "ON_INITIATIVE_ROLL",
    "ON_KILL",
    "ON_LEAVE_REACH",
    "ON_LONG_REST",
    "ON_MISS",
    "ON_MOVE",
    "ON_OBSERVED_ACTION",
    "ON_OBSERVED_ATTACK_DECLARED",
    "ON_OBSERVED_ATTACK_RESOLVED",
    "ON_OBSERVED_ATTACK_ROLLED",
    "ON_OBSERVED_CAST",
    "ON_OBSERVED_DAMAGE",
    "ON_OBSERVED_DROP",
    "ON_OBSERVED_HIT",
    "ON_OBSERVED_MISS",
    "ON_OBSERVED_TEST",
    "ON_OBSERVED_TEST_RESOLVED",
    "ON_OBSERVED_TURN_END",
    "ON_OBSERVED_TURN_START",
    "ON_REDUCED_TO_ZERO",
    "ON_RESOURCE_SPENT",
    "ON_ROUND_END",
    "ON_ROUND_START",
    "ON_SAVE_RESOLVED",
    "ON_SAVING_THROW",
    "ON_SHORT_REST",
    "ON_SPELL_DAMAGE_ROLL",
    "ON_SPELL_DAMAGE_ROLLED",
    "ON_STABILIZE",
    "ON_TEMP_HP_GAINED",
    "ON_TURN_END",
    "ON_TURN_START",
]

# --- Timeline (11) -----------------------------------------------------------

ON_ENCOUNTER_START: Final[HookSpec] = define_hook(
    "on_encounter_start",
    scope=Scope.GLOBAL,
    group=HookGroup.TIMELINE,
    context="EncounterContext",
    summary="Combat begins, before initiative is rolled.",
)
ON_ENCOUNTER_END: Final[HookSpec] = define_hook(
    "on_encounter_end",
    scope=Scope.GLOBAL,
    group=HookGroup.TIMELINE,
    context="EncounterContext",
    summary="Combat ends; the last place to observe state before it is torn down.",
)
ON_INITIATIVE_ROLL: Final[HookSpec] = define_hook(
    "on_initiative_roll",
    scope=Scope.SELF,
    group=HookGroup.TIMELINE,
    context="InitiativeContext",
    summary="The owner rolls initiative (Feral Instinct, Alert, Uncanny Metabolism).",
)
ON_ROUND_START: Final[HookSpec] = define_hook(
    "on_round_start",
    scope=Scope.GLOBAL,
    group=HookGroup.TIMELINE,
    context="RoundContext",
    summary="A round begins, before the first creature's turn.",
)
ON_ROUND_END: Final[HookSpec] = define_hook(
    "on_round_end",
    scope=Scope.GLOBAL,
    group=HookGroup.TIMELINE,
    context="RoundContext",
    summary="A round ends, after the last creature's turn.",
)
ON_TURN_START: Final[HookSpec] = define_hook(
    "on_turn_start",
    scope=Scope.SELF,
    group=HookGroup.TIMELINE,
    context="TurnContext",
    summary="The owner's turn begins.",
)
ON_TURN_END: Final[HookSpec] = define_hook(
    "on_turn_end",
    scope=Scope.SELF,
    group=HookGroup.TIMELINE,
    context="TurnContext",
    summary="The owner's turn ends.",
)
ON_SHORT_REST: Final[HookSpec] = define_hook(
    "on_short_rest",
    scope=Scope.SELF,
    group=HookGroup.TIMELINE,
    context="RestContext",
    summary="The owner takes a short rest (hit dice, Song of Rest, recharges).",
)
ON_LONG_REST: Final[HookSpec] = define_hook(
    "on_long_rest",
    scope=Scope.SELF,
    group=HookGroup.TIMELINE,
    context="RestContext",
    summary="The owner takes a long rest.",
)
ON_OBSERVED_TURN_START: Final[HookSpec] = define_hook(
    "on_observed_turn_start",
    scope=Scope.OBSERVER,
    group=HookGroup.TIMELINE,
    context="TurnContext",
    summary="Another creature's turn begins (Branches of the Tree).",
)
ON_OBSERVED_TURN_END: Final[HookSpec] = define_hook(
    "on_observed_turn_end",
    scope=Scope.OBSERVER,
    group=HookGroup.TIMELINE,
    context="TurnContext",
    summary="Another creature's turn ends (Inspiring Movement).",
)

# --- Attack (12) -------------------------------------------------------------

ON_DECLARE_ATTACK: Final[HookSpec] = define_hook(
    "on_declare_attack",
    scope=Scope.SELF,
    group=HookGroup.ATTACK,
    context="AttackDeclaredContext",
    summary="The owner declares an attack, before the roll (Reckless Attack).",
)
ON_INCOMING_ATTACK_DECLARED: Final[HookSpec] = define_hook(
    "on_incoming_attack_declared",
    scope=Scope.TARGET,
    group=HookGroup.ATTACK,
    context="AttackDeclaredContext",
    summary="The owner is attacked, before the roll (Shield, cover, Dodge).",
)
ON_ATTACK_ROLLED: Final[HookSpec] = define_hook(
    "on_attack_rolled",
    scope=Scope.SELF,
    group=HookGroup.ATTACK,
    context="AttackRollContext",
    summary="The owner's attack roll is made but not yet compared to AC "
    "(a rerolled natural 1).",
)
ON_HIT: Final[HookSpec] = define_hook(
    "on_hit",
    scope=Scope.SELF,
    group=HookGroup.ATTACK,
    context="HitContext",
    summary="The owner's attack hits (Sneak Attack, Divine Smite, masteries).",
)
ON_HIT_TAKEN: Final[HookSpec] = define_hook(
    "on_hit_taken",
    scope=Scope.TARGET,
    group=HookGroup.ATTACK,
    context="HitContext",
    summary="The owner is hit, before the attacker's on_hit, and may turn it "
    "into a miss (Defensive Duelist).",
)
ON_MISS: Final[HookSpec] = define_hook(
    "on_miss",
    scope=Scope.SELF,
    group=HookGroup.ATTACK,
    context="MissContext",
    summary="The owner's attack misses, and may be turned into a hit (Graze, "
    "Precision Attack).",
)
ON_ATTACK_RESOLVED: Final[HookSpec] = define_hook(
    "on_attack_resolved",
    scope=Scope.SELF,
    group=HookGroup.ATTACK,
    context="AttackResolvedContext",
    summary="The owner's attack is over, hit or miss; the place to spend or count.",
)
ON_OBSERVED_ATTACK_DECLARED: Final[HookSpec] = define_hook(
    "on_observed_attack_declared",
    scope=Scope.OBSERVER,
    group=HookGroup.ATTACK,
    context="AttackDeclaredContext",
    summary="An attack between two other creatures is declared, before the roll"
    " (Protection).",
)
ON_OBSERVED_ATTACK_ROLLED: Final[HookSpec] = define_hook(
    "on_observed_attack_rolled",
    scope=Scope.OBSERVER,
    group=HookGroup.ATTACK,
    context="AttackRollContext",
    summary="Another creature's attack roll is made, the owner's attacker's "
    "too, and not yet compared to AC (Bend Luck).",
)
ON_OBSERVED_HIT: Final[HookSpec] = define_hook(
    "on_observed_hit",
    scope=Scope.OBSERVER,
    group=HookGroup.ATTACK,
    context="HitContext",
    summary="Another creature is hit by a third, and the hit may be turned into"
    " a miss (Glorious Defense).",
)
ON_OBSERVED_MISS: Final[HookSpec] = define_hook(
    "on_observed_miss",
    scope=Scope.OBSERVER,
    group=HookGroup.ATTACK,
    context="MissContext",
    summary="Another creature's attack misses, the owner or a third, and may be"
    " turned into a hit (Guided Strike).",
)
ON_OBSERVED_ATTACK_RESOLVED: Final[HookSpec] = define_hook(
    "on_observed_attack_resolved",
    scope=Scope.OBSERVER,
    group=HookGroup.ATTACK,
    context="AttackResolvedContext",
    summary="Another creature's attack is over, against the owner or a third "
    "(Riposte, Sentinel).",
)

# --- Damage (10) -------------------------------------------------------------

ON_DAMAGE_ROLL: Final[HookSpec] = define_hook(
    "on_damage_roll",
    scope=Scope.SELF,
    group=HookGroup.DAMAGE,
    context="DamageRollContext",
    summary="The owner rolls damage (Rage damage, Great Weapon Fighting).",
)
ON_DAMAGE_ROLLED: Final[HookSpec] = define_hook(
    "on_damage_rolled",
    scope=Scope.SELF,
    group=HookGroup.DAMAGE,
    context="DamageRolledContext",
    summary="The dice of the owner's hit are rolled, and can still be rerolled "
    "(Piercer, Savage Attacker).",
)
ON_INCOMING_DAMAGE: Final[HookSpec] = define_hook(
    "on_incoming_damage",
    scope=Scope.TARGET,
    group=HookGroup.DAMAGE,
    context="IncomingDamageContext",
    summary="The owner is about to take damage (Uncanny Dodge, resistance grants).",
)
ON_DAMAGE_TAKEN: Final[HookSpec] = define_hook(
    "on_damage_taken",
    scope=Scope.TARGET,
    group=HookGroup.DAMAGE,
    context="DamageTakenContext",
    summary="The owner has taken damage, after the resolution order ran.",
)
ON_REDUCED_TO_ZERO: Final[HookSpec] = define_hook(
    "on_reduced_to_zero",
    scope=Scope.TARGET,
    group=HookGroup.DAMAGE,
    context="ReducedToZeroContext",
    summary="The owner drops to 0 hit points (Relentless Endurance, Undead Fortitude).",
)
ON_KILL: Final[HookSpec] = define_hook(
    "on_kill",
    scope=Scope.SELF,
    group=HookGroup.DAMAGE,
    context="KillContext",
    summary="The owner drops a creature to 0 (Great Weapon Master's extra attack).",
)
ON_SPELL_DAMAGE_ROLL: Final[HookSpec] = define_hook(
    "on_spell_damage_roll",
    scope=Scope.SELF,
    group=HookGroup.DAMAGE,
    context="SpellDamageRollContext",
    summary="The owner rolls a spell's damage, before the dice (Elemental Affinity).",
)
ON_SPELL_DAMAGE_ROLLED: Final[HookSpec] = define_hook(
    "on_spell_damage_rolled",
    scope=Scope.SELF,
    group=HookGroup.DAMAGE,
    context="SpellDamageRolledContext",
    summary="The dice of the owner's spell are rolled, and can still be "
    "rerolled (Empowered Spell).",
)
ON_OBSERVED_DAMAGE: Final[HookSpec] = define_hook(
    "on_observed_damage",
    scope=Scope.OBSERVER,
    group=HookGroup.DAMAGE,
    context="IncomingDamageContext",
    summary="Another creature is about to take damage, from the owner or anyone"
    " else (Interception, Projected Ward).",
)
ON_OBSERVED_DROP: Final[HookSpec] = define_hook(
    "on_observed_drop",
    scope=Scope.OBSERVER,
    group=HookGroup.DAMAGE,
    context="ReducedToZeroContext",
    summary="Another creature drops to 0 hit points (Dark One's Blessing).",
)

# --- Healing & dying (5) ----------------------------------------------------
# `on_heal` is the recipient's hook and `on_healing_given` the healer's
# (`docs/decisions.md` § w0e, § w3w).

ON_HEAL: Final[HookSpec] = define_hook(
    "on_heal",
    scope=Scope.TARGET,
    group=HookGroup.HEALING_AND_DYING,
    context="HealContext",
    summary="The owner regains hit points (Second Wind, hit dice, Cure Wounds).",
)
ON_TEMP_HP_GAINED: Final[HookSpec] = define_hook(
    "on_temp_hp_gained",
    scope=Scope.TARGET,
    group=HookGroup.HEALING_AND_DYING,
    context="TempHpContext",
    summary="The owner gains temporary hit points, the one step of the damage "
    "order nothing else can observe.",
)
ON_DEATH_SAVE: Final[HookSpec] = define_hook(
    "on_death_save",
    scope=Scope.SELF,
    group=HookGroup.HEALING_AND_DYING,
    context="DeathSaveContext",
    summary="The owner rolls a death saving throw.",
)
ON_STABILIZE: Final[HookSpec] = define_hook(
    "on_stabilize",
    scope=Scope.SELF,
    group=HookGroup.HEALING_AND_DYING,
    context="StabilizeContext",
    summary="The owner stops dying without regaining hit points.",
)
ON_HEALING_GIVEN: Final[HookSpec] = define_hook(
    "on_healing_given",
    scope=Scope.SELF,
    group=HookGroup.HEALING_AND_DYING,
    context="HealContext",
    summary="The owner restores hit points to a creature, itself included "
    "(Disciple of Life, Supreme Healing).",
)

# --- Checks & saves (7) -----------------------------------------------------

ON_ABILITY_CHECK: Final[HookSpec] = define_hook(
    "on_ability_check",
    scope=Scope.SELF,
    group=HookGroup.CHECKS_AND_SAVES,
    context="AbilityCheckContext",
    summary="The owner makes an ability check (Reliable Talent, Jack of All Trades).",
)
ON_CHECK_RESOLVED: Final[HookSpec] = define_hook(
    "on_check_resolved",
    scope=Scope.SELF,
    group=HookGroup.CHECKS_AND_SAVES,
    context="CheckResolvedContext",
    summary="The owner's ability check or Initiative is rolled, and can still "
    "change (Tactical Mind, Stroke of Luck).",
)
ON_FORCED_SAVE: Final[HookSpec] = define_hook(
    "on_forced_save",
    scope=Scope.SELF,
    group=HookGroup.CHECKS_AND_SAVES,
    context="ForcedSaveContext",
    summary="The owner forces another creature to save; the DC's side of the roll.",
)
ON_SAVING_THROW: Final[HookSpec] = define_hook(
    "on_saving_throw",
    scope=Scope.TARGET,
    group=HookGroup.CHECKS_AND_SAVES,
    context="SavingThrowContext",
    summary="The owner rolls a saving throw (Danger Sense, Aura of Protection).",
)
ON_SAVE_RESOLVED: Final[HookSpec] = define_hook(
    "on_save_resolved",
    scope=Scope.TARGET,
    group=HookGroup.CHECKS_AND_SAVES,
    context="SaveResolvedContext",
    summary="The owner's save, a death save included, is rolled, and can still "
    "change (Indomitable, Legendary Resistance, Evasion).",
)
ON_OBSERVED_TEST: Final[HookSpec] = define_hook(
    "on_observed_test",
    scope=Scope.OBSERVER,
    group=HookGroup.CHECKS_AND_SAVES,
    context="CreatureTestContext",
    summary="Another creature is about to make a D20 Test other than an attack "
    "roll (Restore Balance, Cosmic Omen).",
)
ON_OBSERVED_TEST_RESOLVED: Final[HookSpec] = define_hook(
    "on_observed_test_resolved",
    scope=Scope.OBSERVER,
    group=HookGroup.CHECKS_AND_SAVES,
    context="D20ResolvedContext",
    summary="Another creature's D20 Test other than an attack roll is rolled, "
    "and can still change (Bend Luck, Boon of Fate).",
)

# --- Casting (4) ------------------------------------------------------------

ON_CAST_SPELL: Final[HookSpec] = define_hook(
    "on_cast_spell",
    scope=Scope.SELF,
    group=HookGroup.CASTING,
    context="CastSpellContext",
    summary="The owner casts a spell (metamagic, Potent Spellcasting).",
)
ON_CONCENTRATION_START: Final[HookSpec] = define_hook(
    "on_concentration_start",
    scope=Scope.SELF,
    group=HookGroup.CASTING,
    context="ConcentrationContext",
    summary="The owner begins concentrating, dropping whatever it concentrated on.",
)
ON_CONCENTRATION_CHECK: Final[HookSpec] = define_hook(
    "on_concentration_check",
    scope=Scope.SELF,
    group=HookGroup.CASTING,
    context="ConcentrationCheckContext",
    summary="The owner rolls to maintain concentration (War Caster).",
)
ON_OBSERVED_CAST: Final[HookSpec] = define_hook(
    "on_observed_cast",
    scope=Scope.OBSERVER,
    group=HookGroup.CASTING,
    context="CastSpellContext",
    summary="Another creature casts a spell (Spell Thief).",
)

# --- Effects (4) ------------------------------------------------------------

ON_CONDITION_GAINED: Final[HookSpec] = define_hook(
    "on_condition_gained",
    scope=Scope.SELF,
    group=HookGroup.EFFECTS,
    context="ConditionContext",
    summary="The owner gains a condition.",
)
ON_CONDITION_LOST: Final[HookSpec] = define_hook(
    "on_condition_lost",
    scope=Scope.SELF,
    group=HookGroup.EFFECTS,
    context="ConditionContext",
    summary="The owner loses a condition.",
)
ON_EFFECT_APPLIED: Final[HookSpec] = define_hook(
    "on_effect_applied",
    scope=Scope.SELF,
    group=HookGroup.EFFECTS,
    context="EffectContext",
    summary="An effect is attached to the owner (Rage extending rather than stacking).",
)
ON_EFFECT_EXPIRED: Final[HookSpec] = define_hook(
    "on_effect_expired",
    scope=Scope.SELF,
    group=HookGroup.EFFECTS,
    context="EffectContext",
    summary="An effect on the owner reaches its expiry or runs out of charges.",
)

# --- Movement & resources (7) -----------------------------------------------


ON_MOVE: Final[HookSpec] = define_hook(
    "on_move",
    scope=Scope.SELF,
    group=HookGroup.MOVEMENT_AND_RESOURCES,
    context="MoveContext",
    summary="The owner moves along a resolved route (Charger, Mobile, Cunning Action).",
)
ON_LEAVE_REACH: Final[HookSpec] = define_hook(
    "on_leave_reach",
    scope=Scope.OBSERVER,
    group=HookGroup.MOVEMENT_AND_RESOURCES,
    context="LeaveReachContext",
    summary="A creature leaves the owner's reach, or a handler asks for an "
    "Opportunity Attack against it.",
)
ON_RESOURCE_SPENT: Final[HookSpec] = define_hook(
    "on_resource_spent",
    scope=Scope.SELF,
    group=HookGroup.MOVEMENT_AND_RESOURCES,
    context="ResourceSpentContext",
    summary="The owner spends a resource (a slot, a rage, a superiority die).",
)
ON_ACTION: Final[HookSpec] = define_hook(
    "on_action",
    scope=Scope.SELF,
    group=HookGroup.MOVEMENT_AND_RESOURCES,
    context="ActionContext",
    summary="The owner is about to take an action, Bonus Action or Reaction, "
    "which a veto refuses (Daze, Charger).",
)
ON_ACTION_TAKEN: Final[HookSpec] = define_hook(
    "on_action_taken",
    scope=Scope.SELF,
    group=HookGroup.MOVEMENT_AND_RESOURCES,
    context="ActionContext",
    summary="The owner has taken an action, Bonus Action or Reaction (Boon of "
    "the Night Spirit).",
)
ON_OBSERVED_ACTION: Final[HookSpec] = define_hook(
    "on_observed_action",
    scope=Scope.OBSERVER,
    group=HookGroup.MOVEMENT_AND_RESOURCES,
    context="ActionContext",
    summary="Another creature has taken an action, Bonus Action or Reaction "
    "(Sentinel).",
)
ON_ENTER_RADIUS: Final[HookSpec] = define_hook(
    "on_enter_radius",
    scope=Scope.OBSERVER,
    group=HookGroup.MOVEMENT_AND_RESOURCES,
    context="EnterRadiusContext",
    summary="A creature has come within a radius the source sets (Polearm "
    "Master, Aura of Alacrity).",
)
