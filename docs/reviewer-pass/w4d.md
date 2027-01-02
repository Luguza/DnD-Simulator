# The derivers' workings — w4d

The table they belong to is in [`docs/decisions.md`](../decisions.md) § w4d. They were given the
quotes, the shared fixtures under `tests/` and the ruling on which roll Heroic Inspiration goes on.
"Input" and "parameter" are values the blinding hid that the golden puts in, and no rule fixes.

## Shared numbers of the next goldens
- The hero has STR 16 (+3), every other score 10, and a greatsword for 2d6+3. No mastery is known, so there is no Graze.
- Attack bonus is +6 at level 5 (PB +3), so AC 15 needs a natural 9. At level 10 it is +7 (PB +4), needing a natural 8.
- Athletics is +3 (no proficiency). The Wisdom save and Initiative are +0.
- XPHB rules used from outside the quotes: Proficiency Bonus by level, Attack Rolls (total >= AC hits; natural 20 hits and crits; natural 1 misses), Critical Hits (double the dice, not the flat), Saving Throws and Ability Checks (total >= DC), Death Saving Throws (10+ is a success), Initiative (Dexterity check).
- None of the values changes under an APPROXIMATED entry; both features declare none.

## Heroic inspiration

| EXPECTED_n | value | working |
|---|---|---|
| 1 | True | Every scripted face of the save is rolled |
| 2 | True | Every scripted face of the check is rolled |
| 3 | 12 | 8 (8+6=14) or natural 1 misses; reroll 9 gives 15, a hit; 4+5+3 |
| 4 | False | "You can expend it": spent on that reroll |
| 5 | Outcome.MISS | 8+6=14 < 15, nothing left to spend, no reroll face |
| 6 | Outcome.CRITICAL_MISS | 8 misses, rerolled to a natural 1, "must use the new roll". The engine's Outcome for a natural 1 is CRITICAL_MISS, not MISS (hooks/contexts.py:1404) |
| 7 | 12 (both cases) | 9+6=15 hits, 19 hits; 4+5+3. 19 is no crit: Improved Critical is not attached, and the script has only two damage dice |
| 8 | True | The attack did not miss, so it is not spent |
| 9 | 7 | Natural 20 hits AC 30 and crits: 4d6 = 1+1+1+1, +3. The damage gate is not in the policy |
| 10 | True | Not spent on a hit; damage gate not offered |
| 11 | 15 | 15+0 >= DC 15, a success, not spent |
| 12 | 16 | 14 fails, rerolled to 16, +0 |
| 13 | 14 | 14 fails, inspiration already spent |
| 14 | (1, 0) | Death save 9 fails (DC 10), rerolled to 10: one success. Turns on a death save counting as a "failed save"; the two-face script requires it |
| 15 | 15 | 12+3 = 15 >= DC 15, not spent |
| 16 | 16 | 11+3 = 14 fails, rerolled to 13, +3 |
| 17 | False | Spent on that check |
| 18 | `initiative` (the parameter) | Compared with the case's own value, rows 20-22 |
| 19 | True | The d20(s), then the final 1 as the tiebreak draw |
| 20 | 17 | 10 is "10 or less" (ruling), rerolled to 17, +0 |
| 21 | 11 | 11 is above 10, kept |
| 22 | 1 | Only the check gate is taken; Initiative has its own gate and no DC to fail, so the 1 stands |
| 23 | `dealt` (the parameter) | Rows 25, 27, 29 |
| 24 | `kept` (the parameter) | Rows 26, 28, 30 |
| 25 | **unsettled**: 12 if the lowest die is rerolled, 10 if the first below average | 9 hits; dice 3 and 1 are both below 3.5; next face is 6. Lowest: 3+6+3=12. First: 6+1+3=10. The quote says "any die", the ruling "a damage die below its average"; neither says which. 12 is the sensible choice |
| 26 | False | A die was below average, so it is spent |
| 27 | **unsettled**: 17 if the lowest die is rerolled, 15 if the first below average | Crit: 4d6 = 3,4,1,5; next face is 2. Lowest: 3+4+2+5+3=17. First: 2+4+1+5+3=15. Same open question as 25 |
| 28 | False | Spent |
| 29 | 12 | 4 and 5 are both above 3.5, no reroll; 4+5+3 |
| 30 | True | Not spent |
| 31 | 5 | 9 hits; 1+1+3; the policy has no damage entry |
| 32 | True | Not spent |
| 33 | {DamageType.FIRE: 11} | 2d6 = 2,6; the 2 is below 3.5, rerolled to 5; 5+6 (only one die qualifies, so this is settled) |
| 34 | False | Spent |
| 35 | Outcome.MISS | 8+6=14 < 15; only the save gate is in the policy |
| 36 | 4 | 1+3; no check entry, so no reroll |
| 37 | 20 | Save of 1 fails, rerolled to 20, +0; it was still held |
| 38 | 18 | 18+0; the failure is declared, so a new roll cannot change it. The quote would allow spending; the one-face script settles that it is not |
| 39 | 21 | 18+3; as above |
| 40 | True | Spent on neither declared failure |
| 41 | 2 | 1 fails, rerolled to 2, "must use the new roll" |
| 42 | 1 | A second Heroic Inspiration "is lost", so there was only one; no reroll |

## Heroic warrior

| EXPECTED_n | value | working |
|---|---|---|
| 1 | Outcome.MISS | 7+7=14 < 15; no turn has started, so there is no inspiration yet |
| 2 | 12 | Gained at the start of the turn; 7 misses, rerolled to 8, 15 hits; 4+5+3. Same in round 2 |
| 3 | Outcome.MISS | 14 < 15, spent; not regained within the turn |
| 4 | Outcome.MISS | 14 < 15; the foe's turn start gives the hero nothing ("your turn") |
| 5 | 14 | Held from round 1; 7 misses, rerolled to 8, hits; 5+6+3 |
| 6 | Outcome.MISS | Started turn 2 already having it, so there was only ever one |
| 7 | [True, True, True] | No cost is quoted: Action, Bonus Action and Reaction are all still in hand |
| 8 | frozenset({'heroic_inspiration.attack', 'heroic_inspiration.check', 'heroic_inspiration.damage', 'heroic_inspiration.initiative', 'heroic_inspiration.save'}) | The fixture takes the policy's action ids from provides(), so the effect's gates must be in it. It has no gate of its own: tests 1 and 2 gain inspiration with no entry for one |
| 9 | The same five ids, as a set | From the gates list in the quotes file. gates() is defined in an excluded file, so its container type (frozenset assumed) is unconfirmed |

## Clauses with no test seen

heroic_inspiration:
- "Reroll any die": healing dice, and dice added to a D20 Test, for Temporary Hit Points or for a reduction, are untested. These are declared under NEEDS_HOOK.
- "Unless you give it to a player character who lacks it": untested, declared under NEEDS_HOOK.
- "You (a player character)": no test that a non-player creature does not benefit.
- Reroll under Advantage or Disadvantage (only one of the two dice is rerolled): untested. This is an XPHB rule outside the quote.
- Ruling that it goes before Tactical Mind and Indomitable on one failure: not tested in these two files.

heroic_warrior:
- "During combat": no test that nothing is gained outside combat. Test 1 only shows none before the first turn.
- "You can give yourself": no test of declining; it is treated as automatic.
- Every heroic_warrior test uses only the attack gate. The other gates are covered in test_heroic_inspiration.

## Tactical master
Setup: the hero has STR 16 and DEX 16, so +6 to hit. The foe has STR 10, so +3 to hit and +0 damage. The two start 5 ft apart. `state` is (distance, foe Speed, sapped).

| EXPECTED_n | value | working |
|---|---|---|
| 1 | 12 | d20 9+3+3 = 15 hits AC 15; 2d6 (4+5) + 3 STR = 12, the same for all four cases |
| 2 | `after` (param) | the row's own tuple, EXPECTED_3 to 6 |
| 3 (push) | (15, 30, False) | Push: Medium foe moved 10 ft straight away, 5 to 15 ft; empty field; Speed untouched |
| 4 (sap) | (5, 30, True) | Sap: foe has Disadvantage on its next attack roll; no move, no Speed change |
| 5 (slow) | (5, 20, False) | Slow: hit and damage dealt, Speed 30-10 = 20 |
| 6 (None) | (5, 30, False) | "you can replace": not taken, so the property stays Graze (XPHB Mastery Properties), which does nothing on a hit |
| 7 | Outcome.MISS | Sap gives Disadvantage: lower of 19 and 2 is 2; 2+3 = 5 < 15 |
| 8 | 6 | Sap covers only the "next attack roll", now spent: one d20, 12+3 = 15 hits; 6 on the longsword die + 0 STR |
| 9 | `dealt` (param) | the row's own value, EXPECTED_11 or 12; 8+6 = 14 misses AC 15 |
| 10 | 30 | Slow needs a hit and damage; Graze never changes Speed |
| 11 (slow) | 0 | Graze was replaced "for that attack", and Slow does nothing on a miss |
| 12 (None) | 3 | XPHB Graze (outside the quote): a miss deals the ability modifier used, STR +3 |
| 13 | 8 | 9+6 = 15 hits; 5 on the longsword die + 3 STR |
| 14 | (15, 30, False) | Push replaces the longsword's own Sap: moved 10 ft and not sapped |
| 15 | (5, 30, True) | nothing replaced, so the longsword's own Sap (XPHB weapon table) applies |
| 16 | (5, 30, True) | Sap replaced by Sap: same result |
| 17 | 12 | 9+6 = 15 hits; 4+5+3; mastery does not affect damage |
| 18 | (5, 30, False) | the weapon is not mastered, so it is not one "whose mastery property you can use": no replacement, no Push |
| 19 | 4 | XPHB Unarmed Strike: proficient, 9+6 = 15 hits; 1 + 3 STR, no damage die |
| 20 | (5, 30, False) | an Unarmed Strike is no weapon with a mastery property, so there is nothing to replace |
| 21 | 4 | shortsword 8+6 = 14 misses; dagger 9+6 = 15 hits for d4 = 4; XPHB Light: no positive modifier on the extra attack |
| 22 | 30 | the shortsword missed, so no Slow; the dagger attack exists only by using Nick (XPHB Nick), so Nick cannot also be replaced for it. **Inference, see below** |
| 23 | 4 | as 21, but as the ordinary Bonus Action Light attack: d4 = 4, no modifier |
| 24 | 20 | this attack does not use Nick, so the dagger's property can be replaced: Slow on a hit with damage, 30-10 |

Points these values turn on:
- **EXPECTED_22:** the quote does not say whether an attack made through Nick can swap Nick away. If Nick is treated as used up in granting the attack, and the attack may still be swapped, the value is 20. I derive 30 because the attack uses the property it would be replacing. The test_8/test_9 pair also seems built to contrast the two cases, but that is a hint from the test, not a rule.
- **EXPECTED_4, 5, 12, 15, 16, 24:** Graze, Sap and Slow must apply without an APL entry, because `fight()` lists only Push (and Tactical Master). I could not read those modules to confirm it. If Graze were gated, EXPECTED_12 would be 0.

Clauses with no test:
- Push: "if it is Large or smaller" (no Huge target).
- Push: "up to 10 feet" (no shorter push or blocked square).
- Sap: expiry at "before the start of your next turn" when the foe makes no attack.
- Slow: expiry at "until the start of your next turn".
- Slow: the reduction "doesn't exceed 10 feet" on repeated hits.
- Slow: a hit that deals no damage.
- "for that attack": no second attack showing the weapon's own property is back.
- Mastery on a ranged weapon.

## Action surge
Setup: STR 16 greatsword, +6 to hit at level 5. `SURGE` is `ActionSurge.ID`.

| EXPECTED_n | value | working |
|---|---|---|
| 1 | SURGE | first entry, on the hero's own turn with one use: "you can take one additional action"; no faces rolled |
| 2 | "attack" | two actions at two attacks each (Extra Attack) = 4 takes; each 9+6 = 15 hits |
| 3 | 40 | each hit is 1+1+3 = 5; 60 - 4×5 |
| 4 | None | both actions and the only use are spent; no entry is legal |
| 5 | True | the quote names no Bonus Action cost, so it is still in hand |
| 6 | True | the turn's ordinary Action may still be Magic |
| 7 | False | the only Action left is the additional one: "except the Magic action" |
| 8 | True | the additional action may be an Attack |
| 9 | True | the additional action may be a Dash |
| 10 | 0 | one use below level 17, spent |
| 11 | 1 | "until you finish a Short or Long Rest": each rest returns the one use (both iterations) |
| 12 | "attack" | the loop spent the use again and a new turn is no rest, so Surge is illegal; 9+6 = 15 hits, faces 9, 1, 1 consumed |
| 13 | SURGE | level 17, first use |
| 14 | 1 | "Starting at level 17, you can use it twice": 2-1 |
| 15 | "attack" | "only once on a turn" bars the second use; PB +6: 6+3+6 = 15 hits, faces 6, 1, 1 consumed |
| 16 | SURGE | a new turn, one use left |
| 17 | 0 | 2-2 |
| 18 | True | the hero's own turn, one use in hand |
| 19 | [False] | "On your turn": illegal on the foe's turn. It is `[False]` because the `Feature.commands()` contract offers Commands "legal or not"; it would be `[]` if the feature withholds the Command off-turn |
| 20 | None | `BUFF_PROFILE is not None`: the test then calls `.of(...)` on it |
| 21 | **unsettled in form** | a `Perturbation` whose extra attacks equal `attacks` (EXPECTED_22 or 23) |
| 22 (extra=True) | 2 | the additional action taken as an Attack action is two attacks with Extra Attack |
| 23 (extra=False) | 1 | without Extra Attack the additional action is one attack |

EXPECTED_21 turns on `Perturbation`'s field names and on the duration it carries. `features/perturbation.py` is outside what the brief lets me read. The rules settle these points:
- The number of attacks is 2 or 1.
- The benefit falls on the owner.
- It lasts only for the current turn, so I would expect `Duration.until_end_of_current_turn()` if a duration is stated. The blinded file imports `Duration` and uses it nowhere else visible, which fits.

Clauses with no test:
- Level 17: both uses returned by a rest (only the one-use pool is rested).
- Level 17: refusal once both uses are spent.
- Level 17 with Two or Three Extra Attacks (the fixture attaches only Extra Attack).
- The unused additional action being lost at the end of the turn.
- The Magic bar when the additional action is the one spent first. Only the case where Magic takes the ordinary Action is tested.

## Shared numbers of the next goldens
- `hero_of` gives 10 in each unnamed score, 60 max HP, Speed 30, and no save or skill proficiencies.
- The Fighter table's Second Wind column is 2 at levels 1-3, 3 at 4-9, and 4 at 10-20.

## Second wind

| EXPECTED_n | value | working |
|---|---|---|
| 1 | `uses` (the row's parameter) | the pool starts full at the Second Wind column's value |
| 2 | 2 | level 1: "You can use this feature twice" |
| 3 | 2 | level 3, Second Wind column (fixture TABLES) |
| 4 | 3 | level 4, column |
| 5 | 3 | level 9, column |
| 6 | 4 | level 10, column |
| 7 | 4 | level 12, column |
| 8 | `"fighter.second_wind"` (= `POOL`) | `takes` returns the Command's ID, and the face 7 is the d10 |
| 9 | `hp` (the row's parameter) | 10 + 1d10 (7) + Fighter level |
| 10 | 18 | 10 + 7 + 1 |
| 11 | 22 | 10 + 7 + 5 |
| 12 | 29 | 10 + 7 + 12 |
| 13 | 2 | level 5 has 3 uses, one expended |
| 14 | False | "As a Bonus Action": the turn's only one is spent |
| 15 | True | the Action is untouched |
| 16 | None | no Bonus Action left, so no Command is offered |
| 17 | 60 | 55 + 10 + 5 = 70, capped at the 60 HP maximum (XPHB "Healing") |
| 18 | (28, 0) | 10 + 3 x (1 + 5) = 28; 3 of 3 uses expended |
| 19 | None | a fresh Bonus Action, but no uses left |
| 20 | 1 | "You regain one expended use when you finish a Short Rest": 0 + 1 |
| 21 | 3 | "regain all expended uses" on a Long Rest; the level 5 maximum is 3 |

Clauses with no test seen: none. The 1d10 is only confirmed by a face of 10 being accepted (test_4), which a larger die would also accept.

## Tactical mind

The hero is level 5 with Str 16 (+3), no Athletics proficiency and 3 uses. The DC is 15.

| EXPECTED_n | value | working |
|---|---|---|
| 1 | True | every scripted face is rolled, and no more |
| 2 | CheckResult(True, 15) | d20 5 + 3 = 8 fails; + d10 7 = 15, which meets DC 15 |
| 3 | (2, 10) | one use expended; "Rather than regaining Hit Points", so HP stays 10 |
| 4 | CheckResult(False, 14) | 5 + 3 + d10 6 = 14 < 15 |
| 5 | 3 | "If the check still fails, this use ... isn't expended" |
| 6 | CheckResult(True, 15) | 12 + 3 = 15 succeeds, so there is no failure to answer and no d10 |
| 7 | 3 | nothing expended |
| 8 | CheckResult(False, 8) | 5 + 3 = 8; all 3 uses already spent, so no d10 |
| 9 | CheckResult(False, 8) | "you can": the policy has no Tactical Mind entry, so 5 + 3 stands |
| 10 | 3 | declined, nothing expended |
| 11 | CheckResult(False, 8) | `Doomed` declares the failure, so a d10 cannot turn it. Only one face is scripted, so no d10 is rolled (a second roll would raise). Total 5 + 3 |
| 12 | 1 | Initiative d20 1 + Dex 0; the second face (1) is the engine's tiebreak draw. Initiative has no DC, so it is not a failed check |
| 13 | 3 | nothing expended on Initiative |
| 14 | (True, `total`) | `total` is the row's parameter; both rows reach DC 15 |
| 15 | `left` (the row's parameter) | see 17 and 19 |
| 16 | 15 | ruling: Heroic Inspiration goes first. 5 + 3 = 8 fails, reroll 12 + 3 = 15 |
| 17 | 3 | the reroll succeeded, so Tactical Mind is not needed |
| 18 | 15 | 8 fails; Heroic Inspiration reroll 4 + 3 = 7 fails; Tactical Mind d10 8 gives 15 |
| 19 | 2 | the check then succeeded, so the use is expended |

Clauses with no test seen:
- None from the quote.
- EXPECTED_11 has no companion assertion that the uses stay at 3 on a declared failure. The quote says they do, since the check still fails.

## Tactical shift

The hero is level 5 at cell 0 with 10 HP. The enemy is 25 ft away and Beside is adjacent at cell -1.

| EXPECTED_n | value | working |
|---|---|---|
| 1 | `"fighter.second_wind"` (= `SecondWind.ID`) | the Command taken; the face 7 is its d10 |
| 2 | 22 | 10 + 7 + level 5 |
| 3 | 10 | "up to half your Speed" = 15 ft, so 25 - 15; reach (5 ft) is not met earlier |
| 4 | 30 | the move is granted by the feature and does not use the turn's movement (XPHB Speed 30 untouched) |
| 5 | 0 | it leaves Beside's reach "without provoking Opportunity Attacks" |
| 6 | 22 | 10 + 7 + 5; the healing does not depend on the shift |
| 7 | 25 | "you can move": `hold`, or no parameter (PARAMS default `hold`), walks nowhere |
| 8 | 25 | `Planted` sets Speed 0 (XPHB Steady Aim, "your Speed is 0 until the end of the current turn"), so half of it is 0. I took this effect from the rule, since its file is excluded |

Clauses with no test seen:
- "when you activate your Second Wind with a Bonus Action": no test that a use spent through Tactical Mind, which is not a Bonus Action, grants no move.
- "half your Speed" with a changed, non-zero Speed is not tested, only 30 and 0.

## Indomitable

Wisdom is 10 (+0) with no save proficiency. The DC is 15.

| EXPECTED_n | value | working |
|---|---|---|
| 1 | True | every scripted face is rolled, and no more |
| 2 | (`total`, `outcome`) | the row's parameters |
| 3 | 15 | 14 fails; reroll 6 + level 9 |
| 4 | SaveOutcome.SUCCESS | 15 meets DC 15 |
| 5 | 14 | reroll 5 + 9 |
| 6 | SaveOutcome.FAILURE | 14 < 15 |
| 7 | 15 | reroll 3 + level 12 |
| 8 | SaveOutcome.SUCCESS | 15 meets DC 15 |
| 9 | 10 | reroll 1 + 9; "You must use the new roll", though the first was 14 |
| 10 | SaveOutcome.FAILURE | 10 < 15; a natural 1 has no effect of its own on a save |
| 11 | 1 | the first save (15) succeeds and spends nothing, then `uses` rerolls empty the pool, so natural 1 + 0 stands |
| 12 | 1 | a Short Rest restores nothing ("until you finish a Long Rest") |
| 13 | `uses` (1, 1, 2, 2, 3, 3 for levels 9, 12, 13, 16, 17, 20) | a Long Rest restores all; twice from level 13, three times from 17 |
| 14 | (11, 1, 0) | a death save is a saving throw, DC 10 (XPHB "Death Saving Throws"): 9 fails, reroll 2 + 9 = 11, giving 1 success and 0 failures |
| 15 | SaveOutcome.FAILURE | 18 would beat 15, but `Doomed` declares the failure |
| 16 | 1 | only one face is scripted, so no reroll happens (it would raise) and no use is spent. That it is withheld when hopeless comes from the script, not from the quote, which only says "can" |
| 17 | 1 | "you can": the policy has no Indomitable entry, so natural 1 + 0 stands |
| 18 | `total` (the row's parameter) | see 20 and 22 |
| 19 | `left` (the row's parameter) | see 21 and 23 |
| 20 | 15 | ruling: Heroic Inspiration goes first. 3 fails, reroll 15 + 0 = 15 |
| 21 | 1 | the reroll succeeded, so Indomitable is not used |
| 22 | 15 | 3 fails, Heroic Inspiration reroll 4 fails, Indomitable reroll 6 + 9 = 15 |
| 23 | 0 | its one use at level 9 is spent |

Clauses with no test seen: none. Two smaller gaps:
- In test_1 and test_2 the use being spent is never asserted right after the reroll. It is only inferred from EXPECTED_11.
- In test_1 no assertion covers a failed reroll still spending the use, though test_2 implies it: at levels 9, 12 and 13 the reroll of 1 + level totals below 15.

## Fighter extra attack
Setup: level 5, PB +3, Str 16 (+3), so +6 to hit for 2d6+3. Foe has AC 15 and 60 HP. No mastery feature is attached, so Graze does nothing on a miss.

| EXPECTED_n | value | working |
|---|---|---|
| 1 | False | The first attack spends the turn's one Action (XPHB Attack action). Later attacks come out of that same action. |
| 2 | the `left` parameter | 60 − 5 × attacks. Each attack is d20 9+6 = 15 against AC 15, a hit, for 1+1+3 = 5. |
| 3 | False | The action's 1, 2 or 3 attacks are all made and no Action is left. |
| 4 | 55 | No feature, "once": 60 − 5. |
| 5 | 50 | Extra Attack, "twice instead of once": 60 − 10. |
| 6 | 45 | Two Extra Attacks, "three times instead of once": 60 − 15. |
| 7 | 45 | Both features: three attacks, since each says "instead of once" and they do not add. 60 − 15. |
| 8 | 45 | Same with the attachment order reversed. |
| 9 | 37 | 8+6 = 14 misses. 9+6 = 15 hits for 4+5+3 = 12. A natural 20 crits for 2+2+2+2+3 = 11 (dice doubled, modifier not). 60 − 23. |
| 10 | False | All three attacks are made. The miss used one, and no Action is left. |
| 11 | None | The feature is a buff to its owner, so it must declare a profile (`base.py`: `None` means no buff, or one that does not fit the vocabulary). |
| 12 | unsettled | See below. |

EXPECTED_12 turns on the field names and units of `Perturbation`, in `features/perturbation.py`, which the brief excludes. By the quote, the content should be +1 attack per Attack action for ExtraAttack and +2 for TwoExtraAttacks, with nothing else changed. **Check:** one expression serves both parametrized features. If it is a constant rather than something that depends on `feature`, it cannot be right for both on the "instead of once" baseline. It could only fit if TwoExtraAttacks is counted as a step above Extra Attack.

## Improved critical
Setup: level 5, Str 18 (+4), PB +3, so +7 to hit for 2d6+4 with a greatsword.

| EXPECTED_n | value | working |
|---|---|---|
| 1 | (Outcome.CRITICAL_HIT, 14) | A natural 19 or 20 hits AC 15 and crits by the quote. Dice double (XPHB Critical Hits): 1+2+3+4 = 10, +4. |
| 2 | (Outcome.HIT, 7) | An 18 with the feature, or a 19 without it, hits but does not crit: 1+2+4. |
| 3 | the `dealt` parameter | See EXPECTED_4 and EXPECTED_5. |
| 4 | 0 | AC 27: 19+7 = 26 misses. The quote widens the crit range, and only a natural 20 hits automatically (XPHB Attack Rolls). No damage dice are rolled. |
| 5 | 14 | A natural 20 always hits and crits: 1+2+3+4+4. |
| 6 | (Outcome.CRITICAL_HIT, 5) | The quote covers Unarmed Strikes, so a 19 crits. Damage is 1 + Str 4 (XPHB Unarmed Strike), with no dice to double. |
| 7 | None | The feature is a buff to its owner, so a profile must exist. |
| 8 | unsettled | See below. |

EXPECTED_8 turns on the same excluded `Perturbation` vocabulary. By the quote, the content should be a crit threshold of 19 instead of 20: one more crit face, or +5 percentage points of crit chance on a d20.

## Remarkable athlete
Setup: level 5, Str 16 (+3), Dex 10 (+0), Speed 30, no skill proficiencies. Greatsword is 2d6+3 at +6. Hero is at cell 0 and foe at cell 1, so 5 ft apart. Foe has AC 15.

| EXPECTED_n | value | working |
|---|---|---|
| 1 | 14 | Advantage on Initiative: the higher of 5 and 14, + Dex 0. The third face (1) is the engine's tiebreak draw. |
| 2 | True | Two d20s and the tiebreak use all three faces. |
| 3 | the `total` parameter | See EXPECTED_5 to EXPECTED_8. |
| 4 | True | Two d20s for Strength (Athletics), one for each of the others. |
| 5 | 17 | Strength (Athletics) has Advantage: the higher of 5 and 14, + Str 3, no proficiency. |
| 6 | 5 | Dexterity (Athletics) is not a Strength check, so no Advantage: 5+0. |
| 7 | 8 | Strength (Intimidation) is not Athletics, so no Advantage: 5+3. |
| 8 | 5 | Dexterity (Acrobatics), no Advantage: 5+0. |
| 9 | 13 | Natural 20 crit: 1+2+3+4 = 10, + Str 3. |
| 10 | 20 | After the crit the hero walks half of Speed 30 = 15 ft directly away, short of the 60 ft it was told to keep: 5+15. |
| 11 | 0 | "Without provoking Opportunity Attacks": the foe is never offered one. |
| 12 | 30 | The granted walk is separate from the turn's movement, so all 30 ft remain. |
| 13 | 20 | The quote does not limit the walk to your own turn, so a crit on an Opportunity Attack also grants 15 ft: 5+15. |
| 14 | 5 | A 19 is a normal hit here (no Improved Critical attached), and 2+6 = 8 misses. No crit, so no walk. |
| 15 | 5 | `hold` declines the "can move", and an omitted `walk` defaults to `hold` (PARAMS). |
| 16 | 5 | `Planted` is in an excluded file. I read it from its name and module as Steady Aim's "your Speed is 0 until the end of the current turn" (XPHB Rogue). Half of 0 is 0, and the engine gives a granted walk no feet at Speed 0. This turns on `Planted` setting Speed to 0. |

## Clauses with no test in these files
**Extra Attack and Two Extra Attacks**
- "Whenever you take the Attack action": no test takes a second Attack action in one turn (for example with Action Surge), or attacks again on a later turn.
- "On your turn": the off-turn case is declared under APPROXIMATED and is not tested.

**Improved Critical**
- The APPROXIMATED entry (a spell's attack roll without a weapon also crits on a 19) is not tested.
- "Attack rolls with weapons": only a melee greatsword is tested, no ranged weapon.

**Remarkable Athlete**
- "Up to half your Speed": only Speed 30 and (presumably) Speed 0 are tested, not another changed Speed.
- "Score a Critical Hit": no test has a crit on a 19 (with Improved Critical) trigger the walk. Every trigger is a natural 20.
- "Without provoking": the count of Opportunity Attack offers is checked only on the hero's own turn, not in test_4. No test shows that `Watch` does count an ordinary move, so the 0 has no positive control here.

## Shared numbers of the next goldens
- **Hero:** level 5 has six d8 (Psi Warrior Energy Dice table). Int 16 gives +3, so a reduction is die + 3.
- **Foe:** +3 Str and +3 proficiency, so d20 9 totals 15 and hits AC 15. Greatsword 2d6+3 on faces 5, 4 is 12 Slashing. It has no mastery, so no Graze.
- **Dice:** the energy die comes from the world's scripted rng, not the strike script.

## Protective field

| EXPECTED_n | value | working |
|---|---|---|
| 1 | `dealt` (7 for die 2, 1 for die 8) | 12 - (die + 3); "you or another creature", so the same for `own` True and False |
| 2 | `60 - dealt` (53 / 59) | 60 hp less what got through |
| 3 | 5 | "expend one Psionic Energy Die": 6 - 1 |
| 4 | False | "take a Reaction": spent |
| 5 | 7 | 12 - (2+3) |
| 6 | 1 | 12 - (8+3) |
| 7 | 0 | 1+1+3 = 5, less 8+3 = 11; damage floors at 0 |
| 8 | 60 | nothing lost and no healing from the excess |
| 9 | 14 | natural 20 doubles weapon dice only (XPHB Critical Hits): 6+6+5+5+3 = 25, less 11 |
| 10 | 11 | Int 6 is -2; 1-2 = -1, raised to "minimum reduction of 1"; 12-1 |
| 11 | 3 | XPHB order, adjustments before Resistance: 12-5 = 7, halved rounding down = 3 |
| 12 | 15 | "takes damage", not only from attacks: 20 - (2+3) |
| 13 | 13 | the hero itself, in a fresh fight with die 4: 20 - (4+3) |
| 14 | 12 | the Reaction already went on the ally's hit (die 2), so unreduced |
| 15 | 5 | Reaction back at the start of its turn (XPHB Reaction); die 4: 12 - 7 |
| 16 | 4 | two dice expended: 6 - 2 |
| 17 | 12 | no dice left / policy declines / no Psionic Power pool: no reduction in any case, for hero or ally |
| 18 | True | power not used, so the Reaction is unspent |
| 19 | `dealt` | the parametrized value (21 / 22) |
| 20 | `(dealt == 12)`, i.e. False at cell 6 and True at cell 7; equivalently `not rolls` or `cell == 7` | Reaction spent only within 30 ft; my expression may be spelled differently from the author's |
| 21 | 7 | cell 6 is 30 ft, "within 30 feet": 12 - (2+3) |
| 22 | 12 | cell 7 is 35 ft, out of range |
| 23 | 12 | the ally is Invisible, so not a "creature you can see"; the attack has Disadvantage (9, 9 still hits); 5+4+3 |
| 24 | True | not usable, so the Reaction is unspent |
| 25 | 12 | `own='0'`: the policy does not shield itself (param meaning read from its name) |
| 26 | 7 | the Reaction is still in hand and the ally is covered by default: 12 - (2+3) |
| 27 | 12 | `creatures='enemies'`: the ally is not selected |
| 28 | 15 | the foe is "another creature you can see" within 30 ft: 20 - (2+3) |
| 29 | 12 | `least='13'` read as "the least damage worth answering": 12 < 13, no reaction. **The quote does not define `least`**; I inferred it from the name and default 1 |
| 30 | 8 | 5+5+3 = 13 meets `least` 13; 13 - (2+3). Same caveat |
| 31 | 0 | Immunity to Slashing: no damage |
| 32 | True | an immune creature "takes" no damage, so there is no trigger |
| 33 | 6 | no die expended |
| 34 | None | the assertion is that a profile is declared |
| 35 | `Perturbation(damage_taken=Reduced(Amount(Dice(1, 8), 3)), ...)` | level 5 d8, Int +3, all damage types, no duration (instantaneous). **Unsettled: `targets`.** The quote covers self and others, but `Perturbation` takes one root (default `"self"`, else `"allies"`), and engine `allies` excludes the owner. Also unsettled: whether `max_targets=1` is stated. The minimum of 1 is not expressible but is moot here (least roll is 1+3) |

## Guarded mind

Level 10 has eight d8.

| EXPECTED_n | value | working |
|---|---|---|
| 1 | `taken` | the parametrized value (2 / 3) |
| 2 | 6 | "Resistance to Psychic damage": 13 halved, rounding down (XPHB Resistance, Round Down) |
| 3 | 13 | Force is not Psychic |
| 4 | `{Condition.POISONED}` (a frozenset) | "end every effect on yourself giving you those conditions": Charmed and both Frightened end, Poisoned stays |
| 5 | 7 | "expend a Psionic Energy Die": one die for all three effects, 8 - 1 |
| 6 | True | "if you start **your** turn": the foe's turn does not trigger it |
| 7 | 8 | nothing expended |
| 8 | True | Poisoned is neither named condition |
| 9 | 8 | no trigger, nothing expended |
| 10 | True | all dice expended / policy declines / no Psionic Power pool: the Frightened effect stays |
| 11 | None | the assertion is that a profile is declared |
| 12 | `Perturbation(damage_taken=Resistance(frozenset({DamageType.PSYCHIC})))` | Resistance to Psychic only, on itself (`targets` default `"self"`). The quote gives no duration, so `duration=None`. The condition-ending clause has no key in the vocabulary |

No APPROXIMATED entry applies to either feature, so no value was derived under one.

## Clauses with no test seen

**protective_field**
- Die size and number by Fighter level: only level 5 (d8, six dice) is exercised, never d6, d10 or d12.
- "creature you can see": tested only through an Invisible target, not a Blinded hero or blocked line of sight.
- "take a Reaction": no case of an Incapacitated hero who cannot take one.

**guarded_mind**
- Charmed is never shown ending alone on the hero's own turn. Test 2 only ends it together with Frightened, and tests 3 and 5 are negative cases.
- "no action required": no assertion that the Action, Bonus Action and Reaction are still in hand afterwards.
- The Resistance is not shown to hold when all dice are expended or Psionic Power is absent.

## Shared numbers of the next goldens
- Attack: Strength 16 (+3), proficiency +3 at levels 5 and 7, so +6 to hit against AC 15.
- Longsword 1d8+3: a face of 9 totals 15 and hits, and a 5 deals 8 Slashing.
- Dice: the fixture's Psi Warrior table gives six d8 at both levels 5 and 7.
- Psionic Strike is d8 + 3 (INT 16) Force. It is its own damage instance, dealt after the hit, so I read `strike().damage_dealt` as the weapon's damage alone.

## Psionic strike

| EXPECTED_n | value | working |
|---|---|---|
| 1 | 8 | Weapon only: 5+3. The Force comes "immediately after you hit ... and deal damage", as a separate instance. |
| 2 | 45 | 60 - 8 - (scripted 4 + INT 3 = 7). |
| 3 | 5 | "expend one Psionic Energy Die": 6 - 1. |
| 4 | (52, 5) | XPHB Immunity: the 7 Force becomes 0. The weapon's 8 lands and the die is still spent. |
| 5 | 14 | XPHB Critical Hits: natural 20, weapon dice 5+6, +3. |
| 6 | 39 | 60 - 14 - 7. The strike is not part of the attack's damage roll, so it is not doubled; only one Force face (4) is scripted. |
| 7 | (37, 5) | "Once on each of your turns": 60 - 8 - 7 - 8, with one die spent over two hits. |
| 8 | (18, 4) | New turn: 37 - 8 - (8+3). |
| 9 | Outcome.MISS | 8+6 = 14, below AC 15. |
| 10 | (60, 6) | No hit, so no damage and no die spent. |
| 11 | 48 | The miss did not use up the once per turn: 60 - 8 - (1+3). |
| 12 | (57, 6) | 14 misses and the Graze source deals flat 3. It is damage without a "hit", so no strike. |
| 13 | (52, 6) | An opportunity attack on the foe's turn is not "on each of your turns"; weapon 8 only. |
| 14 | (60, 6) | Immune to Slashing: the hit deals 0, so "deal damage to it" is not met. |
| 15 | (56, 6) | XPHB Unarmed Strike: 1 + STR 3 = 4. It is not "with a weapon", so no strike. |
| 16 | 4 (both rows) | Hand crossbow uses DEX 10 (+0): 12+3 = 15 hits. d6 face 4, +0. |
| 17 | the row's `hp` parameter (51, then 56) | See 18 and 19. |
| 18 | 51 | Cell 6 is 30 ft, "within 30 feet": 60 - 4 - (2+3). Normal range, so one d20. |
| 19 | 56 | Cell 7 is 35 ft: long-range Disadvantage (12, 12) still hits for 4. Beyond 30 ft, so no strike. |
| 20 | True | hp 8 - weapon 8 = 0. A non-player creature dies at 0 (engine/dying.py). |
| 21 | 6, not settled by the quote | Turns on whether a die may be spent on a target the hit has already killed. The empty Force script means no die is rolled, which supports 6. An implementation that spends the die and then skips the dead target would give 5. |
| 22 | 52 (all three cases) | Weapon 8 only: all six dice expended ("can't use a power"), "you can" declined, or no Psionic Power and so no dice. |
| 23 | (52, 5) | INT 6 is -2: 1-2 = -1. XPHB Damage Rolls: damage is never below 0. The die is spent. |

**Clauses with no test in this file**
- The Energy Dice table at other levels: d6 and four dice at level 3, d10 and up later. Only level 5 is used here.
- A melee weapon thrown at a target within 30 feet (every ranged case is a crossbow).
- "deal damage to it" when temporary hit points absorb the weapon's damage.
- The table fixes the die at d8, but scripted faces of 4, 8, 1 and 2 only partly pin it: 8 rules out a d6, nothing rules out a larger die.

## Telekinetic thrust

Save DC = 8 + INT 3 + PB 3 = 14. The foe has STR 10 (+0). World rolls are scripted as Force die, then save.

| EXPECTED_n | value | working |
|---|---|---|
| 1 | (45, falls, 5) | 60 - 8 - (4+3); one die spent. `falls` is the row's parameter. |
| 2 | True | 13+0 is below 14: failed save, default `thrust` is prone. |
| 3 | False | 14+0 equals the DC. XPHB Saving Throws: a success. |
| 4 | False | STR 16 (+3): 11+3 = 14, a success. |
| 5 | Cell(ends, 0) | Row parameter; every row's save is 13, a failure. |
| 6 | False | "Prone condition **or** transport": moved, so not Prone. |
| 7 | 3 | 10 ft directly away from the hero at cell 0: 1 to 3. APPROXIMATED (straight away). |
| 8 | 2 | 5 ft away: 1 to 2. APPROXIMATED (straight away). |
| 9 | 3 | `feet` 20 is capped by "up to 10 feet": 1 to 3. APPROXIMATED (straight away). |
| 10 | 2 | 10 ft toward: 4 to 2, with nobody in the way. APPROXIMATED (straight toward). The dagger is thrown 20 ft, within normal range, and 9+6 hits. |
| 11 | Cell(1, 0) | Save 14 succeeds, so no transport. |
| 12 | (52, False, 5) | Immune to Force: the Psionic Strike deals no damage, so no save (none is scripted). The die is spent. |
| 13 | (56, False) | Reduces 4 per instance: weapon 8-4 = 4, Force (1+3)-4 = 0. No Strike damage, so no save. |
| 14 | (60, 5, True) | XPHB Temporary Hit Points: 20 - 8 - 7 = 5. Damage absorbed that way is still dealt; save 13 fails. |
| 15 | False | First hit: Force 4, save 14 succeeds. Second hit the same turn: no Psionic Strike, so no Thrust. |
| 16 | True | New turn: Force 4, save 13 fails. |
| 17 | False | All six dice spent: no Psionic Strike, so no Thrust. |
| 18 | (45, False) | "you can": Thrust declined, while the Strike still deals 7. |
| 19 | True | 13 - 8 = 5, then Force 7 kills. No save is scripted, and a dead target rolls none. |
| 20 | None | The assertion is `is not None`: the feature declares a debuff profile. |
| 21 | literal unsettled; contents derived | See below. |

**EXPECTED_21:** the quote requires the profile to say:
- a Strength save against DC 14 at level 7 with INT 16
- the target Prone on a failure
- no repeated save

What stays open is the `Perturbation(...)`/`Save(...)` constructor fields, how Prone's length is expressed (the file imports `Duration`), and any reach or uptime field. Those are defined in `src/dndsim/features/perturbation.py`, which the brief puts off limits, so I did not open it. Compare the key against the three facts above.

**Clauses with no test in this file**
- DC scaling: only INT 16 with PB +3 is used, so a hard-coded 14 would pass.
- The APPROXIMATED clause "stops short of a creature in the way", for either direction.
- `toward` when the target is already adjacent, or would reach the owner's square.
- Diagonal transport: every case is on one row.

I read only files the brief permits.

## Shared numbers of the next goldens
- `take()` resets the turn's economy before every command, so each command has a fresh Action, Bonus Action, Reaction and movement.
- No attack or energy die is rolled in any of the three files.
- Speed is 30 ft (stat block default).
- Dice table: level 5 and level 7 both have six d8.

## Telekinetic movement
The hero is level 5 at (0,0).

| EXPECTED_n | value | working |
|---|---|---|
| 1 | True | Magic action; ally is 10 ft away, visible and willing; first use. |
| 2 | Cell(8, 0) | APPROXIMATED (SQUARE): straight away from the foe at x=1. 30 ft is 6 squares, so 2+6=8. |
| 3 | True | XPHB Opportunity Attacks: being moved without using your own movement, action or reaction provokes none, so the foe keeps its Reaction. |
| 4 | False | "As a Magic action" spends the Action. |
| 5 | True | No Bonus Action is spent. |
| 6 | True | The ally spends nothing to be transported. |
| 7 | 6 | The first use costs no die; six dice at level 5. |
| 8 | "toward" (input) | PARAMS default is `way`='away'; the APPROXIMATED text gives "straight toward it" as the other option. The spelling is inferred. |
| 9 | 2 | APPROXIMATED, given toward: from (-3,1) to the foe at (3,0) it goes (-2,1), (-1,1), (0,1), (1,1), (2,0), then stops short of the foe. That is 25 of the 30 ft. If 8 were "away", it would be -9. |
| 10 | Cell(ends, 0) | Expression over the parameter; the ally stays on row 0. |
| 11 | 8 | "Up to 30 feet" caps 45 at 30, so 2+6. This assumes an over-long request is capped. If it were refused instead, the ally would stay at 2; the quote does not say which. |
| 12 | 5 | 15 ft is 3 squares, so 2+3. |
| 13 | True | Restrained sets Speed to 0 and bars nothing about being moved by another creature. |
| 14 | Cell(8, 0) | Transport does not use the ally's Speed; same path as 2. |
| 15 | "allies.down" (input) | Must select an ally at 0 HP. The APL schema has the group `allies.down`, while bare `allies` means `allies.alive`. A picker over that group would also work. |
| 16 | Cell(8, 0) | A player character at 0 HP is not dead. Same path as 2, treating a downed ally as willing (the quote does not rule on this). |
| 17 | (Cell(8, 0), Cell(-1, 0)) | "One willing creature": only the first ally in seating order moves. |
| 18 | (Cell(2, 0), Cell(1, 0)) | An enemy is not a "willing creature", so nothing moves. |
| 19 | could | Expression over the parameter. |
| 20 | True | Cell 6 is 30 ft, which is within 30. |
| 21 | False | Cell 7 is 35 ft. |
| 22 | False | "One target you can see": Invisible, and the hero has no special sense. |
| 23 | Cell(4, 0) | APPROXIMATED: goes 3, 4, then stops short of the creature at 5. |
| 24 | False | The use is unspent, so there is nothing to restore. |
| 25 | "5" (input) | Exact literal unsettled. It must be 5 to 20 ft so the ally at x=2 stays within 30 ft (x≤6) and 26 tests the spent use, not range. |
| 26 | False | "You can't do so again until you finish a Short or Long Rest". |
| 27 | True | Expends a Psionic Energy Die to restore the use. |
| 28 | True | "No action required". |
| 29 | 5 | 6-1. |
| 30 | False | The use has already been restored. |
| 31 | "5" (input) | Exact literal unsettled. Any distance of 5 ft or more satisfies the assert. |
| 32 | False | The use is spent, but 5-5=0 dice remain: no die, no restore. |
| 33 | "5" (input) | Exact literal unsettled. 5 to 20 ft, so the ally is still within 30 ft for 36. |
| 34 | False | The use is spent. |
| 35 | False | `powered=False`: no Psionic Energy Dice pool. |
| 36 | True | A Short Rest or a Long Rest each restores the use. |

**Clauses with no test**
- Loose objects, Large or smaller, and a Tiny object to or from the hand (declared NEEDS_HOOK: OBJECT).
- "To an unoccupied space you can see": occupied is tested, but the destination's visibility is not.
- "Other than you": no test names the hero as target.

## Psi powered leap
The hero is level 7 with Speed 30.

| EXPECTED_n | value | working |
|---|---|---|
| 1 | True | Bonus Action, first use. |
| 2 | (60, 30) | Fly Speed is 2×30; Speed is unchanged. |
| 3 | 60 | XPHB "Using different speeds": the most movement is the greater speed, 60, with none spent. |
| 4 | False | "As a Bonus Action". |
| 5 | True | The Action is not spent. |
| 6 | 6 | The first use costs no die; six dice at level 7. |
| 7 | (0, 30) | "Until the end of the current turn": the Fly Speed is gone and pace is back to 30. |
| 8 | True | As 1. |
| 9 | 40 | 60-20 already moved. |
| 10 | True | A changed Speed does not bar the Bonus Action. |
| 11 | (feet, feet) | Expression over the parameter; Fly Speed and movement left are equal. |
| 12 | 80 | Speed is already 40 when it leaps, so 2×40. Not 70 (2×30+10) or 90 (2×40+10). |
| 13 | 40 | Speed is already 20, so 2×20. Not 50 or 30. |
| 14 | (0, 0) | XPHB Grappled: Speed is 0 and can't increase; 2×0=0. The result is the same whether the leap is refused or taken. |
| 15 | False | The use is unspent, so there is nothing to restore. |
| 16 | True | First use. |
| 17 | False | "You can't do so again", despite a fresh Bonus Action. |
| 18 | True | Expends a die. |
| 19 | True | "No action required". |
| 20 | 5 | 6-1. |
| 21 | False | The use has already been restored. |
| 22 | True | Restored use, fresh Bonus Action. |
| 23 | False | The use is spent, and 5-5=0 dice remain. |
| 24 | True | First use needs no die. |
| 25 | False | The use is spent. |
| 26 | False | No Psionic Energy Dice pool. |
| 27 | True | A Short Rest or a Long Rest each restores the use. |

**Clauses with no test**
- Actually flying a route. The APPROXIMATED behaviour (along the ground, over nobody, in everybody's reach) is not exercised.

## Psionic power
The Psi Warrior Energy Dice table is not in the quote. I took its values from `TABLES` in `tests/interaction_fixtures.py`, and they match XPHB 98 as I know it.

| EXPECTED_n | value | working |
|---|---|---|
| 1 | number | Expression over the parameter: a full pool is the table's Number. |
| 2 | Dice(1, sides) | Expression over the parameter: the table's Die Size. |
| 3, 4 | 4, 6 | Level 3: four d6. |
| 5, 6 | 4, 6 | Level 4: four d6. |
| 7, 8 | 6, 8 | Level 5: six d8. |
| 9, 10 | 6, 8 | Level 8: six d8. |
| 11, 12 | 8, 8 | Level 9: eight d8. |
| 13, 14 | 8, 8 | Level 10: eight d8. |
| 15, 16 | 8, 10 | Level 11: eight d10. |
| 17 | 1 | Level 5: 6-5. |
| 18 | 2 | "You regain one … when you finish a Short Rest": 1+1. |
| 19 | 6 | "You regain all of them when you finish a Long Rest". |

**Clauses with no test**
- "You can't use a power … when all your Psionic Energy Dice are expended": not in this file, but Telekinetic Movement 32 and Leap 23 cover it for the restores.
- "Use only the dice from this subclass": no second pool of dice is ever present.
- Table rows above level 11 (d10 ×10 from 13, d12 ×12 from 17).
- A Short Rest at a full pool does not exceed the maximum.

## Most worth checking against the key
- **Telekinetic Movement 11:** depends on capping a 45 ft request.
- **Telekinetic Movement 16:** depends on treating a downed ally as willing.
- **Telekinetic Movement 8, 15, 25, 31 and 33:** test inputs, so compare them with the constraint, not the literal.
