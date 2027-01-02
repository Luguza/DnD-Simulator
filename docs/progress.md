# Task queue

Milestone branch: `milestone/m3-w4`

The serial work queue. **Exactly one row is `next`.** A task's own pull request
flips its row to `done` and the first row below it that is not `done` to
`next`, and a run that takes two small rows flips both
(`docs/workflow.md` § Two small rows in one run). A row already `done` because
it ran ahead of its place, as `w2a` and `w2d` did, is skipped. Merging is what advances the queue, so the ledger cannot
desync from git: advancing it *is* a merged diff. Task PRs merge into the milestone branch named above, so the live
queue is the copy on that branch; the one on `main` is the queue as of the last
milestone (`docs/workflow.md` § The milestone branch).

A `⏸` row is a plan review, run by the loop (`docs/workflow.md` § Plan
reviews). A **milestone review** also merges the milestone PR into `main` and
carries on; its row must say `milestone review`, and its PR sets the line above
to the next milestone's branch. A milestone PR the loop could not merge stays
ready and halts the chain until it merges (`docs/workflow.md` § Plan reviews),
whatever row is `next`. A `held`
row halts it too, and while one stands **no row is `next`** — the row below a
held task advances only when that task's diff merges, and a `next` row sitting
under a hold is an invitation to start work on a dependency that never landed.

Statuses: `done` · `next` · `queued` · `held` (blocked, see the PR).

| # | Task | Status | PR |
|---|---|---|---|
| 1 | w1a — `Creature`, `StatBlock`, `ActionEconomy` | done | #21 |
| 2 | w1e — damage resolution order completed 🔒 | done | #24 |
| 3 | w1f — attack pipeline 🔒 | done | #27 |
| — | ⏸ plan review — the critical-path pair | done | #30 |
| 4 | w1c — `Effect`, `EffectStore`, stacking | done | #31 |
| 5 | w1b — resources, `SpellSlots`, `transaction()` | done | #32 |
| 6 | w1d — grid geometry completed | done | #41 |
| — | ⏸ plan review | done | #42 |
| 7 | w1g — saving throws, DCs, save-for-half | done | #45 |
| 8 | w1h — the 15 combat conditions | done | #46 |
| 9 | w1i — structured event log | done | #50 |
| — | ⏸ plan review | done | #51 |
| 10 | w1j — dying, death saves, healing, temp HP | done | #52 |
| 11 | w1l — docstrings cut back to their own code | done | |
| 12 | w1k — M0 re-measure 🔒 | done | |
| — | ⏸ **M0 / W1 milestone review** — before any W2 task | done | |
| 13 | w2i — the M0 levers 🔒 | done | |
| 14 | w2b — `Action` Commands and the stabilise | done | |
| 15 | w2c — turn loop, initiative, the turn-boundary debts 🔒 | done | #62 |
| 16 | w2c2 — opportunity attacks and the walk 🔒 | done | #66 |
| — | ⏸ plan review — and the M0 budget revision (`docs/questions.md` #10) | done | #70 |
| 17 | w2e — the APL compiler 🔒 | done | #71 |
| 18 | w2a — content ACL | done | #67 |
| 19 | w2d — `TargetDummy` | done | #65 |
| 20 | w2f2 — the imported weapons in the engine 🔒 | done | |
| 21 | w2a2 — class, background and feat facts, a weapon's category | done | |
| 22 | w2f — build schema and `Character` | done | |
| — | ⏸ plan review | done | |
| 23 | w2i2 — the W2 levers 🔒 | done | |
| 24 | w2j — Unarmed Strike, Shove, Grapple, escaping, standing up, the Unconscious Shield | done | |
| 25 | w2j2 — passing through, Difficult Terrain, the drag 🔒 | done | #88 |
| 26 | w2k — what a build carries 🔒 | done | #90 |
| 27 | w2g — runner, `SimResult`, the API, the M1 golden | done | #92 |
| 28 | w2g2 — the dummy's turn routine | done | |
| 29 | w2h — the CLI | done | |
| — | ⏸ **M1 / W2 milestone review** | done | |
| 30 | w3n — the runner's levers 🔒 | done | |
| 31 | w3m — options under one gate id | done | |
| 32 | w3a — golden harness, `scripted_rng`, the content pin | done | |
| 33 | w3c — generated `docs/hooks.md` and `docs/apl.md` | done | #106 |
| 34 | w3d — reference exemplars 🔒 | done | |
| — | ⏸ plan review | done | |
| 35 | w3o — a build's features reach the fight | done | |
| 36 | w3h — interaction matrix v1 🔒 | done | |
| 37 | w3i — CI benchmark gate | done | |
| 38 | w3k — reviewer-pass harness | done | #116 |
| 39 | w3e — paper pass 🚀 → 🔒 | done | |
| 40 | w3p — who is where, and who sees whom 🔒 | done | |
| 41 | w3q — what an attack, a save or a check is 🔒 | done | |
| 42 | w3r — a d20 already rolled 🔒 | done | |
| — | ⏸ plan review | done | |
| 43 | w3s — the damage already in the bag 🔒 | done | |
| 44 | w3t — a handler starts something 🔒 | done | |
| 45 | w3u — what the policy chose, Commands that change 🔒 | done | |
| 46 | w3v — how long an effect lasts, and movement 🔒 | done | |
| 47 | w3w — the new hooks 🔒 | done | |
| 48 | w3x — the levers of the hook rows 🔒 | done | #135 |
| 49 | w3f — the freeze, the `Perturbation` vocabulary 🔒 | done | #136 |
| — | ⏸ plan review | done | #137 |
| 50 | w3g — the feature-authoring skill 🔒 | done | #138 |
| 51 | w3b — feature linter, no-op detector, `check` | done | #139 |
| 52 | w3l — statistical harness | done | #140 |
| 53 | w3j — the canary batch 🚀 | done | #141 |
| — | ⏸ **M2 / W3 milestone review** | done | #142 |
| 54 | w4i — conditions that keep their own ends, and the swaps 🔒 | done | #143 |
| 55 | w4k — a move granted in the middle of a turn 🔒 | done | #145 |
| 56 | w4j — which trials a run measures | done | #146 |
| 57 | w4a — weapon masteries 🚀 | done | #147 |
| — | ⏸ plan review — the first batch of the grind | done | #148 |
| 58 | w4b — fighting styles and martial feats 🚀 | done | #149 |
| 59 | w4c — Barbarian 🚀 | done | #150 |
| 60 | w4d — Fighter, Champion, Psi Warrior 🚀 | done | #151 |
| — | ⏸ plan review | done | #152 |
| 61 | w4d2 — Battle Master 🚀 | done | #153 |
| 62 | w4l — what an attack is made with, and Speed halved 🔒 | done | #154 |
| 63 | w4e — Assassin, Soulknife 🚀 | done | #155 |
| — | ⏸ plan review | done | #156 |
| 64 | w4f — Monk 🚀 | done | #157 |
| 65 | w4f2 — Monk subclasses 🚀 | done | #158 |
| 66 | w4h — species traits 🚀 | done | #159 |
| — | ⏸ plan review | done | #160 |
| 67 | w4m — what the feats ask of the engine and the Builder 🔒 | done | #161 |
| 68 | w4b2 — general combat feats 🚀 | done | #170 |
| 69 | w4n — what the owner's answers change 🔒 | next | |
| 70 | w4g — slice integration, the triage of what was declared 🔒 | queued | |
| — | ⏸ **M3 / W4 milestone review** | queued | |

Order within W1 is the critical path first (`w1e → w1f`, the two 🔒 tasks
everything downstream trusts), then the three files W0 left as first cuts, then
the leaves. `w1k` depends on `w1a`–`w1g`, `w1i` and `w1j`, which is why it is
last: every row that prices itself has to have landed before the totalling.

Order within W2 is `w2i` first — the engine-side levers `w1k`'s shortfall
names, so no W2 row prices itself against a larger deficit than it need be — then
the critical path (`w2b → w2c → w2c2 → w2e`, the turn loop and the APL everything
after them runs on), then the leaves, with `w2g`, `w2g2` and `w2h` last because they
depend on nearly everything else. `w2g` carries the M1 golden
(`docs/decisions.md` § The M0 / W1 milestone review); its spec correction
split the dummy's turn routine off as `w2g2`, after it (`docs/decisions.md`
§ The `w2g` spec correction). The W2 mid-wave review
split `w2f2` off `w2f`, added `w2j`, and moved the second gate to after `w2f`
(`docs/decisions.md` § The W2 mid-wave review). `w2f`'s spec correction put `w2a2` ahead of it:
the content a build is checked against (`docs/decisions.md` § The `w2f` spec
correction). `w2j`'s spec correction split the walk off it as `w2j2`, ahead of
`w2g`, whose golden would otherwise move under it (`docs/decisions.md` § The
`w2j` spec correction).

Order within W3 is `w3n` first — the runner's levers, so the rows after it that
run fights run them on a measured runner — then `w3m`, the APL key that must
exist before any build file outside `builds/` does, then the leaves `w3a`,
`w3c` and `w3d`, then the paper pass and the registry freeze it feeds (`w3e →
w3f`), with a gate between the exemplars and the paper pass and another before
the skill, then `w3g`, `w3b`, `w3l` and the canary `w3j`, which measures M2
(`docs/decisions.md` § The M1 / W2 milestone review). The plan review after `w3d` put
`w3o` first after it: the build that attaches a feature, which `w3l` and
`w3g` are written against (`docs/decisions.md` § The plan review after w3d).
`w3f`'s spec correction split the gaps the paper pass found off it as
`w3p`–`w3w`, ahead of it
(`docs/decisions.md` § The `w3f` spec correction); the gate after `w3u` was
dropped (`docs/decisions.md` § Fewer runs for small rows). The plan review after `w3r`
put `w3x` between them and the freeze: what they add to the hot path is taken
back once, on the finished shape (`docs/decisions.md` § The plan review after w3r).

Order within W4 is the three rows the canary left first, `w4i` and `w4k` because
a batch written before them is approximated and then rewritten, `w4j` because
every batch adds trials. Then the masteries, which the martial classes and feats
lean on, alone before the first gate; then the classes, with the species and the
general feats last, since no class waits for them, and the feats after the species, whose
row edits the Builder too (`docs/decisions.md` § The M2 / W3
milestone review). The plan review after `w4d` put `w4l` before the Soulknife and the Monk,
which it is for, and a gate more after the species (`docs/decisions.md` § The plan review
after w4d), and the one after `w4h` put `w4m` before the general feats, for the same reason
(§ The plan review after w4h). `w4b2` put `w4n` after itself: what the owner's answers
of 2027-01-02 change in the engine, before `w4g` reviews the slice (`docs/decisions.md` § w4b2).
