# The derivers' workings — w3j

The tables they belong to are in [`docs/decisions.md`](../decisions.md) § w3j.

**Cunning Strike**

CUNNING STRIKE: derived values. No test, feature file or forbidden file was opened or run.

**Common numbers**
- Rogue: level 5, Dex 16 (+3), PB +3. Rapier attack +6, damage 1d8+3 Piercing. Sneak Attack 3d6 (fixture table).
- Save DC = 8 + 3 (Dex) + 3 (PB) = 14, from the Cunning Strike clause.
- Enemy: AC 15, all abilities 10, level 1 (StatBlock default), so +0 saves and PB +2. 60 HP unless stated.
- Scripted order: d20(s), then weapon die, then Sneak dice (the bag rolls in the order parts were added). Saves come from the world's own rng, after the damage.
- `[2, 12, ...]` = Advantage (XPHB "Advantage"): keep 12, +6 = 18 vs AC 15, a hit. Weapon 5+3 = 8.
- One effect costs 1d6, removed before rolling, so Sneak is 2d6: 4+5 = 9.

**Values**
1: {WEAPON: 8, SNEAK: 9} (5+3; 3d6 less 1d6 = 4+5; all five faces used)
2: 17 (8+9, no defences)
3: Outcome.CRITICAL_HIT (Advantage 20/1, natural 20)
4: {WEAPON: 5, SNEAK: 8} (XPHB "Critical Hits": die removed first, then doubled. 2d8 = 1+1, +3 flat not doubled = 5; 4d6 = 2+2+2+2 = 8. Save 14 vs 14 succeeds.)
5: {WEAPON: 8, SNEAK: 15} (no effect chosen, full 3d6 = 4+5+6)
6: the empty frozenset, i.e. no conditions (nothing bought, no save scripted. `is` can only hold against the engine's empty-frozenset singleton; the blinder may have rewritten a `not enemy.conditions`.)
7: {WEAPON: 8} (one d20: 12+6 = 18 hits. No Advantage and no ally near, so no Sneak Attack and no SNEAK key.)
8: the empty frozenset (no Sneak Attack damage, so no Cunning Strike, no save)
9: {WEAPON: 8} (Sneak Attack is once per turn and already spent. The first strike's Trip save was 14 vs 14, a success, so not Prone. Advantage comes from Unseen.)
10: {WEAPON: 8, SNEAK: 9} ("add ONE of the following": only one die forgone; the script holds exactly two d6)
11: exactly one condition; WHICH one is UNSETTLED by the quote, see below. Save d20 1 vs 14 fails either way. Engine order points to frozenset({Condition.POISONED}).
12: {WEAPON: 8, SNEAK: 15} (no Cunning Strike feature, so nothing to add the effect; 3d6 = 4+5+6)
13: the empty frozenset (no Poison, no save)
14: True (17 damage vs 17 HP = 0; not a player character, so it dies: XPHB "Dropping to 0 Hit Points" and engine/dying.py)
15: the empty frozenset (the effect comes after the damage and the target is dead; no save is scripted, and follow-ups skip dead targets)
16: the parametrised `lands` (17 / 18)
17: True (d20 13 + 0 = 13 < 14, fails, Poisoned)
18: False (14 >= 14, succeeds)
19: True (one repeat Con save at the end of the enemy's turn uses the one face; Poisoned adds nothing to saves, and Waits does nothing)
20: the parametrised `stays` (21 / 22)
21: True (13 < 14, still Poisoned)
22: False (14 succeeds, the effect ends)
23: True (1 minute = 10 rounds, applied in round 1 on SEAT's turn, so it ends at round 11 SEAT START; still held at round 10 FOES END)
24: False (round 11 SEAT START is the deadline, removed before that boundary's hooks)
25: Outcome.MISS (Poisoned = Disadvantage on attack rolls: 20/12 keeps 12; +0 ability +2 PB = 14 < AC 15)
26: None (i.e. the profile exists)
27: Perturbation(their_disadvantage=True, targets="target", duration=Duration.minutes(1), save=Save(Ability.CONSTITUTION, 14), repeat=SaveRepeat.TURN_END)
   - Poisoned gives Disadvantage on attack rolls. Its ability-check half has no key. Duration, save and repeat are quoted.
   - The `targets` spelling is the vocabulary's root for the creature hit, not rules text. max_targets, concentration and ends_on_damage stay at their defaults.
28: {WEAPON: 8, SNEAK: 9} (both cases; the die is forgone whatever the save)
29: the parametrised `lands` (30 / 31)
30: True (Dex save 13 < 14, Prone)
31: False (14 >= 14)
32: True (Large is "Large or smaller"; 13 < 14. Footprint is still adjacent.)
33: {WEAPON: 8, SNEAK: 15} (Huge is not eligible, so the effect is not bought. The script's third d6 confirms 3d6: 4+5+6.)
   - The quote alone does not say whether a Rogue could waste the die on a Huge target; the script settles it.
34: False (Huge; no save scripted)
35: None (i.e. the profile exists)
36: PARTLY UNSETTLED, see below. Best derivation: Perturbation(advantage_against=True, their_disadvantage=True, targets="target", duration=Duration.until_start_of_next_turn_of(SEAT), save=Save(Ability.DEXTERITY, 14))
37: {WEAPON: 8, SNEAK: 9} (Withdraw costs 1d6)
38: 15 (30 ft Speed all spent, then half Speed = 15 ft granted. Under the declared approximation "feet are added to the turn's movement".)
39: 20 (feet. The 15 ft retreat goes from x=0 to x=-3; the enemy is at x=1, so 4 squares x 5 ft. Uses the same approximation.)
40: 0 (Withdraw's movement provokes nothing, so on_leave_reach is never offered. Under the declared approximation this covers everything walked for the rest of the turn.)
41: 0 (the no-provoke effect lasts for the turn and goes at the TimeKey(1, SEAT, END) sweep; the Rogue holds no other effect)
42: {WEAPON: 8, SNEAK: 15} (it is the enemy's turn. The declared NEEDS_HOOK says Withdraw is not bought on another creature's turn, so no die is forgone: 4+5+6. The quoted rule alone would allow it, giving SNEAK 9 on 2d6; this value rests on the declaration and the 6-face script.)

**Unsettled**
- **11:** the choice of effect is the player's when the policy asks for two.
  - The entry is written trip then poison. The features are attached, and their PARAMS declared, Poison then Trip then Withdraw. `compile_with()` re-orders parameters to the declared order, so the written order is lost.
  - First in attachment or declared order gives {POISONED}. First as written would give {PRONE}.
  - It cannot be both, and it cannot be empty, because only two d6 are scripted.
- **36:**
  - Settled by the rules: save DEX DC 14, no repeat save, and XPHB "Prone" (its attacks have Disadvantage; attacks from within 5 ft have Advantage).
  - Not settled: `duration`. The quote gives Prone no end; it lasts until the target stands, on its own turn at a cost of half its Speed.
    - The test sets `rogue.initiative = SEAT`, which suggests a deadline anchored to the Rogue.
    - Start of the Rogue's next turn is my best reading; end of its next turn or None are possible.
  - Also a modelling choice: whether the author set both keys or only advantage_against. The within-5-ft limit and the Disadvantage beyond it have no key. I see no basis for a `speed` value.
- **27:** only the `targets` spelling is a convention rather than rules text.
- **6, 8, 13, 15:** the value is "no conditions"; only the literal form is uncertain.

**In the quotes, touched by no test here**
- Sneak Attack: the ally-within-5-ft route, including the ally not being Incapacitated and the attacker having no Disadvantage; the Finesse-or-Ranged requirement; damage type matching the weapon; the once-per-turn budget coming back on another turn.
- Poison: ability checks at Disadvantage; a repeat save on a later turn than the first; the Poisoner's Kit (declared approximated).
- Trip: sizes below Medium. What Prone does afterwards is also unasserted (Advantage within 5 ft, its own attacks at Disadvantage).
- Withdraw: half of a Speed other than 30, including rounding; that ordinary movement without Withdraw would provoke (test_18's Watch has no control case showing it can count above 0); that the no-provoke ends with the turn is checked only through the effect count.
- "The effect occurs immediately after the attack's damage is dealt" is touched only by the dead-target case.
- The save DC is tested only at Dex +3 / PB +3.
- Cunning Strike on a crit is tested with Poison only.

**Cunning Strike, the two tests the review of #141 added** (a deriver of their own)

43: {WEAPON: 8, SNEAK: 9} (12 + 6 = 18 hits; 5 + 3; "add one of the following", so one die: 4 + 5)
44: False (Huge; no save is scripted)
45: 45, unsettled by the quote alone (30 + half of 30, if a Trip that cannot be added is passed over;
30 if it is bought for nothing)
46: {WEAPON: 8, SNEAK: 9} on both turns (Sneak Attack is "once per turn", and each buys its own effect)

**Improved Cunning Strike**

Fixture numbers used throughout:
- **Rogue:** level 11, Dex 16 (+3), Proficiency Bonus +4 (XPHB Proficiency Bonus table, levels 9-12), Speed 30.
- **Rapier:** 1d8 + 3, Finesse. To hit is +7 against AC 15.
- **Sneak Attack:** 6d6 at level 11, from the fixture's class table, ceil(11/2).
- **Advantage:** granted by `Unseen`, so each attack rolls 2d20 and Sneak Attack qualifies.
- **Dice order in the strike script:** d20, d20, weapon dice, then Sneak Attack dice.
- **Saves:** they come from the world's own scripted RNG. DC = 8 + 3 + 4 = 15 ("8 plus your Dexterity modifier and Proficiency Bonus"). The enemy has 10 in every ability and no save proficiency, so its save total is the die face. A save succeeds on equal or higher (XPHB "Saving Throws").
- **Keys:** `WEAPON` = "engine.attack", `SNEAK` = "rogue.sneak_attack".

Values:

1: `{WEAPON: 8, SNEAK: 16}` (d20s 2 and 12, Advantage keeps 12; 12 + 7 = 19 hits AC 15. Weapon d8 = 5, + 3 = 8. Poison and Trip cost 1d6 each, "paying the die cost for each effect", so 6d6 becomes 4d6: 4 + 5 + 6 + 1 = 16. All 7 faces used.)

2: `{Condition.POISONED, Condition.PRONE}` as a set (Con save 14 < 15 fails, so Poisoned. Dex save 14 < 15 fails, so Prone. The enemy is Medium, so "Large or smaller" holds.)

3: `True` (two effects force exactly two saves of one d20 each, with no Advantage or Disadvantage on either: Poisoned affects attacks and ability checks, not saves. Both 14s are consumed. No end of turn is run, so there is no repeat save.)

4: `{WEAPON: 5, SNEAK: 16}` (d20s 20 and 1, Advantage keeps 20, a Critical Hit. XPHB "Critical Hit" doubles the dice, not the modifier. Weapon 2d8 = 1 + 1, + 3 = 5. "You remove the die before rolling", so 6d6 - 2d6 = 4d6, doubled to 8d6, all 2s = 16. That uses exactly the 8 twos scripted.)

5: the empty set, `frozenset()` (both saves are 15, equal to DC 15, so both succeed: neither Poisoned nor Prone.) The line reads `is EXPECTED_5`, so it needs whichever empty-frozenset object the engine returns. The rules content is only "no conditions".

6: `{WEAPON: 8, SNEAK: 5}` (12 + 7 = 19 hits. Weapon 5 + 3 = 8. One effect costs 1d6, so 5d6 = 1 + 1 + 1 + 1 + 1 = 5.)

7: `{Condition.PRONE}` (Dex save 14 < 15 fails. Poison was not chosen, so there is no Poisoned.)

8: `{WEAPON: 8, SNEAK: 4}` (19 hits. Weapon 5 + 3 = 8. Three effects are requested, but "up to two" caps it, so 2d6 is forgone and 4d6 = 1 + 1 + 1 + 1 = 4. This holds whichever two are used. If all three were paid for, it would be 3d6 = 3 with a face left over.)

9: 30 if the two effects used are Poison and Trip; otherwise 45. The rules alone do not settle it (see below).
- With Withdraw excluded, movement stays at Speed 30. Nothing in the test spends movement.
- With Withdraw as one of the two, it would be 30 + half of 30 = 45, under the declared approximation "the feet are added to the turn's movement".
- 30 is the reading that fits the test: Poison and Trip come first both in the list passed to `fight` and in attachment order (Poison, Trip, Withdraw), and the dispatcher breaks ties by attachment order. Two save faces are also scripted, which matches Poison and Trip both resolving.

Unsettled:
- **9:** the quote says "up to two" but not which two when a policy names three. It turns on the implementation's selection order. I did not read the feature files, so I have not confirmed that order. My best value is 30, conditional on first-listed or first-attached winning.

In the quote, but not touched by any test in this file:
- **Withdraw:** no test has it take effect, so neither the half-Speed movement nor the lack of Opportunity Attacks is checked. Only its exclusion by the cap is.
- **Withdraw paired with another effect:** not tested under Improved Cunning Strike.
- **Cap without this feature:** no test has Cunning Strike alone with two effects requested, which should allow only one. So nothing shows that Improved Cunning Strike is what raises the limit.
- **Poison:** the repeat save at the end of each of the target's turns, ending on a success, and the 1-minute duration.
- **Trip:** a target larger than Large.
- **Mixed saves:** no test has one save pass and the other fail, so nothing shows which save roll belongs to which effect, or that each effect uses the right ability (the enemy's Con and Dex are both 10).
- **Test 4 conditions:** both saves are scripted at 15, but the enemy's conditions are not asserted, nor is the save RNG being exhausted. So the test does not directly show which two effects ran.
- **Timing:** "the effect occurs immediately after the attack's damage is dealt" is not asserted.
- **Sneak Attack:** once per turn, the ally-within-5-feet route, and the Disadvantage exclusion.
- **Same effect twice:** the quote does not say whether one effect can be chosen for both slots, and no test asks.

**Steady Aim**

Fixture numbers used throughout:
- Rogue: Dex 16 (+3), level 5 so PB +3. The rapier is Finesse and no training list is set, so it attacks at +6 for 1d8+3.
- Enemy: AC 15, 60 HP, 5 ft away, no defences. Rogue Speed is the StatBlock default of 30.
- Advantage (XPHB "Advantage") rolls 2d20 and takes the higher. The engine draws both d20s first, then damage dice. Every scripted face must be consumed.

1: False ("As a Bonus Action"; XPHB "Bonus Actions" gives one per turn, `turn_started` gave 1, and it is spent)
2: 8 ("Advantage on your next attack roll": d20s 2 and 12, take 12; 12+6 = 18 >= 15, hit; d8 = 5, 5+3 = 8 Piercing)
3: Outcome.MISS (Advantage covered only the "next" roll and is spent; one d20 = 2; 2+6 = 8 < 15)
4: Outcome.MISS (Advantage: d20s 2 and 8, take 8; 8+6 = 14 < 15)
5: Outcome.MISS (the "next attack roll" was used even though it missed; one d20 = 8; 14 < 15; the one-face script also fits a single die)
6: 0 ("after you use it, your Speed is 0")
7: 0 ("until the end of the current turn"; the attack uses up the Advantage, not the Speed clause; script 2, 12, 5 is the same hit as value 2)
8: 0 (XPHB "Movement"/"Speed": no movement at Speed 0; the engine's `movement_ft` returns 0 when Speed is 0)
9: 30 (the current turn has ended, so Speed returns to the stat block's 30)
10: 8 (Advantage was only for "the current turn", which has ended unused; one d20 = 9; 9+6 = 15 >= 15, hit since meeting AC hits; d8 = 5, 5+3 = 8)
11: True (own turn, Bonus Action in hand, "haven't moved during this turn")
12: False (Retreat with no `keep_ft` walks away with the turn's 30 ft, so the rogue has moved; the Bonus Action is still in hand, so movement is what bars it)
13: True (round 2, a new turn: not moved "during this turn", Bonus Action back)
14: True (granted movement is not movement made; the rogue still hasn't moved and has its Bonus Action)
15: None (`BUFF_PROFILE` is `Perturbation | None`; `is not None` asserts that a profile is declared)
16: Perturbation(advantage=True, speed=0, duration=Duration.until_end_of_current_turn()) ("Advantage on your next attack roll on the current turn" gives advantage=True; "your Speed is 0" gives speed=0; "until the end of the current turn" gives the duration; targets stays "self" and all other fields stay default)

Unsettled:
- None of the rules numbers.
- One caveat on 16. It is a declaration, not a rules number. The quote settles its three facts, but the vocabulary has no field for "next attack roll" only, so advantage=True reads as all the creature's attack rolls. That loss belongs to the vocabulary, and APPROXIMATED is empty. Whether speed=0 belongs in a buff profile, since it is a cost to the owner, is a convention the quote does not settle. I include it because `speed` is a Perturbation key and nothing is declared as left out.

In the quote but not tested:
- `is_legal()` is never asserted False after the Bonus Action is spent. Only `can_spend` is checked (value 1).
- "On the current turn" is tested only by clock expiry at the turn's end. No test makes an attack during another creature's turn, such as an Opportunity Attack.
- "Haven't moved" is tested only with Retreat. Not tested: moving after a movement grant, movement that spends none of the rogue's own (forced movement), or a Dash.
- No test attempts a move after aiming. Speed 0 and movement 0 are only read, and granted movement is not combined with Speed 0.
- No test covers Advantage cancelling with Disadvantage on the aimed attack, or whether that attack still uses up the aim.

**Cunning Action**

CunningAction: all 11 values derived, blind. No scripted roll is used anywhere (every ScriptedRng is `[]`). I did not open the feature file.

Setup facts from fixture and engine:
- Rogue is at cell 0, Enemy at cell 1, 5 ft apart.
- Speed is 30 (StatBlock default) and reach is 5 ft with no weapon.
- `turn_started(30)` gives 1 Action, 1 Bonus Action and 30 ft.

Values:
- 1: 60 (quote: Dash as a Bonus Action. XPHB "Dash": extra movement equal to your Speed. 30 + 30)
- 2: True (quote "as a Bonus Action": the Action is not spent)
- 3: False (the turn's one Bonus Action paid for the Dash, 1 - 1 = 0; XPHB "Bonus Actions": one a turn)
- 4: False (every command the feature offers costs a Bonus Action and none is left. This holds for all of them if each is priced as quoted)
- 5: True (Disengage taken as a Bonus Action; the Action is untouched)
- 6: False (the one Bonus Action is spent)
- 7: 35 (feet. Disengage grants no movement, so 30 ft = 6 squares straight away from the enemy. Gap is 1 + 6 = 7 squares x 5 ft. Retreat with no `keep_ft` goes as far as its movement allows. No difficult terrain and nothing dragged)
- 8: 0 (XPHB "Disengage": movement does not provoke Opportunity Attacks for the rest of the current turn. The engine then offers `on_leave_reach` to nobody)
- 9: 1 (control case, no Disengage. XPHB "Opportunity Attacks": triggered by a creature you can see leaving your reach. The first step, 5 ft to 10 ft, leaves the 5 ft reach once and the route never re-enters it. Watch only counts, so the walk is not interrupted)
- 10: True (Disengage spends the first Bonus Action and `grant` hands over another. Neither the quote nor XPHB "Disengage" bars taking it again while Disengaged. The engine's base `Disengage._permits()` is always True)
- 11: True (a Bonus Action is in hand, Speed is 30 > 0, and nothing in the quote limits Dash after Disengage)

Unsettled: none. One caveat on 10: a second Disengage in the same turn is redundant but not illegal under the rules. If the feature deliberately withholds it as pointless and the test expects False, that is an authorial restriction. It is neither in the quote nor declared (APPROXIMATED is empty).

In the quote but touched by no test:
- "Hide" as a Bonus Action. It is declared in NEEDS_HOOK, and no test asserts that it is absent.
- "On your turn": no test asks whether the commands are illegal off-turn, or before `turn_started` when there is no Bonus Action.
- "one of the following" is tested only after Dash (EXPECTED_4). After Disengage, only the spent Bonus Action is checked (EXPECTED_6), not that the commands are illegal.
- The Disengage benefit ending with the current turn (from XPHB "Disengage", not the quote) is not tested.
- Combining the Bonus Action with the ordinary Action, e.g. Dash twice for 90 ft, is not tested.

**Evasion**

Fixture numbers for every case: `creature('Rogue', level=7)` has 10 in every ability and no save proficiencies, so the save bonus is +0 for Dexterity and for Constitution. The total is therefore the scripted d20. DC is 15, passed directly, and the Mage has no features that change it. A save succeeds when the total equals or beats the DC (XPHB "D20 Tests" -> Saving Throws). The one scripted face is the save's d20; the damage is a fixed 29 Fire, with no dice and no Resistance or other defence. Halves round down (XPHB "Round Down"). The brief declares no approximations, so none affects any value.

1: None (a type guard. `SaveResult.damage_share` is a `DamageShare` when `halves_damage=True` and `None` otherwise, and `save_for_half` needs a `DamageShare`)
2: 0 (d20 15 + 0 = 15 >= 15, success; "you instead take no damage if you succeed")
3: 14 (d20 14 + 0 = 14 < 15, failure; "only half damage if you fail": floor(29/2) = 14)
4: `taken`, the parametrised argument (15 -> 14, 14 -> 29; see 5 and 6)
5: 14 (Incapacitated, d20 15, success; "You can't use this feature if you have the Incapacitated condition", so the effect's ordinary half on a success applies: floor(29/2) = 14. XPHB Incapacitated itself does not auto-fail Dexterity saves or change the roll; only Paralyzed, Petrified, Stunned and Unconscious auto-fail them)
6: 29 (Incapacitated, d20 14, failure, Evasion unavailable; full damage)
7: `taken`, the parametrised argument (15 -> 14, 14 -> 29; see 8 and 9)
8: 14 (Constitution save, d20 15, success; the quote covers only "a Dexterity saving throw", so ordinary half: floor(29/2) = 14)
9: 29 (Constitution save, d20 14, failure, Evasion does not apply; full damage)
10: SaveOutcome.FAILURE (d20 14 + 0 = 14 < 15; Evasion changes the damage taken, not whether the save succeeds)
11: None (`halves_damage` is left at its default False, so this is not a save "to take only half damage". Evasion does not apply, and the engine documents `damage_share` as `None` for a save that halves nothing)

Unsettled: none.

Settled by the engine, not by rules text: 1 and 11, which rest on the `SaveResult` docstring in `/home/user/DnD-Simulator/src/dndsim/engine/saves.py`. 4 and 7 are variable names, inferred from the parametrize signature.

In the quote but not touched by any test:
- Conditions that include Incapacitated (Paralyzed, Petrified, Stunned, Unconscious). Only bare Incapacitated is tested. With one of these, the Dexterity save auto-fails and Evasion is off, so full damage is due.
- A successful Dexterity save that does not halve damage. `test_5` covers only the failure side.
- Minor: Evasion returning once Incapacitated ends is not tested.

**Reliable Talent**

Fixture numbers: DEX 16 gives +3 (XPHB "Ability Modifiers"). Level 7 gives a Proficiency Bonus of +3 (XPHB "Proficiency", from the PHB table; I did not open the PROFICIENCY_BONUS table itself). The rogue is proficient in Stealth only. Stealth checks are therefore d20+6 and Acrobatics checks d20+3. The DC is 16, and a check succeeds when total >= DC (XPHB "D20 Tests"; engine `_made`). One d20 is consumed without an edge, two under Disadvantage. ability_check returns CheckResult(succeeded, total).

1: CheckResult(succeeded = total >= 16, total = total). This is what check is compared to, and it may be written as an equivalent expression such as (skill == "stealth", total). By case:
- stealth d20=1: (True, 16)
- stealth d20=9: (True, 16)
- stealth d20=10: (True, 16)
- stealth d20=11: (True, 17)
- acrobatics d20=9: (False, 12)

2: 16 (Stealth proficient; roll 1 is "9 or lower", treated as 10; 10+3+3)
3: 16 (roll 9 is "9 or lower", treated as 10; 10+3+3)
4: 16 (roll 10 is not 9 or lower and stands; 10+3+3)
5: 17 (roll 11 stands, a floor and not a replacement; 11+3+3)
6: 12 (Acrobatics is not a proficiency, so there is no floor and no Proficiency Bonus; 9+3; fails DC 16)
7: CheckResult(True, 16) (XPHB "Poisoned": Disadvantage on ability checks. XPHB "Advantage/Disadvantage": roll 15 then 4, use the lower, 4. Reliable Talent treats 4 as 10. 10+3+3=16, and 16>=16 succeeds. Flooring each die before taking the lower gives the same: min(15,10)=10.)

Unsettled: none. "You can" makes the floor optional, but it never lowers a roll, so I derived it as always taken. No approximation is declared, so none changes a value.

In the quote but touched by no test:
- "or tool proficiencies": a check using a tool proficiency. It is declared unsupported (NEEDS_HOOK), and no test pins that such a check is not floored.
- "Whenever you make an ability check": no test covers a proficient skill on an ability other than Dexterity, nor Advantage.
- No test covers a reroll after the throw (the engine's floor is documented to apply to a later reroll too).
- No test covers Initiative, a Dexterity check that uses no skill or tool proficiency and so should not be floored. Nor is there one showing that saving throws and attack rolls are not floored.
