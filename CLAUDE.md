# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with
code in this repository.

## Project state

A Monte Carlo D&D 5e (2024 / XPHB) combat simulator — "SimC for D&D". The repo
holds the design (`DESIGN.md`), the dependency-ordered build plan
(`ROADMAP.md`), the uv/pre-commit toolchain, CI, and the domain core W0 and W1
built: `rules/` (the vocabulary), `core/` (randomness, dice, the clock, the
grid, the event log, the error hierarchy), `hooks/` (the closed registry of 60
extension points, their contexts, and the dispatcher), `creatures/`
(`Creature`, `StatBlock`, `Armour`, the action economy, resources, effects,
the target dummy and the `Character` Builder), `conditions/` (the 15
conditions) and `engine/` (damage, attack, saving throws, dying and healing,
the encounter and its turn loop, and the opportunity attack). W2 added
`actions/` (every Command a turn is made of), `content/` (the 5etools import),
`apl/` (the compiled policy), `builds/` (the build schema and loader), `sim/`
and `reporting/` (the Monte Carlo runner and `SimResult`), `api.py`, and
`cli.py` over it. W3 froze the registry and added `features/` (the base every
feature is written on, and the first Barbarian and Rogue ones), `dndsim check` and
the statistical harness. The table below says which record argues each.

**W0–W3 and M2 are complete; work is at W4**, the martial grind. The M0 performance budget is **≥22k
attack resolutions/sec/core** on `w0i`'s hostile configuration, which since
`w2c2` is the spike's `--no-provoking`; its default adds the enemies'
opportunity attacks and a skirmisher the hero chases, at about 0.56 of that
rate. It is met as a ratio: `w3x` left the spike at about 0.98 of its reference
commit, where the floor is 0.94 (§ w3x). The budget was 50k until the
W0 spike (§ w0i), then 30k until the human accepted the rate `w2i` re-measured
(`docs/questions.md` #10; § The W2 mid-wave review). Only ratios travel between
containers: read § w2i and § w2c2 before pricing anything against it. The
spike is not the runner: the runner resolves about a fifth of the spike's
rate, and `dndsim bench` reports it beside the spike's (§ w3n); whether it
gets a floor of its own is `docs/questions.md` #41.

**`ROADMAP.md` § The W0 debt register** lists every first cut and deferred
obligation still open, with the task that retires each. Check it for the file
you are about to touch: `w1j` was held at the round cap on a defect an open row
in its own file already described (`docs/decisions.md` § The M0 / W1 milestone
review).

Rulings every later task builds on, each argued in its decision record and not
here:

- AC is derived from an `Armour` value object; a creature owns its
  `ActionEconomy`; derived stats are settled at construction (§ w1a).
- The damage order is the 2024 text's, and an untyped adjustment is spent across
  a mixed-type hit in proportion (§ w1e).
- A Critical Hit below 20 still has to hit; a veto is honoured at the
  declaration and raises after it; damage on a miss does not fire
  `on_damage_roll`; `Weapon` has nine members (§ w1f, § w2f2, § w3q).
- A queued effect lands only on the event's own participants, and an
  `EffectStore` keeps the clock it was last told (§ w1c).
- A transaction announces only on the commit; an overdrawn pool raises
  `EconomyError` (§ w1b).
- A size is a footprint anchored at its low corner, and a reach is measured
  between footprints (§ w1d).
- `resolve_damage()` takes the reason a caller halves, not a halved number; a
  natural 20 or 1 decides nothing on a save (§ w1g).
- A condition is an `Effect`; a clause that cannot be written is declared
  (`NEEDS_HOOK`, `APPROXIMATED`), never approximated into silence (§ w1h).
- Who rolls death saves is a constructor fact, and `is_alive` is not hit
  points (§ w1j).

`DESIGN.md` § APL derivation and § The scorer are the largest change to the
project's goal since the founding document: the APL is **derived by search per
build, not authored**, over a global fitted value model shared by every build.
That adds wave W8 and milestone M5, three signatures to W2, and one authoring
declaration to W3 (the `Perturbation` profile on a buff or debuff) that must
exist before the W4 grind.

Both documents are load-bearing: `DESIGN.md` fixes the architecture and the
vocabulary, `ROADMAP.md` fixes what may be built when and by whom. Read the
relevant sections before writing code in an area — they are the contract, not
background reading.

## Commands

The toolchain is **uv**, not pip.

```sh
uv sync                              # create .venv with the dev toolchain
uv run pre-commit install            # install the git pre-commit hook
uv run pytest                        # tests (wall-clock benchmarks deselected)
uv run pytest -m bench               # the M0 budget, asked deliberately
uv run pytest tests/path/test_x.py::test_name   # single test
uv run python -m dndsim.tools.spike --startup   # the spike, with worker cost
uv run python tests/bench/pair.py <worktree>    # price a change against it
uv run python -m dndsim.tools.gen_docs          # regenerate docs/hooks.md, docs/apl.md
uv run pre-commit run --all-files    # every hook over the whole repo
uv run --frozen ruff check --fix     # lint (same invocation the hook uses)
uv run --frozen ruff format
uv run --frozen mypy .               # strict mode, warn_unreachable
```

Hooks call ruff/mypy through `uv run --frozen`, so hook, CI and local runs use
exactly the lockfile-pinned versions. `uv lock --check` is a hook — a
`pyproject.toml` dependency edit needs `uv lock` in the same commit.

The `dndsim` CLI (`uv run dndsim --help`) has `sim`, `inspect`, `validate`,
`trace`, `bench`, `content fetch` (`w2h`) and `check` (`w3b`); `day` is
`w6a`'s, `compare` `w6b`'s, `fit` `w8f`'s and `derive` `w8k`'s.

## Architecture: the load-bearing decisions

Full rationale in `DESIGN.md`; what follows is what you cannot infer from any
single file.

**Everything hangs off the hook pipeline.** ~650 content implementations (~400
class/subclass/feat features + 35 species traits + 212 combat spells) plug into
a closed registry of 60 hooks. Features never drive the engine; the engine
dispatches to them. `Effect`, `Condition`, `Feature` and magic items are all
`HookSource` subclasses with one identical API shape, so learning one teaches
all four.

**The registry is frozen and CI-guarded.** Content work must never touch
`hooks/`, `engine/` or `core/`. A feature that cannot be expressed declares
`NEEDS_HOOK = ("on_X: <description>",)` — a tuple, one entry per clause
(`docs/decisions.md` § w3d) — and returns `SKIPPED`; a collection test lists them, and hook additions are batched into a deliberate core change.
Blocked-and-visible beats improvised-and-wrong.

**Correctness is structural, not tested-for.** The data model is shaped so
authors cannot make the common mistakes:

- `DamagePart` splits `dice` from `flat`; **`dice` doubles on a crit, `flat`
  never does**, and the author never touches the crit path.
- Advantage is a collection of sources appended via `grant_advantage()`, never a
  boolean — so it is idempotent and order-independent.
- Damage resolution order lives in exactly one file, `engine/damage.py`:
  immunity → flat reductions → halvings → resistance → vulnerability → wards →
  temp HP → HP. The adjustments-then-resistance-then-vulnerability run is quoted from the
  XPHB, not a house ruling; resistance and vulnerability therefore do **not**
  cancel exactly on odd damage.
- Contexts are attribute-locked Parameter Objects. Features call mutators
  (`ctx.damage.add(...)`, `ctx.apply_effect(...)`); direct field assignment
  raises.
- Hook `Scope` (`SELF` / `TARGET` / `OBSERVER` / `GLOBAL`) decides who
  `self.owner` is, so no feature writes `if ctx.attacker is self.owner`.
- `Reset.TURN` is *any* turn boundary in initiative; `Reset.OWN_TURN` is yours.
  This and the dice/flat split are the two likeliest subtle bugs in the project.

**Determinism is the backbone.** Seed + build hash + engine version + content
version reproduces any run byte-for-byte, which is what makes `trace`, golden
tests and regression diffs possible. `import random` is banned outside
`core/rng.py` and the linter enforces it; use the `Rng` strategy (`MersenneRng`
in production, `ScriptedRng` in golden tests).

**Boundaries that must not leak.** `content/` is an anti-corruption layer —
5etools vocabulary (`dmg1`, `atkr`, `classTableGroups`, `refSubclassFeature`)
stops there and never reaches the domain model; scaling numbers reach features
only via `table_value()`, never hardcoded. `cli.py` is a thin adapter over
`api.py` and holds no simulation logic; text output is rendered from the same
`SimResult` JSON the API returns, so the two cannot disagree.

**The policy is derived, not authored, and it has two layers.** A build's APL is
produced by statistical search per build (`DESIGN.md` § APL derivation,
`ROADMAP.md` W8), because nobody knows the best line of play and a hand-written
APL makes every reported number a measurement of *build plus author*. A
hand-written `apl:` is the **baseline** the derived policy is scored against,
never the input. Underneath the search sits a **global scorer** (§ The scorer):
one fitted value model, shared by every build, scoring offered actions in
expected-damage points — so the searched APL carries only this build's
*departures* from generic good play. Buffs and debuffs are scored by **perturbing the
estimator and differencing** (§ Buffs and debuffs) rather than by a constant,
split **offensive/defensive by what changes, not by whom it targets** — so a stun
scores in both terms with no special case. A debuff additionally multiplies by
`p_land` from the save DC, uses a geometric `E[rounds]` for save-ends effects,
and takes a per-target horizon. **`p_land` and the horizon index the creature the
perturbation is applied to, never the creature whose output moves** — only a
cross-side effect separates the two, so the one-sum form looks right on every
same-side effect until it meets one, and getting it wrong scores Faerie Fire
as though it always lands and gives the two halves of one stun different landing
probabilities. That is why re-applying an active effect scores
zero with no condition written, why a second source of advantage scores ~0
without anyone encoding that advantage does not stack, and why nothing buffs on
the killing round or stuns the enemy on 3 hp.

**Party tactics are emergent, not a coordination protocol** (§ Party tactics).
A killing blow is the debuff that removes all of an enemy's remaining output, so
`p_kill · Ê_dpr(e) · H` rides `w_def` and **focus fire needs no shared focus
target** — a blackboard was considered and rejected. The ally-side re-estimate
includes **target availability**, so a control spell's `ΔÊ_ours` goes negative by
the damage it strands: the same spell scores well beside a sniper and badly
beside four engaged bruisers. **Composition enters through the inputs, never
through the coefficient vector** — every term is already computed over the actual
party, which is what keeps one global fit defensible. What must be *told* to the
derivation is that a derived APL is conditional on its party: the scenario spec
carries a party axis and the corpus spans compositions. Five consequences bite
before W8 exists:
`Apl` must be constructible programmatically and serialisable back (`w2e`), the
action id `best_scored` must be **reserved** in W2's closed vocabulary (`w2e`),
the API must accept a seed list and an APL override and return **per-seed**
results (`w2g`), a buff or debuff feature must declare a `Perturbation` profile from
`w3f`'s closed vocabulary **before the W4 grind writes them** or it is a
retrofit,
and `search/` is a client of `api.py` that may never import
`engine/` or `hooks/`. Anything in `search/` that wants an engine change is a bug
in `search/` — with the one stated exception of `engine/estimate.py`, which is
engine code the *scorer* needs and the search does not.

**The score is a registry, not a formula** (§ Extensibility). `apl/score/` is the
hook registry's shape on purpose — a closed CI-diffed registry, an
attribute-locked pooled `ScoreContext`, a uniform handler — so learning one
surface teaches the other; it is simpler in that terms are summed and addition
commutes, so there are no phase bands. Adding a term is one file, one
coefficient and one ablation row. **Extensibility without falsification is rot:
a term that cannot show marginal value on held-out builds is cut, not
deprecated**, and `docs/score.md` is generated from the registry. Provenance
carries a **score-model version** hashing the registered terms, and a coefficient
set that does not match it is refused at load rather than used with the missing
term treated as zero. Deliberately *not* extensible, and each for a reason:
`engine/estimate.py` (a Strategy there bypasses the property test that is the
scheme's linchpin), the damage resolution order, the gauge (identifiability needs
exactly two pins — `score(null) = 0` and `w[attack] = 1`; `b[attack] = 0` is a
relaxable *assumption*, not a third pin), and the single unit.

**The estimator and the resolver may never diverge.** `engine/estimate.py`
computes expected damage in closed form (hit chance from attack bonus vs AC, or
save DC vs save bonus, summed over targets); `engine/damage.py` resolves it. If
they disagree about the crit dice/flat split or the defence order, the scorer's
fit absorbs the discrepancy into a coefficient and hides it, and nothing goes
red. It computes **two** quantities: `Ê_raw = E[X]`, the damage dealt, and
`Ê_eff = E[min(X, pool)]`, the *pool* removed (wards, temp HP, then hit points, in the
order `engine/damage.py` spends them) — the score's damage term uses `Ê_eff`,
which is what stops a 40-damage nova being scored as 40 against a 5-hp enemy.
The property test binds **both** to 10⁵ real resolutions, and that split is why:
capping a single estimate in place would put the estimator in deliberate
disagreement with the damage roll, which is the divergence the test exists to
catch. It is not optional.

**Performance is a design constraint, not a later concern.** Budget is ≥22k
attack resolutions/sec/core, revised twice: from 50k by the W0 spike itself
(`docs/decisions.md` § w0i), and from 30k by the human once `w1k` had
attributed the shortfall and `w2i` had taken its levers (§ The W2 mid-wave
review). It is the number to hold, and it is not revised again by anyone who
cannot attribute the shortfall (DESIGN.md § Biggest risks). Contexts are pooled and mutable
(engine-owned, hot path); everything a feature stores is frozen (author-owned,
cold path). **The hot path is measured, not guessed** — `tools/spike.py` is the
harness, and a change to `hooks/dispatch.py`, `hooks/contexts.py`,
`engine/damage.py`, `engine/attack.py`, `core/geometry.py`, `core/rng.py`,
`core/dice.py`, `core/timeline.py`, `creatures/effects.py` or
`creatures/resources.py` should be run past it — `ROADMAP.md` § Sequencing principles, 10
is the authority on what that costs and who records it. Three
of those files carry optimisations whose reasons are only in the decision
record: `reopen()` is generated per context class, `Dice.parse` is memoised, and
the dispatch loop reaches into the context's frame on purpose. Since `w3x` an
attack builds no context for a hook nobody listens to, and `reopen()` empties
only a bag that was touched (§ w3x).

## Per-module decision records

[`docs/decisions.md`](docs/decisions.md) holds the *why* behind each completed
task's code — the reasoning that keeps a settled decision from being
re-litigated by the next agent through the area. **Read the section for an area
before writing code in it**; everything above applies everywhere, everything
there is local to a module.

| Touching | Read |
|---|---|
| `pyproject.toml`, CI, tooling | § w0a |
| `rules/` | § w0b, § w3x (the enums' hash) |
| `core/rng.py`, `core/dice.py` | § w0c, § w3x |
| `core/timeline.py` | § w0d, § w2i |
| `hooks/registry.py`, `hooks/definitions.py` | § w0e |
| `hooks/contexts.py`, `core/errors.py` | § w0f, § w3x (a bag's `_touched`) |
| `hooks/decorator.py`, `hooks/source.py`, `hooks/dispatch.py` | § w0g, § w2i |
| `creatures/`, `core/geometry.py` | § w0g2 |
| `core/geometry.py`, size, line of sight, templates | § w1d |
| `engine/damage.py`, the resolution order | § w0g2, § w1e |
| `engine/attack.py`, the attack sequence | § w1f, § w2f2, § w2f, § w2k, § w3x |
| `Weapon`, the ranged branch, `tests/weapon_fixtures.py` | § w2f2, § w2k |
| `engine/saves.py`, saving throws, save-for-half | § w1g |
| `creatures/creature.py`, `stats.py`, `economy.py`, AC, the action economy | § w1a |
| `creatures/effects.py`, effects, stacking, expiry, the drain | § w1c, § w2i, § w2b, § w2c |
| a duration in rounds, a suppressed effect (`suppresses()`, `active`), Speed, a Fly Speed, `MovementRule` and reach changed by an effect, `swaps` | § w3v |
| an `on_observed_*` hook, `on_action`, `on_enter_radius`, `ctx.roll_save()`, whom a trace line credits | § w3w |
| `Combatant`, distance, side, sight, senses, `World`'s answers about them | § w3p |
| what an attack carries (`ctx.attack`), a forced critical, Heavy, a mastery in use, what a save is `against` | § w3q |
| damage changed in the bag (`ctx.damage`), rolled dice (`ctx.thrown`), `on_damage_rolled`, a defence ignored, a reduction by type, a ward, `prevent()`'s hit points | § w3s |
| a walk a feature grants, `MoveUpTo`, `Allowance`, a `Param` that `moves` | § w4k |
| `ctx.follow_up()`, `ctx.roll_dice()`, `World.aftermath`, `one_event()`, a push or teleport, `restore()` | § w3t |
| `ctx.choices`, `Param`, `Rider`, `take_riders()`, `fold()`, attacks of the Attack action, an Action barred from a kind | § w3u |
| the rolled d20 (`ctx.roll`), a reroll, a hit or miss turned, Advantage forbidden or ignored, `on_check_resolved`, a save's `damage_share` | § w3r |
| `conditions/`, a condition, a declared gap | § w1h, § w2b, § w2c; one applied while it is held, § w4i |
| `actions/`, a Command, legality, dropping and picking up a weapon | § w2b, § w2c2, § w2k, § w3n |
| `actions/unarmed.py`, `stand_up.py`, `conditions/grappled.py`, Grapple, Shove, escaping, `engine/d20.py`'s ability check | § w2j |
| what a creature holds and carries, the Light attack, Ammunition, Thrown, `with: weapon:` | § w2k |
| `sim/`, `reporting/`, `api.py`, a policy per creature, surprise | § w2g, § w3n |
| `actions/move.py`, the walk, the retreat, a `move:` destination, passing creatures, the drag | § w2c2, § w2e, § w2j2 |
| `apl/`, a clause, the namespace, the policy, the dummy's policy, `with: option:` | § w2e, § w2i2, § w3m |
| `creatures/dummy.py`, the target dummy, its routine, `actions/routine.py` | § w2d, § w2g2 |
| `engine/turn.py`, `encounter.py`, `world.py`, `query.py`, the shared `Clock`, Speed, incapacitation | § w2c, § w2c2 (the walk), § w2e (the policy), § w3o (a feature's Commands) |
| `content/`, the 5etools import, `table_value()` | § w2a, § w2a2 |
| `tests/golden/`, `tests/golden_harness.py`, the golden harness, `content fetch`'s pin | § w3a |
| `creatures/resources.py`, pools, slots, `transaction()` | § w1b, § w2i |
| `tools/skeleton.py`, `tests/bench/test_skeleton.py` | § w0h, § w1f |
| `tests/interaction/`, the interaction matrix, `tests/conftest.py` | § w3a, § w3h |
| `cli.py`, `api.py`'s CLI surface, `reporting/render_trace.py` | § w2h |
| `features/`, `Feature`, `SOURCE_REF`, `Param`, `TEMPLATE.py`, Rage, Sneak Attack, Uncanny Dodge | § w3d, § w3o |
| `features/classes/rogue/`, an option of another feature | § w3j |
| `features/perturbation.py`, a `BUFF_PROFILE` or `DEBUFF_PROFILE`, `tests/contract/test_freeze.py` | § w3f |
| `tools/gen_docs.py`, `docs/hooks.md`, `docs/apl.md` | § w3c |
| `tools/spike*.py`, `tests/bench/test_spike.py`, `tests/bench/pair.py`, the hot path | § w0i, § w1k, § w2i, § w2c2, § w2e, § The W2 mid-wave review, § w2i2, § The M1 / W2 milestone review, § w3n, § w3x |
| `docs/feature-hook-map.md`, which hook a feature needs, a gap code | § w3e |
| `ROADMAP.md`, `DESIGN.md`, planning a wave | § The W0 plan review, § The W1 critical-path review, § The W1 mid-wave review, § The W1 late-wave review, § The M0 / W1 milestone review, § The W2 mid-wave review, § The W2 late-wave review, § The M1 / W2 milestone review, § The plan review after w3d, § The plan review after w3r, § The plan review after w3f, § The M2 / W3 milestone review, § The plan review after w4a, § The plan review after w4d, § The plan review after w4e, § The plan review after w4h |
| the performance budget, pricing a change | § w0i, § The W1 critical-path review, § The W1 mid-wave review, § The W1 late-wave review, § w1k, § The M0 / W1 milestone review, § w2i, § The W2 mid-wave review, § The W2 late-wave review, § The M1 / W2 milestone review, § The plan review after w3r, § The M2 / W3 milestone review, § The plan review after w4a |
| `engine/triggers.py`, `Dispatcher.responsive()`, the opportunity attack, the walk | § w0g3, § w2c2, § w3m; one a handler asks for, § w4m |
| `core/log.py`, the event log, its records and levels | § w1i |
| `engine/dying.py`, `engine/healing.py`, `engine/d20.py`, `is_alive` | § w1j |
| `builds/`, `creatures/character.py`, proficiencies, a build's equipment | § w2f, § w4h, § w4m; a build's features, § w3o |
| `.claude/skills/`, `CODING_STANDARDS.md`, the review loop | § The PR, review and retro skills |
| `.claude/skills/feature-review/`, the reviewer pass over a feature batch | § w3k, § The plan review after w4a |
| `.claude/skills/feature-authoring/`, writing a feature | § w3g, § w3l, § w3j, § The M2 / W3 milestone review, § The plan review after w4a |
| `features/feats/`, a feat, its own Ability Score Increase, Weapon Master, `Creature.loads_freely`, what a rest gives a fight | § w4b, § w4b2 |
| `features/classes/barbarian/`, an active Rage, Reckless Attack, a subclass's short name in a build | § w4c |
| `features/classes/fighter/`, Heroic Inspiration, a subclass's Fighting Style in a build | § w4d |
| `features/classes/fighter/battle_master/`, a maneuver, Superiority Dice, `maneuvers:` in a build | § w4d2 |
| `features/classes/rogue/assassin/`, `features/classes/rogue/soulknife/`, a policy or a trial that attacks with a made weapon | § w4e |
| `features/classes/monk/`, Focus Points, a Bonus Action of Unarmed Strikes, a willing creature | § w4f, § w4f2 |
| `features/areas.py`, who stands in an area of effect | § w4f2 |
| `features/species/`, `lineage:`, a choice or a number a species gives a build, `Feature.LINEAGES`, which features a build may name | § w4h |
| `Creature.dexterous_with`, `unarmed_dc()`, a weapon made for one attack (`Creature.makes`, `Feature.MAKES`), Speed halved or doubled | § w4l |
| Expertise, Hit Point Dice, the ability a feat raised (`Feature.RAISED_BY`), what a feat gives the Builder | § w4m |
| `features/mastery/`, a weapon mastery, `uses()`, `StatBlock.mastered_weapons` | § w4a |
| `tests/statistical/`, an `EXPECTATION`, a feature's trial | § w3l, § w3j, § The M2 / W3 milestone review; its record, § w4j |
| `tools/check_features.py`, `tools/noop_report.py`, `dndsim check`, `apl/reachability.py` | § w3b, § The M2 / W3 milestone review |

Add a section there when a task lands, rather than growing this file.

## How work is scheduled

Tasks are taken one at a time, or two small ones together (`docs/workflow.md`
§ Two small rows in one run), off [`docs/progress.md`](docs/progress.md), the
serial queue, and driven to a merged pull request by the loop in
[`docs/workflow.md`](docs/workflow.md): `/next-task` implements, the
`claude-code-review.yml` reviewer answers, and the queue advances only by a
merged diff. **Every loop PR targets the milestone branch, never `main`**
(`milestone/<name>`, named at the top of `docs/progress.md` on `main`). A `⏸`
row is a plan review (`/plan-review`) that the loop runs and merges itself, and
a milestone review also merges the milestone branch into `main`. **The human
does not review code along the way**; they review the finished product after
M5, and a question the loop would have asked them is answered by the loop and
recorded in [`docs/questions.md`](docs/questions.md). CI's
`human-merge-required` job fails on purpose only for a non-milestone PR into
`main` or one that edits `.github/workflows/`, and nothing stops the chain but a
`held` row or a milestone PR left ready because the loop could not merge it
(`docs/workflow.md` § Merge authority, § Plan reviews, § Questions for the
human).

Three skills shape that loop: `pr` writes the PR body, `pr-review` reviews on two
axes — [`CODING_STANDARDS.md`](CODING_STANDARDS.md), which holds the review
checklist, and the task's ROADMAP row — and `retro` runs at every `⏸` gate and
turns what the reviews found into checks, standards and plan edits.

## Sequencing rules

`ROADMAP.md` has 107 tasks across waves W0–W8 with explicit dependency edges;
`tests/contract/test_roadmap.py` checks each names a task and each cross-wave
edge is drawn in its wave graph.
Three constraints dominate:

- **Nothing in W4 or later may start before M2** (API frozen, authoring skill
  written, paper pass done). The W3 freeze gate is what prevents 400 subtly
  wrong features.
- **W8's seams are cut in W2 and W3, not in W8.** Policy derivation is the last
  wave and the most important one; it cannot start earlier (there is nothing to
  search over until W4 lands features and W6 lands the objective), so the
  compensation is the signatures named above — near-free in `w2e`/`w2g`, and in
  the reserved id's case a migration across every file in `builds/` afterwards.
  **One seam is authoring surface and lands in W3**: the closed `Perturbation`
  vocabulary the scorer reads off a buff or debuff feature (`w3f`, `w3g`, `w3b`,
  `w3l`). Declared
  after the grind it is a retrofit across every one of the ~30–50 effects in
  `features/`.
- W0's performance spike (w0i) is a stop-and-revise gate: missing the budget
  means changing the dispatch design then, not later. It runs against the `w0g2`
  substrate — a first cut of `Creature`, `engine/damage.py` and
  `core/geometry.py` that W1 completes rather than rewrites — because a spike
  against stubs measures nothing.

Tasks are tagged 🔒 Solo (high blast radius, serial), 👥 Delegable, or
🚀 Batch (parallel agents on disjoint files). The task-packet template at the
end of `ROADMAP.md` is what a delegated agent receives.

## Conventions

- Ruff: line length 88, rules `E,F,I,UP,B,SIM`, target py310.
- mypy strict across the whole tree.
- `LATE`/`FINAL` phase handlers require a `# PHASE:` justification comment
  (linter-enforced); `rg "PHASE:"` should stay under ~30 hits.
- Every feature needs an XPHB `SOURCE_REF` carrying the quoted rules sentence,
  one golden test with exact-integer assertions, and a declared analytic
  `expectation` that never imports `dndsim`. The citation rule in § Working
  rules governs what may be written around that sentence.
- `data/` is gitignored — fetched 5etools JSON, reproducible via
  `dndsim content fetch`. Hand-authored `builds/*.yaml` are in git.

## Working rules

- Follow the YAGNI principle.
- Use skills with care: only when you make large changes or when they
  specifically apply.
- The agent that writes a feature writes its golden, but is never the only party
  that has computed the number: a separate read-only agent re-derives it from
  the quoted `SOURCE_REF` alone before the batch is accepted (`w3k`).
- Never let the agent that writes the feature write its tests, the golden and the
  trial excepted: the one is derived again, and the other is measured against
  the declared `EXPECTATION`.
- Critically review every task specification before implementing it — the task
  packets in `ROADMAP.md`, the contracts in `DESIGN.md`, and any task given in
  chat. Check them against the rest of the design for gaps, contradictions and
  unstated assumptions.
- **Cite where a rule is written; do not restate it.** A pointer — XPHB
  "Damage and Healing", `DESIGN.md` § Structural prevention, `docs/decisions.md`
  § w1e — is checkable and cannot drift from its source. A paraphrase, a
  re-derivation, or an argument rebuilt beside the code is a second copy that
  can, and it is what a later agent disproves before reopening a settled
  decision for the wrong reason. Where the thing cited is the project's own
  ruling, it lives in `docs/decisions.md` and the code points at it.
- **Do not comment code that does not need explaining**, and never derive a
  statement from the lines beneath it. Comment the trap and the ordering that is
  not obvious; nothing else. Four of `w1e`'s five review rounds found prose of
  that kind; the fifth found a real bug (`docs/decisions.md` § w1e).
- **A docstring covers only its own code**: what it takes, does and returns.
  The design argument behind it, the alternatives rejected, other modules and
  future tasks go in `docs/decisions.md`, and the code points there in one
  line (`CODING_STANDARDS.md` § Citations and comments).
- Ask the user for clarification when something is ambiguous or looks wrong
  instead of guessing — except in the task loop, which never stops to ask and
  records the question and the choice it took in `docs/questions.md`
  (`docs/workflow.md` § Questions for the human).
