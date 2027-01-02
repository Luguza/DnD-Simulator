# The derivers' workings — w4f

The table they belong to is in [`docs/decisions.md`](../decisions.md) § w4f. Three derivers, given the quotes, the
declared gaps and parameters, and the shared fixtures under `tests/`. "Unsettled" on a hidden script or on the
spelling of a profile is a value no rule fixes. One case has changed since: Heightened Focus takes an
Unconscious ally along.

## test_monk_martial_arts
Hero has all four benefits.

- **E1 = 8.** Dexterous Attacks: 9+6 = 15, hits AC 15. Martial Arts Die at level 5 is a d8, face 5, +3 Dex = 8. All four kits keep the benefits: bare hands, Shortsword (Martial Melee, Light), Quarterstaff (Simple Melee), Shortsword + Dagger.
- **E2 = a script list [d20, d8 face f]** with d20 from 9 to 19, or [20, f, g] for a crit. It is pinned only jointly with E3.
- **E3 = 60 - 8 - (f + 3) = 49 - f** for a normal hit (e.g. [9, 5] gives 44). With a crit it is 49 - f - g. The first strike's 8 is already off foe.hp, because `strike` lands real damage.
- **E4 = Outcome.MISS.** Benefits are off, so the strike uses Str: 11+3 = 14 < 15. Why each kit loses them:
  - Longsword: Martial, not Light.
  - Longbow: not Melee.
  - Off-hand Longsword: not wielding "only Monk weapons".
  - Shield.
  - Leather Armor.
  - `Armour.natural(13)`: by the declared APPROXIMATED entry (natural armour with AC above 10 counts as worn). By the rule alone this kit would keep the benefits and hit for a d8 + 3.
- **E5 = 1.** 12+3 = 15 hits; the damage is 1 + 0, with no die.
- **E6 = False.** The Bonus Unarmed Strike is one of the benefits that are off. The natural armour kit is again under the APPROXIMATED entry.
- **E7 = 8.** Unarmored Defense is not worn armor, so the benefits stay on: 9+6 = 15 hits, 5+3 = 8.
- **E8 = True.** Dagger, Handaxe, Quarterstaff and Greatclub are Simple Melee (the quote puts no Two-Handed limit on them). Shortsword is Martial Melee with Light.
- **E9 = False.**
  - Longsword: Martial without Light.
  - Longbow: Martial Ranged.
  - Dart: Simple Ranged, not Melee.
  - Unarmed Strike: named beside Monk weapons ("Unarmed Strike and Monk weapons"), not one of them.

## test_monk_bonus_unarmed_strike
Hero has only this feature, so no Dexterous Attacks and no Martial Arts Die. Strength and the flat 1 apply.

- **E1 = [d20]**, one face from 12 to 20, no damage die. A 20 also deals 1, since flat damage is not doubled. It is pinned by E2.
- **E2 = 59.** 60 - (1 + 0).
- **E3 = True.** It is a Bonus Action, so the Action is unspent.
- **E4 = False.** The one Bonus Action is spent.
- **E5 = False.** No Bonus Action is left.
- **E6 = 'shove_prone'.** It is the option that gives Prone, which the test asserts.
- **E7 = the `falls` parameter** (values E9, E10). XPHB "Unarmed Strike", Shove: DC 8 + Str + PB = 8+0+3 = 11.
- **E8 = 60.** A Shove deals no damage.
- **E9 (d20 10) = True.** 10+0 < 11, the save fails.
- **E10 (d20 11) = False.** 11 meets the DC.
- **E11 = Cell(2, 0).** Save 10 < 11 fails; pushed 5 ft straight away from (0,0), from (1,0).
- **E12 = True.** Save 10 < 11 fails; a hand is free, and the size is fine.
- **E13 = [d20]**, one face from 12 to 20. It is pinned by E15: a hit by Str, with no die.
- **E14 = one of 'grapple', 'shove_prone', 'shove_push'.** The quote does not settle which. XPHB: Grapple and Shove work only on a target no more than one size larger than you. Huge is two above Medium, so the Param's "damage where that cannot be done" applies. Any of the three gives the same result.
- **E15 = 59.** 60 - 1, by that fallback.
- **E16 = False.** The foe at Cell(2,0) is 10 ft away, outside the 5 ft reach. `take` holds position.
- **E17 = [d20]**, one face from 12 to 20. It is pinned by E19.
- **E18 = a selector that picks Far**, e.g. 'enemies.lowest_hp' (Far has 10 HP, Foe 60) or 'enemies.farthest'. The exact text is not settled. The Param summary says "the first of these it can be, or else any enemy". Far is at 30 ft, so the strike falls back to Foe.
- **E19 = (59, 10).** Foe takes 1, Far is untouched.
- **E20 = UNSETTLED (form).**
  - Content: a buff on the owner of exactly ONE additional attack per turn, an Unarmed Strike, paid with a Bonus Action. No attack-roll bonus, no added damage dice, no save.
  - It turns on which Perturbation field counts extra attacks, and on whether the cost or weapon is recorded.

## test_monk_martial_arts_die
Hero has only the die, so the ability is Str unless the weapon has Finesse.

- **E1 = UNSETTLED (form), as a function of `sides`.**
  - Content: the Unarmed Strike's normal flat 1 is replaced by 1d`sides`. The net change is +1d`sides` - 1 per Unarmed Strike hit, i.e. Amount(Dice(1, sides), flat=-1) if the profile holds the net change, or Amount(Dice(1, sides)) if it holds the die alone.
  - `Amount` and `Dice` are imported by the test, so one of these is expected. By the rule the net change is the correct worth, because the die is "in place of the normal damage" and not on top of it.
  - It turns on the field name and on that gross-or-net convention.
- **E2..E7 (levels 1, 4, 5, 10, 11, 12) = 6, 6, 8, 8, 10, 10.** Martial Arts column: d6 at 1-4, d8 at 5-10, d10 at 11-16, d12 at 17-20.
- **E8 = the `dealt` parameter** (E9, E10).
- **E9 = 5.** 12+3 = 15 hits; d8 face 5 + 0 Str.
- **E10 = 12.** A natural 20 doubles the Martial Arts die: 5+7 + 0.
- **E11 = the `dealt` parameter** (E12, E13).
- **E12 = 11.** Shortsword, Finesse so Dex: 9+6 = 15 hits. The d8 replaces the d6: 8+3. A face of 8 is legal only on the d8.
- **E13 = 18.** 8+7+3; the +3 is not doubled.
- **E14 = 8.** Quarterstaff in two hands (1d8), level 4 so the Martial Arts die is a d6. "You *can* roll 1d6 in place of": it is optional, so the bigger d8 is kept. Attack by Str with PB +2: 13+2 = 15 hits; 8+0.
- **E15 = 49.** Dagger thrown 20 ft (Cell(4,0)): normal range, nobody adjacent, so no Disadvantage. Finesse, Dex: 9+6 = 15 hits. Dagger is a Monk weapon and the quote does not limit the die to melee attacks, so d8 face 8 + 3 = 11; 60 - 11.
- **E16 = 8.** Longsword is not a Monk weapon, so no die and it keeps its own 1d8 (the level 11 die would be a d10). Str, PB +4: 11+4 = 15 hits; 8+0. The face 8 fits either die, so this value alone does not tell a d8 from a d10; the script does not discriminate.

## test_monk_dexterous_attacks
Hero has only this feature, so no Martial Arts Die.

- **E1 = Outcome.MISS.** 8+6 = 14 < 15.
- **E2 = 4.** 9+6 = 15 hits; flat 1 + 3 Dex, no die.
- **E3 = 9.** Quarterstaff is a Monk weapon: 9+6 = 15 hits; d6 face 6 + 3.
- **E4 = 14.** Crit: 6+5+3.
- **E5 = Outcome.MISS.** Longsword is not a Monk weapon, so Str: 11+3 = 14.
- **E6 = 8.** 12+3 = 15 hits; d8 face 8 + 0.
- **E7 = the `dc` parameter** (E8, E9).
- **E8 (Str 10) = 14.** 8 + PB 3 + Dex 3.
- **E9 (Str 18) = 15.** 8 + 3 + Str 4. "You *can* use your Dexterity modifier instead", so the better Str stays.
- **E10 = 11.** With a Shield no benefit applies: 8 + 3 + Str 0.

## test_monk_unarmored_defense
Hero has Wis 18 (+4), Dex +3.

- **E1 = 17.** 10+3+4.
- **E2 = 15.** With a Shield the feature is off: 10+3, +2 for the Shield (XPHB Armor table).
- **E3 = the `armour_class` parameter** (E4, E5, E6).
- **E4 = 14.** Leather Armor 11 + Dex 3.
- **E5 = 16.** Breastplate 14 + Dex capped at +2.
- **E6 = 13.** Under the first APPROXIMATED entry: natural armour counts as worn and keeps its number even though 10+3+4 = 17 is more. By the rule alone it would be 17.
- **E7 = 14.** Leather put on later: the feature stops, 11+3.
- **E8 = Outcome.MISS.** Foe with a Longsword by Str: d20+0+3; 13+3 = 16 < 17.
- **E9 = Outcome.HIT.** 14+3 = 17 meets AC 17. The 1 is the d8 damage face. Not a crit.

## test_monk_unarmored_movement
Base Speed 30; Unarmored Movement column: +10 at 2-5, +15 at 6-9, +20 at 10-13.

- **E1 = the `speed` parameter** (E3..E8).
- **E2 = the same `speed`.** There is no Fly Speed, so a turn's movement equals Speed.
- **E3..E8 (levels 2, 5, 6, 9, 10, 12) = 40, 40, 45, 45, 50, 50.**
- **E9 = 40.** The clause asks only about armor and Shield, not about weapons, so a Longsword does not matter (level 5, +10).
- **E10 = 30.** Leather Armor worn.
- **E11 = 40.** Armor off again.
- **E12 = 30.** Wielding a Shield.

Unarmored Defense, attached alongside, must not count as armor, and by the rule it does not.

## test_monk_monks_focus
- **E1 = the `most` parameter** (E2, E3, E4).
- **E2, E3, E4 (levels 2, 5, 12) = 2, 5, 12.** Focus Points column.
- **E5 = 0.** Level 5: five points, five spent.
- **E6 = False.** None is left.
- **E7 = 5, for both rests.** "until you finish a Short or Long Rest, at the end of which you regain all your expended points".
- **E8 = the `dc` parameter** (E9, E10, E11). DC = 8 + Wis + PB.
- **E9 (level 5, Wis 14) = 13.** 8+2+3.
- **E10 (level 5, Wis 18) = 15.** 8+4+3.
- **E11 (level 9, Wis 14) = 14.** 8+2+4.

## test_monk_extra_attack
Shortsword: Finesse, Dex, its own d6. Hero has no Martial Arts Die.

- **E1 = False, on both passes of the loop.** The first attack takes the Attack action and spends the Action; the second is part of that same action.
- **E2 = 43.** [9, 2]: 15 hits, 2+3 = 5. [20, 4, 5]: crit, 4+5+3 = 12. 60 - 17. Shortsword's Vex mastery plays no part: the fixture names no mastered weapons, and the script has one d20 per attack.
- **E3 = False.** Two attacks are made and the Action is spent, so no third.
- **E4 = False.** Without Extra Attack, the Attack action is one attack.
- **E5 = UNSETTLED (form).**
  - Content: ONE additional attack per Attack action ("twice instead of once"), no attack-roll or damage bonus, no extra action cost.
  - It turns on the Perturbation field name, and on whether it stores the one extra attack or the total of two. By the rule the change is +1.

The declared APPROXIMATED entry (an Attack action on another creature's turn) changes no value here.

## test_monk_flurry_of_blows
- EXPECTED_1: two d20s and nothing else ("two Unarmed Strikes"; flat damage consumes no face). The quote does not pin the faces. Any two hits short of needing dice do, e.g. [12, 12]. It is pinned only jointly with EXPECTED_2.
- EXPECTED_2: (58, 4) for two hits. 60-1-1; 5-1 points ("expend 1 Focus Point"). In general it is (60 - number of hits, 4); e.g. a [11, 12] script gives (59, 4).
- EXPECTED_3: True. It is a Bonus Action, so the Action is untouched.
- EXPECTED_4: False. The Bonus Action is spent.
- EXPECTED_5: False. No Bonus Action is left (4 points remain, so points are not the reason).
- EXPECTED_6: 48. Die d8 in place of 1. d20 11+3 = 14 misses AC 15. d20 20 crits, doubling the die to 2d8 = 5+7 = 12, +Str 0. 60-12. The list only fits this way.
- EXPECTED_7: two d20s as in EXPECTED_1, e.g. [12, 12]. The Flurry quote has no armor or weapon condition (that belongs to Martial Arts), so leather and a longsword do not stop it, and the strikes are still Unarmed Strikes of flat 1. Str +0.
- EXPECTED_8: 58 for two hits (60 - number of hits).
- EXPECTED_9: (59, 49). First strike defaults to the first enemy, Foe: 12+3 = 15 hits, 60-1. Second goes to the lowest HP, Other (50): hits, 50-1.
- EXPECTED_10: True. The 10 is the save: 10+0 = 10 < DC 11, so it fails and falls Prone.
- EXPECTED_11: 59. The second strike is damage against a Prone target within 5 ft, so Advantage (XPHB Prone): d20s 2 and 12, take 12, 15 hits, 60-1. A shove deals no damage.
- EXPECTED_12: (0, 59). First strike 12 hits Foe (1 HP), which dies (no death saves for a non-player). Param target: "the first of these it can be, or else any enemy", so the second strike goes to Other, 12 hits, 60-1. The same under the APPROXIMATED "chosen all at once", since the fallback applies.
- EXPECTED_13: Cell(2, 0). Save 10 < 11 fails. Shove pushes 5 ft directly away from Cell(0,0), from (1,0) to (2,0).
- EXPECTED_14: (60, 4). The target is now 10 ft away, out of the 5 ft reach. Under the APPROXIMATED "nobody walks between two of them" the second strike cannot be made (consistent with only one scripted face). The point is still spent.
- EXPECTED_15: (60, 58). XPHB Charmed: you can't attack the charmer. Both strikes fall to Other ("first it can be"), each 12 hits for 1.
- EXPECTED_16: False. 0 points left.
- EXPECTED_17: 3. 5 - 1 (Flurry) - 1 (Stunning Strike). 12 hits but is no crit, so the row `trigger.crit` declines. 20 crits, and one point is spent.
- EXPECTED_18: True. Con save on the world's roll: 12+0 = 12 < DC 8+2+3 = 13, so it fails and is Stunned.
- EXPECTED_19: UNSETTLED as an object, because the fields of `Perturbation` are off limits. From the rule the content must be: two extra Unarmed Strikes a turn, for a Bonus Action and 1 Focus Point; no buff to the attack roll, AC or damage per hit. It turns on how the vocabulary expresses extra attacks, and whether it nets off the one bonus Unarmed Strike given up.

## test_monk_patient_defense
- EXPECTED_1: True. Free Disengage as a Bonus Action.
- EXPECTED_2: True. Disengage taken.
- EXPECTED_3: 5. No point spent.
- EXPECTED_4: True. Action untouched.
- EXPECTED_5: False. Bonus Action spent.
- EXPECTED_6: Outcome.HIT. Foe PB 3 + Str 0: 10+3 = 13 against AC 13 (10 + Dex 3; no Unarmored Defense attached). No Dodge in the free version, so one d20.
- EXPECTED_7: True.
- EXPECTED_8: True. "both the Disengage and the Dodge".
- EXPECTED_9: 4. 5-1.
- EXPECTED_10: True.
- EXPECTED_11: False.
- EXPECTED_12: Outcome.MISS. Dodge (XPHB) gives Disadvantage from a visible attacker: lower of 15 and 9 is 9, +3 = 12 < 13.
- EXPECTED_13: Outcome.HIT. Dodge ends at the start of the Monk's next turn (round 2 has begun), so one d20: 10+3 = 13 hits.
- EXPECTED_14: by the rule, the actions taken are {ActionKind.DISENGAGE, ActionKind.DODGE}. One member is UNSETTLED: in actions/base.py a Command also announces itself with its own KIND. If the focused Command has KIND None, the set is {None, DISENGAGE, DODGE}; if its KIND is one of the two, it is just the two. The quote names exactly two.
- EXPECTED_15: True. A Bonus Action is granted back and 4 points remain. Nothing in the quote forbids a second use.
- EXPECTED_16: 3. 5-1-1. (EXPECTED_15/16 would be False/4 only if the feature declined a use that buys nothing, which no quoted clause or declared gap says.)
- EXPECTED_17: False. No points.
- EXPECTED_18: True. The free version costs no point, and the refused one left the Bonus Action.
- EXPECTED_19: UNSETTLED as an object, as above. Content from the rule: attack rolls against the owner have Disadvantage and its Dexterity saves have Advantage, until the start of its next turn, for a Bonus Action and 1 point (Disengage too, if expressible).

## test_monk_step_of_the_wind
- EXPECTED_1: True. Free Dash.
- EXPECTED_2: (60, 5). Speed 30 + Dash 30; no point spent.
- EXPECTED_3: True.
- EXPECTED_4: False.
- EXPECTED_5: exactly ONE Opportunity Attack offer to the foe (Dash only, leaves the foe's 5 ft reach once). The form (1, or a one-item list) is UNSETTLED; it turns on `Watch.offers`.
- EXPECTED_6: True.
- EXPECTED_7: (60, 4). Dash +30, one point.
- EXPECTED_8: True. Disengage too.
- EXPECTED_9: False.
- EXPECTED_10: NO offers (0 or empty, in the same form as EXPECTED_5). Disengage.
- EXPECTED_11: UNSETTLED by the quote. Grappled makes Speed 0. XPHB Dash gives extra movement equal to your Speed, here 0; the rules do not forbid taking it, so strictly True. The engine's own Dash convention (actions/dash.py: "Not offered at Speed 0, where it would buy nothing") gives False. Most consistent with the engine: False.
- EXPECTED_12: UNSETTLED the same way. Strictly True; False if the feature requires Dash to be permitted ("take BOTH the Disengage and Dash"). Disengage alone also buys nothing at Speed 0. Most consistent with the engine: False. If EXPECTED_11 were True, the Bonus Action would be gone and EXPECTED_12 would be False anyway, so False is right on every reading except "the free one is refused, the focused one allowed".
- EXPECTED_13: False. No points.
- EXPECTED_14: True. The free Dash needs none.

## test_monk_heightened_focus (level 10)
- EXPECTED_1: three d20s and no damage dice (MartialArtsDie is not attached). Faces not pinned by the quote; e.g. [11, 11, 11] (11+4 = 15 hits). Pinned only with EXPECTED_2.
- EXPECTED_2: (57, 9) for three hits. 60-3; 10-1 ("1 Focus Point ... three Unarmed Strikes"). In general (60 - number of hits, 9).
- EXPECTED_3: 58. Two damage strikes, 11 hits each; the third is a shove and deals none.
- EXPECTED_4: True. Third face: save 11+0 = 11 < DC 8+0+4 = 12, fails, Prone.
- EXPECTED_5: 0. 2 HP, two hits of 1. It is dead, so the third strike has no target and rolls nothing (two faces).
- EXPECTED_6: 12. Two rolls of the Martial Arts die: 5+7 (from the world's rolls).
- EXPECTED_7: 0. Temporary Hit Points come only "When you expend a Focus Point"; this is the free Disengage.
- EXPECTED_8: Cell(-1, 0). The free Dash spends no point, so nobody is taken along.
- EXPECTED_9: (9, 5). Movement 60. Foe at x=10, reach 5 ft, so the walk ends at x=9 (45 ft; y may be -1 by the engine's tie-break, x is 9 regardless). The ally is put down under the declared APPROXIMATED in the nearest free space to the owner: adjacent, 5 ft.
- EXPECTED_10: 8. Under the same APPROXIMATED: of the free squares adjacent to the Monk, the nearest to where it stood (-1, 0) is in column x=8, whichever y.
- EXPECTED_11: NO offers (0 or empty; form turns on `Watch`). The ally leaves the Guard's reach, but "The creature's movement doesn't provoke Opportunity Attacks"; the Monk is Disengaged, and starts 10 ft from the Guard anyway.
- EXPECTED_12: Cell(-1, 0). "until the end of your turn": the clock has passed the turn's END, so the later walk carries nobody.
- EXPECTED_13: True in all five cases. An ineligible or absent companion does not stop the Disengage and Dash ("you can choose").
- EXPECTED_14: `cell`, i.e. where Other started, unmoved in every case:
  - nobody: Cell(-1, 0). `allies.within(0)` is nobody.
  - far: Cell(-2, 0). 10 ft, not "within 5 feet".
  - huge: Cell(-3, 0). Its footprint is adjacent, but it is not "Large or smaller".
  - foe: Cell(-1, 0). An enemy is not "willing". This is an interpretation, but the only sensible one.
  - unconscious: Cell(-1, 0), but UNSETTLED strictly. It turns on whether an Unconscious ally is "willing"; neither the quote nor a rule I can name defines that, and no gap declares it. Unmoved is the reading that it cannot consent, and the shared single expression supports it. Otherwise it would end beside the Monk at x=8.
- EXPECTED_15: 58. Without Heightened Focus there are two strikes only; 11+4 = 15 hits twice.
- EXPECTED_16: 0. Plain Patient Defense gives no Temporary Hit Points.
- EXPECTED_17: UNSETTLED as an object (Perturbation unread). Content from the rule at level 10: one more Unarmed Strike in Flurry (three instead of two), and/or Temporary Hit Points of 2d8 (mean 9) on Patient Defense, each for the same 1 point and Bonus Action. It turns on which of these the vocabulary holds.

## test_monk_evasion
The owner has Dex 10, no save proficiency, so the save total is the d20, against DC 15. Damage 29 Fire, half rounded down (XPHB Round Down) = 14.
- EXPECTED_1: None. `damage_share` is None only for a save that does not halve, and this one does (halves_damage=True).
- EXPECTED_2: 0. 15 >= 15 succeeds, Evasion: no damage.
- EXPECTED_3: 14. 14 < 15 fails: "only half damage".
- EXPECTED_4: the parameter `taken`.
- EXPECTED_5: 14. Incapacitated, so no Evasion. A success is the ordinary half.
- EXPECTED_6: 29. Incapacitated, failure, full. (The bare Incapacitated condition does not auto-fail Dexterity saves.)
- EXPECTED_7: the parameter `taken`.
- EXPECTED_8: 14. A Constitution save is not "a Dexterity saving throw"; ordinary half on a success.
- EXPECTED_9: 29. Ordinary full on a failure.

## Summary of UNSETTLED
- All three BUFF_PROFILE objects (flurry 19, patient_defense 19, heightened 17).
- The form of `Watch.offers` (step 5 and 10, heightened 11); the counts are settled at one, none, none.
- Whether None is in patient_defense 14.
- Dash at Speed 0 (step 11 and 12).
- Whether an Unconscious ally is willing (heightened 14, one case).
- Free scripts: flurry 1 and 7, heightened 1. The matching HP values assume every strike hits.

## test_monk_deflect_attacks
Reduction = 1d10 + 3 (Dex) + 5 (level) = d10 + 8. The foe's d20 of 10 gives 13, which hits AC 13.

- **E1 = 6.** 8 + 7 = 15 slashing. The d10 is 1, so the reduction is 9. 15 − 9 = 6.
- **E2 = False.** "you can take a Reaction": it is spent.
- **E3 = 5.** Damage was not reduced to 0, so there is no redirect and no point spent.
- **E4 = 3.** 2 + 1 = 3. No Reaction is left (one per round, XPHB Reaction), so no reduction.
- **E5 = 16.** A natural 20 doubles the dice: 8+7+6+5 = 26. The d10 is 2, so the reduction is 10. The reduction applies to the total and is not itself doubled.
- **E6 = 0.** 8 − 9, floored at 0. Same for both cases.
- **E7 = `left`** (the parameter): 47, then 60.
- **E8 = 4.** One point is spent to redirect, whether or not the save succeeds.
- **E9 = 47.** Rolls [1, 12, 4, 6]: d10 = 1, Dex save 12 + 0 < 13 fails, two Martial Arts dice 4 + 6, plus Dex 3 = 13. 60 − 13 = 47.
- **E10 = 60.** Save 13 ≥ 13 succeeds: no damage, and the quote has no half damage.
- **E11 = (60, 4).** 5 + 4 = 9 against a reduction of 9 is exactly 0, which counts as "reduce the damage to 0". The point is spent and the save of 13 succeeds.
- **E12 = (60, 5).** `redirect` is False. Damage is still reduced to 0, but no point is spent.
- **E13 = 0.** The reduction itself costs no Focus Point.
- **E14 = 60.** No points, so no redirect.
- **E15 = 54.** Redirect 4 + 6 + 3 = 13, "the same type dealt by the attack" = Slashing. Resistance gives 13 // 2 = 6.
- **E16 = 4.** 7 slashing + 6 fire = 13. "the attack's total damage" means the reduction covers the fire too: 13 − 9 = 4.
- **E17 = 0.** 2 slashing + 6 fire = 8, minus 9, gives 0.
- **E18 = UNSETTLED between 47 and 60.** The save of 12 fails, for 13 damage (4 + 6 + 3).
  - It turns on which type "the same type dealt by the attack" means when the attack dealt Slashing and Fire.
  - 47: the redirect is Slashing (the weapon's type, or the Monk's free choice, since the foe is immune to Fire).
  - 60: the redirect is Fire (for example the largest component).
  - The script supplies the damage dice under either reading, so it does not decide.
- **E19 = `dealt`.** 8 for the Fire longsword: no B/P/S, so no trigger and no reduction. 0 for the Monk immune to Slashing (Immunity).
- **E20 = True**, both cases.
  - Fire case: settled, the trigger is not met.
  - Immune case: PINNED BY SCRIPT. The text keys on the attack's damage "includes … Slashing" and says "can", so a literal reading would allow the Reaction, and arguably a redirect. `rolls` is empty, so a d10 would raise. The feature must decline, which the rule permits.
- **E21 = (Outcome.HIT, 0).** The longbow is Heavy and the archer's Dex 10 < 13 gives Disadvantage (XPHB Heavy), hence two d20s, 10 and 10. 13 hits. 8 − 9 gives 0.
- **E22 = (47, 4).** Cell 12 is 60 ft, inside the 60 ft for a ranged attack, and visible. Save 12 fails: 4 + 6 + 3 = 13.
- **E23 = (Outcome.HIT, 0).** Same attack from 65 ft, which is normal range for a longbow.
- **E24 = (60, 5).** 65 ft is over 60 ft, so no eligible creature and no point spent. `rolls` is only [1], which is consistent.
- **E25 = (10, 5).** The damage becomes 0, but `lowest_hp of enemies` selects only Far (10 hp) at 10 ft. A melee attack redirects within 5 ft. The Param says "the first of these in range and in sight", with no fallback to other enemies, so nobody is chosen.
- **E26 = 0.** Blinded gives the foe Advantage: faces 10 and 2, keep 10, hit for 8, minus 9, gives 0. The reduction does not require sight.
- **E27 = (60, 5).** The redirect needs "a creature you can see", and a Blinded Monk sees none.
- **E28 = a Perturbation profile.** `features/perturbation.py` is off limits, so I can give contents but not field names.
  - A reduction (`Reduced`) of `Amount("1d10", 8)`: 1d10 + 3 + 5 for the level 5 Monk.
  - It applies to one attack per Reaction (one per round), to hits only.
  - It is conditional on B/P/S damage. Check this: the types are the trigger, while the reduction covers the attack's TOTAL damage.
- **E29 = `frozenset({BLUDGEONING, PIERCING, SLASHING})`.** The container type is not derivable from the rules.

## test_monk_stunning_strike
No Martial Arts features are attached. An Unarmed Strike is Str +0 + PB 3, so d20 12 gives 15 and hits AC 15, for a flat 1 damage. The target makes a Con save at +0 against DC 13.

- **E1 = True.** Save 12 fails.
- **E2 = 4.** One point expended.
- **E3 = True.** The stun lasts until the start of the Monk's next turn, so it still holds on the foe's turn.
- **E4 = False.** It ends as the Monk's round 2 turn starts.
- **E5 = 30.** 2024 Stunned does not change Speed, and the halving is for a successful save only.
- **E6 = False.** 13 ≥ 13 succeeds.
- **E7 = (15, 4).** Speed is halved, and the point is spent either way.
- **E8 = 15.** Still before the Monk's next turn.
- **E9 = 30.** Ended at the start of the Monk's next turn.
- **E10 = Outcome.MISS.** "the next attack roll made against the target … has Advantage" covers anyone's roll. Faces 3 and 11, keep 11, +3 = 14 < 15.
- **E11 = Outcome.HIT.** One d20 only, as the Advantage is used up, even by a miss. 12 + 3 = 15.
- **E12 = 15.** The slow does not end with the Advantage.
- **E13 = Outcome.MISS.** The Advantage expired at the start of the Monk's turn. One die: 11 + 3 = 14.
- **E14 = 4.** The second punch (12, 2, with Advantage) hits on the same turn: "Once per turn", so no second point.
- **E15 = 3.** A new turn (the foe's) refreshes "once per turn", so a second point goes and the second scripted 13 is its save.
- **E16 = 4.** PINNED BY SCRIPT. The punch has Advantage from Stunned (12, 2) and hits on a new turn. The text permits ("can") another attempt, which would leave 3, but `rolls` holds only one save face and a second save would raise. So the feature declines against a foe it has already stunned.
- **E17 = 4.** The foe is Stunned by the ally, and the punch with Advantage hits. Nothing in the quote bars an attempt on a creature already Stunned by someone else, and a save face (13) is supplied. This is slightly weak: a leftover 13 would not fail the test, so a feature that declined here would show 5.
- **E18 = `left`**: 4, 4, 5.
  - Shortsword: Finesse, Dex +6, 9 gives 15. Martial Melee with Light, so a Monk weapon.
  - Quarterstaff: Str +3, 12 gives 15. Simple Melee, so a Monk weapon.
  - Longsword: Martial without Light, so not a Monk weapon and no attempt.
- **E19 = (`left` == 4)**: True, True, False. Save 12 fails where one is made.
- **E20 = True.** The quote asks only for "a Monk weapon or an Unarmed Strike". The no-Shield and only-Monk-weapons condition governs the Martial Arts benefits, not Stunning Strike. Save 12 fails.
- **E21 = `before`** (points unchanged): miss 5, no point 0, declined 5. On the miss, 11 + 3 = 14 < 15.
- **E22 = False**, all three cases.
- **E23 = 30**, all three cases.
- **E24 = `points(hero)` before the punch**: 5, 0, 5.
- **E25 = a Perturbation profile.** Field names are off limits, so contents only.
  - `Save` on Ability.CONSTITUTION at DC 13. No repeat save: the quote has none.
  - On a failure: Condition.STUNNED.
  - Duration: `Duration.until_start_of_next_turn_of(HERO)`.
  - Cadence once per turn, cost 1 Focus Point.
  - If the vocabulary describes a successful save: Speed halved, and Advantage on the next attack roll against the target, for the same duration.

## test_monk_uncanny_metabolism
Healing = 5 (level) + d8. Maximum 60 hp. The scripted initiative is d20 10 and tiebreak 1.

- **E1 = (5, 31).** 3 points were expended; all are regained. 20 + 5 + 6 = 31.
- **E2 = (3, 31).** 5 − 2 = 3. It was already used and there has been no Long Rest.
- **E3 = (3, 31).** The Short Rest returns the Focus Points to 5 (Monk's Focus), then 2 are spent. Uncanny Metabolism returns only on a Long Rest. `recover()` heals no hit points.
- **E4 = (5, 37).** The Long Rest restores the use and the points. 2 are spent, then the feature fires: 5 points, and 31 + 5 + 1 = 37.
- **E5 = `after`**: `expended` 3 gives (5, 31), because 3 expended meets the threshold. `expended` 4 gives (2, 20), not used.
- **E6 = 31.** Threshold 0, nothing expended, used for the healing alone: 20 + 5 + 6.
- **E7 = 1.** PINNED BY SCRIPT. At 60/60 hp with no points expended the use would do nothing. The text says "can", and `rolls` is empty so the die cannot be rolled. The use is kept.
- **E8 = (20, 1)**, both cases. With entries None, the default threshold of 1 is not met by 0 expended. With entries [], the policy declines.

## test_monk_empowered_strikes
Dexterous Attacks is not attached, so an Unarmed Strike adds Str +0. d20 12 gives 15 and hits.

- **E1 = 8.** The Martial Arts d8 shows 8, dealt as Force, so the Bludgeoning Resistance does not apply. Same in either attachment order.
- **E2 = 13.** Critical Hit: 8 + 5, Force, not resisted.
- **E3 = `dealt`**: 4, then 8.
- **E4 = 4.** The bare row takes the choice, so the damage is Force and resisted: 8 // 2. PINNED BY POLICY: the Force or normal choice is the player's, and a bare entry is read as taking Force.
- **E5 = 8.** With [] the choice is refused, so normal Bludgeoning is not resisted. The Martial Arts die still applies, as the face 8 must be consumed.
- **E6 = 4.** There is no Martial Arts die, so the strike is a flat 1, as Force. The Flaming rider's 6 Fire is resisted to 3. 1 + 3 = 4. The choice swaps the Unarmed Strike's own normal type, and the rider keeps its own. If the rider were converted too, it would be 7.
- **E7 = 3.** A Shortsword attack is not an Unarmed Strike. 9 + 6 = 15 hits. 4 + 3 = 7 Piercing, resisted to 3.

## test_monk_self_restoration
Level 10. The quote allows one condition removed "at the end of each of your turns". `gate_fixtures.turn` is not among the files I could read. I took it as running one turn with a callback in the middle.

- **E1 = `seen`**, the list the lambda fills. Mid-turn both conditions are still there, so it equals [{FRIGHTENED, POISONED}].
- **E2 = {POISONED}.** At the end of turn 1 one is removed; the default `first` is frightened.
- **E3 = {POISONED}.** The foe's turn end is not "your turn".
- **E4 = `frozenset()`** (no conditions). The second own turn removes Poisoned. The blinded line uses `is`; if it was a truthiness test, the value is falsy/empty.
- **E5 = {FRIGHTENED}.** `first` is poisoned, so that goes first.
- **E6 = `frozenset()`** (no conditions). Two Charmed applications from two charmers are one condition. "remove one of the following conditions" removes Charmed itself, and the creature has it until the last application ends, so both go together.
- **E7 = {Condition.BLINDED}.** Blinded is not on the list of three.
- **E8 = {FRIGHTENED, POISONED}.** "you can": the policy has no row, so it declines and nothing is removed.

## Points for the reviewer
1. **Deflect E18:** the redirect's type after a mixed-type attack needs a stated ruling or an APPROXIMATED entry. The quotes file lists none for `monk.deflect_attacks`.
2. **Deflect E20 (immune case), Stunning E16 and Uncanny E7:** these are choices the feature makes by itself not to use a "can". The text allows that but does not require it, and no Param or declaration in the quotes file mentions it.
