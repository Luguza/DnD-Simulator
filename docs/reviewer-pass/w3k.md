# The derivers' workings — w3k

The tables they belong to are in [`docs/decisions.md`](../decisions.md) § w3k.

**Uncanny Dodge** — Fighter STR 18 (+4), prof +3, Greatsword 2d6+4; Rogue AC 15, 40 hp.
1 HIT (10+4+3=17) · 2 11 (3+4+4) · 3 5 (11//2) · 4 35 · 5 True (asked on the gate) · 6 False (Reaction spent) · 7 CRITICAL_HIT · 8 8 (4d6 of 3s +4 = 16, halved whole) · 9 11 (refused) · 10 True · 11 11 (no Reaction) · 12 5 · 13 11 (one Reaction per round) · 14 24 · 15 MISS (10<15) · 16 5 (damage on a miss is not a hit) · 17 True · 18 9 (no attack roll) · 19 True · 20 11 · 21 9 · 22 True.

**Rage** — the re-run, on the file blinded with the `parametrize` cases masked (numbering is the re-run's). STR 16 (+3), DEX 18 in the Dagger test; prof +2 at 1, +4 at 9; Greatsword 2d6, Dagger 1d4 Finesse; dummy AC 15, Barbarian 40 hp. Tables checked against XPHB: Rages 2,2,3,3,3,4×6,5×5,6×4; Rage Damage +2×8, +3×7, +4×5 — match.
1 `rages` (a fresh creature has every use) · 2 2 (Rages column, level 1) · 3 3 (level 3) · 4 4 (level 6) · 5 5 (level 12) · 6 6 (level 17) · 7 6 (level 20; XPHB, not 2014's Unlimited) · 8 HIT (10+3+2=15) · 9 {WEAPON 12, RAGING 2} (4+5+3; Rage Damage +2, a Strength weapon attack) · 10 14 · 11 {WEAPON 5, RAGING 3} (level 9: 8+3+4 hits; 1+1+3; +3) · 12 8 · 13 CRITICAL_HIT · 14 {WEAPON 11, RAGING 2} (4d6 of 2s +3; Rage Damage flat, not doubled) · 15 13 · 16 HIT (Dagger off DEX +4: 9+4+2) · 17 {WEAPON 7} (3+4; not "an attack using Strength") · 18 7 · 19 {WEAPON 12} (not raging) · 20 `taken` · 21 40 − `taken` · 22 4 (Slashing resisted, 9//2) · 23 4 (Piercing) · 24 4 (Bludgeoning) · 25 9 (Fire not resisted) · 26 1 (one of two uses spent) · 27 1 (one Raging effect) · 28 1 (a Bonus Action while raging is "Take a Bonus Action to extend", no use spent — flagged thin: the quote's "on your next turn"; same deadline either way) · 29 1 (no second effect) · 30 False (the Bonus Action spent) · 31 False (no uses left) · 32 9 (Incapacitated ended it: no Resistance) · 33 [] · 34 [] (removing Incapacitated does not restore it) · 35 9.
All 35 agree with the key.

**Sneak Attack** — level 5, DEX 16, prof +3, Sneak Attack 3d6 (table matches XPHB); dummy AC 15.
1 HIT · 2 {WEAPON 8, SNEAK 15} · 3 23 · 4 CRITICAL_HIT · 5 {WEAPON 5, SNEAK 12} (Sneak dice doubled) · 6 17 · 7 {WEAPON 8} (no Advantage) · 8 {WEAPON 8} (cancelled) · 9 HIT\* · 10 {WEAPON 4}\* · 11 HIT (Longbow, 30 ft) · 12 {WEAPON 10, SNEAK 6} · 13 (MISS, 0, {}) · 14 {WEAPON 8, SNEAK 15} · 15 {WEAPON 8} (once per turn) · 16 {WEAPON 8, SNEAK 3} (another creature's turn is a turn) · 17 {WEAPON 4}\* · 18 {WEAPON 8, SNEAK 15} (an ineligible hit does not spend it) · 19 23 · 20 11 (all Piercing, 23//2).
\* as the engine stands; under XPHB "Heavy" 9 is MISS and 10 `{}` — debt #93.
