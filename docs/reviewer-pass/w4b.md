# The derivers' workings — w4b

The tables they belong to are in [`docs/decisions.md`](../decisions.md) § w4b. Packet a's derivers
were not given `tests/golden/mastery_fixtures.py` or `features/perturbation.py`, so theirs say
what they assumed of the shared fight (level 5, proficiency +3, AC 15, 60 hit points) and leave
a profile's spelling open. The other ten were given both.

## Archery

**What limits this derivation.** The attacker's and foe's stats come from `mastery_fixtures.fighter` / `seated` / `HERO`. That file is not on the permitted reading list, so I did not open it. The hero's proficiency bonus and the foe's AC are therefore unseen; only the hero's Dex 16 (+3) is visible in the test.
- **Confirmed by reading:** weapon data, and the harness rule that each script must be consumed exactly.
- **Inferred, for EXPECTED_1 to EXPECTED_4:** hit or miss follows from script length. A one-face script cannot be a hit that rolls damage, and a two-face script must be a hit plus one damage die. This is weaker than an AC derivation, because it assumes the test's scripts are right.
- **Assumed:** level 5 (proficiency +3, so +6 to hit before the feat) and foe AC 15, the values used in `tests/interaction_fixtures.py`. The totals below use them and are a consistency check, not a proof.

**Expected values**
- **EXPECTED_1 = 7.** The attack d20 is 7. The bow and the dart are both Ranged weapons, so the quote's +2 applies: 7 + 3 Dex + 3 PB + 2 = 15, a hit on AC 15 (without the feat, 13 misses). Damage is die 4 + 3 Dex = 7 (XPHB "Damage Rolls"), and the feat adds nothing to damage; the Dart is Finesse, so 7 assumes the hero's Str modifier is not above +3 and the foe has no resistance.
- **EXPECTED_2 = Outcome.MISS.** 6 + 3 + 3 + 2 = 14, which is below AC 15. The single face agrees, since a hit would need a damage die, and a natural 6 is not a critical miss.
- **EXPECTED_3 = Outcome.MISS.** The Dagger is a Melee weapon with Thrown (`ranged` is false in the fixture), so the +2 does not apply, whether it is swung at 1 cell or thrown at 2 cells. 8 + 3 + 3 = 14, below AC 15; a wrongly applied +2 would give 16 and hit.
- **EXPECTED_4 = Outcome.HIT.** 9 + 3 + 3 = 15 meets AC 15 with no feat bonus. The second face, 1, is the d4 damage die, and a natural 9 is not a critical.
- **EXPECTED_5 = unsettled (exact expression).** The quote settles the content: a flat +2 to the owner's attack rolls, with no damage, AC, save, Advantage or duration component. The literal turns on `Perturbation`'s field names, and on whether it has a field for "Ranged weapons only"; those are in `src/dndsim/features/perturbation.py`, which I may not read. The test's hero holds a Longbow, so any weapon condition is met and the +2 should be present.

**To settle the open points,** someone with access needs:
1. `fighter()`'s default level, Strength and AC, to confirm the +6 to hit, AC 15, and that Dex is the Dart's better ability.
2. `Perturbation`'s constructor signature, for EXPECTED_5.

If the AC minus the to-hit bonus without the feat is not 9, the outcomes above disagree with the scripts, and the test itself should be checked.

## Blind Fighting

All five values are settled. `test_blind_fighting.blind.py` builds its creatures with `fighter`/`seated` from `tests/mastery_fixtures.py`. That file is not on my allowed list, so I did not read it. I have not seen the hero's Proficiency Bonus, the foe's AC, or the default `cell`/`HERO` positions. I assume `apart=n` means 5n feet. For EXPECTED_1 and EXPECTED_2 the scripted face count settles hit or miss without PB or AC, because `strike` fails on a leftover face and on a missing one.

- **EXPECTED_1 = 8** (both `apart=1`, 5 ft, and `apart=2`, 10 ft). XPHB "Blindsight" (Rules Glossary) lets you see something with the Invisible condition within its range, so by XPHB "Invisible" ("If a creature can somehow see you, you don't gain this benefit against that creature") the attack has no Disadvantage. The single d20 is 9 (9 + 3 Str + PB); the 5 can only be used if that hits, and it is then the Handaxe's 1d6 Slashing: 5 + 3 (Str 16) = 8. At 10 ft the axe is thrown, which is within its 20 ft normal range, still uses Strength and has no enemy within 5 ft, so nothing changes; Vex adds no damage.

- **EXPECTED_2 = Outcome.MISS** (both `(3, True)` and `(2, False)`). At 15 ft the foe is beyond the 10 ft Blindsight, and at 10 ft without the feat there is no Blindsight, so XPHB "Invisible" gives the attack Disadvantage: both faces are d20s and the lower, 8, stands (8 + 3 + PB; 14 at PB +3, against an AC I have not seen). A hit would ask for a third face (damage) that the script lacks, and a lone 20 would be a Critical Hit needing two damage dice, so only a miss uses exactly [20, 8]; a natural 8 is not a CRITICAL_MISS.

- **EXPECTED_3 = True.** The foe is Invisible at 10 ft and the hero is Blinded. XPHB "Blindsight" says that within its range you can see anything not behind Total Cover even if you have the Blinded condition, and also something Invisible; 10 ft is within "a range of 10 feet" (inclusive), assuming `seated` puts nothing opaque between them.

- **EXPECTED_4 = False.** The foe is at 15 ft, beyond the 10 ft range, so Blindsight does not apply. XPHB "Blinded" ("You can't see") then stands, as does the foe's Invisible condition.

- **EXPECTED_5 = 30.** The quote grants a separate Blindsight of 10 ft; it does not say "increases by", so it does not add to 40, and it does not remove or shorten a 30 ft Blindsight the creature already has. The longer range covers the shorter, so the effective range is 30; this rests on the quote having no additive or replacing wording, not on a named XPHB stacking rule. `Creature.can_see` likewise takes the maximum of its Blindsight sources.

## Charger

**Common working**
- To hit: d20 + STR 3 (score 16) + proficiency 3, against AC 15, so a 9 totals 15 and hits, and an 8 totals 14 and misses.
- Weapon damage is one die + 3. The Longsword is held one-handed at 1d8. Sap is not modelled on this hero and deals no damage anyway.
- Speed is 30. `Move` stops at the cheapest square in reach, ties broken by lowest y, so the hero ends at (foe.x-1, -1).
- I read no features and ran no tests.

**Expected values**
- **EXPECTED_1 = 14.** The hero moves 10 ft, (0,0) to (2,-1), toward the foe at (3,0). The 9 hits, 1d8 = 5, +3, Charge Attack 1d8 = 6. See the caveat below on "straight line".
- **EXPECTED_2 = 15.** The hero moves 20 ft, the last three steps in one line. A natural 20 doubles the attack's damage dice (XPHB "Critical Hits"), and the bonus d8 is one of them: 1+2+4+5 = 12, +3 once.
- **EXPECTED_3 = 8.** The foe at 10 ft needs only a 5 ft move, under the "at least 10 feet". 5+3.
- **EXPECTED_4 = 3.** From (1,1) toward Other at (4,1), the nearest squares in reach all have x = 3, two steps away. The tie-break picks (3,0).
- **EXPECTED_5 = 8.** The 10 ft was moved toward Other and round the foe at (2,0), which was 5 ft away before and after. That is not "toward a target", so 5+3.
- **EXPECTED_6 = 8.** The move was in round 1 and the hit is in round 2 with no move that turn. It is not "immediately before hitting", so 5+3.
- **EXPECTED_7 = 0.** The 8 totals 14 against AC 15, a miss. The Longsword has no Graze.
- **EXPECTED_8 = 8.** The missed attack came between the move and this hit, so the move is not "immediately before hitting it". 5+3. The script agrees, as it has no face for a bonus die.
- **EXPECTED_9 = 14.** As EXPECTED_1: 5+3+6.
- **EXPECTED_10 = 8.** The remaining 20 ft brings the hero from (2,-1) to (1,-5), in reach of Other at (2,-6). The benefit is "only once on each of your turns" and is already used, so 5+3.
- **EXPECTED_11 = 14.** A new turn restores the use, and the hero moves 20 ft from (1,-5) to (2,-1). 5+3+6.
- **EXPECTED_12 = 8.** The strike is on the foes' turn, and the benefit is usable only "on each of your turns". 5+3, although it is flagged as an Attack action.
- **EXPECTED_13 = 8.** The policy declines the feature, so neither effect is applied. 5+3.
- **EXPECTED_14 = 8.** `strike` without `attack_action=True` is not "part of the Attack action". 5+3.
- **EXPECTED_15 = 10.** Near is at (6,0), so the hero stops at (5,-1). The foe at (7,0) is max(2,1) squares away, 10 ft.
- **EXPECTED_16 = 6.** At 10 ft the Dagger (reach 5) is thrown, which is a ranged attack roll and not a "melee attack roll". It is within normal range 20 with no enemy adjacent, so there is no Disadvantage. 1d4 = 3, +3 STR (Finesse).
- **EXPECTED_17 = 8.** The hero chooses the push instead of the 1d8 ("choose one"), so 5+3 for every push value.
- **EXPECTED_18 = the row's `away`.** The value is 10, 15 and 15 for push 5, 10 and 30. See the next three.
- **EXPECTED_19 = 10.** Push 5: hero at (4,-1), foe (5,0) pushed diagonally to (6,1), so 5 becomes 10 ft.
- **EXPECTED_20 = 15.** Push 10: the foe goes to (7,2), three squares away.
- **EXPECTED_21 = 15.** Push 30 is capped by "up to 10 feet", so it is the same as push 10. This assumes the parameter is clamped rather than refused; the quote settles only the 10 ft cap.
- **EXPECTED_22 = the row's `away`.** The value is 15 for Large and 5 for Huge. See the next two.
- **EXPECTED_23 = 15.** Large is one size above Medium, so it is pushed ("no more than one size larger"). Its footprint anchor goes from (5,0) to (7,2), and the gap from (4,-1) goes from 5 to 15 ft.
- **EXPECTED_24 = 5.** Huge is two sizes larger, so it is not pushed. The hero stays in melee at 5 ft.
- **EXPECTED_25 = 70.** Speed 30, plus Dash's extra movement equal to Speed (XPHB "Dash"), which "for that action" is 30+10 = 40.
- **EXPECTED_26 = 70.** Dodge is not Dash, so it adds nothing, and the +10 is not repeated or lost.

**Unsettled: none outright. One caveat, on EXPECTED_1 and EXPECTED_9.**
- The `Move` tie-break makes the 10 ft route (1,-1), (2,-1), a diagonal step then an orthogonal one. Whether that is "a straight line" on a grid is not settled by the quote.
- If a straight line had to be one compass direction, the bonus would not apply: both would be 8 and the scripted 6 would be left over. The harness fails on unused faces, so the script itself implies 14.
- The reading that supports 14 is that the walk takes no longer path than the straight-line distance between its endpoints (Chebyshev) and closes on the target.
- EXPECTED_2 and EXPECTED_11 do not depend on this if the last 10 ft is what is judged. For EXPECTED_11 the route is (2,-4), (2,-3), (2,-2), (2,-1).

**Test files:** briefs/charger.md and blind/test_charger.blind.py

## Crossbow Expert

Every value is settled, and none falls under an approximation (APPROXIMATED is empty). I ran nothing, and I did not open the Crossbow Expert or Two-Weapon Fighting feature files.

**Common arithmetic**
- Attack bonus is Dex 16 (+3) plus proficiency +3 = +6, against AC 15, so a kept d20 of 9 hits (15) and an 8 misses (14).
- "Increase your Dexterity score by 1" changes no result here, whether or not `attach` applies it: 16 to 17 stays +3, and 8 to 9 stays -1.
- No weapon is mastered, so Vex and Push add nothing.
- Disadvantage consumes two d20s and keeps the lower one.

**Values**
- **EXPECTED_1 = 7** (both the Hand and the Heavy Crossbow). "You ignore the Loading property", so a second shot in the same two-attack Attack action is allowed. At 20 ft there is no Disadvantage (Dex 16 also meets XPHB "Heavy"), so d20 9+6 = 15 hits and the damage die is 4, +3 = 7.
- **EXPECTED_2 = 18.** XPHB "Ammunition": each attack spends one piece, hit or miss. The first shot (8+6 = 14, a miss) and the second (a hit) take 20 Bolts to 18.
- **EXPECTED_3 = False** (both cases). XPHB "Loading": one piece per action, Bonus Action or Reaction, however many attacks you have. The Hand Crossbow case has no feat, and the Blowgun is not one of the three crossbows the feat names; range, ammunition, a free hand and the remaining attack would otherwise allow the shot.
- **EXPECTED_4 = `held`, the loop variable** (by inference from the loop, since the blinding hides the name). It is EXPECTED_5 on the expert pass and EXPECTED_6 on the other.
- **EXPECTED_5 = `both`, i.e. `(HAND_CROSSBOW, SHORTSWORD)`.** "You can load a piece of ammunition into it even if you lack a free hand", so nothing is stowed. The single d20 of 8 misses.
- **EXPECTED_6 = `(HAND_CROSSBOW,)`.** XPHB "Ammunition": loading a one-handed weapon needs a free hand. Without the feat, the attack's one equip/unequip (XPHB "Attack") stows the Shortsword to free a hand, as `Attack._plan` does. It is not drawn again.
- **EXPECTED_7 = 7.** "Being within 5 feet of an enemy doesn't impose Disadvantage on your attack rolls with crossbows", so one d20 is rolled. 9+6 = 15 hits, and damage is 4+3 = 7.
- **EXPECTED_8 = 0.** There is no feat and the foe is 5 ft away, so XPHB "Ranged Attacks in Close Combat" gives Disadvantage. The lower of 9 and 8 is 8, 8+6 = 14 misses, and no damage die is rolled.
- **EXPECTED_9 = 0.** The feat covers only "attack rolls with crossbows" and a Longbow is not one, so the close-combat Disadvantage stands. The lower die is 8, 14 against AC 15, a miss.
- **EXPECTED_10 = 0.** 7 squares is 35 ft, past the Hand Crossbow's normal range of 30 and within its long range of 120. XPHB "Range" gives Disadvantage, which the feat's text does not lift, so 8 is kept, 14, a miss.
- **EXPECTED_11 = 7.** XPHB "Light" leaves a positive modifier out of the extra attack's damage, but "you can add your ability modifier to the damage of the extra attack if that attack is with a crossbow that has the Light property". One d20 (Firing in Melee), 9+6 = 15 hits, and damage is 4+3 = 7.
- **EXPECTED_12 = 12.** A natural 20 is a Critical Hit (XPHB "Critical Hits"), which doubles the dice and not the modifier. 2d6 = 4+5 = 9, plus the feat's +3 once = 12.
- **EXPECTED_13 = 7.** XPHB "Two-Weapon Fighting" adds the modifier to the Light extra attack, and both feats add it only if "you aren't already adding that modifier to the damage". It goes in once: 4+3 = 7, not 10. The Two-Weapon Fighting wording is from my knowledge of the XPHB, because the brief does not quote it.
- **EXPECTED_14 = 7.** This is an ordinary attack, not the Light extra attack, so the modifier is already in the damage and neither feat adds it again. 9+6 = 15 hits, 4+3 = 7.
- **EXPECTED_15 = 4.** The Shortsword has the Light property but is not a crossbow, so the Dual Wielding clause does not apply. It is a melee attack using Dex through XPHB "Finesse": 9+6 = 15 hits, and XPHB "Light" leaves the +3 out, so only the die, 4.
- **EXPECTED_16 = 3.** Dex 8 is -1, so 13-1+3 = 15 hits on one d20 (Firing in Melee). XPHB "Light" already includes a negative modifier, so the feat's "aren't already adding" condition fails and it is applied once: 4-1 = 3.

## Crusher

I read only the permitted files and ran nothing.

**Shared numbers**
- The hero has Str 16 (+3) and proficiency +3, so +6 to hit against AC 15. A d20 of 9 makes 15 and hits; an 8 makes 14 and misses.
- The Quarterstaff is 1d6 Bludgeoning and the Longsword 1d8 Slashing, both one-handed as in the fixtures. The mastery property has no effect unless a feature is attached.
- The feat's +1 to Str or Con could make Str 17 at most. The modifier stays +3, so nothing below depends on it.
- The hero stands at (0,0) and the foe at (1,0), 5 ft apart.

**Values**
- **EXPECTED_1 = 7.** The d20 of 9 hits (XPHB "Attack Rolls"). The d6 of 4 plus Str 3 is 7.
- **EXPECTED_2 = 10.** Quote: "hit a creature with an attack that deals Bludgeoning damage, you can move it 5 feet". Under the first APPROXIMATED entry the foe goes straight away, (1,0) to (2,0). The Friend at (4,0) does not block it, and both creatures are Medium.
- **EXPECTED_3 = 5.** The foe is put back at (1,0) and hit again in the same turn. "Once per turn" is already spent, so it does not move.
- **EXPECTED_4 = 10.** `at(world, 1, LATER)` starts another creature's turn. "Once per turn" means any turn, not only your own, so the push is available again and moves the foe from 5 to 10 ft.
- **EXPECTED_5 = the row's `away` parameter: 10 for LARGE, 5 for HUGE.** This looks like a reference to the parametrized name, not a separate constant. The two rows are EXPECTED_6 and EXPECTED_7.
- **EXPECTED_6 = 10.** Large is one size above Medium, so "no more than one size larger than you" holds. The 2x2 footprint anchored at (1,0) starts 5 ft away. The nearest compass direction (doubled centre offset 3, 1) is due east, so it moves to (2,0) (approximation: straight away), with the Friend clear at (9,0).
- **EXPECTED_7 = 5.** Huge is two sizes above Medium, so there is no push.
- **EXPECTED_8 = 5.** 8 + 6 = 14 misses AC 15. The push needs "when you hit".
- **EXPECTED_9 = 5, in both loop cases.** In the first the policy declines and the quote says "you *can* move it". In the second the Longsword deals only Slashing damage.
- **EXPECTED_10 = 9.** Longsword d8 of 4, plus Str 3, plus the Hammering d4 of 2 (Bludgeoning).
- **EXPECTED_11 = 10.** The attack dealt some Bludgeoning damage through the added d4, so the push applies. The second APPROXIMATED entry says any Bludgeoning rolled counts, and the foe has no immunity, so the approximation changes nothing here.
- **EXPECTED_12 = 12.** A natural 20 is a Critical Hit, which doubles the dice and not the modifier (XPHB "Critical Hits"): 4 + 5 + 3. There is no Advantage yet, so a single d20 is rolled.
- **EXPECTED_13 = 7.** The Critical Hit dealt Bludgeoning damage, so attack rolls against the foe have Advantage. That clause is not optional ("you can" belongs only to Push), so `declines=True` does not stop it. XPHB "Advantage" takes 9 from [2, 9]; 15 hits for 4 + 3.
- **EXPECTED_14 = 6.** "Attack rolls against that creature" covers anyone's, so the Friend has Advantage too and takes 12 from [2, 12]. With Str 10 (+0) and proficiency +3 that is 15, a hit. The d8 of 6 plus 0 is 6.
- **EXPECTED_15 = True.** The end of the LATER turn in round 1 is before the start of the hero's round 2 turn, so Crushed is still on the foe.
- **EXPECTED_16 = False.** "Until the start of your next turn": the hero's round 2 turn has started, so it has ended.
- **EXPECTED_17 = 7.** Advantage is gone, so one d20 of 9 is rolled (the script has only two faces). 15 hits for 4 + 3.
- **EXPECTED_18 = an empty list, in both loop cases.** The Quarterstaff hit is Bludgeoning but not a Critical Hit, and the Longsword Critical Hit is Slashing, so neither applies Crushed. The blinded line reads `list(...) is EXPECTED_18`, and a fresh list is never identical to any literal. The original must therefore be written differently (for example `== []` or `not list(...)`), or the assertion could never pass.
- **EXPECTED_19 = None.** The feat's clause is a debuff that fits the vocabulary, so a profile must be declared. `None` in `base.py` means no debuff, or one that does not fit.
- **EXPECTED_20 = `Perturbation(advantage_against=True, targets="target", duration=Duration.until_start_of_next_turn_of(HERO))`.**
  - `advantage_against` comes from "attack rolls against that creature have Advantage", and the duration from "until the start of your next turn", where HERO is the owner's initiative.
  - The quote gives no save, repeat, Concentration or end on damage, so those stay at their defaults. The push has no perturbation key.
  - **Partly unsettled:** the exact spelling of `targets`. "That creature" is the one that was hit, and `"target"` is the only root in `ROOTS` that names it. The quote does not rule out a redundant `max_targets=1`, which would break equality.

**Test problems to check**
- `test_6` / EXPECTED_18: check how the original line is written, as explained above.
- I found no script whose face count disagrees with the rules.

## Defense

Hero has Dex 16 (+3). A Shield gives +2 and the Medium armour Dex cap is +2 (XPHB "Equipment", Armor table).

`fighter` and its defaults (level, Con, proficiencies) live in tests/mastery_fixtures.py, which is not on my allowed list, so I did not read it. Anything that depends on those defaults is marked.

- **EXPECTED_1 = the `armour_class` parameter.** It is not a number of its own. For each row it is that row's value, EXPECTED_2 to EXPECTED_8.
- **EXPECTED_2 = 15.** Leather Armor is Light: 11 + full Dex 3 = 14 (XPHB Armor table). The quote adds +1 while wearing Light armor.
- **EXPECTED_3 = 17.** Breastplate is Medium: 14 + Dex capped at 2 = 16. The quote adds +1.
- **EXPECTED_4 = 17.** Chain Mail is Heavy: 16 with no Dex. The quote adds +1.
- **EXPECTED_5 = 19.** Chain Mail 16 + Shield 2 + Defense 1.
- **EXPECTED_6 = 13.** Unarmoured is 10 + Dex 3 (XPHB "Armor Class"). No Light, Medium or Heavy armor is worn, so there is no bonus. The APPROXIMATED entry gives the same result if "Armor Class above 10" means the armour's base number (10 here); read as total AC (13), it would wrongly give 14.
- **EXPECTED_7 = 15.** 10 + Dex 3 + Shield 2. A Shield is not Light, Medium or Heavy armor, so there is no Defense bonus (same base-number reading as EXPECTED_6).
- **EXPECTED_8 = unsettled: 13 + Hero's Constitution modifier.** The armour is 10 + Dex 3 + uncapped Con, with base 10 and no armor worn, so there is no Defense bonus. It turns only on `fighter`'s default Constitution: Con 10 gives 13, 12 gives 14, 14 gives 15, 16 gives 16.
- **EXPECTED_9 = Outcome.MISS.** Hero's AC is 17 (EXPECTED_4), and the d20 of 10 + Str 3 + Proficiency Bonus (XPHB "Attack Rolls") misses if the bonus is +3 or lower. I did not see Foe's level, so I inferred +3 (level 5-8) from the scripts: [11, 5] must hit to consume the 5, which needs at least +6 to hit, and [10] has no damage face, so it must miss. 10 + 6 = 16 < 17 is a miss, and without Defense it would hit AC 16.
- **EXPECTED_10 = 8.** 11 + 3 + 3 = 17 meets AC 17 and hits, with the same inferred +3 proficiency. Longsword damage is the scripted 5 + Str 3 = 8, and its Sap mastery adds no damage. This assumes `fighter` gives Foe no other damage bonus and Hero no resistance.

## Dual Wielder

Every value is derived without reading or running the feature. EXPECTED_15 depends on an engine default, not on the rules; EXPECTED_17 is a comparison with the loop variable. Neither is flagged unsettled, but read their working.

**Common working**
- Str and Dex 16 give +3, proficiency is +3 (`trained_weapons` is None, so every weapon is proficient), and AC is 15. A d20 of 9 totals 15 and hits (XPHB "Attack Rolls"); a d20 of 8 totals 14 and misses.
- The fixtures attach no Vex or Sap mastery, so there is no Advantage or Disadvantage. Each attack uses one d20.
- "The quote" is the Enhanced Dual Wielding text unless stated otherwise.

**Values**
- **EXPECTED_1 = `{}`.** The extra attack needs "When you take the Attack action on your turn and attack with a weapon that has the Light property". No attack has been made yet.
- **EXPECTED_2 = `[RAPIER]`.** The Shortsword is Light, so it earns the extra attack. The Rapier is a "different weapon", Melee, and lacks Two-Handed; the Shortsword itself is not different, and nothing else is carried.
- **EXPECTED_3 = 5.** The d20 of 9 hits and the Rapier's 1d8 shows 5. "You don't add your ability modifier to the extra attack's damage", so the +3 is left out.
- **EXPECTED_4 = 48.** The Shortsword hits (9) for 4 + 3 = 7, with the modifier added as normal for the Attack action (XPHB "Damage Rolls"). The Rapier adds 5, so 60 - 7 - 5 = 48.
- **EXPECTED_5 = `False`.** The extra attack is made "as a Bonus Action", and there is one Bonus Action a turn (XPHB "Bonus Actions").
- **EXPECTED_6 = `{}`.** The quote gives "one extra attack as a Bonus Action", and both the attack and the Bonus Action are spent.
- **EXPECTED_7 = 11.** The Shortsword's 8 misses, but the quote asks only that you "attack with" a Light weapon, not hit. The natural 20 doubles the Rapier's dice to 2d8 (XPHB "Critical Hit"): 5 + 6 = 11, with no modifier.
- **EXPECTED_8 = 4.** Str and Dex 8 give -1. The Shortsword's 2 misses; the Rapier's 13 - 1 + 3 = 15 hits. The modifier applies when "that modifier is negative": 5 - 1 = 4.
- **EXPECTED_9 = 8.** XPHB "Two-Weapon Fighting" (outside the quote, from my knowledge of the rule) lets you add your ability modifier to an extra attack made "as a result of using a weapon that has the Light property". This extra attack is earned by attacking with a Light weapon, so 5 + 3 = 8.
- **EXPECTED_10 = `{}`.** The turn's only attack was with the Rapier, which is not Light. The Shortsword being held does not matter, because the trigger is the weapon attacked with.
- **EXPECTED_11 = `[DAGGER]`.** The Greatclub is Two-Handed and the Hand Crossbow is not a Melee weapon, so both are excluded; the Shortsword is the weapon already used. The Dagger is Melee and not Two-Handed, one hand is free, and the Shortsword attack's own equip draws it (XPHB "Attack": equip or unequip one weapon per attack).
- **EXPECTED_12 = 48, in both orders.** The Shortsword does 4 + 3 = 7, the Nick dagger 3 (the Light property's extra attack has no positive modifier), and the feat's dagger 2 (no modifier). Nick moves the Light extra attack into the Attack action, so the feat's Bonus Action attack is still available: 60 - 7 - 3 - 2 = 48.
- **EXPECTED_13 = `False`, in both orders.** XPHB "Nick": "You can make this extra attack only once per turn". It has been made.
- **EXPECTED_14 = 5.** The Dagger's 8 misses but is still a Light attack. The Longsword is a different Melee weapon without Two-Handed, and stowing one weapon and drawing it is covered by Quick Draw's two weapons for one. It hits on 9; held in one hand it rolls 1d8 = 5, with no modifier.
- **EXPECTED_15 = `(RAPIER, LONGSWORD)`.** Both hands are full, so one weapon must be stowed. The quote does not say which; that is the player's choice. The value rests on the engine's `_STOWS = ((1,), (0,), (1, 0))` in `src/dndsim/actions/attack.py`, which empties the off hand first: the Dagger is stowed, the Longsword takes its hand, and `held` lists the main hand first. If the feature overrides that order and stows the Rapier, it would be `(LONGSWORD, DAGGER)`, equally legal under the rules.
- **EXPECTED_16 = `False`.** Light's extra attack, which Nick moves, must be made with a different Light weapon (XPHB "Light"). The one Dagger is the weapon already attacked with, and drawing it again does not make it another one. This holds whichever weapon was stowed in EXPECTED_15.
- **EXPECTED_17 = `feat`** (True with the feat, False without).
  - Without the feat, the one attack allows one equip (XPHB "Attack"), and drawing the Shortsword uses it. The Dagger cannot be drawn: the target is adjacent, so the engine does not treat it as thrown, and the engine's object interaction only stows.
  - With the feat, Quick Draw lets you "draw or stow two weapons" where one was allowed, so the Dagger can be drawn too.
  - This is under the APPROXIMATED entry: the second weapon comes only after the attack that allows it, which is the case here. The entry does not change the value.

## Dueling

Common ground:
- **Ability modifier:** the hero's STR 16 and DEX 16 both give +3 (XPHB "Ability Modifiers"). The weapon's ability modifier is added to its damage (XPHB "Damage Rolls").
- **Script:** the first face is the d20 and the rest are damage dice. No declared approximation applies.
- **Hits:** `mastery_fixtures.py` is outside my reading list, so I have not seen the foe's AC, defences or the hero's level. The `strike` fixture fails a test that leaves faces over. A natural 9 followed by a damage face therefore has to be a hit (for GREATSWORD, a miss with Graze would leave 5 and 4 unused).
- **Assumptions:** the foe has no Resistance, reduction or similar defence, and `fighter()` attaches nothing that adds damage. `damage_dealt` is not capped by the foe's hit points (`src/dndsim/engine/damage.py`).

Derivations:
- **EXPECTED_1 = 10 (both shield cases).** Longsword die 5 + 3 STR + 2 Dueling. It is a Melee weapon at its one-handed 1d8, and "no other weapons" is met. A Shield is not a weapon, so shield=True is also 10 (XPHB "Equipment" lists Shields as armor).
- **EXPECTED_2 = 14.** A natural 20 is a Critical Hit, so the damage dice are rolled twice (XPHB "Critical Hits"): 5 + 4. The flat modifiers are added once: + 3 STR + 2 Dueling.
- **EXPECTED_3 = 10.** At 10 ft the Handaxe is out of its 5 ft reach, so it is thrown within its normal 20 ft range. XPHB "Thrown" keeps the melee ability modifier (STR), and it is still a Melee weapon held in one hand and the only weapon, with "damage rolls with that weapon" not limited to melee attacks: 5 + 3 + 2. This reads "when you're holding" as satisfied at the moment of the throw.
- **EXPECTED_4 = 8 (both cases).** 5 + 3 with no Dueling. `IN_TWO_HANDS` has the Versatile 1d10, which the engine treats as held in two hands, so "in one hand" fails. Shortsword + Dagger fails "no other weapons", and the Shortsword (main hand) attacks with +3 from either STR or DEX (XPHB "Finesse").
- **EXPECTED_5 = 12.** Greatsword 2d6 = 5 + 4, + 3 STR. It is Two-Handed, so "in one hand" fails and there is no +2.
- **EXPECTED_6 = 8.** Longbow die 5 + 3 DEX. It is a Ranged weapon and Two-Handed, so there is no +2. The foe at 10 ft is within normal range and not within 5 ft, so there is no Disadvantage and the single d20 face is right.
- **EXPECTED_7 = 4.** XPHB "Unarmed Strike" (Damage option) deals 1 + STR modifier = 1 + 3, with no die, which fits the script `[9]`. The hero holds a qualifying Longsword, but the +2 is only for "damage rolls with that weapon", and an Unarmed Strike is not made with it. The script alone does not prove this hit, because a miss would also use only `[9]` and give 0. It follows from EXPECTED_1 if both tests use the same default foe: the same 9 and +3 STR hit there, and Unarmed Strike always has proficiency.
- **EXPECTED_8 = unsettled as an exact object.** The rule settles the content: a constant +2 flat damage to the owner's own damage rolls with the qualifying weapon, not doubled on a crit, with no attack, AC, save or enemy component and no duration or cost. The exact `Perturbation(...)` turns on field names and conventions (per hit or per roll, any reach or uptime field) in `src/dndsim/features/perturbation.py`, which I was not permitted to read. It also turns on what `.of(...)` returns.

## Grappler

**Shared numbers**
- No APPROXIMATED entries are declared, so nothing below is changed by one.
- The hero has STR 16 (+3) and PB +3, so its attack is +6 against AC 15 and a kept 9 or higher hits. The feat's +1 STR would make 17, still +3.
- Unarmed Strike damage is 1 + STR = 4, flat (XPHB "Unarmed Strike").
- The grapple DC is 8 + 3 + 3 = 14. The foe has STR 10 and DEX 10 unless named, with no save proficiency, so it saves at +0.

**test_1**
- **EXPECTED_1 = 4.** 9+6 = 15 hits, for 1+3.
- **EXPECTED_2 = True.** Punch and Grab: the world roll of 13+0 is below DC 14, so the save fails.
- **EXPECTED_3 = (foe, 14).** The escape DC is "8 plus your Strength modifier and Proficiency Bonus".
- **EXPECTED_4 = 4.** "Advantage on attack rolls against a creature Grappled by you" uses both faces 2 and 9; keeping 9 gives 15, a hit. No second save is made: once per turn, and the foe is already held.

**test_2**
- **EXPECTED_5 = 4.** A natural 20 is a Critical Hit, but it doubles only dice (XPHB "Critical Hits") and 1+3 has none. The save roll of 14 meets DC 14, so there is no grapple.

**test_3**
- **EXPECTED_6 = False.** 14 meets DC 14, so the save succeeds.
- **EXPECTED_7 = 4.** The foe is not Grappled, so there is no Advantage: one die, 9+6 = 15, hits.
- **EXPECTED_8 = False.** "Only once per turn": the benefit was used on the first hit even though the save succeeded. No save is rolled, and the 13 stays in the script.
- **EXPECTED_9 = True.** On a new turn the benefit is back; the save of 13 is below 14 and fails.

**test_4**
- **EXPECTED_10 = False.** The target chooses the save; DEX 14 gives +2, and 12+2 = 14 succeeds. This assumes it picks its better save, which `_Option._perform` does.

**test_5**
- **EXPECTED_11 = 0.** 8+6 = 14 misses AC 15; no hit means no grapple, and no save is scripted.
- **EXPECTED_12 = 4 (all three cases).** The Damage option still lands in each: 9+6 = 15 hits.
- **EXPECTED_13 = no grips (empty).** Case by case: the policy declines ("you can use both"); both hands are full with longsword and dagger ("a hand free"); Huge is two sizes above Medium ("no more than one size larger"). `grips()` returns a list, so if the original assertion was `not grips(hero)`, the literal is False.
- **EXPECTED_14 = no grips (empty), same note on the literal.** Case by case:
  - The dagger attack is not an Unarmed Strike.
  - The second strike is not part of the Attack action.
  - The third is on the foe's turn, not "on your turn".

**test_6**
- **EXPECTED_15 = SaveOutcome.FAILURE.** The longsword fills one hand, so one is free; 13 is below DC 14.
- **EXPECTED_16 = 8.** Advantage applies to any attack roll against the grappled foe, not only unarmed ones: faces 2 and 9 keep 9, and 15 hits. Damage die 5 + STR 3 = 8, whether the Versatile die is a d8 or a d10.
- **EXPECTED_17 = 0.** Other is not Grappled by the hero, so there is no Advantage: one die, 2+6 = 8, misses.

**test_7**

Speed is 30 ft. The hero starts at x=0 and Far is at (-5,0), so the hero stops at x=-4, four squares away. The save of 13 fails for both sizes, and Large is one size larger, so it can be grappled.

- **EXPECTED_18 = -4 for Medium, -3 for Large** (an expression of the loop variable `walked`).
  - Medium: Fast Wrestler, so 5 ft a square, 4 squares, 20 ft.
  - Large: "your size or smaller" does not cover it, so XPHB "Grappled" (Movable) costs 1 extra foot per foot. That is 10 ft a square, and 30 ft buys 3 squares.
- **EXPECTED_19 = one square east of the hero: Cell(-3,-1) for Medium, Cell(-2,-1) for Large.** The foe is dragged in step, so its offset (+1,0) is kept. The rules do not settle y = -1. It comes from `Move`'s tie-break in `actions/move.py`: of equal routes the lowest y wins, so the destination is (-4,-1), reached with a diagonal first step.
- **EXPECTED_20 = 10 for Medium, 0 for Large** (the loop variable `left`). 30 - 20 = 10, and 30 - 30 = 0.
- **EXPECTED_21 = hero's x of -4, i.e. 4 squares (20 ft) walked.** The literal's form (-4, 4 or 20) depends on the blinded expression in EXPECTED_18.
- **EXPECTED_22 = 10.** Feet left, Medium.
- **EXPECTED_23 = hero's x of -3, i.e. 3 squares (15 ft of distance, 30 ft of movement).** Same caveat about form as EXPECTED_21.
- **EXPECTED_24 = 0.** Feet left, Large.

**test_8**
- **EXPECTED_25 = None.** The assertion only says that a buff profile is declared.
- **EXPECTED_26 = unsettled in part.**
  - Settled: `advantage=True`, from "You have Advantage on attack rolls against a creature Grappled by you". No other offensive key is supported by the quote.
  - By the vocabulary, `targets` is the default `"self"`, giving `Perturbation(advantage=True)`.
  - Not settled: whether a `duration` or `save` is set here too. The Advantage lasts only as long as the grapple, and the vocabulary has no field for "only against the creature grappled".
- **EXPECTED_27 = None.** The assertion only says that a debuff profile is declared.
- **EXPECTED_28 = unsettled in part.**
  - Settled: `speed=0` (XPHB "Grappled": Speed 0), on an enemy (`targets="target"`), with a save at DC 14.
  - Save ability: the target chooses STR or DEX, but `Save` holds only one. `Save(Ability.STRENGTH, 14)` fits the engine's rule that ties go to STR, and the test imports `Ability`; DEX is equally valid by the quote.
  - Duration: the quote gives none, since a grapple lasts until escaped or ended. The test imports `Duration` and uses it nowhere visible, so a duration probably sits in EXPECTED_26 or EXPECTED_28. Any specific number in it is the author's modelling choice, not a rule.
  - `their_disadvantage`: "Grappled" gives Disadvantage only against targets other than the grappler. Setting it would be true for allies and false for the hero, so whether it appears is also a modelling choice. `repeat` should be absent, because escaping costs an action and is a check, not a repeated save.

**For the reviewer**
- The test's y coordinate in EXPECTED_19 is an engine tie-break, not a rule.
- Any duration in EXPECTED_26 or EXPECTED_28 has no support in the quoted SOURCE_REF.

I read only permitted files and ran no tests. The brief also contains FastWrestler (feat.fast_wrestler); this test file has no separate values for it, and test_7 exercises the same clause through Grappler.

## Great Weapon Fighting

These points apply to every value:
- **Ability modifier:** the hero has Strength 16 and Dexterity 16, so the modifier is +3 either way (XPHB "Ability Modifiers"). It is added once to weapon damage (XPHB "Damage Rolls"). It is flat, not a die, so the feat never touches it.
- **Assumption I could not check:** `fighter`, `seated` and `HERO` come from `mastery_fixtures`, which is only in `tests/golden/`, so I did not read it. I assume `fighter(...)` adds no other damage bonus, and that the foe has no Resistance, Immunity or damage reduction and enough HP to take the full amount.
- **The 9 hits:** I did not see the foe's AC. The harness fails if any scripted face is left over, so the script only makes sense if the d20 of 9 hits and the damage dice are rolled.
- **Approximations:** the brief declares no APPROXIMATED or NEEDS_HOOK entries, so none affects a value.

Values:
- **EXPECTED_1 = `dealt`** (the parametrized argument, not a number of its own: 9, 10 and 12 for the three rows). The assertion compares `damage_dealt` with each row's expected value.
- **EXPECTED_2 = 9.** The Greatsword is a Melee weapon with Two-Handed, dealing 2d6, so "treat any 1 or 2 on a damage die as a 3" applies. Dice [1, 2] count as 3 + 3, plus 3 Str = 9.
- **EXPECTED_3 = 10.** Dice [2, 4]: the 2 counts as 3 and the 4 stands. 3 + 4 + 3 Str = 10.
- **EXPECTED_4 = 12.** Dice [3, 6]: neither is a 1 or 2, so both stand. 3 + 6 + 3 Str = 12.
- **EXPECTED_5 = 17.** A natural 20 is a Critical Hit, which rolls the attack's damage dice twice and adds the modifier once (XPHB "Critical Hits"), so 4d6 takes faces 1, 2, 1, 5. "Any 1 or 2 on a damage die" covers the extra dice too: 3 + 3 + 3 + 5 = 14, plus 3 Str = 17.
- **EXPECTED_6 = 14.** `Flaming` adds 1d6 Fire on a hit, rolled after the weapon's 2d6, so the weapon dice are 4, 4 and the fire die is 1. The quote says "any 1 or 2 on a damage die" when you roll damage for the attack, not only on the weapon's dice, so the fire 1 counts as 3. 4 + 4 + 3 Str + 3 Fire = 14 (it would be 12 if riders were excluded, but the quote has no such limit).
- **EXPECTED_7 = 6.** A Longsword is Melee and Versatile, and dealing its 1d10 versatile damage means it is held in two hands (XPHB "Versatile"; `Weapon.two_handed` in `src/dndsim/creatures/stats.py` reads it the same way). Both conditions are met, so the 1 counts as 3, and 3 + 3 Str = 6.
- **EXPECTED_8 = 4.** The Longsword at 1d8 is held in one hand, so it fails "holding with two hands", even though it has Versatile. The 1 stands: 1 + 3 Str = 4.
- **EXPECTED_9 = 4.** The Longbow has Two-Handed but is a Ranged weapon, so it fails "a Melee weapon" and the 1 on its 1d8 stands. 1 + 3 Dex = 4; at two cells (10 ft) there is no close-combat Disadvantage (XPHB "Ranged Attacks in Close Combat"), which fits the single d20 in the script.

Nothing is unsettled by the rules text. The only open point is the unread `mastery_fixtures` defaults noted above.

## Great Weapon Master

Common facts (`tests/golden/mastery_fixtures.py` and the test's `fight()`):
- The hero has Strength 16 and Dexterity 16 (+3 each), Proficiency Bonus +3 and is proficient with every weapon, so it attacks at +6 against AC 15.
- The foes are not player characters, so they die at 0 hit points.
- APPROXIMATED and NEEDS_HOOK are both empty, so nothing is derived under an approximation.
- "Heavy clause", "Hew clause" and "Immediately after" refer to the quote.
- `one` and `two` are the foes in seating order, the order `offers()` walks enemies.

**Derived values**

- **EXPECTED_1 = 15.** d20 9 + 6 = 15 hits AC 15. The Greatsword deals 4 + 5 + 3 (Strength) = 12. This is the Attack action on the hero's turn with a Heavy weapon, so the Heavy clause adds +3.
- **EXPECTED_2 = `{WEAPON: 13, GWM: 3}`** (`WEAPON` is `"engine.attack"`). Natural 20: XPHB "Critical Hits" doubles the dice to 4d6, 1 + 2 + 3 + 4 = 10, + 3 Strength = 13. The Proficiency Bonus is a flat number, not dice, so it stays 3.
- **EXPECTED_3 = `{WEAPON: 8, GWM: 3}`.** 9 + 6 (Dexterity) = 15 hits at 30 ft, inside normal range with no foe within 5 ft. The Longbow deals 5 + 3 = 8. The Heavy clause asks for "a weapon that has the Heavy property", not a Melee one, so +3 applies.
- **EXPECTED_4 = 12.** 4 + 5 + 3. The strike is not part of the Attack action (`attack_action` not set), so there is no extra damage.
- **EXPECTED_5 = 12.** 4 + 5 + 3. The Attack-action flag is set, but the clock is on `one`'s turn, and the clause requires "on your turn".
- **EXPECTED_6 = 8.** 5 + 3. The Longsword is not Heavy, so there is no extra damage.
- **EXPECTED_7 = `[]`.** No Critical Hit or kill has happened yet, so Hew's trigger is not met.
- **EXPECTED_8 = `[(one, GREATSWORD), (two, GREATSWORD)]`.** The Critical Hit deals 4 + 3 + 3 = 10, so `one` lives on 50. Hew does not restrict the target, and both foes are 5 ft away. It must use "the same weapon"; the order is seating order.
- **EXPECTED_9 = 12.** `offered[1]` is `two`: 15 hits for 4 + 5 + 3 = 12. Hew is a Bonus Action, not part of the Attack action, so the Heavy clause adds nothing.
- **EXPECTED_10 = False.** Hew is made "as a Bonus Action", and the turn's only one is now spent.
- **EXPECTED_11 = 1.** The Attack action has 2 attacks and the first Attack used one. Hew spends none of them.
- **EXPECTED_12 = `[]`.** The Critical Hit allowed "one attack", already made. That Hew neither scored a Critical Hit nor killed (`two` went 60 to 48), so there is no new trigger even with another Bonus Action.
- **EXPECTED_13 = True.** 1 + 1 + 3 + 3 (Heavy clause) = 8 against 8 hit points.
- **EXPECTED_14 = `[two]`.** `one` was reduced to 0 with a Melee weapon, so Hew triggers. `one` is dead and no longer a target; `two` is within 5 ft.
- **EXPECTED_15 = 1.** 9 − 8.
- **EXPECTED_16 = `[]`.** No Critical Hit and no reduction to 0.
- **EXPECTED_17 = True.** 8 + 6 = 14 misses. XPHB "Graze" deals the ability modifier, 3, against 3 hit points. The Heavy clause needs a hit, so it adds nothing.
- **EXPECTED_18 = `[two]`.** Hew says "reduce a creature to 0 Hit Points with one", which does not require a hit, and Graze's damage is dealt by the attack with the Greatsword.
- **EXPECTED_19 = `[]`.** Another attack (8 + 6 = 14, a miss) came after the Critical Hit. The chance was "Immediately after" the Critical Hit, so it has lapsed, and the second attack triggers nothing.
- **EXPECTED_20 = `[one]`.** The Critical Hit leaves `one` alive on 50, 5 ft away. `two` is 15 ft away, beyond the Greatsword's 5 ft reach.
- **EXPECTED_21 = 5.** The hero walks from cell 0 toward cell −3 and stops adjacent at cell −2, 10 ft of its 30 ft Speed. The empty script rolls no Opportunity Attack.
- **EXPECTED_22 = `[]`.** The hero moved after the Critical Hit, so it is no longer "Immediately after". This rests on reading movement as breaking "immediately". Under a laxer reading `two`, now 5 ft away, would be offered.
- **EXPECTED_23 = `[]`.** A Dash action came between the Critical Hit and the Hew, so it is no longer "Immediately after".
- **EXPECTED_24 = 2.** After the Critical Hit both living foes are within reach, one Hew each.
- **EXPECTED_25 = `[]`.** The turn ended and a new one began, so "Immediately after" has lapsed although the Bonus Action is back.
- **EXPECTED_26 = True, for all three parameters.** 19 + 6 = 25 hits and is not a Critical Hit. Damage is 1 + 3 = 4 (Longbow and Handaxe), or flat 1 + 3 = 4 (Unarmed Strike), against 1 hit point.
- **EXPECTED_27 = `[]` for the Longbow and the Unarmed Strike; unsettled for the Handaxe.**
  - The Longbow is a Ranged weapon. XPHB "Unarmed Strike" is not a weapon, so neither is "a Melee weapon".
  - The Handaxe is a Melee weapon even when thrown (XPHB "Thrown"), so the kill does satisfy Hew's trigger on the quote.
  - It turns on whether "the same weapon" is still to hand. In play it has left the hand, which gives `[]`. In this test `strike` calls `resolve_attack` directly, so the axe stays in the hero's hand, and `two` at 15 ft is inside its 20 ft normal range. The literal state would allow a Hew on `two`. The one shared expectation can only be `[]`, so check the reason the feature gives for the Handaxe.
- **EXPECTED_28 = `[]`.** The Critical Hit came on `one`'s turn. XPHB "Bonus Actions" allows one only on your own turn.
- **EXPECTED_29 = None.** `BUFF_PROFILE` defaults to `None` in `features/base.py`, and the next line calls `.of()` on it, so it must be declared.
- **EXPECTED_30 = `Perturbation(damage_per_hit=3)`.** The flat extra damage equals the Proficiency Bonus (+3 at level 5), on the owner (the default `targets="self"`), with no save or duration. Whether Hew should also be declared as `extra_attacks=1` is **unsettled** by the quote. I left it out because Hew is conditional on a Critical Hit or a kill, while `extra_attacks` means attacks made each turn.
- **EXPECTED_31 = `"feat.great_weapon_master"`.** This is the feature's ID in the brief, used as the source key in the damage breakdown. `GreatWeaponMaster.ID` would be equivalent.

**For the reviewer:** the two unsettled points are the Handaxe case of EXPECTED_27 and `extra_attacks` in EXPECTED_30. EXPECTED_22 depends on the strict reading of "Immediately after".

I stayed within the permitted files and ran no tests or features.

## Interception

**PB is not established by anything I may read.** `fighter` comes from `mastery_fixtures`, which is not in `tests/` alongside the permitted fixtures, so I did not open it. That leaves the Guard's level, and so its Proficiency Bonus (PB), unknown.
- EXPECTED_3, 5, 7, 8 and 19 turn on PB. I give each as a formula, plus its value at PB +3 (levels 5-8).
- PB +3 is an assumption. It matches the level 5 / AC 15 defaults in `tests/interaction_fixtures.py`, and a natural 9 hitting while an 8 misses (9 + 3 + 3 = 15), but other level and AC pairs fit too. Please check the level in `mastery_fixtures`.

**Common working**
- The foe's Greatsword deals 2d6 + 3 (Strength 16; XPHB "Ability Modifiers"), so [9, 5, 4] is 5 + 4 + 3 = 12 before any reduction.
- The scripts imply that d20 = 9 hits and d20 = 8 misses. I could not check this against the fixture's AC.
- The last scripted die, where there is one, is Interception's 1d10.
- The Guard at (0,0) is 5 ft from the Ally at (1,0).
- There are no NEEDS_HOOK or APPROXIMATED entries, so no value is derived under an approximation.

**Values**
- **EXPECTED_1 = the parametrized `dealt`.** It is the test's own parameter, so it equals EXPECTED_3 or EXPECTED_4 for the matching case.
- **EXPECTED_2 = False (both cases).** "You can take a Reaction to reduce the damage": the Reaction is spent, and it returns only at the start of the Guard's turn (XPHB "Reactions"). It is spent even where the reduction exceeds the damage.
- **EXPECTED_3 = 6 − PB: unsettled on PB; 3 at PB +3.** 5 + 4 + 3 = 12, less "1d10 plus your Proficiency Bonus" = 6 + PB.
- **EXPECTED_4 = 0.** 1 + 1 + 3 = 5, less 10 + PB, is below zero at any PB. Damage floors at 0.
- **EXPECTED_5 = 24 − PB: unsettled on PB; 21 at PB +3.** A natural 20 doubles the dice and not the modifier (XPHB "Critical Hits"): 6 + 6 + 5 + 5 + 3 = 25. The reduction is 1 + PB; its d10 is not the attack's damage die, so it is not doubled.
- **EXPECTED_6 = 12.** The Reaction went on the first strike and the Guard has not started a turn, so there is no reduction. The script has no d10, which agrees.
- **EXPECTED_7 = 10 − PB: unsettled on PB; 7 at PB +3.** `turn_started` restores the Reaction (XPHB "Reactions"). 12 less 2 + PB.
- **EXPECTED_8 = 6 − PB: unsettled on PB; 3 at PB +3.** "Holding a Shield or a Simple or Martial weapon": the Shield alone qualifies. 12 less 6 + PB.
- **EXPECTED_9 = 12.** With neither a Shield nor a weapon, the holding requirement fails, so there is no reduction.
- **EXPECTED_10 = True.** The Reaction could not be used, so it is unspent.
- **EXPECTED_11 = 12 (both loop cases).** At cell −1 the Guard is 10 ft from the Ally, outside "within 5 feet of you". In the other case it declines, and "you can" makes the Reaction optional.
- **EXPECTED_12 = True (both loop cases).** No Reaction was taken in either.
- **EXPECTED_13 = 12.** The clause needs the attacker to hit "another creature", and here the target is the Guard itself.
- **EXPECTED_14 = 12.** The Invisible foe has Advantage against an Ally who cannot see it (XPHB "Invisible", "Advantage"), so d20s 2 and 9 keep the 9, which hits. The Guard cannot see the foe, so "a creature you can see" fails: 5 + 4 + 3 = 12. This assumes neither the Guard nor the Ally has Blindsight or another way to see the Invisible, which the test shows no sign of.
- **EXPECTED_15 = True.** The trigger was not met, so the Reaction is unspent.
- **EXPECTED_16 = Outcome.MISS.** The d20 is 8, and the script has no weapon damage dice, so it can only be a miss. This rests on the script, since I could not check the fixture's AC.
- **EXPECTED_17 = 3.** The test-local `Graze` deals 3 flat on a miss. Interception needs a creature that "hits", so nothing is reduced.
- **EXPECTED_18 = True.** A miss is not a hit, so no Reaction was taken.
- **EXPECTED_19: unsettled in its exact form, and on PB.** By the quote, the profile should say that an attack's damage is reduced by 1d10 + PB. From the test's imports that is probably a `Perturbation` holding a `Reduced` built on `Amount("1d10", PB)`, so `Amount("1d10", 3)` at PB +3. The constructor's field names, and any field for scope, frequency or Reaction cost, are in `src/dndsim/features/perturbation.py`, which I may not read.

**Dice check:** on my reading, every script is used to its last face.

## Piercer

Shared numbers:
- The hero has Str 16 and Dex 16 (+3 either way) and proficiency +3, so it attacks at +6 against AC 15. A d20 of 9 hits (15) and an 8 misses (14).
- The Rapier is 1d8 + 3 Piercing. The Longsword is held in one hand, 1d8 + 3 Slashing. The Blowgun is 1 + 3 Piercing.
- `APPROXIMATED` is empty, so no value rests on an approximation.

Caveat on the reroll: the quote says "you **can** reroll one", so whether to reroll, and which die, is the player's choice. I assume the player rerolls only a die below its average, and picks the die with the largest expected gain. The harness fails a test whose scripted faces run out or are left over, so the script length independently confirms whether a reroll happened. It does not confirm which die was rerolled (see EXPECTED_9).

- **EXPECTED_1 = 8.** The 9 hits and the d8 shows 5, which is above the 4.5 average, so it is kept (no face is left for a reroll). 5 + 3 = 8.
- **EXPECTED_2 = 10.** "Once per turn … reroll one of the attack's damage dice": the 4 is rerolled to 7. The first hit did not spend the use. 7 + 3 = 10.
- **EXPECTED_3 = 4.** It is the same turn and Puncture is spent ("Once per turn"), so the 1 stands. 1 + 3 = 4.
- **EXPECTED_4 = 4.** It is now the foe's turn, a new turn, so Puncture is available again. The 2 is rerolled to 1 and "you must use the new roll". 1 + 3 = 4.
- **EXPECTED_5 = 0.** 8 + 6 = 14 misses AC 15, so no damage is dealt.
- **EXPECTED_6 = 10.** Puncture needs "when you hit", so the miss did not spend it. The 1 is rerolled to 7, and 7 + 3 = 10.
- **EXPECTED_7 = {WEAPON: 16, PIERCER: 5}** (WEAPON is "engine.attack"). On a natural 20 the weapon dice double (XPHB "Critical Hits"): 6 + 7 + 3 = 16, the modifier not doubled. Enhanced Critical adds one more d8, showing 5, credited to the feat. No die is below average, so nothing is rerolled.
- **EXPECTED_8 = {WEAPON: 16, PIERCER: 8}.** The weapon is again 6 + 7 + 3 = 16. The additional die shows 2, is one of "the attack's damage dice", and is rerolled to 8. Puncture is still unspent this turn because the previous strike rerolled nothing.
- **EXPECTED_9 = {WEAPON: 6, "test.flaming": 6}, given the choice of die.** The d8 shows 3 and the Fire d6 shows 1. The quote limits the *attack* to one that deals Piercing damage, not the die, so the Fire die is eligible: its expected gain is 2.5 against 1.5 for the d8, and 1 becomes 6. The quote alone leaves this **unsettled**: a player choosing the d8 gives {WEAPON: 9, "test.flaming": 1}, equally legal and with the same script length.
- **EXPECTED_10 = {WEAPON: 14, "test.thorned": 15, PIERCER: 9}.** On the critical hit the Slashing Longsword is 5 + 6 + 3 = 14 and Thorned's Piercing d10 doubles to 7 + 8 = 15. The hit deals Piercing damage, so Enhanced Critical adds one Piercing die, a d10 like the Piercing dice it extends ("extra Piercing damage"). It shows 9, which a d8 could not, and nothing is below average to reroll.
- **EXPECTED_11 = 4.** The Longsword deals only Slashing, so there is no Puncture. 1 + 3 = 4.
- **EXPECTED_12 = 6.** The critical hit deals no Piercing damage, so there is neither an additional die nor a reroll. 1 + 2 + 3 = 6.
- **EXPECTED_13 = 4.** The Blowgun has no damage die: flat 1 + Dex 3, neither doubled by a critical hit (XPHB "Critical Hits" doubles dice only). With no damage die there is no "additional damage die" to roll, as the script holding only the d20 confirms. The foe at 20 ft is within the 25 ft normal range, so there is a single d20.
- **EXPECTED_14 = 11.** Savage Attacker (XPHB feat, outside the quote): once per turn on a weapon hit, roll the weapon's damage dice twice and use either roll. If Piercer goes first, 1 is rerolled to 3, then the second roll 8 beats 3. If Savage Attacker goes first, 3 beats 1, then 3 is rerolled to 8. Either order gives 8 + 3 = 11.
- **EXPECTED_15 = "feat.piercer".** This is the feature ID in the brief. Damage a feature adds is credited to the ID of the source that added it (`DamageBag.add`).

## Polearm Master

Common numbers: the hero has Str 16 (+3) and proficiency +3, so attacks are at +6 against AC 15. A d20 of 9 hits and 8 misses. The quote never removes the ability modifier from the Pole Strike, so +3 is added to its d4.

**Test 1** (halberd; foes 5 ft away on each side)
- **EXPECTED_1 = `[]`.** No Attack action has been taken yet ("Immediately after you take the Attack action").
- **EXPECTED_2 = 11.** d20 9 hits (15). The d10 shows 8, +3.
- **EXPECTED_3 = `[one, two]`.** A Halberd is Heavy and Reach, and both foes are within its 10 ft. The order is roster order.
- **EXPECTED_4 = 3.** d20 9 hits; d4 shows 4, +3 = 7 Bludgeoning. Resistance halves it, rounded down (XPHB "Resistance"), and the Slashing immunity does not apply.
- **EXPECTED_5 = False.** The strike cost the Bonus Action.
- **EXPECTED_6 = `[]`.** The last thing done is the Pole Strike, not the Attack action, so a granted second Bonus Action is no longer "immediately after". This rests on the plain reading of "immediately".

**Test 2**
- **EXPECTED_7 = 10.** Natural 20 is a Critical Hit and doubles the dice: 2d4 = 3+4, +3 once.
- **EXPECTED_8 = 13.** The d4 is only "for this attack", so the next Attack action rolls the normal d10: 10+3.

**Test 3** (glaive with Graze)
- **EXPECTED_9 = 3.** d20 8 misses (14). XPHB "Graze" deals the ability modifier (3) in the weapon's type, Slashing, and the foe is immune only to Bludgeoning.
- **EXPECTED_10 = 0.** The Pole Strike misses. Graze deals "the same type dealt by the weapon", which for this attack is Bludgeoning, and the foe is immune.

**Test 4** (halberd with Cleave; foes at 5 and 10 ft)
- **EXPECTED_11 = 7.** The first attack missed, so Cleave is unused. The Pole Strike hits on 9: d4 4, +3.
- **EXPECTED_12 = 50.** The hit triggers XPHB "Cleave" on the second foe (within 5 ft of the first and within reach), with the world's rolls 9 (hit) and 10. The d4 is "for this attack" only, so Cleave's separate attack rolls the d10 (a face of 10 is impossible on a d4). It adds no modifier: 60-10.

**Test 5**
- **EXPECTED_13 = `offered`** (the parameter itself).
- **EXPECTED_14 = True.** Quarterstaff is named.
- **EXPECTED_15 = True.** Still a Quarterstaff, held in two hands; the quote does not ask about grip.
- **EXPECTED_16 = True.** Spear is named.
- **EXPECTED_17 = False.** Greatsword is Heavy but lacks Reach.
- **EXPECTED_18 = False.** Longsword is neither named nor Heavy and Reach.

**Test 6** (spear and longsword, two attacks)
- **EXPECTED_19 = `[]`.** One attack of the Attack action is left, so it is not yet "after" the action.
- **EXPECTED_20 = `{SPEAR}`.** The action is complete and included an attack with the Spear, although the last attack was with the Longsword. The Longsword does not qualify. That `.weapon` is the held Spear, not a d4 copy, is a representation the rules do not settle; I infer it from `Attack`, which looks its weapon up in the hand.

**Test 7** (spear)
- **EXPECTED_21 = `[near]`.** The strike is a melee attack and the Spear's reach is 5 ft. The foe at 20 ft is only in throwing range.
- **EXPECTED_22 = `[]`.** The attack at 20 ft was a throw, so the Spear has left the hand, and nobody is in reach either.

**Test 8**
- **EXPECTED_23 = `[]`.** The hero moved after the attack, so it is no longer "immediately after". This turns on movement breaking immediacy, which is the plain reading but not spelled out. Reach is not the reason: the hero ends 10 ft or less from `two`.
- **EXPECTED_24 = `[]`.** A Dash action came in between, so the last action taken is not the Attack action.
- **EXPECTED_25 = `[]`.** A new turn has begun and no Attack action has been taken in it.

**Test 9**
- **EXPECTED_26 = `PREVENTED`.** XPHB "Charmed": you can't attack the charmer. The attack on `one` is vetoed at declaration, with no dice rolled.
- **EXPECTED_27 = 13.** The vetoed strike must not leave its d4 behind. d20 9 hits `two`, d10 10, +3.

**Test 10** (halberd; foes at 20 ft on each side)
- **EXPECTED_28 = 49.** The foe enters the 10 ft reach and Reactive Strike is made: d20 9 hits. It is an ordinary melee attack with the weapon's own d10: 8+3 = 11, 60-11.
- **EXPECTED_29 = 5.** The Reaction does not stop movement. The foe holds no weapon (reach 5 ft) and has 30 ft of Speed, so it walks on until adjacent.
- **EXPECTED_30 = False.** The Reaction is spent.
- **EXPECTED_31 = 60.** There is no Reaction for the second foe, since one returns only at the start of the hero's turn.

**Test 11** (quarterstaff; foe at 10 ft)
- **EXPECTED_32 = 53.** The foe enters the 5 ft reach; d20 9 hits. The weapon's own d6 shows 4, +3 = 7. The number would be the same on a d4, so this does not test which die is used.

**Test 12**
- **EXPECTED_33 = True.** The foe starts at 10 ft, already inside the Halberd's reach, so moving to 5 ft enters nothing.
- **EXPECTED_34 = True.** The quote says "a creature" and "you can", so an ally is not excluded by the text, only optional. The value rests on the policy not striking its own side. The script corroborates it: no dice are supplied, so any attack would raise.
- **EXPECTED_35 = True.** "You can take a Reaction", and the policy declines.
- **EXPECTED_36 = True.** A Greatsword does not qualify, so there is no Reactive Strike.

**Test 13**
- **EXPECTED_37 = `None`.** The assertion says a profile is declared.
- **EXPECTED_38 = `Perturbation(extra_attacks=1)`, partly unsettled.** The Bonus Action attack is one attack each turn beyond those it had, on "self", and every other field stays at its default. The quote does not settle whether the conditional Reactive Strike should count too (making 2). I read "each turn" as leaving it out, because it depends on enemies approaching and is not made on the hero's own turn.

**Summary:** nothing is wholly unsettled. The values that lean on a reading or convention beyond the quote are EXPECTED_6, 20, 23, 34 and 38. I read only permitted files and ran no tests.

## Protection

I stayed inside the reading limits and ran nothing. `tests/mastery_fixtures.py` and `src/dndsim/features/perturbation.py` are not on the MAY-read list, so I did not open them. Every AC, level and proficiency bonus set by `fighter()`, and what `at()` does, is therefore inferred or flagged.

**Shared working**
- `Strike` rolls the d20 or d20s first, then the longsword's 1d8. STR 16 gives +3, so a damage face of 5 deals 5 + 3 = **8**, if the target has no resistance and no other flat bonus.
- Disadvantage throws two d20s and keeps the lower; Advantage keeps the higher (XPHB "Advantage/Disadvantage").
- The harness requires every scripted face to be used. `[20, 8]` has no damage face, so it only fits a natural 8 that misses. `[20, 9, 5]` only fits a natural 9 that hits. Ally's AC must sit exactly on that boundary, at 9 + attack bonus. I took this from the scripts, not from the fixture.

**Values**
- **EXPECTED_1 = `Outcome.MISS`.** Guard at (0,0) with a Shield is 5 ft from Ally at (1,0) and sees Foe, so "impose Disadvantage on the triggering attack roll" applies. d20s 20 and 8 keep 8, which misses; it is not a natural 1, so not `CRITICAL_MISS`.
- **EXPECTED_2 = False.** "You can take a Reaction to interpose your Shield": the one Reaction is spent (XPHB "Reactions").
- **EXPECTED_3 = 8.** "All other attack rolls against the target until the start of your next turn" still have Disadvantage with no new Reaction. d20s 20 and 9 keep 9, which hits and is not a crit; 5 + 3 = 8.
- **EXPECTED_4 = `Outcome.MISS`.** "All other attack rolls against the target" covers a different attacker, Other at (2,0), adjacent to Ally. d20s 20 and 8 keep 8, a miss.
- **EXPECTED_5 = `Outcome.MISS`.** Round 1 at LATER is still before Guard's next turn starts (round 2, HERO), and Guard is still within 5 ft. d20s 20 and 8 keep 8, a miss.
- **EXPECTED_6 = unsettled; True by the rules.** XPHB "Reactions" returns a spent Reaction at the start of your turn, and round 2 at HERO is Guard's. It turns on `at()`: in the engine only `engine/turn.py` calls `economy.turn_started()`, so if `at()` only moves the clock the value is **False**.
- **EXPECTED_7 = unsettled; tied to EXPECTED_6.** The first Protection has ended ("until the start of your next turn"). If the Reaction is still spent (6 = False), `[9, 5]` is one d20 of 9 plus damage 5: **`Outcome.HIT`**. If it is back (6 = True), Guard still qualifies and its gate accepts, so a new Reaction imposes Disadvantage and `[9, 5]` is two d20s keeping 5: **`Outcome.MISS`**. The two scripts use the same number of faces, so the script does not decide it. **The pairs (True, HIT) and (False, MISS) would both be inconsistent with the quote.**
- **EXPECTED_8 = 10** (both movers). Guard (-1,0) to Ally (1,0) is 2 squares, and Guard (0,0) to Ally (2,0) is 2 squares; 2 x 5 = 10 ft.
- **EXPECTED_9 = `Outcome.HIT`** (both movers). "If you remain within 5 feet of the target" fails at 10 ft, and the Reaction is spent, so there is no Disadvantage: one d20 of 9 hits, then damage 5. Foe at (1,1) is adjacent to Ally at (1,0) or (2,0), so the attack is in reach.
- **EXPECTED_10 = `Outcome.HIT`** (both movers). I read "if you **remain**" as ended for good once broken, so returning does not restore it, and there is no Reaction to start another. This rests on that reading: a "currently within 5 feet" reading would keep the lower of 9 and 5 and give MISS, with the same faces used.
- **EXPECTED_11 = 8** (all three cases). No Shield fails "if you're holding one"; declining is allowed by "you *can* take a Reaction"; `cell=-1` puts Guard 10 ft from Ally, not "within 5 feet of you". Each is a plain d20 of 9 that hits, for 5 + 3.
- **EXPECTED_12 = True** (all three cases). No Reaction was taken, so Guard still has it.
- **EXPECTED_13 = 8.** The trigger is "a target **other than you**", so an attack on Guard is unaffected. One d20 of 11 must hit, since the damage face has to be used; the 11 fits Guard's Shield adding +2 AC over the boundary of 9. 5 + 3 = 8.
- **EXPECTED_14 = True.** Protection did not trigger, so the Reaction is unspent.
- **EXPECTED_15 = 8.** Foe is Invisible, so Guard cannot see it and "a creature you can see attacks" fails. XPHB "Invisible" gives Foe Advantage: d20s 2 and 9 keep 9, a hit, for 5 + 3. Had Protection applied, the two would cancel to a single d20 of 2, a miss with faces left over.
- **EXPECTED_16 = True.** Protection cannot trigger against an unseen attacker, so the Reaction is unspent.
- **EXPECTED_17 = unsettled (exact constructor).** It is a `Perturbation`, whose fields are in a file I may not read, and `base.py` describes `BUFF_PROFILE` only as what the feature does to "its owner and their allies". From the quote it should say:
  - Disadvantage on attack rolls against the protected creature, with no saving throw and no numeric bonus.
  - One protected target, an ally and not the owner, within 5 ft.
  - Cost of a Reaction.
  - Duration `Duration.until_start_of_next_turn_of(guard.initiative)`; the test file imports `Duration`, which fits.

**To close the open items:** `at()` in `tests/mastery_fixtures.py` settles EXPECTED_6 and EXPECTED_7, by whether it calls `economy.turn_started()`. The field list of `Perturbation` settles the form of EXPECTED_17.

## Savage Attacker

Common working:
- Strength 16 gives +3, added once to damage and never doubled (XPHB "Ability Scores", "Damage Rolls"). Greatsword is 2d6 Slashing.
- Script order: the d20, then every damage part's dice in the order added (weapon first), then the second roll of the weapon's dice. This is `DamageThrow` and `roll_twice` in `src/dndsim/hooks/contexts.py`.
- "Use either roll" is the attacker's choice between two whole rolls. I take the attacker to pick the higher.
- Assumption: `mastery_fixtures` is outside my reading limits, so I did not see `fighter`, `seated` or `at`. I assume a d20 of 9 hits and 8 misses (the scripts imply it), that the fighters bring no other damage modifier or defence, and that the foe has enough hit points not to cap damage.

- **EXPECTED_1 = 14.** "Roll the weapon's damage dice twice and use either roll": 3+4=7 vs 6+5=11; 6+5=11 vs 3+4=7; 6+5=11 vs 6+1=7. The better whole roll is 11 in all three cases, and 11 + 3 = 14. Case three excludes picking the best dice individually (6+6+3 = 15).
- **EXPECTED_2 = 23.** A d20 of 20 is a Critical Hit, so the weapon's dice are 4d6 (XPHB "Critical Hits") and both rolls are of 4d6. The first is 1+2+3+4 = 10, the second 5+5+5+5 = 20; 20 + 3 (not doubled) = 23.
- **EXPECTED_3 = 16.** Weapon 3+4 = 7, then Flaming's 1d6 Fire = 2, then the weapon's second roll 6+5 = 11. Only "the weapon's damage dice" are rolled twice, so the Fire die is thrown once and stands: 11 + 3 + 2 = 16.
- **EXPECTED_4 = 14.** The preceding strike (d20 of 8) misses, and the feat applies "when you hit", so the turn's use is not spent. This hit rolls 7 vs 11: 11 + 3 = 14.
- **EXPECTED_5 = 10.** Second hit in the same turn, and "once per turn" is already spent. One roll only, matching the two scripted dice: 3+4+3 = 10.
- **EXPECTED_6 = 14.** `at(world, 1, FOES)` reads as moving to the foe's turn in the same round (inferred from its name and arguments). "Once per turn" means any turn, not "once on your turn", so the use is back: 7 vs 11, 11 + 3 = 14.
- **EXPECTED_7 = 4.** XPHB "Unarmed Strike", Damage option: 1 + Strength modifier = 1 + 3 = 4 Bludgeoning. It is not a hit "with a weapon" and has no damage dice, so the feat does nothing; the script holds only the d20.
- **EXPECTED_8 = 14.** The Unarmed Strike did not spend the "once per turn" use, because the feat only applies "when you hit a target with a weapon". The Greatsword hit in the same turn rolls 7 vs 11: 11 + 3 = 14.

Unsettled: none, subject to the `mastery_fixtures` assumption above.

## Sharpshooter

Shared facts:
- The hero is level 5 with proficiency +3, and proficient with everything (the fixture names no weapon training). Every foe has AC 15 and 60 HP, with no damage defences.
- Dex 16 gives +3. The feat's Dexterity increase makes it 17, still +3, so the values hold whether or not the class applies the increase.
- Cells are 5 ft: cell 1 is 5 ft, cell 5 is 25 ft and cell 31 is 155 ft.
- The Longbow is a Ranged weapon, 1d8, range 150/600. It is Heavy, so XPHB "Heavy" imposes Disadvantage below Dex 13. Its Slow mastery adds no damage and no dice.
- The NEEDS_HOOK gap (Bypass Cover) affects no value, because nothing here has cover. No APPROXIMATED entry is declared.

Values:
- **EXPECTED_1 = `{"engine.attack": 8}`** (`{WEAPON: 8}`). "Firing in Melee" removes the close-combat Disadvantage at 5 ft, "Long Shots" removes the long-range Disadvantage at 155 ft, and both apply for cells `(31, 1)`. One d20 is rolled: 9 + 3 Dex + 3 proficiency = 15, which meets AC 15 and hits, and the second face is the d8: 5 + 3 = 8. The feat adds no damage, so the weapon is the only source.
- **EXPECTED_2 = 0.** Without the feat, XPHB "Ranged Attacks in Close Combat" (cell 1) or the XPHB "Range" property (cell 31, 155 ft > 150 ft) imposes Disadvantage. Faces 9 and 2 are both d20s, the lower is kept, and 2 + 6 = 8 misses AC 15. The Longbow has Slow, not Graze, so a miss deals nothing.
- **EXPECTED_3 = 14.** "Firing in Melee" leaves a single d20, and the natural 20 is a Critical Hit (XPHB "Critical Hits"). The weapon's dice double to 2d8 and the modifier does not: 5 + 6 + 3 = 14.
- **EXPECTED_4 = 0.** The Dagger is a Melee weapon with Thrown (20/60), so at 25 ft it makes a ranged attack at long range. "Long Shots" covers only "attack rolls with Ranged weapons", so the Disadvantage stays. The d20s are 9 and 2, the 2 is kept, and 2 + 3 (Finesse, Dex) + 3 = 8 misses AC 15.
- **EXPECTED_5 = 0.** The feat removes only the close-combat Disadvantage, and `Hindered` imposes its own from an unrelated source, which stands. The d20s are 9 and 2, the 2 is kept, and 2 + 6 = 8 misses AC 15.
- **EXPECTED_6 = 0.** Dex 10 (11 with the feat's increase) is below 13, so XPHB "Heavy" imposes Disadvantage, and no quoted clause removes that. The d20s are 19 and 2, the 2 is kept, and 2 + 0 Dex + 3 proficiency = 5 misses AC 15.

None unsettled. In every test the scripted faces are used exactly: d20 + d8 in test_1, d20 + 2d8 in test_3, and two d20s in the rest.

Files read:
- **SCRATCH:** `DERIVER.md`, `briefs/sharpshooter.md` and `blind/test_sharpshooter.blind.py`
- **tests/:** `golden/mastery_fixtures.py`, `conftest.py`, `golden_harness.py`, `weapon_fixtures.py`, and part of `interaction_fixtures.py`
- **src/dndsim/, in full:** `engine/d20.py`
- **src/dndsim/, in part:** `engine/attack.py`, `core/geometry.py`, `core/rng.py`, `rules/constants.py` and `hooks/contexts.py`

I also ran greps over the rest of `src/dndsim/`, with `features/` excluded or outside the path searched. I opened no forbidden file and ran no tests.

## Slasher

I read only the permitted files and ran nothing.

**Common working**
- To hit is Str +3 plus proficiency +3, so +6 against AC 15: a d20 of 9 or more hits, and 8 (total 14) misses.
- A longsword hit deals its scripted die +3 Slashing. The unmodified Speed is 30 (`StatBlock` default).
- Seats: hero 15, foe 10, Other 8.
- The brief declares no gaps, so nothing is derived under an approximation. Only `Slasher` is attached, so the Longsword's Sap mastery plays no part.

**Not settled by the quote and XPHB:** EXPECTED_20 and part of EXPECTED_22. EXPECTED_6 rests on a rule from the XDMG, not the XPHB.

**test_1**
- **EXPECTED_1 = 8.** d20 9 + 6 = 15 meets AC 15 (XPHB "Attack Rolls"). Damage is 5 + 3.
- **EXPECTED_2 = 20.** The hit deals Slashing, so "reduce the Speed of that creature by 10 feet" gives 30 - 10.
- **EXPECTED_3 = 20.** The end of Other's turn in round 1 is still before "the start of your next turn" (hero, round 2).
- **EXPECTED_4 = 30.** The start of the hero's round 2 turn ends the reduction.

**test_2**
- **EXPECTED_5 = (20, 30).** Both 9s hit in one hero turn. "Once per turn" was spent on the first hit (foe), so `second` keeps 30.
- **EXPECTED_6 = 20.** Other has its own use, and its hit lands while the hero's reduction still runs. This rests on XDMG "Combining Game Effects": effects of the same name do not add up, and only one applies while they overlap. The quote alone does not say this; if the two reductions added, the value would be 10.
- **EXPECTED_7 = 20.** The hero's reduction ends at the start of its round 2 turn. Other's lasts until the start of Other's round 2 turn, so one reduction of 10 remains, whichever way EXPECTED_6 goes.
- **EXPECTED_8 = 30.** Other's reduction ends at the start of its round 2 turn.

**test_3**
- **EXPECTED_9 = 14.** A natural 20 is a Critical Hit, and the weapon dice are rolled twice (XPHB "Critical Hits"): 5 + 6, + 3 once.
- **EXPECTED_10 = 0.** The Slashing crit gives the foe Disadvantage until the hero's next turn. It rolls 19 and 8 and uses 8 (XPHB "Disadvantage"): 14 misses.
- **EXPECTED_11 = 0.** The clause says "Disadvantage on attack rolls", against anyone and not only the first roll. The lower of 8 and 19 is 8, a miss.
- **EXPECTED_12 = 8.** At the start of the hero's round 2 turn the Disadvantage is over. One d20 of 19 hits (not a crit), then die 5 + 3.

**test_4**
- **EXPECTED_13 = 0.** The hero's Disadvantage has ended, but Other's crit in round 1 holds until the start of Other's round 2 turn. The lower of 19 and 8 is 8, a miss.
- **EXPECTED_14 = 8.** Other's round 2 turn starts and its Disadvantage ends. One d20 of 19 hits, then 5 + 3.

**test_5**
- **EXPECTED_15 = 8.** The hero's natural 19 hits but is no Critical Hit (XPHB crits on 20), so there is no Disadvantage. The foe rolls one d20: 9 hits, 5 + 3.

**test_6**
- **EXPECTED_16 = 30.** d20 8 + 6 = 14 misses, and the Hamstring needs a hit.
- **EXPECTED_17 = 30.** The Maul hits and crits (four d6 faces for the doubled 2d6), but its damage is Bludgeoning, not Slashing.
- **EXPECTED_18 = 8.** The crit dealt no Slashing damage, so there is no Disadvantage. The foe holds a longsword: one d20 of 9 hits, 5 + 3.

**test_7**
- **EXPECTED_19 = 0.** 5 + 3 = 8, less the fixture's flat reduction of 10, floored at 0 (XPHB "Damage Rolls": never negative damage).
- **EXPECTED_20 = unsettled, 30 or 20.** It turns on whether a hit whose Slashing damage is reduced to 0 is "an attack that deals Slashing damage". If the creature must actually take Slashing damage, it is **30**, which I think is the more literal reading. If the attack's damage type is enough, it is 20.

**test_8**
- **EXPECTED_21 = None.** Slasher hinders an enemy, so it must declare a `DEBUFF_PROFILE`, and the class default for "none declared" is `None`. The next line calls `.of()` on it, which also needs it not to be `None`.
- **EXPECTED_22 = partly unsettled; best derivation `Perturbation(their_disadvantage=True, targets="target", duration=Duration.until_start_of_next_turn_of(HERO))`.**
  - Settled by the quote: "it has Disadvantage on attack rolls" is `their_disadvantage`, "that creature" is `target`, and "until the start of your next turn" is anchored to the owner's initiative (`HERO`). There is no save, concentration or repeat.
  - Unsettled: whether `speed` is set. That field is "the feet of Speed the creature is left with", so "reduce by 10" has no fixed value there. A profile that assumes a 30 ft target would add `speed=20`.

## Tavern Brawler

I read only the permitted files, and ran nothing.

**Assumed.** `fighter`, `seated`, `at`, `give`, `HERO` and `FOES` come from `tests/golden/mastery_fixtures.py`, which I may not read. I inferred these from the blind file:
- The hero stands at (0,0) and the foe at (1,0), 5 ft apart.
- `seated` leaves it the hero's turn. Test 5's explicit `at(world, 1, FOES)` implies this.
- The foe has no resistance, and enough HP.
- The foe's AC is such that a natural 9 hits and a natural 8 misses with Str +3 plus proficiency. The scripts force this: a hit on `[8]` would need a d4 face that is not there, and a miss on `[9, x]` would leave a face over, which fails the fixture.

Strength 16 gives +3. No APPROXIMATED entry applies.

- **EXPECTED_1 = the parameter `dealt`.** It is the row's own value, EXPECTED_2 to EXPECTED_6, and not one constant.
- **EXPECTED_2 = 6.** The 9 hits. Enhanced Unarmed Strike deals 1d4 (3) + Str 3, "instead of the normal damage".
- **EXPECTED_3 = 7.** The d4 shows 1, and Damage Rerolls throws it again for 4. 4 + 3 = 7.
- **EXPECTED_4 = 4.** The d4 shows 1 and is rerolled to 1, and "you must use the new roll", so there is no second reroll. 1 + 3 = 4.
- **EXPECTED_5 = 8.** Natural 20: XPHB "Critical Hits" doubles the dice and not the modifier. 2d4 (2 + 3) + 3 = 8.
- **EXPECTED_6 = 9.** Critical Hit: the first d4 is 2, and the second is 1, rerolled to 4. 2 + 4 + 3 = 9.
- **EXPECTED_7 = 7.** The clause says "1d4 plus your Strength modifier", whatever ability made the attack roll. 4 + Str 3 = 7, not 4 + Dex 4 = 8.
- **EXPECTED_8 = 4.** With no `weapon=`, the attack uses the Longsword in hand, so neither the d4 nor the reroll applies ("for your Unarmed Strike"). The weapon die shows 1, and 1 + Str 3 = 4; whether it is a d8 or a versatile d10 makes no difference.
- **EXPECTED_9 = 5.** Push needs a hit "with an Unarmed Strike". The Longsword hit does not push, so the foe stays 5 ft away.
- **EXPECTED_10 = 5.** The 8 misses, and Push needs a hit, so nothing moves. The Huge foe is anchored at (1,0), and its near edge is also 5 ft away.
- **EXPECTED_11 = 6.** d4 (3) + Str 3, and Push comes on top of the damage ("deal damage to the target and also push it"). The earlier miss did not use up the once-per-turn benefit.
- **EXPECTED_12 = 10, for both sizes.** Push 5 ft from 5 ft away, and the clause has no size limit, so Huge is pushed too. Medium goes to (2,0); Huge goes diagonally to (2,1) by `compass_step` (doubled centre offsets 4 and 2), and its x gap is 2 cells, 10 ft.
- **EXPECTED_13 = 5, for both sizes.** The hero moves to (1,0), next to the foe at (2,0) or the Huge foe at (2,1), so 5 ft. The second hit is on the same turn, and "only once per turn" rules out another push.
- **EXPECTED_14 = (6, 5).** Damage is 3 + 3 = 6. The attack is not "part of the Attack action" (`attack_action` defaults to False), so there is no push.
- **EXPECTED_15 = (6, 5).** The d4 clause has no turn condition, so damage is 6. Push applies only "on your turn", and it is the foes' turn, so there is no push.
- **EXPECTED_16 = (6, 5).** Push is optional ("you can"), and declining it leaves the foe at 5 ft. The d4 is also a "you can", and the quote does not say which of the two `declines=True` refuses. The script settles it: the 3 must be consumed, so the d4 is still rolled, 3 + 3 = 6 (declining the d4 too would deal 1 + 3 = 4 and leave a face over).

**Unsettled: none.** EXPECTED_16's damage rests on the script being fully consumed, not on the quote alone. The distances rest on the seating assumed above.

## Thrown Weapon Fighting

Three of four values are derived; EXPECTED_4 is unsettled in its exact form.

**Limits and assumptions**
- The brief declares no NEEDS_HOOK and no APPROXIMATED entries, so nothing here is derived under an approximation.
- The blind test imports `fighter`, `HERO` and `seated` from `mastery_fixtures`. That file is not on the permitted list, so I did not open it.
- I therefore assume three things about it:
  - `apart` counts 5-ft cells from the hero, so 1 = 5 ft and 2 = 10 ft.
  - Neither fighter has any other damage source, Resistance or damage reduction.
  - The foe's AC is low enough for a natural 9 to hit (9 + 3 = 12, plus Proficiency Bonus if the hero is proficient) and its HP does not cap the damage.
- The scripts support the hit: each supplies a damage face after the 9, and the harness fails a test with a face left over.

**Values**
- **EXPECTED_1 = 9 (both parameters).** At 10 ft the Handaxe is out of its 5-ft reach, so it is thrown (XPHB "Thrown"), and the Dart is a Ranged weapon with Thrown; both are ranged attack rolls with a Thrown weapon. 10 ft is inside the 20-ft normal range with no enemy within 5 ft, so there is one d20 (9, a hit) and then the damage die (4). Damage is 4 + 3 (Handaxe Str 16; Dart Finesse, Str and Dex both 16) + 2 from "you gain a +2 bonus to the damage roll" = 9.
- **EXPECTED_2 = 14.** The natural 20 is a Critical Hit (XPHB "Critical Hit": roll the attack's damage dice twice), so the thrown Handaxe's 1d6 becomes 2d6, rolling 5 and 4. The +3 Str modifier and the quoted +2 are flat and are not doubled. 5 + 4 + 3 + 2 = 14.
- **EXPECTED_3 = 7 (both loop cases).** The Handaxe at 5 ft is within reach, so it is a melee attack roll, not "a ranged attack roll": no bonus, 4 + 3 (Str) = 7. The Longbow at 10 ft is a ranged attack roll but lacks the Thrown property: no bonus, 4 + 3 (Dex) = 7, and Dex 16 meets the Heavy minimum of 13, so there is no Disadvantage and one d20.
- **EXPECTED_4 = unsettled in its exact form.** The quote settles the content: a buff to the owner of a flat +2 to damage, per hit, with no dice, no attack-roll bonus, no save and no duration. How that is written as a `Perturbation` turns on its field names and units, and on whether the profile can or must express the "ranged attack with a Thrown weapon" condition; `features/perturbation.py` is outside my reading limits. If it has a single flat damage-per-hit field, that field is 2 and every other field is at its default.

**To close EXPECTED_4:** compare the key against "flat +2 damage per hit, everything else default", or send me the `Perturbation` field definitions and I will write the literal.

**Files used**
- briefs/thrown_weapon_fighting.md
- blind/test_thrown_weapon_fighting.blind.py
- src/dndsim/engine/attack.py
- tests/weapon_fixtures.py
- tests/conftest.py
- tests/golden_harness.py

## Two Weapon Fighting

All ten values are settled, on one inference. `fighter`, `seated` and `HERO` come from `mastery_fixtures`, which is not on my reading list, so I did not open it. I inferred the foe's AC and the hero's proficiency bonus from the scripts instead:
- **Hits and misses.** `scripted_rng` fails on leftover faces. Hits therefore need a d20 plus damage dice, and a script holding only a d20 must be a miss.
- **AC.** A d20 of 8 at Dex +3 misses, while 9 at +3, 13 at -1, 12 at +0 and 8 at +4 all hit. Those are consistent only with a foe AC of exactly 12 + the hero's proficiency bonus (as added to the roll).
- **Assumed.** `fighter` gives no other damage bonus, and the foe has no Resistance or damage reduction.

`APPROXIMATED` is empty, so no value rests on an approximation. Abilities use XPHB "Ability Modifiers": 16 is +3, 8 is -1, 10 is +0, 18 is +4. Both weapons are Finesse, so the better of Str and Dex is used (XPHB "Finesse"; the engine takes the better).

- **EXPECTED_1 = 7.** Shortsword attack of the Attack action: d20 of 9 hits, 1d6 rolls 4, plus the normal Dex modifier +3 (XPHB "Damage Rolls"). It is not the Light extra attack, so the feat changes nothing in any of the three cases.
- **EXPECTED_2 = `dealt`, the case's parameter.** It is 5, 9 and 2 for the three cases in order, i.e. EXPECTED_3, EXPECTED_4 and EXPECTED_5.
- **EXPECTED_3 = 5.** With the feat, d20 of 9 hits and the Dagger's 1d4 rolls 2. "You can add your ability modifier to the damage of that attack" adds +3.
- **EXPECTED_4 = 9.** With the feat, a natural 20 is a Critical Hit, which rolls the weapon's dice twice (XPHB "Critical Hit"): 2 + 4 = 6. The modifier is not a die, so +3 is added once.
- **EXPECTED_5 = 2.** Without the feat, d20 of 9 hits and 1d4 rolls 2. "You don't add your ability modifier to the extra attack's damage unless that modifier is negative", and +3 is positive, so nothing is added.
- **EXPECTED_6 = 5.** The first attack's d20 of 8 misses, but the Attack action was still made with a Light weapon, so the extra attack is available. Nick (XPHB "Mastery Properties") only moves the Light extra attack into the Attack action, so it is still "an extra attack as a result of using a weapon that has the Light property". d20 of 9 hits: 1d4 of 2, +3 from the feat.
- **EXPECTED_7 = `dealt`, the case's parameter.** It is 2, 3 and 7 for the three cases in order, i.e. EXPECTED_8, EXPECTED_9 and EXPECTED_10. The first attack's d20 of 2 misses in each case and rolls no damage.
- **EXPECTED_8 = 2.** Dex 8 and Str 8 both give -1, and d20 of 13 hits: 1d4 of 3, -1. Light already applies a negative modifier, and the feat adds it only "if you aren't already adding it", so it counts once (not 1).
- **EXPECTED_9 = 3.** Dex 10 and Str 10 give +0, and d20 of 12 hits. 1d4 of 3, +0.
- **EXPECTED_10 = 7.** Finesse takes Str 18 (+4) over Dex 10 (+0), for both the attack and the damage roll. d20 of 8 hits: 1d4 of 3, +4 from the feat.

## Unarmed Fighting

APPROXIMATED and NEEDS_HOOK are both empty, so nothing here is derived under an approximation.

**What I could not read.** The two files below are outside my reading limits, and some values depend on them.
- `tests/golden/mastery_fixtures.py` defines `fighter`, `give`, `seated` and `HERO`. I therefore don't know the default hit points, AC or level. Below, **M** is `fighter()`'s maximum hit points.
- `src/dndsim/features/perturbation.py` defines the `Perturbation` vocabulary.

**Common working.** Strength 16 gives +3. An Unarmed Strike normally deals 1 + Str Bludgeoning (XPHB "Unarmed Strike"), which is 4 here. I take a d20 face of 9 to hit, because the script supplies a damage face after it and every face must be consumed.

- **EXPECTED_1 = `dealt`.** This is the parametrized name, so it takes EXPECTED_2 to EXPECTED_5 in turn.
- **EXPECTED_2 = 11.** With no weapon or Shield, "the d6 becomes a d8". d20 = 9 hits and d8 = 8, so 8 + 3 = 11, replacing the normal 1 + 3.
- **EXPECTED_3 = 18.** d20 = 20 is a Critical Hit, so the attack's damage dice are rolled twice and the modifier is added once (XPHB "Critical Hits"). The substituted d8 is the attack's own die: 8 + 7 + 3 = 18.
- **EXPECTED_4 = 9.** A Longsword is held, so the die stays 1d6. d20 = 9 hits and d6 = 6, so 6 + 3 = 9.
- **EXPECTED_5 = 9.** A Shield is held, so the die stays 1d6: 6 + 3 = 9.
- **EXPECTED_6 = unsettled as a literal.** The rules give 1d6 in place of the flat 1 on an Unarmed Strike hit, a gain of 1d6 - 1 (mean +2.5), the same for the Longsword and the Shield case. If the profile is extra damage per hit over the normal strike, that is `Amount(Dice(1, 6), -1)`, which fits the test's `Dice` and `Amount` imports. It turns on the `Perturbation` field names, on whether the profile states a gain or the whole 1d6, and on whether it also carries the start-of-turn 1d4.
- **EXPECTED_7 = unsettled as a literal.** Empty-handed, the gain is 1d8 - 1 (mean +3.5), so `Amount(Dice(1, 8), -1)` on the same reading. It turns on the same three points as EXPECTED_6, and must differ from it only in d8 for d6.
- **EXPECTED_8 = 4.** The strike uses the held Longsword, which is not an Unarmed Strike, so the feat does nothing. d20 = 9 hits and the weapon die = 1, so 1 + 3 = 4 (Slashing).
- **EXPECTED_9 = 10, for both attachment orders.** The hero is empty-handed, so Unarmed Fighting's d8 applies. The face 1 is rerolled under XPHB "Tavern Brawler" (Damage Rerolls: reroll a 1 on an Unarmed Strike damage die, and use the new roll), giving 7 + 3 = 10.
  - Tavern Brawler's own 1d4 option cannot be the die used, because 7 is not a d4 face.
  - The policy declines every gate, so this needs the reroll to be ungated. The script supports that, since the third face must be consumed.
- **EXPECTED_10 = (M - 3, M).** Only One is Grappled by the hero. At the start of the hero's turn it takes 1d4 = 3, and Two is not grappled.
- **EXPECTED_11 = M - 3.** The clause fires "at the start of each of *your* turns", so One's own turn deals nothing.
- **EXPECTED_12 = M - 7.** One is still Grappled at the start of the hero's second turn and takes 1d4 = 4: 3 + 4 = 7 in total.
- **EXPECTED_13 = [M - 3, M].** Both foes are Grappled, but the damage goes to "one creature", so one d4 = 3 is dealt to one of them. The sort puts the damaged one first, and the test does not depend on which it is.
- **EXPECTED_14 = (M, M), for both cases.** With `held=()` nobody is Grappled by the hero. With `declines=True` the "you can" is refused, so no die is rolled.
- **EXPECTED_15 = M.** One is Grappled by the Ally, not "Grappled by you", so the hero's turn deals nothing and rolls nothing.

**Still open.**
- EXPECTED_10 to EXPECTED_15 are settled as differences from M. Their absolute values need `fighter()`'s default maximum hit points, and assume M is at least 8 so that One survives.
- EXPECTED_6 and EXPECTED_7 need the `Perturbation` vocabulary before they can be compared as literals.
