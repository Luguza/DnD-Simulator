# The derivers' workings — w4e

The table they belong to is in [`docs/decisions.md`](../decisions.md) § w4e. They were given the quotes, the
shared fixtures under `tests/` and the rulings of that section on the second blade, the Assassin's extra damage,
when no Psionic Energy Die is rolled, and where a teleport lands. "Unsettled" on a hidden input (a die's face, a
selector) is a value the golden puts in, and no rule fixes.

## test_psychic_blades.py
Hero: level 5, Dex +3, PB +3, so +6 vs AC 15. The first blade is 1d6+3, the second 1d4+3. The foe has 60 HP. d20 9 = 15, a hit.

| n | value | working |
|---|---|---|
| 1 | 53 | 9+6=15 hits; 4+3=7 ("1d6 Psychic; Finesse"); 60-7. |
| 2 | unsettled, 9-19 | d20 of the second blade. Exactly two faces are used (d20, d4) and Vex is not attached, so there is no Advantage. It must hit without a Critical Hit, which would use two d4s. A miss would use one face. |
| 3 | unsettled, 1-4 | "Damage die of this bonus attack is 1d4". |
| 4 | unsettled: 50 - EXPECTED_3 (46-49) | 53 - (d4 + 3). The ruling adds the ability modifier. |
| 5 | False | "As a Bonus Action": it is spent. |
| 6 | `()` | "The blade vanishes immediately after it hits or misses". Both hands are empty. |
| 7 | False | No Bonus Action is left. |
| 8 | 50 | d20 2 misses (8). A natural 20 is a Critical Hit (XPHB): 2d4 = 4+3, +3 not doubled = 10. |
| 9 | 57 | First misses. 9 hits for 3+3=6 Psychic; Resistance halves it to 3. |
| 10 | False | "After you attack with the blade": no attack made yet this turn. |
| 11 | `Outcome.MISS` | 8+6=14 < 15. |
| 12 | unsettled, 1-8 | One face only, so the second blade must miss. It is allowed after a miss, since the text says "after you attack", not "hit". |
| 13 | False | The attack was with a Dagger, not the blade. |
| 14 | False | "On the same turn": the blade was thrown in round 1, and this is round 2. |
| 15 | unsettled, 9-19 | d20. 60 ft is within normal range (60/120) and no enemy is adjacent, so there is no Disadvantage. Two faces means a non-critical hit. |
| 16 | unsettled, 1-4 | The d4. |
| 17 | unsettled: 50 - EXPECTED_16 (46-49) | First hit 4+3=7 leaves 53, then - (d4+3). |
| 18 | False, all three kits | A Shield or Dagger fills one hand. The first blade used the only free one, so the "other hand" is not free. |
| 19 | False | The grapple fills one hand (XPHB Grappling). Same reason as 18. |
| 20 | unsettled, 1-8 | One face, a miss. It is legal because the first blade was in the off hand and the main hand is free after the stow ("free now" ruling). |
| 21 | 0 | `draw` returns the hand used, main first. The first blade has vanished, so the main hand (0) is free. |
| 22 | unsettled, 1-8 | One face, a miss. The first blade was in hand 0, now holding a Dagger; hand 1 is free. |
| 23 | `(DAGGER,)` | The second blade vanished; the drawn Dagger remains. |
| 24 | False | The second Dagger fills hand 1, so no hand is free even with a Bonus Action granted. |
| 25 | unsettled, 1-8 | One face, a miss. An Opportunity Attack blade on your own turn is still "after you attack with the blade on your turn". |
| 26 | True | The hero's Bonus Action was never spent. |
| 27 | False | It is the foe's turn, not "on your turn". |
| 28 | 49 | First misses. 9 hits: d4 2 + 3 = 5. Sneak Attack 3d6 (ally within 5 ft of the target, Finesse) = 1+2+3 = 6. 60-11. |
| 29 | 44 | 4+3=7 leaves 53. Vex Advantage (2, 9) uses 9: 2+3=5 leaves 48. Vex again, lasting to the end of the next turn: (9, 2) uses 9: 1+3=4 leaves 44. |
| 30 | `("Psychic Blade",)` | `MAKES` is a tuple of printed weapon names. |
| 31 | None | It is asserted to be declared; `None` is the no-profile default. |
| 32 | `Perturbation(extra_attacks=1)` | One additional attack as a Bonus Action. The quote fixes the 1. That no other field is set (such as `duration`) is my reading of `Perturbation`; the test imports nothing else a profile would need. |

## test_homing_strikes.py
Level 9: PB +4, Dex +3, so +7 vs AC 15. The Energy Dice are 8d8 (level 9 row). Damage is 1d6+3.

| n | value | working |
|---|---|---|
| 1 | `(Outcome.HIT, 7)`, all four cases (an `AttackResult`) | 5+7+3=15; 2+7+6=15; 7+7+1=15; 7+7+8=22. All turn to a hit, for 4+3=7. |
| 2 | 7 | "If this causes the attack to hit, the die is expended": 8-1. |
| 3 | `Outcome.MISS` | 5+7+2=14; 2+7+5=14. |
| 4 | 8 | It did not cause a hit, so no die is expended. |
| 5 | 7 | 8+7=15 hits unaided; 4+3. |
| 6 | 8 | No miss, so no die. |
| 7 | `Outcome.CRITICAL_MISS` | A natural 1 misses whatever is added (ruling), and no die is rolled. This is the engine's name for a natural 1 miss. |
| 8 | 8 | Nothing rolled or expended. |
| 9 | `Outcome.MISS` | Dex 10 gives +4. 2+4+8=14 < 15, so no face could help and no die is rolled. |
| 10 | 4 | 3+4+8=15 hits; d6 4 + 0. |
| 11 | 4 | Level 11: d10, PB +4. 2+4+9=15 hits; d6 4 + 0. |
| 12 | 7 | Level 11 also has 8 dice; one expended. |
| 13 | 7 | AC 15+5=20. 5+7+8=20 hits; 4+3. |
| 14 | `Outcome.MISS` | 4+7+8=19 < 20: no die rolled (one face scripted). |
| 15 | `Outcome.MISS` | Rapier: 5+7=12. The feature needs "your Psychic Blade". |
| 16 | `faces` (the local holding EXPECTED_21); contents unsettled | Reads as the variable assigned on the line above. |
| 17 | unsettled | An input selector. Any that picks the only foe works; `'first of enemies'` is the other file's form. |
| 18 | unsettled: 60 - (d4 + 3 + sum of 5d6) | Turns on EXPECTED_21. At level 9 Sneak Attack is 5d6, so a non-critical hit leaves 23-51. |
| 19 | unsettled: 7 if the second blade's hit came from the die, 8 if it hit unaided | Turns on EXPECTED_21. The file's subject suggests 7. |
| 20 | 7 | (2, 8) are two d20s from Vex Advantage: 8+7=15 hits, 4+3. There is no Sneak Attack, as only the economy is refreshed and it was already dealt this turn. Without Advantage it is 2+7+8=17, also 7. |
| 21 | unsettled | A list of faces. EXPECTED_20's three-face script needs this attack to hit and spend Sneak Attack. If homed: d20 2-7 (one die, no Advantage, as the first blade missed), a d8 bringing it to 15, a d4, then five d6. |
| 22 | `Outcome.MISS` | 7+7=14 and all 8 dice are spent: "you can't use a power ... when your Psionic Energy Dice are all expended". |
| 23 | `Outcome.MISS` | "You can": an empty policy declines. 14 < 15. |
| 24 | 8 | Nothing expended. |
| 25 | None | As in the other file. |
| 26 | `Perturbation(to_hit=Amount("1d8"))` | "Add the number rolled to the attack roll"; d8 at level 9. That no other field is set is my reading. |

## test_assassinate.py
Level 5: +6 vs AC 15. Rapier is 1d8+3 Piercing, Sneak Attack is 3d6, the extra damage is 5. Dict keys are `WEAPON`, `SNEAK`, `ASSASSIN`.

| n | value | working |
|---|---|---|
| 1 | `{WEAPON: 8, SNEAK: 7, ASSASSIN: 5}` | Round 1, the foe has not acted: Advantage (2, 12), 18 hits. 5+3; 1+2+4; Rogue level 5. |
| 2 | 20 | 8+7+5. |
| 3 | `{WEAPON: 14, SNEAK: 9, ASSASSIN: 5}` | (20, 4) is a Critical Hit: 2d8 = 5+6, +3 = 14; 6d6 = 9. The extra 5 is a number, so not doubled (ruling). |
| 4 | `{WEAPON: 8, SNEAK: 7, ASSASSIN: 5}` | The foe has begun its turn, so no Advantage and one d20: 15 hits. Sneak Attack comes from the ally within 5 ft. Still round 1, so the extra applies. |
| 5 | False | No turn of the foe's was ever recorded; `at` moves only the clock (assumed, unread). |
| 6 | `{WEAPON: 8, SNEAK: 7}` | Round 2: neither Advantage nor extra damage. One d20 at 15 hits; Sneak Attack via the ally. |
| 7 | `{WEAPON: 8}` | Same turn: Advantage (12, 2) hits, 5+3. Sneak Attack is once per turn, and no Sneak Attack means no extra. |
| 8 | `{WEAPON: 8}` | The foe has taken a turn: no Advantage and no ally, so no Sneak Attack and no extra. |
| 9 | `(Outcome.MISS, 0)` | Advantage (2, 8): 14 < 15. |
| 10 | `{WEAPON: 8, SNEAK: 3, ASSASSIN: 5}` | Opportunity Attack on the foe's turn, round 1. A new turn renews Sneak Attack (ally): 1+1+1. The extra applies to "any target during that round". |
| 11 | `{WEAPON: 8, SNEAK: 3, ASSASSIN: 5}`, both orders | XPHB Cunning Strike: Trip costs 1d6, leaving 2d6 = 1+2. Sneak Attack still hits, so the full level is added. |
| 12 | True | XPHB Trip: Dex save DC 8+3+3=14; the scripted 1 + 0 fails, so Prone. |
| 13 | `extra` (the parameter) | The Rogue level of each case: 3 and 11. |
| 14 | 3 | "Equal to your Rogue level"; Sneak Attack 2d6 matches level 3. |
| 15 | 11 | Same; 6d6 matches level 11. |
| 16 | 10 | All 20 is Piercing ("damage of the weapon's type"); Resistance halves the total. |
| 17 | 14 | "Advantage on Initiative rolls": max(4, 11) + 3. The last 1 is the tiebreak draw. |
| 18 | True | Two d20s and one tiebreak use all three faces. |
| 19 | None | As in the other files. |
| 20 | unsettled; best reading `Perturbation(advantage=True, damage_per_hit=5)` | The quote gives Advantage and +5 at level 5 (the `creature` default). It does not settle whether damage dealt only on a Sneak Attack hit is declared as per-hit, or whether a first-round `duration` is set. The test imports neither `Amount` nor `Duration`, which fits a plain 5 and no duration. |

Notation: r = the Energy Die face scripted. Cells are 5 ft, so 10 × r ft = 2r cells. The hero starts at Cell(0,0).

## test_psychic_teleportation.py

Level 9 gives 8d8. The hero has Speed 30 and is empty-handed.

| n | value | working |
|---|---|---|
| 1 | unsettled (any face 1-8) | The test supplies this face. Only r >= 3 reaches the 30 ft default. |
| 2 | Cell(-min(6, 2r), 0); Cell(-6, 0) for r >= 3 | Default is away from the foe at x=1, so west; 30 ft = 6 cells. r=1 gives -2, r=2 gives -4. |
| 3 | 7 | "expend one Psionic Energy Die": 8 - 1. |
| 4 | False | "As a Bonus Action": the only one is spent. |
| 5 | True | XPHB Opportunity Attacks: a teleport does not provoke, so the foe keeps its Reaction. |
| 6 | 30 | XPHB Teleportation: it uses no movement, so all 30 ft is left. |
| 7 | () | "the blade vanishes"; the hero started holding nothing. |
| 8 | False | No Bonus Action is left. |
| 9, 13, 16, 19 | unsettled (faces) | 9 is the parameter `roll`, whose cases are 13, 16 and 19. |
| 10, 14, 17, 20 | unsettled (feet, as strings) | 10 is the parameter `feet`, whose cases are 14, 17 and 20. |
| 11 | Cell(ends, 0) | The foe is at x=1 and the way is away by default, so along the negative x axis. |
| 12 | 7 | One die is expended in every case. |
| 15, 18, 21 | each = -min(2 × roll, feet // 5) | "up to ... 10 times the number rolled", capped by the feet named beforehand. The numbers turn on the masked inputs. (Assumes `ends` is the signed x; if unsigned, drop the minus here and put it in 11.) |
| 22, 26, 28 | unsettled (faces) | 22 is the parameter `roll`, whose cases are 26 and 28. |
| 23 | unsettled; presumably 'toward' | No assertion fixes it. 'away' is the default, and the foe at x=10 only matters for 'toward'. |
| 24 | unsettled (feet) | The test supplies it. |
| 25 | Cell(ends, 0) | Along the x axis, east if 'toward'. |
| 27, 29 | each = min(2 × roll, feet // 5, 9) if 'toward' | The line stops at the foe's square, x=10, so 9 is the farthest free space (see 33). If 'away': -min(2 × roll, feet // 5). |
| 30 | 3 | r=8 gives 80 ft, capped at the 30 ft default. Toward (4,3), the last free space before the foe is at x=3. This depends on the line ending at the creature, which 33-35 require. If it ran on past the foe, x would be 6. |
| 31 | 5 | The hero is adjacent to the foe, whether at (3,2) or (3,3). It would be 10 if the line ran past. |
| 32 | Cell(3, 0) | The farthest enemy is at x=10. r=2 gives 20 ft = 4 cells, but x=4 is occupied, so x=3. x=1 is passed over. |
| 33 | 'toward' | Determined by the assertions: no face is scripted, yet the throw happens, so no space on the line is free. 'away' has free space at x=-1. 'toward' an adjacent foe has none, but only if the line ends at that foe. |
| 34 | (Cell(0, 0), 8) | Ruling: no die is rolled or expended, and nobody moves. |
| 35 | False | Ruling: the Bonus Action is still spent. |
| 36, 40, 42 | unsettled (faces) | 36 is the parameter `roll`, whose cases are 40 and 42. |
| 37 | unsettled (selector) | Foes at 1 and -1 tie for nearest, so the test names one. It presumably picks Foe 1, e.g. 'first of enemies'. |
| 38 | Cell(ends, 0) | Along the x axis. |
| 39 | 7 | The die is expended even when nobody moves (APPROXIMATED SQUARE); at least one space on the line is free within 30 ft either way. |
| 41, 43 | away from Foe 1: 0 if roll = 1; -4 if roll = 2; -6 if roll >= 3 | x=-1 and x=-2 are occupied and passed over, so r=1 (10 ft) reaches no free space. Away from Foe -1 or -2 instead: 2, 4, 6. |
| 44 | Cell(-2, 0) | "a space you can see": the opaque square at x=-3 hides everything beyond it. **Caveat:** `has_line_of_sight` never lets an end square block, so the engine alone would call x=-3 itself visible and give Cell(-3, 0). By the rules, a wall is not an unoccupied space, and nobody can see into a Heavily Obscured one. |
| 45 | False | Blinded: no space can be seen. The later throw in the same turn needs the Bonus Action, so this one must be refused without spending it. |
| 46 | unsettled (any face 1-8) | The result is the same for every face. |
| 47 | Cell(-2, 0) | Blindsight 10 ft sees 2 cells, and even r=1 gives 10 ft. |
| 48 | unsettled (any face 1-8) | The test supplies this face. |
| 49 | Cell(-min(6, 2r), 0); Cell(-6, 0) for r >= 3 | Restrained sets Speed to 0, but teleporting uses no movement (XPHB Teleportation). |
| 50 | could (True, False, False) | One hand is free with a dagger. None is free with dagger and Shield, or with dagger and a grapple. r=3 is rolled only in the True case. |
| 51 | False | All 8 dice are spent: "you can't use a power if it requires you to use a die when ... all expended". |

## test_soulknife_psionic_power.py

| n | value | working |
|---|---|---|
| 1 | (number, Dice(1, sides)) | Pool size and die, from the Soulknife Energy Dice table. |
| 2, 3 | 4, 6 | Level 3: 4d6. |
| 4, 5 | 4, 6 | Level 4: 4d6. |
| 6, 7 | 6, 8 | Level 5: 6d8. |
| 8, 9 | 6, 8 | Level 8: 6d8. |
| 10, 11 | 8, 8 | Level 9: 8d8. |
| 12, 13 | 8, 10 | Level 11: 8d10. |
| 14, 15 | 8, 10 | Level 12: 8d10. |
| 16 | left | The parameter: 3 or 6. |
| 17 | 3 | Level 5 has 6; 6 - 4 = 2, and a Short Rest regains "one": 3. |
| 18 | 6 | A Long Rest regains "all of them". |
| 19 | False | All 6 are spent. |

## test_psi_bolstered_knack.py

At level 5, Stealth is Dex +3 and proficiency +3 = +6, with 6d8. The script order is the d20, then the Energy Die.

| n | value | working |
|---|---|---|
| 1 | True | Every scripted face must be rolled. |
| 2 | (True, 15) | 5 + 6 = 11 fails DC 15; + 4 = 15 succeeds. |
| 3 | 5 | The roll then succeeds, so the die is expended. |
| 4 | (False, 14) | 11 + 3 = 14, still short of 15. |
| 5 | 6 | "expended only if the roll then succeeds". |
| 6 | (True, 15) | 9 + 6 = 15. It did not fail, so no die. |
| 7 | 6 | Nothing is expended. |
| 8 | (False, 8) | Not proficient in Acrobatics: 5 + 3 = 8, and no die. |
| 9 | (False, 7) | 1 + 6 = 7; even an 8 gives 15 < 16, so by the ruling no die is rolled. |
| 10 | (True, 15) | DC 15: 7 + 8 = 15. |
| 11 | 5 | One die expended over the two checks. |
| 12 | (True, 17) | Level 11: +3 and +4 = +7, die d10. 1 + 7 + 9 = 17 against DC 17. |
| 13 | 7 | 8 - 1. |
| 14 | (False, 11) | 5 + 6 = 11, and no die is scripted. **Rests on `Doomed`, not read:** I infer it declares the check failed, so no face could make it succeed. If it also changes the total, 11 is wrong. |
| 15 | 4 | Initiative is a Dexterity check with no skill: 1 + 3 = 4. The second face is the tiebreak. |
| 16 | 6 | No skill or tool is used, so no die. |
| 17 | (False, 11) | All dice are spent: 5 + 6 = 11. |
| 18 | (False, 11) | An empty policy declines ("you can"): 11. |

## test_infiltration_expertise.py

Level 9 gives proficiency +4 and Dex +3. Speed is 30 and the weapon is a rapier (1d8, Finesse).

| n | value | working |
|---|---|---|
| 1 | (left, left) | Speed and movement left both follow the case. |
| 2 | False | Steady Aim is taken "As a Bonus Action". |
| 3 | 30 | Roving Aim: "Your Speed isn't reduced to 0 by using Steady Aim". |
| 4 | 0 | Steady Aim: "your Speed is 0 until the end of the current turn". |
| 5 | 8 | Advantage on 2 and 8 takes 8; 8 + 7 = 15 hits AC 15. Damage is 5 + 3 = 8. No Sneak Attack is attached. |
| 6 | True | The rogue has not moved and has a Bonus Action. |
| 7 | False | It retreated: "only if you haven't moved during this turn". Roving Aim does not waive that. |
| 8 | 0 | Restrained sets Speed to 0; Roving Aim only cancels Steady Aim's own reduction. |
| 9 | None | `BUFF_PROFILE` must exist for `.of(steady)` to be called on it. |
| 10 | Perturbation(advantage=True, speed=left, duration=Duration.until_end_of_current_turn()) | "Advantage on your next attack roll on the current turn"; Speed "until the end of the current turn". The rest stay at their defaults (targets "self"). The exact fields are the author's encoding, inferred from the vocabulary and the test's import of `Duration`. |
| 11 | None (30 not strictly excluded) | With Roving Aim, Steady Aim does not change Speed, so the key is unset. Turns on encoding: `speed` is documented as "the feet of Speed the creature is left with", so 30 would also read correctly. |
| 12 | 0 | Without Roving Aim, Speed is 0. |
