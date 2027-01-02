# Feature to hook map

Which hook each XPHB feature plugs into, and what the closed registry
([`hooks.md`](hooks.md)) cannot yet give it: the paper pass (`ROADMAP.md`
`w3e`; why it is shaped so, and what it decided, `docs/decisions.md` § w3e).
`w3p`–`w3w` closed the gaps a W3 row owned; a W4 task packet cites the rows of
its batch.

It covers the 706 class, subclass and optional features, feats, weapon
masteries and species traits, a Giant Ancestry's six boons among them, at every
level: 539 matter in a fight and have 868 rows, and 167 are excluded, each with
its reason. 170 of the 539 need nothing that is missing; 369 have at least one gap.

- **One row per hook a feature needs**, the one that matters most first. A
  feature printed at several levels under one name is one feature.
- `hook` is a name from `hooks.md`, or `command` (a Command the feature offers),
  `build` (settled when the character is built) or `none` (no hook exists).
- `resource` is the pool or the action cost spent; `once_per` is a
  `core.timeline.Reset`: `turn` is any turn, `own_turn` the owner's. Where the
  rule says "on your turn" the handler also asks `self.creature.on_own_turn`; where it says
  "until the start of your next turn" it does not.
- `gap_kind` is **additive** (a new hook) or **structural** (a missing context
  field or mutator, or a hook at the wrong point), or both; `gap` names the
  codes defined in § Gaps. A code written `#n` is `ROADMAP.md` § The W0 debt
  register's row.
- Hooks and gaps are read off the rules text, not off an implementation: a row
  is where an author starts, and the quoted `SOURCE_REF` is what they answer to.
- `phase` is `late` where the handler spends something on the result of a roll
  already thrown, or raises its total, and a free bonus could still change it;
  and where its condition is the Advantage or Disadvantage other handlers give. A type, a factor, a floor, a rule
  for the dice or a forbidden Advantage holds whatever runs after it, and is
  `normal`.
- A hook a feature reads only to work round a gap gets no row, since closing the
  gap removes it, as closing `#89` did Uncanny Dodge's `on_hit_taken`.

## Gaps

| gap | kind | features | goes to | what was missing | what an author writes |
|---|---|---|---|---|---|
| OBS-ATTACK | additive | 20 | w3w | another creature's attack, miss, hit or damage, or a miss against the owner | `on_observed_attack_declared`, `on_observed_attack_rolled`, `on_observed_hit`, `on_observed_miss`, `on_observed_damage`, `on_observed_attack_resolved`. Each hands out the owner's own context and mutators; the rolled, miss and resolved ones reach the creature attacked too, which is how it answers a miss against it |
| SPELLDMG | additive | 18 | w3w, dispatched by w5a | the caster's side of a spell's damage; `on_damage_roll` is an attack's | `on_spell_damage_roll` to add with `ctx.damage.add()`, `on_spell_damage_rolled` to reroll. Neither fires until there is a spell engine |
| OBS-TEST | additive | 14 | w3w | another creature's check, save or death save, or its drop to 0 | `on_observed_test` before the roll and `on_observed_test_resolved` after it, for a check, a save or a death save; narrow the kind with `isinstance()`. A drop to 0 is `on_observed_drop`, with `ctx.prevent()` |
| ON-ACTION | additive | 7 | w3w | a creature taking an action, Bonus Action or Reaction: which one, and refusing it | `on_action`, where an `EARLY` handler's `ctx.veto()` refuses it; `on_action_taken` and `on_observed_action` once it is done. Which one is `ctx.kind`, `ctx.cost` and `ctx.action` |
| #17 | additive | 3 | w3w | the healer's side of `on_heal` | `on_healing_given`, with the rules for the dice on `ctx.healing`: `ctx.healing.maximise_dice()`, `ctx.healing.reroll_dice()` |
| #22 | additive | 2 | w3w | a creature entering the owner's reach, or an aura's radius | `on_enter_radius`, on a source that overrides `radius_ft` |
| OBS-TURN | additive | 2 | w3w | another creature's turn starting or ending | `on_observed_turn_start`, `on_observed_turn_end` |
| OBS-CAST | additive | 1 | w3w, dispatched by w5a | another creature casting | `on_observed_cast`, which does not fire until there is a spell engine |
| FOLLOW | structural | 96 | w3t, a cast's by w5a | a handler cannot start a follow-up on its event: force a save, deal separate damage, heal, give another creature temporary hit points, move someone, make an attack | `ctx.follow_up()` with `DealDamage`, `Heal`, `GiveTempHp`, `GiveEffect`, `Push`, `Pull`, `Teleport`, `MakeAttack`, `MakeOpportunityAttack`, `MoveUpTo`, `Kill` or `ForceSave`, whose `on_failure` and `on_success` return more of them; it happens once the event is over. `MakeOpportunityAttack` takes the Reaction and asks the policy itself, and `MakeAttack` does neither. `MoveUpTo` is "you can move up to half your Speed without provoking Opportunity Attacks", on anybody's turn. Feet for the rest of the turn are no follow-up: `self.creature.economy.grant_movement()` |
| #90 | structural | 57 | w3p | who stands near whom, and on which side | `ctx.defender.within(10)`, then `is_ally_of()` or `is_enemy_of()` of `self.owner`; `distance_to()` for one creature. An aura is an `Effect` each creature it can reach carries from `on_encounter_start`, whose handlers skip while its `caster` is too far |
| #92 | structural | 52 | w3u | which option, or how much, the policy chose for a gated handler | a `Param` in `PARAMS`, read in the gated handler as `ctx.choices` and in a Command as `self.choices` |
| DUR | structural | 48 | w3v (debt #16) | a duration counted in rounds or minutes | `Duration.rounds()`, `Duration.minutes()`; a save that ends it is `RepeatSave`, passed as `repeat_save` |
| D20 | structural | 35 | w3r | a d20 already rolled cannot be rerolled, replaced, floored or added to, nor its outcome turned, except by `ctx.succeed()` | `ctx.roll.reroll()`, `ctx.roll.replace()`, `ctx.roll.floor()`, `ctx.roll.add()`, `ctx.roll.subtract()` at `on_attack_rolled`, `on_hit_taken`, `on_miss`, `on_save_resolved` or `on_check_resolved`; the outcome itself is `ctx.make_hit()`, `ctx.make_miss()`, `ctx.succeed()`, `ctx.fail()`. AC raised after a hit is `ctx.roll.subtract()` |
| #39 | structural | 34 | w3p | who can see whom | `self.creature.can_see()`. For the Hide action see HIDE |
| ACTION | structural | 31 | w3u, a cast's by w5a | an action or spell replaced, folded into another, or its cost changed | a subclass of the Command with its own `ID` and `COST` for another price; `ATTACKS` and `ONCE_PER_ATTACK_ACTION` for one that replaces attacks; `fold()` for one carried out inside another; `economy.grant()` with `barred` for an extra action |
| RESTORE | structural | 31 | w3t | giving back an expended use or slot outside a rest | `self.creature.resources.restore()`, and `self.creature.resources.spells.restore()` for a slot |
| SPELLINFO | structural | 31 | w5a | the cast's school, damage type, casting time, duration, range, targets: to read, and for metamagic to change | - |
| SPEED | structural | 28 | w3v, jumps and height excepted (§ w3v) | Speed raised, or a movement rule changed, mid-fight | on an `Effect`: `speed_change_ft`, `fly_speed_ft`, `swim_speed_ft`, `MOVEMENT_RULES`, `SPEED_ZERO`, `SPEED_HALVED`, `SPEED_DOUBLED`, `FLIES_TIMES_SPEED`. A jump and height are not there: `NEEDS_HOOK` |
| WEAPON | structural | 26 | w3q | a fact about the attack: thrown or melee, two-handed grip, spell attack, part of the Attack action, Opportunity Attack, the Light property's extra attack | on `ctx.attack`, or on `ctx` itself at the declaration: `ranged`, `thrown`, `attack_action`, `opportunity`, `light`, `spell`; the grip is `ctx.weapon.two_handed` |
| COMBATANT | structural | 22 | w3p | another creature's size, type, AC, level, conditions | on the other creature, as `ctx.defender.size`: `size`, `creature_type`, `armour_class`, `level`, `conditions`, `has_condition()`, `has_taken_turn` |
| SAVEWHY | structural | 22 | w3q | what a save or check is against: a condition, a spell, an effect | `ctx.against.conditions`, `ctx.against.effect`, `ctx.against.spell` |
| LIGHT | structural | 20 | declare | Bright Light, Dim Light and Darkness | - |
| COMPANION | structural | 15 | declare | another creature joins the fight or is commanded | - |
| #40 | structural | 13 | w3q | a hit cannot be made critical, and no attack context carries the distance | `ctx.make_critical()` at `on_declare_attack` or `on_incoming_attack_declared`; `ctx.attack.distance_ft` |
| DICE | structural | 13 | w3s | a damage or healing die cannot be rerolled, floored or maximised | `ctx.damage.reroll_dice()`, `ctx.damage.floor_dice()`, `ctx.damage.maximise_dice()` before the throw; `ctx.thrown.reroll()`, `ctx.thrown.roll_twice()` at `on_damage_rolled`; the same three rules on `ctx.healing` |
| RIDER | structural | 12 | w3u | a feature cannot add to another feature's Command ("when you activate your Rage, ...") | `RIDES` names the Command and `ride()` adds to it, with `command.fold()` or `referee.ask()`; the policy's choice is `command.choices` |
| BAG | structural | 11 | w3s | a part already in the damage bag cannot be retyped, replaced or multiplied, nor a die added that a Critical Hit leaves single | `ctx.damage.retype()`, `ctx.damage.replace()`, `ctx.damage.multiply()`; a die that stays single is `ctx.damage.add()` with `doubles=False` |
| #89 | structural | 11 | w3q | the attack's ability, its Advantage, and that damage came from a hit | `ctx.attack.ability`, `ctx.attack.had_advantage`, `ctx.attack.had_disadvantage`; at `on_incoming_damage`, `ctx.is_hit` |
| FORM | structural | 10 | declare | the stat block changes mid-fight | - |
| ADV | structural | 7 | w3r | Advantage and Disadvantage can only be added: neither forgone, forbidden, nor one source of it removed; and `on_forced_save` can add none | `ctx.forbid_advantage()`, `ctx.forbid_disadvantage()`, `ctx.ignore_advantage()`, `ctx.ignore_disadvantage()`; at `on_forced_save`, `ctx.grant_advantage()` and `ctx.impose_disadvantage()` take the target too |
| PLACED | structural | 7 | declare | a movable thing or lasting area on the grid that is not a creature | - |
| ROLL | structural | 8 | w3t | a handler cannot roll a die and read it | `ctx.roll_dice()` |
| HALFSAVE | structural | 6 | w3r | a save does not say it halves damage, and no result can change the fraction | `ctx.halves_damage`; at `on_save_resolved`, `ctx.take_none_on_success()` and `ctx.take_half_on_failure()` |
| PIERCE | structural | 5 | w3s | damage cannot ignore Resistance or Immunity | `ctx.damage.ignore_resistance()`, `ctx.damage.ignore_immunity()` |
| ABSORB | structural | 2 | w3s | a pool that absorbs damage after Resistance, as temporary hit points do, but is not them | a `ResourceSpec` with `absorbs=True`, offered at `on_incoming_damage` or `on_observed_damage` with `ctx.absorb()` |
| #100 | structural | 2 | w3w | a saving throw answered while the event it decides is still open | `ctx.roll_save()`, which answers at once |
| #49 | structural | 2 | w3v | an immunity does not suppress a condition already held | `suppresses()` on the `Effect` that gives the immunity, and an `EARLY` veto at `on_effect_applied` for a new one |
| GRANT | structural | 2 | declare | an effect offering another creature a Command | - |
| MASTERY | structural | 2 | w3q | a mastery swapped or added for one attack | `ctx.swap_mastery()`, `ctx.add_mastery()` at `on_declare_attack` |
| ORIGIN | structural | 2 | w5a | a spell cast from a space other than the caster's | - |
| PREVENT-HP | structural | 2 | w3s | `prevent()` leaves 1 hit point and takes no other number | `ctx.prevent()` with `hit_points` |
| REACH | structural | 2 | w3v | reach lengthened mid-fight | `reach_bonus_ft()` on an `Effect` |
| TOOL | structural | 7 | declare | a tool carried, proficiency with one, and a check that uses one | - |
| VULN | structural | 1 | declare | damage that Vulnerability does not double | - |
| HIDE | structural | 3 | declare | the Hide action | - |
| OBJECT | structural | 3 | declare | the Utilize action, and an object, lock, trap or pocket on the field | - |
| BEHAVIOUR | structural | 1 | declare | an effect dictating how a creature spends its turn | - |
| BY-TYPE | structural | 1 | declare | damage taken split by type | - |
| CHECK-ABILITY | structural | 1 | declare | a check made with another ability | - |
| #23 | structural | 1 | w3s | a reduction limited to certain damage types | `ctx.reduce()` with `types` |
| #37 | structural | 1 | w3r | a save cannot be made to fail | `ctx.fail()` at `on_save_resolved` |
| #45 | structural | 1 | w3w | a cast cannot drop or refuse one target | `ctx.drop_target()` at `on_cast_spell` or `on_forced_save` |
| DISPEL | structural | 1 | w5a | an effect does not record the spell, or the level, that made it | - |
| EXTRA-TURN | structural | 1 | declare | one creature seated twice in a round | - |
| NO-DISARM | structural | 1 | declare | a held weapon that cannot be taken | - |
| AGAIN | structural | 1 | declare | a policy reading that a Command which costs no action was taken this turn | - |
| DECLARED-AC | structural | 1 | declare | the bonus an effect gives to Armor Class only as its owner is attacked, for a roll made against another | - |
| OFF-BOARD | structural | 1 | declare | a creature leaving the grid and returning | - |
| SEAT-SWAP | structural | 1 | declare | two creatures exchanging Initiative | - |
| COVER | structural | 1 | declare | Half, Three-Quarters and Total Cover | - |
| IMPROVISED | structural | 1 | declare | an improvised weapon | - |
| SQUARE | structural | 10 | declare | a creature moved to a square the policy chooses, and not straight away or straight closer | - |
| STRAIGHT | structural | 1 | declare | a straight line off the eight directions of the grid | - |
| SWAP | structural | 1 | declare | a weapon drawn or stowed that says which weapons it is for | - |
| MASTERY-LATE | structural | 1 | declare | a mastery property added once the attack has hit | - |
| TERRAIN | structural | 4 | declare | a wall to climb, water to swim in and stone to stand on | - |
| UNSEEN-DISADVANTAGE | structural | 2 | declare | one side of a declaration that knows the Advantage or Disadvantage the other, or an onlooker, is about to give | - |
| ANY-DIE | structural | 3 | declare | a die just thrown that no hook hands out: of healing, of Temporary Hit Points, of a reduction, or added to a D20 Test | - |
| PLAYER | structural | 3 | declare | whether another creature is a player character | - |
| CRIT-WEAPON | structural | 2 | declare | a wider range for Critical Hits limited to weapons and Unarmed Strikes | - |
| SOCIAL | structural | 1 | declare | a voice or a hand imitated, and anyone to be taken in by it | - |
| STEPS | structural | 1 | declare | a choice made between two attacks of one Command, once the first has landed | - |
| DAYS | structural | 2 | declare | hours or days that pass | - |
| DEALT | structural | 4 | declare | damage added to an attack on condition that the attack deals some | - |
| WEIGHT | structural | 1 | declare | what is carried and worn has a weight, and a creature a limit to it | - |
| REROLLED | structural | 1 | declare | whose reroll the d20 now showing came from | - |
| #124 | structural | 1 | w4g | an ally's policy may name only what its own features provide, so what another creature gives it has no id there | - |
| #125 | structural | 1 | w6a | who spends Hit Point Dice in a Short Rest, and how many | - |
| UNASKED | structural | 2 | declare | a choice made where no policy is asked: by a handler without a gate, or before a Command is offered | - |
| OWN-ROLL | structural | 1 | declare | a damage roll of one's own that is neither an attack's hit nor a spell's | - |
| SPELL-LIST | structural | 1 | w5a | prepared spells changed mid-fight | - |

`goes to` is the `ROADMAP.md` row that closes the gap. Every `w3` row it names is
`done`, so its codes are closed, and the last column is the call that answers each;
[`hooks.md`](hooks.md) has its signature and the hooks it is offered at. The note on
a feature's row below was written while its gaps were open: where the note says
something cannot be done and the code is closed, it can. A `w5a` code waits for the
spell engine. `declare` means the feature ships with a `NEEDS_HOOK` or
`APPROXIMATED` entry until a task of its own builds the missing part; the next
section says why.

## Declared gaps

| gap | why nothing in W3 builds it |
|---|---|
| LIGHT | the field is lit evenly: a light level for each square, and a policy that seeks the dark, would serve these features alone |
| COMPANION | a second creature needs a stat block, which `w7b` imports, and a policy of its own |
| FORM | the Beast stat blocks are `w7b`'s (debt #70), which gives Wild Shape its forms. Large Form waits on none of them: what it lacks is a size that changes in a fight, for one feature |
| PLACED | seven features; they need a store of lasting areas on the grid, which no W3 row was given |
| GRANT | two features; a Command belongs to the creature whose feature offers it |
| TOOL | nothing in a fight makes a check with a tool; a kit the text asks for is taken as carried, which is an `APPROXIMATED` entry |
| HIDE | the field is open and evenly lit, so nobody on it is Heavily Obscured or behind cover, which the action asks for (`docs/questions.md` #55). Only a Halfling behind a larger creature could take it |
| OBJECT | three features, Fast Hands, Telekinetic Movement and Healer, whose Utilize action is an action of its own; no object is on the field, and magic items are out of scope |
| BEHAVIOUR | one feature, Turn Undead's flight; the policy chooses every turn, and an effect that overrides it is a second policy |
| BY-TYPE | one feature, Thought Shield's reflected damage |
| CHECK-ABILITY | one feature, on checks a fight seldom asks for |
| EXTRA-TURN | one feature, in the first round alone; the turn loop seats a creature once |
| NO-DISARM | one feature; no foe disarms, since Disarming Attack is a Battle Master's |
| AGAIN | one feature, Bait and Switch; it costs no action, so a policy that cannot read that it was used would switch until the dice are gone |
| DECLARED-AC | one feature, Sweeping Attack, against a second creature whose Armor Class an effect raises |
| OFF-BOARD | one feature; every query over the encounter assumes a creature has a square |
| SEAT-SWAP | one feature, one trade of Initiative before the first turn |
| VULN | one feature, Graze, against a creature with Vulnerability to the weapon's type; what is lost is the modifier once more on a miss |
| COVER | the field is open (`docs/questions.md` #12), so nothing on it gives cover for Sharpshooter to ignore |
| IMPROVISED | one clause, Tavern Brawler's; no improvised weapon is imported, and nobody would choose one |
| SQUARE | ten features, Cloud's Jaunt, Crusher, Branches of the Tree, Telekinetic Movement, Telekinetic Thrust, Psychic Teleportation, Heightened Focus, Improved Shadow Step, the point an Elemental Burst is centred on and Bait and Switch between two sizes; a `Param` names creatures and distances, and a square would need a policy that weighs each |
| STRAIGHT | one feature, Charger; each of the last two squares has to come 5 feet nearer, and may bend by 45 degrees |
| SWAP | one clause, Dual Wielder's; the economy counts swaps, and a second comes after each attack that allows one |
| MASTERY-LATE | one feature, Battering Roots; the property is chosen before the roll, and does nothing on a miss |
| TERRAIN | three features, Aspect of the Wilds, Stride of the Elements and Stonecunning; the field is open and dry, and not said to be stone (`docs/questions.md` #69) |
| ANY-DIE | three features, all through Heroic Inspiration, which goes on a missed attack or a failed save before it goes on one of these |
| PLAYER | the same three; a second Heroic Inspiration is lost instead of given to an ally |
| CRIT-WEAPON | two features, Improved and Superior Critical, for a Champion with an attack spell from a feat or a species |
| SOCIAL | one clause, Infiltration Expertise's Masterful Mimicry; nobody in a fight listens to a voice or reads a hand. A feature that is nothing else is in § Excluded |
| STEPS | one feature, Flurry of Blows, with the third strike Heightened Focus gives it; a policy chooses once for a Command, and whatever a strike can no longer do becomes damage to an enemy in reach |
| DAYS | two clauses, Self-Restoration's and how long Chef's treats take and keep; no fight lasts for hours |
| UNASKED | two features, Inspiring Leader in a party of more than six, and Telekinetic on an ally with no enemy within 30 feet |
| OWN-ROLL | one feature, Poisoner, with a Breath Weapon or another feature that deals Poison damage of its own |
| DEALT | four features, Hand of Harm, Fire's Burn, Frost's Chill and Celestial Revelation; the damage follows the attack's, and only what halves or reduces one attack, or a Concentration, tells the two apart |
| WEIGHT | one clause, Powerful Build's; a build's equipment is checked by hands and not by pounds |
| REROLLED | one feature, a Halfling's Luck, when another feature's reroll turns up a 1, and may not be rolled by Luck again |
| UNSEEN-DISADVANTAGE | two features, Brutal Strike, against a foe that takes the Dodge action or stands beside one with Protection, and Lucky, against one that is Restrained or Prone; what is lost is that turn's strike, or a Luck Point |

## What a hook hands out

The shape the pass was asked to confirm:

- **`Combatant`** was short of what riders ask of the other creature. Most of
  the `COMBATANT` rows want its **size** (every push and Prone rider); the rest
  want its creature type, AC, conditions, or whether it has had a turn. It now
  answers those, distance, side and sight (`docs/decisions.md` § w3p).
- **`Weapon`** lacked only its grip. What was missing is about the **attack**,
  listed under `WEAPON`, and every context of an attack now carries it
  (`docs/decisions.md` § w3q).
  An Unarmed Strike needs no new fact: it arrives as `creatures.stats`'s
  `UNARMED_STRIKE`. A spell attack does not exist yet; one will name its
  spell.
- **The contexts** end too early or carry too little: `#89` was three of them
  and `SAVEWHY` the save and check contexts, both closed by `w3q`; `HALFSAVE`
  was the two save contexts and `D20` every D20 Test, closed by `w3r`: a roll
  is changed through `ctx.roll`, and one thrown is met at `on_attack_rolled`,
  `on_miss`, `on_hit_taken`, `on_save_resolved` or `on_check_resolved`.
- **The damage** could only be added to. `BAG`, `DICE` and `PIERCE` are now
  mutators of `ctx.damage`, and dice already on the table are met at
  `on_damage_rolled`; `ABSORB`, `PREVENT-HP` and `#23` are the victim's, at
  `on_incoming_damage` and `on_reduced_to_zero` (`docs/decisions.md` § w3s).
- **Other creatures' events** are met at the `on_observed_*` hooks, which hand
  out the contexts and mutators of the owner's own; an action is met at
  `on_action` and `on_action_taken`, and a creature coming near at
  `on_enter_radius` (`docs/decisions.md` § w3w).

## Features

### barbarian

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| barbarian.rage | command | - | - | bonus_action+rage | - | high | structural | DUR | the 10-minute limit |
| barbarian.rage | on_incoming_damage | target | normal | - | - | high | - | - | - |
| barbarian.rage | on_damage_roll | self | normal | - | - | high | structural | #89 | Rage Damage needs the ability used; only the declared-attack context has it |
| barbarian.rage | on_saving_throw | target | normal | - | - | high | - | - | - |
| barbarian.rage | on_ability_check | self | normal | - | - | high | - | - | - |
| barbarian.rage | on_declare_attack | self | normal | - | - | medium | structural | #90 | extends the Rage on an attack roll; enemy or ally is not visible |
| barbarian.rage | on_forced_save | self | normal | - | - | medium | structural | #90 | extends the Rage on forcing a save; enemy or ally is not visible |
| barbarian.rage | on_cast_spell | self | early | - | - | high | - | - | - |
| barbarian.rage | on_concentration_start | self | early | - | - | medium | - | - | concentration already held is dropped by the Rage Command |
| barbarian.rage | on_condition_gained | self | normal | - | - | high | - | - | - |
| barbarian.unarmored_defense | build | - | - | - | - | high | - | - | - |
| barbarian.weapon_mastery | build | - | - | - | - | high | - | - | - |
| barbarian.danger_sense | on_saving_throw | target | normal | - | - | high | - | - | - |
| barbarian.reckless_attack | on_declare_attack | self | normal | - | own_turn | medium | - | - | gate at first attack roll of the turn; effect grants later Strength attacks Advantage |
| barbarian.reckless_attack | on_incoming_attack_declared | target | normal | - | - | high | - | - | - |
| barbarian.primal_knowledge | on_ability_check | self | normal | - | - | medium | structural | CHECK-ABILITY | check's ability cannot be changed to Strength; adding the modifier difference misses other Strength-check riders |
| barbarian.primal_knowledge | build | - | - | - | - | high | - | - | `extra_skill:` in a build |
| barbarian.extra_attack | build | - | - | - | - | high | - | - | - |
| barbarian.fast_movement | build | - | - | - | - | high | - | - | - |
| barbarian.feral_instinct | on_initiative_roll | self | normal | - | - | high | - | - | - |
| barbarian.instinctive_pounce | command | - | - | - | - | medium | structural | RIDER | movement granted inside the Rage Command, which must know the owner has this feature |
| barbarian.brutal_strike | on_hit | self | normal | - | own_turn | medium | structural | #92 FOLLOW | 1d10 is easy; effect option chosen is unknown, push 15 ft and own half-Speed move are follow-ups |
| barbarian.brutal_strike | on_declare_attack | self | late | - | own_turn | medium | structural | ADV UNSEEN-DISADVANTAGE | Advantage cannot be forgone, only cancelled by imposing Disadvantage; late sources can break it |
| barbarian.relentless_rage | on_reduced_to_zero | target | normal | relentless_rage | - | medium | structural | #100 PREVENT-HP | handler cannot roll the owner's Con save; prevent() leaves 1 HP, not twice level |
| barbarian.improved_brutal_strike | on_hit | self | normal | - | own_turn | high | structural | #92 | which two effect options were chosen is unknown to the handler |
| barbarian.improved_brutal_strike | on_saving_throw | target | normal | - | - | high | - | - | - |
| barbarian.improved_brutal_strike | on_leave_reach | observer | early | - | - | high | - | - | Staggering effect on the target vetoes its own Opportunity Attack |
| barbarian.improved_brutal_strike | on_incoming_attack_declared | target | normal | - | - | high | - | - | - |
| barbarian.persistent_rage | on_initiative_roll | self | normal | - | long_rest | medium | structural | RESTORE | regains all Rage uses at Initiative, gated by the policy |
| barbarian.persistent_rage | on_condition_gained | self | normal | - | - | medium | structural | DUR | Rage effect becomes indefinite and ends on Unconscious, not Incapacitated |
| barbarian.indomitable_might | on_save_resolved | target | normal | - | - | high | - | - | succeed() when the Strength score meets the DC |
| barbarian.indomitable_might | on_check_resolved | self | late | - | - | high | structural | D20 | check total cannot be seen or floored after the roll |
| barbarian.primal_champion | build | - | - | - | - | high | - | - | - |
| barbarian.berserker.frenzy | on_hit | self | normal | - | own_turn | high | structural | #89 | needs the ability used by the attack |
| barbarian.berserker.mindless_rage | on_effect_applied | self | early | - | - | high | structural | RIDER | the Rage Command removes the ones already held |
| barbarian.berserker.retaliation | on_damage_taken | target | normal | reaction | - | high | structural | FOLLOW #40 | makes a melee attack back; distance to the attacker unknown |
| barbarian.berserker.intimidating_presence | command | - | - | bonus_action+intimidating_presence | - | high | structural | DUR | Frightened lasts 1 minute with repeat saves; alternatively costs a rage |
| barbarian.wild_heart.rage_of_the_wilds | on_incoming_damage | target | normal | - | - | high | - | - | - |
| barbarian.wild_heart.rage_of_the_wilds | command | - | - | bonus_action | - | medium | structural | RIDER | Eagle Dash+Disengage; on activation it is folded into the Rage Command |
| barbarian.wild_heart.rage_of_the_wilds | on_incoming_attack_declared | target | normal | - | - | medium | structural | #90 | Wolf as an effect on each enemy; needs enemy's distance to the Barbarian and attacker's side |
| barbarian.wild_heart.aspect_of_the_wilds | build | - | - | - | - | high | structural | #39 LIGHT TERRAIN | Darkvision (Owl) is a build fact, but nothing reads it |
| barbarian.wild_heart.power_of_the_wilds | on_hit | self | normal | - | - | medium | structural | COMBATANT WEAPON | Ram: the target's size, and whether a Thrown weapon was used in melee |
| barbarian.wild_heart.power_of_the_wilds | on_declare_attack | self | normal | - | - | medium | structural | #90 COMBATANT | Lion as an effect on each enemy; needs its distance to the Barbarian, and whether the defender has Lion active |
| barbarian.wild_heart.power_of_the_wilds | command | - | - | - | - | medium | structural | SPEED | Falcon: Fly Speed gained with the Rage |
| barbarian.world_tree.vitality_of_the_tree | on_turn_start | self | normal | - | - | high | structural | FOLLOW #90 | rolls Temporary Hit Points for another creature within 10 feet |
| barbarian.world_tree.vitality_of_the_tree | command | - | - | - | - | medium | structural | RIDER | Vitality Surge given inside the Rage Command |
| barbarian.world_tree.vitality_of_the_tree | on_effect_expired | self | normal | - | - | medium | - | - | the source holds the other creature, as `Grappling` in `actions/unarmed.py` does, and ends it from here |
| barbarian.world_tree.branches_of_the_tree | none | - | - | reaction | - | high | additive+structural | OBS-TURN FOLLOW #90 SQUARE | no hook sees another creature's turn start; then a forced save and teleport within 30 feet |
| barbarian.world_tree.battering_roots | on_hit | self | normal | - | - | medium | structural | FOLLOW #92 MASTERY MASTERY-LATE | adds Push or Topple to the weapon's own mastery on this hit |
| barbarian.world_tree.battering_roots | on_turn_start | self | normal | - | - | medium | structural | REACH | reach cannot grow for the owner's turn only |
| barbarian.world_tree.travel_along_the_tree | command | - | - | bonus_action | - | medium | structural | RIDER | also free inside the Rage Command; long teleport's once-per-Rage budget lives on the Rage effect |
| barbarian.zealot.divine_fury | on_hit | self | normal | - | own_turn | high | structural | #92 | Necrotic or Radiant is chosen each time |
| barbarian.zealot.warrior_of_the_gods | command | - | - | bonus_action+warrior_of_the_gods | - | high | - | - | - |
| barbarian.zealot.fanatical_focus | on_save_resolved | target | late | fanatical_focus | - | high | structural | D20 | one reroll per active Rage, with a bonus |
| barbarian.zealot.zealous_presence | command | - | - | bonus_action+zealous_presence | - | high | - | - | - |
| barbarian.zealot.zealous_presence | on_declare_attack | self | normal | - | - | high | - | - | - |
| barbarian.zealot.zealous_presence | on_saving_throw | target | normal | - | - | high | - | - | - |
| barbarian.zealot.rage_of_the_gods | none | - | - | reaction+rage | - | high | additive+structural | OBS-TEST FOLLOW #90 PREVENT-HP | Revivification: another creature's drop to 0, setting its HP to Barbarian level |
| barbarian.zealot.rage_of_the_gods | on_incoming_damage | target | normal | - | - | high | - | - | - |
| barbarian.zealot.rage_of_the_gods | command | - | - | rage_of_the_gods | - | medium | structural | DUR SPEED RIDER | part of the Rage Command; 1-minute form with a Fly Speed |
| barbarian.zealot.rage_of_the_gods | on_reduced_to_zero | target | normal | - | - | medium | - | - | form ends at 0 HP; must not fire when another handler prevents the drop |

### bard

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| bard.bardic_inspiration | command | - | - | bonus_action+bardic_inspiration | - | high | - | - | - |
| bard.bardic_inspiration | on_save_resolved | target | late | - | - | high | structural | D20 | die is added to a failed save after the roll |
| bard.bardic_inspiration | on_miss | self | late | - | - | high | structural | D20 | die is added to a missed attack roll, may turn it to a hit |
| bard.bardic_inspiration | on_check_resolved | self | late | - | - | medium | structural | D20 | after the check has failed |
| bard.spellcasting | build | - | - | slot | - | high | - | - | - |
| bard.jack_of_all_trades | on_ability_check | self | normal | - | - | high | - | - | - |
| bard.font_of_inspiration | on_short_rest | self | normal | - | - | high | - | - | - |
| bard.font_of_inspiration | command | - | - | slot | - | high | structural | RESTORE | free option: a slot buys back one Bardic Inspiration use |
| bard.countercharm | none | - | - | reaction | - | high | additive+structural | OBS-TEST D20 SAVEWHY #90 | another creature within 30 ft failed; reroll with Advantage; must be against Charmed or Frightened |
| bard.countercharm | on_save_resolved | target | late | reaction | - | high | structural | D20 SAVEWHY | own failed save: reroll with Advantage; save does not name the condition |
| bard.magical_secrets | build | - | - | - | - | high | - | - | - |
| bard.superior_inspiration | on_initiative_roll | self | normal | - | - | high | structural | RESTORE | tops bardic_inspiration up to two |
| bard.words_of_creation | build | - | - | - | - | high | - | - | - |
| bard.words_of_creation | on_cast_spell | self | normal | - | - | medium | structural | SPELLINFO #90 | cannot add a second target; nor see who is within 10 ft of the first |
| bard.dance.agile_strikes | on_resource_spent | self | normal | - | - | high | structural | FOLLOW | makes an Unarmed Strike; context also does not say whether an action, Bonus Action or Reaction spent the die |
| bard.dance.bardic_damage | build | - | - | - | - | medium | - | - | assumes the unarmed profile (Dex, Bardic die) is fixed at construction |
| bard.dance.unarmored_defense | build | - | - | - | - | high | - | - | - |
| bard.dance.inspiring_movement | none | - | - | reaction+bardic_inspiration | - | high | additive+structural | OBS-TURN #90 #39 FOLLOW | no hook sees another creature's turn end; then moves owner and an ally (its Reaction) without provoking |
| bard.dance.tandem_footwork | on_encounter_start | global | normal | bardic_inspiration | - | medium | structural | #90 ROLL | cannot pick allies within 30 ft, nor roll one die and share its number |
| bard.dance.tandem_footwork | on_initiative_roll | self | normal | - | - | high | structural | ROLL | effect adds the bonus; every ally must get the same rolled number |
| bard.dance.leading_evasion | on_save_resolved | target | normal | - | - | high | structural | HALFSAVE | no mutator sets save-for-half damage to none on success, half on failure; context does not say it is save-for-half |
| bard.dance.leading_evasion | none | - | - | - | - | medium | additive+structural | OBS-TEST #90 HALFSAVE | shares it with creatures within 5 ft making the same save |
| bard.glamour.beguiling_magic | on_cast_spell | self | normal | - | long_rest | high | structural | SPELLINFO FOLLOW #92 DUR RESTORE | needs school; forces a Wisdom save; Charmed or Frightened chosen; use restored by a Bardic Inspiration; the repeat save is `RepeatSave`, already built |
| bard.glamour.beguiling_magic | build | - | - | - | - | high | - | - | - |
| bard.glamour.mantle_of_inspiration | command | - | - | bonus_action+bardic_inspiration | - | medium | - | - | assumes a Command may spend other creatures' Reactions to move them |
| bard.glamour.mantle_of_majesty | command | - | - | bonus_action | long_rest | medium | structural | ACTION DUR RESTORE | Command cast without a slot as Bonus Action for 1 minute; use restored by a level 3+ slot |
| bard.glamour.mantle_of_majesty | on_forced_save | self | normal | - | - | high | structural | #37 COMBATANT SAVEWHY | missing fact: target's Charmed condition and its source |
| bard.glamour.mantle_of_majesty | build | - | - | - | - | high | - | - | - |
| bard.glamour.unbreakable_majesty | command | - | - | bonus_action | short_rest | high | structural | DUR | 1 minute |
| bard.glamour.unbreakable_majesty | on_hit_taken | target | late | - | turn | high | structural | #100 D20 | forces attacker's save, then hit becomes miss; budget is once per turn per attacker, not overall |
| bard.glamour.unbreakable_majesty | on_condition_gained | self | normal | - | - | medium | - | - | ends the presence on Incapacitated |
| bard.lore.cutting_words | none | - | - | reaction+bardic_inspiration | - | high | additive+structural | OBS-ATTACK D20 #39 #90 | subtracts from another creature's successful attack roll or its damage roll within 60 ft |
| bard.lore.cutting_words | none | - | - | reaction+bardic_inspiration | - | high | additive+structural | OBS-TEST D20 #39 #90 | subtracts from another creature's successful ability check |
| bard.lore.magical_discoveries | build | - | - | - | - | high | - | - | - |
| bard.lore.peerless_skill | on_miss | self | late | bardic_inspiration | - | high | structural | D20 | added after the miss; die is kept if it still fails |
| bard.lore.peerless_skill | on_check_resolved | self | late | bardic_inspiration | - | medium | structural | D20 | after the check has failed |
| bard.valor.combat_inspiration | on_hit | self | normal | - | - | high | - | - | - |
| bard.valor.combat_inspiration | on_hit_taken | target | late | reaction | - | high | structural | D20 | die added to AC after the hit, may turn it to a miss |
| bard.valor.combat_inspiration | command | - | - | bonus_action+bardic_inspiration | - | high | - | - | - |
| bard.valor.martial_training | build | - | - | - | - | high | - | - | - |
| bard.valor.extra_attack | build | - | - | - | - | high | - | - | - |
| bard.valor.extra_attack | command | - | - | action | - | high | structural | ACTION | cantrip replaces one attack of the Attack action |
| bard.valor.battle_magic | command | - | - | bonus_action | - | high | - | - | - |
| bard.valor.battle_magic | on_cast_spell | self | normal | - | - | medium | structural | SPELLINFO | arms the Bonus Action; needs the spell's casting time |

### cleric

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| cleric.protector | build | - | - | - | - | high | - | - | - |
| cleric.spellcasting | build | - | - | slot | - | high | - | - | - |
| cleric.thaumaturge | build | - | - | - | - | high | - | - | - |
| cleric.channel_divinity | build | - | - | channel_divinity | - | high | - | - | - |
| cleric.divine_spark | command | - | - | channel_divinity+action | - | high | - | - | - |
| cleric.turn_undead | command | - | - | channel_divinity+action | - | medium | structural | DUR BEHAVIOUR | 1 minute can run out; target must spend its turns fleeing, which no effect can impose on a policy. Creature type read through World |
| cleric.turn_undead | on_damage_taken | target | normal | - | - | medium | - | - | On the turned creature: any damage ends the effect |
| cleric.turn_undead | on_condition_gained | self | normal | - | - | medium | - | - | the source holds the other creature, as `Grappling` in `actions/unarmed.py` does, and ends it from here |
| cleric.sear_undead | command | - | - | channel_divinity+action | - | medium | structural | RIDER | Rider inside Turn Undead's Command; damage must land before the effect, or it ends the turning |
| cleric.divine_strike | on_hit | self | normal | - | own_turn | high | structural | #92 | Player chooses Necrotic or Radiant; the gate only answers yes or no |
| cleric.potent_spellcasting | on_cast_spell | self | normal | - | - | medium | additive | SPELLDMG | Cast context has no damage bag; cantrip damage may be save-based or an attack |
| cleric.divine_intervention | command | - | - | divine_intervention+action | long_rest | medium | - | - | Casts any Cleric spell of level 5 or lower, unprepared and slotless, within its own Command |
| cleric.improved_blessed_strikes | on_hit | self | normal | - | own_turn | high | structural | #92 | Divine Strike 2d8; damage type is chosen on the hit |
| cleric.improved_blessed_strikes | on_cast_spell | self | normal | - | - | medium | additive+structural | SPELLDMG FOLLOW #92 | Temp HP to a chosen creature after a cantrip deals damage; cast context sees neither damage nor non-targets |
| cleric.greater_divine_intervention | command | - | - | divine_intervention+action | long_rest | medium | structural | RIDER | Adds Wish to the Divine Intervention Command; recharge then takes 2d4 Long Rests, not one |
| cleric.life.disciple_of_life | none | - | - | - | - | high | additive | #17 | Caster adds 2 + slot level to another creature's healing; new hook must carry spell and slot level |
| cleric.life.life_domain_spells | build | - | - | - | - | high | - | - | - |
| cleric.life.preserve_life | command | - | - | channel_divinity+action | - | high | - | - | - |
| cleric.life.blessed_healer | on_cast_spell | self | normal | - | - | medium | structural | FOLLOW SPELLINFO | Heals self after the spell; context does not say the spell healed others and fires at the cast |
| cleric.life.supreme_healing | none | - | - | - | - | high | additive+structural | #17 DICE | Healer maximises healing dice, for spells and Channel Divinity; no healer-side hook and no dice mutator |
| cleric.light.light_domain_spells | build | - | - | - | - | high | - | - | - |
| cleric.light.radiance_of_the_dawn | command | - | - | channel_divinity+action | - | high | - | - | - |
| cleric.light.warding_flare | on_incoming_attack_declared | target | normal | warding_flare+reaction | - | high | structural | #40 #39 | Attacks on self: needs attacker within 30 ft and seen |
| cleric.light.warding_flare | none | - | - | warding_flare+reaction | - | high | additive | OBS-ATTACK | Attacks on allies: declaration must be observed before the roll |
| cleric.light.improved_warding_flare | on_incoming_attack_declared | target | normal | warding_flare+reaction | - | medium | structural | FOLLOW #40 #39 | 2d6 + Wisdom temp HP to the attack's target when Warding Flare is used |
| cleric.light.improved_warding_flare | none | - | - | warding_flare+reaction | - | high | additive | OBS-ATTACK | Same temp HP when the target is an ally |
| cleric.light.improved_warding_flare | build | - | - | warding_flare | - | high | - | - | - |
| cleric.light.corona_of_light | command | - | - | corona_of_light+action | - | medium | structural | DUR | Aura lasts 1 minute, which can run out |
| cleric.light.corona_of_light | on_saving_throw | target | normal | - | - | medium | structural | SAVEWHY #90 | On each enemy in 60 ft: save does not name the spell or its damage type; aura membership unknown. on_forced_save cannot impose Disadvantage |
| cleric.trickery.invoke_duplicity | command | - | - | channel_divinity+bonus_action | - | high | structural | DUR PLACED ORIGIN | Illusion is a movable point, not a creature; lasts 1 minute; own spells may originate from it |
| cleric.trickery.invoke_duplicity | on_declare_attack | self | normal | - | - | high | structural | #40 #39 PLACED | Advantage needs self and illusion both within 5 ft of a defender able to see it |
| cleric.trickery.invoke_duplicity | on_condition_gained | self | normal | - | - | medium | - | - | Ends on own Incapacitated; the handler removes its own creature's effect |
| cleric.trickery.trickery_domain_spells | build | - | - | - | - | high | - | - | - |
| cleric.trickery.tricksters_transposition | command | - | - | - | - | medium | structural | PLACED RIDER | Teleport swap as a rider in Invoke Duplicity's create and move Commands |
| cleric.trickery.improved_duplicity | on_declare_attack | self | normal | - | - | high | structural | PLACED #90 | Own attacks: needs defender's distance from the illusion |
| cleric.trickery.improved_duplicity | none | - | - | - | - | high | additive+structural | OBS-ATTACK #90 | Allies' attacks against a creature near the illusion gain Advantage |
| cleric.trickery.improved_duplicity | on_effect_expired | self | normal | - | - | medium | structural | FOLLOW #90 #92 | Heals self or a chosen creature near the illusion when it ends; dismissal must also fire this |
| cleric.war.guided_strike | on_miss | self | late | channel_divinity | - | high | structural | D20 | +10 after the miss is known, possibly turning it into a hit |
| cleric.war.guided_strike | none | - | - | channel_divinity+reaction | - | high | additive+structural | OBS-ATTACK D20 | Same for another creature's miss within 30 ft |
| cleric.war.war_domain_spells | build | - | - | - | - | high | - | - | - |
| cleric.war.war_priest | command | - | - | war_priest+bonus_action | - | high | - | - | - |
| cleric.war.war_gods_blessing | command | - | - | channel_divinity+bonus_action | - | medium | structural | ACTION DUR | Shield of Faith or Spiritual Weapon cast without a slot or Concentration, for 1 minute |
| cleric.war.war_gods_blessing | on_condition_gained | self | normal | - | - | medium | - | - | the source holds the other creature, as `Grappling` in `actions/unarmed.py` does, and ends it from here |
| cleric.war.avatar_of_battle | on_incoming_damage | target | normal | - | - | high | - | - | - |

### druid

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| druid.magician | build | - | - | - | - | high | - | - | - |
| druid.spellcasting | build | - | - | slot | - | high | - | - | - |
| druid.warden | build | - | - | - | - | high | - | - | - |
| druid.wild_companion | command | - | - | wild_shape+action | - | high | structural | COMPANION | Find Familiar joins the fight; may spend a slot instead of a Wild Shape use |
| druid.wild_shape | command | - | - | wild_shape+bonus_action | - | high | structural | FORM | Stat block replaced by a Beast's, keeping HP, mental scores, features; then temp HP. Leaving early is a second bonus action |
| druid.wild_shape | on_cast_spell | self | early | - | - | medium | - | - | Cannot cast while in a form: veto |
| druid.wild_shape | on_condition_gained | self | normal | - | - | medium | structural | FORM | Incapacitated ends the form, restoring the stat block |
| druid.wild_resurgence | command | - | - | slot | own_turn | high | structural | RESTORE | Slot into one Wild Shape use, when none are left; free |
| druid.wild_resurgence | command | - | - | wild_shape | long_rest | high | structural | RESTORE | Wild Shape use into a level 1 slot; free |
| druid.potent_spellcasting | on_cast_spell | self | normal | - | - | medium | additive | SPELLDMG | Cast context has no damage bag; cantrip damage may be save-based or an attack |
| druid.primal_strike | on_hit | self | normal | - | own_turn | high | structural | #92 | Choice of four damage types; assumes a Beast form's attack arrives as a weapon |
| druid.improved_elemental_fury | on_hit | self | normal | - | own_turn | high | structural | #92 | Primal Strike 2d8; damage type is chosen on the hit |
| druid.improved_elemental_fury | build | - | - | - | - | medium | structural | SPELLINFO | Cantrip range +300 ft is a fixed fact, but needs a per-caster alteration of the spell |
| druid.beast_spells | on_cast_spell | self | early | - | - | medium | structural | FORM SPELLINFO | Lifts Wild Shape's casting veto, except spells with costed or consumed components |
| druid.archdruid | on_initiative_roll | self | normal | - | - | high | structural | RESTORE | Regain one Wild Shape use on Initiative when none are left |
| druid.archdruid | command | - | - | wild_shape | long_rest | high | structural | RESTORE | Convert N uses into one slot of level 2N; free |
| druid.land.circle_of_the_land_spells | build | - | - | - | - | high | - | - | - |
| druid.land.lands_aid | command | - | - | wild_shape+action | - | high | - | - | - |
| druid.land.natural_recovery | command | - | - | natural_recovery | long_rest | medium | - | - | Slotless cast of a prepared circle spell; keeps that spell's own casting time |
| druid.land.natural_recovery | on_short_rest | self | normal | - | long_rest | medium | structural | #92 | Which slots to recover, within a combined-level budget, is a choice |
| druid.land.natures_ward | on_incoming_damage | target | normal | - | - | high | - | - | - |
| druid.land.natures_ward | on_effect_applied | self | early | - | - | high | - | - | an early veto on the arriving condition, as `conditions/petrified.py` writes it |
| druid.land.natures_sanctuary | command | - | - | wild_shape+action | - | high | structural | DUR PLACED | 15-foot Cube lasts 1 minute; moving it is a separate bonus action Command |
| druid.land.natures_sanctuary | on_incoming_attack_declared | target | normal | - | - | medium | structural | #90 PLACED | Half Cover, +2 AC, for self and allies currently inside the Cube |
| druid.land.natures_sanctuary | on_saving_throw | target | normal | - | - | medium | structural | #90 PLACED | Half Cover's +2 to Dexterity saves inside the Cube |
| druid.land.natures_sanctuary | on_incoming_damage | target | normal | - | - | medium | structural | #90 PLACED | Allies inside gain the Nature's Ward Resistance |
| druid.land.natures_sanctuary | on_condition_gained | self | normal | - | - | medium | structural | PLACED | Own Incapacitated or death removes the Cube |
| druid.moon.circle_forms | command | - | - | wild_shape+bonus_action | - | high | structural | FORM | Modifies Wild Shape: higher CR, AC floor of 13 + Wisdom, triple temp HP |
| druid.moon.circle_of_the_moon_spells | build | - | - | - | - | high | - | - | - |
| druid.moon.circle_of_the_moon_spells | on_cast_spell | self | early | - | - | medium | structural | FORM | Exempts these spells from Wild Shape's casting veto |
| druid.moon.improved_circle_forms | on_hit | self | normal | - | - | medium | structural | BAG FORM | Replaces the attack's own damage type with Radiant |
| druid.moon.improved_circle_forms | on_saving_throw | target | normal | - | - | high | structural | FORM | +Wisdom to Constitution saves, only while in a form |
| druid.moon.improved_circle_forms | on_concentration_check | self | normal | - | - | medium | structural | FORM | Same bonus; Concentration is a Constitution save on its own hook |
| druid.moon.moonlight_step | command | - | - | moonlight_step+bonus_action | - | high | structural | RESTORE | Teleport is expressible; buying uses back with a level 2+ slot is not |
| druid.moon.moonlight_step | on_declare_attack | self | normal | - | - | high | - | - | - |
| druid.moon.lunar_form | on_hit | self | normal | - | turn | high | structural | FORM | Extra 2d10 Radiant, only for a Wild Shape form's attack |
| druid.moon.lunar_form | command | - | - | moonlight_step+bonus_action | - | high | - | - | - |
| druid.sea.circle_of_the_sea_spells | build | - | - | - | - | high | - | - | - |
| druid.sea.wrath_of_the_sea | command | - | - | wild_shape+bonus_action | - | high | structural | DUR | - |
| druid.sea.wrath_of_the_sea | on_condition_gained | self | normal | - | - | medium | - | - | Ends on own Incapacitated; the handler removes its own creature's effect |
| druid.sea.aquatic_affinity | build | - | - | - | - | medium | - | - | Emanation radius 10 ft, read by Wrath of the Sea's Command; Swim Speed is a built fact |
| druid.sea.stormborn | on_incoming_damage | target | normal | - | - | high | - | - | - |
| druid.sea.stormborn | command | - | - | wild_shape+bonus_action | - | medium | structural | SPEED | Fly Speed only while Wrath of the Sea is active |
| druid.sea.oceanic_gift | command | - | - | wild_shape+bonus_action | - | high | structural | GRANT | Ally then uses its own bonus action for the Emanation; only Features offer Commands, not Effects. Two uses cover both |
| druid.sea.oceanic_gift | on_incoming_damage | target | normal | - | - | medium | structural | SPEED | With Stormborn, the ally's effect also carries the Resistances; its Fly Speed is Stormborn's SPEED gap |
| druid.stars.star_map | command | - | - | star_map+action | - | high | - | - | - |
| druid.stars.star_map | build | - | - | - | - | high | - | - | - |
| druid.stars.starry_form | command | - | - | wild_shape+bonus_action | - | high | structural | DUR | - |
| druid.stars.starry_form | on_condition_gained | self | normal | - | - | medium | - | - | Ends on own Incapacitated; the handler removes its own creature's effect |
| druid.stars.archer | command | - | - | bonus_action | - | high | - | - | - |
| druid.stars.chalice | on_cast_spell | self | normal | - | - | medium | structural | FOLLOW SPELLINFO #92 | Heals self or another within 30 ft; context lacks whether the spell heals |
| druid.stars.dragon | on_concentration_check | self | normal | - | - | high | structural | D20 | Treats a d20 of 9 or lower as 10; only a bonus or Advantage can be added |
| druid.stars.dragon | on_ability_check | self | normal | - | - | high | structural | D20 | Same floor on Intelligence and Wisdom checks |
| druid.stars.cosmic_omen | none | - | - | cosmic_omen+reaction | - | high | additive | OBS-ATTACK OBS-TEST | Any creature within 30 ft about to make a D20 Test: attack, save or check, plus or minus 1d6 |
| druid.stars.cosmic_omen | on_incoming_attack_declared | target | normal | cosmic_omen+reaction | - | medium | structural | #40 #39 | Woe against an attack on self: -1d6; needs attacker within 30 ft and seen |
| druid.stars.cosmic_omen | on_long_rest | self | normal | - | - | medium | structural | ROLL | Rolls a die at the rest to fix Weal or Woe; handlers have no dice |
| druid.stars.twinkling_constellations | on_turn_start | self | normal | - | own_turn | high | structural | #92 | Swap constellation: which one is a choice among three |
| druid.stars.twinkling_constellations | on_cast_spell | self | normal | - | - | medium | structural | FOLLOW SPELLINFO #92 | Chalice healing becomes 2d8 |
| druid.stars.twinkling_constellations | command | - | - | bonus_action | - | medium | structural | SPEED | Archer 2d8 is fine; Dragon's 20 ft Fly Speed switches on and off mid-fight |
| druid.stars.full_of_stars | on_incoming_damage | target | normal | - | - | high | - | - | - |

### fighter

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| fighter.second_wind | command | - | - | bonus_action+second_wind | - | high | - | - | - |
| fighter.weapon_mastery | build | - | - | - | - | high | - | - | - |
| fighter.action_surge | command | - | - | action_surge | own_turn | medium | structural | ACTION | the extra action cannot be barred from being a Magic action |
| fighter.tactical_mind | on_check_resolved | self | late | second_wind | - | high | structural | D20 | adds 1d10 after a failure is seen, and refunds the use if still failing |
| fighter.extra_attack | build | - | - | - | - | high | - | - | - |
| fighter.tactical_shift | command | - | - | - | - | medium | structural | RIDER | non-provoking half-Speed move inside the Second Wind Command |
| fighter.indomitable | on_save_resolved | target | late | indomitable | - | high | structural | D20 | reroll with a bonus after failing |
| fighter.tactical_master | on_declare_attack | self | normal | - | - | medium | structural | #92 MASTERY | swaps the weapon's mastery for Push, Sap or Slow on this attack; no mutator, choice unknown |
| fighter.two_extra_attacks | build | - | - | - | - | high | - | - | - |
| fighter.studied_attacks | on_miss | self | normal | - | - | high | - | - | - |
| fighter.studied_attacks | on_declare_attack | self | normal | - | - | high | - | - | - |
| fighter.three_extra_attacks | build | - | - | - | - | high | - | - | - |
| fighter.battle_master.combat_superiority | build | - | - | - | - | high | - | - | - |
| fighter.battle_master.improved_combat_superiority | build | - | - | - | - | high | - | - | - |
| fighter.battle_master.relentless | on_resource_spent | self | normal | - | turn | medium | structural | RESTORE | replaces the die spent with a free d8; hook sees the spend only afterwards, cannot change the roll |
| fighter.battle_master.ultimate_combat_superiority | build | - | - | - | - | high | - | - | - |
| fighter.champion.improved_critical | build | - | - | - | - | high | structural | CRIT-WEAPON | - |
| fighter.champion.remarkable_athlete | on_initiative_roll | self | normal | - | - | high | - | - | - |
| fighter.champion.remarkable_athlete | on_attack_resolved | self | normal | - | - | high | structural | FOLLOW | half-Speed non-provoking move after a Critical Hit |
| fighter.champion.remarkable_athlete | on_ability_check | self | normal | - | - | high | - | - | - |
| fighter.champion.heroic_warrior | on_turn_start | self | normal | - | - | medium | structural | RESTORE PLAYER | gains Heroic Inspiration when without it |
| fighter.champion.heroic_warrior | on_attack_rolled | self | late | heroic_inspiration | - | medium | structural | D20 ANY-DIE | spending Inspiration rerolls the die |
| fighter.champion.heroic_warrior | on_save_resolved | target | late | heroic_inspiration | - | medium | structural | D20 | spending Inspiration rerolls the die |
| fighter.champion.superior_critical | build | - | - | - | - | high | structural | CRIT-WEAPON | - |
| fighter.champion.survivor | on_turn_start | self | normal | - | - | high | structural | FOLLOW | handler cannot heal its owner |
| fighter.champion.survivor | on_save_resolved | target | normal | - | - | high | structural | D20 | an 18-20 on a death save counts as a 20 |
| fighter.champion.survivor | on_death_save | self | normal | - | - | high | - | - | the Advantage |
| fighter.eldritch_knight.spellcasting | build | - | - | - | - | high | - | - | - |
| fighter.eldritch_knight.war_bond | command | - | - | bonus_action | - | medium | structural | NO-DISARM | summoning works; nothing lets a feature refuse being disarmed of the bonded weapon |
| fighter.eldritch_knight.war_magic | command | - | - | - | - | high | structural | ACTION | a cantrip replaces one attack of the Attack action |
| fighter.eldritch_knight.eldritch_strike | on_hit | self | normal | - | - | high | - | - | - |
| fighter.eldritch_knight.eldritch_strike | on_saving_throw | target | normal | - | - | high | structural | SAVEWHY | imposed_by names the caster, but not that the save is against a spell |
| fighter.eldritch_knight.arcane_charge | command | - | - | - | - | medium | - | - | teleport offered free on a turn Action Surge was used |
| fighter.eldritch_knight.improved_war_magic | command | - | - | slot | - | high | structural | ACTION | a level 1-2 spell replaces two attacks of the Attack action |
| fighter.psi_warrior.psionic_power | build | - | - | - | - | high | - | - | - |
| fighter.psi_warrior.protective_field | on_incoming_damage | target | normal | reaction+psionic_energy_die | - | high | - | - | - |
| fighter.psi_warrior.protective_field | none | - | - | reaction+psionic_energy_die | - | high | additive+structural | OBS-ATTACK #90 | reducing another creature's damage within 30 feet, whatever its source |
| fighter.psi_warrior.psionic_strike | on_attack_resolved | self | normal | psionic_energy_die | own_turn | high | structural | FOLLOW #40 | separate Force damage after damage is dealt; within 30 feet |
| fighter.psi_warrior.telekinetic_movement | command | - | - | action+telekinetic_movement | - | high | structural | OBJECT SQUARE | - |
| fighter.psi_warrior.psi_powered_leap | command | - | - | bonus_action+psi_powered_leap | - | high | structural | SPEED | Fly Speed of twice Speed until the end of the turn |
| fighter.psi_warrior.telekinetic_thrust | on_attack_resolved | self | normal | - | own_turn | high | structural | FOLLOW #92 SQUARE | forced Strength save, then Prone or a 10-foot move, chosen by the policy |
| fighter.psi_warrior.guarded_mind | on_incoming_damage | target | normal | - | - | high | - | - | - |
| fighter.psi_warrior.guarded_mind | on_turn_start | self | normal | psionic_energy_die | - | medium | - | - | removes the owner's own Charmed/Frightened effects through its effect store |
| fighter.psi_warrior.bulwark_of_force | command | - | - | bonus_action+bulwark_of_force | - | high | structural | DUR | Half Cover for 1 minute |
| fighter.psi_warrior.bulwark_of_force | on_incoming_attack_declared | target | normal | - | - | high | - | - | - |
| fighter.psi_warrior.bulwark_of_force | on_saving_throw | target | normal | - | - | high | - | - | - |
| fighter.psi_warrior.bulwark_of_force | on_condition_gained | self | normal | - | - | medium | - | - | the source holds the other creature, as `Grappling` in `actions/unarmed.py` does, and ends it from here |
| fighter.psi_warrior.telekinetic_master | command | - | - | bonus_action | own_turn | medium | - | - | one weapon attack while concentrating on Telekinesis |
| fighter.psi_warrior.telekinetic_master | command | - | - | action+telekinetic_master | - | medium | - | - | slotless Telekinesis cast |

### monk

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| monk.bonus_unarmed_strike | command | - | - | bonus_action | - | high | - | - | - |
| monk.dexterous_attacks | build | - | - | - | - | high | - | - | `Creature.dexterous_with` |
| monk.martial_arts | build | - | - | - | - | medium | - | - | Only its own rule is the no-armour, Monk-weapon gate on three listed benefits |
| monk.martial_arts_die | build | - | - | - | - | high | - | - | - |
| monk.unarmored_defense | build | - | - | - | - | high | - | - | - |
| monk.flurry_of_blows | command | - | - | focus_point+bonus_action | - | high | structural | STEPS | The options and targets of all the strikes are chosen at once |
| monk.monks_focus | build | - | - | focus_point | - | high | - | - | - |
| monk.patient_defense | command | - | - | focus_point+bonus_action | - | high | - | - | - |
| monk.patient_defense | on_incoming_attack_declared | target | normal | - | - | high | - | - | - |
| monk.patient_defense | on_saving_throw | target | normal | - | - | high | - | - | - |
| monk.step_of_the_wind | command | - | - | focus_point+bonus_action | - | high | structural | SPEED | Only the doubled jump distance is missing; Dash and Disengage are expressible |
| monk.unarmored_movement | build | - | - | - | - | high | - | - | - |
| monk.uncanny_metabolism | on_initiative_roll | self | normal | uncanny_metabolism | long_rest | high | structural | RESTORE FOLLOW | Refills Focus Points and heals the owner from a handler |
| monk.deflect_attacks | on_incoming_damage | target | normal | reaction+focus_point | - | high | structural | #89 FOLLOW #90 WEAPON | Damage reduced to 0 is not visible (on_damage_taken does not fire); redirect saves another creature; melee or ranged attack unknown here |
| monk.extra_attack | build | - | - | - | - | high | - | - | - |
| monk.stunning_strike | on_hit | self | normal | focus_point | turn | high | structural | FOLLOW | forces a save |
| monk.stunning_strike | on_incoming_attack_declared | target | normal | - | - | high | - | - | - |
| monk.empowered_strikes | on_damage_roll | self | normal | - | - | medium | structural | BAG #92 | the base damage type changed |
| monk.evasion | on_save_resolved | target | normal | - | - | medium | structural | SAVEWHY HALFSAVE | Save not marked half-on-success, and no mutator changes damage a save result deals (none on success, half on fail) |
| monk.heightened_focus | command | - | - | focus_point+bonus_action | - | high | - | - | - |
| monk.heightened_focus | on_move | self | normal | - | - | medium | structural | FOLLOW SPEED SQUARE | Step of the Wind carries a willing ally along the owner's later moves |
| monk.self_restoration | on_turn_end | self | normal | - | own_turn | medium | structural | #92 DAYS | Which of the three conditions to remove is a choice |
| monk.deflect_energy | on_incoming_damage | target | normal | reaction | - | high | structural | #89 | Same handler as Deflect Attacks without the type filter |
| monk.disciplined_survivor | on_save_resolved | target | late | focus_point | - | high | structural | D20 | Reroll of a failed save |
| monk.disciplined_survivor | build | - | - | - | - | high | - | - | - |
| monk.perfect_focus | on_initiative_roll | self | normal | - | - | high | structural | RESTORE | - |
| monk.superior_defense | on_turn_start | self | normal | focus_point | - | high | structural | DUR | Lasts 1 minute |
| monk.superior_defense | on_incoming_damage | target | normal | - | - | high | - | - | - |
| monk.superior_defense | on_condition_gained | self | normal | - | - | high | - | - | - |
| monk.body_and_mind | build | - | - | - | - | high | - | - | - |
| monk.elements.elemental_attunement | on_hit | self | normal | - | - | high | structural | FOLLOW BAG #92 | replaces the strike's damage type, then forces a save and moves the target |
| monk.elements.elemental_attunement | on_turn_start | self | normal | focus_point | - | high | structural | DUR | - |
| monk.elements.elemental_attunement | on_condition_gained | self | normal | - | - | high | - | - | - |
| monk.elements.elemental_attunement | none | - | - | - | - | medium | structural | REACH | An effect cannot lengthen its owner's attack reach mid-fight |
| monk.elements.elemental_burst | command | - | - | focus_point+action | - | high | structural | SQUARE | Centred on a creature |
| monk.elements.stride_of_the_elements | none | - | - | - | - | high | structural | SPEED TERRAIN | Fly and Swim Speed only while an effect is active |
| monk.elements.elemental_epitome | on_hit | self | normal | - | own_turn | high | - | - | - |
| monk.elements.elemental_epitome | on_incoming_damage | target | normal | - | - | high | - | - | - |
| monk.elements.elemental_epitome | on_turn_start | self | normal | - | own_turn | high | structural | #92 | Which damage type to resist |
| monk.elements.elemental_epitome | on_move | self | normal | - | - | medium | structural | FOLLOW #90 #92 | Damages each chosen creature passed within 5 ft; limit is per creature per turn |
| monk.elements.elemental_epitome | command | - | - | bonus_action | - | medium | structural | SPEED RIDER | Step of the Wind adds 20 ft of Speed until end of turn |
| monk.mercy.hand_of_harm | on_attack_resolved | self | normal | focus_point | turn | high | structural | FOLLOW DEALT | Only after a strike that dealt damage |
| monk.mercy.hand_of_healing | command | - | - | focus_point+action | - | high | - | - | - |
| monk.mercy.hand_of_healing | command | - | - | focus_point+bonus_action | - | medium | structural | ACTION | Replaces one Flurry of Blows strike with the heal |
| monk.mercy.physicians_touch | on_attack_resolved | self | normal | - | turn | high | - | - | rides on Hand of Harm |
| monk.mercy.physicians_touch | command | - | - | - | - | medium | structural | RIDER | - |
| monk.mercy.flurry_of_healing_and_harm | command | - | - | flurry_of_healing_and_harm+focus_point+bonus_action | - | high | structural | ACTION | Replaces any Flurry strikes with heals |
| monk.mercy.flurry_of_healing_and_harm | on_attack_resolved | self | normal | flurry_of_healing_and_harm | turn | high | structural | WEAPON | Hit does not say the strike came from Flurry of Blows |
| monk.mercy.hand_of_ultimate_mercy | command | - | - | focus_point+action | long_rest | medium | - | - | `Creature.revive()`, then `heal()` |
| monk.open_hand.open_hand_technique | on_hit | self | normal | - | - | high | structural | FOLLOW #92 WEAPON | Saves for push or Prone; hit does not say it came from Flurry of Blows |
| monk.open_hand.open_hand_technique | on_leave_reach | observer | early | - | - | high | - | - | Addle: an effect on the target vetoes its own Opportunity Attack; each watcher is dispatched to separately |
| monk.open_hand.wholeness_of_body | command | - | - | wholeness_of_body+bonus_action | - | high | - | - | - |
| monk.open_hand.fleet_step | command | - | - | focus_point | own_turn | medium | structural | ACTION SPEED | Step of the Wind without its Bonus Action, straight after another Bonus Action |
| monk.open_hand.quivering_palm | on_hit | self | normal | focus_point | - | high | - | - | - |
| monk.open_hand.quivering_palm | command | - | - | action | - | high | structural | ACTION | Can also replace one attack of the Attack action |
| monk.shadow.darkness | command | - | - | focus_point+action | - | medium | structural | #39 LIGHT PLACED | No lasting area on the grid; darkness needs who-sees-whom. The spell is debt #117 |
| monk.shadow.darkness | on_turn_start | self | normal | - | own_turn | medium | structural | PLACED #92 | Moves the area; a handler has no World |
| monk.shadow.darkvision | build | - | - | - | - | medium | structural | #39 LIGHT | Sense is a build fact, but nothing reads it |
| monk.shadow.shadow_step | command | - | - | bonus_action | - | high | structural | LIGHT | No light level on the grid |
| monk.shadow.shadow_step | on_declare_attack | self | normal | - | - | high | structural | WEAPON | Melee attack only: a thrown melee weapon is not marked |
| monk.shadow.improved_shadow_step | command | - | - | focus_point+bonus_action | - | high | structural | SQUARE | Beside a creature the policy names |
| monk.shadow.cloak_of_shadows | command | - | - | focus_point+action | - | high | structural | DUR LIGHT | Lasts 1 minute; needs Dim Light or Darkness |
| monk.shadow.cloak_of_shadows | on_turn_end | self | normal | - | - | high | structural | LIGHT | Ends if the turn ends in Bright Light |
| monk.shadow.cloak_of_shadows | on_condition_gained | self | normal | - | - | high | - | - | - |
| monk.shadow.cloak_of_shadows | command | - | - | bonus_action | - | medium | - | - | - |
| monk.shadow.cloak_of_shadows | none | - | - | - | - | high | structural | SPEED | Moving through occupied spaces, and the shunt |

### paladin

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| paladin.lay_on_hands | command | - | - | bonus_action+lay_on_hands | - | high | - | - | - |
| paladin.spellcasting | build | - | - | - | - | high | - | - | - |
| paladin.weapon_mastery | build | - | - | - | - | high | - | - | - |
| paladin.paladins_smite | on_hit | self | normal | bonus_action+paladins_smite | - | medium | structural | FOLLOW | Slotless cast needs its own gated option beside the slot cast; a handler casting a spell must still fire on_cast_spell |
| paladin.paladins_smite | build | - | - | - | - | high | - | - | - |
| paladin.channel_divinity | build | - | - | channel_divinity | - | high | - | - | - |
| paladin.channel_divinity | on_short_rest | self | normal | - | - | high | - | - | Regains one use, not all |
| paladin.extra_attack | build | - | - | - | - | high | - | - | - |
| paladin.faithful_steed | command | - | - | action+faithful_steed | - | medium | structural | COMPANION | Slotless Find Steed; the steed is another creature. Casting time not in this text |
| paladin.faithful_steed | build | - | - | - | - | high | - | - | - |
| paladin.aura_of_protection | on_saving_throw | target | normal | - | - | high | structural | #90 | Own saves work today; allies within 10 ft cannot be chosen or tracked |
| paladin.abjure_foes | command | - | - | action+channel_divinity | - | high | structural | DUR | Frightened for 1 minute |
| paladin.abjure_foes | on_damage_taken | target | normal | - | - | high | - | - | Carried by the Frightened effect: any damage ends it |
| paladin.abjure_foes | none | - | - | - | - | medium | additive | ON-ACTION | No way to limit a creature to only one of move, action or Bonus Action on its turn |
| paladin.aura_of_courage | on_effect_applied | self | early | - | - | high | - | - | an early veto on the arriving condition, as `conditions/petrified.py` writes it |
| paladin.aura_of_courage | none | - | - | - | - | high | structural | #90 #49 | Allies in the aura are immune, and a Frightened condition already held is suppressed only while inside |
| paladin.radiant_strikes | on_hit | self | normal | - | - | high | - | - | - |
| paladin.restoring_touch | command | - | - | bonus_action+lay_on_hands | - | high | - | - | - |
| paladin.aura_expansion | build | - | - | - | - | high | structural | #90 | A radius on Aura of Protection; matters only once allies in an aura can be found |
| paladin.ancients.natures_wrath | command | - | - | action+channel_divinity | - | high | structural | DUR | Restrained for 1 minute; the repeat save is `RepeatSave`, already built |
| paladin.ancients.oath_of_the_ancients_spells | build | - | - | - | - | high | - | - | - |
| paladin.ancients.aura_of_warding | on_incoming_damage | target | normal | - | - | high | structural | #90 | Own resistance works today; allies in the aura do not |
| paladin.ancients.undying_sentinel | on_reduced_to_zero | target | normal | undying_sentinel | - | high | structural | FOLLOW | prevent() leaves 1 HP; the handler cannot then heal three times level. Not killed outright: from overflow and max_hp |
| paladin.ancients.elder_champion | command | - | - | bonus_action+elder_champion | - | high | structural | DUR RESTORE | 1 minute; the use is restored by spending a level 5 slot |
| paladin.ancients.elder_champion | on_turn_start | self | normal | - | - | high | structural | FOLLOW | Heal 10 from a handler |
| paladin.ancients.elder_champion | on_forced_save | self | normal | - | - | medium | structural | ADV #90 SAVEWHY | Needs Disadvantage per target, enemies in aura only, from own spells or Channel Divinity only; the context offers only dc_bonus |
| paladin.ancients.elder_champion | none | - | - | - | - | high | structural | ACTION | Action spells castable as a Bonus Action |
| paladin.devotion.oath_of_devotion_spells | build | - | - | - | - | high | - | - | - |
| paladin.devotion.sacred_weapon | on_action | self | normal | channel_divinity | - | medium | structural | DUR | gated, when `ctx.kind` is the Attack action |
| paladin.devotion.sacred_weapon | on_declare_attack | self | normal | - | - | high | - | - | - |
| paladin.devotion.sacred_weapon | on_hit | self | normal | - | - | medium | structural | BAG #92 | Weapon damage type changed to Radiant by choice per hit |
| paladin.devotion.aura_of_devotion | on_effect_applied | self | early | - | - | high | - | - | an early veto on the arriving condition, as `conditions/petrified.py` writes it |
| paladin.devotion.aura_of_devotion | none | - | - | - | - | high | structural | #90 #49 | Allies in the aura are immune, and a Charmed condition already held is suppressed only while inside |
| paladin.devotion.smite_of_protection | on_cast_spell | self | normal | - | - | high | structural | #90 | Effect on self works, matching Divine Smite by name; allies in the aura cannot be reached |
| paladin.devotion.smite_of_protection | on_incoming_attack_declared | target | normal | - | - | high | - | - | Half Cover: +2 AC |
| paladin.devotion.smite_of_protection | on_saving_throw | target | normal | - | - | high | - | - | Half Cover: +2 to Dexterity saves |
| paladin.devotion.holy_nimbus | command | - | - | bonus_action+holy_nimbus | - | high | structural | RESTORE DUR | The use is restored by spending a level 5 slot |
| paladin.devotion.holy_nimbus | on_turn_start | self | normal | - | - | medium | structural | #90 FOLLOW | Carried by an effect on each enemy: is it in the aura, then deal damage |
| paladin.devotion.holy_nimbus | on_saving_throw | target | normal | - | - | high | structural | COMBATANT | Creature type of imposed_by |
| paladin.glory.inspiring_smite | on_cast_spell | self | normal | channel_divinity | - | medium | structural | FOLLOW #92 #90 | Gives temp HP to chosen creatures within 30 ft, split as the policy likes. A free Command right after the cast might serve |
| paladin.glory.oath_of_glory_spells | build | - | - | - | - | high | - | - | - |
| paladin.glory.peerless_athlete | command | - | - | bonus_action+channel_divinity | - | high | - | - | - |
| paladin.glory.peerless_athlete | on_ability_check | self | normal | - | - | high | - | - | - |
| paladin.glory.peerless_athlete | none | - | - | - | - | high | structural | SPEED | Jump distance +10 ft |
| paladin.glory.aura_of_alacrity | build | - | - | - | - | high | - | - | - |
| paladin.glory.aura_of_alacrity | on_turn_start | self | normal | - | - | medium | structural | #90 SPEED | Carried by the ally: starts its turn in the aura, speed +10 ft |
| paladin.glory.aura_of_alacrity | none | - | - | - | turn | medium | additive+structural | #22 SPEED | An ally entering the aura, on anyone's turn; #22 would need any radius, not only reach |
| paladin.glory.glorious_defense | on_hit_taken | target | late | reaction+glorious_defense | - | medium | structural | D20 FOLLOW #40 | AC raised after the hit is known, turning it to a miss; then a counterattack if in weapon range |
| paladin.glory.glorious_defense | none | - | - | reaction+glorious_defense | - | high | additive+structural | OBS-ATTACK #90 FOLLOW | Another creature within 10 ft is hit |
| paladin.glory.living_legend | command | - | - | bonus_action+living_legend | - | high | structural | RESTORE DUR | The use is restored by spending a level 5 slot |
| paladin.glory.living_legend | on_miss | self | late | - | own_turn | medium | structural | D20 | Miss becomes a hit; also needs "on your turn", not any turn |
| paladin.glory.living_legend | on_save_resolved | target | late | reaction | - | high | structural | D20 | Reroll a failed save; succeed() is not a reroll |
| paladin.glory.living_legend | on_ability_check | self | normal | - | - | high | - | - | - |
| paladin.vengeance.oath_of_vengeance_spells | build | - | - | - | - | high | - | - | - |
| paladin.vengeance.vow_of_enmity | on_action | self | normal | channel_divinity | - | medium | structural | DUR | 1 minute. Gated, when `ctx.kind` is the Attack action; the transfer is a free Command |
| paladin.vengeance.vow_of_enmity | on_declare_attack | self | normal | - | - | high | - | - | Effect sits on the paladin and names the vowed creature |
| paladin.vengeance.relentless_avenger | on_hit | self | normal | - | - | high | structural | WEAPON FOLLOW | Context does not say the attack is an Opportunity Attack; half-Speed move without provoking cannot be started |
| paladin.vengeance.soul_of_vengeance | none | - | - | reaction | - | medium | additive+structural | OBS-ATTACK FOLLOW #40 | Vowed creature's attack on anyone, hit or miss, ends; make a melee attack if in range |
| paladin.vengeance.avenging_angel | command | - | - | bonus_action+avenging_angel | - | high | structural | SPEED RESTORE DUR | Fly Speed 60 gained mid-fight; use restored by a level 5 slot |
| paladin.vengeance.avenging_angel | on_turn_start | self | normal | - | - | medium | structural | #90 FOLLOW DUR | Carried by an effect on each enemy: in the aura, force a save, Frightened for 1 minute |
| paladin.vengeance.avenging_angel | on_incoming_attack_declared | target | normal | - | - | high | - | - | Carried by the Frightened creature: attacks against it have Advantage |
| paladin.vengeance.avenging_angel | on_damage_taken | target | normal | - | - | high | - | - | Any damage ends the Frightened effect |

### ranger

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| ranger.favored_enemy | command | - | - | bonus_action+favored_enemy | - | high | - | - | Slotless Hunter's Mark casts |
| ranger.favored_enemy | build | - | - | - | - | high | - | - | - |
| ranger.spellcasting | build | - | - | - | - | high | - | - | - |
| ranger.weapon_mastery | build | - | - | - | - | high | - | - | - |
| ranger.extra_attack | build | - | - | - | - | high | - | - | - |
| ranger.roving | build | - | - | - | - | high | - | - | - |
| ranger.tireless | command | - | - | action+tireless | - | high | - | - | - |
| ranger.tireless | on_short_rest | self | normal | - | - | high | - | - | - |
| ranger.relentless_hunter | on_save_resolved | target | early | - | - | medium | structural | D20 SPELLINFO | cannot declare the check a success, and the context does not name the spell held |
| ranger.natures_veil | command | - | - | bonus_action+natures_veil | - | high | - | - | - |
| ranger.precise_hunter | on_declare_attack | self | normal | - | - | medium | - | - | Works only if Hunter's Mark keeps its target on the ranger; a mark held only by the defender is unreadable |
| ranger.feral_senses | build | - | - | - | - | medium | structural | #39 | Blindsight has no effect until sight is modelled |
| ranger.foe_slayer | build | - | - | - | - | medium | - | - | Hunter's Mark must read its die from the caster's build; no hook could swap a d6 for a d10 |
| ranger.beast_master.primal_companion | command | - | - | bonus_action | - | high | structural | COMPANION | Beast acts on the ranger's turn; Dodges unless commanded |
| ranger.beast_master.primal_companion | command | - | - | - | - | high | structural | COMPANION ACTION | One attack of the Attack action traded for the Beast's Strike |
| ranger.beast_master.primal_companion | command | - | - | action+slot | - | high | structural | COMPANION DUR | Revives the beast 1 minute later |
| ranger.beast_master.exceptional_training | command | - | - | bonus_action | - | high | structural | COMPANION | Beast also spends its own Bonus Action on Dash, Disengage, Dodge or Help |
| ranger.beast_master.exceptional_training | on_hit | self | normal | - | - | medium | structural | COMPANION BAG #92 | Beast's hit; damage type swapped to Force by choice |
| ranger.beast_master.bestial_fury | command | - | - | - | - | high | structural | COMPANION | Commanded strike is made twice; cost is the command's |
| ranger.beast_master.bestial_fury | on_hit | self | normal | - | turn | medium | structural | COMPANION COMBATANT | Beast's hit; it must know the ranger's Hunter's Mark target and damage |
| ranger.beast_master.share_spells | on_cast_spell | self | normal | - | - | high | structural | SPELLINFO COMPANION | Cannot add a target to the spell being cast; distance to the beast needed too |
| ranger.fey_wanderer.dreadful_strikes | on_hit | self | normal | - | - | medium | - | - | Budget is once per turn per TARGET, not per owner: an end-of-turn marker effect on self must name each target |
| ranger.fey_wanderer.fey_wanderer_spells | build | - | - | - | - | high | - | - | - |
| ranger.fey_wanderer.beguiling_twist | on_save_resolved | target | late | reaction | - | high | structural | SAVEWHY FOLLOW DUR #92 | Own success against Charmed or Frightened: force another creature within 120 ft to save; the repeat save is `RepeatSave`, already built |
| ranger.fey_wanderer.beguiling_twist | none | - | - | reaction | - | high | additive+structural | OBS-TEST SAVEWHY FOLLOW | Another creature's success on such a save |
| ranger.fey_wanderer.beguiling_twist | on_saving_throw | target | normal | - | - | high | structural | SAVEWHY | Advantage only against Charmed or Frightened |
| ranger.fey_wanderer.fey_reinforcements | command | - | - | action+fey_reinforcements | - | medium | structural | COMPANION | Slotless Summon Fey. Casting time not in this text |
| ranger.fey_wanderer.fey_reinforcements | on_cast_spell | self | early | - | - | medium | structural | SPELLINFO DUR #92 | Drop Concentration from this casting; duration becomes 1 minute |
| ranger.fey_wanderer.misty_wanderer | command | - | - | bonus_action+misty_wanderer | - | high | - | - | - |
| ranger.fey_wanderer.misty_wanderer | on_cast_spell | self | normal | - | - | medium | structural | FOLLOW #90 | Any Misty Step, slot or free, also teleports a willing creature within 5 ft |
| ranger.gloom_stalker.dread_ambusher | on_hit | self | normal | dreadful_strike | turn | high | - | - | - |
| ranger.gloom_stalker.dread_ambusher | on_initiative_roll | self | normal | - | - | high | - | - | - |
| ranger.gloom_stalker.dread_ambusher | on_turn_start | self | normal | - | - | medium | structural | SPEED | Speed +10 ft on the first turn only |
| ranger.gloom_stalker.gloom_stalker_spells | build | - | - | - | - | high | - | - | - |
| ranger.gloom_stalker.umbral_sight | none | - | - | - | - | medium | structural | #39 LIGHT | Invisible to Darkvision users in Darkness; light is not modelled on the open field |
| ranger.gloom_stalker.iron_mind | build | - | - | - | - | high | - | - | - |
| ranger.gloom_stalker.stalkers_flurry | on_attack_resolved | self | normal | - | turn | medium | structural | FOLLOW #90 #92 | After a Dreadful Strike: another attack within 5 ft of the target, or saves within 10 ft of it |
| ranger.gloom_stalker.stalkers_flurry | on_hit | self | normal | dreadful_strike | turn | high | - | - | Dreadful Strike becomes 2d8 |
| ranger.gloom_stalker.shadowy_dodge | on_incoming_attack_declared | target | normal | reaction | - | high | - | - | - |
| ranger.gloom_stalker.shadowy_dodge | none | - | - | - | - | medium | additive+structural | OBS-ATTACK FOLLOW | Teleport after the attack; the defender has no hook for a miss against it or the attack ending |
| ranger.hunter.hunters_prey | on_hit | self | normal | - | turn | high | - | - | Colossus Slayer |
| ranger.hunter.hunters_prey | on_attack_resolved | self | normal | - | own_turn | medium | structural | FOLLOW #90 | Horde Breaker: another attack on an unattacked creature within 5 ft of the target |
| ranger.hunter.defensive_tactics | on_hit_taken | target | normal | - | - | high | - | - | Multiattack Defense: applies an effect to the attacker until end of turn |
| ranger.hunter.defensive_tactics | on_declare_attack | self | normal | - | - | high | - | - | That effect, on the attacker: Disadvantage when the defender is the ranger |
| ranger.hunter.defensive_tactics | on_incoming_attack_declared | target | normal | - | - | high | structural | WEAPON | Escape the Horde: context does not say the attack is an Opportunity Attack |
| ranger.hunter.superior_hunters_prey | on_attack_resolved | self | normal | - | turn | medium | additive+structural | FOLLOW #90 SPELLDMG | Any damage to the marked creature counts, not only attacks; deals damage to a second creature |
| ranger.hunter.superior_hunters_defense | on_incoming_damage | target | normal | reaction | - | high | - | - | Resistance now, plus an effect on self listening to the same hook until end of turn |

### rogue

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| rogue.sneak_attack | on_hit | self | normal | - | turn | high | structural | #89 #90 COMBATANT | Advantage not on the hit; ally near target; ally's Incapacitated condition |
| rogue.weapon_mastery | build | - | - | - | - | high | - | - | - |
| rogue.cunning_action | command | - | - | bonus_action | - | high | structural | #39 HIDE | Dash and Disengage are fine; Hide needs who-sees-whom |
| rogue.steady_aim | command | - | - | bonus_action | - | high | - | - | - |
| rogue.steady_aim | on_declare_attack | self | normal | - | - | high | - | - | - |
| rogue.cunning_strike | on_hit | self | normal | - | turn | high | structural | #92 | Dice forgone depend on the option chosen; Sneak Attack's own gaps apply |
| rogue.cunning_strike | on_attack_resolved | self | normal | - | turn | high | structural | FOLLOW #92 | Chosen effect lands after the damage is dealt |
| rogue.poison | on_attack_resolved | self | normal | - | turn | high | structural | FOLLOW #92 DUR TOOL | the repeat save is `RepeatSave`, already built |
| rogue.trip | on_attack_resolved | self | normal | - | turn | high | structural | FOLLOW #92 COMBATANT | Target size |
| rogue.uncanny_dodge | on_incoming_damage | target | normal | reaction | - | high | structural | #89 #39 | Must be an attack's hit, from an attacker the owner sees |
| rogue.withdraw | on_attack_resolved | self | normal | - | turn | high | structural | FOLLOW #92 | Moves the owner without Opportunity Attacks |
| rogue.evasion | on_save_resolved | target | normal | - | - | medium | structural | SAVEWHY HALFSAVE | Save not marked half-on-success, and no mutator changes damage a save result deals (none on success, half on fail) |
| rogue.reliable_talent | on_ability_check | self | normal | - | - | high | structural | D20 TOOL | Floors the d20 at 10 |
| rogue.improved_cunning_strike | on_hit | self | normal | - | turn | high | structural | #92 | Two options chosen, both costing dice |
| rogue.improved_cunning_strike | on_attack_resolved | self | normal | - | turn | high | structural | FOLLOW #92 | - |
| rogue.daze | on_attack_resolved | self | normal | - | turn | high | structural | FOLLOW #92 | - |
| rogue.daze | none | - | - | - | - | medium | additive | ON-ACTION | Nothing fires when a creature takes an action or Bonus Action, so move-or-action-or-Bonus-Action cannot be enforced |
| rogue.knock_out | on_attack_resolved | self | normal | - | turn | high | structural | FOLLOW #92 DUR | the repeat save is `RepeatSave`, already built |
| rogue.knock_out | on_damage_taken | target | normal | - | - | high | - | - | - |
| rogue.obscure | on_attack_resolved | self | normal | - | turn | high | structural | FOLLOW #92 | - |
| rogue.slippery_mind | build | - | - | - | - | high | - | - | - |
| rogue.elusive | on_incoming_attack_declared | target | normal | - | - | high | structural | ADV | No mutator removes or forbids Advantage; imposing Disadvantage is not the same |
| rogue.stroke_of_luck | on_miss | self | late | stroke_of_luck | short_rest | high | structural | D20 #40 | A 20 on an attack is also a critical hit |
| rogue.stroke_of_luck | on_save_resolved | target | late | stroke_of_luck | short_rest | high | structural | D20 | - |
| rogue.stroke_of_luck | on_check_resolved | self | late | stroke_of_luck | short_rest | high | structural | D20 | - |
| rogue.arcane_trickster.mage_hand_legerdemain | command | - | - | bonus_action | - | medium | structural | ACTION PLACED | Matters only by placing the hand for Versatile Trickster |
| rogue.arcane_trickster.spellcasting | build | - | - | slot | - | high | - | - | - |
| rogue.arcane_trickster.magical_ambush | on_cast_spell | self | normal | - | - | medium | - | - | - |
| rogue.arcane_trickster.magical_ambush | on_saving_throw | target | normal | - | - | medium | structural | SAVEWHY | Effect on the target; save does not say which spell it is against |
| rogue.arcane_trickster.versatile_trickster | on_attack_resolved | self | normal | - | turn | high | structural | FOLLOW #90 #92 COMBATANT PLACED | Second target within 5 ft of the spectral hand; size |
| rogue.arcane_trickster.spell_thief | none | - | - | reaction | long_rest | high | additive+structural | OBS-CAST FOLLOW #45 SPELL-LIST | Also changes both creatures' prepared spells mid-fight |
| rogue.assassin.assassinate | on_declare_attack | self | normal | - | - | high | structural | COMBATANT | Whether the target has taken a turn yet |
| rogue.assassin.assassinate | on_hit | self | normal | - | turn | high | - | - | - |
| rogue.assassin.assassinate | on_initiative_roll | self | normal | - | - | high | - | - | - |
| rogue.assassin.assassinate | on_round_start | global | normal | - | - | high | - | - | - |
| rogue.assassin.infiltration_expertise | build | - | - | - | - | medium | structural | SOCIAL | Steady Aim's command reads whether Roving Aim is owned |
| rogue.assassin.envenom_weapons | on_attack_resolved | self | normal | - | turn | high | structural | FOLLOW #92 PIERCE | Damage on the failed Poison save, unaffected by Resistance |
| rogue.assassin.envenom_weapons | on_turn_end | self | normal | - | - | medium | structural | FOLLOW PIERCE | Read as applying to each failed repeat save too |
| rogue.assassin.death_strike | on_hit | self | normal | - | turn | high | structural | FOLLOW BAG | Attacker cannot multiply an attack's total damage; bag only adds |
| rogue.assassin.death_strike | on_round_start | global | normal | - | - | high | - | - | - |
| rogue.soulknife.psionic_power | build | - | - | psionic_energy_die | - | high | - | - | - |
| rogue.soulknife.psionic_power | on_short_rest | self | normal | - | - | medium | - | - | - |
| rogue.soulknife.psychic_blades | build | - | - | - | - | medium | - | - | The blade as a weapon: `MAKES`; its traits are imported |
| rogue.soulknife.psychic_blades | command | - | - | bonus_action | own_turn | high | - | - | - |
| rogue.soulknife.psi_bolstered_knack | on_check_resolved | self | late | psionic_energy_die | - | high | structural | D20 TOOL | Added after failure is known |
| rogue.soulknife.homing_strikes | on_miss | self | late | psionic_energy_die | - | high | structural | D20 | Turns a miss into a hit; die spent only if it works |
| rogue.soulknife.psychic_teleportation | command | - | - | psionic_energy_die+bonus_action | - | high | structural | SQUARE | Lands on the line away from or toward a creature |
| rogue.soulknife.psychic_veil | command | - | - | psychic_veil+psionic_energy_die+action | - | high | - | - | - |
| rogue.soulknife.psychic_veil | on_attack_resolved | self | normal | - | - | high | additive | SPELLDMG | Non-attack damage the owner deals is not seen |
| rogue.soulknife.psychic_veil | on_forced_save | self | normal | - | - | high | - | - | - |
| rogue.soulknife.rend_mind | on_attack_resolved | self | normal | rend_mind+psionic_energy_die | - | high | structural | FOLLOW DUR | Forces a save after Sneak Attack damage; the repeat save is `RepeatSave`, already built |
| rogue.thief.fast_hands | command | - | - | bonus_action | - | medium | structural | ACTION OBJECT | Utilize as a Bonus Action; usable objects are not modelled and magic items are out of scope |
| rogue.thief.thiefs_reflexes | none | - | - | - | - | high | structural | EXTRA-TURN | Turn order cannot seat one creature twice in round one |

### sorcerer

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| sorcerer.innate_sorcery | command | - | - | bonus_action+innate_sorcery | - | high | structural | DUR | 1 minute |
| sorcerer.innate_sorcery | on_declare_attack | self | normal | - | - | high | structural | WEAPON | context does not say it is a spell attack |
| sorcerer.innate_sorcery | on_forced_save | self | normal | - | - | high | structural | SAVEWHY | must be a spell's save |
| sorcerer.spellcasting | build | - | - | slot | - | high | - | - | - |
| sorcerer.font_of_magic | command | - | - | bonus_action+sorcery_point | - | high | structural | RESTORE | creates a spell slot |
| sorcerer.font_of_magic | command | - | - | slot | - | high | structural | RESTORE | free option: slot becomes Sorcery Points |
| sorcerer.metamagic | build | - | - | - | - | medium | structural | SPELLINFO | options known; the limit of one option per cast needs state shared by the options |
| sorcerer.sorcerous_restoration | on_short_rest | self | normal | - | long_rest | high | - | - | - |
| sorcerer.sorcery_incarnate | command | - | - | bonus_action+sorcery_point | - | high | structural | DUR | activates Innate Sorcery (1 minute) for 2 points when no uses are left |
| sorcerer.sorcery_incarnate | on_cast_spell | self | early | - | - | medium | structural | SPELLINFO #92 | raises the one-Metamagic limit to two; nothing records which options a cast carries |
| sorcerer.arcane_apotheosis | on_cast_spell | self | early | - | own_turn | medium | structural | ACTION | waives another feature's Sorcery Point cost, which that handler declares statically |
| sorcerer.aberrant.psionic_spells | build | - | - | - | - | high | - | - | - |
| sorcerer.aberrant.psionic_sorcery | command | - | - | sorcery_point | - | medium | structural | ACTION | points replace the slot cost; casting time stays the spell's own |
| sorcerer.aberrant.psychic_defenses | on_incoming_damage | target | normal | - | - | high | - | - | - |
| sorcerer.aberrant.psychic_defenses | on_saving_throw | target | normal | - | - | high | structural | SAVEWHY | must be against Charmed or Frightened |
| sorcerer.aberrant.revelation_in_flesh | command | - | - | bonus_action+sorcery_point | - | high | structural | SPEED #39 DUR | grants Fly or Swim Speed, sight of Invisible, and 5 ft escape from Grappled |
| sorcerer.aberrant.warping_implosion | command | - | - | action | long_rest | high | structural | RESTORE | area damage and pull expressible; only the 5-point restore is not |
| sorcerer.clockwork.clockwork_spells | build | - | - | - | - | high | - | - | - |
| sorcerer.clockwork.restore_balance | none | - | - | reaction+restore_balance | - | high | additive+structural | OBS-ATTACK OBS-TEST #39 #90 | another creature's D20 Test within 60 ft, before the roll |
| sorcerer.clockwork.restore_balance | on_incoming_attack_declared | target | late | reaction+restore_balance | - | medium | structural | #39 #40 | attack on the owner: granting the opposite mode cancels to a straight roll; only sight and 60 ft are missing |
| sorcerer.clockwork.bastion_of_law | command | - | - | action+sorcery_point | - | high | - | - | - |
| sorcerer.clockwork.bastion_of_law | on_incoming_damage | target | normal | bastion_of_law | - | high | structural | #92 | warded creature chooses how many d8s to spend |
| sorcerer.clockwork.trance_of_order | command | - | - | bonus_action | long_rest | high | structural | DUR RESTORE | 1 minute; 5 points restore the use |
| sorcerer.clockwork.trance_of_order | on_incoming_attack_declared | target | normal | - | - | medium | structural | ADV | no mutator voids Advantage; imposing Disadvantage is inexact when Disadvantage is already present |
| sorcerer.clockwork.trance_of_order | on_attack_rolled | self | normal | - | - | high | structural | D20 | d20 of 9 or lower becomes 10; context is read-only |
| sorcerer.clockwork.trance_of_order | on_saving_throw | target | normal | - | - | high | structural | D20 | same floor; concentration, death saves and initiative need it too |
| sorcerer.clockwork.trance_of_order | on_ability_check | self | normal | - | - | high | structural | D20 | same floor on ability checks |
| sorcerer.clockwork.clockwork_cavalcade | command | - | - | action | long_rest | high | structural | DISPEL RESTORE | healing expressible; dispel cannot tell which effects are spells or their level; 7 points restore the use |
| sorcerer.draconic.draconic_spells | build | - | - | - | - | high | - | - | - |
| sorcerer.draconic.draconic_resilience | build | - | - | - | - | high | - | - | - |
| sorcerer.draconic.elemental_affinity | none | - | - | - | - | high | additive+structural | SPELLDMG SPELLINFO | Charisma to one damage roll of a spell dealing the chosen type |
| sorcerer.draconic.elemental_affinity | on_incoming_damage | target | normal | - | - | high | - | - | - |
| sorcerer.draconic.dragon_wings | command | - | - | bonus_action | long_rest | high | structural | SPEED RESTORE | Fly Speed 60; 3 points restore the use |
| sorcerer.draconic.dragon_companion | command | - | - | action | long_rest | high | structural | COMPANION ACTION | summons a dragon, once without a slot |
| sorcerer.draconic.dragon_companion | on_cast_spell | self | early | - | - | medium | structural | SPELLINFO DUR | removes Concentration from this casting and sets a 1 minute duration |
| sorcerer.wild_magic.tides_of_chaos | on_declare_attack | self | normal | tides_of_chaos | - | high | - | - | - |
| sorcerer.wild_magic.tides_of_chaos | on_saving_throw | target | normal | tides_of_chaos | - | high | - | - | - |
| sorcerer.wild_magic.tides_of_chaos | on_ability_check | self | normal | tides_of_chaos | - | high | - | - | - |
| sorcerer.wild_magic.tides_of_chaos | on_cast_spell | self | normal | - | - | high | structural | RESTORE ROLL | a slot cast restores the use and rolls on the surge table |
| sorcerer.wild_magic.wild_magic_surge | on_cast_spell | self | normal | - | turn | high | structural | ROLL FOLLOW COMPANION FORM ACTION DICE RESTORE DUR | handler cannot roll d20 then d100 and branch; table rows need the rest |
| sorcerer.wild_magic.wild_magic_surge | on_turn_start | self | normal | - | - | high | structural | FOLLOW ROLL DUR | table rows: regain 5 HP each turn; roll again each turn |
| sorcerer.wild_magic.wild_magic_surge | on_incoming_damage | target | normal | - | - | high | structural | DUR | table rows: Resistance to all, Vulnerability; 1 minute |
| sorcerer.wild_magic.wild_magic_surge | on_incoming_attack_declared | target | normal | - | - | high | structural | DUR | table row: +2 AC for 1 minute |
| sorcerer.wild_magic.wild_magic_surge | on_saving_throw | target | normal | - | - | medium | structural | SAVEWHY DUR | table row: Disadvantage on saves against the next spell |
| sorcerer.wild_magic.bend_luck | none | - | - | reaction+sorcery_point | - | high | additive+structural | OBS-ATTACK OBS-TEST D20 #39 | adds or subtracts 1d4 after another creature's d20 is rolled |
| sorcerer.wild_magic.controlled_chaos | on_cast_spell | self | normal | - | - | medium | structural | ROLL | two surge rolls, use either; rides on Wild Magic Surge's own roll |
| sorcerer.wild_magic.tamed_surge | on_cast_spell | self | normal | - | long_rest | high | structural | #92 FOLLOW COMPANION FORM ACTION DICE RESTORE DUR | policy picks a table row; same row effects as Wild Magic Surge |

### warlock

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| warlock.pact_magic | build | - | - | - | - | high | - | - | - |
| warlock.magical_cunning | command | - | - | magical_cunning | - | medium | structural | RESTORE DUR | One-minute rite returns half the slots; ten rounds of casting, so realistically between fights |
| warlock.mystic_arcanum | build | - | - | - | - | high | - | - | - |
| warlock.eldritch_master | command | - | - | magical_cunning | - | medium | structural | RESTORE DUR | Raises Magical Cunning's restore to all slots; same one-minute rite |
| warlock.archfey.archfey_spells | build | - | - | - | - | high | - | - | - |
| warlock.archfey.steps_of_the_fey | command | - | - | steps_of_the_fey+bonus_action | - | high | - | - | - |
| warlock.archfey.steps_of_the_fey | on_declare_attack | self | normal | - | - | high | - | - | - |
| warlock.archfey.steps_of_the_fey | on_cast_spell | self | normal | - | - | medium | structural | FOLLOW #92 | Riders apply to any Misty Step cast, slot casts included: temp HP or forced save after teleport, option chosen |
| warlock.archfey.misty_escape | on_damage_taken | target | normal | steps_of_the_fey+reaction | - | medium | structural | FOLLOW #92 | Teleport, then chosen step (save, damage, temp HP) from a reaction; the cast may spend a slot instead |
| warlock.archfey.misty_escape | command | - | - | steps_of_the_fey+bonus_action | - | high | - | - | - |
| warlock.archfey.misty_escape | on_attack_resolved | self | normal | - | - | medium | additive | SPELLDMG | Ends Disappearing Step's Invisible; dealing damage without an attack or cast is unseen |
| warlock.archfey.misty_escape | on_cast_spell | self | normal | - | - | high | - | - | - |
| warlock.archfey.beguiling_defenses | on_incoming_damage | target | normal | beguiling_defenses+reaction | - | high | structural | #89 #39 | Must be an attack's hit by a seen attacker; a slot restores the use |
| warlock.archfey.beguiling_defenses | on_damage_taken | target | normal | - | - | high | structural | FOLLOW | Attacker's Wisdom save, then Psychic damage equal to damage taken |
| warlock.archfey.beguiling_defenses | on_effect_applied | self | early | - | - | high | - | - | an early veto on the arriving condition, as `conditions/petrified.py` writes it |
| warlock.archfey.bewitching_magic | on_cast_spell | self | normal | - | - | medium | structural | SPELLINFO FOLLOW | Needs school and casting time; Misty Step follows the cast. Hook must allow acting after the spell resolves |
| warlock.celestial.celestial_spells | build | - | - | - | - | high | - | - | - |
| warlock.celestial.healing_light | command | - | - | healing_light+bonus_action | - | high | - | - | - |
| warlock.celestial.radiant_soul | on_damage_roll | self | normal | - | turn | medium | additive | SPELLDMG | Any spell damage, save spells included, against one chosen target |
| warlock.celestial.radiant_soul | on_incoming_damage | target | normal | - | - | high | - | - | Resistance |
| warlock.celestial.celestial_resilience | on_short_rest | self | normal | - | - | high | structural | FOLLOW | Temp HP to self and up to five others; rest context has no other participants |
| warlock.celestial.celestial_resilience | on_long_rest | self | normal | - | - | high | structural | FOLLOW | As on_short_rest |
| warlock.celestial.celestial_resilience | on_resource_spent | self | normal | - | - | medium | structural | FOLLOW | Triggered by using Magical Cunning; temp HP to self and others |
| warlock.celestial.searing_vengeance | on_death_save | self | early | searing_vengeance | - | medium | structural | FOLLOW #90 | Replaces the save: heal half maximum, damage and Blind chosen creatures within 30 ft |
| warlock.celestial.searing_vengeance | none | - | - | searing_vengeance | - | high | additive | OBS-TEST | Another creature's death save, for an ally within 60 ft |
| warlock.fiend.dark_ones_blessing | on_kill | self | normal | - | - | high | - | - | `grant_temp_hp()` on the owner takes no dice |
| warlock.fiend.dark_ones_blessing | none | - | - | - | - | high | additive+structural | OBS-TEST #90 | Someone else reduces an enemy within 10 ft to 0; also needs side and distance |
| warlock.fiend.fiend_spells | build | - | - | - | - | high | - | - | - |
| warlock.fiend.dark_ones_own_luck | on_save_resolved | target | late | dark_ones_own_luck | - | high | structural | D20 | 1d10 is added after seeing the roll |
| warlock.fiend.dark_ones_own_luck | on_check_resolved | self | late | dark_ones_own_luck | - | high | structural | D20 | 1d10 is added after seeing the roll |
| warlock.fiend.fiendish_resilience | on_incoming_damage | target | normal | - | - | high | - | - | Resistance |
| warlock.fiend.hurl_through_hell | on_hit | self | normal | hurl_through_hell | turn | high | structural | FOLLOW COMBATANT OFF-BOARD | Save, then damage; Fiend creature type unknown; target leaves the grid until end of next turn. A slot restores the use |
| warlock.great_old_one.great_old_one_spells | build | - | - | - | - | high | - | - | - |
| warlock.great_old_one.psychic_spells | on_cast_spell | self | normal | - | - | medium | additive+structural | SPELLDMG BAG | Change the spell's damage type to Psychic; bags append only |
| warlock.great_old_one.clairvoyant_combatant | command | - | - | clairvoyant_combatant+bonus_action | - | high | - | - | - |
| warlock.great_old_one.clairvoyant_combatant | on_declare_attack | self | normal | - | - | high | - | - | - |
| warlock.great_old_one.clairvoyant_combatant | on_incoming_attack_declared | target | normal | - | - | high | - | - | - |
| warlock.great_old_one.eldritch_hex | on_saving_throw | target | normal | - | - | high | - | - | - |
| warlock.great_old_one.eldritch_hex | on_cast_spell | self | normal | - | - | medium | structural | SPELLINFO | Needs the ability chosen for Hex, and the rider must end or move with Hex |
| warlock.great_old_one.thought_shield | on_damage_taken | target | normal | - | - | high | structural | FOLLOW BY-TYPE | Reflects damage; taken amount is one total, so Psychic's share of a mixed hit is unknown |
| warlock.great_old_one.thought_shield | on_incoming_damage | target | normal | - | - | high | - | - | Resistance |
| warlock.great_old_one.create_thrall | on_cast_spell | self | normal | - | - | medium | structural | COMPANION SPELLINFO DUR | Drop Concentration, one-minute duration, temp HP on the summoned Aberration |
| warlock.great_old_one.create_thrall | on_hit | self | normal | - | turn | medium | structural | COMPANION COMBATANT | Handler sits on the Aberration; needs whether the target is under the Warlock's Hex |

### wizard

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| wizard.arcane_recovery | on_short_rest | self | normal | - | long_rest | high | - | - | - |
| wizard.spellcasting | build | - | - | slot | - | high | - | - | - |
| wizard.spell_mastery | command | - | - | action | - | medium | structural | ACTION | two spells cast at lowest level with no slot cost |
| wizard.spell_mastery | build | - | - | - | - | high | - | - | - |
| wizard.signature_spells | command | - | - | signature_spells | short_rest | medium | structural | ACTION | each of two spells once with no slot cost; casting time stays the spell's own |
| wizard.signature_spells | build | - | - | - | - | high | - | - | - |
| wizard.abjurer.abjuration_savant | build | - | - | - | - | high | - | - | - |
| wizard.abjurer.arcane_ward | on_incoming_damage | target | normal | arcane_ward | - | medium | structural | ABSORB | ward absorbs damage after Resistance and Vulnerability; reduce() is applied before them |
| wizard.abjurer.arcane_ward | on_cast_spell | self | normal | - | - | high | structural | SPELLINFO RESTORE | needs school; creates the ward once per Long Rest, later casts refill it |
| wizard.abjurer.arcane_ward | command | - | - | bonus_action+slot | - | high | structural | RESTORE | refills the ward's Hit Points |
| wizard.abjurer.projected_ward | none | - | - | reaction+arcane_ward | - | high | additive+structural | OBS-ATTACK #39 #90 ABSORB | another creature within 30 ft takes damage; ward absorbs it after its Resistances |
| wizard.abjurer.spell_breaker | command | - | - | bonus_action+slot | - | medium | structural | ACTION | Dispel Magic as a Bonus Action |
| wizard.abjurer.spell_breaker | on_ability_check | self | normal | - | - | high | structural | SAVEWHY | only Dispel Magic's check gets Proficiency Bonus |
| wizard.abjurer.spell_breaker | none | - | - | - | - | medium | structural | RESTORE | slot kept if the spell stops nothing; no hook reports a cast's outcome |
| wizard.abjurer.spell_breaker | build | - | - | - | - | high | - | - | - |
| wizard.abjurer.spell_resistance | on_saving_throw | target | normal | - | - | high | structural | SAVEWHY | only saves against spells |
| wizard.abjurer.spell_resistance | on_incoming_damage | target | normal | - | - | high | additive | SPELLDMG | only damage from spells |
| wizard.diviner.divination_savant | build | - | - | - | - | high | - | - | - |
| wizard.diviner.portent | none | - | - | portent | turn | high | additive+structural | OBS-TEST OBS-ATTACK D20 #39 | replaces another creature's D20 Test, chosen before the roll |
| wizard.diviner.portent | on_declare_attack | self | early | portent | turn | high | structural | D20 | own attack: d20 replaced by a stored number |
| wizard.diviner.portent | on_saving_throw | target | early | portent | turn | high | structural | D20 | own save: d20 replaced by a stored number |
| wizard.diviner.portent | on_ability_check | self | early | portent | turn | high | structural | D20 | own check: d20 replaced by a stored number |
| wizard.diviner.portent | on_long_rest | self | normal | - | - | medium | structural | ROLL | two d20s rolled and recorded as numbers |
| wizard.diviner.expert_divination | on_cast_spell | self | normal | - | - | high | structural | SPELLINFO RESTORE | needs school; regains a lower-level slot |
| wizard.diviner.the_third_eye | command | - | - | bonus_action | short_rest | high | structural | #39 ACTION LIGHT | Darkvision, or See Invisibility without a slot |
| wizard.diviner.greater_portent | build | - | - | - | - | high | - | - | - |
| wizard.evoker.evocation_savant | build | - | - | - | - | high | - | - | - |
| wizard.evoker.potent_cantrip | on_miss | self | normal | - | - | medium | additive+structural | SPELLDMG WEAPON | cannot tell the attack is a cantrip; the bag cannot be halved |
| wizard.evoker.potent_cantrip | none | - | - | - | - | medium | additive+structural | OBS-TEST SPELLDMG SAVEWHY | caster does not see the target's successful save, nor can it set half damage |
| wizard.evoker.sculpt_spells | on_cast_spell | self | normal | - | - | medium | structural | SPELLINFO #92 #90 | needs school; which creatures, and which are allies; queues an effect on each |
| wizard.evoker.sculpt_spells | on_save_resolved | target | normal | - | - | medium | structural | SAVEWHY HALFSAVE | succeed() exists; cannot limit to this spell or turn half damage into none |
| wizard.evoker.empowered_evocation | none | - | - | - | - | high | additive+structural | SPELLDMG SPELLINFO | Intelligence to one damage roll of an Evocation spell |
| wizard.evoker.overchannel | none | - | - | - | - | high | additive+structural | DICE SPELLDMG | maximum damage with a level 1-5 slot spell this turn |
| wizard.evoker.overchannel | on_cast_spell | self | normal | - | - | medium | structural | SPELLINFO FOLLOW PIERCE | later uses deal Necrotic damage to the owner, ignoring Resistance and Immunity |
| wizard.illusionist.illusion_savant | build | - | - | - | - | high | - | - | - |
| wizard.illusionist.improved_illusions | build | - | - | - | - | medium | - | - | assumes range and components of known Illusion spells are settled at construction |
| wizard.illusionist.improved_illusions | command | - | - | bonus_action | - | medium | structural | ACTION | Minor Illusion as a Bonus Action |
| wizard.illusionist.phantasmal_creatures | command | - | - | action | long_rest | high | structural | COMPANION ACTION | summons without a slot, at half Hit Points |
| wizard.illusionist.phantasmal_creatures | build | - | - | - | - | high | - | - | - |
| wizard.illusionist.illusory_self | on_hit_taken | target | late | reaction | short_rest | high | structural | D20 RESTORE | hit becomes a miss; a level 2+ slot restores the use |

### invocation

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| invocation.agonizing_blast | on_damage_roll | self | normal | - | - | medium | additive | SPELLDMG | Attack damage does not name the cantrip; save cantrips have no caster-side hook |
| invocation.armor_of_shadows | build | - | - | - | - | medium | - | - | At-will Mage Armor treated as already cast: an AC formula |
| invocation.ascendant_step | command | - | - | action | - | medium | structural | SPEED | Levitate at will: altitude and vertical movement are not modelled |
| invocation.devils_sight | none | - | - | - | - | high | structural | #39 LIGHT | No light or darkness areas, and no sight between creatures |
| invocation.devouring_blade | build | - | - | - | - | high | - | - | - |
| invocation.eldritch_mind | on_concentration_check | self | normal | - | - | high | - | - | - |
| invocation.eldritch_smite | on_hit | self | normal | slot | turn | high | structural | COMBATANT | Target size, for Prone on Huge or smaller |
| invocation.eldritch_spear | build | - | - | - | - | medium | - | - | Range of one chosen cantrip, fixed by level |
| invocation.fiendish_vigor | command | - | - | action | - | high | - | - | - |
| invocation.gaze_of_two_minds | command | - | - | bonus_action | - | medium | structural | ORIGIN | Later spells may originate from the linked creature's space; a cast always measures from the caster |
| invocation.gift_of_the_protectors | on_reduced_to_zero | target | normal | gift_of_the_protectors | long_rest | medium | - | - | the effect on each ally holds the Warlock's `Creature` and spends its one use |
| invocation.gift_of_the_protectors | on_encounter_start | global | normal | - | - | medium | structural | #90 | Placing the pre-written page effect needs to know which combatants are allies |
| invocation.investment_of_the_chain_master | command | - | - | bonus_action | - | high | structural | COMPANION | Familiar attacks on command; it also gets a speed and the Warlock's save DC |
| invocation.investment_of_the_chain_master | on_damage_roll | self | normal | - | - | medium | structural | COMPANION BAG | Familiar's physical damage becomes Necrotic or Radiant |
| invocation.investment_of_the_chain_master | none | - | - | reaction | - | high | additive | OBS-ATTACK | Seeing the familiar take damage, to grant Resistance with the Warlock's reaction |
| invocation.lifedrinker | on_hit | self | normal | hit_point_dice | turn | high | structural | FOLLOW #92 | Heal by a Hit Die roll; optional heal and damage type are choices. The die is only for the heal |
| invocation.master_of_myriad_forms | command | - | - | action | - | medium | structural | FORM | Alter Self can grant natural weapons; spell text is not in the batch |
| invocation.one_with_shadows | command | - | - | action | - | medium | structural | LIGHT | Legal only in Dim Light or Darkness; the grid has no light |
| invocation.otherworldly_leap | command | - | - | bonus_action | - | medium | structural | SPEED | Jump at will; jump distance is not modelled |
| invocation.pact_of_the_blade | build | - | - | - | - | medium | - | - | Charisma for the pact weapon's attack and damage, plus proficiency |
| invocation.pact_of_the_blade | on_damage_roll | self | normal | - | - | medium | structural | BAG #92 | Per-attack choice of the weapon's damage type; bags append only |
| invocation.pact_of_the_blade | command | - | - | bonus_action | - | high | - | - | - |
| invocation.pact_of_the_chain | command | - | - | - | - | medium | structural | COMPANION ACTION | Forgo one attack of the Attack action for the familiar to attack with its Reaction |
| invocation.pact_of_the_chain | command | - | - | action | - | high | structural | COMPANION | Cast Find Familiar |
| invocation.pact_of_the_tome | build | - | - | - | - | high | - | - | - |
| invocation.repelling_blast | on_hit | self | normal | - | - | high | structural | FOLLOW COMBATANT WEAPON | Push 10 ft; target size; which cantrip made the attack |
| invocation.thirsting_blade | build | - | - | - | - | high | - | - | - |
| invocation.witch_sight | none | - | - | - | - | high | structural | #39 | Truesight 30 ft: seeing Invisible creatures |

### maneuver

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| maneuver.ambush | on_initiative_roll | self | normal | superiority_die | - | high | - | - | - |
| maneuver.ambush | on_ability_check | self | normal | superiority_die | - | high | - | - | - |
| maneuver.bait_and_switch | command | - | - | superiority_die | - | medium | structural | AGAIN SQUARE | a second switch in one turn is not offered; nor a choice of spaces between two sizes |
| maneuver.bait_and_switch | on_incoming_attack_declared | target | normal | - | - | high | - | - | - |
| maneuver.commanders_strike | command | - | - | superiority_die | - | high | structural | ACTION | replaces one attack of the Attack action; the ally's attack spends its Reaction |
| maneuver.disarming_attack | on_hit | self | normal | superiority_die | - | high | structural | FOLLOW | die is expressible; the Strength save and the forced drop are not |
| maneuver.distracting_strike | on_hit | self | normal | superiority_die | - | high | - | - | - |
| maneuver.distracting_strike | on_incoming_attack_declared | target | normal | - | - | high | - | - | - |
| maneuver.evasive_footwork | command | - | - | bonus_action+superiority_die | - | high | - | - | - |
| maneuver.evasive_footwork | on_incoming_attack_declared | target | normal | - | - | high | - | - | - |
| maneuver.feinting_attack | command | - | - | bonus_action+superiority_die | - | high | - | - | - |
| maneuver.feinting_attack | on_declare_attack | self | normal | - | - | high | - | - | - |
| maneuver.feinting_attack | on_hit | self | normal | - | - | high | - | - | - |
| maneuver.goading_attack | on_hit | self | normal | superiority_die | - | high | structural | FOLLOW | die is expressible; the Wisdom save is not |
| maneuver.goading_attack | on_declare_attack | self | normal | - | - | high | - | - | - |
| maneuver.lunging_attack | command | - | - | bonus_action+superiority_die | - | high | - | - | - |
| maneuver.lunging_attack | on_hit | self | normal | - | - | medium | structural | WEAPON | whether the attack was part of the Attack action, and melee or thrown, is missing |
| maneuver.lunging_attack | on_move | self | normal | - | - | medium | - | - | marks a straight 5-foot route for the hit that follows |
| maneuver.maneuvering_attack | on_hit | self | normal | superiority_die | - | high | structural | FOLLOW #90 | die is expressible; granting an ally a Reaction move is not |
| maneuver.menacing_attack | on_hit | self | normal | superiority_die | - | high | structural | FOLLOW | die is expressible; the Wisdom save before Frightened is not |
| maneuver.parry | on_incoming_damage | target | normal | reaction+superiority_die | - | high | structural | #89 | whether the damage came from a melee attack roll |
| maneuver.precision_attack | on_miss | self | late | superiority_die | - | high | structural | D20 | adds the die after the miss and may turn it into a hit |
| maneuver.pushing_attack | on_hit | self | normal | superiority_die | - | high | structural | FOLLOW COMBATANT | save and push are follow-ups; target's size missing |
| maneuver.rally | command | - | - | bonus_action+superiority_die | - | high | - | - | - |
| maneuver.riposte | none | - | - | reaction+superiority_die | - | high | additive+structural | OBS-ATTACK FOLLOW | no hook tells the defender it was missed; then makes an attack |
| maneuver.sweeping_attack | on_hit | self | normal | superiority_die | - | high | structural | FOLLOW #90 COMBATANT #92 DECLARED-AC | damages a second creature near the target; needs the attack total, its AC, and which creature |
| maneuver.trip_attack | on_hit | self | normal | superiority_die | - | high | structural | FOLLOW COMBATANT | save before Prone is a follow-up; target's size missing |

### metamagic

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| metamagic.careful_spell | on_cast_spell | self | normal | sorcery_point | - | medium | structural | #92 #90 SPELLINFO | which creatures, and which are allies; whether the spell forces a save; queues an effect on each |
| metamagic.careful_spell | on_save_resolved | target | normal | - | - | medium | structural | SAVEWHY HALFSAVE | succeed() exists; cannot limit to this spell or turn half damage into none |
| metamagic.distant_spell | on_cast_spell | self | early | sorcery_point | - | medium | structural | SPELLINFO | cannot alter range; targets are already chosen when the hook fires |
| metamagic.empowered_spell | none | - | - | sorcery_point | - | high | additive+structural | DICE SPELLDMG | rerolls up to Charisma modifier damage dice of a spell |
| metamagic.extended_spell | on_cast_spell | self | early | sorcery_point | - | medium | structural | SPELLINFO DUR | doubles the spell's duration |
| metamagic.extended_spell | on_concentration_check | self | normal | - | - | high | structural | SPELLINFO | - |
| metamagic.heightened_spell | on_cast_spell | self | normal | sorcery_point | - | medium | structural | #92 SPELLINFO | which target; whether the spell forces a save; queues an effect on it |
| metamagic.heightened_spell | on_saving_throw | target | normal | - | - | medium | structural | SAVEWHY | Disadvantage only on saves against this spell |
| metamagic.quickened_spell | on_cast_spell | self | early | sorcery_point+bonus_action | - | medium | structural | ACTION SPELLINFO | casting time becomes a Bonus Action; also bars other level 1+ spells this turn |
| metamagic.seeking_spell | on_miss | self | late | sorcery_point | - | high | structural | D20 WEAPON | rerolls the d20; context does not say it is a spell attack |
| metamagic.subtle_spell | on_cast_spell | self | early | sorcery_point | - | medium | structural | SPELLINFO | cannot alter components; matters only against Counterspell |
| metamagic.transmuted_spell | on_cast_spell | self | early | sorcery_point | - | medium | structural | SPELLINFO #92 | cannot alter damage type; which new type |
| metamagic.twinned_spell | on_cast_spell | self | early | sorcery_point | - | medium | structural | SPELLINFO | cannot raise effective level or add the extra target |

### feat

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| feat.alert | on_initiative_roll | self | normal | - | - | high | structural | SEAT-SWAP | Proficiency bonus is fine; swapping seats with an ally after the rolls has no mutator or fact |
| feat.archery | on_declare_attack | self | normal | - | - | high | - | - | - |
| feat.athlete | none | - | - | - | - | medium | structural | SPEED TERRAIN | Standing from Prone for 5 ft instead of half Speed; a Climb Speed and jumping do not matter on an open field |
| feat.blessed_warrior | build | - | - | - | - | high | - | - | - |
| feat.blind_fighting | none | - | - | - | - | high | structural | #39 | Blindsight 10 ft: seeing Invisible or obscured attackers |
| feat.boon_of_combat_prowess | on_miss | self | late | - | own_turn | high | structural | D20 | Turns a miss into a hit; budget returns at the start of the owner's next turn |
| feat.boon_of_dimensional_travel | command | - | - | - | - | medium | additive | ON-ACTION | Free teleport Command, legal only immediately after an Attack or Magic action; nothing reports which action was just taken |
| feat.boon_of_energy_resistance | on_incoming_damage | target | normal | - | - | high | - | - | - |
| feat.boon_of_energy_resistance | on_damage_taken | target | normal | reaction | - | high | structural | FOLLOW #90 | Forces a save and deals damage to another creature, chosen within 60 ft, who is no participant |
| feat.boon_of_fate | on_attack_rolled | self | late | improve_fate | - | medium | structural | D20 #92 | 2d4 bonus or penalty after the result is known; pool also returns on rolling Initiative |
| feat.boon_of_fate | on_save_resolved | target | late | improve_fate | - | medium | structural | D20 | Own save, after the result is known |
| feat.boon_of_fate | on_check_resolved | self | late | improve_fate | - | medium | structural | D20 | Own check |
| feat.boon_of_fate | none | - | - | improve_fate | - | high | additive+structural | OBS-ATTACK OBS-TEST #90 D20 | Another creature's attack, check or save within 60 ft, altered after the result |
| feat.boon_of_fortitude | on_heal | target | normal | - | own_turn | high | - | - | - |
| feat.boon_of_fortitude | build | - | - | - | - | high | - | - | - |
| feat.boon_of_irresistible_offense | on_damage_roll | self | normal | - | - | medium | structural | PIERCE | The attacker cannot make its Bludgeoning, Piercing or Slashing damage ignore the target's Resistance |
| feat.boon_of_irresistible_offense | on_hit | self | normal | - | - | high | - | - | - |
| feat.boon_of_irresistible_offense | on_attack_rolled | self | normal | - | - | medium | - | - | Remembers a natural 20 for on_hit, whose outcome shows only a critical hit |
| feat.boon_of_recovery | on_reduced_to_zero | target | normal | last_stand | long_rest | high | structural | FOLLOW | prevent() leaves 1 HP; healing half of maximum from the handler is missing |
| feat.boon_of_recovery | command | - | - | recovery_dice+bonus_action | - | high | - | - | - |
| feat.boon_of_speed | command | - | - | bonus_action | - | high | - | - | - |
| feat.boon_of_speed | build | - | - | - | - | high | - | - | - |
| feat.boon_of_spell_recall | on_cast_spell | self | normal | - | - | medium | structural | RESTORE ROLL | Refunds the slot when a 1d4 matches its level; a handler can neither roll a deciding die nor refund |
| feat.boon_of_the_night_spirit | on_incoming_damage | target | normal | - | - | high | structural | LIGHT | Resistance only while in Dim Light or Darkness |
| feat.boon_of_the_night_spirit | command | - | - | bonus_action | - | high | structural | LIGHT | Legal only in Dim Light or Darkness; gives Invisible |
| feat.boon_of_the_night_spirit | none | - | - | - | - | high | additive | ON-ACTION | Invisible ends right after the owner takes any action, Bonus Action or Reaction |
| feat.boon_of_truesight | none | - | - | - | - | high | structural | #39 | Truesight 60 ft: seeing Invisible creatures and through magical Darkness |
| feat.charger | on_hit | self | normal | - | own_turn | high | structural | FOLLOW #40 #92 COMBATANT WEAPON STRAIGHT | 1d8 or push: choice, straight-line approach toward target, target's size, and whether part of the Attack action |
| feat.charger | on_move | self | normal | - | - | medium | - | - | Remembers the last route; whether it led toward the target is the on_hit row's gap |
| feat.charger | none | - | - | - | - | high | additive | ON-ACTION | Dash adds 10 ft; no hook fires when the owner Dashes |
| feat.chef | command | - | - | bolstering_treat+bonus_action | - | high | structural | GRANT TOOL DAYS | Owner eating is fine; another creature eating a treat needs a Command on its own turn |
| feat.chef | on_short_rest | self | normal | - | - | high | structural | #125 | The extra 1d8 of a meal goes to whoever spends Hit Point Dice in the rest |
| feat.crossbow_expert | on_declare_attack | self | normal | - | - | high | structural | ADV | Close-combat Disadvantage is imposed by the engine; no mutator removes one source |
| feat.crossbow_expert | on_damage_roll | self | normal | - | - | high | structural | WEAPON | Missing: whether this is the Light property's extra attack |
| feat.crossbow_expert | build | - | - | - | - | high | - | - | - |
| feat.crusher | on_hit | self | normal | - | turn | high | structural | FOLLOW COMBATANT SQUARE | Push 5 ft; target's size. The critical-hit effect is applied here and is expressible |
| feat.crusher | on_incoming_attack_declared | target | normal | - | - | high | - | - | - |
| feat.defense | build | - | - | - | - | high | - | - | - |
| feat.defensive_duelist | on_hit_taken | target | late | reaction | - | high | structural | D20 WEAPON | AC bonus after the hit is known may turn it into a miss; missing whether the attack is melee (thrown, spell) |
| feat.defensive_duelist | on_incoming_attack_declared | target | normal | - | - | high | structural | WEAPON | Lingering AC against melee attacks; missing whether the attack is melee (thrown, spell) |
| feat.druidic_warrior | build | - | - | - | - | high | - | - | - |
| feat.dual_wielder | command | - | - | bonus_action | own_turn | medium | - | - | Needs an Attack-action attack with a Light weapon this turn; assumed readable from the owner's own economy |
| feat.dual_wielder | none | - | - | - | - | high | structural | SWAP | Quick Draw: a second weapon drawn or stowed where one is, neither of them Two-Handed |
| feat.dueling | on_damage_roll | self | normal | - | - | high | - | - | - |
| feat.durable | on_death_save | self | normal | - | - | high | - | - | - |
| feat.durable | command | - | - | hit_point_dice+bonus_action | - | high | - | - | - |
| feat.elemental_adept | on_damage_roll | self | normal | - | - | medium | additive+structural | SPELLDMG PIERCE DICE | Spell damage of the chosen type ignores Resistance and its 1s count as 2s |
| feat.fey_touched | build | - | - | - | - | high | - | - | - |
| feat.grappler | on_declare_attack | self | normal | - | - | medium | - | - | Whether the target is Grappled by the owner is assumed readable from the owner's own grapples |
| feat.grappler | on_hit | self | normal | - | turn | high | structural | FOLLOW WEAPON | Grapple after an Unarmed Strike hit forces a save; missing whether part of the Attack action |
| feat.grappler | none | - | - | - | - | high | structural | SPEED COMBATANT | No extra movement cost to drag a grappled creature of the owner's size or smaller |
| feat.great_weapon_fighting | on_damage_roll | self | normal | - | - | high | structural | DICE WEAPON | 1s and 2s count as 3; missing two-handed grip of a Versatile weapon |
| feat.great_weapon_master | on_damage_roll | self | normal | - | - | high | structural | WEAPON | Missing: whether the attack is part of the Attack action on the owner's turn |
| feat.great_weapon_master | command | - | - | bonus_action | - | high | - | - | - |
| feat.great_weapon_master | on_attack_resolved | self | normal | - | - | medium | - | - | Remembers a Melee critical hit, or a defender at 0 HP, to make Hew legal |
| feat.healer | command | - | - | healers_kit+action | - | medium | structural | TOOL OBJECT | Spends the target's own Hit Point Die |
| feat.healer | on_healing_given | self | normal | - | - | high | additive+structural | #17 DICE | Rerolling 1s on healing spells the owner casts, and on its Battle Medic |
| feat.heavily_armored | build | - | - | - | - | high | - | - | - |
| feat.heavy_armor_master | on_incoming_damage | target | normal | - | - | high | structural | #23 #89 | Reduces only Bludgeoning, Piercing and Slashing, and only from an attack's hit |
| feat.inspiring_leader | on_encounter_start | global | normal | - | - | high | structural | FOLLOW #90 UNASKED | Temporary HP to up to six allies, none of them participants in the rest event, so given as the next fight begins |
| feat.inspiring_leader | on_short_rest | self | normal | - | - | high | - | - | Lets it be given again |
| feat.inspiring_leader | on_long_rest | self | normal | - | - | high | - | - | Same as on_short_rest |
| feat.interception | none | - | - | reaction | - | high | additive+structural | OBS-ATTACK #90 | Reduces damage from a hit on a creature within 5 ft |
| feat.lightly_armored | build | - | - | - | - | high | - | - | - |
| feat.lucky | on_declare_attack | self | normal | luck_point | - | high | structural | UNSEEN-DISADVANTAGE | Advantage the target gives comes after the choice |
| feat.lucky | on_incoming_attack_declared | target | normal | luck_point | - | high | - | - | - |
| feat.lucky | on_saving_throw | target | normal | luck_point | - | high | - | - | - |
| feat.lucky | on_concentration_check | self | normal | luck_point | - | high | - | - | - |
| feat.lucky | on_ability_check | self | normal | luck_point | - | high | - | - | - |
| feat.lucky | on_initiative_roll | self | normal | luck_point | - | high | - | - | - |
| feat.lucky | on_death_save | self | normal | luck_point | - | high | - | - | - |
| feat.mage_slayer | on_save_resolved | target | late | guarded_mind | short_rest | high | - | - | - |
| feat.mage_slayer | on_observed_damage | observer | normal | - | - | high | - | - | Notes whose damage the next Concentration save is for, a spell's too |
| feat.mage_slayer | on_observed_test | observer | normal | - | - | high | additive | OBS-TEST | Disadvantage on that save |
| feat.magic_initiate | build | - | - | - | - | high | - | - | - |
| feat.medium_armor_master | build | - | - | - | - | high | - | - | - |
| feat.moderately_armored | build | - | - | - | - | high | - | - | - |
| feat.mounted_combatant | on_declare_attack | self | normal | - | - | high | structural | COMPANION COMBATANT #90 | Needs a mount; target's size, and its distance to the mount |
| feat.mounted_combatant | none | - | - | - | - | high | structural | COMPANION | Mount's Dexterity saves and redirecting hits from mount to rider |
| feat.musician | on_encounter_start | global | normal | - | - | high | structural | #90 #124 TOOL | Heroic Inspiration to allies, who are not participants in the rest event, so given as the next fight begins |
| feat.musician | on_short_rest | self | normal | - | - | high | - | - | Lets it be given again |
| feat.musician | on_long_rest | self | normal | - | - | high | - | - | Same as on_short_rest |
| feat.musician | none | - | - | heroic_inspiration | - | high | structural | D20 DICE ANY-DIE PLAYER | Heroic Inspiration rerolls any die just rolled |
| feat.piercer | on_damage_rolled | self | normal | - | turn | high | structural | DICE | Rerolls one damage die after it is seen |
| feat.piercer | on_hit | self | normal | - | - | high | structural | BAG | One additional die on a critical hit; any dice added to the bag are doubled |
| feat.poisoner | command | - | - | poison_dose+bonus_action | - | high | structural | DUR TOOL | Coating lasts 1 minute or until it deals damage |
| feat.poisoner | on_attack_resolved | self | normal | - | - | high | structural | FOLLOW | Coated weapon's damage forces a Constitution save, then deals 2d8 Poison and Poisoned |
| feat.poisoner | on_damage_roll | self | normal | - | - | medium | additive+structural | PIERCE SPELLDMG OWN-ROLL | Any Poison damage the owner rolls ignores Resistance |
| feat.polearm_master | command | - | - | bonus_action | - | high | - | - | - |
| feat.polearm_master | none | - | - | reaction | - | high | additive+structural | #22 FOLLOW | Melee attack against a creature entering the owner's reach |
| feat.protection | none | - | - | reaction | - | high | additive+structural | OBS-ATTACK #90 | Sees an attack on another creature within 5 ft and imposes Disadvantage |
| feat.protection | on_incoming_attack_declared | target | normal | - | - | high | structural | #90 | Effect on the protected ally; holds only while the owner remains within 5 ft |
| feat.resilient | build | - | - | - | - | high | - | - | - |
| feat.ritual_caster | build | - | - | - | - | high | - | - | - |
| feat.savage_attacker | on_damage_rolled | self | normal | - | turn | high | structural | DICE | Rolls the weapon's dice twice and uses either roll |
| feat.sentinel | on_observed_attack_resolved | observer | normal | reaction | - | high | additive+structural | OBS-ATTACK #90 FOLLOW | Opportunity Attack when a creature within 5 ft hits someone else: `ctx.follow_up(MakeOpportunityAttack(...))` |
| feat.sentinel | on_observed_action | observer | normal | reaction | - | high | additive+structural | ON-ACTION #90 FOLLOW | The same when one Disengages |
| feat.sentinel | on_hit | self | normal | - | - | high | structural | WEAPON | Speed 0 this turn; missing whether the attack is an Opportunity Attack |
| feat.shadow_touched | build | - | - | - | - | high | - | - | - |
| feat.sharpshooter | on_declare_attack | self | normal | - | - | high | structural | ADV COVER | Close-combat and long-range Disadvantage are imposed by the engine; no mutator removes one source |
| feat.shield_master | on_attack_resolved | self | normal | - | own_turn | high | structural | FOLLOW #92 #40 WEAPON | Save, then push or Prone, unless the hit killed it |
| feat.shield_master | on_save_resolved | target | late | reaction | - | high | structural | HALFSAVE | Needs to know the save halves damage, and to make a success deal none |
| feat.skulker | on_ability_check | self | normal | - | - | high | structural | HIDE | No check says that it is part of the Hide action |
| feat.skulker | none | - | - | - | - | high | structural | #39 HIDE | Blindsight 10 ft; a miss while hidden does not reveal the owner |
| feat.slasher | on_hit | self | normal | - | turn | high | - | - | - |
| feat.slasher | on_declare_attack | self | normal | - | - | high | - | - | - |
| feat.speedy | on_incoming_attack_declared | target | normal | - | - | high | structural | WEAPON | Missing: whether the attack is an Opportunity Attack |
| feat.speedy | on_action_taken | self | normal | - | - | high | additive+structural | SPEED ON-ACTION | After Dashing, Difficult Terrain costs nothing extra this turn |
| feat.speedy | none | - | - | - | - | high | structural | SPEED | 10 feet more Speed, an effect with no end |
| feat.spell_sniper | on_declare_attack | self | normal | - | - | high | structural | ADV WEAPON | Close-combat Disadvantage cannot be removed; missing whether this is a spell attack |
| feat.spell_sniper | build | - | - | - | - | high | - | - | - |
| feat.tavern_brawler | on_hit | self | normal | - | turn | high | structural | FOLLOW WEAPON | Push 5 ft; missing whether part of the Attack action on the owner's turn |
| feat.tavern_brawler | on_damage_roll | self | normal | - | - | high | structural | DICE | Rerolls 1s on Unarmed Strike damage dice |
| feat.tavern_brawler | build | - | - | - | - | high | structural | IMPROVISED | - |
| feat.telekinetic | command | - | - | bonus_action | - | high | structural | UNASKED | An ally is shoved only while an enemy could be |
| feat.telekinetic | build | - | - | - | - | high | - | - | Mage Hand is debt #117 |
| feat.thrown_weapon_fighting | on_damage_roll | self | normal | - | - | high | structural | WEAPON | Missing: whether the weapon was thrown or used in melee |
| feat.tough | build | - | - | - | - | high | - | - | - |
| feat.two_weapon_fighting | on_damage_roll | self | normal | - | - | high | structural | WEAPON | Missing: whether this is the Light property's extra attack |
| feat.unarmed_fighting | on_damage_roll | self | normal | - | - | medium | structural | BAG | 1d6, or 1d8 with empty hands, replaces the strike's normal damage at the roll |
| feat.unarmed_fighting | on_turn_start | self | normal | - | own_turn | high | structural | FOLLOW #90 | Deals 1d4 to a creature Grappled by the owner, who is not a participant |
| feat.war_caster | on_concentration_check | self | normal | - | - | high | - | - | - |
| feat.war_caster | on_leave_reach | observer | normal | reaction | - | high | structural | FOLLOW ACTION | Casts a one-action, single-target spell in place of the Opportunity Attack, against a creature that leaves reach: `ctx.origin` is not `ctx.destination` |
| feat.weapon_master | build | - | - | - | - | high | - | - | - |

### mastery

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| mastery.cleave | on_attack_resolved | self | normal | - | turn | medium | structural | FOLLOW #90 WEAPON | Extra attack on a second creature; context does not separate melee from thrown |
| mastery.graze | on_miss | self | normal | - | - | high | structural | #89 VULN | Ability used is not in MissContext |
| mastery.nick | command | - | - | - | turn | high | structural | ACTION | Light extra attack made inside the Attack action instead of costing the Bonus Action |
| mastery.push | on_hit | self | normal | - | - | high | structural | FOLLOW COMBATANT | Push 10 ft; target size needed |
| mastery.sap | on_hit | self | normal | - | - | high | - | - | - |
| mastery.sap | on_declare_attack | self | normal | - | - | high | - | - | Effect on the target: Disadvantage, used up by its next attack |
| mastery.slow | on_attack_resolved | self | normal | - | - | high | - | - | damage_dealt above 0; the effect is a non-stacking Speed reduction |
| mastery.topple | on_hit | self | normal | - | - | high | structural | FOLLOW #89 | Forces a save; the DC needs the ability used |
| mastery.vex | on_attack_resolved | self | normal | - | - | high | - | - | damage_dealt above 0; effect on self naming the target |
| mastery.vex | on_declare_attack | self | normal | - | - | high | - | - | Advantage, used up by the next attack on that creature |

### species

| feature_id | hook | scope | phase | resource | once_per | confidence | gap_kind | gap | note |
|---|---|---|---|---|---|---|---|---|---|
| species.aasimar.celestial_resistance | on_incoming_damage | target | normal | - | - | high | - | - | - |
| species.aasimar.darkvision | build | - | - | - | - | high | structural | #39 LIGHT | Darkvision is a build fact, but nothing reads it |
| species.aasimar.healing_hands | command | - | - | healing_hands+action | long_rest | high | - | - | - |
| species.aasimar.light_bearer | build | - | - | - | - | high | structural | LIGHT | - |
| species.aasimar.celestial_revelation | command | - | - | celestial_revelation+bonus_action | long_rest | high | structural | DUR SPEED LIGHT | Lasts 1 minute; Heavenly Wings grants a Fly Speed. Necrotic Shroud's save fits the Command |
| species.aasimar.celestial_revelation | on_attack_resolved | self | normal | - | own_turn | high | additive+structural | SPELLDMG FOLLOW DEALT | Extra damage equal to proficiency; damage from the owner's save spells is not seen |
| species.aasimar.celestial_revelation | on_turn_end | self | normal | - | - | high | structural | FOLLOW #90 | Inner Radiance damages every creature within 10 ft |
| species.dragonborn.draconic_ancestry | build | - | - | - | - | high | - | - | `lineage:` in a build |
| species.dragonborn.breath_weapon | command | - | - | breath_weapon+action | - | high | structural | ACTION | Replaces one attack of the Attack action |
| species.dragonborn.damage_resistance | on_incoming_damage | target | normal | - | - | high | - | - | - |
| species.dragonborn.darkvision | build | - | - | - | - | high | structural | #39 LIGHT | Darkvision is a build fact, but nothing reads it |
| species.dragonborn.draconic_flight | command | - | - | draconic_flight+bonus_action | long_rest | high | structural | SPEED DUR | Grants a Fly Speed |
| species.dragonborn.draconic_flight | on_condition_gained | self | normal | - | - | medium | - | - | Ends on Incapacitated; assumes conditions that include Incapacitated are recognisable |
| species.dwarf.darkvision | build | - | - | - | - | high | structural | #39 LIGHT | Darkvision is a build fact, but nothing reads it |
| species.dwarf.dwarven_resilience | on_incoming_damage | target | normal | - | - | high | - | - | - |
| species.dwarf.dwarven_resilience | on_saving_throw | target | normal | - | - | high | structural | SAVEWHY | Only saves to avoid or end Poisoned |
| species.dwarf.dwarven_toughness | build | - | - | - | - | high | - | - | The Builder's |
| species.dwarf.stonecunning | command | - | - | stonecunning+bonus_action | - | medium | structural | #39 DUR TERRAIN | Tremorsense matters only for unseen creatures, and only on a stone surface |
| species.elf.darkvision | build | - | - | - | - | high | structural | #39 LIGHT | Darkvision is a build fact, but nothing reads it |
| species.elf.elven_lineage | build | - | - | - | - | high | structural | LIGHT | The Speed is the Builder's; the spells are debt #117 |
| species.elf.fey_ancestry | on_saving_throw | target | normal | - | - | high | structural | SAVEWHY | Only saves to avoid or end Charmed |
| species.elf.trance | on_effect_applied | self | early | - | - | medium | - | - | magical sleep, recognised by the arriving effect; no such effect exists yet |
| species.gnome.darkvision | build | - | - | - | - | high | structural | #39 LIGHT | Darkvision is a build fact, but nothing reads it |
| species.gnome.gnomish_cunning | on_saving_throw | target | normal | - | - | high | - | - | - |
| species.gnome.gnomish_lineage | build | - | - | - | - | high | - | - | The spells are debt #117 |
| species.goliath.giant_ancestry | build | - | - | giant_ancestry | - | high | - | - | The uses; each boon is a feature of its own |
| species.goliath.clouds_jaunt | command | - | - | giant_ancestry+bonus_action | - | high | structural | SQUARE | - |
| species.goliath.fires_burn | on_attack_resolved | self | normal | giant_ancestry | - | high | structural | FOLLOW DEALT | Only after a hit that dealt damage |
| species.goliath.frosts_chill | on_attack_resolved | self | normal | giant_ancestry | - | high | structural | FOLLOW SPEED DEALT | Only after a hit that dealt damage |
| species.goliath.hills_tumble | on_attack_resolved | self | normal | giant_ancestry | - | high | structural | COMBATANT | Needs the target's size; only after a hit that dealt damage |
| species.goliath.stones_endurance | on_incoming_damage | target | normal | giant_ancestry+reaction | - | high | structural | ROLL | - |
| species.goliath.storms_thunder | on_damage_taken | target | normal | giant_ancestry+reaction | - | high | structural | FOLLOW #40 | Deals 1d8 to the attacker, if within 60 ft |
| species.goliath.large_form | command | - | - | large_form+bonus_action | long_rest | high | structural | FORM SPEED DUR | Size becomes Large and Speed rises by 10 ft |
| species.goliath.large_form | on_ability_check | self | normal | - | - | high | - | - | - |
| species.goliath.powerful_build | on_ability_check | self | normal | - | - | high | structural | SAVEWHY WEIGHT | Only checks to end Grappled |
| species.halfling.brave | on_saving_throw | target | normal | - | - | high | structural | SAVEWHY | Only saves to avoid or end Frightened |
| species.halfling.halfling_nimbleness | build | - | - | - | - | high | structural | SPEED | An effect with the movement rule `PASSES_LARGER` |
| species.halfling.luck | on_attack_rolled | self | normal | - | - | high | structural | D20 REROLLED | Rerolls a natural 1 |
| species.halfling.luck | on_save_resolved | target | normal | - | - | high | structural | D20 REROLLED | rerolls a natural 1 |
| species.halfling.luck | on_check_resolved | self | normal | - | - | high | structural | D20 REROLLED | Initiative too; concentration and death saves arrive as saves |
| species.halfling.naturally_stealthy | none | - | - | - | - | medium | structural | #39 #90 COMBATANT HIDE | Hiding behind a larger creature: who obscures whom, and its size |
| species.human.resourceful | on_long_rest | self | normal | - | - | high | - | - | - |
| species.human.resourceful | none | - | - | heroic_inspiration | - | high | structural | D20 DICE ANY-DIE PLAYER | Heroic Inspiration rerolls any die just rolled |
| species.orc.adrenaline_rush | command | - | - | adrenaline_rush+bonus_action | - | high | - | - | - |
| species.orc.darkvision | build | - | - | - | - | high | structural | #39 LIGHT | Darkvision is a build fact, but nothing reads it |
| species.orc.relentless_endurance | on_reduced_to_zero | target | normal | relentless_endurance | long_rest | high | - | - | - |
| species.tiefling.darkvision | build | - | - | - | - | high | structural | #39 LIGHT | Darkvision is a build fact, but nothing reads it |
| species.tiefling.fiendish_legacy | on_incoming_damage | target | normal | - | - | high | - | - | - |
| species.tiefling.fiendish_legacy | build | - | - | - | - | high | - | - | - |
| species.tiefling.otherworldly_presence | build | - | - | - | - | high | - | - | The cantrip is debt #117 |

## Excluded

A build choice names the key of `builds/schema.py` that makes it, or the
`ROADMAP.md` row that will; level 19 is past the limit of 12.

| feature_id | reason |
|---|---|
| barbarian.barbarian_subclass | heading |
| barbarian.ability_score_improvement | build choice: `feats` |
| barbarian.subclass_feature | heading |
| barbarian.epic_boon | build choice: level 19 |
| barbarian.berserker.path_of_the_berserker | heading |
| barbarian.wild_heart.path_of_the_wild_heart | heading |
| barbarian.wild_heart.animal_speaker | exploration |
| barbarian.wild_heart.nature_speaker | exploration |
| barbarian.world_tree.path_of_the_world_tree | heading |
| barbarian.zealot.path_of_the_zealot | heading |
| bard.expertise | build choice: `expertise` |
| bard.bard_subclass | heading |
| bard.ability_score_improvement | build choice: `feats` |
| bard.subclass_feature | heading |
| bard.epic_boon | build choice: level 19 |
| bard.dance.college_of_dance | heading |
| bard.dance.dance_virtuoso | social |
| bard.dance.dazzling_footwork | pointer |
| bard.glamour.college_of_glamour | heading |
| bard.lore.college_of_lore | heading |
| bard.lore.bonus_proficiencies | build choice: `subclass_skills` |
| bard.valor.college_of_valor | heading |
| cleric.divine_order | pointer |
| cleric.cleric_subclass | heading |
| cleric.ability_score_improvement | build choice: `feats` |
| cleric.subclass_feature | heading |
| cleric.blessed_strikes | pointer |
| cleric.epic_boon | build choice: level 19 |
| cleric.life.life_domain | heading |
| cleric.light.light_domain | heading |
| cleric.trickery.trickery_domain | heading |
| cleric.trickery.blessing_of_the_trickster | exploration |
| cleric.war.war_domain | heading |
| druid.druidic | exploration |
| druid.primal_order | pointer |
| druid.druid_subclass | heading |
| druid.ability_score_improvement | build choice: `feats` |
| druid.subclass_feature | heading |
| druid.elemental_fury | pointer |
| druid.epic_boon | build choice: level 19 |
| druid.land.circle_of_the_land | heading |
| druid.moon.circle_of_the_moon | heading |
| druid.sea.circle_of_the_sea | heading |
| druid.stars.circle_of_the_stars | heading |
| fighter.fighting_style | build choice: `fighting_style` |
| fighter.fighter_subclass | heading |
| fighter.ability_score_improvement | build choice: `feats` |
| fighter.subclass_feature | heading |
| fighter.epic_boon | build choice: level 19 |
| fighter.battle_master.battle_master | heading |
| fighter.battle_master.maneuver_options | pointer |
| fighter.battle_master.student_of_war | build choice: `subclass_skills` |
| fighter.battle_master.know_your_enemy | already known |
| fighter.champion.champion | heading |
| fighter.champion.additional_fighting_style | build choice: `additional_fighting_style` |
| fighter.eldritch_knight.eldritch_knight | heading |
| fighter.psi_warrior.psi_warrior | heading |
| fighter.psi_warrior.telekinetic_adept | pointer |
| monk.monk_subclass | heading |
| monk.ability_score_improvement | build choice: `feats` |
| monk.slow_fall | exploration |
| monk.subclass_feature | heading |
| monk.acrobatic_movement | exploration |
| monk.epic_boon | build choice: level 19 |
| monk.elements.warrior_of_the_elements | heading |
| monk.elements.manipulate_elements | exploration |
| monk.mercy.warrior_of_mercy | heading |
| monk.mercy.implements_of_mercy | build choice: `subclass` |
| monk.open_hand.warrior_of_the_open_hand | heading |
| monk.shadow.shadow_arts | pointer |
| monk.shadow.shadowy_figments | exploration |
| monk.shadow.warrior_of_shadow | heading |
| paladin.fighting_style | build choice: `fighting_style` |
| paladin.divine_sense | exploration |
| paladin.paladin_subclass | heading |
| paladin.ability_score_improvement | build choice: `feats` |
| paladin.subclass_feature | heading |
| paladin.epic_boon | build choice: level 19 |
| paladin.ancients.oath_of_the_ancients | heading |
| paladin.devotion.oath_of_devotion | heading |
| paladin.glory.oath_of_glory | heading |
| paladin.vengeance.oath_of_vengeance | heading |
| ranger.deft_explorer | build choice: `expertise` |
| ranger.fighting_style | build choice: `fighting_style` |
| ranger.ranger_subclass | heading |
| ranger.ability_score_improvement | build choice: `feats` |
| ranger.subclass_feature | heading |
| ranger.expertise | build choice: `expertise` |
| ranger.epic_boon | build choice: level 19 |
| ranger.beast_master.beast_master | heading |
| ranger.fey_wanderer.fey_wanderer | heading |
| ranger.fey_wanderer.otherworldly_glamour | build choice: `subclass_skills` |
| ranger.gloom_stalker.gloom_stalker | heading |
| ranger.hunter.hunter | heading |
| ranger.hunter.hunters_lore | already known |
| rogue.expertise | build choice: `expertise` |
| rogue.thieves_cant | exploration |
| rogue.rogue_subclass | heading |
| rogue.ability_score_improvement | build choice: `feats` |
| rogue.subclass_feature | heading |
| rogue.devious_strikes | pointer |
| rogue.epic_boon | build choice: level 19 |
| rogue.arcane_trickster.arcane_trickster | heading |
| rogue.assassin.assassin | heading |
| rogue.assassin.assassins_tools | exploration |
| rogue.soulknife.soulknife | heading |
| rogue.soulknife.psychic_whispers | social |
| rogue.soulknife.soul_blades | pointer |
| rogue.thief.second_story_work | exploration |
| rogue.thief.thief | heading |
| rogue.thief.supreme_sneak | cover |
| rogue.thief.use_magic_device | magic items |
| sorcerer.metamagic_options | pointer |
| sorcerer.sorcerer_subclass | heading |
| sorcerer.ability_score_improvement | build choice: `feats` |
| sorcerer.subclass_feature | heading |
| sorcerer.epic_boon | build choice: level 19 |
| sorcerer.aberrant.aberrant_sorcery | heading |
| sorcerer.aberrant.telepathic_speech | social |
| sorcerer.clockwork.clockwork_sorcery | heading |
| sorcerer.draconic.draconic_sorcery | heading |
| sorcerer.wild_magic.wild_magic_sorcery | heading |
| warlock.eldritch_invocation_options | pointer |
| warlock.eldritch_invocations | build choice: `w5a` |
| warlock.warlock_subclass | heading |
| warlock.ability_score_improvement | build choice: `feats` |
| warlock.subclass_feature | heading |
| warlock.contact_patron | exploration |
| warlock.epic_boon | build choice: level 19 |
| warlock.archfey.archfey_patron | heading |
| warlock.celestial.celestial_patron | heading |
| warlock.fiend.fiend_patron | heading |
| warlock.great_old_one.great_old_one_patron | heading |
| warlock.great_old_one.awakened_mind | social |
| wizard.ritual_adept | exploration |
| wizard.scholar | build choice: `expertise` |
| wizard.wizard_subclass | heading |
| wizard.ability_score_improvement | build choice: `feats` |
| wizard.memorize_spell | rest only |
| wizard.subclass_feature | heading |
| wizard.epic_boon | build choice: level 19 |
| wizard.abjurer.abjurer | heading |
| wizard.diviner.diviner | heading |
| wizard.evoker.evoker | heading |
| wizard.illusionist.illusionist | heading |
| wizard.illusionist.illusory_reality | exploration |
| maneuver.commanding_presence | social |
| invocation.gift_of_the_depths | exploration |
| invocation.lessons_of_the_first_ones | build choice: `w5a` |
| invocation.mask_of_many_faces | social |
| invocation.misty_visions | exploration |
| maneuver.tactical_assessment | exploration |
| invocation.visions_of_distant_realms | exploration |
| invocation.whispers_of_the_grave | exploration |
| feat.ability_score_improvement | build choice: `feats` |
| feat.actor | social |
| feat.boon_of_skill | build choice: level 19 |
| feat.crafter | exploration |
| feat.keen_mind | build choice: `feats` |
| feat.martial_weapon_training | build choice: `feats` |
| feat.observant | build choice: `feats` |
| feat.skill_expert | build choice: `feats` |
| feat.skilled | build choice: `feats` |
| feat.telepathic | exploration |
| species.elf.keen_senses | build choice: `species_skill` |
| species.human.skillful | build choice: `species_skill` |
| species.human.versatile | build choice: `origin_feat` |
