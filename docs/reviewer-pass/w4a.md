# The derivers' workings — w4a

The tables they belong to are in [`docs/decisions.md`](../decisions.md) § w4a.

**Cleave**

Common figures. Fixture: level 5, so proficiency +3, and proficient with every weapon. Everyone has AC 15 and 60 HP. The Halberd is 1d10 Slashing, Heavy, reach 10 ft. At Str 16 the hero has +6 to hit (hits on a 9) and deals 1d10+3. The faces in `strike([...])` go to the struck attack. The faces in `fight(...)` go to the Cleave attack, d20 first, then damage.

- **EXPECTED_1 = 8.** The strike's d20 of 9 + 6 = 15 hits AC 15 (XPHB "Attack Rolls": meeting AC hits). Damage is 5 + 3 Str. The Cleave damage goes to another creature, so it is not in this strike's `damage_dealt`.
- **EXPECTED_2 = (52, 56).** First: 60 − 8. Cleave (within 5 ft of the first, and 10 ft from the hero, so in reach): extra 9 + 6 = 15 hits. The extra 4 is taken without the modifier ("don't add your ability modifier"), so 60 − 4.
- **EXPECTED_3 = 8.** This is an ordinary attack, not the extra one, so the modifier applies: 5 + 3. "Only once per turn" means no second Cleave, which matches there being no faces left.
- **EXPECTED_4 = (52, 48).** The first is unchanged (no second Cleave). The second is 56 − 8.
- **EXPECTED_5 = 51.** The extra d20 of 20 is a Critical Hit (XPHB "Critical Hit": the attack's damage dice are rolled twice). 4 + 5 = 9 with no modifier, so 60 − 9.
- **EXPECTED_6 = 4.** Str 8 is −1, so +2 to hit. XPHB "Heavy" gives Disadvantage on a melee Heavy weapon with Str below 13. The strike's 13 and 14 keep 13; 13 + 2 = 15 hits. Damage is 5 − 1.
- **EXPECTED_7 = 56.** The Cleave has the same Heavy Disadvantage: extra 13 and 14 keep 13; 15 hits. The extra 5 takes the −1 ("unless that modifier is negative"), giving 4, so 60 − 4.
- **EXPECTED_8 = 60.** The strike on the first hits and allows the Cleave. The extra d20 of 8 + 6 = 14 misses AC 15, so no damage.
- **EXPECTED_9 = 8.** An ordinary attack with the modifier: 5 + 3. The Cleave was made, though it missed, so "once per turn" is spent and there is no further one.
- **EXPECTED_10 = 8.** The Cleave at the second is vetoed, so it rolls nothing. The later strike is an ordinary attack: 9 + 6 hits, 5 + 3, and the vetoed Cleave's missing modifier does not carry over.
  - Unsettled beside the value: does a refused Cleave use up the once per turn? "You can make this extra attack only once per turn" can be read either way. If it did not, this hit would offer a Cleave back at the first, and the script has no faces for one. The 8 is the same either way.
- **EXPECTED_11 = 8.** The `Cleaving` effect names the second creature. This strike is at the first, so it is not the extra attack: 5 + 3.
- **EXPECTED_12 = 5.** This attack is at the named second creature with the Halberd and is not from the Attack action, so I read it as the extra attack: damage 5, no modifier. It assumes the effect is still there after the strike at the first; the quote does not speak to the effect's bookkeeping.
- **EXPECTED_13 = 8.** With `attack_action=True`, this is an attack of the Attack action (XPHB "Attack [Action]"), not the attack Cleave grants. The modifier is added: 5 + 3.
- **EXPECTED_14 = 0.** The extra attack belongs to the turn of the hit ("once per turn"), so nothing should outlast the turn's end. The rule settles only that it must not carry over. That the count is exactly 0 turns on the effect being timed to the end of the hero's turn, which is implementation and which I did not read.
- **EXPECTED_15 = 56.** First hit: Cleave with extra 9 (15 hits) and 4, no modifier, so 60 − 4. Second hit in the same turn: "only once per turn", so no Cleave.
- **EXPECTED_16 = 50.** It is now the foes' turn, a new turn, and the limit is per turn, not per round or on your own turn only. Cleave with extra 9 (15 hits) and 6, no modifier, so 56 − 6.
- **EXPECTED_17 = [60] × (number of other foes).** No Cleave is possible in any case:
  - `(1,)`: `[]`. There is no second creature.
  - `(-1, 1)`: `[60]`. The second is 10 ft from the first, not "within 5 feet of the first".
  - `(2, 3)`: `[60]`. The second is within 5 ft of the first but 15 ft from the hero, not "within your reach" (10 ft).
- **EXPECTED_18 = (60, 26).** Both others are 5 ft from the first and 5 ft from the hero, so both are eligible. `second='lowest_hp of enemies'` picks far (30) over near (60). The first (52 after the hit) is not a "second creature". Extra 9 (15 hits) and 4, no modifier: far is 30 − 4, near is untouched.

`test_10` has no EXPECTED value.

**Graze**

Common to all: the Greatsword uses Strength 16 (+3), plus proficiency +3 (level 5), so +6 to hit against AC 15 (XPHB, Making an Attack). WEAPON is "engine.attack". No value below depends on the APPROXIMATED entry, because no test gives the foe Vulnerability.

- **EXPECTED_1 = True** (both cases). The d20 of 1 misses automatically (XPHB, "Rolling 20 or 1"). The d20 of 8 gives 8 + 6 = 14, under 15, so it misses. The outcome is therefore not HIT.

- **EXPECTED_2 = {Graze.ID: 3}** (both cases). "Misses a creature... damage equal to the ability modifier you used" gives Strength +3. No damage dice are rolled, and there is no weapon part on a miss, so Graze is the only source. The quote settles the amount (3). The key is the harness's convention, the feature's own source id; I could not see its literal string.

- **EXPECTED_3 = 3** (both cases). This is the same +3 Slashing, and the foe has no defences. A natural 1 is still a miss, so Graze applies.

- **EXPECTED_4 = {"engine.attack": 10}**, i.e. {WEAPON: 10}. The d20 of 9 gives 9 + 6 = 15, which meets AC 15 and hits. The 3 and 4 are the 2d6, plus 3 for Strength (XPHB, Damage Rolls), making 10. Graze needs "misses", so it has no entry.

- **EXPECTED_5 = 0** (both cases). Strength under 13 with a Heavy melee weapon gives Disadvantage (XPHB, Weapon Properties, Heavy), so both 2s are d20s.
  - Strength 10: 2 + 0 + 3 = 5, a miss. The modifier is 0, so the damage is 0.
  - Strength 8: 2 - 1 + 3 = 4, a miss. The modifier is -1, and damage cannot go below 0 (XPHB, Damage Rolls), so the damage is 0.

- **EXPECTED_6 = 0**. The d20 of 8 gives 14, a miss. The hero has not mastered the Greatsword, and a mastery property works only for a wielder with a feature that unlocks it (XPHB, Equipment, Mastery Properties). An ordinary miss deals nothing.

- **EXPECTED_7 = 0**. The d20 of 8 gives 14, a miss. "This weapon" must have the Graze property. The Maul's mastery is Topple, so Graze does not apply, although the hero has mastered the Maul.

- **EXPECTED_8 = 1**. The d20 of 8 gives 14, a miss, for 3 damage of "the same type dealt by the weapon", Slashing. Resistance halves it, rounded down (XPHB glossary, Resistance; Round Down): 3 / 2 = 1. The quote forbids only increases, so Resistance still applies.

- **EXPECTED_9 = 0**. This is the same miss for 3 Slashing, now against Immunity to Slashing (XPHB glossary, Immunity), so 0. The quote gives no exemption from Immunity.

- **EXPECTED_10 = 3**. The d20 of 8 gives 14, a miss, for 3 Slashing. "The damage can be increased only by increasing the ability modifier" shuts out Searing's flat 2 Fire. The engine agrees: `on_damage_roll` is not dispatched for damage on a miss.

No value is unsettled.

**Nick**

Shared arithmetic: level 5 gives PB +3. DEX 16 gives +3, and Finesse (XPHB) lets both weapons use it, so attacks are at +6 against AC 15. APPROXIMATED is empty, so no value rests on an approximation.

- **EXPECTED_1 = `[]`**. The quote modifies "the extra attack of the Light property". XPHB Light grants that only after you take the Attack action and attack with a Light weapon, and nothing has been attacked with yet.
- **EXPECTED_2 = `53`**. Shortsword: d20 9 + 6 = 15, which hits AC 15. Damage is d6 4 + DEX 3 = 7, and 60 − 7 = 53.
- **EXPECTED_3 = `[(one, DAGGER), (two, DAGGER)]`**. XPHB Light requires a different Light weapon from the Shortsword already used, so the Dagger. The ruling (made WITH the Nick weapon) agrees. Both foes are 5 ft away, in reach. The order is seating order (`enemies_of` in src).
- **EXPECTED_4 = `3`**. Dagger on Two: d20 9 + 6 = 15, hit. Damage is d4 3, with no modifier: XPHB Light leaves the ability modifier out of the extra attack's damage unless it is negative.
- **EXPECTED_5 = `True`**. Quote: "as part of the Attack action instead of as a Bonus Action", so the Bonus Action is unspent.
- **EXPECTED_6 = `[(True, False), (True, True)]`**. Tuples are (attack_action, light). The Shortsword attack is the Attack action's own and not the Light extra. The Dagger attack is "part of the Attack action" and is the Light property's extra attack.
- **EXPECTED_7 = the empty set (falsy: neither id is offered)**. Quote: "only once per turn". Nick moves Light's single extra attack and does not add a second, so neither `mastery.nick` nor `light_attack` remains, even with the Bonus Action in hand. Form note: as printed, `{...} & {...} is EXPECTED_7` compares a fresh set by identity, so no literal (`False` or `set()`) could pass. The original was presumably a `not ...` assertion. The value derived is "no overlap".
- **EXPECTED_8 = `5`**. The first attack, 8 + 6 = 14, misses; Light asks only that the attack was made, not that it hit. Nick: natural 20 is a Critical Hit (XPHB), so the d4 is rolled twice, 3 + 2 = 5, with no positive modifier added (Light).
- **EXPECTED_9 = `2`**. DEX 8 and STR 8 give −1, so attacks are at +2. The first attack, 2 + 2 = 4, misses. Nick: 13 + 2 = 15, hit. Damage is d4 3 − 1 = 2, because Light does add the modifier when it is negative.
- **EXPECTED_10 = `[]`**. The Dagger made the first attack, so Light's extra attack must use the other weapon, the Shortsword (mastery Vex). Under the ruling, Nick's attack is made WITH the Nick weapon, so there is none. This turns on the ruling; the quote alone does not settle it.
- **EXPECTED_11 = `'light_attack'`**. The ordinary Light extra attack, Shortsword as a Bonus Action, is still available: Bonus Action unspent, extra attack not made. The id is `LightAttack.ID` in src.
- **EXPECTED_12 = `[]`**. `masters=False`: XPHB Mastery Properties lets only a creature with a feature that unlocks the weapon's mastery use it. The hero has not mastered the Dagger.
- **EXPECTED_13 = `one`**. The first attack, 8 + 6 = 14, misses. The Dagger attack is then available against both foes, One first by seating order. This rests on the engine, not the rules text: XPHB Charmed says you can't attack the charmer, but src enforces that as a veto at `on_declare_attack`, not by filtering offers, so One is still listed.
- **EXPECTED_14 = `PREVENTED`**. XPHB Charmed: "You can't attack the charmer", and One is the charmer. The declaration is vetoed before any roll, consistent with the empty script, and src returns the `PREVENTED` constant for a vetoed attack.
- **EXPECTED_15 = unsettled**. It turns on whether an attack Charmed refuses counts as having "made" the extra attack for "You can make this extra attack only once per turn".
  - If the refused attempt uses it up: `[]`.
  - If it does not: Nick is still offered against One and Two. Read literally, "make this extra attack" favours this, since no attack was made.
  - Neither the quote nor XPHB Light or Charmed says which. The shared `Attack` code in src does not mark the Light attack as made when it is vetoed, so `[]` would need Nick's own bookkeeping, which I may not read.
  - The assertion's form (`== EXPECTED_15` against freshly built offers) hints at `[]`, but that is not a derivation from the rules.

**Push**

Common setup: Hero is at cell 0 and Foe at cell 1, 5 ft apart. Attack is d20 + 3 STR (16) + 3 PB (level 5) = d20 + 6 against AC 15. Greatclub damage is 1d8 + 3. Nothing is declared APPROXIMATED, so no value is derived under an approximation.

- EXPECTED_1 = 8. XPHB attack roll: 9 + 6 = 15 meets AC 15, a hit. XPHB weapon damage roll: 5 (1d8) + 3 STR = 8. Push adds no damage and rolls nothing. Foe has no resistance.
- EXPECTED_2 = `away`, the row's parameter (15 / 10 / 15 for the three rows). It is the 5 ft start plus the feet pushed "straight away from yourself". Foe is Medium, so "Large or smaller" holds, and nothing stands behind it.
- EXPECTED_3 = 15. No `feet` given, so the declared default of 10 applies: 5 + 10. Quote: "up to 10 feet".
- EXPECTED_4 = 10. `feet` = 5 is a legal choice under "up to 10 feet": 5 + 5.
- EXPECTED_5 = 15. `feet` = 30 exceeds the clause "up to 10 feet", so the push is capped at 10: 5 + 10. The parameter summary also says "up to 10 feet".
- EXPECTED_6 = `away`, the row's parameter (15 for Large, 5 for Huge). The script [9, 5] hits as in EXPECTED_1, with the default 10 ft push.
- EXPECTED_7 = 15. Large qualifies under "if it is Large or smaller". Its 2x2 footprint is anchored at cell 1, so its nearest edge starts 5 ft away. The nearest compass direction is straight along x, so 5 + 10.
- EXPECTED_8 = 5. Huge is not "Large or smaller", so there is no push. Its footprint is anchored at cell 1, so the nearest edge stays 5 ft away.
- EXPECTED_9 = 5. XPHB attack roll: 8 + 6 = 14 is below AC 15, a miss. "If you hit a creature" is not met, so there is no push and no damage die is scripted.
- EXPECTED_10 = 5 in all three cases. Each attack hits (9 + 6 = 15; the 5 is the damage die), but Foe is not moved:
  - `masters=False`: XPHB "Mastery Properties" (outside the quote) lets only a character with a feature such as Weapon Mastery use the property.
  - `declines=True`: "you can push" is optional.
  - `feet=0`: "up to 10 feet" allows 0, so 5 + 0.

**Sap**

Shared numbers:
- Foe attacks with the Rapier at +3 (Str and Dex 10, proficiency +3 at level 5), damage 1d8+0.
- Hero and Other attack with the Longsword at +6 (Str 16, proficiency +3), damage 1d8+3.
- Every AC is 15. APPROXIMATED is empty, so nothing below is derived under an approximation.
- Rules outside the quote: XPHB Attack Rolls (a total equal to or above AC hits), Damage Rolls (weapon die plus ability modifier), Advantage/Disadvantage (roll 2d20, use the lower; several sources still mean only two dice), Critical Hits (only a natural 20 on the die used), Weapon Mastery (a property works only for a wielder who has mastered the weapon).

**EXPECTED_1 = 8.** d20 9+6 = 15 hits AC 15. The d8 is 5, and 5+3 = 8. Sap adds no damage.

**EXPECTED_2 = 0 when second == 11, 4 when second == 12** (the one mask covers both parameter cases, so it must be an expression on `second`). "Disadvantage on its next attack roll" applies to whoever that roll is against, so it covers the attack on Other.
- d20s 20 and 11: use 11. 11+3 = 14 misses AC 15, so 0. There is no damage die in the script.
- d20s 20 and 12: use 12. 12+3 = 15 hits. The 20 is discarded, so no critical and one d8: 4+0 = 4.

**EXPECTED_3 = 4.** Sap covers only the "next attack roll", already spent on Other whether that hit or missed. One d20: 12+3 = 15 hits, and the d8 is 4, so 4+0 = 4.

**EXPECTED_4 = Outcome.HIT.** Hero's 8+6 = 14 misses, and Sap needs "if you hit". Foe has no Disadvantage. One d20: 12+3 = 15 hits (the 4 is the d8).

**EXPECTED_5 = Outcome.HIT.** Hero's 9+6 = 15 hits (d8 5), but he has not mastered the Longsword, so no Sap (Weapon Mastery rule). Proficiency is a separate matter and still applies. Foe rolls one d20: 12+3 = 15 hits (the 4 is the d8).

**EXPECTED_6 = 1.** Hero hit in round 1 on his own turn (initiative 15). "Before the start of your next turn" runs to the start of his turn in round 2. At the end of Other's turn in round 1 (initiative 8) Foe has not attacked, so the one Sap effect remains. This counts Sap as one effect on Foe; nothing else in the fixture puts one there.

**EXPECTED_7 = 0.** At the start of Hero's round 2 turn the window "before the start of your next turn" has closed, so the effect is gone.

**EXPECTED_8 = Outcome.HIT.** Sap has expired, so one d20: 12+3 = 15 hits (the 4 is the d8).

**EXPECTED_9 = Outcome.MISS.** Hero (9+6 = 15) and Other (9+6 = 15) both hit and both Sap. Two sources of Disadvantage still mean 2d20 (Advantage/Disadvantage rule): 20 and 11, use 11. 11+3 = 14 misses. It is a plain miss, because the die used is not a natural 1.

**EXPECTED_10 = Outcome.HIT.** Both Saps named the same "next attack roll", the one just made, so both are spent and neither carries over. One d20: 12+3 = 15 hits (the 4 is the d8).

**EXPECTED_11 = Outcome.MISS.** Hero's Sap (round 1, his turn) lasts until his round 2 turn starts. Other's Sap, landed on Foe's turn, ends when Other's round 1 turn starts ("your" is each wielder's own turn). At the start of Other's round 1 turn, Other's has ended but Hero's still holds. Foe rolls 20 and 11, uses 11: 11+3 = 14 misses.

**EXPECTED_12 = None.** The assertion is `is not EXPECTED_12`, i.e. that a debuff profile is declared. Sap is a debuff on an enemy that the vocabulary can express, and `Feature.DEBUFF_PROFILE` is `None` only when there is no such profile.

**EXPECTED_13 = Perturbation(their_disadvantage=True, targets="target", duration=Duration.until_start_of_next_turn_of(HERO)).**
- `their_disadvantage`: "that creature has Disadvantage on its next attack roll"; the field covers the rolls an enemy creature makes.
- `targets="target"`: the creature hit.
- `duration`: "before the start of your next turn", where the wielder's seat is HERO.
- No save, repeat, concentration or ends_on_damage, since the quote has none.
- The vocabulary has no field for "next attack roll" only, so the profile cannot show that limit.
- **Unsettled:** whether the author also sets the optional `max_targets=1`. The quote's single creature is already given by `targets="target"`, so I derive it left at its default `None`, but the equality turns on that spelling and not on the rule.

**Slow**

Common to all: a longbow shot is d20 + 3 (Dex 16) + 3 (proficiency, level 5) against AC 15 (XPHB "Attack Rolls"). Script [9, 5] gives 9 + 6 = 15, which equals AC and hits; d8 = 5, + 3 Dex = 8 Piercing (XPHB "Damage Rolls"). Range is 30 ft or 60 ft at most, inside the 150 ft normal range, and Dex 16 meets Heavy's 13, so there is no Disadvantage. The foe's base Speed is 30 (`StatBlock.speed_ft` default; the fixture sets none). Turn order is HERO 15, FOES 10, LATER 8. "You can reduce" is optional: every value showing a reduction assumes the wielder takes it. The test binds no policy that could decline. APPROXIMATED is empty, so no value rests on an approximation.

- **EXPECTED_1 = 8.** d20 9 + 6 = 15 hits AC 15; d8 5 + 3 = 8. The foe has no defence against Piercing.
- **EXPECTED_2 = 20.** "If you hit ... and deal damage ... reduce its Speed by 10 feet": 30 - 10.
- **EXPECTED_3 = 20.** "Until the start of your next turn": the end of round 1's last turn is still before Hero's round 2 turn, so 30 - 10.
- **EXPECTED_4 = 30.** Start of Hero's next turn (round 2): the reduction ends.
- **EXPECTED_5 = 20.** Both of Hero's shots hit for 8. "If the creature is hit more than once ... the Speed reduction doesn't exceed 10 feet": 30 - 10, not 30 - 20.
- **EXPECTED_6 = 20.** Other's shot also hits for 8, while Hero's reduction still runs. The cap reads "hit more than once by weapons that have this property", so it covers different wielders: 30 - 10.
- **EXPECTED_7 = 20.** Hero's reductions end at the start of Hero's round 2 turn. Other's, made on Other's round 1 turn, lasts until the start of Other's round 2 turn: 30 - 10.
- **EXPECTED_8 = 30.** Start of Other's round 2 turn: the last reduction ends.
- **EXPECTED_9 = 20.** Other hit on the foe's round 1 turn, before Other's own round 1 turn, so Other's "next turn" is that round 1 turn and its reduction ends at its start. Hero's, from Hero's round 1 turn, still runs: 30 - 10.
- **EXPECTED_10 = 30.** Start of Hero's round 2 turn: Hero's reduction ends, and Other's had already ended in round 1.
- **EXPECTED_11 = 30.** d20 8 + 6 = 14 misses AC 15, so no damage die is scripted. "If you hit" is not met, so there is no reduction.
- **EXPECTED_12 = 0.** 15 hits and d8 5 + 3 = 8 Piercing is rolled, but the foe is Immune to Piercing (XPHB "Immunity": it doesn't affect you in any way), so it takes 0.
- **EXPECTED_13 = 30.** The shot hit but dealt no damage. "And deal damage to it" is not met, and the earlier shot missed, so there is no reduction.
- **EXPECTED_14 = 30.** New fight with `masters=False`: the shot hits for 8, but Hero has not mastered the Longbow. XPHB "Mastery Properties" (outside the quote): a mastery property is usable only by a character with a feature, such as Weapon Mastery, that unlocks it. No reduction.

Unsettled: none.

**Topple**

topple (APPROXIMATED is empty, so nothing below is derived under an approximation)

- **EXPECTED_1 = 10**
  - Strike rolls [9, 3, 4]. XPHB attack rolls: d20 9 + Str 3 + PB 3 = 15 against AC 15, which hits because equalling AC hits.
  - XPHB damage rolls: Maul 2d6 = 3 + 4, + Str 3 = 10 Bludgeoning. The foe has 60 HP and no resistance. The quote adds no damage, so this is the same for both saves and both sizes.

- **EXPECTED_2 = the row's `falls` parameter** (True for d20 13, False for d20 14, at both sizes)
  - "On a failed save, the creature has the Prone condition". The quote has no size limit, so Huge behaves like Medium.
  - The scripted world d20 is the Constitution save.

- **EXPECTED_3 = True** (save d20 13)
  - DC = "8 plus the ability modifier used to make the attack roll and your Proficiency Bonus" = 8 + 3 (Str) + 3 = 14.
  - Save: 13 + Con 0, with no save proficiency = 13 < 14. It fails, so the foe is Prone.

- **EXPECTED_4 = False** (save d20 14)
  - 14 + 0 = 14 against DC 14. XPHB saving throws: equalling the DC succeeds, so the foe is not Prone.

- **EXPECTED_5 = True**
  - Attack 9 + 6 = 15 hits AC 15. Damage 3 + 4 + 3 = 10 against 10 HP leaves 0.
  - XPHB "Dropping to 0 Hit Points": a monster dies at 0 HP. The foe is not a player character (the fixture leaves the flag False). With the save script empty, no save may be rolled for the dead target.

- **EXPECTED_6 = None**
  - The assertion is `is not None`. `Feature.DEBUFF_PROFILE` defaults to None, meaning "no debuff, or does not fit the vocabulary". The quote imposes a condition on an enemy behind a save, so a profile should be declared.
  - This rests on the declaration convention in `features/base.py`, not on a rules number.

- **EXPECTED_7 = unsettled as a whole value; partly derived**
  - Settled by the quote: a `Perturbation` that gives the enemy `Condition.PRONE`, gated by a `Save` on `Ability.CONSTITUTION` at DC 14 (8 + 3 + 3), with no repeated save (the text has none).
  - Unsettled, the duration: the quote states none. XPHB Prone lasts until the creature spends movement equal to half its Speed to stand, normally on its own next turn. The value turns on whether the profile leaves the duration out or approximates it with a `Duration` (the test imports `Duration`), and if so which: until the start or the end of the foe's next turn, or some number of rounds.
  - Unsettled, the constructor form: `features/perturbation.py` is outside the files I may read, so I have not confirmed the field names or whether other fields are set (for example, Advantage for attackers within 5 feet).

**Vex**

Common numbers: Hero attacks at Dex +3 (Finesse, XPHB "Finesse") + proficiency +3 (XPHB "Proficiency") = +6 against AC 15, so a hit needs a natural 9. The Rapier deals 1d8+3 Piercing. APPROXIMATED is empty, so no value is derived under an approximation. "Advantage" means XPHB "Advantage": roll two d20s, use the higher.

1. EXPECTED_1 = **8**. First attack, no Vex yet, so one d20: 9+6 = 15 hits AC 15. The d8 shows 5, and 5+3 = 8. This hit deals damage, so it grants Vex.
2. EXPECTED_2 = **Outcome.MISS**. "Advantage on your next attack roll against that creature": d20s 2 and 8, keep 8. 8+6 = 14 < 15. Both faces are d20s, no damage die.
3. EXPECTED_3 = **Outcome.MISS**. "Next attack roll" was used up by the miss before it, and that miss granted nothing. One d20: 8+6 = 14 < 15.
4. EXPECTED_4 = **8**. Advantage from the opening hit: d20s 2 and 9, keep 9. 15 hits; d8 5, and 5+3 = 8.
5. EXPECTED_5 = **8**. The previous hit used up the old Advantage, but it also hit and dealt damage, so it granted a new one. d20s 2 and 9, keep 9. 15 hits; d8 5, and 5+3 = 8.
6. EXPECTED_6 = **Outcome.MISS**. "Against that creature": the attack on Two (one d20, 9, hit, d8 5) does not use up the Advantage against One. d20s 2 and 8, keep 8. 14 < 15.
7. EXPECTED_7 = **Outcome.MISS**. The hit on Two granted a separate Advantage against Two, which the attack on One does not use. d20s 2 and 8, keep 8. 14 < 15.
8. EXPECTED_8 = **1**. Hit on Hero's own turn in round 1, so "your next turn" is round 2's. "Before the end of" it means the benefit still stands at that turn's start. The count assumes the benefit is held as one effect on Hero, which is how the test reads it.
9. EXPECTED_9 = **Outcome.MISS**. Hero's round 2 turn has ended, so the unused Advantage is gone. One d20: 8+6 = 14 < 15.
10. EXPECTED_10 = **1**. Hit in round 2 on the turn of initiative 20, before Hero's 15. Hero's "next turn" is therefore round 2's own, and at its start the benefit still stands (one effect, as in 8).
11. EXPECTED_11 = **0**. The end of that same round 2 turn is "the end of your next turn", so the benefit is gone. It does not last into round 3.
12. EXPECTED_12 = **0**. The opening [8] is 14, a miss, so it grants nothing and this attack rolls one d20: 9+6 = 15 hits. d8 5, and 5+3 = 8 Piercing, reduced to 0 by XPHB "Immunity".
13. EXPECTED_13 = **Outcome.MISS**. "And deal damage to the creature": the hit dealt 0, so there is no Vex. One d20: 8+6 = 14 < 15.
14. EXPECTED_14 = **Outcome.MISS**. masters=False: XPHB "Mastery Properties" are usable only by a character with a feature that unlocks them for the weapon (Weapon Mastery), which is outside the quote. The [9, 5] hit grants nothing. One d20: 8+6 = 14 < 15.
15. EXPECTED_15 = **None**. Not a rules value. `BUFF_PROFILE` in `src/dndsim/features/base.py` is `None` for a feature that is no buff or does not fit the vocabulary. Vex gives its owner Advantage, so it is a buff, and the assertion is that a profile is declared. This assumes the vocabulary can express it.
16. EXPECTED_16 = **unsettled** as a literal. It turns on the fields and defaults of `Perturbation` (`src/dndsim/features/perturbation.py`), which I may not read. The quote does settle its content: Advantage on the owner's attack rolls, for one attack ("your next attack roll"), against the one creature hit, lasting until the end of the owner's next turn, i.e. `Duration.until_end_of_next_turn_of(HERO)`. It has no saving throw, no bonus to hit and no bonus damage. What stays open is how `Perturbation` spells the one-attack limit and the one-target limit, and whether it has a field for each.
