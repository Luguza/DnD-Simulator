# The derivers' workings — w4h

The table they belong to is in [`docs/decisions.md`](../decisions.md) § w4h. Four derivers, given the quotes, the
declared gaps and parameters, and the shared fixtures under `tests/`. `test_species_halfling_luck.py`'s EXPECTED_13 was
changed on what its deriver says of it: the caveat is theirs, and the golden now rolls the 1 again.

Method: derived blind. The key, other tests, feature code, docs and git log were not read, and no project code was run.
Notation: PB = Proficiency Bonus, "adv" = a clause of the quote.

## test_species_aasimar_celestial_resistance
Rule: "Resistance to Necrotic damage and Radiant damage"; XPHB "Resistance" (halve, round down). Hero has 60 HP and takes 15.
- EXPECTED_1 = `left` (the parameter of each case; see 2-4).
- EXPECTED_2 (Necrotic) = 53: 15 // 2 = 7, 60 - 7.
- EXPECTED_3 (Radiant) = 53: same.
- EXPECTED_4 (Fire) = 45: not resisted, 60 - 15.
- EXPECTED_5 = `Perturbation(damage_taken=Resistance(frozenset({DamageType.NECROTIC, DamageType.RADIANT})))`. Targets is "self", and there is no save. The quote gives no duration because the trait is permanent, so duration stays None.

## test_species_aasimar_celestial_revelation
Common set-up:
- Level 5, so PB is +3. Strength 18 is +4 and Charisma 14 is +2.
- The longsword attacks at +7 against AC 15. d20 8 gives 15 and hits; d20 7 gives 14 and misses.
- A hit with a 4 on the damage die is 4 + 4 = 8 Slashing. The extra damage is a flat 3, dealt once per own turn.
- The foe has 60 HP, AC 15 and Charisma 10 (+0 to the save).

Values:
- EXPECTED_1 = True: level 5 >= 3, Bonus Action and use both available. The scripted 20 is the one foe's Charisma save, for Necrotic Shroud only.
- EXPECTED_2 = True: same, for Inner Radiance. It is flat damage with no save, so nothing is rolled.
- EXPECTED_3 = True: transformed.
- EXPECTED_4 = False: "as a Bonus Action", now spent.
- EXPECTED_5 = False: "can't do so again until you finish a Long Rest"; a Short Rest does not restore it.
- EXPECTED_6 = script input: an option that rolls nothing, since the script is empty. `'heavenly_wings'` or `'inner_radiance'` fits. `'necrotic_shroud'` does not, because the foe within 10 feet would roll a save. The Long Rest restores the use and round 2 gives a fresh Bonus Action.
- EXPECTED_7 = `left` (the parameter; see 8-12).
- EXPECTED_8 (Wings, resists Radiant) = 51: 8 Slashing + 3 // 2 = 1 Radiant, 60 - 9.
- EXPECTED_9 (Wings, resists Necrotic) = 49: the extra is Radiant and not resisted, 60 - 8 - 3.
- EXPECTED_10 (Inner Radiance, resists Radiant) = 51: the extra is Radiant, 3 // 2 = 1. No turn ends, so there is no burn.
- EXPECTED_11 (Shroud, resists Necrotic) = 51: the extra is Necrotic, 3 // 2 = 1.
- EXPECTED_12 (Shroud, resists Radiant) = 49: the extra is Necrotic and not resisted.
- EXPECTED_13 = 44: 20 is a Critical Hit (XPHB "Critical Hit": only dice double). 4 + 5 + 4 = 13 Slashing, plus the extra 3, which is a flat bonus and not doubled. 60 - 16.
- EXPECTED_14 = 41: the 7 misses and spends nothing. The first hit deals 8 + 3 = 11, and the second deals 8 ("Once on each of your turns"). 60 - 19.
- EXPECTED_15 = 33: on the foe's turn there is no extra ("on each of your turns"). 41 - 8.
- EXPECTED_16 = 22: on the hero's turn in round 2 the extra is back. 33 - 11.
- EXPECTED_17 = 60: Immunity to Slashing means the attack deals no damage. The extra needs "when you deal damage to it", so there is none. Consistent with the APPROXIMATED entry (the extra follows damage known to have been dealt).
- EXPECTED_18 = 52: not transformed, 60 - 8.
- EXPECTED_19 = 30: "Fly Speed equal to your Speed"; the stat block's Speed defaults to 30.
- EXPECTED_20 = 0: neither option gives a Fly Speed, and the engine reads 0 for none.
- EXPECTED_21 = (57, 57, 60, 60), for foe, ally, out, hero.
  - At the end of the hero's turn, each creature within 10 feet takes 3 Radiant.
  - The foe at 5 feet and the ally at 10 feet are caught (PARAM: it burns allies too). Out, at 15 feet, is not.
  - The hero's own 60 rests on reading "each creature within 10 feet of you" as other creatures. The quote does not say so outright. It is the usual reading (XPHB "Emanation" likewise leaves out its origin), and `Creature.within` is documented as every *other* creature. The first three numbers do not depend on it.
- EXPECTED_22 = 57: the foe's turn ends, not one of "your turns".
- EXPECTED_23 = (54, 54): the end of the hero's second turn, 3 more each.
- EXPECTED_24 = `afraid` (the parameter; see 25-26).
- EXPECTED_25 (d20 12) = True: the DC is 8 + 2 + 3 = 13, and 12 + 0 fails. The option defaults to necrotic_shroud.
- EXPECTED_26 (d20 13) = False: 13 meets the DC.
- EXPECTED_27 = [True, True, False, False], for Foe, Near, Out, Ally. Foe (5 feet) and Near (10 feet) each roll a 1 and fail. Out is at 15 feet. The ally is excluded ("Creatures other than your allies"). Exactly two saves fit the two faces.
- EXPECTED_28 = True: "until the end of your next turn". Applied on the hero's turn in round 1, it still holds at the start of round 2.
- EXPECTED_29 = False: the hero's round 2 turn has ended.
- EXPECTED_30 = True: 1 minute is 10 rounds, begun on the hero's turn in round 1, so it still runs at the end of the round 10 turn.
- EXPECTED_31 = False: ten full rounds are over at the start of the hero's turn in round 11 (`Duration.minutes(1)`: ends before that start's handlers).
- EXPECTED_32 = False: there is no transformation to end yet.
- EXPECTED_33 = True: "or until you end it".
- EXPECTED_34 = False: it has ended.
- EXPECTED_35 = True: "no action required", and transforming cost only the Bonus Action, so the Action is unspent.
- EXPECTED_36 = `Perturbation(their_disadvantage=True, targets="enemies.within(10)", duration=Duration.until_end_of_next_turn_of(HERO), save=Save(Ability.CHARISMA, 13))`.
  - XPHB "Frightened" gives Disadvantage on attack rolls while the source is in sight.
  - The DC is 8 + 2 + 3 = 13. HERO is `hero.initiative`.
  - There is no repeat save, no max_targets, no Concentration and no ending on damage.
  - The content is settled. The exact spelling of `targets` is a path of the policy language that the rule does not fix; `enemies.within(10)` is the schema's form for it.

## test_species_aasimar_healing_hands
Common set-up:
- Monk at level 5, so PB is 3 and the trait rolls 3d4. Everyone has a maximum of 60 HP. The ally has 40 HP and stands 5 feet away unless stated.
- There is one use per Long Rest. Defaults: patient = allies, down = True, own = last.

Values:
- EXPECTED_1 = script input: exactly three d4 faces, each 1-4 (for instance [1, 3, 4]). The individual faces are not derivable.
- EXPECTED_2 = (40 + the sum of EXPECTED_1, 0): with [1, 3, 4] it is (48, 0). The sum must be 3 to 12. The one use is spent.
- EXPECTED_3 = False: "As a Magic action" spends the Action.
- EXPECTED_4 = True: the Bonus Action is untouched.
- EXPECTED_5 = 50: level 9 has PB 4, so 4d4 = 1 + 3 + 4 + 2 = 10, 40 + 10.
- EXPECTED_6 = False: a new turn, but the use is spent.
- EXPECTED_7 = False: a Short Rest does not restore it.
- EXPECTED_8 = script input: three d4 faces again; the Long Rest restores the use, and the Action is fresh.
- EXPECTED_9 = 43 + the sum of EXPECTED_8 (40 + 1 + 1 + 1 = 43 after the first healing): with [1, 1, 1] it is 46, with [1, 3, 4] it is 51.
- EXPECTED_10 = (`hero_hp`, `ally_hp`) (the parameters; see 11-16).
- EXPECTED_11, EXPECTED_12 (own first) = 28, 40: the hero, at 20, heals itself for 1 + 3 + 4 = 8.
- EXPECTED_13, EXPECTED_14 (own last) = 20, 48: the ally lacks hit points and comes first.
- EXPECTED_15, EXPECTED_16 (own never) = 20, 48: only the ally can be chosen.
- EXPECTED_17 = True: 60 Force takes the ally from 60 to 0. It is a player character with no damage left over, so it is Unconscious, not dead (XPHB "Dropping to 0 Hit Points").
- EXPECTED_18 = 3: PARAM down = True puts an ally at 0 before all others, even with own = first. 0 + 1 + 1 + 1.
- EXPECTED_19 = False: regaining any hit points ends the Unconscious condition (XPHB, same section).
- EXPECTED_20 = False: the ally is 10 feet away, beyond touch (5 feet), the row holds its position, and the hero is at full hit points. Nobody can be healed.
- EXPECTED_21 = (28, 40): the hero, at 20 and "last", is the only one in reach: 20 + 8. The ally is unchanged.
- EXPECTED_22 = False: nobody lacks hit points.
- EXPECTED_23 = (20, 1): the ally is full and own = never excludes the hero, so nothing is done and the use is kept.

## Unsettled
None of the rule results is unsettled outright. The following are not fixed to one exact literal:
- healing_hands EXPECTED_1 and EXPECTED_8: free script inputs (three faces of 1-4 each). EXPECTED_2 and EXPECTED_9 turn on them: check (40 + sum, 0) and 43 + sum.
- celestial_revelation EXPECTED_6: a free input, either `'heavenly_wings'` or `'inner_radiance'`.
- celestial_revelation EXPECTED_21, last element only: 60 if "each creature within 10 feet of you" leaves you out (the reading taken), 57 if it does not.
- celestial_revelation EXPECTED_36: only the spelling of `targets`.

Shared setup, read from the fixtures: every creature has 60 HP, AC 15 and 10 in unnamed scores (modifier +0, no save proficiencies). Level 5 gives Proficiency Bonus (PB) +3. Base Speed is 30. "Round Down", "Advantage", "Resistance" etc. below are XPHB rules.

## test_species_dragonborn_breath_weapon
Hero has Con 16 (+3). At level 5 the DC is 8+3+3 = 14, the damage is 2d10, and there are 3 uses (PB). Damage is rolled once for everyone in the area (XPHB "Damage Rolls"). Script order is the saves in seating order (allies, then foes), then the damage dice.

**test_1**
- EXPECTED_1 = True: the Attack action and a use are available, and the foe at 5 ft is in the Cone.
- EXPECTED_2 = the parameter `left` (47 for d20 13, 54 for d20 14).
- EXPECTED_3 = (60, 2): the Cone's origin is excluded (XPHB "Cone"), so the hero is unhurt. 3 uses - 1 = 2.
- EXPECTED_4 = False: "When you take the Attack action" means the action is spent.
- EXPECTED_5 = 47: Dex save 13+0 < 14 fails. Damage is 4+9 = 13, and 60-13 = 47.
- EXPECTED_6 = 54: 14 ≥ 14 succeeds (XPHB "Saving Throws", equal or beat). Half of 13 is 6 (Round Down), and 60-6 = 54.

**test_2** (the save of 1 fails at every level)
- EXPECTED_7 = the parameter `left`.
- EXPECTED_8 = 57: level 4 rolls 1d10 = 3.
- EXPECTED_9 = 53: level 10 still rolls 2d10, 3+4 = 7.
- EXPECTED_10 = 48: level 11 rolls 3d10, 3+4+5 = 12.
- EXPECTED_11 = 42: level 17 rolls 4d10, 3+4+5+6 = 18.

**test_3** (failed save, 13 damage)
- EXPECTED_12 = the parameter `left`.
- EXPECTED_13 = 54: Red is Fire, which is resisted. 13 halved is 6 (XPHB "Resistance", Round Down).
- EXPECTED_14 = 54: White is Cold, which is resisted. 6 damage.
- EXPECTED_15 = 47: White is Cold, and Resistance to Fire does not apply. 13 damage.

**test_4**
- EXPECTED_16 = (47, 54, 47, 60), for ally, foe, wide, far.
- 15-ft Cone eastward: XPHB "Cone" makes its width equal to the distance from the origin. The grid's `cone()` is three squares wide at 10 and 15 ft, so Ally (2,1), Foe (1,0) and Wide (3,-1) are in it. Far (4,0), at 20 ft, is out.
- "Each creature" includes the ally. Saves in seating order: ally 1 fails (13), foe 20 succeeds (6), wide 1 fails (13). Dice are 4+9.

**test_5**
- EXPECTED_17 = (47, 60, 47, 60), for foe, wide, far, out.
- The 30-ft Line, 5 ft wide, covers (1,0) to (6,0). Foe and Far both fail on 1 and take 13.
- Wide (3,1) is off the Line. Out (7,0) is at 35 ft.

**test_6**
- EXPECTED_18 = (60, 47): aimed at the farthest enemy, West at 15 ft. The default Cone points west, so Foe to the east is not in it. West fails on 1 and takes 13.

**test_7**
- EXPECTED_19 = 47: Foe at 20 ft is outside the 15-ft Cone. PARAM shape says "the other, if this catches no enemy", so the 30-ft Line catches it. It fails and takes 13.

**test_8**
- EXPECTED_20 = False: Foe at 35 ft is beyond both the Cone and the Line, so there is no enemy to catch.

**test_9** (XPHB "Extra Attack": two attacks in the Attack action)
- EXPECTED_21 = False: "you can replace one of your attacks", so only one per Attack action, although uses remain.
- EXPECTED_22 = 43: the breath leaves 60-13 = 47. Longsword is 12 + Str 0 + PB 3 = 15, which hits AC 15. Damage die 4 + 0 = 4, leaving 43. The die is 4 whether d8 or Versatile d10.
- EXPECTED_23 = False: both attacks are used (the breath and one weapon attack), and the action is spent.

**test_10**
- EXPECTED_24 = a script input, settled only in form. It must be exactly three faces: one d20 save and two d10s. The values are not fixed by the rules. `[1, 4, 9]`, as used elsewhere in the file, would fit.
- EXPECTED_25 = False: PB 3 uses were spent in rounds 1 to 3, and only a Long Rest restores them, not a Short Rest. Round 4 has a fresh action, so the uses are the reason.
- EXPECTED_26 = (foe.hp, 3): "regain all expended uses when you finish a Long Rest" gives 3 uses.
  - foe.hp is 60 - 3 × D, where D is one breath's damage from EXPECTED_24: the sum of the two d10s on a d20 below 14, or half of it rounded down on 14 or more.
  - With [1,4,9] it is (21, 3). With [14..20,4,9] it is (42, 3).

## test_species_dragonborn_damage_resistance
- EXPECTED_1 = 53: each listed dragon matches its quoted damage type, so there is Resistance. 15 halved is 7 (Round Down), and 60-7 = 53. Same for all ten cases.
- EXPECTED_2 = 45: Red is Fire only, so Cold deals the full 15.
- EXPECTED_3 = `Perturbation(damage_taken=Resistance(frozenset({DamageType.POISON})))`, all other fields default (targets "self", no duration, save or concentration). Green is Poison, and the trait is permanent and only on its owner.

## test_species_dragonborn_draconic_flight
Hero is the level 5 Monk fixture, Speed 30, with no Unarmored Movement attached.

- EXPECTED_1 = 0: no wings yet, so no Fly Speed.
- EXPECTED_2 = True: level 5 is reached, and the Bonus Action and the single use are available.
- EXPECTED_3 = 30: "a Fly Speed equal to your Speed". The APPROXIMATED entries (no height, no retracting) do not change this number.
- EXPECTED_4 = True: it costs a Bonus Action, so the action remains.
- EXPECTED_5 = False: the Bonus Action is spent.
- EXPECTED_6 = 0: XPHB "Grappled" makes Speed 0, and the Fly Speed equals Speed.
- EXPECTED_7 = False: once used, it is not available again until a Long Rest. The Short Rest does not restore it, although the round 2 Bonus Action is fresh.
- EXPECTED_8 = True: the Long Rest restores the use. The refused attempt spent no Bonus Action, and nothing in the quote bars using it again.
- EXPECTED_9 = 0: XPHB "Stunned" includes Incapacitated, which ends the wings. Removing Stunned does not bring them back.
- EXPECTED_10 = 30: Grappled is not Incapacitated, so the wings last. Speed is 30 again once it is removed.
- EXPECTED_11 = 30: 10 minutes is 100 rounds of 6 seconds. Started on the hero's turn in round 1, the wings end at the start of its turn in round 101, so they are still there at the end of its round 100 turn.
- EXPECTED_12 = 0: at the start of the hero's round 101 turn the 100 rounds are over.

## test_species_dwarf_dwarven_resilience
- EXPECTED_1 = the parameter `left` (53 for Poison, 45 for Fire).
- EXPECTED_2 = 53: Resistance to Poison. 15 halved is 7.
- EXPECTED_3 = 45: no Resistance to Fire, full 15.
- EXPECTED_4 = the parameter `total` (11 for Poisoned, 4 for Frightened).
- EXPECTED_5 = 11: a save to avoid Poisoned has Advantage, max(4, 11) = 11, +0 Con.
- EXPECTED_6 = 4: Frightened gives no Advantage. One d20, 4+0.
- EXPECTED_7 = 4: a Con save not against Poisoned has no Advantage. 4+0.
- EXPECTED_8 = False: the repeat save at the end of the turn is to "end the Poisoned condition", so it has Advantage. max(4, 12) = 12 ≥ DC 12 succeeds and the condition ends. XPHB "Poisoned" gives Disadvantage on attack rolls and ability checks only, not saves.
- EXPECTED_9 = `Perturbation(damage_taken=Resistance(frozenset({DamageType.POISON})))`, all other fields default. The Advantage on saves against Poisoned has no key in the Perturbation vocabulary: `target_save` is a number added to all saves, and `advantage` is for attack rolls.

## test_species_elf_fey_ancestry
- EXPECTED_1 = the parameter `total` (11 for Charmed, 4 for Frightened).
- EXPECTED_2 = 11: a save to avoid Charmed has Advantage, max(4, 11) + 0 Wis.
- EXPECTED_3 = 4: Frightened gives no Advantage. 4+0.
- EXPECTED_4 = 4: the save names no condition, so no Advantage. 4+0.
- EXPECTED_5 = False: the turn-end repeat save is to end Charmed, so it has Advantage. max(4, 12) = 12 ≥ DC 12 succeeds and Charmed ends.

## test_species_gnome_gnomish_cunning
- EXPECTED_1 = the parameter `total` (11 for Int, Wis and Cha; 4 for Str, Dex and Con).
- EXPECTED_2 = 11: Intelligence save with Advantage, max(4, 11) + 0.
- EXPECTED_3 = 11: Wisdom, the same.
- EXPECTED_4 = 11: Charisma, the same.
- EXPECTED_5 = 4: Strength is not named, so one d20, 4+0.
- EXPECTED_6 = 4: Dexterity, the same.
- EXPECTED_7 = 4: Constitution, the same.

## Unsettled
- **breath_weapon EXPECTED_26, first element (foe.hp):** it turns on the hidden script EXPECTED_24. Check it with foe.hp = 60 - 3 × D as above. The second element, 3, is settled.
- **breath_weapon EXPECTED_24:** a script input. Its exact faces cannot be derived, and it is settled if it is three faces (d20, d10, d10).

Everything else is settled. For the two profile values (damage_resistance EXPECTED_3, dwarven_resilience EXPECTED_9), `damage_taken` follows from the quote. The default `duration=None` is my reading of a permanent trait: the quote states no duration, and the `Perturbation` docstring has no explicit wording for a permanent one.

General facts used:
- The level 5 hero has PB +3 (XPHB "Proficiency"), so a pool of 3 uses.
- In the melee goliath files Str 16 is +3. A natural 9 makes 9+3+3 = 15, which hits AC 15. A natural 8 makes 14, a miss.
- The longsword is 1d8+3.
- Everyone has 60 HP and Speed 30.

## test_species_goliath_clouds_jaunt
- **EXPECTED_1** = `'farthest of enemies'` (a script input). PARAM `of` takes a selector. The Guard at x=-1 is the nearest enemy and is already adjacent, so the selector must pick Foe at x=5 (25 ft), the farther one. Any equivalent selector for Foe fits.
- **EXPECTED_2** = 4. "As near to `of` as you can get" means a square adjacent to (5,0), within 30 ft and free. Squares with x=4, 5 or 6 all tie at 5 ft, and x=4 is the one taken if ties go to the shortest jump on the hero's own side. **The tie-break is unsettled.**
- **EXPECTED_3** = 5. The Foe's own space is occupied ("an unoccupied space"), so adjacent is the nearest possible.
- **EXPECTED_4** = `(0, 30, 2)`.
  - 0 offers: XPHB "Opportunity Attacks", teleporting does not provoke, though the hero leaves the Guard's reach.
  - 30 ft of movement is untouched, since a teleport is not movement spent.
  - 3-1 = 2 uses.
- **EXPECTED_5** = True. Only a Bonus Action is spent, so the Action is left.
- **EXPECTED_6** = False. "As a Bonus Action".
- **EXPECTED_7** = 70. The foe is at 100 ft and the teleport covers 30.
- **EXPECTED_8** = 35. The foe is at x=1. Going 30 ft away puts the hero at x=-6, 7 squares off.
- **EXPECTED_9** = `(4, 5)`. The Large foe fills x 5-6, y 0-1, and the nearest free square is adjacent, 5 ft. The distance of 5 is settled. x=4 rests on the same tie-break as EXPECTED_2 (x=5 or 6 at y=-1 or 2 also gives 5 ft). **x is unsettled.**
- **EXPECTED_10** = 2. "A space you can see": the wall at x=3, y -12..12, blocks every line to squares beyond it within 30 ft (|y| ≤ 6). The best square in sight short of it is x=2 (40 ft from the foe). This takes a wall square itself as not a space to land on.
- **EXPECTED_11** = False. The hero is already 5 ft from the only enemy and no free square is nearer, so "as near as you can get" offers nothing and the Command is not taken. This is a reading of the PARAM; the rule alone would allow a pointless jaunt (see the list at the end).
- **EXPECTED_12** = `(Cell(0, 0), 3)`. It follows from EXPECTED_11: not moved, nothing spent.
- **EXPECTED_13** = 35. XPHB "Grappled" sets Speed to 0 but does not stop a teleport. The hero goes to x=-6, with the foe at x=1.
- **EXPECTED_14** = True for sense 10, False for sense 0 (e.g. `bool(sense)`). XPHB "Blinded": you can't see, so there is no "space you can see". XPHB "Blindsight" lets it see within 10 ft.
- **EXPECTED_15** = 30 for sense 10, 40 for sense 0. With Blindsight 10 the farthest seen square toward the foe is x=2, and 8-2 = 6 squares. Without it the hero stays at 40 ft.
- **EXPECTED_16** = False. All 3 uses (PB) are spent.

## test_species_goliath_fires_burn
- **EXPECTED_1** = 7. The 9 hits (15 vs 15) for 4+3. By the APPROXIMATED entry (DEALT) the Fire follows the attack's damage and is not in the attack's own figure.
- **EXPECTED_2** = `(46, 2)`. 60 - 7 - 7 Fire, and 3-1 uses.
- **EXPECTED_3** = True. The one d10 is rolled.
- **EXPECTED_4** = 37. Natural 20, so the weapon does 1+2+3 = 6. XPHB "Critical Hits" rolls the attack's other damage dice twice too, so Fire is 7+10 = 17. 60-6-17.
- **EXPECTED_5** = True. Both d10s are used.
- **EXPECTED_6** = 50. XPHB "Resistance", rounded down: 7//2 = 3 Fire. 60-7-3.
- **EXPECTED_7** = `(38, 0)`. Four hits of 1+3 = 16. Three uses deal 1+2+3 = 6 and the fourth hit has no use left. 60-22.
- **EXPECTED_8** = True. The three faces go to the three uses.
- **EXPECTED_9** = 53. The longbow with Dex +0 and PB +3 makes 12+3 = 15, a hit. The two d20s are the Disadvantage of XPHB "Ranged Attacks in Close Combat". 2+0 Piercing and 5 Fire: an "attack roll" need not be melee.
- **EXPECTED_10** = miss 60; no damage 60; killed 0; declined 53.
  - Miss: 14 vs 15.
  - No damage: XPHB "Immunity" to Slashing, so the hit did not "deal damage" and there is no Fire.
  - Killed: 7-7 = 0.
  - Declined: 60-7.
- **EXPECTED_11** = 3 in every case. There is no trigger on the miss or the 0-damage hit, and "can" was declined in that case. In the killed case the target is already dead. The script also holds no d10, so no use can have been made.
- **EXPECTED_12** = 53. No pool means no use, so only the weapon's 7.

## test_species_goliath_frosts_chill
- **EXPECTED_1** = `(48, 2, 20)`. 60-7-5 Cold; 3-1 uses; Speed 30-10.
- **EXPECTED_2** = 20. "Until the start of your next turn" has not come by the end of the foe's turn in round 1.
- **EXPECTED_3** = 30. The hero's turn starts in round 2, so the reduction is over.
- **EXPECTED_4** = `(43, 20)`. Crit: the weapon does 1+2+3 = 6 and the Cold die is rolled twice (XPHB "Critical Hits"), 5+6 = 11. 60-17. The Speed reduction is not dice, so it stays 10.
- **EXPECTED_5** = True. Both d6s are used.
- **EXPECTED_6** = 51. Cold 5//2 = 2 by Resistance. 60-7-2.
- **EXPECTED_7** = `(49, 1, 20)`. Two hits of 4, plus 1+2 Cold, make 11. 3-2 = 1 use. The same feature's effect does not add to itself (the core rule on combining game effects of the same name), so -10 once.
- **EXPECTED_8** = 10. Slow (XPHB "Mastery Properties: Slow", -10 ft) is a different effect, so it adds: 30-10-10. Slow's 10-foot cap covers only weapons with that property.
- **EXPECTED_9** = 30 in all four cases: a miss, a hit that dealt no damage, declined, no use left.
- **EXPECTED_10** = 3 for miss, no damage and declined; 0 for no use (3 spent beforehand).

## test_species_goliath_giant_ancestry
- **EXPECTED_1** = False. No feature attached yet, so no pool.
- **EXPECTED_2** = `uses` (2, 2, 3, 3, 4, 4). "A number of times equal to your Proficiency Bonus": +2 at levels 1-4, +3 at 5-8, +4 at 9-12.
- **EXPECTED_3** = True. A use is left before each spend.
- **EXPECTED_4** = False. All are expended.
- **EXPECTED_5** = False. Uses return only on "a Long Rest", not a Short Rest.
- **EXPECTED_6** = `uses`. "Regain all expended uses when you finish a Long Rest".

## test_species_goliath_hills_tumble
- **EXPECTED_1** = 7. 4+3.
- **EXPECTED_2** = True. Small, Medium and Large are all "Large or smaller", and the trait has no saving throw.
- **EXPECTED_3** = 2. 3-1.
- **EXPECTED_4** = 4. XPHB "Prone": an attacker within 5 ft has Advantage, so the d20s are 2 and 9, and the 9 hits. 1+3.
- **EXPECTED_5** = 2. The target already has Prone, and a condition does not stack with itself (XPHB "Conditions"), so there is nothing to give and no use is spent. This is a reading (see the list at the end).
- **EXPECTED_6** = True only for 'prone' (it was already); False for huge, miss, no damage, declined and no use. I.e. `case == 'prone'`.
- **EXPECTED_7** = 0 for 'no use'; 3 for every other case. Huge is not "Large or smaller". The miss and the no-damage hit do not trigger it. Declined is not taken. Prone is as in EXPECTED_5.
- **EXPECTED_8** = most likely `Perturbation(advantage_against=True, their_disadvantage=True, targets='target', duration=Duration.until_start_of_next_turn_of(HERO))`. **Partly unsettled.**
  - XPHB "Prone" settles the two keys: attacks on it within 5 ft have Advantage, and its own attack rolls have Disadvantage.
  - No save is settled by the quote.
  - `targets='target'` is the policy language's root for the creature hit.
  - The duration is not in the quote. Prone lasts until the creature stands up, and the value given is inferred only from the file importing `Duration` and `HERO`.

## test_species_goliath_large_form
- **EXPECTED_1** = `LargeForm.ID` (`'species.goliath.large_form'`). `takes()` returns the id of the Command carried out. The hero is level 5 as required, with a Bonus Action and the use in hand.
- **EXPECTED_2** = True. The Action is untouched.
- **EXPECTED_3** = False. "As a Bonus Action".
- **EXPECTED_4** = True. Every scripted d20 is used: two with Advantage, one without.
- **EXPECTED_5** = False. "Once you use this trait, you can't use it again until you finish a Long Rest", even with a Bonus Action granted.
- **EXPECTED_6** = False. A Short Rest does not restore it.
- **EXPECTED_7** = True. A Long Rest does.
- **EXPECTED_8** = 40. 30+10.
- **EXPECTED_9** = 40. Nothing has been moved yet. An increase to Speed during the turn adds that much movement (XPHB "Speed").
- **EXPECTED_10** = 15. Advantage on Strength checks takes the higher of 4 and 15. Str +0, no Athletics proficiency.
- **EXPECTED_11** = 4. A Dexterity check gets no Advantage: 4+0.
- **EXPECTED_12** = 40. 10 minutes is 100 rounds of 6 seconds. It began on the hero's turn in round 1, so it still holds at the start of round 100.
- **EXPECTED_13** = 30. Over at the start of the hero's turn in round 101.
- **EXPECTED_14** = False. The effect is gone.
- **EXPECTED_15** = 4. A single d20, with no Advantage left.

Large size is a declared gap (NEEDS_HOOK) and no value here turns on it.

## test_species_goliath_powerful_build
- **EXPECTED_1** = True. "Advantage on any ability check you make to end the Grappled condition": the higher of 2 and 13 is 13, +0, and it meets DC 13.
- **EXPECTED_2** = True. Both d20s are used.
- **EXPECTED_3** = False. The escape ends Grappled.
- **EXPECTED_4** = False. 12, 12 gives 12 < 13.
- **EXPECTED_5** = True. Still held.
- **EXPECTED_6** = 5. A plain Athletics check does not end the grapple, so there is one d20 and no Advantage. 5+0.

## test_species_goliath_stones_endurance
The Fighter's attack is 10+7 = 17, a hit, for 2d6+4. The hero has Con 16 (+3).
- **EXPECTED_1** = 6. 3+4+4 = 11, less 2+3 = 5.
- **EXPECTED_2** = `(54, 2)`. 60-6; 3-1.
- **EXPECTED_3** = False. "You can take a Reaction".
- **EXPECTED_4** = 11. No Reaction is left before its next turn (XPHB "Reaction"), so no reduction.
- **EXPECTED_5** = 0. 1+1+4 = 6, less 12+3 = 15, floored at 0.
- **EXPECTED_6** = 60. It healed nothing and lost nothing.
- **EXPECTED_7** = 13. 20-(4+3). "When you take damage" is any damage, not only an attack's.
- **EXPECTED_8** = 6. XPHB "Damage and Healing", order of application: adjustments first, 20-7 = 13, then Resistance, 13//2 = 6.
- **EXPECTED_9** = `taken`, the row's own value (11, then 7).
- **EXPECTED_10** = 2. A use is spent in both rows, even when the total is 0.
- **EXPECTED_11** = 11 (face 1). Con 8 is -1. 1-1 = 0 off 11.
- **EXPECTED_12** = 7 (face 5). 5-1 = 4 off 11.
- **EXPECTED_13** = 0 for immune; 20 for declined, no use and too little.
  - Immune: XPHB "Immunity".
  - Too little: PARAM `least` is 21 and the damage is 20.
- **EXPECTED_14** = `before`, unchanged: 3, or 0 for 'no use'. An immune creature takes no damage, so nothing triggers.
- **EXPECTED_15** = True. The Reaction was not taken in any case.
- **EXPECTED_16** = `uses(hero)`, read before the damage: 3, or 0 for 'no use'.
- **EXPECTED_17** = `Perturbation(damage_taken=Reduced(Amount('1d12', 3)))`. 1d12 + Con 3, of every type, on "self", with no duration because it is over with the damage it answers. All other fields stay at their defaults.

## test_species_goliath_storms_thunder
- **EXPECTED_1** = `(50, 54, 2)`. 60-10 Fire; the foe takes 6 Thunder; 3-1. Cell 12 is exactly 60 ft, which is "within 60 feet".
- **EXPECTED_2** = False. The Reaction is taken.
- **EXPECTED_3** = `(40, 54, 2)`. The second 10 lands. With no Reaction there is no Thunder and no use.
- **EXPECTED_4** = 57. 7//2 = 3 by Resistance.
- **EXPECTED_5** = 60 in every case.
  - far: 65 ft is beyond 60.
  - nobody's: the damage is from no creature.
  - ally: "you can", and the policy does not strike an ally (see the list at the end).
  - immune: no damage is taken.
  - declined and no use: not taken.
  - dropped: at 0 HP it is Unconscious, hence Incapacitated, with no Reactions (XPHB "Unconscious", "Incapacitated"). The Reaction follows its trigger.
- **EXPECTED_6** = `before`, nothing spent: 3, or 0 for 'no use'.
- **EXPECTED_7** = `uses(hero)`, read before the damage: 3, or 0 for 'no use'.

## Unsettled
1. **clouds_jaunt EXPECTED_2, and the x in EXPECTED_9:** they turn on which of several equally near free squares is taken. 4 follows only if ties go to the shortest jump on the hero's own side. The quote and the APPROXIMATED entry name no tie-break. The distances (5) are settled.
2. **hills_tumble EXPECTED_8:** the two keys are settled. The `duration` is not, since Prone has no fixed end in the rules, and `targets='target'` is the vocabulary's convention, not the quote's.

These are settled only on a reading of the "can", not by rules text that forbids the use:
- **clouds_jaunt EXPECTED_11 and EXPECTED_12:** whether a jaunt that gets no nearer is refused.
- **hills_tumble EXPECTED_5, and the 'prone' case of EXPECTED_7:** whether a use is withheld from a target already Prone.
- **fires_burn EXPECTED_11, 'killed':** whether a use is withheld from a target already dead. The empty script supports this.
- **storms_thunder EXPECTED_5 and EXPECTED_6, 'ally':** the rule says "a creature", so an ally would qualify. The value turns on the feature never striking allies. The empty script supports this.

Blind derivation, 7 files. Every value is settled except one (relentless_endurance EXPECTED_15). Three more carry a caveat, listed at the end.

Shared numbers:
- `hero_of(5)`: scores 10, 60 HP, proficiency +3, Speed 30.
- Strength 16 with a Longsword is +3 +3 = +6 to hit, for 1d8+3. It is held one-handed, so the die is a d8.
- `dummy()`: AC 15, so a level 5 hero needs a 9 on the d20.

## test_species_halfling_brave
- **EXPECTED_1 = True.** Every scripted face is used: two d20s with Advantage against fear, one d20 otherwise.
- **EXPECTED_2 = SaveOutcome.SUCCESS.** The quote gives Advantage on saves to avoid Frightened. XPHB "Advantage": the higher of 3 and 12 is 12, +0 = 12, and DC 12 is met.
- **EXPECTED_3 = SaveOutcome.FAILURE.** The higher of 11 and 11 is 11, below 12.
- **EXPECTED_4 = SaveOutcome.FAILURE.** Charmed is not Frightened, so there is no Advantage. One d20 of 3 is below 12.
- **EXPECTED_5 = SaveOutcome.FAILURE.** The save is against nothing named, so there is no Advantage. 3 is below 12.
- **EXPECTED_6 = True.** The repeat save at the end of the turn is made to "end the Frightened condition". It has Advantage and uses both 3 and 12.
- **EXPECTED_7 = False.** 12 against DC 12 succeeds, so the condition ends.

## test_species_halfling_halfling_nimbleness
- **EXPECTED_1 = (3, 10).** The hero is Small and the wall of enemies is Medium, one size larger, so he can pass.
  - Reach is 5 ft and the foe is at x=4, so he stops at x=3.
  - Cost is 5 (to x=1) + 10 (into the wall's space) + 5 (to x=3) = 20. XPHB "Moving Around Other Creatures" and "Difficult Terrain": another creature's space is Difficult Terrain unless it is Tiny or an ally.
  - 30 - 20 = 10 ft left. Going round the 25-square wall is out of range.
- **EXPECTED_2 = 2** (the wall's column, a bound).
  - Same-size wall: the trait does not apply.
  - Without the trait: a creature one size larger cannot be passed (XPHB needs two sizes of difference).
  - Either way he never reaches x=2. `Move` finds no route and he stays at 0.
- **EXPECTED_3 = 1.** 15 ft pays 5 + 10, which ends inside the wall's space at x=2. "You can't stop in the same space", so the walk ends at the last clear square, x=1.

## test_species_halfling_luck
- **EXPECTED_1 = (outcome, dealt)**, the parametrised pair.
- **EXPECTED_2, 3 = Outcome.HIT, 7.** The 1 is rerolled to 9. 9+6 = 15 hits. 4+3 = 7.
- **EXPECTED_4, 5 = Outcome.MISS, 0.** The 1 is rerolled to 8. 8+6 = 14, below 15.
- **EXPECTED_6, 7 = Outcome.CRITICAL_HIT, 12.** The 1 is rerolled to a natural 20. XPHB "Critical Hits" doubles the dice: 4+5+3 = 12.
- **EXPECTED_8, 9 = Outcome.CRITICAL_MISS, 0.** The 1 is rerolled to a 1. "You must use the new roll", and a natural 1 misses.
- **EXPECTED_10, 11 = Outcome.MISS, 0.** A 2 is not a 1, so there is no reroll. 2+6 = 8 misses.
- **EXPECTED_12 = 7.** Disadvantage, d20s 1 and 9. The 1 is rerolled to 10 (XPHB "Advantage/Disadvantage", Interactions with Rerolls: one die only). The lower of 10 and 9 is 9, for 15, a hit. 4+3 = 7.
- **EXPECTED_13 = 7.** Advantage, d20s 1 and 9. The 9 is used and no reroll is made. 15 hits, and 4+3 = 7. See caveat 1.
- **EXPECTED_14 = 12.** The save is a D20 Test. The 1 is rerolled to 12, +0 Wisdom.
- **EXPECTED_15 = 12.** The same for the ability check. The hero has no Perception proficiency.
- **EXPECTED_16 = (1, 0).** A death save is a saving throw. The 1 is rerolled to 10, which is at least DC 10: one success, and no failures from the discarded 1.
- **EXPECTED_17 = 14.** Initiative is a Dexterity check. The 1 is rerolled to 14, +0. The 5 is the engine's tiebreak draw.
- **EXPECTED_18 = 7.** Luck rerolls the 1 to 9. 15 hits, and 4+3 = 7.
- **EXPECTED_19 = True.** Luck made the reroll and the attack hit, so Heroic Inspiration is unspent. The next script needs it to be: its three d20s are 1, 8 and 9.
- **EXPECTED_20 = 7.** Luck rerolls 1 to 8, for 14, a miss. Heroic Inspiration rerolls 8 to 9, for 15, a hit. 4+3 = 7.
- **EXPECTED_21 = False.** The inspiration was expended on that reroll.

## test_species_human_resourceful
- **EXPECTED_1 = 7.** The hero starts with Heroic Inspiration, from the Long Rest before the fight. 8+6 = 14 misses, the reroll of 9 gives 15 and hits, and 4+3 = 7.
- **EXPECTED_2 = Outcome.MISS.** The inspiration is spent. 8+6 = 14, below 15.
- **EXPECTED_3 = 7.** The Long Rest gives it back. Same arithmetic as EXPECTED_1.
- **EXPECTED_4 = 1.** The hero already has it when he rests. XPHB "Heroic Inspiration": you can never have more than one.
- **EXPECTED_5 = 17.** Initiative 4 is rerolled to 17, and the new roll must be used. +0. The 5 is the tiebreak draw.
- **EXPECTED_6 = 0.** It was expended.
- **EXPECTED_7 = 1.** On turn 1 he has it from Resourceful, and Heroic Warrior adds no second. On turn 2 Heroic Warrior (XPHB Champion level 10: give yourself Heroic Inspiration when you start your turn without it) restores it.
- **EXPECTED_8 = 7.** At level 10 proficiency is +4, so +7 to hit. 7+7 = 14 misses, the reroll of 8 gives 15 and hits, and 4+3 = 7.
- **EXPECTED_9 = Outcome.MISS.** Nothing is left to spend. 7+7 = 14, below 15.

## test_species_orc_adrenaline_rush
- **EXPECTED_1 = AdrenalineRush.ID** ("species.orc.adrenaline_rush"). `takes` returns the id of the Command chosen, and this is the only entry.
- **EXPECTED_2 = (60, bonus, left).** Dash adds Speed: 30 + 30 = 60. Temporary Hit Points equal the Proficiency Bonus. One use is spent.
- **EXPECTED_3 = True.** The Dash was a Bonus Action, so the action is still there.
- **EXPECTED_4 = False.** The Bonus Action is spent.
- **EXPECTED_5, 6 = 3, 2.** Level 5: proficiency +3, and 3 - 1 uses.
- **EXPECTED_7, 8 = 4, 3.** Level 9: proficiency +4, and 4 - 1 uses.
- **EXPECTED_9 = 3.** XPHB "Temporary Hit Points" do not stack: 3 and 3 stay 3.
- **EXPECTED_10 = 5.** You choose which pool to keep. 5 is more than 3, and the engine keeps the larger.
- **EXPECTED_11 = True.** There are three uses at proficiency +3.
- **EXPECTED_12 = False.** A fourth use is not available.
- **EXPECTED_13 = 3.** All expended uses return on a Short or a Long Rest.
- **EXPECTED_14 = True.** Grappled sets Speed to 0 but bars no Bonus Action, and the quote gives the Temporary Hit Points for taking the Dash. See caveat 2.
- **EXPECTED_15 = (0, 3).** Dash adds a Speed of 0. Temporary Hit Points equal to proficiency, 3.

## test_species_orc_relentless_endurance
- **EXPECTED_1 = 1.** 60 - 60 = 0 with 0 left over, so he is not killed outright and drops to 1 instead.
- **EXPECTED_2 = no conditions.** He never fell Unconscious. See caveat 3 for how this is written.
- **EXPECTED_3 = False.** The one use is spent.
- **EXPECTED_4 = False.** Only a Long Rest restores it.
- **EXPECTED_5 = 0.** 1 - 1 = 0, and no use is left.
- **EXPECTED_6 = True.** XPHB "Falling Unconscious".
- **EXPECTED_7 = True.** A Long Rest restores it.
- **EXPECTED_8 = True.** XPHB "Instant Death": 120 leaves 60 over, at least his maximum of 60, so he is "killed outright" and the trait does not apply.
- **EXPECTED_9 = 1.** 59 left over is below 60, so he is not killed outright.
- **EXPECTED_10 = 1.** 60 - 59 = 1, and he was never at 0.
- **EXPECTED_11 = True.** It was not used.
- **EXPECTED_12 = 0.** "You can" is optional, and the policy declines.
- **EXPECTED_13 = True.** Declining spends nothing.
- **EXPECTED_14 = 7.** The other source keeps him up at 7. `ctx.prevent()` lets the largest stand, so the answer is 7 whether or not the trait also fires.
- **EXPECTED_15 = unsettled.** See below.

## test_species_tiefling_fiendish_legacy
- **EXPECTED_1 = 5 if damage_type is resisted else 11.** XPHB "Resistance" halves and rounds down: 11 // 2 = 5. All other types are dealt whole.
- **EXPECTED_2 = DamageType.POISON.** Abyssal row, level 1.
- **EXPECTED_3 = DamageType.NECROTIC.** Chthonic row.
- **EXPECTED_4 = DamageType.FIRE.** Infernal row.
- **EXPECTED_5 = 9.** Fire 7 // 2 = 3, and Slashing 6 is whole. 3 + 6 = 9.
- **EXPECTED_6 = Perturbation(damage_taken=Resistance(frozenset({DamageType.NECROTIC}))).** The only attack mathematics the level 1 Chthonic benefit changes is Resistance to Necrotic. `targets` is "self" by default. The quote names no duration, save or Concentration, so the other fields stay at their defaults.

## Unsettled
- **relentless_endurance EXPECTED_15** (is the use still ready when another feature already keeps the orc up at 7?).
  - It turns on whether the trait acts before or after the other source, or looks at `ctx.prevented` first.
  - If the other source is settled first, he is not reduced to 0, nothing calls for the trait, and the answer is **True**.
  - If the trait answers first, its use is spent, and the answer is **False**.
  - The quote does not order them: "you can" makes it a choice. In the engine, phase and then declared order decide, and only ties go to attachment order. The trait is attached first here, so at equal phase and order it would act first and be spent. **True** therefore needs the feature to run late or yield deliberately.
  - True is the sensible reading of the rule, but the quote alone does not force it.

## Settled, with a caveat
1. **halfling.luck EXPECTED_13:** 7 is the only value the three-face script allows. The quote says "can reroll", so declining is legal. But the rules would also let the halfling reroll the 1 under Advantage (Interactions with Rerolls lets you pick one die), and that can only help him. Skipping it is a policy choice of the feature, and no quoted APPROXIMATED entry declares it.
2. **orc.adrenaline_rush EXPECTED_14, 15:** derived from the rules. The engine's own `Dash` action is not offered at Speed 0 "where it would buy nothing". If the feature inherited that check, it would give False and (0, 0), which the quote contradicts.
3. **orc.relentless_endurance EXPECTED_2:** the value is the empty set of conditions. The blinded line reads `hero.conditions is EXPECTED_2`, which looks like a rewritten `assert not hero.conditions`. If the key says `False`, read it as "falsy". It agrees with my derivation.
