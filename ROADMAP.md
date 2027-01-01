# Roadmap & Delegation Plan

Companion to [DESIGN.md](DESIGN.md). This document sequences the build so that
**decisions with the widest blast radius are made first**, and every interface a
later agent depends on exists — in code, not prose — before that agent starts.

105 tasks across 9 waves, `W0`–`W8`. DESIGN.md § Build order is the one-table
summary; this is the operational detail.

## Sequencing principles

1. **Vocabulary before everything.** `rules/enums.py` and the hook registry are
   imported by all ~650 content implementations. A rename after the grind begins
   is a mass edit; a rename in W0 is free.
2. **Interfaces are code, not documents.** A wave is only "done" when its public
   types exist and are importable, so the next wave's agents can write against a
   real signature instead of a description of one.
3. **Prove the expensive constraint against a hostile case.** The performance
   budget is validated in W0 on a creature with ~25 attached features, an
   8-condition APL and real movement — never on a stub. A stub clears the budget
   trivially and proves only that the harness runs, which spends the one
   milestone whose whole purpose is to make revision cheap. That is why `w0g2`
   pulls a first cut of the creature, the damage pipeline and the grid into W0:
   a spike cannot be hostile against machinery that does not exist yet.
4. **The paper pass gates the grind.** All ~400 combat-relevant features are
   classified to a hook *before* any batch authoring starts. This is what
   prevents hook drift, and it is cheap only if it happens before the API is
   frozen.
5. **Nothing is frozen until an outsider has used it.** M2 is not reached by
   inspecting three hand-built exemplars; it is reached when a canary batch —
   one small, semi-disposable slice authored by an agent that has never seen the
   API — comes back needing no correction. A wrong API found in the sixth
   parallel batch costs six times a wrong API found in the first.
6. **Serialise the risky, parallelise the repetitive.** W0 and W3 are
   single-owner; W1–W2 are delegable but tightly sequenced. W4 onward fans out to
   many agents with near-zero coordination cost, because by then the contract is
   fixed and the work is mechanical.
7. **A stand-in is a budget only if a named task re-measures it.** `w0i` stated
   this of the APL compiler — "a stand-in that a later task has to beat is a
   budget; a stand-in nobody re-measures is a stub" — and W0 then produced sixteen
   more of them, among them a literal `armour_class`, a hand-sequenced attack, a
   hardcoded greatsword, two protocols too narrow for real features, a
   `refuse_pending()` that raises where `w1c` will apply, and derived stats
   recomputed per attack.
   None of those were wrong to write; all of them are invisible once the file
   around them grows. Every one is now in § The W0 debt register with the task
   that retires it, and a first cut written from here on gets a row there in the
   same commit.
8. **A seam for a later wave is cut in the wave that owns the file.** W8 derives
   the APL by search, and needs three things from W2 — an `Apl` that can be built
   programmatically and serialised back, the reserved `best_scored` action id,
   and an API that takes an explicit seed list and returns per-seed results — all
   near-free in `w2e`/`w2g`, and the reserved id a schema migration across every
   file in `builds/` once builds exist in git (the other two are signatures every
   later caller is built against, which is its own reason to cut them early).
   **One seam lands in W3 instead, and it is the expensive one to miss**: the
   closed `Perturbation` vocabulary the scorer reads off a buff or debuff
   feature (`w3f`, `w3g`, `w3b`, `w3l`). It is authoring surface rather than a
   signature, so declaring it after the grind is a retrofit across
   every buff in `features/` — written by whichever agents happen to be free,
   months after the authors who understood the features moved on. The rule
   generalises: when a later wave's requirement is *known* and costs a signature
   rather than a design, it goes in now — but only the signature. Speculative
   generality is still the enemy; a known consumer is not speculation.
9. **The reviewer is the bottleneck, not the agents.** Roughly 198 nominal
   agent-days funnel through one person, so every deliverable is designed to be
   *reviewable in minutes* — disposition tables, quoted citations, arithmetic
   written out in goldens, a hard file-size cap. Batches are sized for a review
   sitting (15–25 features), not for agent capacity. A batch nobody has the
   attention left to check is worth less than half the batch, checked.
10. **A cost is actionable only if the task that added it attributes it.**
   Principle 7 makes a stand-in a budget by naming who re-measures it; this is
   the same move in the other direction. `w1f` priced the completed attack
   pipeline at 5.5% of the rate and named which 1.8% of that was `_seal()`, so
   the one piece worth inlining if the budget gets tight is identified and the
   rest is known to be the pipeline being complete (`docs/decisions.md` § w1f).
   M0's whole headroom was 5%. Had five W1 tasks each spent 2% and only `w1k`
   measured, the gate would report a shortfall with five candidate causes and no
   way to choose between them — and the cheapest thing to do with an
   unattributed shortfall is lower the budget, which DESIGN.md § Biggest risks
   names as the failure mode to watch for. So a task that touches the hot path
   runs the spike paired on its own container and records what it cost, the way
   `w1f` did.
   **And it records a deterministic witness beside the rate, because on three
   tasks out of three the rate alone could not carry the claim.** `w1b` measured
   −0.2% against pair-to-pair ratios spanning −6.2% to +5.8%, `w1c` −0.3% against
   −2.5% to +1.2%, and `w1d` +0.6% against −15.1% to +17.4% on a container whose
   baseline wandered between 21.5k and 26.7k within one session. Eight to
   fourteen paired runs per task bought "not distinguishable from zero" three
   times, which is the right conclusion and not an attribution. What did the
   attributing was deterministic: `w1d`'s first cut cost 3.5% of the rate and the
   profile said why without the noise — `distance_ft` from 21 ms to 74 ms
   cumulative, 133k Python calls added — and the fix is quoted to `w1k` as 1.678M
   calls to 1.632M rather than as a percentage, because that number means the
   same thing on another machine. So the record carries **the Python call count
   over a fixed spike run and the cProfile cumulative time of the functions the
   diff touched, both before and after**, and the paired rate stays as the check
   that the deterministic story is not missing something the interpreter does
   off-path. Where the two disagree the deterministic one is the finding and the
   rate is the noise — unless the diff changed no call count at all, which is
   itself the answer (`docs/decisions.md` § w1b, § w1c, § w1d).
   **The paired runs alternate which arm goes first, and call counts are
   compared within one keying mode.** `w1g` found the within-pair order
   alone worth about 3%, and that cProfile reports the whole run's
   count at one of two values that differ by one generated constructor — so a
   fixed-order protocol measures the order, and a call-count delta smaller than
   that gap needs a fixed-seed run per arm (`docs/decisions.md` § w1g, What it
   cost the benchmark). The method lived only in that record, and `w1i`, the
   next priced task, ran its triples in one fixed order.
   **A cost is priced by removing it from the spike, not by timing it alone.**
   `w1k` multiplied per-call prices taken in a tight loop by their counts, as
   `w1b`'s record prescribed, and the product came to about 2.5× short of what
   ablating the same three costs from the spike took back — uniformly, so it is
   the method and not a miswired component. A microbenchmark is a lower bound;
   the ablation is the attribution (`docs/decisions.md` § w1k, The rate, and the
   attribution).
   **`tests/bench/pair.py` is the paired run**, against a worktree of the
   milestone branch: it alternates the arms, relaunches both processes, and
   prints the call counts and the witness beside the ratio. A process keeps the
   speed it started with, so one long pair of processes repeats its own error:
   `w3q` recorded a median of 1.00 for a change that costs 3%
   (`docs/decisions.md` § The plan review after w3r). A ratio below 0.98 is a
   cost, and the record says which lines it is in.

## Delegation modes

| Mode | Meaning |
|---|---|
| 🔒 **Solo** | One owner, serial. High blast radius or cross-cutting; splitting it costs more than it saves. |
| 👥 **Delegable** | One agent, self-contained, clear inputs and outputs. Safe to hand off with a task packet. |
| 🚀 **Batch** | Many agents in parallel on disjoint files, following the authoring skill. Coordination cost ≈ 0. |

---

## Wave dependencies

The per-wave tables below carry the complete edge list in their **Depends**
columns; this is the shape those edges make. There are deliberately no dates:
effort is quoted in **nominal days** — one focused agent-session's worth of work
— and a nominal day is not a calendar day, so a chart with an axis of calendar
dates reads as wrong within a week and gets discounted along with everything
else on it.

```mermaid
flowchart TD
    W0["<b>W0 · Foundations</b><br/>scaffold, enums, RNG,<br/>timeline, hooks, contexts, dispatch,<br/>spike substrate, walking skeleton<br/><i>~19 nominal days · solo</i>"]
    M0{{"<b>M0</b> — architecture proven<br/>≥22k res/s on a 25-feature creature"}}
    W1["<b>W1 · Domain core</b><br/>creature, resources, effects,<br/>grid, damage, attack, saves,<br/>conditions, dying, log,<br/>M0 re-measure<br/><i>~18 nominal days</i>"]
    W2["<b>W2 · Orchestration</b><br/>importers, actions, turn loop,<br/>dummy, APL, builds,<br/>runner, API, CLI,<br/>M0 and W2 levers, what a build carries<br/><i>~23 nominal days</i>"]
    M1{{"<b>M1</b> — a level-5 Fighter<br/>kills a dummy, golden-verified"}}
    W3["<b>W3 · Freeze gate</b><br/>goldens, linter, docs, exemplars,<br/>paper pass, hook gaps, skill, stats<br/>harness, <b>canary batch</b>,<br/>runner levers, options,<br/>hook levers<br/><i>~34 nominal days · mostly solo</i>"]
    M2{{"<b>M2</b> — API frozen<br/>by a real batch, not by inspection"}}
    W4["<b>W4 · Martial grind</b><br/>Barbarian, Fighter, Rogue, Monk,<br/>masteries, feats, maneuvers, species,<br/>what the canary left<br/><i>~36 nominal days · fully parallel</i>"]
    M3{{"<b>M3</b> — martial slice complete"}}
    W5["<b>W5 · Spells + casters</b><br/>engine, then 8 classes and<br/>2 martial subclasses that cast,<br/>spells on demand<br/><i>~31 nominal days</i>"]
    W6["<b>W6 · Adventuring day</b><br/>rests, chaining, attrition,<br/>compare + sweep<br/><i>~6 nominal days</i>"]
    M4{{"<b>M4</b> — attrition v1<br/><b>the project's stated goal</b>"}}
    W7["<b>W7 · Monsters</b><br/>statblock parser, bestiary<br/><i>~7 nominal days</i>"]
    W8["<b>W8 · Policy derivation</b><br/>candidate generation, paired evaluation,<br/>scorer registry + control + party,<br/>fit, racing search,<br/>ablation, coordinate ascent<br/><i>~24 nominal days</i>"]
    M5{{"<b>M5</b> — attrition under a <b>derived</b> policy<br/>the number that is about the build"}}

    W0 --> M0 --> W1 --> W2 --> M1 --> W3 --> M2 --> W4 --> M3
    M3 --> W5
    M3 --> W6 --> M4
    M3 --> W7
    M4 --> W8 --> M5
    W5 -.->|"w8l only"| W8
    W5 -.->|"w7b only"| W7

    classDef gate fill:#1b5e45,stroke:#123f2f,color:#ffffff;
    classDef goal fill:#7f3f12,stroke:#5c2d0d,color:#ffffff;
    class M0,M1,M2,M3 gate;
    class M4,M5 goal;
```

**Nothing in W4 or later may start before M2**, and that is the single most
important scheduling constraint in the project. Once M3 lands, three branches run
independently, but for `w7b`'s dashed edge from W5: **W6 depends only on W4, not on W5**, so attrition against target
dummies — the v1 goal — is reachable with martials alone and does not wait for
casters. W7 likewise forks from W4, except `w7b`, the bestiary, which waits on `w5c`
(the Druid) because Wild Shape's forms are its consumer; that dashed edge holds
only `w7b`. Given enough agents, W5, W6 and the rest of W7 proceed concurrently.
**W8 joins after M4**, because it needs W6's objective function to
search against and W4's features to search over (its one dashed edge from W5 is
`w8l`, AoE placement, which is off the critical path to M5) — it is the one wave whose
position in the order is the inverse of its importance, and the compensation for
that is `w2e`/`w2g`'s seams rather than an earlier start.

### The critical path

`enums → hook registry → contexts → dispatch → spike substrate → walking
skeleton → perf spike → damage → attack → turn loop → APL → exemplars → paper
pass → hook gaps → authoring skill → feature linter → statistical harness →
canary batch → the grind → spell engine`

Everything on it is a decision that is expensive to revisit later; everything off
it can slip without blocking anyone. These entries were added to the chain after
review:

- **The walking skeleton** (inside `w0h`) puts a featureless creature through the
  real dispatch path and real damage pipeline before resources, effects or
  conditions exist. Without it, 25 tasks complete before anything runs end to
  end, and integration bugs surface at the most expensive possible moment.
- **The canary batch** (`w3j`) is the outsider that turns M2 from an assertion
  into a measurement.
- **The feature linter** (`w3b`) and **the statistical harness** (`w3l`) are what
  the canary is measured with, so it cannot start before either.
- **The spike substrate** (`w0g2`) is the price of the walking skeleton: it
  needs a creature and a damage pipeline, and a hostile spike needs a grid. First
  cuts of `creatures/`, `engine/damage.py` and `core/geometry.py` therefore move
  into W0, and `w1a` / `w1d` / `w1e` complete those files rather than creating
  them. The alternative — writing the damage order twice — breaks the one rule
  the design leans on hardest.
- **The movement observer** (`w0g3`) is the same argument one step further on.
  A grid the spike walks but that fires no triggers is a stub of the most
  flattering kind — the distance queries are paid for and the provocation they
  exist to produce costs nothing — so the audience half of `engine/triggers.py`
  moves into W0 alongside the substrate it measures against, and `w2c2` completes
  it (`w2c` before it in the plan's first cut; `docs/decisions.md` § The `w2c`
  spec correction). What did **not** move is the opportunity attack itself: it is a Command
  and Commands are `w2b`'s, which is the same boundary DESIGN.md § Module layout
  draws between `actions/` and `engine/triggers.py`.

---

## W0 — Foundations 🔒

One owner throughout. This wave decides the shape of every line of code written
afterwards.

| ID | Task | Mode | Depends | Produces (the interface) | Done when |
|---|---|---|---|---|---|
| w0a | Repo scaffold: `pyproject.toml`, ruff, mypy, pytest layout, `.gitignore` (`data/`), GitHub Actions | 🔒 | — | package importable, CI green | `uv sync` + `uv run pytest` pass on an empty suite |
| w0b | **Rules vocabulary**: `Ability`, `DamageType`, `Condition`, `Mastery`, `WeaponProperty`, `Size`, `School`, `Outcome`, PB table, slot table | 🔒 | w0a | `rules/enums.py`, `rules/constants.py` | every 2024 damage type, condition and mastery present; no string literals anywhere downstream |
| w0c | RNG protocol + `MersenneRng` (`PcgRng` as built, replaced by `w0i`) + `ScriptedRng`; dice tokeniser; **per-iteration seeding** `mix(master_seed, iteration_index)` | 🔒 | w0a | `core/rng.py`, `core/dice.py` | same seed ⇒ identical stream; `ScriptedRng` raises on over-draw; **a run reproduces byte-for-byte across different `--jobs` values** |
| w0d | Timeline: `TimeKey`, `TurnPhase`, `InitiativeKey` + the tie-break rule, `Duration` + named constructors, `ResetManager`, `Reset` scopes | 🔒 | w0b | `core/timeline.py` | `TURN` vs `OWN_TURN` semantics covered by tests; `through_phase` proven in both directions; **a creature entering or leaving the order moves nobody else and invalidates no resolved `Expiry`** — initiative is a key, never a seat index |
| w0e | **Hook registry**: `Scope`, `Phase`, `HookSpec`, `define_hook`, and the 39 `define_hook()` calls — including `on_heal`, `on_temp_hp_gained`, `on_death_save`, `on_stabilize`, `on_initiative_roll` | 🔒 | w0b | `hooks/registry.py`, `hooks/definitions.py` | unknown hook name raises; the registry is closed and complete for W1–W3, and the CI **freeze** guard is enabled by `w3f` after the paper pass, not here; the healing and initiative hooks exist **before** W6 and W4 need them |
| w0f | **Contexts**: every `*Context` Parameter Object, attribute-locked, mutator methods only | 🔒 | w0e | `hooks/contexts.py` | direct field assignment raises `AttributeError`; wrong-phase mutation raises `PhaseError` |
| w0g | `@hook` decorator, `HookResult`, `HookSource.__init_subclass__` validation, `Dispatcher` | 🔒 | w0f | `hooks/decorator.py`, `source.py`, `dispatch.py`, `core/errors.py` | bad signature is an `ImportError`; `once_per`/`costs` consumed only on `APPLIED` |
| w0g2 | **Spike substrate**: minimal `Creature` / `StatBlock` and one weapon, first cut of `engine/damage.py` (the full resolution order, no effects yet) and of `core/geometry.py` (5 ft distance, reach, shortest-legal-route) | 🔒 | w0g | `creatures/creature.py`, `stats.py`, `engine/damage.py`, `core/geometry.py` | `w0h` and `w0i` run against real damage and real distance queries rather than stubs. `w1a` / `w1d` / `w1e` **complete** these files; the damage order is never written twice |
| w0h | **Walking skeleton**: a featureless creature attacking another through the *real* dispatch path and *real* damage pipeline, printing a result | 🔒 | w0g2 | `tests/bench/`, `tools/skeleton.py` | one command runs a fight end to end, before resources, effects or conditions exist |
| w0i | **Pessimistic performance spike**: synthetic creature with ~25 attached `HookSource`s (≥15 on `on_hit`), an 8-condition APL with `target:` and `move:` **hand-compiled to callables over the namespace-proxy shape `w2e` will emit**, real grid movement; worker-startup cost measured separately | 🔒 | w0g2, w0h | `tests/bench/` | **≥22k attack resolutions/sec/core on that configuration** (the spike's `--no-provoking`) — revised down from 50k to 30k by the spike itself at M0 (`docs/decisions.md` § w0i), which is what a stop-and-revise gate looks like when it fires, and from 30k to 22k by the owner's answer to `docs/questions.md` #10 once `w1k` had attributed the shortfall and `w2i` had taken its engine levers (`docs/decisions.md` § The W2 mid-wave review). `w2e` re-runs this benchmark when the real compiler lands and prices itself paired against the hand-compiled callables it replaces |
| w0g3 | **Movement observer**: first cut of `engine/triggers.py` — the audience for a move, the per-five-foot-step `on_leave_reach` offer, initiative ordering, and `Dispatcher.responsive()`; the opportunity-attack trigger without the opportunity attack | 🔒 | w0g2, w0i | `engine/triggers.py`, `hooks/dispatch.py` | a move is walked square by square and the offer is made **from the square being left**, with the mover still standing on it; the audience is filtered only by things that cannot change the answer, so a room of twenty combatants none of whom own a movement reaction costs twenty dict lookups and no dispatches — counted by `tests/contract/test_triggers.py`, never timed. `w2c2` **completes** this file with the `opportunity_attack` Command and the effect drain, walked from `w2c`'s turn loop |

> **M0 — Architecture proven.** If w0i misses the budget, stop and revise before
> W1. This is the cheapest moment in the project to change the dispatch design.
>
> **This fired.** The spike came in at 17k against the 50k the design had
> assumed; a revision pass across the hot path took it to ~31.5k, a floor
> calculation showed 50k was unreachable without giving up the authoring
> guarantees, and the budget was revised to 30k with the reasoning recorded in
> `docs/decisions.md` § w0i. Two levers were taken there that later waves
> inherit: `reopen()` is compiled per context class, and the production
> generator is now `MersenneRng` rather than `PcgRng`.
>
> **It was re-measured at the end of W1, and missed.** `w1k` wired the real
> effects, pools and sweeps into the spike and measured about a quarter under,
> attributed to three costs (`docs/decisions.md` § w1k). The budget was not
> revised: the M0 / W1 milestone review queued `w2i`, the engine-side levers those
> costs name, ahead of every W2 row, and whether the budget comes down is
> `docs/questions.md` #10, which is the human's.
>
> **It was revised a second time, by the human, to 22k.** `w2i` brought the rate
> back to ~23.5k (`docs/decisions.md` § w2i), the human accepted the measured
> rate with ~22k as the floor (`docs/questions.md` #10, answered), and the W2
> mid-wave review set it by `w0i`'s method: the measured rate with its
> run-to-run spread taken off, on `w0i`'s configuration — the spike's
> `--no-provoking` since `w2c2` added a chase and opportunity attacks to its default
> (`docs/decisions.md` § The W2 mid-wave review).
>
> The spike is deliberately hostile. A stub creature clears any budget trivially
> and proves only that the benchmark harness runs — which would spend the one
> milestone whose entire purpose is to make revision cheap. Measure `spawn`
> worker startup too: on Windows every worker re-imports the package and rebuilds
> every character, a cost `compare --sweep dummy.ac=10:22` pays thirteen times
> and an inner-loop benchmark never sees.
>
> It is only hostile if the machinery it stresses is real, which is what `w0g2`
> buys. The one stand-in left is the APL compiler: the eight conditions, the
> `target:` selector and the `move:` clause are hand-written callables over the
> same proxy shape `w2e` will compile to, and `w2e` re-runs the spike to
> prove the real compiler is no slower. A stand-in that a later task has to beat
> is a budget; a stand-in nobody re-measures is a stub.

## The W0 debt register

W0 is complete and M0 was met on measurement, so this plan has been re-read
against what the wave actually taught rather than against what it assumed. (The
margin behind that measurement is since spent, and `w1k` measured the budget
missed by about a quarter — `docs/decisions.md` § w1k.) Most of what it taught
is already in `docs/decisions.md`; what follows is the part that changes *the
plan*.

The wave produced twenty-two deliberate stand-ins and deferred obligations —
seventeen from `w0a`-`w0i` and five more from `w0g3`; fifteen of those are
still open, `w1e` and `w1f` added three rows of their own, and the W1
critical-path gate found three more that the completed tasks had named in
`docs/decisions.md` and nowhere the plan would show them. `w1c` has since
retired one and opened three of its own, `w1b` has opened a fourth and `w1d`
has retired one and opened two; the mid-wave gate then found a seventh
obligation with no owner anywhere (#35), `w1g` has opened two more while
discharging the declared half of that one, and `w1h` has opened twelve — the
clauses of the fifteen conditions that cannot be written with the API that
exists — and `w1i` has opened one; the late-wave gate then found a second
hook with no caller and no owner (#51) and left one row at its round cap (#52),
and `w1j` has retired two (#8, #51) and narrowed a third (#44), and `w1k` has
retired one (#15) and opened three (#53–#55); the M0 / W1 milestone review
then retired two (#33, #52), re-owned five and left one at its round cap
(#56), `w2i` has narrowed three (#53–#55) to what it did not own, and the
`w2b` spec correction opened one (#57), and `w2b` has retired two (#42,
#48), and the `w2c` spec correction left one at its round cap (#58), and
`w2c` has retired seven (#29, #30, #35, #41, #47, #50, #55), and `w2d` has
opened one (#59), and `w2c2` has retired five (#18, #19, #20, #26, #28) and
opened three (#60–#62), and the `w2a` spec correction re-owned two (#13, #24)
and opened one (#63) and left one at its round cap (#64), and `w2a` has
narrowed two (#24, #27), and the W2 mid-wave review re-owned seven (#13, #24,
#57, #60–#63) and opened one (#65), and `w2e` has retired three (#11, #14,
#34), narrowed a fourth (#59) and opened two (#66, #67), and the `w2f2` spec
correction has opened one (#68), and `w2f2` has retired three (#13, #24,
#63) and opened one (#69), and the `w2f` spec correction opened one (#70),
and `w2f` has retired four (#12, #25, #27, #36), opened four (#71–#74) and
left one at its round cap (#75), and `w2i2` has narrowed one (#67), and the
`w2j` spec correction split one (#57), re-owned one (#60) and opened one (#76), and `w2j` has retired two (#61, #62), narrowed one (#57) to the drag and opened two (#77 for the owner's answer to `docs/questions.md` #20, #78), and `w2j2` has retired three (#57, #60, #78) and left one at its round cap (#79), and the `w2k` spec correction opened one (#80), and `w2k` has retired three (#68, #69, #74), and the `w2g` spec correction re-owned one (#59), and `w2g` has retired two (#65, #66), and `w2g2` has retired one (#59) and left one at its round cap (#81), and the `w2h` spec correction opened two (#82, #83), and the M1 / W2 milestone review retired eight (#53, #54, #56, #58, #64, #75, #79, #81), re-owned two (#67, #76), opened three (#84–#86) and left one at its round cap (#87), and `w3n` has retired two (#85, #86) and `w3m` one (#76), and `w3a` one (#84), and `w3d` has opened three (#88–#90) and left one at its round cap (#91), and the plan review after `w3d` re-owned one (#88) and opened one (#92), and `w3o` has retired one (#88), and `w3k` has opened two (#93, #94), and `w3e` has re-owned one (#16), opened two (#95, #96) and left one at its round cap (#97), and the `w3f` spec correction re-owned nineteen (#16, #17, #21–#23, #31, #37–#40, #43–#45, #49, #82, #89, #90, #92, #93), and `w3p` has retired three (#21, #39, #90) and opened one (#98), and `w3q` has retired four (#40, #89, #93, #98), and `w3r` two (#37, #38), and the plan review after `w3r` has re-owned one (#67) and retired one (#87), and `w3s` has retired one (#23), and a fix outside the queue has opened one (#99), and the `w3t` spec correction one (#100), and `w3t` has retired one (#44), and `w3u` has retired one (#92) and opened one (#101), and `w3v` has retired five (#16, #31, #43, #49, #101), opened one (#102) and left one at its round cap (#103), and `w3w` has retired five (#17, #22, #45, #82, #100), and `w3x` has retired one (#67), and `w3f` one (#95), and the plan review after `w3f` has retired one (#77) and opened one (#104), and `w3g` has opened one (#105), and `w3b` has retired one (#83), and `w3l` has opened one (#106), and `w3j` four (#107–#110), and the M2 / W3 milestone review has retired five (#94, #97, #107, #109, #110), narrowed one (#91) and re-owned four (#103, #105, #106, #108), and `w4i` has retired two (#103, #105), and `w4k` has retired one (#108) and opened two (#111, #112), and `w4j` has retired one (#106), and `w4a` has retired one (#72), and the plan review after `w4a` has opened two (#113, #114), and `w4c` has retired one (#91), and the plan review after `w4d` has re-owned one (#102) and opened one (#115), and `w4l` has retired one (#102), and the plan review after `w4e` has opened two (#116, #117), so the table stands at 16.
Every one of them was the right thing to write — a hostile spike needs real
machinery now, not finished machinery later — and every one of them is invisible
six months from now, when the file around it has grown and the paragraph
explaining it reads as description rather than as a debt. Sequencing principle 7 is the
general rule; this is the ledger it refers to.

**Each row is now also in the retiring task's *Done when* cell**, which is where
an agent will actually look. This table is the index, not the specification.

**A row leaves the table when its task lands**, and the numbers of the rows left
do not move — they are cited from code and from `docs/decisions.md`, and a
register that renumbered itself would make every citation say something else.
Retired so far: **#1, #2, #4 and #10 by `w1a`**, **#7 by `w1e`**, **#3 and
#6 by `w1f`**, **#5 by `w1c`**, **#9 by `w1d`**, **#8 and #51 by `w1j`** and
**#15 by `w1k`**, **#33 and #52 by the M0 / W1 milestone review**, **#42 and
#48 by `w2b`**, **#29, #30, #35, #41, #47, #50 and #55 by `w2c`**, **#18–#20,
#26 and #28 by `w2c2`**, **#11, #14 and #34 by `w2e`**, **#13, #24 and
#63 by `w2f2`**, **#12, #25, #27 and #36 by `w2f`**, **#61 and #62 by
`w2j`**, **#57, #60 and #78 by `w2j2`**, **#68, #69 and #74 by `w2k`**,
**#65 and #66 by `w2g`**, **#59 by `w2g2`**, **#53, #54, #56, #58, #64,
#75, #79 and #81 by the M1 / W2 milestone review**, **#85 and #86 by
`w3n`**, **#76 by `w3m`**, **#84 by `w3a`**, **#88 by `w3o`**, **#21, #39
and #90 by `w3p`**, **#40, #89, #93 and #98 by `w3q`**, **#37 and #38
by `w3r`**, **#23 by `w3s`**, **#17, #22, #45, #82 and #100 by `w3w`**, **#67
by `w3x`**, **#95 by `w3f`**, **#77 by the plan review after `w3f`**, **#83 by
`w3b`**, **#94, #97, #107, #109 and #110 by the M2 / W3 milestone review**,
**#103 and #105 by `w4i`**, **#108 by `w4k`**, **#106 by `w4j`**, **#72 by `w4a`**, **#91 by `w4c`** and **#102 by `w4l`** (`docs/decisions.md` § w1a, § w1e, § w1f, § w1c, § w1d, § w1j, § w1k, § The
M0 / W1 milestone review, § w2b, § w2c, § w2c2, § w2e, § w2f2, § w2f, § w2j,
§ w2j2, § w2k, § w2g, § w2g2, § The M1 / W2 milestone review, § w3n,
§ w3m, § w3a, § w3o, § w3p, § w3q, § w3r, § w3f, § The plan review after
w3f, § w3b, § The M2 / W3 milestone review, § w4i, § w4k, § w4j, § w4a, § w4c, § w4l).

| # | The stand-in or debt | Where | Retired by | What it costs if nobody does |
|---|---|---|---|---|
| 32 | A resource recharging on a Short Rest never recharges on a Long Rest | `creatures/resources.py` | `w6a` | `recover()` applies the `Recovery` entries whose trigger it was given and nothing more, which is DESIGN.md § Resources' table read exactly: Rage writes `(SHORT_REST, 1), (LONG_REST, ALL)` out rather than relying on an implication, but Ki writes only `(SHORT_REST, ALL)` and a day loop that fires `LONG_REST` alone hands a monk nothing back overnight. Firing both on a long rest is the rest rules' job and `w6a` owns them; deciding it inside the pool would be a rule invented from a sentence nobody has quoted. Exact while nothing rests — W1 has no day loop — and wrong for every short-rest resource the first time something does |
| 46 | Nothing concentrates, so Incapacitated breaks nothing | `spells/concentration.py` when it exists | `w5a` | "Your Concentration is broken" is one of Incapacitated's four clauses and there is nothing to break. The row exists so that the task which builds concentration is told it owes the five conditions that carry the clause, rather than leaving it to the first agent who reads `conditions/incapacitated.py` |
| 70 | Wild Shape has no Beast forms: `w5c` ships the feature but a build cannot name a form and the Druid cannot take one's stat block | `features/` (Wild Shape), `builds/schema.py` | `w7b` | the forms are the XMM Beast stat blocks `w7b` imports; the gap is missing content, not a missing hook, so the feature declares it `APPROXIMATED` and implements the approximation: Wild Shape spends its use and its Bonus Action, and the Druid keeps its own statistics in place of a form's, until `w7b` lands (`docs/decisions.md` § The `w2f` spec correction) |
| 71 | Resilient's +1 may be put in an ability its taker is already proficient in, and gives no saving throw proficiency; every other feat's own Ability Score Increase is applied since `w4b` | `creatures/character.py`, `content/feats.py` | `w4b2`, with Resilient | a build that takes Resilient in an ability the rules do not let it choose is loaded, and one that takes it properly still saves without the proficiency bonus (`docs/decisions.md` § w4b) |
| 73 | A feat requiring the Spellcasting or Pact Magic feature is refused for every class | `creatures/character.py` | `w5a` | War Caster, Spell Sniper and Ritual Caster cannot be taken by anyone: nothing imported says which classes cast, and refusing is the loud failure. A caster's build is not expressible before `w5a`'s `spells:` key in any case (`docs/decisions.md` § w2f) |
| 80 | Nothing is recovered after a fight: spent ammunition and thrown weapons stay gone (XPHB "Ammunition": "After a fight, you can spend 1 minute to recover half the ammunition (round down) you used in the fight") | `engine/adventuring_day.py` | `w6a` | exact for a single fight, where `w2k` makes them gone until it ends (`docs/questions.md` #32); wrong across an adventuring day, where an archer's quiver and a thrower's stack run dry a fight too early (`docs/decisions.md` § The `w2k` spec correction) |
| 96 | The cast's own facts: `SPELLINFO`, `ORIGIN`, `DISPEL` and `SPELL-LIST` in `docs/feature-hook-map.md` § Gaps, and the callers of the three cast-side hooks `w3w` defines (`on_spell_damage_roll`, `on_spell_damage_rolled` and `on_observed_cast`) | `hooks/contexts.py`, the spell engine | `w5a` | Metamagic, the Evoker and every spell-damage rider have a hook that never fires, or a context that cannot answer |
| 99 | A build whose policy is `best_scored` alone, the default with no `apl:`, is refused by `load()`: the scorer does not exist, and running it reported 0 damage as a result | `sim/scenario.py`'s `_check_acts()` | `w8b` | the default policy the scorer makes competent is still refused |
| 104 | `w3l` predicts what a profile is worth with a closed form of its own, because the estimator is W8's | `tests/statistical/` | `w8a2` | two copies of the expected-damage arithmetic that can disagree: a profile the batch passed would be scored as something else (`docs/decisions.md` § The plan review after w3f) |
| 111 | A policy cannot read that its turn's attacks are made, so one that closes in to attack walks back in after a Withdraw, out of its own movement | `apl/schema.py`, `apl/namespace.py` | `w4g` | on the walker's own turn a granted move away buys nothing while the turn has movement left, for Withdraw, Tactical Shift and Remarkable Athlete alike (`docs/decisions.md` § w4k) |
| 112 | Who may answer a walk is settled before its first step, so a creature that a reaction on the way brings beside the walker gets no Opportunity Attack when the walker leaves its reach | `engine/triggers.py` | `w4g` | rare: it takes a creature moved in the middle of another's walk, with its own Reaction in hand (`docs/decisions.md` § w4k) |
| 113 | A profile cannot say that only the next attack roll has it, so one that lasts until a turn ends reads as every attack until then | `features/perturbation.py`; Vex, Sap and Steady Aim, and each feature after them whose comment says "next attack roll" | `w8a2` | Sap against an enemy with two attacks is scored at up to twice its worth, and Tactical Master, which picks between it, Push and Slow, picks it too often (`docs/decisions.md` § The plan review after w4a) |
| 114 | A build is not told of a feature it has and does not name: one with the Great Weapon Master feat, or a mastery Tactical Master swaps in, and no entry for it under `features:` loads and plays without it | `builds/loader.py`, `dndsim validate` | `w4g` | a build's number is low by a whole feature and nothing says so. It is reported and not refused, since a comparison with and without a feature is made by leaving it out (`docs/decisions.md` § w3o) |
| 115 | A feature whose options do different things has one profile and one `EXPECTATION`, so all but one option are named in a comment: Rage of the Wilds declares the Bear's, and its Wolf gives allies Advantage that nothing declares | `features/perturbation.py`; Rage of the Wilds, and each feature after it whose comment says "one profile for all its options" | `w8a2` | the scorer reads a Wolf Barbarian's Rage as a Bear's, and values Resistances it does not give (`docs/decisions.md` § The plan review after w4d) |
| 117 | The combat spells that a species trait or a Monk's subclass gives have no row: an Elf's lineage, a Tiefling's legacy, the Warrior of Shadow's Darkness | `features/species/`, `features/classes/monk/shadow/` | `w5g` | an Infernal Tiefling has no Fire Bolt or Hellish Rebuke, and a High Elf no Misty Step, after the spell engine lands (`docs/decisions.md` § The plan review after w4e) |
| 118 | The Skilled feat gives none of the three skills it is taken for: its choice has no key in a build, whether a background or a Human gives the feat | `builds/schema.py`, `creatures/character.py` | `w4b2` | a build that takes it loads, and lacks three proficiencies without a word (`docs/decisions.md` § w4h) |

### What the W1 critical-path gate changed

`w1a`, `w1e` and `w1f` landed between this gate and the last, and five things
came out of re-reading the plan against them.

- **M0's headroom is spent, and the budget is now projected to be missed.**
  `w1f` measured the completed attack pipeline at **5.5% of the rate**, paired
  on one container (`docs/decisions.md` § w1f); `w1a` and `w1e` each measured no
  change outside the spread. M0's margin over the budget was 5%. Projected onto
  the container `w0i` measured ~31.5k on, the completed pipeline lands at
  roughly **29.8k — under the ≥30k floor, not at it** — and that is before
  `w1c`'s expiry sweep, `w1b`'s pool arithmetic, `w1d`'s route resolution,
  `w1i`'s per-roll records and `w1j`'s zero-hit-point hook add the per-round
  cost `w0i` said the spike understates.
  **What is measured and what is projected are different claims, and only the
  first is a fact.** Measured: 5.5%, paired, on one container. Projected: ~29.8k
  on a machine nobody has re-run the hostile configuration on since `w0i`, and
  § w1f is explicit that an absolute rate does not carry across machines — which
  is what `w3i`'s same-run baseline exists to fix. So **M0 was met on
  measurement and is projected to be missed on arithmetic**, and `w1k` is the
  measurement that settles which. This gate does not halt W1 on a projection;
  it refuses to let the plan keep describing a margin.
  Every statement in the plan that there is 5% of headroom is corrected: in this
  file, § The W0 debt register's opener, § What else the review changed's `w1k`
  bullet, § W1 and the `w1k` row; in CLAUDE.md, § Project state and the
  "Performance is a design constraint" paragraph of § Architecture; in
  DESIGN.md, § Performance and § Biggest risks. `w1k`'s **Done when** already anticipated this exactly —
  "≥30k, or the shortfall is measured, attributed and either accepted or revised
  away" — so the row needs no change, but which of its two branches it is likely
  to take now does.
- **So the five W1 tasks that touch the hot path price themselves**, which is
  sequencing principle 10 and is added to each of their **Done when** cells.
  This is the only change the gate makes to *how a W1 task is executed* — the
  debt rows and the seam below change what later tasks owe, and the `w1c` edge
  changes the graph. It is cheap — one paired
  spike run per task, which `w1f` shows is an afternoon — and it is what lets
  `w1k` arrive at a decision rather than at a number with five candidate causes.
- **`w1c`'s instruction was stale within one task of being written.** Its
  **Done when** named `refuse_pending()`'s two call sites in `engine/damage.py`
  and the two contract tests that pin them. `w1f` then called the same function
  from two more places in `engine/attack.py` — at the declaration, and from
  `_seal()`, which runs at five of the attack's stages — and pinned those with
  two contract tests of its own. Debt row #5 was updated and the **Done when**
  was not, which is the register's stated failure mode: the index is the map,
  the done-when is the instruction, and an agent reading only the instruction
  would sweep one file and leave `on_hit` unable to apply an effect. Corrected
  below.
- **Three deferred obligations had a decision record and no row**, so no
  **Done when** cell carried them and the task that owes each had not been
  told: **#26** (a nested attack raises — `PooledContexts` serves one attack at
  a time, and `w2c2` — `w2c` until its spec correction — owes the second pool its
  message names), **#27** (heavy
  armour never costs its 10 feet of speed — `w2a` lands the field, `w2f`
  applies it) and **#28** (movement is never charged against the economy).
  Each is in the register above and in its retiring task's row.
- **One W8 seam was still uncut**, and cutting it costs two sentences now
  against a fitted coefficient set later: `w8a`'s property test binds
  `engine/estimate.py` to `engine/damage.py`, and its matrix was written from
  the closed form. `w1f` settled two things that matrix covers by accident or
  not at all — a **Critical Hit below 20 still has to hit**, so the simple
  `(21 − threshold)/20` passes every case until a Champion is scored in W4; and
  **damage on a miss**, so `Ê_raw` carries a miss term or every mastery weapon
  under-reads. Both are added to `w8a`'s **Done when**.

### What the W1 mid-wave gate changed

`w1c`, `w1b` and `w1d` landed between this gate and the last, and five things
came out of re-reading the plan against them. None of the three moved a number
the plan assumes — each priced itself at or inside the noise — so the projection
in § What the W1 critical-path gate changed, which owns that number, stands
exactly as it did, and `w1k` is still the measurement that settles it. What moved is what three completed tasks now oblige the four
rows that follow them.

- **`w1g` is the next row and it could not be built from what it said.** The row
  was six words and a done-when of four, written before `w1b`, `w1c` and `w1e`
  existed; those three have since made three of its deliverables concrete and
  one of them impossible. The impossible one is **save-for-half**, which has no
  route that is both open and correct with today's API: the row now carries the
  constraint, the decision (widen `resolve_damage()`) and the obligation to
  settle that signature, and `docs/decisions.md` § The W1 mid-wave review carries
  the argument and the two rejected routes. It is not restated here. The three
  concrete deliverables are cheaper: Legendary Resistance is a `w1b` `ResourceSpec` plus one handler on
  `on_save_resolved` with **no engine branch**, which is what turns "expressible"
  into an acceptance test; the save result type is owed to `rules/enums.py`,
  as `docs/decisions.md` § w0b's `Outcome` ruling promises; and the registry needs
  nothing, because `on_forced_save`, `on_saving_throw` and `on_save_resolved`
  have been in the closed 39 since `w0e`.
  This is the same failure the last gate found in `w1c`'s row and fixed for the
  same reason: the register is the index and the done-when is the instruction,
  and three tasks landing between a row's writing and its execution is enough to
  falsify it.
- **A seventh obligation had no owner anywhere** — not in a decision record, not
  in the register, not in a done-when. DESIGN.md § Buffs and debuffs writes out
  both geometric series for a save-ends effect and says in as many words that the
  vocabulary carries the timing; `w3f` declares it for the scorer; **nothing
  rolls the save.** `w1c`'s two turn-boundary sweeps read deadlines only, its
  `Effect` carries no repeat save, and no row in W1, W2 or W5 asks for one. It is
  debt **#35**, split the way principle 8 splits a seam: the signature now, in
  `w1g`, as one enum both the engine and `w3f`'s `Perturbation.repeat` read; the
  roll in `w2c`, which owns the boundaries; the first consumer `w5a`.
- **`w1k` was told to total numbers that cannot be added.** Its row said it
  "totals attributions", and three of the five attributions have now been
  written: `w1d`'s is a call-count delta on the path the spike walks, `w1b`'s is
  a table of per-operation microsecond prices, and `w1c`'s expressly excludes the
  expiry sweep. The last two are unreachable for **different** reasons,
  and the row now says so: `w1b`'s is debt #15, which makes #15 a precondition of
  the measurement rather than a chore beside it, while `w1c`'s sweep has no
  caller at all in `tools/` — so retiring #15 wires real effects into the
  fixtures and leaves the sweep still unrun. `w1k` wires the two calls at the
  turn boundaries the spike already has and prices the sweep per call; the
  per-boundary count of a real initiative order is `w2c`'s. What it may not do
  is mistake the first problem for the second. And the prices are multiplied by a
  real scenario's operation counts rather than summed as percentages, which
  `w1b`'s own record already said and the row did not.
- **DESIGN.md over-promises the effect model by one field.** § Durations' Vex row
  describes a charge "keyed to a target id"; `w1c` shipped `Effect.charges` as an
  `int | None` and ruled the key the feature's own state, which is right and is
  argued in § w1c. The table was not corrected, so a W4 author writing Vex reads
  it, looks for the key on `Effect`, and either re-litigates a settled decision
  or edits `creatures/` from a content batch — which is the one thing a content
  batch may never do. Corrected to point at the ruling.
- **The paired spike run is not resolving anything, and the thing that is
  resolving it is deterministic.** Three tasks spent eight to fourteen paired
  runs each to conclude "not distinguishable from zero" against pair-to-pair
  spreads several times the effect, every one of them asymmetric
  (`docs/decisions.md` § w1b, § w1c, § w1d carry the ratios and the ranges; the
  figures are not restated here). What found `w1d`'s first cut — and what it
  quotes to `w1k` — was the profile and the call count (§ w1d). Sequencing principle 10 now asks
  for both, with the deterministic witness as the finding where the two disagree.
  This is a retro edit as much as a plan one and is recorded under § The W1
  mid-wave review's `### Retro`.

### What else the review changed

Four things that are not stand-ins:

- **`w1k` is a new task.** `w0i` measured ~31.5k against a 30k budget and states
  plainly that what it understates is the per-round cost, because effects and
  resources did not exist to be swept. W1 is the wave that adds them, and the
  next task that re-measures anything was `w2e` — twenty tasks later. Five
  percent of headroom does not survive twenty tasks unwatched, and the wave that
  spends it is the wave that should find out. **It did not survive three**: see
  § What the W1 critical-path gate changed, which is the same bullet after
  `w1f` measured what the pipeline costs.
- **The perf gate needs a work witness** (`w3i`). The cheapest way to make a
  benchmark faster is to stop a rider from firing, and `w0i` ran for a while
  with the one handler that paid for the dispatcher's two expensive escape
  valves never actually running. A gate that watches only the rate cannot tell a
  fix from a fixture that quietly stopped working.
- **A harness with exact-integer assertions must fix its unit of work** (`w3a`).
  `w0i`'s counts were facts about seed 0 rather than about the configuration,
  and the fix was an invariant, not a larger sample. The golden harness inherits
  the same requirement, and it is the harness's job rather than each author's.
- **The turn loop must charge real action costs** (`w2c`), and a starved policy
  must be visible in the output (`w2g`). The spike spent an Action on a Bonus
  Action self-buff whose own condition it could not clear, and stopped attacking
  for the rest of the encounter. It cost 0.07% of the rate — which is exactly
  why nothing about the *rate* would ever have found it. DESIGN.md § APL warns
  about the melee build that stands still; this is the same failure through the
  economy rather than through the grid.

### What the M0 / W1 milestone review changed

- **`w2i` runs before any W2 row** and takes the engine-side levers for #53 and
  #54 and the `TimeKey` half of #55; `w2c` keeps the sweep count, and the
  configuration halves of #53 and #54 go to the M1 / W2 milestone review. The budget is
  not revised (`docs/questions.md` #10).
- **`w2c` and `w2e` price themselves against the branch before them** rather
  than against "`w0i`'s number", which the rate is under before either starts.
- **#31 and #43 move to `w3f`, via `w3e`**: both are choices about what an
  effect remembers, and the paper pass is what says whether a feature needs
  the answer before the registry freezes. **#33 is retired by a ruling** — v1
  is an open field (DESIGN.md § Settled decisions, Positioning) — and **#52's
  three wording fixes are made**.
- **M1's Fighter is featureless and its golden is `w2g`'s**, which no row said.

The reasoning is in `docs/decisions.md` § The M0 / W1 milestone review.

### What the W2 mid-wave review changed

- **The budget is 22k, on the spike's `--no-provoking`**: the owner's answer to
  `docs/questions.md` #10, set by `w0i`'s method from `w2i`'s re-measure. The
  provoking default is what later rows price their ratios on as well.
- **`w2f` splits**: `w2f2` takes the imported weapons into the engine (#13,
  #24, #63), `w2f` keeps the schema and the `Character`.
- **`w2j` is new** and places the four rows this gate owned or re-owned —
  Shove and Grapple through Unarmed Strike (#57), passing through a creature
  (#60, from `w2e`), the Unconscious Shield (#61) and standing up (#62);
  its spec correction split #60 and Grappled's drag off as `w2j2`
  (`docs/decisions.md` § The `w2j` spec correction).
- **`w2e` names the files it changes** (`Move` to `actions/move.py`, the spike
  and its APL) and depends on `w2d`; **`w2f` attaches `OpportunityAttacks`**;
  **`w2g` owns surprise** (#65).
- **The second ⏸ moves to after `w2f`**, so it reviews `w2e`, `w2f2` and `w2f`
  together rather than `w2e` alone.

The reasoning is in `docs/decisions.md` § The W2 mid-wave review.

## W1 — Domain core 👥

Interfaces from W0 are fixed, so these run largely in parallel. `w1e`/`w1f` stay
with the architect — they encode the two resolution orders everything else
trusts. `w1a`, `w1d` and `w1e` **complete** files `w0g2` already created; none of
the three is greenfield, and none of them may restate the damage order.

**The headroom `w1k` was added to protect is gone** — `w1f` spent 5.5% of the
rate against M0's 5% margin, so the six rows below that touch the hot path
(`w1b`, `w1c`, `w1d`, `w1g`, `w1i`, `w1j`) each price themselves and `w1k` totals
attributions rather than discovering a number (sequencing principle 10, § What
the W1 critical-path gate changed). **`w1g` joined that list at the mid-wave
gate**, because the same gate put `resolve_damage()` in its scope and that
function runs on every attack `engine/attack.py` resolves.

Two changes came out of the W0 review. **`w1k` is new** — the M0 number had 5%
of headroom and W1 is the wave that adds the per-round cost `w0i` says it
understates, so the re-measure happens at the end of this wave rather than
twenty tasks later in `w2e`. And **the participant protocols in
`hooks/contexts.py` are widened here**, by `w1a` (`Combatant`) and `w1f`
(`Weapon`): those two sub-items are the only W1 work that touches a package
content batches may never touch, they are the shape ~400 features will read the
defender and the weapon through, and they are therefore solo within their
otherwise delegable tasks. `w3e` confirms the shape before the grind; `w3p`
and `w3q` are where a structural gap in it gets fixed.

| ID | Task | Mode | Depends | Produces | Done when |
|---|---|---|---|---|---|
| w1a | `Creature` and `StatBlock` completed from `w0g2`, derived stats, **AC derivation** over an `Armour` value object (armour + DEX cap + shield + the Unarmored Defense variants), `ActionEconomy` (action/bonus/reaction/movement, grants) | 👥 | w0g2 | `creatures/creature.py`, `stats.py`, `economy.py` | Action Surge's "grant another action" works via the economy alone; AC is **derived from equipment**, never a literal in the build YAML — `StatBlock.armour_class` is gone, not defaulted. Three W0 debts land here: the derived-stat cache (`proficiency_bonus` and `modifier()` are recomputed three times per resolution today, worth ~1.5%), the contract test `w0g` is owed for the `Economy` protocol, and **widening `Combatant`** — no `on_hit` handler can read the defender's hit points, which is why the spike's own "bloodied" rider had to ask the damage bag instead |
| w1b | `ResourceSpec`, `Recovery`, `ResourcePool`, `SpellSlots` facade, `transaction()` unit of work | 👥 | w0g | `creatures/resources.py` | all 7 resource shapes in DESIGN.md expressible; rollback proven; **priced** — a paired spike run on one container, recorded in the decision record with the pool arithmetic `w0i` says the budget has never seen (principle 10) |
| w1c | `Effect`, `EffectStore`, `Stacking`, charge consumption, refresh/expire | 👥 | w0d, w1f | `creatures/effects.py` | Rage extend, Vex charge+time, Reckless hard stop all pass; **`engine/damage.py`'s `refuse_pending()` is deleted here, `ctx.pending_effects` is drained at every one of its callers, and the four contract tests written to be deleted with it go too** — the first cut refuses a queued effect loudly precisely so that deleting the refusal is a task rather than a discovery. **The callers and their tests are in two files each, not one.** `engine/damage.py` calls it after `on_incoming_damage` and after `on_damage_taken`, pinned by the pair in `tests/contract/test_damage.py`; `engine/attack.py` calls it at the declaration and from `_seal()`, which runs at five further stages of the attack, pinned by the pair in `tests/contract/test_attack.py` § What is not built yet. **A fifth test is amended, not deleted**: `test_the_two_refusals_a_sealed_context_makes_are_different_kinds` (§ Vetoes) raises on both refusals, and its docstring then called itself what `w1c` reads (since cut to a pointer to `docs/decisions.md` § The W1 critical-path review). Its queued-effect half goes with the refusal; its veto half and both `issubclass` assertions stay, because what they pin is that `EngineAssemblyError` and `FeatureContractError` are siblings and neither inherits the other — the property that makes sweeping by type possible, and the one a sweep must not quietly take with it. `w1f` added the second file after this row was written, so a sweep of `engine/damage.py` alone leaves every effect an `on_hit` handler applies still refused — which is most of what an effect is for. Sweep by the exception **type**, never by the message: `_seal()` also raises `FeatureContractError` for a late veto, and that one is permanent — only the `EngineAssemblyError` is yours (`docs/decisions.md` § w1f, `core/errors.py`). `engine/triggers.py`'s identical raise is **not** yours either; it is debt #18 and `w2c2`'s. Debt #5. **Priced** — the per-boundary expiry sweep is the larger half of the per-round cost `w0i` says the budget has never seen, so a paired spike run is recorded here (principle 10) |
| w1d | Grid geometry completed from `w0g2`: LoS, cone/sphere/line templates, and the full **shortest-legal-route resolution** for a movement destination | 👥 | w0g2 | `core/geometry.py` | Fireball's 20 ft sphere selects the correct cells; a `move:` destination resolves to a route that provokes correctly on the way out of reach; **`Size` reaches geometry** — a Large creature occupies 2×2 and that changes its reach and what a template covers. `w0g2` reads `Size` nowhere, which is exact for Small/Medium and silently wrong for the first ogre. **Priced** — `route()` is called once per move by the spike's `_step`, so line of sight, a size-aware occupancy and a full shortest-legal-route resolution all land on a path the benchmark already walks; a paired spike run is recorded here (principle 10) |
| w1e | **Damage resolution order** completed from `w0g2` — immunity → flat → halvings → resistance → vulnerability → temp HP → HP, with the citation for every step inline and the one surviving ruling argued rather than asserted | 🔒 | w0g2 | `engine/damage.py` | **The order above is the 2024 text's, and it overturns one of `w0g2`'s two inline rulings** — *"adjustments such as bonuses, penalties, or multipliers are applied first; Resistance is applied second; and Vulnerability is applied third"* (XPHB, "Damage and Healing"). Overturned: flat reductions *after* resistance. A reduction is an adjustment, so it precedes resistance; the halving is one too and moves ahead of resistance with it; and vulnerability follows resistance rather than leading. **The second ruling survives** — the text bundles penalties and multipliers into one step without sequencing them, so `w0g2`'s flat-before-halving is untouched by the quotation and keeps its original argument in its new position. The book's worked example is a test case — 28 fire, reduced by 5 to 23, halved to 11, doubled to 22 — and so is the loss of the exact cancellation `w0g2` reasoned from (7 → 3 → 6). Rage + Uncanny Dodge + vulnerability produces the hand-computed number under *this* order. The open question is **answered, not still open**: the "counts once" clause names Resistance, and a halving is not Resistance, so two halvings stack and `_halvings` stays a list on a citation instead of on silence. Two things this task owns beyond the reorder itself: the **surviving ruling's inline citation**, which now has to argue flat-before-halving inside the single step the text bundles them into rather than against resistance; and **how an untyped adjustment is spent across a mixed-type hit**, which the reorder creates, now that the untyped steps precede the typed ones and `Mitigated`'s "`total` is not `sum(amounts)`" split inverts. `mitigate()` stays a pure function over a `MitigationLedger`, which is what lets the order be pinned by a table of cases. `hooks/contexts.py` and `tests/contract/test_damage.py` both restate the old order in prose and are this task's to correct. **Where "inline" lands, amended after the fact:** PR #25 moved the rulings' arguments out of `engine/damage.py` into `docs/decisions.md` § w1e, leaving the module a list of pointers, per the citation rule in `CLAUDE.md` § Working rules. The deliverable is unchanged — every step is cited and the surviving ruling is argued rather than asserted — but it is argued in the decision record, so do not reinstate it in the module |
| w1f | **Attack pipeline** — declare → roll → adv/disadv resolution → hit/crit/miss → damage → resolved | 🔒 | w1e | `engine/attack.py` | crit doubles `dice` and never `flat`; advantage is idempotent; `mitigate()` is handed **the generator the attack is using**, because a second stream reproduces a different fight from the same archived seed with no error anywhere; the `Weapon` protocol is widened (no `on_hit` handler can ask whether the weapon is Heavy today); reach comes from the weapon and the creature's square, not from a bare `in_reach()`. **`tools/skeleton.py`'s hand-sequenced `attack_once()` is retired here** — `tools/spike.py` imports it, so leaving it in place is both a second attack order and a benchmark that stops measuring the sequence the project ships |
| w1g | Saving throws, DC calculation, save-for-half | 👥 | w1e, w1f, w1b | `engine/saves.py`, a save result type and the repeat-save timing in `rules/enums.py`, and **`engine/damage.py` — `resolve_damage()`'s signature *and* the body that assembles what reaches `mitigate()`** — the packet's allowlist must carry that third file or the task cannot be done (§ Task packet template, "Files you may write"). A signature alone cannot do it: `resolve_damage()` passes `incoming.mitigation` and nothing else, and `MitigationLedger.halve()` raises outside a dispatching handler, so getting a caller's halving into the ledger is a change to how the body builds what it hands on. **Two things stay out of scope and they are what keeps a 👥 row out of 🔒 territory**: `mitigate()`'s resolution order, which `w1e` settled and nothing here re-opens, and `ctx.halve()`, which stays handler-only. **If seeding the ledger from the engine side turns out to need `hooks/contexts.py`, that sub-item is solo within this task** and is settled and recorded like `w1a`'s `Combatant` and `w1f`'s `Weapon` widenings, for the same reason: it is the package content batches may never touch | legendary resistance expressible — and `w1b`, `w1c` and `w1e` have since made three of this row's four words concrete and one of them impossible. **Save-for-half cannot be written with the API that exists today: widen `resolve_damage()` to take mitigation the caller supplies, settle that signature as part of this task, and record it** — it is a change to the file `w1e` froze. Never halve at the call site: that is a second implementation of a step in the resolution order (§ Boundaries) and it silently reorders one. The constraint in one line — a halving belongs in `w1e`'s `MitigationLedger` and `ctx.halve()` raises unless a handler is mid-dispatch — and **the argument, the two rejected routes and what each costs are in `docs/decisions.md` § The W1 mid-wave review; do not rebuild them here**. **The registry needs nothing**: `on_forced_save` (the DC's side), `on_saving_throw` (the saver's) and `on_save_resolved` are already in the closed 39 from `w0e`, and `on_death_save` is `w1j`'s — a `define_hook()` here would be a finding. **Legendary Resistance is now expressible with no engine branch and that is the acceptance test**: a `ResourceSpec` with a `LONG_REST` `Recovery` from `w1b` plus one handler on `on_save_resolved` that spends it and flips the failure, so nothing in `engine/saves.py` knows the feature exists. The **save result type** is owed to `rules/enums.py`, as `docs/decisions.md` § w0b's `Outcome` ruling promises, and that ruling says why it is not `Outcome`: 2024 unifies the three D20 Tests, but a natural 20 is a critical hit only for an attack roll. And the **repeat-save timing** is declared here as rules vocabulary — debt #35, one enum read by both the engine that rolls the repeat save and `w3f`'s `Perturbation.repeat`. **Priced** (sequencing principle 10): widening `resolve_damage()` puts this task on the hot path, since `engine/attack.py` calls it on every attack, so a paired spike run with the deterministic witness beside it is recorded here and `w1k` totals it with the rest |
| w1h | The 15 combat-relevant conditions as `Effect` subclasses | 👥 | w1c | `conditions/` | no `if creature.is_prone` anywhere in the engine. **Four of the fifteen cannot be written whole, not three**: Paralyzed, Petrified, Stunned and Unconscious all fail Strength and Dexterity saving throws automatically and `SaveResolvedContext` has no mutator for it, so each declares the gap rather than approximating it — debt **#37**, `w3r`'s. **Landed**, and the declaration was the larger half of the task: sixteen `NEEDS_HOOK` entries and four `APPROXIMATED` ones over twelve distinct structural gaps, of which #28 and #37 were already open and ten are new, plus two further gaps that are not clause-level — **#38-#49** in all (`docs/decisions.md` § w1h) |
| w1i | Structured event log (tuples; formatting deferred to the reporter) | 👥 | w0d | `core/log.py` | `--log-level=summary` skips per-roll records; **priced** — a record per roll is hot-path work whatever the level, so a paired spike run at the default level and at `summary` is what says whether the skip is the thing that has to be cheap or the record is (principle 10) |
| w1j | **Dying**: 0 HP, death saves, stabilise, healing application and temp HP, firing `on_death_save` / `on_stabilize` / `on_heal` / `on_temp_hp_gained` | 👥 | w1e, w1g, w1h | `engine/dying.py`, `engine/healing.py`, **`engine/damage.py`** (where `on_reduced_to_zero` is fired — debt #8's file), **`creatures/creature.py`** (`is_alive`, and the fact of who rolls death saves), and the readers of `is_alive` in `engine/triggers.py` and `tools/`; and a new `engine/d20.py` for the D20 helpers below, with `engine/attack.py` and `engine/saves.py` edited only to import them from it | a downed PC rolls death saves; a heal at 0 HP restores consciousness; Relentless Endurance is expressible with no engine change; **`resolve_damage()` fires `on_reduced_to_zero`** and computes `ReducedToZeroContext.overflow` for the instant-death rule — `w0g2` clamps hit points at 0 and fires nothing, which is the one hook the damage pipeline currently owes. **Five things the late-wave gate added** (`docs/decisions.md` § The W1 late-wave review). **Consciousness is `w1h`'s `Unconscious`**: a creature that drops to 0 and is not killed is given the real condition from `conditions/`, and a heal removes it — which leaves the creature Prone through `Unconscious`'s own `on_effect_expired` handler, so nothing here writes that clause twice. **`on_kill` fires at the same moment** as `on_reduced_to_zero`, for the attacker, unless a handler prevented the drop — it is in the closed registry, Great Weapon Master's extra attack attaches to it, and no row owned it. **`Creature.is_alive` is hit points only and its docstring names this task**, so whether a dying creature is alive, and which creatures make death saves at all (DESIGN.md § Context, "What 'runs dry' means", says a PC; nothing on a `StatBlock` says which creatures are PCs), are this task's to settle, with every reader of `is_alive` re-read against the answer. **Stabilising is a Wisdom (Medicine) check**, so the engine roll this task builds — the check, and `on_stabilize` on a success — is the first caller of `on_ability_check`, debt **#51**; the Action an APL takes to make it is `w2b`'s, which wraps this roll rather than writing a second one. **A death save is the third D20 roll**: `engine/saves.py` copied `engine/attack.py`'s two private helpers and said a third copy is the moment to extract them (`docs/decisions.md` § w1g), so extraction into `engine/d20.py` is in scope and priced with the rest. **Priced** — a hook fired inside `resolve_damage()` is on the hot path by definition, so a paired spike run is recorded here (principle 10); a change to what `is_alive` answers changes how long the spike's fights last, so the record says whether the fixed run still fights the same fights. Also **debt #44**: Exhaustion's "You die if your Exhaustion level is 6" has nowhere to land while death is reached by hit points alone |
| w1k | **M0 re-measure**: re-run `w0i`'s spike against the completed W1 substrate — real `EffectStore`, real `ResourcePool`, the real attack sequence — replacing the fixtures' hand-built stand-ins | 🔒 | w1a–w1g, w1i, w1j | `tools/spike*.py` — the real pools, effects and sweeps are wired in there — and an updated § w0i measurement | **≥30k on the same hostile configuration, or the shortfall is measured, attributed and either accepted or revised away — as a decision taken here, not a number noticed in W2.** Added by the W0 review: `w0i` measured ~31.5k against a 30k budget — 5% of headroom — and says in as many words that what it understates is the per-round cost, because effects and resources did not exist. W1 is what adds them, `w2e` is the next task that re-measures, and twenty tasks is too long a run for 5%. **The critical-path gate then found that 5% already spent** — `w1f`'s completed pipeline spent it, and the figure is in `docs/decisions.md` § w1f rather than here — so this task is now much likelier to take its second branch than its first, and it arrives at a decision rather than at a number: `w1b`, `w1c`, `w1d`, `w1g`, `w1i` and `w1j` each record what they cost (principle 10), so what this row totals is attributions. A shortfall it cannot attribute is a shortfall it may not resolve by revising the budget (DESIGN.md § Biggest risks). **Two things the mid-wave gate found about that totalling** (§ What the W1 mid-wave gate changed): debt **#15 is retired first, not alongside** — the pool arithmetic is the largest unmeasured piece of the per-round cost and the spike answers `self.slots.highest` from a stand-in flag, so wiring real pools in is what makes this task a measurement rather than a re-run. **But #15 is not what hides the expiry sweep, and retiring it does not reveal it**: `expire_before()`/`expire_after()` have no caller anywhere in `tools/`, so wiring real pools and effects into the fixtures leaves the sweep still unrun. It is unmeasured for want of a call, not for want of somewhere to put one — the spike already runs four turns a round, each calling `resets.turn_started()`, and the hero's builds a real `TimeKey`. **So wiring the two sweeps at those boundaries is this task's, and the sweep's per-call cost is this task's number.** What this task cannot supply is the per-boundary *count* of a real initiative order, since the spike's four turns stand in for a roster `w2c` orders: the cost per call is priced here, the multiplier is `w2c`'s. What this row may not do is wire real effects into the fixtures and conclude the sweep has been priced. And **the attributions are not commensurable, so they are multiplied and not summed**: `w1f`'s cost and `w1d`'s call-count delta are costs on the path the spike already walks (the figures are in `docs/decisions.md` § w1f and § w1d, and are not restated here — if this task's re-measure revises either, the record is the one place to edit), while `w1b`'s is a table of per-operation microsecond prices and `w1c`'s expressly excludes the sweep. Adding those numbers gives a figure about nothing. What this row does with them is multiply each per-operation price by how often a real scenario performs it — `w1b`'s record says so in as many words — and then check the total against what the re-run measures, which is also the only cross-check that can catch a stand-in wired wrong |
| w1l | Docstrings and comments in `src/` and `tests/` cut back to their own code | 👥 | w1h, w1i, w1j | docstring and comment edits, `docs/decisions.md` | every docstring and comment meets `CODING_STANDARDS.md` § Citations and comments' first rule; an argument removed is moved to `docs/decisions.md` first unless it is already there, and every pointer aimed at it moves with it (that section's deleting-prose rule); **no code changes** — each module's AST with docstrings stripped, and with the `pass` or `...` a body left otherwise empty gains, is identical before and after, and the tests pass unchanged |

## W2 — Orchestration 👥

**`w2i` is new and runs first**, added by the M0 / W1 milestone review. `w1k`
measured the budget missed by about a quarter and attributed the shortfall to
three costs, each with a lever (`docs/decisions.md` § w1k). Two of the levers
are engine-side and depend on nothing W2 builds, and every W2 row that prices
itself would otherwise price against a larger deficit than it need be. The third — sweeping only the stores that hold something — stays
`w2c`'s, because the loop owns the count. **The rows that re-ran the benchmark
against "`w0i`'s number" now price themselves against the branch before them**
(`w2c`, `w2c2`, `w2e`): with the rate under 30k before any starts, an absolute
comparison is one no row can pass or fail by its own work.

| ID | Task | Mode | Depends | Produces | Done when |
|---|---|---|---|---|---|
| w2i | **The M0 levers**: the engine-side levers `docs/decisions.md` § w1k names for the slot queries and for Rage as an `Effect` — a slot table built once rather than walked per question, a `refresh()` that does not rebuild what it already holds, an apply and remove cheaper than ~26 µs, and a `TimeKey` comparison that does not go through `Enum.value` | 🔒 | w1k | `creatures/resources.py`, `creatures/effects.py`, `core/timeline.py`, and **`hooks/dispatch.py`'s `attach()` and `detach()` only** — profiled in isolation (`docs/decisions.md` § The `w2i` spec correction; the ablation still prices it), about three quarters of an apply and a remove is `Dispatcher._rebuild()` re-sorting every hook's table for all twenty-five of the hero's sources twice, which no change to the three files above can reach. The table may be maintained incrementally, touching only the hooks the source has handlers on, under two invariants that do not move: the dispatch order is still phase band, then declared order, then attachment sequence (DESIGN.md § Ordering: phase bands, not free integers), and the table's tuples stay the snapshot — `attach()`/`detach()` build new ones and never change one already in the table (`docs/decisions.md` § w0g). `dispatch()` itself is out of scope | **the engine halves of debts #53 and #54 retired, and #55's `TimeKey` half** — the configuration halves stay open, owned by the M1 / W2 milestone review; each lever priced **by ablation**, the way `w1k` attributed the costs (principle 10), and `w1k`'s three-arm measurement re-run against the same W0 baseline, `d71e619` (`main` when `w1k` measured, and no longer `main` once this milestone merges), with the witness showing the same fights, the new ratio recorded beside `w1k`'s. **The spike's configuration does not change**: the hero smiting up to three times a turn and the `raging()` scan four fixtures make are the hostile configuration, and making the spike do less work is a revision of the measurement — `docs/questions.md` #10's, not this row's. If the rate is still under 30k, the shortfall is restated with what is left, and the budget is not revised here either |
| w2a | **Content ACL**: fetch script **pinning the upstream 5etools commit as the content version**, 5etools loader, `refSubclassFeature`/`refOptionalfeature` resolution, `classTableGroups` → `table_value()`, weapon + **armour** + mastery + **species** import | 👥 | w0b | `content/`, `creatures/stats.py` (three fields: `Weapon.range_ft`, one tuple holding the normal/long pair, and the Versatile die on `Weapon`, the Strength requirement on `Armour`) | the 38 XPHB weapons — every one with a die imported with its normal/long range pair and its Versatile die where the table prints one (the pair on ranged and Thrown weapons, the die on Versatile ones, `None` otherwise), and the Blowgun declared (debt #63) — every armour and shield entry **including the Strength requirement heavy armour prints** (`w2f` applies it — debt #27 — and it has nothing to read unless the importer carries it), the species (5etools' `races.json`), and every class table import; `content fetch` records the commit SHA that every `SimResult` cites; no 5etools vocabulary escapes this package. The range pair lands on `Weapon` and the Strength requirement on `Armour` (`creatures/stats.py`) so the importer has somewhere to put them; removing `stats.GREATSWORD` (#13) and the ranged branch (#24) are `w2f`'s (`docs/decisions.md` § The `w2a` spec correction) |
| w2a2 | **Class, background and feat facts, and a weapon's category**: the rest of the content `w2f` validates a build against — split ahead of `w2f` by its spec correction (`docs/decisions.md` § The `w2f` spec correction) | 👥 | w2a, w2f2 | `content/` (`classes.py`, `backgrounds.py` off `backgrounds.json`, `feats.py` off `feats.json`, `weaponCategory` in `weapons.py`, and `fetch.py`'s file list), `creatures/stats.py` (one field: whether a `Weapon` is Simple or Martial — not the `Weapon` protocol, which nothing in the engine reads it through), `tests/` (the weapon fixtures gain the field; class, background and feat fixtures beside them, each bound to its imported entry by a `content` test, as `w2f2`'s are) | every XPHB class imported with its hit die, its two saving-throw proficiencies, its weapon training as a union of entries (Simple; Martial; Martial weapons with a named property — the Rogue's is Simple weapons *and* Martial weapons with the Finesse or Light property, so a Rogue's Dagger is proficient; the Monk's is Simple weapons and Martial weapons with the Light property), its armour training, its skill choices, and the class levels at which its features grant an Ability Score Improvement, a subclass, a Fighting Style and Weapon Mastery; every XPHB background with its three abilities and their two increase patterns (+2/+1 or +1/+1/+1), its Origin feat and its skills; every XPHB feat's name, category (Origin, General, Fighting Style, Epic Boon) and level and ability prerequisites; every XPHB weapon's Simple or Martial category on `Weapon`. Names only where a feature would carry rules: nothing here implements a feat or a class feature (W4). No 5etools vocabulary leaves the package, which means the Rogue's `{@filter ...}` proficiency string is parsed into a domain shape here, and a string the importer cannot parse raises `ContentError` rather than reading as no proficiency |
| w2b | `Action` Command base (`is_legal`/`execute`), Attack, Dash, Dodge, Disengage, **the Medicine-check stabilise, and picking up a dropped weapon** | 👥 | w1f, w1j | `actions/`, and the four files the two debts below are filed against — `actions/` alone cannot retire either (`docs/decisions.md` § The `w2b` spec correction): **`creatures/effects.py`** (#42 — `EffectStore` announces `on_condition_gained` after an application lands and `on_condition_lost` after a removal, telling a condition from an effect by a `CONDITION` class attribute `Effect` declares as `None` and `Condition` already overrides; never an `isinstance` against `conditions/`, which imports `creatures/`), **`creatures/creature.py`** (#48 — dropping and picking up the held weapon), **`hooks/contexts.py`, `ConditionContext` only** (#48 — one queued mutator by which the condition's handler drops what its owner holds, drained by the store against its own creature the way `apply_pending()` drains `apply_effect()`; `Combatant` stays read-only, § w1a. **This sub-item is solo within the task**, as `w1a`'s `Combatant` and `w1f`'s `Weapon` widenings were) and **`conditions/unconscious.py`** (the drop clause moves from `NEEDS_HOOK` to a handler). `creatures/effects.py` and `hooks/contexts.py` are hot-path files, so the change is **priced** by a paired spike run with the witness beside it (`ROADMAP.md` § Sequencing principles, 10) | legality query provably cannot spend a resource. The stabilise is the ordinary action DESIGN.md § Context names, and it **wraps `w1j`'s engine roll** — the Wisdom (Medicine) check that fires `on_ability_check` and `on_stabilize` (debt #51) — rather than rolling its own. Also **debt #42**: `on_condition_gained` and `on_condition_lost` have had no caller since `w0e`, and this task is the first that needs them called: #48's drop is Unconscious's `on_condition_gained` handler. None of its actions applies a condition — `w1j`'s `Unconscious` and the `Prone` it leaves behind are the applications there are, unannounced until this lands, and Shove and Grapple, which #42 names, are in no row (`docs/decisions.md` § The `w2b` spec correction) — the same shape as the one `w1c` retired for the two effect hooks. **Debt #48** is also this task's: nothing drops or picks up an object, which is Unconscious's one nearly-expressible clause |
| w2c | Initiative, turn loop, round loop, the roster, **reaction regained at the start of each of your turns**, `on_initiative_roll`, and the turn-boundary obligations — **not** the opportunity attack, which is `w2c2`'s (`docs/decisions.md` § The `w2c` spec correction) | 🔒 | w2b | `engine/turn.py`, `engine/encounter.py`, `engine/world.py`, `engine/query.py`; `creatures/economy.py` (#41); `creatures/creature.py`, the six Speed-changing conditions in `conditions/` and `actions/dodge.py` (#47); `creatures/effects.py` (#29, #30, #55); `creatures/resources.py`, `engine/saves.py` and `engine/damage.py` as #50's writers; `tools/spike.py` (#55, priced) | Owns the roster and the `InitiativeKey` for each combatant: `tiebreak` is **one independent uniform draw per creature**, `(rng.roll(2**32) - 1) / 2**32` (never a shuffle of the entrants — it has no honest place for a latecomer), a joiner mid-encounter draws its own without touching anyone else's, and a creature leaving is dropped from the roster with its key left alone. The turn loop re-polls after every action, and a reaction comes back at the start of each of the creature's own turns — the invariant is on the **turn** boundary, never the round. **The loop charges the real XPHB action cost of each offer and filters to what the economy can still pay**: `w0i` charged an Action for a Bonus Action self-buff, and because the buff's own `if:` was a condition the buff did not clear, the creature spent its Action on it and never swung again for the rest of that encounter. **Debt #29** is the clock: this loop is what calls `w1c`'s `expire_before()`/`expire_after()`, so it is what tells a store the time. **Debt #35** rides the same boundaries: a save-ends effect's repeat save is rolled at one of those two moments — which one is read off the enum `w1g` declares, never decided here, because `w3f`'s `Perturbation.repeat` has to name the same member. **Debt #30** is the roster's: a queued effect naming a third creature is answered by the world that holds every creature's store, rather than raising. **Debt #41**: `ActionEconomy` cannot be emptied, so Incapacitated and the four conditions that inherit it deny nothing — whether that is a zeroing method or a filter on the offer is this task's call (`docs/decisions.md` § w1h). **Debt #47** rides the same place: nothing can change a creature's Speed, which six conditions need and `turn_started()` already asks the creature for; the six conditions and `Dodging` stop declaring the gap. **Debt #50**: the encounter is the first thing that holds an event log for a whole fight, so it is where resources, saves, effects and the turn and round boundaries are given one to write to. **Debt #55** is the loop's count: `w1k` swept every store at every turn, 32 calls a round, and the loop can sweep only the stores holding an effect — the per-call prices are in `docs/decisions.md` § w1k. Priced paired against the branch before it with a witness (principle 10) |
| w2c2 | **Opportunity attacks and the walk**: the `opportunity_attack` Command, movement offers from the turn loop, the per-step movement charge, and the second attack pool | 🔒 | w2c | `engine/triggers.py`, `actions/opportunity_attack.py`, `engine/attack.py` (#26), `engine/turn.py` (the walk), `tools/spike.py` (#28, the re-run) | **completes `w0g3`'s `engine/triggers.py`** rather than rewriting it: the movement audience, the per-step offer and the initiative ordering are already there, and what this task owes them is the `opportunity_attack` Command and debts **18-20, 26 and 28** of § The W0 debt register (#21 is `w3p`'s and #22 `w3w`'s). **#26 is the one to read before writing the Command**: an opportunity attack is made from inside the mover's turn and may be made from inside another attack's handler, and `engine/attack.py`'s `PooledContexts` serves one attack at a time — `declared()` raises rather than resolving the nested one against the outer one's numbers. The answer its message names is **a second pool, never a deeper one** (`docs/decisions.md` § w1f). **#18** drains an effect an offer queues against the roster `w2c` built for #30. **#20**: the loop that walks the mover passes `provokes=not disengaged(mover)`. **#28** is the per-step movement charge: `w1a` handed the economy a speed nothing draws on, so this walk is the first thing that can spend it, and the re-run below is the first benchmark number that includes the call. An opportunity attack made before the reactor's own turn and another made after it in the same round both resolve. Re-runs `w0i`'s benchmark on a configuration where the offers actually fire, priced paired against `w2c`'s branch with a witness (principle 10), **without** counting an opportunity attack made by a featureless creature as an attack resolution — a cheap resolution added to the numerator of a rate quoted per resolution raises the reported number by making the average resolution less like a real one |
| w2d | `TargetDummy` with every knob from DESIGN.md, including `movement_profile` (`static` / `closes_to_melee` / `kites_at`) | 👥 | w1a | `creatures/dummy.py` | AC sweep 10–22 configurable from YAML; every knob read, validated and held on the dummy; the knobs a hook already carries without a turn (damage defences, Legendary Resistance) act. **The knobs that act on the dummy's turn are held as data and their behaviour is `w2e`'s and `w2g2`'s** — moving, target selection, the attack routine and Regeneration need the turn and the walk this row does not depend on, so "a dummy that closes to melee provokes and is provoked" is `w2e`'s done-when (debt #59, `docs/decisions.md` § w2d) |
| w2e | **APL**: AST whitelist compiler, `NamespaceSchema`, proxies, `Apl.allows()`, default policy, and **all three clauses** — `if:`, `target:` (selector expressions), `move:` (positioning) | 🔒 | w2b, w2c2, w2d | `apl/`; `actions/move.py`, which `Move` moves to from `engine/turn.py` as it gains `away_from` and `hold` (DESIGN.md § Module layout: `actions/` holds every Command); `tools/spike_apl.py` and `tools/spike.py` (#14, #34 — the stand-in this row replaces); `creatures/dummy.py`'s readers (#59) | `self.ragging` fails at load with a suggestion; unmentioned riders and reactions default OFF, **movement being the one exception** — a build with no `move:` clause closes to its nearest enemy; `target: "lowest_hp of enemies.in_reach"` and `move: "toward nearest of enemies until in_reach"` compile through the same whitelist; `Apl` satisfies the `Gate` protocol `hooks/dispatch.py` declares and owes the contract test that says so. **Reactions are entries like any other** — one flat list, not a second one: `{ action: opportunity_attack, if: "..." }` is answered through `Apl.allows()` at the moment `engine/triggers.py` makes the offer, the `trigger.*` root carries the mover and the square being left, and an entry nobody wrote is OFF, so a build that never swings at runners is a build that said so. **All three clauses ship together** — adding a clause after builds exist is a schema migration across every YAML file in git. The spike (`python -m dndsim.tools.spike`; `dndsim bench` is `w2h`'s) is priced paired against the hand-compiled callables it replaces, with a witness (principle 10), **on both configurations** — `--no-provoking`, which the budget is quoted on, and the provoking default, since `move:` is the clause that plans the walk and the chase (`docs/decisions.md` § The W2 mid-wave review): the real compiler costs no more than the stand-in did. **Seam for `w8`:** `best_scored` is **reserved in the action vocabulary** now — the scorer that implements it arrives in W8, but the vocabulary is closed and adding an id after builds exist is the same migration the three clauses were; an `Apl` is constructible programmatically from a list of entry objects without going through YAML text, serialisable back to YAML, and carries a canonical hash — `parse → build → serialise → parse` round-trips to an equal object; and the reserved id is **exempt from the loader's "APL action id no attached feature provides" check** (DESIGN.md § Failing loudly) — permanently, since no feature ever provides it and the scorer does. **Debt #34**: the `move:` clause's `toward … until in_reach` picks the square to stand in, and from `w1d` reach is measured between footprints — so the destination is a footprint question and the stand-in's anchor arithmetic is off by one for anything larger than Medium. **Debt #59, from `w2d`**: a `TargetDummy` has no build and no `apl:`, so its `spec.movement_profile` and `spec.threat_profile` are what its `move:` and `target:` clauses are compiled from — `static` no movement, `closes_to_melee` this row's own default, `kites_at(r)` a retreat to `r` feet; `nearest` and `lowest_hp` the selectors of the same names — and this row owes `w2d`'s moved clause: **a dummy that closes to melee provokes and is provoked**, so the grid is exercised rather than decorative — which needs `OpportunityAttacks` attached to the dummy and its gate answered by the policy compiled for it, since a dummy has no build for `w2f`'s loader to read (`docs/decisions.md` § w2c2). **Debt #60 is no longer this row's** — passing through a creature's space is a rule of the walk, not of the `move:` clause, and goes to `w2j` |
| w2f2 | **The imported weapons in the engine**: the greatsword from the table, the ranged branch, and a flat damage that cannot double on a Critical Hit — split from `w2f` by the W2 mid-wave review along the seam the two halves already had (`docs/decisions.md` § The W2 mid-wave review) | 🔒 | w2a, w2c2 | `creatures/stats.py`, `hooks/contexts.py` (the `Weapon` protocol, from six members to eight: the range and the Melee/Ranged kind), `CLAUDE.md` (its "`Weapon` has six members" ruling, which becomes eight), `engine/attack.py`, `actions/attack.py` and `engine/turn.py` (the world a ranged attack is asked in), `actions/opportunity_attack.py` (melee only), `tools/spike.py`, `tools/skeleton.py`, `content/weapons.py` (the Blowgun and the Melee/Ranged column), `tests/` (the weapon fixtures, shared by `tests/contract/` and `tests/bench/`, and a `content` test binding them to the table) | **Debts #13, #24 and #63**, from the `w2a` spec correction: the spike and the skeleton take their weapons — the greatsword and the spike's maul — from the imported table in `main()` and as parameters everywhere else, the default suite and `-m bench` pass a fixture of each, a `content`-marked test asserts each fixture equals its imported entry, and `stats.GREATSWORD` goes (CI holds no fetched data: `docs/decisions.md` § The `w2f2` spec correction); `Weapon` and its protocol gain the range `w2a` imports and whether the weapon is a Melee or a Ranged weapon (the table's column, since a Dart and a Dagger are both Thrown and only the column tells them apart), and `engine/attack.py` its ranged branch (range and Dexterity for a ranged weapon, while a thrown melee weapon keeps its melee ability and is thrown only at a target out of its reach; long range at Disadvantage, nothing past it; and Disadvantage when an enemy is within 5 feet, XPHB "Ranged Attacks in Close Combat", counting only an enemy that is not Incapacitated, which the engine can already ask, while its "who can see you" clause waits on #39 and is declared as the gap it is rather than assumed, and whose enemies `resolve_attack()` is told through the `World` the `Attack` Command is given; a ranged attack with no world raises rather than skipping the check); an opportunity attack is a melee attack (XPHB "Opportunity Attacks"), so `OpportunityAttack.is_legal()` refuses one made with a ranged weapon, a thrown melee weapon is swung rather than thrown, and the Unarmed Strike a ranged-weapon wielder may make instead is `w2j`'s; Ammunition and Loading are left uncounted, as debt #68 says; and the Blowgun's flat damage gets a representation that cannot double on a Critical Hit. The `hooks/contexts.py` widening and the ranged branch are hot-path changes, priced paired against the base with a witness (§ Sequencing principles, 10) on both spike configurations. **The flat damage is written for more than the Blowgun**: XPHB "Unarmed Strike" deals 1 plus the Strength modifier with no die, and `w2j` builds it on this representation |
| w2f | Build YAML pydantic schema — class + level, **species, background, ASI/feat choices, fighting style, equipment (weapons, armour, shield)**, `apl:`, and party `retreat_when` — plus the `Character` Builder | 👥 | w2a2, w2e, w2f2 | `builds/`, `creatures/character.py`, `pyproject.toml` and `uv.lock` (`pydantic`, DESIGN.md § Libraries before reimplementing), `creatures/stats.py` (#36's field), `engine/attack.py` (#25), `engine/saves.py` and `engine/dying.py` (#36's two readers), `content/classes.py` for the subclass names the unknown-id check reads, and `content/feats.py` for the armour and weapon training a feat grants (`docs/decisions.md` § w2f) | unknown feature id fails with difflib suggestions; every choice a single-classed level 1–12 character makes is expressible, and AC falls out of the equipment — **checked against `w2a2`'s import**, and in the default suite against fixtures a `content` test binds to it; spells, Battle Master maneuvers, Metamagic, Eldritch Invocations and Wild Shape's Beast forms are the exception, since a later row creates each catalogue, and the one row that owns each key adds it to the schema — `w4d2` maneuvers, `w5a` spells and the Metamagic and invocation keys (checked against what `w5d` and `w5e` register), `w7b` Beast forms; and a class, species or feat feature's own option (Divine Order, Primal Order, Rage of the Wilds, Draconic Ancestry, Resilient's ability, Elemental Adept's damage type and the like) is checked against the options the W4 or W5 row implementing that feature registers — every such row, whether or not its cell repeats it — so until it lands a choice in it fails as unknown (`docs/decisions.md` § The `w2f` spec correction); **the loader calls `Dispatcher.bind()` once per creature** — the gate cannot be a constructor argument because the APL's namespace is built over the creature that owns the dispatcher, and a gated handler with nobody to ask raises rather than running free. **Seam for `w8`:** `apl:` is optional, and a build with no `apl:` block loads with the default policy `[{action: best_scored}]`. **W2 owes the default's shape, not its competence** — the scorer that id names arrives in `w8b`, so until then the entry offers nothing and `sim/scenario.py` refuses to simulate the build (debt #99). That is the blocked-and-visible posture. The refusal is the simulation's and not the loader's: a reserved id the loader rejects makes W2's own default policy unloadable. "Plays it, competently, never falling through" is `w8b`'s done-when, and it arrives with no migration precisely because the default is already this entry . **Debt #25**: weapon proficiency becomes expressible here — a build holding what it is not proficient with is what the schema can finally refuse or price, and `engine/attack.py` stops adding the bonus to every attack. **Debt #27**: speed falls out of the equipment the way AC does — `w2a` lands heavy armour's Strength requirement, and this is the first place that can compare it to the build's Strength and take the 10 feet, since nothing before it assembles a creature from its armour. A Versatile weapon held in two hands rolls the `versatile_damage` `w2a` imports, since a build's equipment is the first thing that can say how it is held. `engine/attack.py`'s edit for #25 is a hot-path change, priced paired against the base with a witness (§ Sequencing principles, 10). **The loader attaches `OpportunityAttacks`** to every creature it builds, with the gate it binds: `w2c2` left it to whoever builds the creature, because a creature the APL never names must not make one and a gated handler on a dispatcher with no gate raises (`docs/decisions.md` § w2c2). **Debt #36**, for the same reason one step along: a class grants proficiency in two saving throws, `StatBlock` has no field for them, and `engine/saves.py` adds the bare ability modifier until this schema can say which saves a build is proficient in |
| w2i2 | **The W2 levers**: debt #67 — the cost `w2e`'s compiled APL and real `Move` added to `--no-provoking`, which the W2 late-wave review's re-measure carries below the owner's 22k floor (`docs/decisions.md` § The W2 late-wave review) | 🔒 | w2f | `apl/apl.py`, `apl/namespace.py`, `actions/move.py`, `core/geometry.py`'s `route()`, `tools/spike.py` — the files #67 is filed against and the search `Move` calls | Paired against `3804f05`, the milestone branch before `w2e`, on `--no-provoking` — sibling worktrees, alternating order, at least six pairs: the median ratio is **≥ 0.94**, which carried onto § The W2 mid-wave review's ~23.5k is the 22k floor. The witness shows the same fights on both configurations, and the provoking default's ratio is reported beside it. If the levers cannot reach 0.94, the row records each lever and what it bought, attributes the residue by profile, and asks in `docs/questions.md` whether the floor comes down: the floor is the owner's (#10), not this row's |
| w2j | **Unarmed Strike, Shove and Grapple, escaping, standing up, and the Unconscious Shield** — debts #57, #61 and #62, as the `w2j` spec correction cut the row the W2 mid-wave review placed (`docs/decisions.md` § The `w2j` spec correction) | 👥 | w2f2, w2e, w2i2 | `actions/` (the Commands below, `actions/opportunity_attack.py`'s fallback, and `actions/move.py`'s grapple-range check after a walk, which `w2j2` then widens), `creatures/stats.py` (`StatBlock`'s training always includes the Unarmed Strike, so `resolve_attack()`'s proficiency check adds the bonus unchanged and `engine/attack.py` is not edited), `apl/apl.py` (`COMMAND_IDS` and what an offer's target is, for the new ids, and the default policy's standing up), `engine/turn.py`'s `offers()`, `conditions/grappled.py`, `conditions/prone.py`, `conditions/unconscious.py`, and `creatures/creature.py` (the Shield's bonus, which the Armor Class caches, #61; and the hands a Grapple needs free) | **Debt #57**: XPHB "Unarmed Strike" is one Command per option, each the Attack action's one attack (`COST` the Action, as `Attack`'s), each refused against a target more than 5 feet away: `unarmed_strike`, the Damage option — an attack roll at the Strength modifier plus the Proficiency Bonus, every creature being proficient with its Unarmed Strike whatever else `trained_weapons` names, and on a hit 1 plus the Strength modifier Bludgeoning damage on `w2f2`'s flat damage, so it cannot double on a Critical Hit; `grapple`; and `shove_prone` and `shove_push`, the shover's two choices. Grapple and Shove roll no attack: the target makes a Strength or Dexterity save, its choice (`docs/questions.md` #28), against 8 plus the shover's Strength modifier and Proficiency Bonus, and either is refused against a target more than one size larger. A Grapple needs a hand free (XPHB "Grappling", One Grapple per Hand), counted from what `Creature` holds — a Two-Handed weapon two hands, a one-handed weapon one, a Shield one, a grapple held one — which `w2k`'s second weapon widens without changing the count. A push is forced movement 5 feet directly away from the shover, to a square no creature stands in, passing `provokes=False` and `charge=False` (#20); with no such square `shove_push` is not offered. **Ending a grapple** (XPHB "Grappling", Ending a Grapple): `escape_grapple` is the Grappled creature's Action, a Strength (Athletics) or Dexterity (Acrobatics) check, the better of its two, against the grapple's escape DC; the condition also ends when the grappler gains the Incapacitated condition, and when the distance between the two exceeds the Unarmed Strike's 5 feet, asked after every walk (`Move`, `Retreat`) and every push — so until `w2j2`'s drag a grappler that walks away lets go; `release_grapple` is free and the grappler's. Grappled's Movable clause, the drag, is `w2j2`'s and its `NEEDS_HOOK` cites `w2j2`. This closes `w2b`'s gap — a creature that has dropped its weapon can still strike — and is the melee attack an opportunity attack falls back to when the reacting creature holds no melee weapon (XPHB "Opportunity Attacks": "one melee attack with a weapon or an Unarmed Strike"), which `w2f2` refuses with a ranged weapon: the Damage option only, a Grapple or Shove as an opportunity attack being declared, not offered. **Debt #62**: `stand_up` is a Command paid in movement, half the creature's Speed rounded down, refused at Speed 0 (XPHB Prone: "If your Speed is 0, you can't right yourself") and when less movement is left; it ends the Prone condition and never Unconscious, which is Prone's subclass. A policy with no `move:` clause stands up at the start of its turn whenever it has the movement to, whether or not it then walks (`docs/questions.md` #29). **Debt #61**: an Unconscious creature holding a Shield loses its +2 AC while Unconscious and keeps the Shield (`docs/questions.md` #15, answered). Every new id joins `COMMAND_IDS`. `offers()` is asked before every Command a turn takes and builds these candidates per enemy, so the row is priced on both spike configurations, paired with a witness (principle 10). **#49 is unaffected and the test says so**: Shove and Grapple apply Prone and Grappled, and the one condition that grants immunity to another (Petrified, to Poisoned) is not among them |
| w2j2 | **Passing through, Difficult Terrain, and the drag** — debt #60 and Grappled's Movable clause, split from `w2j` by its spec correction (`docs/decisions.md` § The `w2j` spec correction) | 🔒 | w2j | `core/geometry.py`'s `route()` (a search over squares that cost differently), `actions/move.py` (the cells it blocks, what each step costs, the square a move may end on, and the drag), `engine/triggers.py`'s `walk_provoking()` (a cost per step where it takes one `step_ft`, and a dragged creature moved with the mover), `conditions/grappled.py`, and `actions/unarmed.py` for `Grappling`'s release when the grappler drops (#78) | **Debt #60**: XPHB "Moving Around Other Creatures" — a mover may pass through the space of an ally, of an Incapacitated creature, of a Tiny creature, or of one two or more sizes larger or smaller than itself ("a creature that is two sizes larger or smaller than you", read as at least two), and may not willingly end its move in another creature's space: a walk the movement left would stop inside one stops at the last square clear of them, and `Move`'s and `Retreat`'s destinations stand in nobody's space as they do now; every other creature's space stays impassable. XPHB "Difficult Terrain" names "A creature that isn't Tiny or your ally", so passing an Incapacitated or size-apart enemy costs 1 extra foot per foot and passing an ally or a Tiny creature costs nothing extra (the row as the mid-wave review wrote it made all four Difficult Terrain; the glossary is the rule). Extra costs add — crawling and Difficult Terrain are 5 feet a square each, and a drag is too unless the dragged creature is Tiny or two or more sizes smaller than the grappler — and `route()` plans the cheapest route, not the fewest squares. **Debt #57 (the drag), Grappled's Movable clause**, which retires #57: "The grappler can drag or carry you when it moves, but every foot of movement costs it 1 extra foot unless you are Tiny or two or more sizes smaller than it" — a grappler that walks drags what it holds, the dragged creature moving with it step by step without provoking, on squares it could itself stand in, and Grappled's `NEEDS_HOOK` goes; a grappler that would rather walk free releases first (`w2j`'s `release_grapple`). The walk is priced on both spike configurations, paired with a witness (principle 10): `w2c2` measured route planning at about a third of `resolve_attack()`'s time, and a search that weighs squares and may pass through creatures widens it **Debt #78**: a grappler that dies ends its grapple when it dies, not at the held creature's next turn, and Grappled's `APPROXIMATED` entry for it goes |
| w2k | **What a build carries**: a second weapon, the Light property's extra attack, Ammunition and Loading, and a thrown weapon that leaves the hand — debts #68, #69 and #74, placed by the W2 late-wave review and its files named by the `w2k` spec correction (`docs/decisions.md` § The W2 late-wave review, § The `w2k` spec correction) | 🔒 | w2f, w2j | `builds/schema.py` (what a build holds and carries, with counts), `builds/loader.py` (each carried name resolved against the catalogue, ammunition included), `content/weapons.py` (a weapon's ammunition type, read from `ammoType` and stopping there) and `creatures/stats.py` (`Weapon` names the ammunition it fires), `creatures/creature.py` (what it holds in each hand, what it carries and how many, what `drop_held()` drops, and the turn's one object interaction), `creatures/economy.py` (that interaction reset with the turn), `creatures/character.py` (the Builder's `equip()`), `engine/attack.py` (the Light attack's damage without a positive modifier), `actions/attack.py` (a named weapon, its equip, the ammunition spent and the thrown weapon gone), `actions/pick_up.py` (one dropped weapon of several), a Bonus Action Command in `actions/`, `engine/turn.py`'s `offers()` (an `attack` per enemy per weapon that reaches it, and the Bonus Action attack), and `apl/apl.py` (the new id in `COMMAND_IDS`, `_target_of` for it, and an entry's `with: weapon:` handed to the Command) | **Debt #74**: a build names what it wields in each hand and what it carries beside, and a creature holds up to two weapons — XPHB "Light" (the Bonus Action attack, "with a different Light weapon", the ability modifier added to its damage only when negative, offered only on a turn the creature took the Attack action and attacked with a Light weapon) and XPHB "Attack" (Equipping and Unequipping Weapons: one equip or unequip with each attack), which is how an archer draws a melee weapon. **Which weapon an attack uses is the policy's**: `offers()` builds an `attack` against each enemy with each weapon held or carried that reaches it, and an APL entry names one with `with: weapon: <name>`, checked at load against what the build carries; an entry that names none attacks with what is held, as today. A switch that needs a hand freed first spends the turn's one object interaction (XPHB "Your Turn", Interacting with Things), which `PickUpWeapon` now spends too (`docs/questions.md` #33). **Debt #68**: XPHB "Ammunition" — a weapon with it fires only while the creature carries its ammunition type, each attack spends one piece, and loading a one-handed weapon needs a hand free; XPHB "Loading" is honoured by construction while every Action, Bonus Action and Reaction makes one attack (Extra Attack is not modelled), and the test says so. Recovering ammunition and thrown weapons after a fight is the adventuring day's (`w6a`, debt #80). **Debt #69**: XPHB "Thrown" — a thrown weapon leaves the hand and the next one carried of that name is drawn as part of the attack, so a build carrying one Handaxe throws it once; a thrown weapon is not recovered during the fight (`docs/questions.md` #32). Unconscious's "drops whatever it's holding" drops both weapons held, and `PickUpWeapon` takes back one. Each with a test that a build carrying a finite stack runs out. `engine/attack.py` is on the hot path, so priced on both spike configurations with a witness (principle 10). It lands before W3's paper pass, which reads the action vocabulary, and before `w4b`, whose Dual Wielder, Two-Weapon Fighting and Crossbow Expert read all three |
| w2g | Monte Carlo runner, multiprocessing, stats, CIs; **`SimResult` + its JSON schema**; text/json renderers; the public API — the dummy's turn routine split off as `w2g2` by the row's spec correction (`docs/decisions.md` § The `w2g` spec correction) | 👥 | w2c2, w2d, w2f, w2j2, w2k | `sim/`, `reporting/`, `api.py`; `engine/encounter.py` (who is surprised, #65, and a policy per creature, #66) | identical seed ⇒ byte-identical event log **at any `--jobs`**, because worker records are merged in **iteration order, never completion order**; text output derived from the JSON, not parallel to it; the pool is started behind a main guard and never from a module a worker re-imports (`spawn` re-runs `__main__` in every worker — `w0i`'s first startup measurement fork-bombed the machine it was measuring, and 0.167 s of that startup is real and paid per worker); **`SimResult` carries actions and attack resolutions per round**, so a policy that starves itself is visible as a count rather than only as a disappointing DPR. **Seam for `w8`:** the API accepts an explicit **seed list** (not only a count) and an **APL override** per creature, and returns the **per-seed objective vector** alongside the aggregate — an aggregate is useless to a paired comparison, and the paired comparison is what makes policy search affordable at all. **The M1 golden is this row's**: a level-5 Fighter build with a greatsword and an explicit attack `apl:` against a `w2d` dummy, run through `w2c`'s encounter on `ScriptedRng` — below the API, which takes seeds and not a generator — to the dummy's death, every number an exact integer, its arithmetic re-derived by an agent other than the one that wrote the runner (CLAUDE.md § Working rules). **Debt #65**: who is surprised is a fact of the encounter, and XPHB "Surprise" gives a surprised combatant Disadvantage on its Initiative roll; `w2c`'s `roll_initiative()` already honours a Disadvantage on that roll, so the encounter spec this row reads says who is surprised and the runner imposes it. |
| w2g2 | **The dummy's turn routine**: debt #59 — `damage_per_round`, `regeneration` and `save_dc` become behaviour, split from `w2g` by its spec correction (`docs/decisions.md` § The `w2g` spec correction) | 👥 | w2g | `creatures/dummy.py` (a routine entry is an attack or a save; the load-time refusals below), `apl/dummy.py` (the routine in the dummy's list; Regeneration attached by `arm_dummy()`, which already holds the generator), `actions/` (the routine as one Command), `engine/turn.py` (`offers()` offers it), and `apl/apl.py` only if the Command takes an id of its own | **Debt #59**: the dummy's turn knobs become behaviour, each with a test that it acts in a fight `w2g`'s scenario assembles — `w2g` runs a dummy in an encounter first, one that never strikes back. **The routine** is the dummy's Action: every `damage_per_round` entry once, in order, each against up to `targets` distinct enemies its `threat_profile` picks, one roll per target. **An attack entry** (`to_hit`) is a melee attack with a 5-foot reach resolved through `resolve_attack()`, so the defender's hooks and the damage order apply, its total exactly d20 + `to_hit` and its damage exactly `dice` + `flat` (the dice doubling on a Critical Hit, the flat not) — without editing `engine/attack.py`, a hot-path file. **A save entry** (`save: <ability>` in place of `to_hit`) forces that saving throw at `spec.save_dc` through `engine/saves.py`, `dice` + `flat` damage on a failure and half on a success, as save-for-half (`docs/decisions.md` § w1g); it reaches any distance, its `targets` picked from every enemy, since it stands in for an area the dummy has no template for. **`regeneration`** is hit points regained through `heal()` at the start of the dummy's turn while it has at least 1. **Refused at load**, naming the knob: a save entry with no `save_dc`, a `save_dc` with no save entry (a knob nothing reads), and an attack entry on a dummy that kites at more than 5 ft, which keeps out of its own reach — `kites_at(5)` stays within it and is accepted (`docs/questions.md` #34, #35) |
| w2h | Typer CLI as a **thin adapter** over `api.py`: `sim`, `inspect`, `validate`, `trace`, `content fetch`, `bench`, with the global `--seed`, `--log-level` and `--jobs`. **`day`, `compare` and `check` are not this row's**: each wraps machinery a later task builds (`w6a`'s adventuring day, `w6b`'s compare harness and `--sweep`, `w3b`'s linter and no-op detector), and each of those rows carries its own command; `derive` is `w8k`'s. `trace` and `inspect` need an API surface `w2g` did not ship — one seed's event log, and a loaded build — so both are added to `api.py` here, and so is `bench`, which wraps `tools/spike.py`'s measurement and its verdict, so that every command stays over `api.py`, and the log is rendered by a reporter, never in `cli.py`. `typer` is the dependency DESIGN.md § Libraries before reimplementing names; `rich` is not added until a report needs it (`docs/decisions.md` § The `w2h` spec correction) | 👥 | w2g, w2a, w2f | `cli.py`; `api.py` (`trace`, `inspect`, `bench`); `reporting/render_trace.py`; `pyproject.toml` and `uv.lock` (`typer`) | every command this row owns runs on its DESIGN.md § Verification line — `validate`, `sim` and `trace` against `builds/fighter_gwm_l5.yaml`, `content fetch` and `bench` with no build — and `inspect`, which § Verification does not list, on its § CLI surface line against the same build, and `validate` and `bench` fail with a non-zero exit code on what they refuse; no simulation logic lives in `cli.py`. Handler attribution on a `trace` line (debt #82) and `inspect`'s unreachable APL entries (debt #83) are not in it: the records and the APL carry neither today |

> **M1 — A level-5 Fighter with a greatsword kills a dummy**, and every number is
> reproduced by a hand-computed golden test.
>
> **The Fighter has no class features.** Extra Attack, Second Wind and Action
> Surge are `w4d`'s and weapon masteries are W4's, and nothing is authored before
> W3's exemplars, so M1's Fighter is what `w2f` loads — a level-5 proficiency
> bonus, its ability scores and a greatsword — with an explicit `apl:` holding
> an attack entry, since the default `[{action: best_scored}]` offers nothing
> until `w8b`, swinging once per Action at a `w2d` dummy until it drops. The
> golden is `w2g`'s, the first row that has a build, a dummy and an encounter
> to run together. It runs at the encounter level, below the API, on
> `ScriptedRng`: the API seeds `MersenneRng` from a seed list and takes no
> generator, and `w3a`'s harness comes after M1 (`docs/decisions.md` § The
> M0 / W1 milestone review).

## W3 — Freeze gate 🔒

The highest-leverage wave in the project. Skipping or rushing it is how the grind
produces 400 subtly wrong features.

One task changed shape after review and two are new. **`w3e` is batched rather
than solo**: 400
prose features classified by hand, alone, is the most tedious task in the plan
sitting directly on the crux, and it degrades quietly because nothing downstream
detects a sloppy classification until features are written against it. Batching
the rows and triaging only the low-confidence and gap buckets costs a fraction of
the attention and spends it where it decides something. **`w3j` and `w3l` are
new**: `w3j` because M2 has to be measured rather than asserted (see M2), and
`w3l` because the statistical harness — the only oracle in the project an author
cannot fake — had no task producing it.

**`w3m` and `w3n` were added by the M1 / W2 milestone review**, which found an
APL surface no row designed (debt #76) and a runner nothing measured (debt #85).
Both land before M2: `w3m` because an APL key added after the grind is a
migration across every build file, and `w3n` because every W4 batch's
statistical check runs through the runner it prices (`docs/decisions.md`
§ The M1 / W2 milestone review).

**`w3o` was added by the plan review after `w3d`**, which placed debt #88: the
exemplars exist and no build can have one, so `w3l`'s with-and-without
measurement and `w3g`'s skill would both be written against a feature nothing
attaches (`docs/decisions.md` § The plan review after w3d).

**`w3p`–`w3w` were split off `w3f`**, one row per kind of gap, once the paper pass
had counted them; `w3f` keeps the freeze and the `Perturbation` vocabulary. They
run in series, because each edits `hooks/contexts.py` or `hooks/definitions.py`
(`docs/decisions.md` § The `w3f` spec correction). Each of the nine rows also
writes what its change forces, without naming it: the generated `docs/hooks.md`
and `docs/apl.md`, the tests, `reporting/render_trace.py` when a record changes
shape, and `tools/spike.py` where it stands in for a changed protocol.

**`w3x` was added by the plan review after `w3r`**, which found the first three of
those rows costing the attack about 8% between them. It follows `w3w`, so the
levers are pulled once, on the finished shape, and precedes `w3f`, after which
that shape is what every feature is written against (`docs/decisions.md` § The
plan review after w3r).

| ID | Task | Mode | Depends | Produces | Done when |
|---|---|---|---|---|---|
| w3a | Golden harness, `scripted_rng` fixture, `parts_by_source` assertions | 👥 | w2c | `tests/golden/conftest.py`; `content/fetch.py` for #84 | exact-integer assertions, no distributions — and the fixture fixes the *unit of work*, not just the dice: `w0i` wrote exact counts against a benchmark whose encounters resolved 30 attacks on the seed it was written on and something else on 3 seeds in 60. **A harness whose unit of work depends on the dice cannot carry exact-integer assertions**, and the fix is an invariant the fixture guarantees, not a larger sample — **Debt #84**: `content fetch` with no SHA fetches one pinned in the repository, the SHA the dataset test's counts were written against, and moving it is a reviewed diff |
| w3b | Feature linter + no-op detector + golden-coverage collection test, wired to `dndsim check` and to **every batch PR** | 👥 | w3a, w3f, w2h | `tools/check_features.py`, `noop_report.py`; `cli.py`'s `check` command, moved here from `w2h` (`docs/decisions.md` § The `w2h` spec correction); the reachability check in `apl/` and its report in `api.py`'s `inspect`, for #83; `features/classes/barbarian/raging.py`, over the sixty lines when they were first counted, and its golden, which left two handlers silent; `.claude/skills/feature-authoring/SKILL.md`, which tells an author to run the command (`docs/decisions.md` § w3b) | catches missing `# PHASE:`, private access, stray `import random`, `try`/`except` or `hasattr` in `features/`, a feature file over 60 lines of code (imports, docstrings, the quoted `SOURCE_REF` text and comments excluded — `docs/decisions.md` § w3d), a `SOURCE_REF` without a quoted rules sentence, a `dndsim` import inside an analytic expectation, a `DEBUFF_PROFILE` with no `save=` where the rules text has one, or a `repeat=` that disagrees with which end of the turn the quoted sentence names, and any write outside a packet's file allowlist. A profile's key outside the closed vocabulary is not the linter's to catch: `Perturbation` refuses it as it is constructed. **The checks that read the tree run as a test under `tests/contract/`**, which CI already runs, so no workflow edit is needed; **the allowlist needs the packet and a base to diff against**, neither of which CI's test job has, so `dndsim check` takes both and the batch's session runs it before its PR is ready (`docs/decisions.md` § The plan review after w3f). **#83**: `dndsim inspect` reports which APL entries can never fire, the APL's counterpart of the no-op detector (`docs/decisions.md` § The `w2h` spec correction) |
| w3c | Generate `docs/hooks.md` and `docs/apl.md` from the registries (`docs/score.md` joins them in `w8b2`, same generator) | 👥 | w0e, w2e | `tools/gen_docs.py` | CI fails if generated docs are stale |
| w3d | **Reference exemplars**: Rage, Sneak Attack, Uncanny Dodge, hand-built | 🔒 | w2e | `features/base.py`, `params.py`, `TEMPLATE.py`, the three exemplars | all three pass goldens; they become the skill's examples. They are built before `w3f` closes the `Perturbation` vocabulary, so Rage's and Uncanny Dodge's profiles are added there rather than here — the one part of an exemplar that is deliberately unfinished when this row lands |
| w3e | **Paper pass**: classify all ~400 combat-relevant features to a hook. **Batched against a fixed row schema**, then human-triaged | 🚀 → 🔒 | w3d | `docs/feature-hook-map.md` | every feature has a row: `feature_id \| hook \| scope \| phase \| resource \| once_per \| confidence \| gap_kind`. Gaps are classified **additive** (a new hook) or **structural** (a missing context field, or a hook firing at the wrong pipeline point). **The pass also confirms the shape of what a hook hands out** — the `Combatant` and `Weapon` protocols `w1a`/`w1f` widened, and the context fields — because a field ~400 features need and cannot reach is a structural gap found at the cheapest moment there is |
| w3p | **Who is where, and who sees whom**: the `Combatant` view answers where another creature stands, whose side it is on, whether it can be seen, and the facts a rider asks of it | 🔒 | w3e | `hooks/contexts.py` (the `Combatant` view), `engine/world.py`, `engine/query.py`, `engine/turn.py` (a turn taken), `creatures/creature.py`, `creatures/effects.py` (the `Roster` a creature reaches its encounter through), `creatures/stats.py`, `creatures/character.py` and `creatures/dummy.py` (a creature type, which no stat block has, named in `rules/enums.py`), `engine/triggers.py`, `engine/attack.py`, `conditions/`, `actions/dodge.py`; `features/classes/barbarian/` and `features/classes/rogue/` for the exemplars' three `APPROXIMATED` clauses on #39 and #90 — `engine/attack.py` and `hooks/contexts.py` are hot, so priced on the spike | **#90**: a handler asks how far one creature is from another, whether they are allies, and who stands within a distance of a creature; Sneak Attack lands with an ally of the Rogue's within 5 feet of the target who isn't Incapacitated, and Rage is extended by an attack on an enemy and not on an ally. **#39**: a creature can be asked whether it can see another — line of sight, Blinded and Invisible, with a seam for Blindsight and its like — and the clauses #39 lists in `conditions/` and `actions/dodge.py`, `w2f2`'s close-combat Disadvantage, and Uncanny Dodge's "an attacker that you can see", ask it. **#21**, after #39: a creature that cannot see the mover is offered no Opportunity Attack. **`COMBATANT`**: size, creature type, AC, level, conditions, and whether it has taken a turn this encounter. A creature in no encounter answers every question without raising |
| w3q | **What an attack, a save or a check is**: the facts of the event every context of it carries | 🔒 | w3p | `hooks/contexts.py`, `engine/attack.py`, `engine/damage.py`, `engine/saves.py`, `engine/d20.py`, `engine/turn.py` and `creatures/effects.py` (the repeat save's cause), `creatures/stats.py` (the two-handed grip) and `creatures/creature.py`, `rules/constants.py` (Heavy's 13), `actions/` (`actions/unarmed.py` for #98), `conditions/`; `features/classes/barbarian/` and `features/classes/rogue/`; `tests/interaction/` and `tests/golden/test_sneak_attack.py` — priced on the spike | **#89**: the hit and damage contexts carry the ability and the Advantage, the incoming-damage context says the damage is a hit's, and the exemplars drop the three fields they remember them in (`docs/decisions.md` § w3d). **#40**: every attack context carries the distance and a hit can be made critical, by a mutator that leaves `crit_threshold` alone; Paralyzed's, Unconscious's and Prone's clauses are written and their strict xfails become plain tests. **#93**: the Heavy property imposes its Disadvantage, and the Sneak Attack golden's two Greatsword scripts change with it. **`WEAPON`**: thrown or melee, two-handed grip, part of the Attack action, Opportunity Attack, the Light property's extra attack, and a spell attack, which `w5a` is the first to set. **`MASTERY`**: a declared attack's mastery can be swapped or added to, which `w4a` is the first to read. **`SAVEWHY`**: a save or check names the condition, spell or effect it is against, and a repeat save names its own. **#98**: a Shove and a Grapple force their save through `force_save()`, so each extends a Rage |
| w3r | **A d20 already rolled**: the reroll, the replaced or floored die, the late bonus, and the outcome turned | 🔒 | w3q | `hooks/contexts.py`, `engine/d20.py`, `engine/attack.py`, `engine/saves.py`, `engine/dying.py`, `engine/turn.py` (Initiative), `rules/enums.py` (the sense a check requires, the share of damage a save leaves), `rules/constants.py` (the close-combat and long-range reasons for Disadvantage), `actions/` (a check's result, the dummy's save), `creatures/dummy.py`, `hooks/definitions.py` (an ability check has no hook after its roll: a hook registered ahead of `w3w`), `conditions/`, `docs/hooks.md`, the hook count and list in `DESIGN.md` and `CLAUDE.md`, the count in the docstrings of `hooks/` (`registry.py` and `__init__.py` among them), and the tests under `tests/contract/` that hold the count — priced on the spike | **`D20`**: every D20 Test can be rerolled, have its die replaced or floored, or be added to after the roll, by one mutator shape on all of them, and a hit can become a miss or a miss a hit before its damage is rolled; the engine rolls, never the handler. **`ADV`**: Advantage and Disadvantage can be forgone or forbidden and one source of either removed, without order between handlers mattering, and a forced save can be given either per target. **#37** and **#38**: a save and a check can be made to fail, a check says which sense it needs, and the clauses #37 and #38 list in `conditions/` are written. What a forced success and a forced failure on one roll mean is not settled by a quoted sentence, so it is asked in `docs/questions.md`. **`HALFSAVE`**: a save says it halves damage, and its result can change the fraction |
| w3s | **The damage already in the bag**: retyped, replaced, rerolled, pierced, absorbed | 🔒 | w3r | `hooks/contexts.py`, `core/dice.py`, `engine/damage.py`, `engine/attack.py`, `engine/saves.py` (a save's damage that ignores Resistance), `engine/healing.py` (a healing die), `engine/dying.py`, `creatures/creature.py` and `creatures/resources.py` (the pool that absorbs), `features/classes/rogue/sneak_attack.py` (its dice take the attack's type, whatever that has become), `tools/gen_docs.py`, `tests/golden_harness.py`, `hooks/definitions.py` (`on_damage_roll` fires before the dice are thrown, so the hook that shows a rolled damage die is registered here), `docs/hooks.md`, the hook count and list in `DESIGN.md` and `CLAUDE.md`, the count in the docstrings of `hooks/` (`registry.py` and `__init__.py` among them), and the tests under `tests/contract/` that hold the count, the damage order as `DESIGN.md` and `CLAUDE.md` state it, and `DESIGN.md`'s `pool(t)` — priced on the spike | **`BAG`**: a part can be retyped, replaced or multiplied, and a die added that a Critical Hit leaves single, with the `dice`/`flat` split still the default. **`DICE`**: a damage or healing die can be rerolled, floored or maximised, and an attack's damage dice after they are seen, on a hook of the attacker's between the throw and `on_incoming_damage`; the healer's look at a healing die is `w3w`'s, with #17. **#23**: a reduction can be limited to damage types. **`PIERCE`**: damage can ignore Resistance or Immunity. **`ABSORB`**: a pool absorbs damage after Vulnerability and before temporary hit points. **`PREVENT-HP`**: `prevent()` takes the hit points it leaves. `engine/damage.py` stays the only code that holds the resolution order, and DESIGN.md's and CLAUDE.md's statements of it change in the same PR, `pool(t)` counting the pool `ABSORB` adds (`docs/decisions.md` § The plan review after w3r) |
| w3t | **A handler starts something**: the queue of follow-ups the engine drains after the event | 🔒 | w3s | `hooks/contexts.py`, `hooks/dispatch.py`, `engine/`, `core/log.py` (a handler's roll is a record), `creatures/effects.py` (the drain), `creatures/resources.py`, `conditions/`, `actions/` (`actions/unarmed.py`: Shove's push and a follow-up's are one; and what a Command does around its roll is one event with it), `sim/scenario.py` (an attack before the first round), `reporting/render_trace.py` (the new records), `docs/hooks.md` — priced on the spike | **`FOLLOW`**: a handler asks for a forced save, separate damage, healing, temporary hit points for another creature, a push, pull or teleport, or an attack, and the engine that owns the event resolves them once, in the order asked, after it, as `apply_effect()` is drained; a follow-up can start another, and a cycle raises rather than hangs. A save's follow-up says what each result does. **`ROLL`**: a handler can ask for a die and read it, off the encounter's `Rng` and in the log. **`RESTORE`**: an expended use or slot can be given back outside a rest. **#44**: a handler can ask the engine to kill its owner, and Exhaustion's sixth level does |
| w3u | **What the policy chose, and Commands that change**: a gated handler reads its entry, and one feature adds to another's Command | 🔒 | w3t | `hooks/dispatch.py` (the `Gate`), `hooks/contexts.py` (`ctx.choices`), `apl/apl.py`, `apl/schema.py`, `rules/enums.py` (which action a Command is), `features/base.py`, `features/params.py`, `actions/`, `creatures/economy.py` (what an extra action may be spent on), `creatures/creature.py` (a vetoed attack's weapon goes back to its hand), `engine/follow_ups.py`, `builds/loader.py`, `sim/scenario.py` (an override's parameters), `tools/spike.py` (its gate), `tools/gen_docs.py`, `features/classes/barbarian/` (Rage's Command takes riders), `docs/apl.md`, `docs/hooks.md` — priced on the spike and on `bench`'s runner | **#92**: the gate returns the entry that answered it (`docs/decisions.md` § w3e), so a gated handler reads its `with:` parameters; every build file in `builds/` fights with per-seed results identical. **`RIDER`**: a feature adds to another feature's Command by its id, and the Command names no rider. **`ACTION`**: one attack of the Attack action can be replaced, a Command can cost less or be folded into another, and an extra action can be barred from a kind of action. A Command cast or replaced by a spell waits for `w5a`'s spells and declares it |
| w3v | **How long an effect lasts, and what it does to movement** | 🔒 | w3u | `core/timeline.py`, `creatures/effects.py`, `creatures/creature.py`, `creatures/economy.py`, `conditions/`, `engine/attack.py` (reach), `engine/triggers.py`, `engine/turn.py`, `core/geometry.py`, `actions/`, `hooks/dispatch.py` and `hooks/contexts.py` (a suppressed effect's handlers, and what suppression asks), `engine/follow_ups.py`, `rules/` (`MovementRule`), `features/classes/barbarian/` (Rage's ten-minute limit) — priced on the spike | **#16** (`DUR`): a duration is counted in rounds or minutes, and expires at the same point of the same creature's turn. **#49**: an immunity switches a held condition's handlers off while it lasts and on again after, and Petrified's `APPROXIMATED` clause goes; and a held `REQUIRES_SIGHT` effect is off while its holder is Invisible and its caster cannot see it, and Invisible's `APPROXIMATED` clause goes. **#31** and **#43** are settled by the paper pass and need no engine change (`docs/decisions.md` § w3e): each file says so where an author would meet it. **`SPEED`**: Speed raised, a Fly or Swim Speed gained and a movement rule changed while an effect lasts. **`REACH`**: reach lengthened while an effect lasts, which the attack and the Opportunity Attack both read. **#101**: an attack of the Attack action may unequip a weapon in place of equipping one |
| w3w | **The new hooks**: every additive gap, and the handler's name on a trace line | 🔒 | w3v | `hooks/definitions.py`, `hooks/contexts.py`, `hooks/dispatch.py`, `core/log.py`, `reporting/render_trace.py`, `hooks/source.py` (the radius a watcher sets), `creatures/effects.py` and `creatures/resources.py` (which write records of their own), `creatures/economy.py` (when an Attack action is over), `engine/` (`engine/saves.py` for #100), `actions/`, `conditions/`, `apl/apl.py` (whom an observer's gate asks about), `docs/hooks.md`, the hook count and list in `DESIGN.md` and `CLAUDE.md`, the count in the docstrings of `hooks/` (`registry.py` and `__init__.py` among them), and the tests under `tests/contract/` that hold the count — priced on the spike | **`OBS-ATTACK`**, **`OBS-TEST`**, **`OBS-TURN`**: `OBSERVER` hooks for another creature's attack, D20 Test or drop to 0, and turn, carrying the mutators the owner's own hooks have. **`ON-ACTION`**: a creature taking an action, Bonus Action or Reaction, with a veto. **#17**: the healer's side of `on_heal`, with the healing dice as `w3s` lets them be changed. **#22**: a creature entering a radius the watcher sets, reach being one. **`SPELLDMG`** and **`OBS-CAST`** are registered and `w5a` dispatches them; the caster can change a spell's damage before its dice are thrown and after, as `w3s` lets an attacker. **#45**: a cast can drop one target, and Charmed's clause is written. **#82**: a record carries the provenance the dispatcher stamps, and `trace` prints it. Every other new hook has a caller in the engine and a test that it fires; an event nobody observes costs no dispatch (`Dispatcher.responsive()`). **#100**: a handler can have a save answered while its own event is open |
| w3x | **The levers of the hook rows**: debt #67 — what `w3p`–`w3w` added to every attack, taken back before the freeze (`docs/decisions.md` § The plan review after w3r) | 🔒 | w3w | `engine/attack.py`, `engine/d20.py`, `engine/damage.py`, `hooks/contexts.py`, `hooks/dispatch.py`, `creatures/creature.py`, `apl/` and `actions/move.py` (the older half of #67), `tests/bench/gate_reference.json`; and what the levers reached beneath them: `core/dice.py`, `core/geometry.py`, `core/rng.py`, `core/timeline.py`, `creatures/economy.py`, `creatures/effects.py`, `creatures/resources.py`, `rules/enums.py` (`docs/decisions.md` § w3x) | **Debt #67**: `tests/bench/pair.py` against `3804f05` gives a median of **≥ 0.94** on `--no-provoking`, the 22k floor, with the default's ratio beside it and the same fight on both. No hook changes its scope, its context's mutators or what it means, and no golden or per-seed result moves. If the levers cannot reach 0.94, the row records each one and what it bought, attributes the residue by profile, and leaves the floor where it is for the M2 / W3 milestone review. The benchmark gate's reference is re-recorded with its provenance (§ w3i) |
| w3f | **The freeze**: **close the `Perturbation` vocabulary** and the hook registry together | 🔒 | w3x | `hooks/definitions.py` (final), `features/perturbation.py`, `features/base.py` and `features/TEMPLATE.py` (where a feature declares its profile), `docs/feature-hook-map.md`, the freeze guard under `tests/contract/`; `features/classes/barbarian/` and `features/classes/rogue/` for the exemplars' profiles (`docs/decisions.md` § w3d) | registry frozen; CI guard enabled, as a test CI already runs and not a workflow edit. **#95**: every code in `docs/feature-hook-map.md` § Gaps has been closed by the row it names, or goes to a later wave or to `declare`, with the reason. The perturbation keys the scorer reads off a buff or debuff — offensive (`to_hit`, `advantage`, `damage_per_hit`, `extra_attacks`, `crit_range`) and defensive (`target_ac`, `target_save`, `advantage_against`, `their_disadvantage`, `damage_taken`, `action_denied`, `speed`) — are closed and CI-diffed on the same terms as the hooks. **The structural fields are a separate, fixed set and are not perturbations**: `targets=`, `max_targets=`, `duration=`, `concentration=`, and the three that say how an effect ends — `save=`, its optional `repeat=` (end-of-turn / start-of-turn, which select between the two `E[N]` formulas) and `ends_on_damage=`. **`repeat=` takes the enum `w1g` declares in `rules/enums.py`, never a string literal of this row's own**: debt **#35** files it as one member read by both the engine that rolls the repeat save and this profile, and two sets of literals that can disagree is the divergence it was filed to prevent — in the row that owns the field, which is why it is said here. Only the first list is the closed vocabulary; closing over both would reject DESIGN.md's own Bless and Hypnotic Pattern profiles, which set four and five structural fields respectively. An effect that does not fit declares nothing and falls back to the scorer's intercept, which is `NEEDS_HOOK`'s logic applied to the value model; positioning control is the standing example of one that does not fit. **The `w3d` exemplars gain their profiles here**, because they were hand-built before this vocabulary existed and they are what `w3g`'s skill teaches from: Rage declares `damage_per_hit` and `damage_taken`, Uncanny Dodge declares `damage_taken`, and Sneak Attack declares nothing and falls back to the intercept — which is the more useful half of the lesson, since a rider is not a perturbation. Without this the skill asks a fresh agent to author a profile from three examples that carry none, and a missing profile fails silently: `w3l` has nothing to validate against. (`docs/decisions.md` § The `w3f` spec correction) |
| w3g | `.claude/skills/feature-authoring/SKILL.md` (≤3 pages) | 🔒 | w3f, w3o | the skill; `conditions/base.py`, whose imposed conditions could not take a repeat save; `creatures/creature.py`, which could not say whose turn it is; `docs/feature-hook-map.md` § Gaps, where each closed code gains the call that answers it, and `tests/contract/test_feature_hook_map.py`, which holds it to one | **An author needs `docs/decisions.md` for nothing**: the map sends the reader of a closed code to that code's record, a file no batch agent can afford to open (`docs/decisions.md` § The plan review after w3f). A fresh agent implements a held-out feature — a buff or debuff outside `w3j`'s slice — correctly from the skill and the files it points at alone — **including a `Perturbation` profile on a buff or debuff**, which is the one W8 seam that lands in authoring surface rather than in a signature (DESIGN.md § Buffs and debuffs). Declared after the grind it is a retrofit across every one of the ~30–50 effects in `features/` |
| w3h | Interaction matrix v1 (~50 hand-computed combos) | 🔒 | w3d | `tests/interaction/` | crit+rider, resistance+halving, chained attacks covered |
| w3i | CI benchmark gate: median-of-N with warmup, against a same-run microbenchmark baseline | 👥 | w0i, w2h | the gate's runner under `tests/bench/`; **the CI job itself is a `.github/workflows/` edit, which the loop never commits**, so the row drafts it as a pull request for the owner, as debt #77 was (`docs/workflow.md` § Merge authority; `docs/decisions.md` § The M1 / W2 milestone review) | a deliberate slowdown fails CI **and a rerun on unchanged code does not**. Tracked-but-non-blocking until its variance is known. Three constraints `w0i` measured: **1,000 encounters is a floor, not a default to trim** (at 200 the same machine spread 9% across three consecutive runs — wide enough to hide the regression the gate exists to catch; at 1,000 it is 0.2%); the gate **asserts its own fixtures still did their work**, off the no-op detector's counters, because the cheapest way to make a benchmark faster is to stop a rider firing and `w0i` shipped for a while with the one handler that paid for the dispatcher's two expensive escape valves never running; and when the gate does fire, **the reserve lever is the shape of `DamagePart`/`Modifier`** — a `NamedTuple` constructs in ~0.38 µs and a plain slotted class in ~0.28 µs against a frozen dataclass's ~0.9 µs — never the object model `w0i` refused |
| w3j | **The canary batch**: Rogue core + Thief only, authored by one agent from the skill alone, treated as semi-disposable | 🚀 | w3g, w3k, w3b, w3l | `features/classes/rogue/`, their goldens under `tests/golden/`, an API-friction report, and what it revises: `apl/dummy.py`, `apl/apl.py`, `tests/statistical/`, the authoring skill and `docs/feature-hook-map.md` | the batch lands needing no correction — or the API is revised and the batch is rewritten. `w3k`'s reviewer pass runs over it before it is accepted, and finds at least one real discrepancy or is judged useless and cut |
| w3k | **Reviewer-pass harness**: a read-only review prompt that sees the quoted rules text and the code but not the author's reasoning, and that **re-derives each golden's expected number from the rules text alone** before comparing it with the author's | 👥 | w3d | `.claude/skills/feature-review/` | run against the three `w3d` exemplars, the only goldens with a quoted `SOURCE_REF` when it lands: every golden's number re-derived from its quote with the working shown, and each discrepancy reported or none found. Whether it finds a real one or is judged useless and cut is settled on `w3j`, whose batch it reviews |
| w3l | **Statistical harness**: the `expectation` declaration on features, **perturbation-profile validation** (measure the real DPR difference **on both sides** — ours and the enemies' — with and without the feature attached; a profile >10% off its own implementation fails the batch, on the same terms as `expectation`), 200k-attack comparison, Wilson intervals for rates and Student-t for means, wired to **every batch PR**; plus the invariant property tests (damage never negative, HP conservation, one reaction per turn, effect count back to baseline after an encounter) | 👥 | w3a, w3b, w3f, w3o | `tests/statistical/`, **the closed form that turns a profile into a predicted difference included**: `engine/estimate.py` is `w8a`'s, so nothing else computes one before the grind (debt #104); `features/base.py` for the `expectation` declaration, and the `w3d` exemplars in `features/classes/`, which gain theirs here as they gained their profiles in `w3f`; `.claude/skills/feature-authoring/SKILL.md`, which tells an author to declare one (`docs/decisions.md` § w3g) | a feature whose implementation is 10% off its declared expectation fails the batch; an `expectation` that imports `dndsim` is a linter error, not a review comment. **Every key of the vocabulary is predicted, or listed in the harness as unmeasured with the reason**, and a profile using an unmeasured one is reported and never passed: a W4 batch may not extend the harness (§ Standing rules, 8). **A profile is measured while it holds**: a `duration` over the turns the effect is up, and one without a `duration` over the event it answers, or Uncanny Dodge's one halved hit a round fails against a profile that halves every hit. The enemies' side is read from the fight's log, since `SeedResult` counts the party's damage alone (`docs/decisions.md` § The plan review after w3f) |
| w3m | **Options under one gate id**: how a policy picks among the options of an action answered under one id — first the opportunity attack's Damage, Grapple and Shove (debt #76), placed by the M1 / W2 milestone review (`docs/decisions.md` § The M1 / W2 milestone review) | 👥 | w2e, w2j | `apl/apl.py`, `actions/opportunity_attack.py`, `builds/loader.py` and `apl/dummy.py` (the policy handed to the reaction that asks it), `engine/triggers.py` (a walk a reaction pushes or knocks Prone ends there) — `docs/decisions.md` § The `w3m` spec correction | **Debt #76**: an APL can say which option of an opportunity attack it takes, through the same entry list and `if:` every other entry uses, and an option no entry names is OFF — except the Damage option, which an `opportunity_attack` entry already means, so every build YAML in `builds/` loads and fights unchanged (per-seed results identical). The option vocabulary is closed and validated at load with a suggestion, like an action id. A mover an opportunity attack pushes or knocks Prone stops that walk where it stands, and its policy plans the rest of its movement afresh. **Priced** — `walk_provoking()` and the opportunity attack's handler are walked in the spike's default configuration, so a paired spike run on both configurations, the witness showing the same fights, is recorded in the decision record (principle 10). **Seam for `w8`:** `best_scored` sees each option as its own offer. Lands before M2, because adding an APL key after the W4 grind is a migration across every build file |
| w3n | **The runner's levers**: debt #85 — the real runner resolves about a fifth of the attacks a second the spike does, which nothing measured until the M1 / W2 milestone review (`docs/decisions.md` § The M1 / W2 milestone review) | 🔒 | w2g, w2h | `engine/turn.py` (`offers()`), `actions/unarmed.py` (`unarmed_options()`), `apl/dummy.py` and `sim/scenario.py` (a dummy's policy compiled once per scenario, not once per encounter), `api.py`'s `run_bench()` and `cli.py`'s `bench` for the runner's own measurement; `engine/triggers.py`'s `walk_provoking()` and `actions/move.py`'s `_Terrain` and `core/geometry.py`'s clearance, which `Move` cannot ask while it is private, for #86 — a hot-path file, so priced on the spike too | **Debt #85**: `bench` reports the runner's rate beside the spike's, on a fixed build, dummy and seed list, so the cost a comparison pays is measured rather than inferred from the spike; the levers are priced paired against the milestone branch with a witness (principle 10) and keep every fight — per-seed results byte-identical; whether the runner gets a floor of its own is asked of the owner in `docs/questions.md`, not set by the row. **Debt #86**: `walk_provoking()` takes one way of pricing a step, not two, and `Move`'s stand search asks `core/geometry.py`'s clearance rather than a copy of it |
| w3o | **A build's features reach the fight**: debt #88 — nothing attaches a `Feature` from a build file and `offers()` builds its list from `actions/` alone, so the `w3d` exemplars are reachable from a golden and from nowhere else; placed by the plan review after `w3d` (`docs/decisions.md` § The plan review after w3d) | 👥 | w2e, w2f, w3d | `builds/schema.py` and `builds/loader.py` (the features a build has, constructed with the imported tables, attached in a fixed order — DESIGN.md § Ordering), `engine/turn.py` (`offers()` adds the Commands its owner's features provide), `apl/apl.py` (an action id a build's features provide is known at load; one no attached feature provides is refused, `best_scored` exempt — DESIGN.md § Failing loudly — layered), a Barbarian build in `builds/` — a hot-path file, so priced on the spike and on `bench`'s runner | **Debt #88**: a build that has Rage enters it through its APL entry and its fights show the Rage's damage; an unknown feature id is refused at load with the closest name; every build file already in `builds/` fights with per-seed results identical to the milestone branch; `w3l`'s with-and-without measurement can attach and detach a feature through the build it runs |

> **M2 — API frozen.** W4 may not begin before this milestone.
>
> The freeze is **measured by w3j, not asserted by w3d**. Three hand-built
> exemplars prove the exemplars compile; they prove nothing about an author who
> has never seen the API. The canary is one small self-contained slice — the
> smallest in the project — written by an outsider against the frozen contract,
> and its job is to be wrong cheaply. Every friction it reports is a friction six
> parallel batches would otherwise have hit simultaneously, at six times the
> rework.
>
> Arcane Trickster is not in this slice, so the canary does not settle the
> spellcasting question; the M2 / W3 milestone review did, and the two subclasses
> that need a spell list are `w5g`'s.

## W4 — The martial grind 🚀

Fully parallel, and only now — the canary batch `w3j` has already run one slice
through the frozen API, and `w4i`, `w4k` and `w4j` settle what it left before any
batch starts, `w4l` what the Monk and the Soulknife need. Each batch touches
disjoint files; the only shared surface is the frozen API, and the Builder's files,
which the rows that edit them take in the order of their Depends. Every row is sized for
one review sitting (15–25 features); split further by subclass if you want more
agents, never merge rows to get fewer.

| ID | Task | Mode | Depends | Scope |
|---|---|---|---|---|
| w4i | **Conditions that keep their own ends, and the swaps**: debts #105 and #103 | 🔒 | w3j | `creatures/effects.py`, `conditions/`, `creatures/economy.py`, `actions/attack.py`, `actions/unarmed.py`; `features/classes/rogue/poison.py`'s `EXPECTATION`; the authoring skill where it describes `REFRESH`. **Debt #105**: a condition applied while it is already held neither shortens nor lengthens the first one: each application keeps its own deadline, repeat save and caster, the creature has the condition until the last of them ends, and what the condition does is applied once (`docs/questions.md` #8, answered). An effect that is not a condition keeps `REFRESH` as it is, and Grappled and Exhaustion keep their own rules. A test holds a 1-round Poisoned over a 1-minute one, both orders, and two repeat saves. **Debt #103**: `ActionEconomy.swaps` is a read-only property with named methods, and taking one that is not there raises. Hot-path files, so priced on the spike with `tests/bench/pair.py` |
| w4k | **A move granted in the middle of a turn**: debt #108 | 🔒 | w4i | `hooks/contexts.py` (a kind of `FollowUp`), `engine/follow_ups.py`, `engine/triggers.py`, `actions/move.py`, `engine/aftermath.py`, `engine/forced_movement.py`, `creatures/effects.py` (what a walk asks the encounter), `apl/` and `features/params.py` (a `with:` parameter written as a `move:` clause), `features/classes/rogue/withdraw.py` with its golden and its trial, `docs/feature-hook-map.md` § Gaps and the authoring skill. **Debt #108**: a follow-up walks a creature up to a number of feet at once, on anyone's turn, provoking nobody or nobody but those the text leaves out, and those feet are neither the turn's movement nor a Disengage for the rest of it. Where it walks to is the policy's choice, in the forms `move:` already has; Brutal Strike's "straight toward the target" is one a feature fixes. Withdraw drops its `NEEDS_HOOK` and both its `APPROXIMATED` entries. The ones that wait on it: Withdraw, Tactical Shift, Remarkable Athlete, Brutal Strike and Maneuvering Attack in W4, Relentless Avenger, Mantle of Inspiration and Inspiring Movement in W5. No hook is added and none changes its scope or its context's mutators; priced on the spike |
| w4j | **Which trials a run measures**: debt #106 | 👥 | w3l | `tests/statistical/`, `docs/workflow.md`, the authoring skill. **Debt #106**: what the suite spends on trials does not grow with the number of features. A trial draws from fixed seeds, so the same sources give the same result: a trial that passed is recorded, in a file for each class beside its trials, with a digest of the code it ran, comments and docstrings left out (the feature's modules and what they import from `features/`, `src/dndsim/` outside the content, the harness, the trial's own definition). One command measures and records the trials whose digest is not the recorded one; the suite fails such a trial without measuring it and names the command, and measures a sample of fixed size, chosen by the digest of the tree, so a wrong record is found. An engine change makes every trial stale, and its session measures them all. No workflow edit (`docs/decisions.md` § The M2 / W3 milestone review) |
| w4l | **What an attack is made with, and Speed halved**: what the Monk and the Soulknife need of the engine | 🔒 | w4k, w4d2 | `engine/attack.py`, `creatures/creature.py`, `actions/unarmed.py`, `actions/attack.py`, `actions/opportunity_attack.py`, `creatures/effects.py`, `content/fetch.py`, `content/weapons.py`, `builds/loader.py`, `creatures/character.py`, `engine/turn.py`, `features/base.py` (`MAKES`), three features that read what it changed (`docs/decisions.md` § w4l), `docs/feature-hook-map.md` § Gaps and the authoring skill. **Dexterity for Strength**: a creature says for which weapons, the Unarmed Strike among them, it may use its Dexterity modifier, and `attack_ability()` takes the better; the DC of its Grapple and Shove asks the same, an Opportunity Attack's included. **A weapon made for one attack**: an attack with a weapon neither held nor carried, which asks for a free hand, never lies on the ground and fills no hand after, in the Attack action, as a Bonus Action and as an Opportunity Attack, which no Command of a feature's own replaces today; a policy names it as it names any weapon. The Psychic Blade's traits are in `items.json`, which `content fetch` does not take, and in no file it does. **Debt #102**: an effect halves or doubles Speed, beside those that add to it. Every build in `builds/` keeps its per-seed results. **Priced** on both configurations of the spike (principle 10) (`docs/decisions.md` § The plan review after w4d) |
| w4a | Weapon masteries | 🚀 | w4i, w4j, w4k | Cleave, Graze, Nick, Push, Sap, Slow, Topple, Vex, in `features/mastery/`. **Debt #72**: check a build's Weapon Mastery count against the class's, in `creatures/character.py`, from what `content/classes.py` reads of it (`docs/decisions.md` § w2f). `creatures/stats.py` carries the weapons mastered, and `apl/apl.py` lets Nick's entry name its weapon (`docs/decisions.md` § w4a). A mastery is used only by a wielder who may use it, one a feature swapped or added included (`docs/decisions.md` § w3q). |
| w4b | Fighting styles + martial feats | 🚀 | w4i, w4j, w4k | Archery, Blind Fighting, Defense, Dueling, Great Weapon Fighting, Interception, Protection, Thrown Weapon Fighting, Two-Weapon Fighting, Unarmed Fighting; Charger, Crossbow Expert, Crusher, Dual Wielder, Grappler, Great Weapon Master, Piercer, Polearm Master, Savage Attacker, Sharpshooter, Slasher, Tavern Brawler, Weapon Master, in `features/feats/`; Weapon Master is the Builder's alone. **Debt #71**: apply each feat's own Ability Score Increase, imported by `content/feats.py` and applied in `creatures/character.py`, registering its choice where it offers one, in `builds/` (`docs/decisions.md` § w2f). Crossbow Expert's Loading needs `creatures/creature.py` and `actions/attack.py`. Weapon Master's one kind of weapon is a mastery beyond the class's count, and one for a class with no Weapon Mastery feature, both of which `CharacterBuilder.masteries()` refuses (`docs/decisions.md` § w4a). |
| w4b2 | **General combat feats** | 🚀 | w4i, w4j, w4k, w4h | the feats `docs/feature-hook-map.md` lists that are neither `w4b`'s nor `w5g`'s, the Epic Boons (level 19) left out: Alert, Athlete, Chef, Defensive Duelist, Durable, Healer, Heavily Armored, Heavy Armor Master, Inspiring Leader, Lightly Armored, Lucky, Mage Slayer, Medium Armor Master, Moderately Armored, Mounted Combatant, Musician, Poisoner, Resilient, Sentinel, Shield Master, Skulker, Speedy, Telekinetic, Telepathic, Tough. Origin feats need `w2f`'s `background` field, and Alert needs `on_initiative_roll`. Musician gives the Heroic Inspiration of `features/heroic_inspiration.py`. **The Builder's part**, in `creatures/character.py`, and for Skilled's three skills (debt #118) `builds/schema.py`: Tough's Hit Point maximum, Medium Armor Master's 3, and the pool of Hit Point Dice that Durable and Healer spend, which `w6a`'s rests spend and refill (`docs/decisions.md` § The plan review after w4d). **Debt #71**: Resilient's choice of an ability its taker lacks the saving throw proficiency for, and that proficiency, in `content/feats.py` and `creatures/character.py`; every feat's own increase is applied already (`docs/decisions.md` § w4b). |
| w4c | Barbarian 1–12 | 🚀 | w4i, w4j, w4k | core + Berserker, Wild Heart, World Tree, Zealot; Wild Heart registers its Rage of the Wilds options for the build schema to check (`docs/decisions.md` § The `w2f` spec correction). A build's subclass is matched to its features by its short name, in `content/classes.py` and `builds/loader.py` (`docs/decisions.md` § w4c). **Debt #91**: `features/classes/barbarian/raging.py` declares the clause on donning Heavy armor, and quotes the one on Concentration it declares or drops it. The mastery Battering Roots adds is `features/mastery/`'s to carry out, so its golden attaches `mastery.push` or `mastery.topple` (debt #114) |
| w4d | Fighter 1–12 | 🚀 | w4i, w4j, w4k | core + Champion, Psi Warrior; Eldritch Knight is `w5g`'s. **Battle Master is not in this row at all** — subclass features included, see `w4d2`. Tactical Master's Push, Sap and Slow are `features/mastery/`'s to carry out, so its golden attaches them (debt #114). A Champion's Additional Fighting Style is the Builder's: `content/classes.py`, `creatures/character.py`, `builds/schema.py` and `builds/loader.py` (`docs/decisions.md` § w4d) |
| w4d2 | **Battle Master** | 🚀 | w4i, w4j, w4k | Combat Superiority and Improved Combat Superiority **and** the 18 maneuvers `docs/feature-hook-map.md` lists: Commanding Presence, Tactical Assessment, Student of War and Know Your Enemy are among its excluded, and Relentless is a level 15 feature. The dataset's "Maneuver Options" names five more, from another book (Battle Shout, Demoralizing Shout, Heroic Leap, Mortal Strike, Warding Maneuver), which `subclass_features()` returns with the rest; they are not written (`docs/decisions.md` § The plan review after w4d). Split out of `w4d` because it is a sub-project, not a subclass: one resource, one rider shape, its own save DC — which also makes it an unusually clean batch on its own. Splitting the maneuvers from the features that grant and refresh them is how a subclass ends up owned by nobody. The maneuvers a Battle Master chooses join `builds/schema.py` and `creatures/character.py`, read by `content/classes.py` and `content/refs.py`, and checked in `builds/loader.py` against the XPHB's 20 (`docs/decisions.md` § The `w2f` spec correction) and by how many its level knows: 3, 5 from level 7, 7 from level 10 |
| w4e | Rogue 1–12 — *remainder after the canary* | 🚀 | w4i, w4j, w4k, w4l | Assassin, Soulknife, whose Psychic Blade is `w4l`'s to make and to import; Arcane Trickster is `w5g`'s (core + Thief already landed in `w3j`) |
| w4f | Monk 1–12 | 🚀 | w4i, w4j, w4k, w4l | core. Its four subclasses are `w4f2`. Dexterous Attacks and the halved Speed of Stunning Strike use what `w4l` built |
| w4f2 | **Monk subclasses** 1–12 | 🚀 | w4f | Mercy, Shadow, Elements, Open Hand; split off `w4f`, which maps to 34 features where a row is sized for 25 (`docs/decisions.md` § The M2 / W3 milestone review). **An area of effect**: Elemental Burst is the first feature with one, so the session writes `features/areas.py` before its author starts: the creatures in a Sphere, Cone or Line of `core/geometry.py`, each by its whole footprint, and one line on it in the authoring skill. A policy names the creature a Sphere is centred on, or that a Cone or Line points at; `w8l` searches for better. Shadow's Darkness spell is declared, debt #117 (`docs/decisions.md` § The plan review after w4e) |
| w4h | **Species traits** | 🚀 | w4i, w4j, w4k, w4d2, w4l, w4f2 | the 35 traits `docs/feature-hook-map.md` lists, in two packets — Relentless Endurance, Breath Weapon (on `w4f2`'s `features/areas.py`), Large Form, whose change of size is declared… — landing in `features/species/`, off `w2a`'s `races.json` import; a trait with a choice (Draconic Ancestry, Giant Ancestry, an Elf's or a Gnome's lineage, Fiendish Legacy) registers its options for the build schema to check (`docs/decisions.md` § The `w2f` spec correction). A Human's Resourceful gives the Heroic Inspiration of `features/heroic_inspiration.py`. **The Builder's part**, in `creatures/character.py`, `builds/schema.py` and `builds/loader.py`, off what `content/species.py` and `content/classes.py` import: Dwarven Toughness's Hit Point maximum, a Wood Elf's Speed, and the choices the map excludes and no build can make: a Human's Origin feat (Versatile) and skill (Skillful), and an Elf's skill (Keen Senses) (`docs/decisions.md` § The plan review after w4d); and two more of the same kind, the skill of a Battle Master's Student of War (§ w4d2) and the Insight and Medicine of a Warrior of Mercy's Implements of Mercy (§ w4f2). A trait's choice reaches the feature through `features/base.py`, which hands one its tables alone today. **Debt #116**: `builds/loader.py` refuses a feature of a species or a feat the character does not have. The spells a lineage or legacy gives are declared, debt #117 (`docs/decisions.md` § The plan review after w4e) |
| w4g | Slice integration, `NEEDS_HOOK` / `APPROXIMATED` triage, no-op sweep, **API freeze review** | 🔒 | w4a, w4b, w4b2, w4c, w4d, w4d2, w4e, w4f, w4f2, w4h, w4l | every disposition row is resolved: implemented, hook queued, or approximation accepted in writing. **Debt #111**: a policy can read whether it has attacks left this turn (`apl/schema.py`, `apl/namespace.py`), so a build can hit and withdraw. **Debt #112**: a creature brought into reach during a walk may answer it (`engine/triggers.py`), priced on the spike (`docs/decisions.md` § w4k). **Debt #114**: `dndsim validate` names each implemented feature a build has and leaves out of `features:` (`builds/loader.py`) |

Eldritch Knight, Arcane Trickster and the feats that only give or change a spell
wait for the spell engine, as `w5g`: neither stubbed here nor a reason to pull
`w5a` forward (`docs/decisions.md` § The M2 / W3 milestone review). M3 and M4 do
not wait for them.

## W5 — Spell engine + casters 🚀

| ID | Task | Mode | Depends | Scope |
|---|---|---|---|---|
| w5a | **Spell engine**: `Spell(Action)`, concentration + checks, slots/upcasting, AoE templates, save-for-half | 🔒 | w4g | the last high-blast-radius design decision. The multi-round `Duration` anchor it needs is `w3v`'s (debt #16, `docs/decisions.md` § w3e). **Debt #96**: the cast context carries what `docs/feature-hook-map.md`'s `SPELLINFO`, `ORIGIN`, `DISPEL` and `SPELL-LIST` rows need, in `hooks/contexts.py`, and the three cast-side hooks `w3w` defines (`on_spell_damage_roll`, `on_spell_damage_rolled` and `on_observed_cast`) are dispatched. A Command that casts is a `MAGIC` action, one that replaces an attack says how many, one feature waiving another's cost of a cast is settled here (`docs/decisions.md` § w3u), and a follow-up that casts a spell becomes a kind of request, in `hooks/contexts.py` and `engine/follow_ups.py` (§ w3t, § w3f). **The first spell that ends on a save arrives here**, so this is where debt #35 stops being theoretical: the timing enum is `w1g`'s and the roll is `w2c`'s, and a spell that re-implements either beside itself is the second ordering § Boundaries forbids. Also **debt #46**: "Your Concentration is broken" is one of Incapacitated's clauses and five conditions carry it, so the task that builds concentration — `spells/concentration.py` — is what owes them a break, and its check throws the roll `on_concentration_check` hands out and ends at `on_save_resolved`, like every other save (`docs/decisions.md` § w3r). **Spells become a build choice here**: the XPHB spell list is imported into `content/spells.py` and `builds/schema.py` takes the cantrips and spells a build knows or prepares, checked against it, and the `metamagic:` and `invocations:` keys, checked against the options `w5d` and `w5e` register, so that until each lands any choice in it fails as unknown and neither batch edits the schema; if the M2 / W3 milestone review pulls this row forward for Eldritch Knight and Arcane Trickster, the `spells:` key moves forward with it, its owner is still this row, and it may then edit `builds/schema.py` while `w4d2` does, on disjoint keys (`docs/decisions.md` § The `w2f` spec correction) **Debt #73**: a feat requiring the Spellcasting or Pact Magic feature becomes takeable by a class that casts, in `creatures/character.py` (`docs/decisions.md` § w2f). **Sight**: a spell whose target must be seen asks `can_see()` of it when it is cast, a spell that only deals damage included, since Invisible refuses only an effect (`docs/decisions.md` § w3p). **What the W3 records hand to this row**: a healing spell passes its `spell` and `slot_level` to `engine/healing.py`, `on_concentration_start` is dispatched, an emanation that moves over a creature brings it in (§ w3w), and a profile's `enemies.in(template)` becomes an expression `apl/` compiles (§ w3f). **Split this row by a spec correction before it is taken**, as `w3f` was (`docs/decisions.md` § The plan review after w3f) |
| w5b | Paladin + Ranger | 🚀 | w5a | half-casters, martial-adjacent — the cheapest validation of w5a |
| w5c | Cleric + Druid | 🚀 | w5b | Divine Order and Primal Order register their options for the build schema to check. Wild Shape ships without its Beast forms: the forms are stat blocks `w7b` imports, so until it lands a build cannot name a form; the gap waits on `w7b`'s content, not on a hook, is declared `APPROXIMATED` on the feature, and is debt #70 (`docs/decisions.md` § The `w2f` spec correction) |
| w5d | Bard + Sorcerer | 🚀 | w5b | + 10 metamagic, registered as the options `w5a`'s `metamagic:` key is checked against; this batch does not edit `builds/schema.py` (`docs/decisions.md` § The `w2f` spec correction) |
| w5e | Warlock + Wizard | 🚀 | w5b | + 28 invocations, registered as the options `w5a`'s `invocations:` key is checked against; this batch does not edit `builds/schema.py` (`docs/decisions.md` § The `w2f` spec correction) |
| w5f | Spell implementations, on demand | 🚀 | w5a | 212 combat spells, levels 0–6, pulled as the classes above need them |
| w5g | **The martials that cast**: Eldritch Knight and Arcane Trickster 1–12, and the feats that only give or change a spell | 🚀 | w5a | the two subclasses `w4d` and `w4e` leave; War Caster, Spell Sniper, Elemental Adept, Fey-Touched, Shadow-Touched, Magic Initiate, Ritual Caster, Blessed Warrior and Druidic Warrior, which `w4b` and `w4b2` leave. **Debt #117**: the combat spells an Elf's lineage, a Tiefling's legacy and the Warrior of Shadow give, in those features' own files. Their own Ability Score Increases are applied already (`docs/decisions.md` § w4b). The spells the two subclasses pick are `w5f`'s (`docs/decisions.md` § The M2 / W3 milestone review) |

## W6 — Adventuring day 👥

Depends on W4 only — reachable with martials and target dummies, before any
caster exists.

| ID | Task | Mode | Depends | Scope |
|---|---|---|---|---|
| w6a | Short/long rests, hit dice (`w4b2`'s pool), encounter chaining, recovering ammunition and thrown weapons after a fight (debt #80), the **stop condition** (TPK or `party.retreat_when`), attrition metrics | 👥 | w4g, w1j, w2h | `engine/adventuring_day.py` — the v1 headline output; `creatures/resources.py` for #32's Long Rest recharge; `cli.py`'s `day` command, moved here from `w2h` (`docs/decisions.md` § The `w2h` spec correction). A rest dispatches `on_short_rest` and `on_long_rest`, which nothing fires yet, and an Exhaustion level gained between fights that reaches 6 kills, where a creature in no encounter raises today (`docs/decisions.md` § w3t) |
| w6b | `compare` harness, `--sweep`, adaptive stopping on CI width | 👥 | w6a, w2h | `sim/compare.py`, `sweep.py` — what makes it a sim rather than a calculator; `cli.py`'s `compare` command, moved here from `w2h` (`docs/decisions.md` § The `w2h` spec correction) |

> **M4 — Attrition v1.** `dndsim day` reports how far a party gets before
> resources run dry, with confidence intervals. This is the project's stated
> goal; W5 and W7 are content expansion beyond it.
>
> Note the dependency on `w1j`. The headline number is decided as much by the
> dying rules and the retreat threshold as by any damage calculation — see
> DESIGN.md § Context for the settled stop condition. `retreat_when` is a party
> YAML knob precisely so that `--sweep` over it is an experiment rather than an
> assumption buried in the engine.
>
> Note also what M4 does *not* yet say. `w6a`'s number is attrition **under the
> APL somebody wrote**, so `compare` at M4 is still partly a comparison of two
> authors. `w6b`'s `--sweep` axes are reused directly as W8's scenario
> distribution, and `w6a`'s attrition metric is W8's default objective — W6 is
> the objective function W8 optimises, which is why W8 depends on it and not the
> other way round.

## W7 — Monsters 👥

| ID | Task | Mode | Depends | Scope |
|---|---|---|---|---|
| w7a | Statblock parser (Visitor) over the closed tag vocabulary + `.claude/skills/statblock-import/` | 👥 | w4g | `{@atkr}`, `{@hit}`, `{@h}`, `{@damage}`, `{@actSave}`, `{@dc}`, `{@recharge}` |
| w7b | Bestiary import, Multiattack handling, unparsed-content report | 🚀 | w7a, w5c | 503 XMM stat blocks; unparseable content is flagged, never approximated. The Beast forms a Druid knows for Wild Shape join `builds/schema.py`, checked against the imported Beasts, and this row finishes `w5c`'s Wild Shape in `features/`: the Druid takes the chosen form's imported stat block (`docs/decisions.md` § The `w2f` spec correction) |

## W8 — Policy derivation 🔒

**Last in sequence, first in importance.** Everything before this wave produces a
simulator that answers "how does this build do *when played this way*". This wave
removes the second clause, and it is the difference between a calculator with
opinions and a sim. Full rationale in DESIGN.md § APL derivation; the tension —
that the most important wave is necessarily the last one — is real and is
addressed by cutting its three seams in `w2e`/`w2g` — and the fourth, authoring
surface, in W3 — rather than by starting it early. There is nothing to search
over until features exist.

Mostly 🔒 Solo: the wave is one tightly coupled statistical argument, and a
mistake anywhere in it produces confident wrong answers rather than a failure.
The 👥 rows are the ones with a checkable contract at their boundary.

The policy is **two layers** (DESIGN.md § The scorer): a global fitted scorer
that every build shares, under a per-build searched overlay carrying only that
build's departures from it. `w8a`–`w8b2` build the scorer, `w8c`–`w8e` the search
substrate, `w8f` fits the coefficients, and everything after searches the
overlay. The ordering matters — the overlay search takes its warm start from the
fit, which is the largest single cut to the derivation budget in the design.

`w8a2` is the row whose *backwards* dependency into W3 is load-bearing (`w8b2`
also depends on `w3c`, but for generated docs rather than for a vocabulary that
must exist before the grind). It cannot be built without `w3f`'s closed
perturbation vocabulary, and that vocabulary cannot be added after the grind
without rewriting every buff feature — which is why the seam is called out in
principle 8 rather than left to be discovered here.

`search/` may import `api.py` and `apl/` and nothing lower. `dndsim check` grows
one import rule for it, owned by `w8c` (DESIGN.md § Module layout).

| ID | Task | Mode | Depends | Produces | Done when |
|---|---|---|---|---|---|
| w8a | **Expected-damage estimator** — closed-form over attack rolls (`p_hit` from attack bonus vs AC, advantage as `1−(1−p)²`) and saves (`p_fail` from spell save DC vs save bonus), summed over targets, defences applied in the resolver's order. **Two quantities**: `Ê_raw = E[X]`, the damage dealt, and `Ê_eff = E[min(X, pool)]`, the **pool** removed, where `pool` is `ward_hp` plus temp HP plus remaining HP in the order `engine/damage.py` spends them — wards absorb what they can, then temporary hit points, and hit points take the rest. `Ê_eff` is pool removed and not hit points removed on purpose: a 12-damage hit on a target with 5 temp HP and 10 HP removes 12 of the pool, 5 of it from temp HP, and it is the 12 the scorer wants. The score's damage term uses `Ê_eff`; `Ê_raw` is what the resolver's damage roll produces | 🔒 | w1e, w1f, w1g, w2b | `engine/estimate.py` | **the property test binds both to the resolver** over one pass of 10⁵ real resolutions: `Ê_raw` against the empirical mean of damage dealt, `Ê_eff` against the empirical mean of pool removed — wards and temp HP depleted **plus** hit points lost, never hit points alone, which would fail by construction on any target carrying temp HP — each to within Monte Carlo error, for a matrix covering crit, advantage, disadvantage, resistance, immunity, save-for-half, **a target whose pool is smaller than the roll and a target carrying temp HP**, and two cases `w1f` created that a matrix written from the closed form would not think to include (`docs/decisions.md` § w1f). **A lowered crit threshold against an AC that a 19 does not meet**: `resolve_attack()` asks the two questions separately — a natural 20 or a total at or over AC decides whether it hit, and the threshold decides only whether a hit was critical — so `P(crit)` is `P(natural ≥ threshold **and** hit)` and never `(21 − threshold)/20`. The two coincide at a threshold of 20, which is every case until a Champion is scored in W4, so a matrix testing "crit" alone passes and the divergence is absorbed into a coefficient exactly as this test exists to prevent. **A weapon that deals damage on a miss**: Graze's damage is rolled and resolved down the miss branch, so `Ê_raw = E[X]` carries a miss term, and an estimator summing only the hit branch under-reads every mastery weapon in W4. Splitting the quantity strengthens the binding rather than weakening it — capping a single estimate in place would have made the estimator disagree with the damage roll *by construction*, which is the divergence this test exists to catch. Without it the fit absorbs any divergence into a coefficient and hides it. `Ê_eff` costs nothing extra: it is `Σ_{k=1..h} S(k)`, the running sum of the survival function — **this task owns `S` and its prefix sums**, per weapon and spell, and `w8a3`'s `p_kill` is then the same table read at its last index rather than a second precompute, so both are one lookup |
| w8a2 | **Buff and debuff evaluation** — `ΔÊ_ours` and `ΔÊ_theirs` by *perturbing the estimator and differencing* (never by dispatching the feature, never by a declared scalar), split **offensive/defensive by what changes, not by whom it targets**; reading `w3f`'s closed `Perturbation` vocabulary off the feature; plus `p_land` from the save DC, the geometric `E[rounds]` for repeat-save effects — **`1/(1−p_fail)` for a save at the end of the target's turn, `p_fail/(1−p_fail)` for one at the start**, since an end-of-turn save means the turn was already spent affected and the two differ by a whole round, and the horizon `H = clamp(min(duration_or_E[rounds], Σ enemy pool / Ê_party_dpr), 0, h_max)` narrowed to `H_target = min(H, pool_target / Ê_dpr_at_it)` for an effect that persists through damage — **pool on both, matching what `Ê_eff` caps against**, never hit points alone, or a horizon counting only hit points under-reads the fight by every temporary hit point on the far side — **both `p_land` and `H` indexed by the creature the perturbation is *applied to*, never by the creature whose `Ê_dpr` is re-estimated, and both inside the outer sum** — two sums, the outer over the creatures the action perturbs and the inner over the creatures whose output moves, because an area control spell rolls a separate save against a separate creature with its own remaining life, and because only a **cross-side** effect separates the indices — they coincide for anything perturbing the same creature whose output moves, an ally-targeted buff and a same-side debuff like Slow alike, which is exactly why the one-sum form looks right until Faerie Fire. Cross-side effects are the whole point: **Faerie Fire scores offensively and pays the *enemy's* Dex save** (indexed by the ally it would never be discounted at all, overstating it by `1/p_fail`), **Shield of Faith scores defensively at `p_land = 1` on the *ally's* horizon**, and **both halves of a stun take the same `p_land(e)` and `H_e`** — which is what "scores in both terms with no special case" means arithmetically | 🔒 | w8a, w1j, w3f | `engine/estimate.py` (buff + debuff path); `tests/statistical/`, whose own prediction of a profile this replaces (debt #104); `features/perturbation.py` and the profiles of the next attack roll alone (debt #113) and of a feature with options (debt #115) | **the estimator runs over enemies as well as allies** — `Ê_dpr(e)` from the enemy's own attack bonuses against our ACs, which the full `Creature` interface already allows and the offensive-only version would not have needed. Re-applying an active effect scores **exactly zero** with no condition written anywhere, and a second source of advantage against an already-advantaged target scores ~0 without anyone encoding that advantage does not stack; Bless on a three-attack build scores ~3× its value on a one-attack build, and Faerie Fire on one enemy scores ~4× for a party of four, both from the same code; **a stun scores in both terms with no special case**; `H → 0` as the last enemy drops and `H_target → 0` as one enemy does, so **no build buffs on the killing round or stuns the enemy on 3 hp** — the two most recognisable marks of a bad policy, and the reason this task exists. **An effect that `ends_on_damage` is priced on the action that breaks it**: attacking a hypnotised creature restores its output, so `ΔÊ_theirs` for that *attack* is negative by exactly the control destroyed and the scorer targets elsewhere — one step, no plan, and it reaches AoE placement for free, since an origin covering hypnotised enemies pays for each one it wakes. Such an effect does **not** also take the per-target pool horizon; applying both double-counts. Positioning control (Push, Thorn Whip, Repelling Blast) declares nothing and falls back to the intercept. **This task also owns `Ê_ally_hp`**, the score's *pool put back now* term (DESIGN.md § The estimator is computed), whose file exists in `w8b` with nothing to read otherwise. It is **pool restored and only that**, in the three ways pool goes up, each with its own cap and none of them another's: healing, capped at `missing` (maximum minus current hit points); granted temporary hit points, capped at what they *replace* rather than at `missing`, since they do not stack and an undamaged ally can still gain them; and a raised hit point maximum, capped by neither, since Aid moves the ceiling and the floor together so `missing` is unchanged and the pool added is the increase itself. Each case exists because the other two score it zero — capping a temp-HP grant at `missing` scores Heroism and Armor of Agathys at nothing on a healthy party, and Aid is invisible to both of the others. Mitigation a perturbation can express (Dodge, Uncanny Dodge, Shield, a granted resistance, Protection) stays in `ΔÊ_theirs`, where § The horizon already multiplies it by `H`; pricing it in both terms scores it twice, which is the `ends_on_damage` error in defensive dress, and the acceptance test asserts a Dodge moves exactly one of the two terms. The cap is asserted too: a heal worth more than the ally is missing scores what it restores, never what it rolls — revision 5's lesson on the defensive side. **The application of a perturbation is one small function per vocabulary key**, registered by key and folding it into the estimator's inputs — never a branch conditional every other key also passes through (DESIGN.md § Two more seams): adding `crit_range` is adding a file, and the acceptance test adds a throwaway key and touches nothing else. This row is 🔒 Solo, so the shape is decided once, here |
| w8a3 | **Party-aware estimation** — `p_kill(a,e) = P(damage ≥ pool_remaining(e))` — **pool, matching `Ê_eff` and both horizons**, since the resolver spends temp HP first and `P(X ≥ hp_remaining)` overstates lethality on every target carrying any — off a precomputed survival function, read at exactly the index its own prefix sum stops at, riding the same `w_def` term so a killing blow is priced as the debuff that removes all of an enemy's remaining output; the ally-side re-estimate extended to **target availability**, so `ΔÊ_ours` for a control spell goes negative by the damage it strands; horizons counted in the buffed creature's **remaining turns** off `engine/turn.py`'s roster, not in rounds | 🔒 | w8a2, w2c | `engine/estimate.py` (party path) | **focus fire emerges with no protocol** — the second attacker of a round finishes a softened target because `p_kill` says so, and the first ranks by `Ê_dpr(e)` so the round's ordering is threat per effective hit point; **overkill is priced** — against a 5-hp enemy a 40-damage nova has `Ê_eff ≈ 5` and earns barely more damage credit than a dagger for the same kill credit, so the nova prefers a fresh target and the dagger finishes the wounded one. It is a weighing, not a prohibition: the nova still takes the dying enemy when the damage it forgoes is worth less than the output that kill denies, which is why `w8a`'s `Ê_eff` and not a hardcoded rule is what makes this true; **the same control spell scores well beside a sniper and badly beside four engaged bruisers**, from the availability term alone, with no composition feature anywhere in the coefficient vector; Bless before the martials act beats Bless after by one whole application on a three-round fight. **No shared blackboard** — a party-level focus target was considered and rejected as a second policy mechanism with no ablation rows |
| w8b | **Score term registry** — `ScoreTerm` as a closed, CI-diffed registry shaped like the hook registry (attribute-locked pooled `ScoreContext`, uniform handler, **no phase bands — terms are summed and addition commutes**); the `w[a]`/`w_off[a]`/`w_def[a]`/`b[a]`/`w_ally`/`c[r]` families as loadable data; `best_scored` wired as an APL action id | 🔒 | w8a, w8a2, w8a3, w2e | `apl/score/` (`registry.py`, `context.py`, `horizon.py`, `terms/`) | adding a term is **one file plus one coefficient plus one ablation row**, never an edit to a formula every other term depends on — the acceptance test adds a throwaway term and touches nothing else. The gauge is enforced, not assumed — **and it is two pins, not three**: `score(null) = 0` fixes the offset and `w[attack] = 1` the scale, and a fit that moves either fails, because those two exhaust the affine freedom a ranking is invariant under. `b[attack] = 0` is a *declared assumption* — that a plain attack carries no value the damage term has not counted — never a pin: the model stays identifiable with it floating, so the ablation machinery can be asked whether the freedom earns its coefficient, and relaxing it moves the score-model version like any other term change. Conflating the three is how a modelling claim ends up enforced as bookkeeping. `Horizon` is a **Strategy** with the closed form as its default, because `H` was the most-revised quantity in the design and § The known weakness already names its successor. The `ScoreContext` memoises shared sub-results — one survival-function lookup feeds the damage term, the lethality term and AoE placement, and computing it three times is how the budget is lost. A build with no `apl:` plays `[{action: best_scored}]` and is competent rather than falling through, and `sim/scenario.py`'s refusal of it is deleted (debt #99) |
| w8b2 | **Score-model versioning** — an eighth provenance field hashing the registered term ids and their coefficient families; `docs/score.md` generated from the registry | 👥 | w8b, w3c | `apl/score/coefficients.py`, `tools/gen_docs.py` | a coefficient set whose score-model version does not match the running registry is **refused at load**, never used with the missing term treated as zero — a stale fit is not a slightly worse fit, because the remaining coefficients absorbed the variance of the term that has since changed; `compare` refuses two derivations from different score-model versions on the same terms it already refuses two scenario sets; CI fails if `docs/score.md` is stale |
| w8c | **Candidate generator** — resolved build + `NamespaceSchema` → the candidate entry pool. Actions from the build's offered ids, riders and reactions; conditions from the schema's boolean / enum / numeric paths (numeric paths gain a declared candidate grid, the schema's only new field); targets and `move:` forms from the selector grammar's cross product; `best_scored` always present with a searched priority | 👥 | w8b, w2f, w4g | `search/candidates.py`, one `NamespaceSchema` field, one `dndsim check` import rule | **adding a class, subclass, feat or spell requires zero lines of change in this file** — the acceptance test parameterises over three unrelated builds and asserts every generated entry loads through the real APL compiler. A pool that needed a per-class table fails review outright: it would launder the author's priors through a search and is the exact failure the wave exists to prevent **This row also adds the `search/` import rule to `dndsim check`** — `search/` may import `api.py` and `apl/` and nothing lower, and nothing in `sim/`, `engine/`, `hooks/` or `features/` may import it (DESIGN.md § Module layout). It lands here because this is the first task to create `search/`, and the rule is what keeps "policy search is a client, not a second engine" true rather than merely intended |
| w8d | **Random-key encoding**, decoder and canonical policy hash — entry `i` is `(enabled, priority ∈ [0,1), θ…)`; decode = filter, sort by priority, emit | 👥 | w8c | `search/encoding.py` | every vector in the box decodes to a legal APL with no repair operator; `decode` is canonical, so two vectors decoding to the same policy produce the same hash, and the hash is stable across processes |
| w8e | **Paired evaluator** — CRN seed sets, disjoint derivation/holdout split, per-seed objective vectors, memoisation on the policy hash, pluggable `objective:` (`attrition` / `dpr` / `survival` / `time_to_kill`) and the scenario **distribution — which carries a party axis alongside enemy AC, count and movement profile**, because a build derived beside an AoE caster is a different policy from the same build derived solo | 🔒 | w2g, w6a, w6b, w8d | `search/evaluate.py`, `objectives.py` | same policy + same seed set ⇒ **identical vector at any `--jobs`**; the paired-difference CI on a known near-identical policy pair is demonstrably narrower than the unpaired one on the same samples; the holdout seeds provably never touch the search |
| w8f | **Global coefficient fit** — `builds/corpus.yaml`, tier 1 pooled black-box fit over the ~15 commonest action ids, tier 2 decision-level regression **only if tier 1 stalls on parameter count**, every iterate accepted or rejected against held-out builds | 🔒 | w8e, w2h | `search/fit.py`, `builds/corpus.yaml`, `dndsim fit` | the corpus spans class family × level (1 / 5 / 11 minimum) × role **and party composition**, and is hashed into derivation provenance — coefficients fitted only against solo builds and dummies are composition-blind in exactly the terms that matter most, `w_def` and `w_ally`, because nothing in the fitting set ever had an ally worth protecting or a target worth leaving alone; coefficients are reported **in attacks-worth units** with per-build residuals on **builds outside the corpus** — fitting and scoring on the same builds makes "priors help" unfalsifiable. **`w_off[a]` and `w_def[a]` carry wider priors than `w[a]`** and are shrunk toward the global mean far less aggressively, because the horizon is an estimate of an estimate, `p_land` compounds it, and the perturbation vocabulary approximates a rules text — that extra freedom is paid for with its own ablation rows, and the held-out builds are what stop it being spent on noise. A tier-2 iterate that does not improve the holdout is rejected, never compounded |
| w8g | **Derivation spike** — the whole loop with **random search only**, on one real level-5 martial, measuring core-hours per character, the train/holdout optimism gap, **and the scorer's turn overhead**. A stop-and-revise gate in the shape of `w0i` | 🔒 | w8f | `tools/derive_spike.py`, `docs/decisions.md` § w8g | a number exists for cost per character, for the optimism gap at three budgets, and for scorer overhead against a scorer-less turn. **Scorer overhead over 30% is revised here**, before a sampler is built on top of it; if the optimism gap does not close with more seeds the sampling design is revised here too. Random search's holdout score becomes the baseline `w8h` must beat |
| w8h | **Search driver** — optuna study, TPE + successive-halving racing, `BruteForceSampler` rung when the decoded space is small, staged structure-then-thresholds, cheap proxy objective in the early rungs promoted on a rank-correlation check | 🔒 | w8g | `search/driver.py` | deterministic given seed + config, resumable; **beats `w8g`'s random-search baseline on the holdout at equal sample budget, or random search stays and the sampler is cut**. **And the scorer earns its place or is cut**: `best_scored` must carry non-zero marginal value on the holdout for a majority of corpus builds, or the two layers collapse back to one |
| w8i | **Parsimony + ablation** — one-standard-error selection, per-entry marginal value with a CI, drop-inside-noise, the ablation report, **and the same machinery pointed at score terms** | 🔒 | w8h, w8b2 | `search/ablate.py` | every entry in the emitted APL has a marginal-value CI excluding zero or an explicit retained-because annotation; the report names **how many entries this build needs beyond `best_scored`**, which is the number the two-layer design exists to produce. **A score term that cannot show marginal value on held-out builds is cut — not deprecated, not left in with a small coefficient** — because a registry makes terms cheap to add and cheap-to-add is exactly how a value model accumulates plausible corrections nobody can show help; it is readable in one sitting, because an unreadable report is not evidence |
| w8j | **Party coordinate ascent** — cyclic best response **swept in initiative order**, capped sweeps, **multiple restarts with different member orders**, reported trajectory | 🔒 | w8h, w8a3 | `search/party.py` | sweeps are capped and the cap is reported; the result names which member's policy changed last and is labelled a **mutual best response, never an optimum**; a cycle is detected and reported rather than run to the cap in silence. Sweeping in initiative order means each member optimises against the party state it will actually observe on its turn. **A composition whose derived policies depend on the restart order has more than one mutual best response — reported as a result about the party, not smoothed away.** Its known limit is stated rather than mitigated: it cannot find a convention needing two members to move at once, and `w8a3` is what keeps that set small |
| w8k | **`dndsim derive`** + the derived-APL artefact (provenance header over an ordinary `apl:` block), Δ-vs-baseline, and the exploit-triage plausibility band | 🔒 | w8h, w8i, w2h | `cli.py`, `search/emit.py` | a derived APL round-trips through the ordinary build loader unchanged and is indistinguishable from an authored one — **there is no second policy format**; the **eight** provenance fields (seed, build hash, engine version, content version, derivation-config hash, scenario-set hash, coefficient-set hash, **score-model version**) reproduce the APL byte for byte; a derivation whose holdout objective leaves the declared band exits non-zero listing the offending entries |
| w8l | **AoE placement search** — coverage-maximising origins from enemy positions and pairwise radius-circle intersections (**O(n²) candidates, never grid enumeration**), scored by the same `Ê_eff` **summed per target**, allies inside the template subtracted at the fitted `w_ally` | 👥 | w8a, w5a | `engine/estimate.py` (templates) | placement is part of the **estimator**, not the policy — it answers "the best this spell can do from here" and the scorer still decides whether that is worth the slot; the friendly-fire weight is the fitted `w_ally`, never a hardcoded 1.0. **Off the critical path to M5**, which is reached on martials |

> **M5 — Attrition under a derived policy.** `dndsim derive` produces, for a
> build the simulator has never been tuned against **and that is not in the
> scorer's corpus**, a readable APL that beats its hand-written baseline on
> held-out seeds by a margin whose confidence interval excludes zero — and an
> ablation table in which every surviving line has a measured reason to exist.
>
> M4 remains the project's stated goal. M5 is what makes M4's number a property
> of the build rather than of whoever wrote its APL, and it is the only milestone
> whose failure mode is a confident wrong answer rather than a red test. Read
> DESIGN.md § Biggest risks #4 before starting `w8c`; the mitigations listed there
> are the wave's actual specification, and every one of them is a row above.

---

## Task packet template

What a delegated agent receives. Anything missing here is a coordination cost
paid at review time instead.

```markdown
## Task <id>: <title>
**Wave:** W<n>   **Mode:** 🚀 Batch   **Blocked by:** <ids, all merged>

### Read first
- .claude/skills/feature-authoring/SKILL.md
- docs/hooks.md and docs/apl.md (generated — the authoritative surface)
- Exemplars: features/classes/barbarian/rage.py, .../rogue/sneak_attack.py
- Seed feature from THIS batch, already implemented: <path>

NOT DESIGN.md. It is a document for the architect; prose-heavy architecture in a
batch context window produces features consistent with the vibe and wrong about
the rule.

### Scope
Implement exactly: <explicit list of 15-25 feature ids>
Source data: data/5etools/class/class-<x>.json, entries with source == "XPHB"
Hook assignment: see docs/feature-hook-map.md rows <n–m>
Files you may write: <explicit allowlist, paths from the root, `dir/` for all
of a directory> — `dndsim check` rejects anything else

### Out of scope
Anything under hooks/, engine/, core/, or outside the allowlist above.
Multiclassing and magic items are out of v1 scope entirely.

### When a feature does not fit
Two markers, both of which are successes:
- NEEDS_HOOK = ("on_X: <description>",)   cannot be expressed at all
- APPROXIMATED = ("<what is lost, why>",) expressible only approximately
  (tuples, one entry per clause — docs/decisions.md § w3d)

In a batch of 20, expect 2-5 of these. **A batch reporting zero will be
spot-audited**, because the failure mode this project is most exposed to is a
feature that is expressible-but-lossy landing silently as "implemented".

### Definition of done
- [ ] every feature registered with a `SOURCE_REF` carrying the QUOTED rules
      sentence, not just a page citation
- [ ] scaling numbers read via `table_value()`, never hardcoded
- [ ] one golden test per feature that is not `NEEDS_HOOK` alone, with the expected number written out as
      arithmetic in a comment, derived from the rules text and not from your
      implementation. You write it; the reviewer pass re-derives the number from
      your quoted `SOURCE_REF` alone, so a figure back-read from your own code is
      caught there
- [ ] an `EXPECTATION` declared per feature: by measure, a literal or a closed-form
      expression of declared inputs (AC, ability modifier, proficiency bonus,
      level) — importing `dndsim` inside one is a linter error — or, for a feature no
      measure shows, the reason as text
- [ ] a `Trial` in `tests/statistical/trials_<class>.py` for each feature with a number
      or a profile, and its record in `recorded_<class>.json`, written by
      `pytest tests/statistical/test_trials.py --record`
- [ ] every feature file under 60 lines of code (`dndsim check` counts them: imports, docstrings, comments, the quoted `SOURCE_REF` text and the `EXPECTATION` excluded — `docs/decisions.md` § w3d, § The M2 / W3 milestone review)
- [ ] `dndsim check --packet <this packet> --base <the milestone branch>` clean,
      the no-op detector's findings included
- [ ] `pytest` green

### Report back
- [ ] **Disposition table**: one row per feature id —
      implemented | needs_hook | approximated — with the reason for the last two
- [ ] `dndsim bench` delta
- [ ] no-op report output
```

The disposition table is the artefact that actually gets reviewed. Everything
else in the checklist is enforced by CI, but for the file allowlist, which
`dndsim check` holds; the table is where a human decides whether the batch is
honest.

## Standing rules for every agent

1. **Never touch `hooks/`, `engine/` or `core/`** in a content batch, or any file
   outside your packet's allowlist. `dndsim check` enforces it. A needed change there goes
   back to the architect.
2. **Both escape valves are successes.** `NEEDS_HOOK` when a feature cannot be
   expressed; `APPROXIMATED` when it can be expressed only lossily.
   Blocked-and-visible beats improvised-and-wrong, and lossy-and-declared beats
   lossy-and-silent. A batch that flags six features is more useful than one that
   silently approximates them — and a batch that flags none is the one that gets
   audited.
3. **Never hardcode a scaling number.** It comes from `table_value()`.
4. **Never skip a golden test, and write the arithmetic out.** The collection
   test fails the build anyway; the comment is what makes the number reviewable
   without re-deriving it. You write the golden and a separate read-only agent
   re-derives its number from your quoted `SOURCE_REF` (`w3k`) — which only works
   if the arithmetic is there to disagree with.
5. **`SOURCE_REF` quotes the rules sentence.** A page citation alone is a linter
   error. It is what lets a reviewer check the feature without opening the book.
6. **`dice` doubles on crits, `flat` does not.** `Reset.TURN` is any turn
   boundary; `Reset.OWN_TURN` is yours. These two are the likeliest subtle bugs in
   the entire project.
7. **No `try`/`except`, no `hasattr`/`getattr`, no `isinstance` chain on a domain
   object, no file over 60 lines of code.** Defensive blocks swallow the fail-loud design,
   attribute probing and type-switching route around the typed contract, and a
   feature needing more than 60 lines is a design smell that goes back to the
   architect rather than getting written. (`isinstance` in a mypy narrowing
   position is fine; branching on what kind of creature or effect something is
   is not.)
8. **Never add a dependency, and never write test harness code.** Test cases
   against the existing fixture only — otherwise there are six competing
   `conftest.py` helpers by the end of W4.
9. **Declare an `EXPECTATION`, and never compute it from the engine.** A literal
   or a closed-form expression of AC, ability modifier, proficiency bonus and
   level. An expectation that calls `dndsim` agrees with the implementation by
   construction and tests nothing — it is the one check in the project an author
   cannot fake, and that property only survives if the linter defends it.
