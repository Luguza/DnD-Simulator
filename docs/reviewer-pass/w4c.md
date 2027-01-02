# The derivers' workings — w4c

The table they belong to is in [`docs/decisions.md`](../decisions.md) § w4c. They were given the
shared fight (`tests/golden/mastery_fixtures.py`, `tests/interaction_fixtures.py`) and
`features/perturbation.py`. "Input" is a value the blinding hid that the golden puts in, such as a face
of a die, and no rule fixes.

## Battering roots

Common: hero STR 16 (+3), level 10 so PB +4 (XPHB "Proficiency Bonus"); attack +7 against AC 15; Topple DC = 8+3+4 = 15 (XPHB "Topple"); Push moves 10 ft (XPHB "Push").

test_1 (cases Greatsword / Halberd / Longsword / Greatclub). Quote: "+10 ft ... Melee weapon that has the Heavy or Versatile property", "During your turn".
- EXPECTED_1: `seen` = `[(15,5)]` / `[(20,5)]` / `[(15,5)]` / `[(5,5)]`, i.e. `[(feet,5)]`. Greatclub is only Two-Handed; Unarmed Strike is neither.
- EXPECTED_2: reach after the hero's turn = base 5 / 10 / 5 / 5 (the turn is over). If the original compares with the local `before`, that is the same number.
- EXPECTED_3: `seen[1]`, on the foe's turn = (5,5) / (10,5) / (5,5) / (5,5).
- EXPECTED_4: reach before `take_turn` = 5 / 10 / 5 / 5. Assumes "your turn" has not begun until `take_turn`, although `at()` has put the clock at the hero's turn start. The quote doesn't settle that harness point. (tests 3-6 and 9-10 strike without `take_turn` and are read as the hero's turn.)

test_2
- EXPECTED_5: 12. d20 8 → 15 hits at 15 ft (reach 5+10); 2d6 = 4+5, +3.
- EXPECTED_6: 25 ft (15 + 10 push). Under APPROXIMATED, Push is added at declaration and resolves on the hit.

test_3 (Maul, own Topple + added Push)
- EXPECTED_7: 12 (4+5+3).
- EXPECTED_8: 15 ft (5+10).
- EXPECTED_9: the parametrised `falls`: True for save 14, False for save 15.
- EXPECTED_10: True (CON +0, 14 < 15).
- EXPECTED_11: False (15 meets DC 15).

test_4-6
- EXPECTED_12: True. Topple added beside Graze; save 14 fails.
- EXPECTED_13: 5 ft (no push).
- EXPECTED_14: 13. Nat 20 doubles dice (XPHB "Critical Hits"): 1+2+3+4 = 10, +3.
- EXPECTED_15: True (save 14 from the world rng).
- EXPECTED_16: False. Maul's own Topple; "a different mastery property" means no second Topple; the one save, 15, succeeds.

test_7
- EXPECTED_17: `Outcome.MISS` (7+7 = 14 < 15).
- EXPECTED_18: 5 ft. "When you hit"; APPROXIMATED says nothing happens on a miss. Graze isn't attached.

test_8
- EXPECTED_19: 12 in both cases.
- EXPECTED_20: 5 ft in both. masters=True: no Roots entry, so nothing is activated. masters=False: no mastery property is being used with the weapon, so "in addition to a different mastery property you're using" does not apply (XPHB "Weapon Mastery"; PushMastery's own gate, per APPROXIMATED).

test_9 (Greatclub: not Heavy/Versatile, so no Topple; own Push applies)
- EXPECTED_21: 8 (d20 8 → 15 hits; d8 5 +3).
- EXPECTED_22: 15 ft (5+10).
- EXPECTED_23: False.

test_10 (Heavy Crossbow: not a Melee weapon, so "such a weapon" excludes it)
- EXPECTED_24: 6. DEX 10 < 13 gives Disadvantage (XPHB "Heavy"): 12, 11 → 11+0+4 = 15 hits; d10 6, +0.
- EXPECTED_25: 30 ft (20 + 10 from its own Push).
- EXPECTED_26: False.

test_11 (foe's turn, opportunity attack)
- EXPECTED_27: 12.
- EXPECTED_28: 5 ft ("on your turn": no Push; Graze does nothing on a hit).

## Branches of the tree

Basis: DC = 8 + Str 3 + PB 3 (level 6) = 14. Foes have Str 10 and no save proficiency (+0), so a 13 fails and a 14 succeeds. Speed 30. Distance is the larger axis gap x 5.

- EXPECTED_1: **0**. The 13 fails, the foe is teleported, and Speed goes to 0 (`hold` defaults to 1).
- EXPECTED_2: **5**. Teleported to a free square within 5 ft of the hero.
- EXPECTED_3: **False**. The Reaction is spent.
- EXPECTED_4: **30**. Speed 0 lasts only until the end of the current turn.
- EXPECTED_5: **30**. The 14 saves.
- EXPECTED_6: **Cell(4, 0)**. Not moved.
- EXPECTED_7: **False**. The Reaction summons the branches before the save.
- EXPECTED_8: **30**. `hold=0`.
- EXPECTED_9: **5**. Still teleported.
- EXPECTED_10: **0**.
- EXPECTED_11: **True**. Its own square is not "unoccupied" (XPHB "Unoccupied Space"), so it goes to another square by the hero: (1, 1) or (1, -1) under the SQUARE approximation.
- EXPECTED_12: **5**.
- EXPECTED_13: **10**. All 8 adjacent squares are taken, so it goes to the nearest unoccupied space, on the second ring.
- EXPECTED_14: **3**. Under APPROXIMATED, of the ring-2 squares the one nearest to (5, 0) has x = 2, a gap of 3 squares.
- EXPECTED_15 (the case's `feet`): **5** for cell 6; **35** for cell 7.
- EXPECTED_16 (the case's `left`): **False** for cell 6; **True** for cell 7.
- EXPECTED_17: **5**. 30 ft is "within 30 feet"; the 13 fails.
- EXPECTED_18: **False**.
- EXPECTED_19: **35**. Out of range.
- EXPECTED_20: **True**.
- EXPECTED_21: **30**. No Rage.
- EXPECTED_22: **True**.
- EXPECTED_23: **30**. The foe is Invisible, so it is not "a creature you can see".
- EXPECTED_24: **True**.
- EXPECTED_25: **30**. The Reaction went on the first foe (XPHB "Reactions": one until the start of your turn).
- EXPECTED_26: **Cell(3, 0)**.
- EXPECTED_27: **None**. A Rage is still active.
- EXPECTED_28: **0**. The Reaction is back after the hero's turn; the first foe rolls the unused 13.
- EXPECTED_29: **5**.
- EXPECTED_30: **30**. An ally, while the default is `enemies`.
- EXPECTED_31: **True**.
- EXPECTED_32: **30**. `creatures=allies` ignores the foe.
- EXPECTED_33: **Cell(4, 0)**.
- EXPECTED_34: **30**. The ally fails on the 13, and `hold=0`.
- EXPECTED_35: **5**.
- EXPECTED_36: **partly unsettled**. Settled by the quote: `Perturbation(speed=0, save=Save(Ability.STRENGTH, 14), duration=Duration.until_end_of_current_turn(), ...)`, with no other perturbation key (the teleport has no key). Unsettled: `targets` (the quote says "a creature you can see"; `"enemies"` matches the param default, but `targets` defaults to `"self"`, and the choice of string is the author's) and `max_targets` (one creature per Reaction suggests `1`, against `None`).
- EXPECTED_37: **unsettled**. It is only `Watch.feet`'s initial sentinel. Every turn here has Dodge on offer, so `choose` overwrites it and no rule fixes its value.

## Brutal strike

Setup: level 9 (PB +4), Str 16 (+3), greatsword +7, 2d6+3; foe AC 15. Sources: `engine.attack` = weapon (dice + modifier), `barbarian.brutal_strike` = the 1d10. Script order: d20, weapon dice, d10.

- EXPECTED_1: `{"engine.attack": 12, "barbarian.brutal_strike": 6}`. Advantage forgone, one d20: 8+7=15 hits; 4+5+3; d10=6.
- EXPECTED_2: `18`. 12+6.
- EXPECTED_3: `Outcome.CRITICAL_HIT`. Natural 20 (XPHB "Rolling 20 or 1").
- EXPECTED_4: `{"engine.attack": 7, "barbarian.brutal_strike": 13}`. XPHB "Critical Hits": 4d6 (1,1,1,1)+3; 2d10 = 6+7.
- EXPECTED_5: `9`. The extra die is the weapon's type, so (12+6)//2 (XPHB "Resistance").
- EXPECTED_6: `{"engine.attack": 5}`. Same turn, strike already used ("one ... attack roll ... on your turn"); Reckless Advantage takes 2,8, keeps 8: hit; 1+1+3.
- EXPECTED_7: `{"engine.attack": 5}`. Foes' turn: Brutal Strike is "on your turn" only; Reckless Advantage still lasts.
- EXPECTED_8: `{"engine.attack": 5, "barbarian.brutal_strike": 6}`. Hero's next turn: Reckless decided again, one d20=8, 1+1+3, d10=6.
- EXPECTED_9: `Outcome.MISS`. Single die 7+7=14 < 15.
- EXPECTED_10: `{"engine.attack": 5}`. The strike was spent on the missed roll; Advantage 2,8 keeps 8.
- EXPECTED_11: `30`. No hit, so no Hamstring.
- EXPECTED_12: `{"engine.attack": 5}`. No Reckless Attack, so no Brutal Strike.
- EXPECTED_13: `{"engine.attack": 5}`. The attacker's own Disadvantage means the roll can't be chosen ("mustn't have Disadvantage"); it cancels Reckless Advantage (XPHB "Advantage/Disadvantage"), one die 8. This is not the APPROXIMATED case, which covers only target/onlooker Disadvantage.
- EXPECTED_14: `{"engine.attack": 5, "barbarian.brutal_strike": 6}`. Strike unused, Reckless still active: one d20=8, 1+1+3, d10=6.
- EXPECTED_15: `{"engine.attack": 9}`. Rapier is Finesse, Dex +4 > Str +3, so not a Strength attack: no Advantage, no strike. 8+8=16 hits; 5+4.
- EXPECTED_16: `{"engine.attack": 5, "barbarian.brutal_strike": 6}`. Reckless is decided at the first attack roll of the turn (the rapier's) and gives Advantage to this Strength attack, which is forgone. Strike unused: 1+1+3, d10=6.
- EXPECTED_17: `{"engine.attack": 5}`. Under APPROXIMATED (UNSEEN-DISADVANTAGE): Dodge arrives after the choice; Advantage forgone, roll has Disadvantage (19, 8 keeps 8: 15 hits), strike spent with no d10; 1+1+3. (The rule itself would not let this roll be chosen.)
- EXPECTED_18: `30`. Strike spent for nothing, so no Hamstring.
- EXPECTED_19: `15`. 30-15.
- EXPECTED_20: `15`. Lasts until the start of the hero's next turn.
- EXPECTED_21: `30`. Expired.
- EXPECTED_22: `15`. Only one Hamstring applies, so no stacking.
- EXPECTED_23: `15`. The most recent one (Other's) replaced the hero's and runs to Other's next turn.
- EXPECTED_24: `15`. The hero's round-2 blow is now the most recent; Other's turn start does not end it.
- EXPECTED_25: `30`. Ends at the start of the hero's round-3 turn.
- EXPECTED_26: `{"engine.attack": 5, "barbarian.brutal_strike": 6}`. blow=none: the extra damage still applies ("you can cause" an effect).
- EXPECTED_27: `(30, 5)`. No effect chosen.
- EXPECTED_28 (MEDIUM and HUGE): `{"engine.attack": 5, "barbarian.brutal_strike": 6}`. Size does not change the damage.
- EXPECTED_29 (MEDIUM and HUGE): `20`. Pushed 3 squares from 5 ft, no follow. Forceful Blow has no size limit. For HUGE, the engine's compass step is diagonal (anchor (4,3)); the gap is still 20, as with a straight push.
- EXPECTED_30 (MEDIUM and HUGE): `30`. Forceful Blow does not slow.
- EXPECTED_31: `5`. Foe at x=4; hero walks up to 15 ft (half of 30) straight toward, to x=3.
- EXPECTED_32: `20`. Beside at x=-1, hero at x=3.
- EXPECTED_33: `0`. The walk provokes no Opportunity Attacks.
- EXPECTED_34: `5`. Miss: no push, no walk.

## Danger sense

- EXPECTED_1: `13`. DEX save with Advantage, faces 4 and 11: take 11, +2 (DEX 14), no save proficiency (XPHB "Advantage").
- EXPECTED_2: `True`. Both faces are used.
- EXPECTED_3: `4`. CON save: no Advantage, face 4, +0 (CON 10).
- EXPECTED_4: `6`. Incapacitated removes the Advantage: face 4 + 2. Incapacitated alone does not auto-fail saves.
- EXPECTED_5: `13`. After removal, Advantage returns: max(4, 11) + 2.

## Divine fury

Setup: level 5, Str 16 (+3), prof +3, so +6 vs AC 15. Greatsword 2d6+3. Rage Damage +2. Divine Fury 1d6 + floor(5/2)=2. Weapon dice roll first, then the Fury die. No mastery is held, so no Graze.
`E` = `engine.attack`, `R` = `barbarian.raging`, `F` = `barbarian.zealot.divine_fury`.

- EXPECTED_1: `Outcome.MISS`. 8+6=14 < 15. A miss does not spend Fury ("first creature you hit").
- EXPECTED_2: `{E: 12, R: 2, F: 8}`. d20 9 gives 15 (hit); weapon 4+5+3; Fury 6+2.
- EXPECTED_3: 22. 12+2+8, no defences.
- EXPECTED_4: `{E: 5, R: 2}`. Same turn, Fury already used. Weapon 1+1+3.
- EXPECTED_5: `{E: 13, R: 2, F: 13}`. XPHB "Critical Hits": all damage dice twice, flat once. Weapon 1+2+3+4+3; Fury 5+6+2.
- EXPECTED_6: 28.
- EXPECTED_7: `{E: 5, R: 3, F: 6}`. Level 10: prof +4 (9+7=16, hit), Rage Damage 3, half level 5. Weapon 1+1+3; Fury 1+5.
- EXPECTED_8: the assert in test_4 reads EXPECTED_8 where the parameter is `dealt`, so it is the per-case value EXPECTED_9..13 below (not a single number). Faces give E 12 slashing, R 2 slashing, F 8 of the chosen type (default radiant). XPHB "Resistance": halve that type, round down.
- EXPECTED_9: 18. Default radiant, resisted radiant: 14+4.
- EXPECTED_10: 22. Default radiant, resisted necrotic.
- EXPECTED_11: 18. Chosen radiant, resisted radiant.
- EXPECTED_12: 22. Chosen necrotic, resisted radiant.
- EXPECTED_13: 18. Chosen necrotic, resisted necrotic.
- EXPECTED_14: `{E: 5, R: 2}`. Opportunity attack on the foe's turn: "On each of your turns" excludes it. Rage is still active, so R applies.
- EXPECTED_15: `{E: 5, R: 2, F: 5}`. Own turn in round 2, Fury renewed: 3+2. Rage still active (to the end of this turn).
- EXPECTED_16: `{E: 4, R: 2, F: 6}`. XPHB "Unarmed Strike": 1+3 flat. Rage Damage and Fury both name Unarmed Strikes. Fury 4+2.
- EXPECTED_17: `{E: 5}`. Not raging, so no R and no F.
- EXPECTED_18: **unsettled**. It turns on whether "the first creature you hit" counts from the start of the turn or only while the Rage is active; here the foe was hit earlier that turn, before Rage was entered. Counting only hits while raging: `{E: 5, R: 2, F: 3}` (Fury 1+2). Counting any hit that turn: `{E: 5, R: 2}`, which would leave one scripted face unused, so the test's script assumes the first reading.
- EXPECTED_19: `{E: 5}`. Rage "ends early if you ... have the Incapacitated condition", and removing the condition does not restore it. So no R and no F.

## Extra attack

Attack bonus +6 (STR +3, proficiency +3) against AC 15. Greatsword 2d6 + 3. No Graze feature is attached, so misses deal 0.

- EXPECTED_1: `False`. The first attack takes the Attack action, which spends the Action. The second attack belongs to that same action.
- EXPECTED_2: `37`. Face 9: 15 hits, 4 + 5 + 3 = 12. Face 20: Critical Hit, 4d6 = 8, + 3 = 11 (XPHB "Critical Hits"). 60 - 23.
- EXPECTED_3: `False`. "Attack twice instead of once": both are used.
- EXPECTED_4: `55`. Face 8: 14 misses. Face 9: hit, 1 + 1 + 3 = 5.
- EXPECTED_5: `False`. A miss is still one of the two attacks.
- EXPECTED_6: `40`. Two Actions (one granted), two attacks each, four hits of 5.
- EXPECTED_7: `False`.
- EXPECTED_8: `55`. Without the feature, one hit of 5.
- EXPECTED_9: `False`. One attack per Attack action (XPHB "Attack" action).
- EXPECTED_10: `None`. The assertion is `is not`, and the feature is a passive buff that declares a profile.
- EXPECTED_11: `Perturbation(extra_attacks=1)`, all other fields default (targets "self", no duration). "Twice instead of once" is one extra attack. The APPROXIMATED entry (another creature's turn) changes no number here.

## Fanatical focus

Setup: CON 10 (+0), STR 16 (+3), no save proficiency, DC 15 (XPHB "Saving Throws": total >= DC). Rage Damage is +2 at level 6 and +3 at level 9 (fixture TABLES).

- EXPECTED_1: the tuple `(total, outcome)` of each case, i.e. (15, SUCCESS), (14, FAILURE), (15, SUCCESS), (3, FAILURE). 14 fails, the second face is the reroll, plus Rage Damage, and "must use the new roll".
- EXPECTED_2: 15 (13+2)
- EXPECTED_3: SUCCESS
- EXPECTED_4: 14 (12+2)
- EXPECTED_5: FAILURE
- EXPECTED_6: 15 (12+3, level 9)
- EXPECTED_7: SUCCESS
- EXPECTED_8: 3 (1+2; the new roll replaces the 14)
- EXPECTED_9: FAILURE
- EXPECTED_10: SUCCESS. 15 >= 15, so there is no failure and the use is not spent.
- EXPECTED_11: 12. 5 fails; reroll 10+2.
- EXPECTED_12: 5. "Once per active Rage" is already spent.
- EXPECTED_13: 5. Using Rage's Bonus Action while the Rage is active continues the same Rage (XPHB "Rage", extend with a Bonus Action), so the use is not restored. Only one face is scripted.
- EXPECTED_14: None. Incapacitated ends the Rage (Raging quote, "Duration"), and removing the condition does not restore it. Assumes `active_rage` returns None for no Rage (helper not read).
- EXPECTED_15: 5. Not raging, so no reroll.
- EXPECTED_16: 12. A new Rage gives a new use: 10+2.
- EXPECTED_17: (17, SUCCESS). Strength Advantage rolls 3 and 5, keeps 5: 5+3 = 8, fail. XPHB "Advantage" (rerolls) rerolls only one die: 12, then 12+3+2 = 17. The result is the same whichever die is rerolled.
- EXPECTED_18: 5 in both cases (not raging; policy declines the "you can").
- EXPECTED_19: FAILURE. The declared failure stands. A reroll cannot undo it, and only one face is scripted, so none is made and the use is kept.
- EXPECTED_20: SUCCESS. 5 fails; reroll 13+2 = 15.

## Fast movement

Base Speed 30. Only Heavy armor blocks the +10.

- EXPECTED_1: the same value as the case's `speed`: unarmoured `40`, leather `40`, breastplate `40`, chain mail `30`.
- EXPECTED_2: the same again for `pace_ft` (no Fly Speed): `40`, `40`, `40`, `30`.
- EXPECTED_3: `40` (unarmoured).
- EXPECTED_4: `40` (Light armor).
- EXPECTED_5: `40` (Medium armor).
- EXPECTED_6: `30` (chain mail is Heavy). STR 14 meets its requirement of 13, so there is no other penalty (XPHB "Armor").
- EXPECTED_7: `40`. "While you aren't wearing Heavy armor" follows the change to breastplate.
- EXPECTED_8: `30`. Back in chain mail.
- EXPECTED_9: `25`. 30 + 10 - 15. The 15 comes from outside the quote: XPHB "Brutal Strike", Hamstring Blow ("Speed is reduced by 15 feet"). I did not read the `Hamstrung` module.

## Feral instinct

- EXPECTED_1: `17`. Advantage on faces 4 and 15: take 15, + 2 (DEX 14). The face 1 is the tiebreak draw.
- EXPECTED_2: `True`. All three faces are used.
- EXPECTED_3: `6`. Surprise's Disadvantage and this Advantage cancel (XPHB "Surprise", "Advantage"): one d20 of 4, + 2. The 1 is the tiebreak.
- EXPECTED_4: `6`. No feature: 4 + 2, then the tiebreak.

## Frenzy

Common: level 5, Str +3, Dex +4, PB +3; foe AC 15; Rage Damage +2 (`TABLES`); Frenzy = (Rage Damage)d6 of the weapon's type. Reckless gives Advantage (two d20s, XPHB "Advantage") on Strength attacks only. Keys: `engine.attack`, `barbarian.raging`, `barbarian.berserker.frenzy`.

- EXPECTED_1: `{"engine.attack": 12, "barbarian.raging": 2, "barbarian.berserker.frenzy": 9}`. d20 2,9 -> 9+6=15 hits; weapon 4+5+3; Frenzy 3+6.
- EXPECTED_2: `23` (12+2+9, no defences).
- EXPECTED_3: `{"engine.attack": 5, "barbarian.raging": 2}`. Not the "first target you hit on your turn"; 1+1+3.
- EXPECTED_4: `{"engine.attack": 5, "barbarian.raging": 2}`. Foes' turn, so not "on your turn"; Advantage still lasts (2,9).
- EXPECTED_5: `{"engine.attack": 5, "barbarian.raging": 2, "barbarian.berserker.frenzy": 2}`. Own next turn: Reckless decided again, Rage still active; weapon 1+1+3, Frenzy 1+1.
- EXPECTED_6: `Outcome.CRITICAL_HIT`. Advantage 3,20 keeps the natural 20.
- EXPECTED_7: `{"engine.attack": 7, "barbarian.raging": 2, "barbarian.berserker.frenzy": 8}`. XPHB "Critical Hits" doubles dice: weapon 4d6 (1,1,1,1)+3; Frenzy 4d6 (2,2,2,2); flat Rage not doubled.
- EXPECTED_8: `{"engine.attack": 5, "barbarian.raging": 3, "barbarian.berserker.frenzy": 6}`. Level 9: PB +4 (8+7=15 hits), Rage +3, so Frenzy 3d6 = 1+2+3; weapon 1+1+3.
- EXPECTED_9: `Outcome.MISS`. 8+6=14 < 15; the hero has no mastery, so no Graze.
- EXPECTED_10: `{"engine.attack": 5, "barbarian.raging": 2, "barbarian.berserker.frenzy": 9}`. A miss does not spend "first target you hit"; 1+1+3, Frenzy 3+6.
- EXPECTED_11: `{"engine.attack": 9}`. Rapier is Finesse, Dex used (+4): one d20 8+7=15 hits, 1d8=5, +4. Not Strength: no Advantage, Rage or Frenzy.
- EXPECTED_12: `{"engine.attack": 5, "barbarian.raging": 2, "barbarian.berserker.frenzy": 9}`. Reckless is decided at the first attack roll of the turn (the rapier's; the quote does not require that roll to use Strength), so the greatsword has Advantage (2,9). It is the first hit "with a Strength-based attack"; 1+1+3, Frenzy 3+6. An implementation offering Reckless only on a Strength first roll would differ; the quoted text does not support that.
- EXPECTED_13: `11`. All 23 is Slashing; XPHB "Resistance" halves, rounded down.
- EXPECTED_14: `{"engine.attack": 5, "barbarian.raging": 2}`. Reckless declined: one d20 9+6=15; no Frenzy.
- EXPECTED_15: `{"engine.attack": 5}`. No Rage: no Rage Damage, no Frenzy.
- EXPECTED_16: `{"engine.attack": 5, "barbarian.raging": 2}`. Reckless was used (first roll, the miss) while Rage was not active, so "If you use Reckless Attack while your Rage is active" is not met, though Advantage persists and Rage Damage applies. This reads "use" as the moment of deciding.
- EXPECTED_17: `"barbarian.berserker.frenzy"` (the feature id in the quote file header).

## Instinctive pounce

Speed 30, so up to 15 ft (3 squares). The enemy is 25 ft away. Reach 5 ft.

- EXPECTED_1: `None`. The Rage command is chosen.
- EXPECTED_2: `"barbarian.rage"` (`Rage.ID`).
- EXPECTED_3: `10`. 3 squares toward the enemy, cell 0 to 3, leaving 2 squares between anchors.
- EXPECTED_4: `30`. The half-Speed move is part of the Bonus Action and does not spend the turn's movement.
- EXPECTED_5: `None`. The Rage is active.
- EXPECTED_6: `False`. The Bonus Action is spent.
- EXPECTED_7: `1`. The move leaves the watcher's reach once, and the quote gives no exemption from Opportunity Attacks (XPHB "Opportunity Attacks").
- EXPECTED_8: `25` (both `hold` and omitted, whose default is `hold`).
- EXPECTED_9: `None` (both). The Rage is still entered.
- EXPECTED_10: `25`. The second Bonus Action is taken while already raging, so it extends the Rage and does not enter it (XPHB 51 "Take a Bonus Action to extend your Rage"). The pounce is only "the Bonus Action you take to enter your Rage", and the first entry held.
- EXPECTED_11: `25`. `Planted` is taken to be Steady Aim's "your Speed is 0 until the end of the current turn" (XPHB "Steady Aim"). Half of 0 is 0. I did not read its module.

## Mindless rage

- EXPECTED_1: `None` (both cases). "Immunity to the Charmed and Frightened conditions while your Rage is active": the application does not land, and `EffectStore.apply` returns `None` for that.
- EXPECTED_2: `frozenset()` (both cases). The immunity keeps it off, and Raging is no condition.
- EXPECTED_3: `None`. The Rage is active (Bonus Action handed over).
- EXPECTED_4: `{Condition.CHARMED}` for the Charmed case, `{Condition.FRIGHTENED}` for the Frightened case. With the Rage removed, "while your Rage is active" no longer holds.
- EXPECTED_5: `{Condition.FRIGHTENED, Condition.CHARMED, Condition.POISONED}`. No Rage yet, so no immunity.
- EXPECTED_6: `{Condition.POISONED}`. "If you're Charmed or Frightened when you enter your Rage, the condition ends on you": both Frightened applications and Charmed end. Poisoned is not named.
- EXPECTED_7: `{Condition.POISONED}`. There is no immunity to Poisoned.

## Primal knowledge

STR +3, proficiency +3 (Perception only), DC 10. Results are `(succeeded, total)`. All values are under the CHECK-ABILITY approximation: the check takes the STR modifier and Rage's Advantage.

- EXPECTED_1: `(True, <the case's total>)`: acrobatics (True, 14), intimidation (True, 14), perception (True, 17), stealth (True, 14), survival (True, 14).
- EXPECTED_2: `True`. Both faces are used (Advantage).
- EXPECTED_3: `14` (acrobatics: max(4, 11) + 3).
- EXPECTED_4: `14` (intimidation).
- EXPECTED_5: `17` (perception: 11 + 3 + 3).
- EXPECTED_6: `14` (stealth).
- EXPECTED_7: `14` (survival).
- EXPECTED_8: `(True, 11)`. Insight is not listed: WIS +0, one die.
- EXPECTED_9: `(True, 14)`. Already a Strength check: Rage's Advantage, STR +3 once.
- EXPECTED_10: `None`. The Rage is active.
- EXPECTED_11: `(True, 11)` (both owners). No Rage, so no channelling: WIS +0.
- EXPECTED_12: **unsettled** from the quote. "You can make it as a Strength check" is optional, and no rule quoted says when it is declined. The one-face script only fits declining it (DEX 18: 11 + 4 = `(True, 15)`). Using it would draw two dice with Rage's Advantage at +3, which is the better play on average. So a "decline when the own modifier is higher" rule is a policy choice that neither the quote nor the APPROXIMATED entry states.

## Rage of the wilds

Note: EXPECTED_2, 5, 14, 15, 20 and 21 are script inputs (the `animal` passed in), not rules results. No rule fixes them; the value given is the reading that fits the surrounding test.

- EXPECTED_1: the id of the action asked for, i.e. the chosen command's `ID` (`command.ID`). `take` is called with both `Rage.ID` and `RageOfTheWilds.ID`, so no single literal fits. This is a harness inference.
- EXPECTED_2: **unsettled (input)**, inferred `'bear'`. Test 1 reads the resistance table, and the EXPECTED_3 below assumes Bear.
- EXPECTED_3 (Bear, 9 damage of each type): acid 4, bludgeoning 4, cold 4, fire 4, **force 9**, lightning 4, **necrotic 9**, piercing 4, poison 4, **psychic 9**, **radiant 9**, slashing 4, thunder 4.
  - Bear quote: Resistance to all but Force, Necrotic, Psychic and Radiant. XPHB "Resistance": halve, round down; B/P/S from both Rage and Bear counts once.
  - **Hazard:** the hero has 60 hp, is not a player character, and the running total is 64 after radiant, so they die there (XPHB "Dropping to 0 Hit Points"). Slashing 4 and thunder 4 assume the Rage is still on the dead creature. If it ends on death, both are 9. The quotes do not settle this.
- EXPECTED_4: 9. The Incapacitated condition ends the Rage (Raging quote, "Duration"), so Bear's Resistance is gone.
- EXPECTED_5: **unsettled (input)**, `'eagle'` or `'wolf'` (to show Bear does not carry over). `'bear'` would change EXPECTED_6 to 4.
- EXPECTED_6: 9 (eagle or wolf give no Fire Resistance).
- EXPECTED_7: 4 (Rage's own B/P/S Resistance, 9 // 2).
- EXPECTED_8: the `feet` parameter: 60 for eagle (Speed 30 plus Dash 30), 30 for bear.
- EXPECTED_9: eagle `True`, bear `False` (i.e. `animal == 'eagle'`). Eagle quote: Disengage and Dash as part of the Rage's Bonus Action.
- EXPECTED_10: 1 for both (the Action is untouched).
- EXPECTED_11: `False` for both (the Bonus Action was spent entering Rage).
- EXPECTED_12: 60.
- EXPECTED_13: 30.
- EXPECTED_14: **unsettled (input)**, `'eagle'`. The refusal comes from the spent Bonus Action.
- EXPECTED_15: **unsettled (input)**, `'eagle'` ("the Bonus Action is the eagle's").
- EXPECTED_16: 60 (30 plus Dash 30).
- EXPECTED_17: `True`.
- EXPECTED_18: `False`.
- EXPECTED_19: 2. Level 3 has 3 Rages (TABLES), one was spent entering, and the Eagle's Bonus Action spends none.
- EXPECTED_20: **unsettled (input)**, `'eagle'`. It is refused because the Rage has ended.
- EXPECTED_21: **unsettled (input)**. It should be the parametrised `animal` (bear, wolf); `'eagle'` as a `with:` value would test something else, namely whether the entered option rather than the entry's choice gates the command. Either way the command is refused.
- EXPECTED_22: `Outcome.MISS`. d20 8 + 3 Str + 3 proficiency = 14 against AC 15.
- EXPECTED_23: 8. Wolf gives the ally Advantage (the foe is 5 ft from the hero). d20s 2 and 9, take 9, total 15, hit. Longsword die 5 + 3 = 8.
- EXPECTED_24: 12. d20s 2 and 20, critical. Dice 4 + 5 (XPHB "Critical Hits") + 3 = 12.
- EXPECTED_25: `Outcome.MISS`. The Rage has ended, so there is one d20: 14 against 15.
- EXPECTED_26: `Outcome.MISS`. "Your allies" excludes the hero, so one d20: 9 + 3 + 2 (level 3) = 14 against 15.
- EXPECTED_27: `Outcome.MISS`. The foe gets no Advantage: 8 + 6 = 14 against 15.
- EXPECTED_28: 10. From (0,0) to (2,1) the larger gap is 2 squares.
- EXPECTED_29: `Outcome.MISS`. The foe is 10 ft from the hero, so no Advantage: 14 against 15.
- EXPECTED_30: **unsettled**. The quote does not say how one profile covers three options, or which `duration` to declare. The test imports suggest the Bear half:
  `Perturbation(damage_taken=Resistance(frozenset(DamageType) - {DamageType.FORCE, DamageType.NECROTIC, DamageType.PSYCHIC, DamageType.RADIANT}), duration=Duration.minutes(10))`
  - `targets` stays at the default `"self"`.
  - `minutes(10)` comes from "up to 10 minutes" read as `duration`'s "at most". An until-end-of-next-turn reading is the other candidate, or no duration at all.

## Reckless attack

Hero: STR 16 (+3), PB +3 (level 5), so +6 to hit and +3 damage with a Greatsword; AC 15. Foe: STR 10, Longsword +3 to hit, 1d8+0; AC 15. No mastery feature is attached, so there is no Graze, Sap or Vex. Advantage takes the higher of 2d20 (XPHB "Advantage").

- EXPECTED_1: **12**. Decided on the first roll of the Hero's turn. d20 [2,9]→9, 15 hits; 4+5+3.
- EXPECTED_2: **5**. Advantage lasts ([9,2]→9, hit); 1+1+3.
- EXPECTED_3: **5**. Foe's turn in round 1 is still before the Hero's next turn; [2,9]→9, hit; 1+1+3.
- EXPECTED_4: **unsettled literal** (`None` or `False`). The rule settles the meaning: not reckless, since it ended at the start of the Hero's turn. The literal depends on what `Reckless.of` returns, which is not in any file I may read (`None` if `Reckless | None`, `False` if bool).
- EXPECTED_5: **5**. Declined and expired: single d20 9, 15 hits; 1+1+3.
- EXPECTED_6: **Outcome.MISS**. No Reckless yet; 11+3=14 < 15.
- EXPECTED_7: **6**. The Hero's [2,8] turns it on even though that attack misses (14). Foe [2,12]→12, 15 hits; 6+0.
- EXPECTED_8: **6**. End of the Foe's turn is still before the Hero's next turn.
- EXPECTED_9: **6**. Expired at the start of the Hero's turn: single d20 12, 15 hits; 6.
- EXPECTED_10: **Outcome.CRITICAL_HIT**. [3,20]→20 (XPHB "Rolling 20 or 1").
- EXPECTED_11: **11**. XPHB "Critical Hits": 4d6 = 2+2+2+2 = 8, +3.
- EXPECTED_12: **Outcome.MISS**. Declined: 8+6=14.
- EXPECTED_13: **5**. The choice exists only on the turn's first attack roll, so there is no Advantage: 9 hits; 1+1+3.
- EXPECTED_14: **unsettled literal**, as for EXPECTED_4. Meaning: not reckless.
- EXPECTED_15: **5**. New turn, first roll, taken: [2,9]→9; 1+1+3.
- EXPECTED_16: **5**. Not the Hero's turn, so no decision: single d20 9 hits; 1+1+3.
- EXPECTED_17: **unsettled literal**, as for EXPECTED_4. Meaning: not reckless.
- EXPECTED_18: **5**. First roll on the Hero's turn: [2,9]→9; 1+1+3.
- EXPECTED_19: **9**. Rapier uses DEX +4 (XPHB "Finesse"; the engine takes the better modifier), so no Advantage: 8+7=15 hits; 5+4.
- EXPECTED_20: **9**. Same working.
- EXPECTED_21: **5**. The quote lets the choice be made on any first attack roll, a DEX one included. It was made on the first Rapier roll, so the STR Greatsword attack has Advantage: [2,9]→9, +6=15; 1+1+3.
- EXPECTED_22: **6**. Attacks against the Hero have Advantage whatever ability the Hero used: [2,12]→12, 15 hits; 6.
- EXPECTED_23: **None**. The feature declares a buff profile.
- EXPECTED_24: **`Perturbation(advantage=True, advantage_against=True, duration=Duration.until_start_of_next_turn_of(HERO))`**. `targets="self"` and the other fields keep their defaults. The vocabulary cannot say "using Strength", so `advantage=True` is unrestricted.

## Relentless rage

Setup: Barbarian 11, max HP 60, Con 10, no save proficiencies (fixture), so the Con save is the d20 face + 0. Raging resists B/P/S only, so Fire lands in full. Success HP = 2 x 11 = 22.

- EXPECTED_1: `22`. 60 Fire leaves 0 HP, overflow 0 (not dead outright, XPHB "Instant Death"). Face 10 vs DC 10 succeeds (XPHB "Saving Throws": equal succeeds).
- EXPECTED_2: `True`. The one scripted face (10) is used by the save.
- EXPECTED_3: `True`. HP never stays at 0, no Unconscious/Incapacitated, so the Rage holds.
- EXPECTED_4: empty set, `frozenset()` (no conditions). Note: the blind line compares with `is`. The value is settled, but `is frozenset()` is False for a fresh empty frozenset on this Python (3.13), so identity depends on which object the author compared against. Prefer `==`.
- EXPECTED_5: `0`. Face 9 < DC 10 fails.
- EXPECTED_6: `True`. Player character, overflow 0 < 60: Unconscious (XPHB "Falling Unconscious").
- EXPECTED_7: `False`. Unconscious includes Incapacitated (XPHB "Unconscious"), and the Raging quote ends Rage on Incapacitated.
- EXPECTED_8: `22`. First drop: face 10 vs DC 10 succeeds. Second (22 damage, overflow 0): face 15 vs DC 15 succeeds.
- EXPECTED_9: `0`. Third drop: DC 20, face 19 fails.
- EXPECTED_10: `True`. Faces 10, 15, 19 all used.
- EXPECTED_11 (SHORT_REST): `22`. Faces 10 (DC 10), 15 (DC 15), rest resets DC to 10, then face 10 vs DC 10 succeeds.
- EXPECTED_11 (LONG_REST): `22`. Same.
- EXPECTED_12 (SHORT_REST): `0`. DC is now 15 (first use after the reset raised it), face 14 fails.
- EXPECTED_12 (LONG_REST): `0`. Same.
- EXPECTED_13: `True`. 120 - 60 = overflow 60 >= max HP 60: dies outright (XPHB "Instant Death"). No save.
- EXPECTED_14: `22`. 119 damage gives overflow 59 < 60, face 10 vs DC 10 succeeds.
- EXPECTED_15: `0`. No Rage active, so no save; the hero drops (no faces scripted).
- EXPECTED_16: **unsettled**. `Endures` already prevents the drop at 1 HP (`prevent` default). The quote ("If you drop to 0 Hit Points ... you can make") does not say whether the save is still offered once another effect has kept the creature up. If it is still offered and taken: face 10 succeeds and HP is `22` (the engine's `prevent`: "of several, the most stands"). If it counts as not having dropped, or is declined: `1`.
- EXPECTED_17: **unsettled**, same question. Save rolled: `True`; not rolled: `False`. The engine's "most stands" rule leans to 22/True, but it does not say that this feature rolls.

## Retaliation

Setup: hero STR +3, level 10 (PB +4), AC 15; foe STR +0, PB +3, AC 15, 60 hp, adjacent unless stated. A foe strike `[12, 6]` with a longsword: 12+3 = 15 hits, 6 Slashing. Greatsword is unmastered and there is no Rage. No APPROXIMATED entries.

- EXPECTED_1 = `(54, 48)`: hero 60-6. Quoted Reaction: 8+3+4 = 15 hits AC 15; 4+5+3 = 12.
- EXPECTED_2 = `True`: the faces 8, 4, 5 are all used by that attack.
- EXPECTED_3 = `False`: the quote's "take a Reaction", now spent.
- EXPECTED_4 = `(48, 48)`: hero 54-6. One Reaction until the start of your next turn (XPHB "Reactions"), so no second attack.
- EXPECTED_5 = `49`: natural 20 is a Critical Hit (XPHB "Critical Hits"); 2+2+2+2+3 = 11.
- EXPECTED_6 = `48`: the quote's "take damage from a creature" does not require an attack. Fire from the adjacent foe triggers it; 8, 4, 5 give 12.
- EXPECTED_7 = `True`: 11+3 = 14 misses, no damage taken, no trigger.
- EXPECTED_8 = `True`: "you can"; the policy declines.
- EXPECTED_9 = `True`: no damage is taken. The foe has STR 10 with a Heavy halberd (XPHB "Heavy": Disadvantage), so `[12, 6]` is two d20s, keeps 6, and 9 misses.
- EXPECTED_10 = `60`: same case, no Retaliation.
  - **Test defect:** the halberd case never exercises "within 5 feet". The miss alone gives 9 and 10, even with no distance check. To test reach, the foe needs STR >= 13 or a non-Heavy reach weapon, and then a damage die (e.g. STR 13 and `[12, 6]`: 12+1+3 hits).
- EXPECTED_11 = `True`: no creature dealt the damage.
- EXPECTED_12 = `56`, both cases (LONGBOW and None): no melee weapon in hand, so an Unarmed Strike (quote; XPHB "Unarmed Strike": 1 + STR). 8+3+4 = 15 hits; 1+3 = 4.
- EXPECTED_13 = `(0, 60)`: 6 damage drops the hero to 0. At 0 hp the hero is dead or Unconscious, so cannot take a Reaction (XPHB "Dropping to 0 Hit Points", "Incapacitated").
- EXPECTED_14 = `60`: Incapacitated bars Reactions (XPHB "Incapacitated").

## Unarmored defense

DEX +2, CON +3.

- EXPECTED_1: `15`. 10 + 2 + 3.
- EXPECTED_2: `17`. A Shield is allowed and adds +2 (XPHB "Shield").
- EXPECTED_3: the same value as the case's `armour_class`: leather `13`, breastplate `16`, plate `18`, natural 13 `15` (see EXPECTED_7).
- EXPECTED_4: `13`. Leather is worn armor: 11 + 2.
- EXPECTED_5: `16`. Breastplate: 14 + 2 (Medium cap).
- EXPECTED_6: `18`. Plate.
- EXPECTED_7: `15`. Natural armor is not armor being worn, so "aren't wearing any armor" holds. Of two base AC calculations (13 or 15) the creature uses the higher one of its choice (XPHB "Armor Class"). No APPROXIMATED entry is declared. Caveat: `Armour.natural` shares the Heavy shape and is documented as a monster's printed AC, so an implementation that reads shape would give 13. By the quote that would be an undeclared approximation.
- EXPECTED_8: `Outcome.MISS`. 7 + 7 (STR +4, proficiency +3) = 14 against AC 15.
- EXPECTED_9: `Outcome.HIT`. 8 + 7 = 15.

## Vitality of the tree

Rage Damage is +2 at level 3 (2d6) and +3 at level 9 (3d6). Temp HP do not stack (XPHB "Temporary Hit Points": keep the old or take the new). Turns 2 and 3 assume the policy's `Rage.ID` entry extends the Rage by Bonus Action (XPHB "Rage", Duration).

- EXPECTED_1: the case's `has`, so 3 / 9 / 5 for the three cases below.
- EXPECTED_2: **3**. Vitality Surge: temp HP equal to Barbarian level 3, from 0.
- EXPECTED_3: **9**. Level 9, from 0.
- EXPECTED_4: **5**. 5 held beats 3 new, so the 5 are kept (XPHB "Temporary Hit Points").
- EXPECTED_5: **0**. Life-Giving Force acts only at the start of your turn; entering Rage gives the ally nothing.
- EXPECTED_6: **9**. Turn 2 start, ally at 10 ft: 2d6 = 4+5.
- EXPECTED_7: **12**. Turn 3 start: 2d6 = 6+6 = 12, which replaces 9.
- EXPECTED_8: **7**. Level 9: 3d6 = 1+2+4.
- EXPECTED_9: **(4, 60)**. 4+5 = 9 temp; 5 Fire comes off temp HP first (Rage resistance is the Barbarian's and isn't Fire anyway).
- EXPECTED_10: **(0, 60)**. Turn 3 start rolls 1+1 = 2 (the gate is the bound APL, not `Idle`), and 4 are kept. `Idle` does not extend, so the Rage ends at the end of turn 3 and the remaining Life-Giving Force temp HP vanish.
- EXPECTED_11: **3**. The hero's Vitality Surge temp HP are untouched. "These" in the vanish sentence sits in the Life-Giving Force paragraph, so it does not cover the Surge's.
- EXPECTED_12: **0**. Incapacitated ends the Rage early, so the ally's 9 vanish.
- EXPECTED_13: **12**. 12 from another source replaces the 9. Those are not "these", so they survive the Rage ending.
- EXPECTED_14: **9**. The ally holds 9 from elsewhere and the roll is 4+5 = 9. On a tie the recipient chooses (XPHB "Temporary Hit Points"). Keeping the old, non-vanishing ones is the sensible choice and is what `grant_temp_hp` does (it replaces only if the new amount is larger). Choosing the new ones would give 0.
- EXPECTED_15: **6**. The first Incapacitated ends the Rage (the 9 vanish), and removing it does not restore the Rage. 6 is then granted from elsewhere. At turn 3 start no Rage is active, so there is no roll. A Rage re-entered later that turn, and then ended, does not touch the 6.
- EXPECTED_16: **0** in all three cases:
  - `cell: 3`: the ally is 15 ft away, beyond "within 10 feet".
  - `raging: False`: "while your Rage is active" fails, and `Idle` enters no Rage.
  - `wants: False`: "you can choose" is declined, since no APL entry means off.

## Warrior of the gods

Fixture: max HP 60 (`creature` default); d12 faces are 1-12.

- EXPECTED_1: `False`. "As a Bonus Action" spends it.
- EXPECTED_2: `1`. A Bonus Action leaves the action (XPHB "Bonus Actions"); `turn_started` gives 1.
- EXPECTED_3: the parametrised `dice`: 4, 4, 5, 5, 6, 6, 7, 7 (cases below).
- EXPECTED_4 (level 3): `4`. "pool of four d12s".
- EXPECTED_5 (level 5): `4`.
- EXPECTED_6 (level 6): `5`. "levels 6 (5 dice)".
- EXPECTED_7 (level 11): `5`.
- EXPECTED_8 (level 12): `6`. "12 (6 dice)".
- EXPECTED_9 (level 16): `6`.
- EXPECTED_10 (level 17): `7`. "17 (7 dice)".
- EXPECTED_11 (level 20): `7`.
- EXPECTED_12: **unsettled**. A free scripted d12 face, f1; the rules do not pick it. One face, since `dice` defaults to 1.
- EXPECTED_13: `(10 + f1, 3)`. "regain ... equal to the roll's total"; 4 dice less 1; under the 60 cap.
- EXPECTED_14, EXPECTED_15: **unsettled**. Free d12 faces a and b.
- EXPECTED_16: `'2'`. Two faces are scripted, so two dice are expended.
- EXPECTED_17: `(10 + f1 + a + b, 1)`. At most 46, so no cap.
- EXPECTED_18 to EXPECTED_21: **unsettled**. Free d12 faces g1..g4.
- EXPECTED_22: `'4'`. Four faces: the whole level 5 pool.
- EXPECTED_23: `(10 + g1 + g2 + g3 + g4, 0)`. At most 58, so no cap.
- EXPECTED_24: `False`. No dice left to expend, so nothing is offered or chosen.
- EXPECTED_25: `0`. Dice return only "when you finish a Long Rest".
- EXPECTED_26: `4`. "regains all expended dice" at level 5.
- EXPECTED_27: **unsettled**. Free d12 face h; likely chosen above 5 to test the cap.
- EXPECTED_28: `(min(55 + h, 60), 3)`, which is `(60, 3)` if h >= 5. Healing cannot exceed the Hit Point maximum (XPHB "Healing").

## Zealous presence

Base numbers: ally and foe +6 to hit (Str +3, PB +3), 1d8+3, vs AC 15. Hero +7 (level 10, PB +4). XPHB "Advantage": two d20s, take the higher.

- EXPECTED_1: `Outcome.MISS`. No cry yet: 8+6 = 14 < 15.
- EXPECTED_2: `True`. Use unexpended and Bonus Action free.
- EXPECTED_3: `False`. "As a Bonus Action".
- EXPECTED_4: `8`. Advantage (2, 9): 9+6 = 15 hits; d8 = 5, +3.
- EXPECTED_5: `12`. Advantage (20, 2): Critical Hit; 2d8 = 4+5, +3 (XPHB "Critical Hits").
- EXPECTED_6: `Outcome.MISS`. "other creatures": hero has no Advantage, one d20: 7+7 = 14.
- EXPECTED_7: `Outcome.MISS`. Attacks against an ally are unchanged; foe 8+6 = 14, one die.
- EXPECTED_8: `13`. "Advantage on ... saving throws": (4, 13) gives 13, Wis +0, no proficiency.
- EXPECTED_9: `True`. A Concentration check is a Constitution saving throw (XPHB "Concentration").
- EXPECTED_10: `(1, 0)`. A Death Saving Throw is a saving throw (XPHB "Death Saving Throws"): (3, 12) gives 12 >= 10, one success.
- EXPECTED_11: `Outcome.MISS`. Still active on LATER's turn: (2, 8) gives 8+6 = 14 < 15.
- EXPECTED_12: `Outcome.MISS`. Ended at the start of hero's round-2 turn: one d20, 8+6 = 14.
- EXPECTED_13:
  - cell 12 (60 ft, within): `8`. (2, 9) gives 15, hit; d8 = 5, +3.
  - cell 13 (65 ft, outside): `8`. One d20 = 9, 15, hit; d8 = 5, +3.
- EXPECTED_14: `1`. One cry gives one Emboldened effect on the ally (assumes one effect carries both attacks and saves, as the single `Emboldened` declaration indicates).
- EXPECTED_15: `[1, 1, 1, 1, 1, 1, 1, 1, 1, 0]`. "Up to ten"; PARAMS "the first ten within 60 feet". Seating order: Ally, then Ally 3..11 make ten (all within 60 ft); Ally 12 is the eleventh.
- EXPECTED_16: `8`. "creatures of your choice": `enemies` emboldens the foe: (2, 9) gives 15, hit; 5+3.
- EXPECTED_17: `Outcome.MISS`. Ally not chosen: one d20, 8+6 = 14.
- EXPECTED_18: `False`. Nothing to restore: the use is unexpended.
- EXPECTED_19: `True`.
- EXPECTED_20: `False`. Use expended (the Bonus Action was refreshed by `turn_started`).
- EXPECTED_21: `True`. "expend a use of your Rage ... to restore your use".
- EXPECTED_22: `1`. "no action required": the Action from `turn_started` is intact.
- EXPECTED_23: `True`. Bonus Action intact, same clause.
- EXPECTED_24: `3`. Level 10 has 4 Rages (TABLES), minus 1.
- EXPECTED_25: `False`. Already restored, nothing to restore.
- EXPECTED_26: `True`.
- EXPECTED_27: `False`. Three more Rages spent leaves 0.
- EXPECTED_28: `False`. A Short Rest returns one Rage (XPHB 51) but not the cry ("until you finish a Long Rest"); no restore is taken, only CRY.
- EXPECTED_29: `True`. Long Rest.
- EXPECTED_30: **partly unsettled**. Best derivation: `Perturbation(advantage=True, targets="allies", max_targets=10, duration=Duration.until_start_of_next_turn_of(HERO))` (HERO = `hero.initiative`), everything else default (no save, repeat or concentration).
  - Settled by the quote: `advantage=True`, `max_targets=10`. The vocabulary has no key for Advantage on saves (`target_save` is a quantity), so nothing for saves.
  - Turns on encoding: `duration` ("until the start of your next turn" matches that constructor, but `Duration.rounds(1)` expresses the same on own turn), and `targets` string (`"allies"` from the PARAMS default).
