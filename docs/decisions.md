# Decision records

The reasoning behind choices you cannot infer from any single file, one section
per completed roadmap task. `CLAUDE.md` holds the invariants that apply
everywhere; this file holds the ones local to a module.

**Read the section for an area before writing code in it.** `DESIGN.md` says
what the architecture is and `ROADMAP.md` what may be built when — these are the
notes on *why the code came out this way*, so a settled decision is not
re-litigated by the next agent through the area.

| Touching | Read |
|---|---|
| `pyproject.toml`, CI, tooling | [w0a](#w0a--scaffold) |
| `rules/` | [w0b](#w0b--rules-vocabulary) |
| `core/rng.py`, `core/dice.py` | [w0c](#w0c--rng-and-dice) |
| `core/timeline.py` | [w0d](#w0d--timeline) |
| `hooks/registry.py`, `hooks/definitions.py` | [w0e](#w0e--hook-registry) |
| `hooks/contexts.py`, `core/errors.py` | [w0f](#w0f--contexts) |
| `hooks/decorator.py`, `hooks/source.py`, `hooks/dispatch.py` | [w0g](#w0g--dispatch) |
| `creatures/`, `engine/damage.py`, `core/geometry.py` | [w0g2](#w0g2--spike-substrate) |
| `tools/skeleton.py`, `tests/bench/test_skeleton.py` | [w0h](#w0h--walking-skeleton) |
| `tools/spike*.py`, `tests/bench/test_spike.py`, the hot path | [w0i](#w0i--the-pessimistic-performance-spike-m0), [w1k](#w1k--the-m0-re-measure-and-the-shortfall-it-attributes) |
| `ROADMAP.md`, `DESIGN.md`, planning a wave | [the W0 plan review](#the-w0-plan-review--what-m0-changed-in-the-plan) |
| `.claude/skills/`, `CODING_STANDARDS.md`, the review loop | [the PR, review and retro skills](#the-pr-review-and-retro-skills) |

## w0a — scaffold

- Python **3.11+** everywhere: `.python-version`, `requires-python`, the
  mypy/ruff targets. `DESIGN.md` § Settled decisions is the source of that
  number.
- src layout, hatchling, package root `src/dndsim/`; `uv sync` installs it
  editable so `import dndsim` works from tests. `__version__` is read from
  installed metadata, so the version lives in `pyproject.toml` only.
- `tests/` mirrors `DESIGN.md` § Module layout: `contract/ golden/ interaction/
  statistical/ bench/`, pytest rooted at `tests`.
- `.github/workflows/ci.yml` runs the pre-commit hook's `uv lock --check`,
  ruff check, ruff format and mypy, and pytest, which the hook does not run,
  through `uv run --frozen`, each guarded by `if: ${{ !cancelled() }}` so one push
  reports every failure rather than the first. Later gates — the feature linter
  (`w3b`), the benchmark regression gate (`w3i`) and the frozen-registry diff
  (`w3f`, after the paper pass has added what it proves missing) — join this
  workflow as their tasks land. Stale generated docs (`w3c`) did not: that
  gate is a contract test the pytest step already runs, beside a `gen-docs`
  pre-commit hook that CI has no step for (§ w3c).
- Ruff excludes `*.md` and `.claude/skills`, so `ruff format` never rewrites
  `DESIGN.md`'s code samples or vendored skills; the hook only sees `.py`/`.pyi`,
  so this keeps hook and CI in agreement.
- `cli.py` is a placeholder that exits non-zero pointing at `w2h`, so the
  `dndsim` entry point gives a message rather than an ImportError.

### The review workflow's two reviews

`claude-code-review.yml` ran one configuration — the general-purpose
`code-review` plugin at `high` effort on Opus — against every pull request, on
every event, with no concurrency group. Measured against what this repo actually
opens, that was wrong in three ways at once, and #19 showed all three: 27
pushes, every file in the diff markdown, and a full code review of prose on each
one.

- **Two reviews, chosen by the diff.** A `.md`-only diff goes to a short prompt
  on Sonnet that checks four things — self-contradiction, contradiction against
  CLAUDE.md/DESIGN.md/ROADMAP.md, arithmetic and counts, and obligations with no
  owning task. Everything else goes to the code review. The split is not a
  cost dodge: the #19 findings were almost all of the first kind, and a reviewer
  hunting for crit-split bugs in a document cannot find them.
- **The checklist is this repo's, not a plugin's.** `.claude/skills/pr-review/SKILL.md`
  is 93 lines and already names the failures that matter here; the plugin's
  prompt is much larger and knows none of them. What the plugin was worth
  keeping for — a verification pass and a fixed finding shape — is asked for in
  the prompt instead: pass 1 collects candidates, pass 2 re-reads the cited
  lines in the file and drops anything whose concrete failure cannot be
  constructed, and each survivor is reported as CONFIRMED or PLAUSIBLE against a
  named rule, two sentences, at most eight. The output shape is load-bearing in
  both directions — a review nobody reads is a review that does not run.
- **Do not review the same PR twice.** A concurrency group keyed on the PR
  number with `cancel-in-progress`, matching `ci.yml`, so a burst of pushes does
  not run a burst of reviews to completion on diffs already superseded. Drafts
  are skipped; `ready_for_review` stays in the trigger list, so a draft is
  reviewed once, when it stops being one.

`--disallowedTools Agent,Task` survives unchanged and for the original reason:
in headless CI there is no next turn in which a subagent's completion
notification can be delivered, so a fan-out ends the run with the findings
uncollected. The `high` effort level does not survive, because it was the
plugin's knob and there is no plugin.

Two silent-failure guards, because a review that did not run and a review that
found nothing look identical from the outside — the reason the post step exists
at all. The classifier runs under `set -e` and fetches the base ref explicitly:
a `git diff` that errors yields no filenames, an empty list is indistinguishable
from "markdown only", and the failure would route a code PR to the prose
reviewer with nothing to show for it. And the "did not run" comment now names
both causes, the workflow-file mismatch and a failed classification, rather than
asserting the first.


## w0b — rules vocabulary

- `rules/` is the bottom of the stack and imports nothing else from `dndsim`.
  Nothing is re-exported from `rules/__init__.py`: one name, one import path.
- Enums are plain `Enum`, **never `StrEnum`**, and that is load-bearing: under
  mypy strict `damage_type == "fire"` is then a `comparison-overlap` error
  rather than a comparison that works until someone misspells it. Members still
  carry lowercase string values for JSON, the log and parsing at the `content/`
  boundary (`DamageType("holy")` raises).
- `rules.enums.Condition` is the **name** of a condition; the behaviour is a
  `HookSource` subclass in `conditions/` (w1h). Import the enum qualified when
  both are in scope.
- `Outcome` is the attack-roll outcome only. 2024 calls attack rolls, checks and
  saves all "D20 Tests", but only an attack roll crits on a natural 20, so saves
  get their own result type in `engine/saves.py` (w1g).
- The spell-slot tables in `rules/constants.py` overlap what w2a imports from
  `classTableGroups.rowsSpellProgression`. Deliberate: w2a **checks the import
  against them** rather than picking a winner, so a dataset change is caught at
  the ACL. Per-class scaling (Rage Damage, Sneak Attack dice) is never in
  `constants.py` — that is `table_value()`.

### What the docstrings argued, recorded here by `w1l`

- **`Condition` encodes two 2024 changes by what it lacks.** Surprised is no
  longer a condition (it is Disadvantage on Initiative), and Bloodied and
  Concentration are statuses, not conditions; none of the three is a member.
- **`WeaponProperty` has no Special member**: 2014's Special property is gone in
  2024.
- **`MAX_CHARACTER_LEVEL` is 20, not v1's 12.** Simulating levels 1–12 is a
  build-schema limit (`w2f`), not a fact about the rules, so the tables run to
  20.

## w0c — RNG and dice

> **Superseded in part by [w0i](#w0i--the-pessimistic-performance-spike-m0).**
> The production generator is now `MersenneRng` — MT19937 words from
> `random.Random.getrandbits(32)`, with this section's rejection-sampling
> face mapping kept on top of them — and there is no `stream` parameter.
> The argument below for owning the exact output is the thing M0 traded
> away, knowingly, for 10% of the simulation budget; read it as the case
> for putting PCG32 back if an archived seed ever matters more than the
> throughput. Everything here about `mix()`, injection, and the dice
> tokeniser still stands.

- `core/rng.py` is the only module allowed to be random, and it does not import
  `random` either: `PcgRng` wrote out PCG32 (XSH RR 64/32), because the
  requirement is not "random numbers" but *this* sequence of die faces,
  reproducible from an archived `SimResult` years from now.
  `random.Random`'s bit-stream-to-die-face mapping is a CPython implementation
  detail; `numpy.random.Generator` costs microseconds per call. A contract test
  pins the stream against O'Neill's published `pcg32-demo` output — the one
  oracle the project cannot fudge, and any change to the permutation
  invalidates every archived run.
- The `Rng` protocol's primitive is **one die face**, not a raw word, because a
  die face is what a golden scripts. `ScriptedRng` consumes faces left to right,
  raises `ScriptedRngExhausted` on over-draw and `ValueError` on a face the die
  cannot show; `exhausted` lets a golden pin how many dice were rolled.
- `mix(master_seed, iteration_index)` is two SplitMix64 rounds, not addition:
  `PcgRng` seeding advanced its LCG twice, so `master_seed + i` would hand
  neighbouring iterations neighbouring streams. Changing it changes what every
  archived seed means.
- `Dice.parse` **refuses a flat modifier** (`"1d8+3"` raises, naming where the
  `+3` belongs): accepting it would let a string bypass the `DamagePart`
  dice/flat split. `Dice.doubled()` is the crit primitive — it doubles the pool,
  so a crit re-rolls dice instead of multiplying a total.
- Measured on the CI-class runner: ~1.8M `roll(20)`/sec/core (~560 ns). Inlining
  measures the same, so the cost is Python call overhead, not the arithmetic.

### What the docstrings argued, recorded here by `w1l`

- **An unseeded run gets its master seed from the caller** (the CLI), where "no
  seed given" is a policy decision rather than a hidden source of entropy.
  `core/rng.py` imports `random.Random` — the class, instantiated per generator
  — and never the module's functions, so there is no ambient generator and no
  global seed.

## w0d — timeline

- There is no clock *object*. `TimeKey(round, initiative, phase)` is a position
  and the turn loop (`engine/turn.py`, w1f) owns the current one; a second
  mutable clock would be a second source of truth for the one fact the
  simulation is ordered by. Rounds are 1-based and validated.
- **`InitiativeKey` is a place in the order, never a seat index**, because the
  population changes mid-encounter: a summon arrives, a corpse leaves, and a
  dense index renumbers everyone below the change, so every already-resolved
  `Expiry` starts naming a different creature's turn. The key is derived from
  the roll and the roller, never from the roster — an arrival or a death moves
  nobody, and a key stays a valid position after its creature is gone (the sweep
  compares, it never looks the anchor up).
- The **comparison is the tie-break rule**: higher initiative, then higher
  Dexterity *score* (not modifier — a score below 1 raises, which is where
  passing the modifier shows up), then PC over monster, then lowest `tiebreak`,
  then shortest `after` chain. Only the first is a quotation; XPHB leaves ties
  to the table, so the rest are a stated house rule chosen for being total,
  deterministic and seed-reproducible. `tiebreak` is **one uniform draw from
  `[0, 1)` per creature**, not a position in a shuffle of the entrants: a
  shuffle has no honest place for a latecomer, and redrawing it to seat one
  fairly moves everybody already in the order. w2c draws it as
  `(rng.roll(2**32) - 1) / 2**32` — `Rng`'s primitive stays a scriptable die
  face, `2**32` is the widest die `PcgRng.roll` can serve (one 32-bit word per
  face), and the quotient is dyadic so it is exact in binary. A draw outside
  `[0, 1)` raises, which is also what rejects NaN — one NaN and the order stops
  being an order.
- **`after: tuple[int, ...]` is the summon chain**, empty for anything that
  rolled for itself, appended to by `key.sharing_turn()`. It is a separate field
  because no single number can express XPHB's "shares your Initiative count …
  takes its turn immediately after yours" — no draw is guaranteed to fall
  between two others, but a chain step always does, and it nests, so a summon's
  own summon lands behind it.
- `TurnPhase` values are **ordinals, not lowercase strings** — a phase is a
  position on a clock and `end` sorts before `start` alphabetically. Still a
  plain `Enum`, so `phase == 0` stays a mypy error; the log serialises
  `phase.name.lower()`.
- `Duration` (relative, declarative) and `Expiry` (absolute: a `TimeKey` plus
  `through_phase`) are two types so a resolved deadline cannot be carried
  without the flag that decides it. That flag is read through two named sweeps
  rather than a boolean argument: `expires_before(now)` at a boundary before its
  hooks, `expires_after(now)` once they are done. Rage survives the first and
  not the second; Reckless Attack fails both.
- **"Your next turn" is the next turn, not the next boundary of that phase.**
  Said on your own turn it means a round from now, so `resolve()` counts the
  anchor's turn in the current round only when it has not begun
  (`anchor > now.initiative`). The same comparison handles a mid-encounter
  arrival with no special case: seated after the current actor it acts this
  round, seated before it has already missed its turn.
- `Duration` anchors on an `InitiativeKey`, not a creature, because `core/` sits
  below `creatures/`. `creatures/effects.py` (w1c) passes `creature.initiative`
  — `DESIGN.md`'s `until_end_of_next_turn_of(c)` one layer up. Anchoring on the
  key is also what lets a deadline outlive the creature it named.
- Two deliberate omissions: no multi-round anchor (every W1 duration ends one
  turn ahead; a "1 minute" spell wants an additive `turns` field in W4), and no
  "permanent" duration — Prone lasts until you stand up, which is no deadline,
  so such an effect carries no `Duration`.
- `ResetManager` is **one ledger per creature**, which is why `Reset.TURN` vs
  `Reset.OWN_TURN` needs no creature identity inside it: the turn loop calls
  `turn_started(own=...)` and already knows whose turn it is. A global ledger
  keyed by owner would put an encounter-sized lookup on the path every handler
  of every attack walks. Each boundary clears exactly the scopes it names — a
  rest does not touch turn budgets, since the next turn boundary hands those
  back before anything in initiative can ask.
- Recharge on a die roll (`{@recharge}`) is not a `Reset` member: it is a roll,
  not a boundary, and belongs to `Recovery` with the resources (w1b).

## w0e — hook registry

- `hooks/registry.py` is the machinery (`Scope`, `Phase`, `HookGroup`,
  `HookSpec`, `HookRegistry`, `define_hook`, `hook_named`); `hooks/definitions.py`
  is the 39 `define_hook()` calls. No hook is defined anywhere else.
- **Importing anything under `dndsim.hooks` defines the hooks** —
  `hooks/__init__.py` imports `definitions` for its side effect, the one import
  of its kind in the project. Without it, `hook_named()` would raise or not
  depending on which module a test imported first.
- DESIGN.md's "an unregistered hook returns an empty handler list rather than
  raising" is about *dispatch* (a hook with no handlers costs one dict lookup)
  and does not contradict "unknown hook name raises". Names are validated once,
  at import, by `hook_named()`, with `difflib` suggestions; the hot path never
  sees a string.
- `HookSpec` is `eq=False`: specs are registry-owned singletons, so identity
  *is* equality — a dispatch table keyed by spec hash is one pointer rather than
  five fields, and a hand-built look-alike is not the hook. Engine code
  dispatches on the constant (`ON_HIT`), authors write the string
  (`@hook("on_hit")`); a typo is an `AttributeError` on one side and an
  `UnknownHookError` on the other, both at import.
- A spec names its context type as a **string** (`"HitContext"`): `contexts.py`
  sits above the registry, so w0f owns the classes and a contract test there
  asserts the two sides agree.
- `Phase` values are ordinals, for the same reason `TurnPhase`'s are. Which
  bands need a `# PHASE:` comment lives on `Phase.requires_justification`, next
  to the bands, not as a literal in the `w3b` linter.
- **`on_heal` is `TARGET`** — the owner is the creature whose hit points go up,
  matching `on_temp_hp_gained`. The healer's side (Disciple of Life) is
  `on_healing_given`, added by `w3w` (§ w3w). Four hook *pairs* describe one moment
  from both ends (declare/incoming attack, hit/hit_taken,
  forced_save/saving_throw, damage_roll/incoming_damage). `on_leave_reach` was the
  first `OBSERVER`; who the ones `w3w` added reach is § w3w.
- The registry is **not sealed here**: content authors may not add to it, but
  the CI freeze guard is `w3f`'s, after the paper pass has added what it proves
  missing.

### What the docstrings argued, recorded here by `w1l`

- **`UnknownHookError` is a `LookupError`**, because it is a failed lookup.
  `KeyError` was rejected: its `str()` re-quotes the message, which buries the
  "did you mean" suggestion the caller needs.
- **`HookRegistry` is a class although there is one registry**, so that its
  validation can be tested against a throwaway instance rather than by adding
  a fortieth hook to the real one. `define()` raises plain `ValueError`s because
  only an edit to `definitions.py` can reach them.
- **All four Effects-group hooks are `SELF`**: the owner is the creature the
  effect is on, and an effect ending has no actor to be the other side of.

## w0f — contexts

- **31 context types for 39 hooks**: eight are named by two hooks each and 23 by
  one. Six of the eight are the two boundaries of one thing (encounter, round,
  turn, rest, condition, effect); the other two are a moment seen from both
  ends, where the *scope* tells the ends apart — `on_hit`/`on_hit_taken` and
  `on_declare_attack`/`on_incoming_attack_declared`. **The other two
  `SELF`/`TARGET` pairs deliberately do not share**: a save's DC and its roll
  are different objects, and `on_damage_roll`/`on_incoming_damage` is the
  sharing this task rejected outright (the victim gets rolled amounts, not the
  attacker's bag). A contract test pins the eight by name and checks the
  registry's `context=` strings against this module in **both** directions.
- A context is a **frozen, slotted, keyword-only dataclass whose `__setattr__`
  is replaced** after the decorator runs: `frozen=True` makes `ctx.damage = x` a
  mypy error and gives the generated `__init__` a path around the lock; the
  replacement makes the runtime message name the mutators. `@_context` is a
  `dataclass_transform`, so mypy still sees a dataclass.
- **The lock is for features, not the engine.** `reopen(**fields)` writes
  through `object.__setattr__` and is the pooling primitive; it names every
  field it is given (a typo is an `AttributeError`, not a field still holding
  the previous attack's value), **demands every field the context does not
  default**, and resets the defaulted ones — so no part of the previous event
  survives by omission.
- **`PhaseError` is two mistakes, one type**: a mutator called out of band
  (`ctx.veto()` from `NORMAL` — only `EARLY` and `FINAL` may halt the chain) and
  a mutator called after `close()`. The second is what makes pooling survivable,
  turning a stashed-and-later-written context into a raise the first time. It
  does *not* catch a context already recycled and re-opened; nothing cheap does.
- **Provenance is stamped, never passed.** `stamp(source, phase)` is the
  dispatcher's ambient context for one handler call, so `ctx.damage.add(...)` is
  attributed with no author effort — there is deliberately no `source=` argument
  to get wrong, and a mutation with nothing stamped is a `PhaseError`.
- **Two contribution types, because two crit rules.** `DamagePart` is the only
  thing that can reach `Dice.doubled()`, through `on_crit()`, and the predicate
  stays on `Outcome.is_critical` rather than being re-spelled by a context.
  `Modifier` is the same dice/flat split for everything whose dice never double
  (a D20 Test bonus, healing, temp HP, a save DC); one class with a
  `doubles: bool` flag would hand the crit rule back to every author who sets
  it. `damage_type=None` means "the type of the attack this rides on" — a rule,
  not a missing value.
- **Five append-only ledgers** carry contributions: `DamageBag`, `ModifierBag`,
  `AdvantageLedger` (two lists, so cancellation and idempotence are derived),
  `MitigationLedger` (three *sets*, so a type cannot be resisted twice) and
  `OverrideLedger` (Legendary Resistance, Relentless Endurance). Each is a
  `_Bag`, which is how `reopen()` knows what to bind and what to clear.
  **The declaration is the ownership**: a bag declared with a `default_factory`
  was created by the context, so `reopen()` clears it in place; a bag declared
  without one is handed in, so it is required, rebound and never cleared. The
  damage bag belongs to the attack — built at `on_hit`, rolled at
  `on_damage_roll` — so `HitContext`, `MissContext` and `DamageRollContext` all
  declare `damage: DamageBag` bare, and a contract test guards it: a
  `default_factory` there would make the pool clear the attack's own damage.
- **Participants are `Protocol`s, not imports**, because `hooks/` sits below
  `creatures/` and w0f ran before the first `Creature` existed. `Combatant`,
  `Weapon`, `Spell`, `Effect` and `Cell` declare only what the design had
  settled (`Duration` anchors on `creature.initiative`; the log needs a name); one
  that grows to mirror `Creature` is a second domain model.
  **w0g2 owes a contract test that its real classes satisfy them.**
- Nothing here rolls or applies anything — `engine/damage.py` (w1e) owns the
  resolution order, `engine/attack.py` (w1f) the arithmetic. So
  `IncomingDamageContext` *records* resistance, reduction and halving rather
  than applying any, and is handed the damage **rolled**, as an amount per type:
  by then `damage_type=None` has resolved, which is what the type-keyed steps of
  the order need.
- `core/errors.py` was created here rather than in `w0g` as ROADMAP's table
  says, because w0f's done-when names `PhaseError`; `w0g` completes it with
  `FeatureContractError`.

### What the docstrings argued, recorded here by `w1l`

- **`kw_only`**: a Parameter Object read at the call site is the point, and it
  frees base and subclass fields from declaration order. **`eq=False`**: a
  context is the event, not a value — two attacks that look alike are not the
  same attack — and identity hashing keeps a pooled object cheap.
- **Everything that changes between handler calls lives on one `_Frame`** — the
  stamp, the band, the open flag, the veto — so the context itself stays frozen
  (`ctx.attacker = x` is a static error as well as a runtime one) and the
  per-handler stamp is a plain slot store on the hot path, which
  `object.__setattr__` on a frozen dataclass would not be.
- **`DndSimError` exists** so a caller embedding the simulator can tell "the
  simulator refused" from "Python broke".

## w0g — dispatch

- Three modules for three moments: `decorator.py` marks a function at
  **decoration**, `source.py` validates and collects at **class creation**,
  `dispatch.py` binds and runs at the **run**. `@hook` returns the function
  unchanged with a `Handler` attached, so a handler is still an ordinary method
  — callable in a test, its own name in a traceback.
- **`HookResult` has two members and no third.** `APPLIED` spends the handler's
  `once_per` budget and pays its `costs`; `SKIPPED` spends nothing. Halting the
  chain is `ctx.veto()`, a mutation like any other, and a vetoing handler has
  `APPLIED`. `R` is a `TypeAlias` for the same enum, not a second one.
- `FeatureDeclarationError` **is an `ImportError`** as well as a
  `FeatureContractError`, so a batch loader can distinguish "would not import"
  from "misbehaved". `EngineAssemblyError` is deliberately *not* a feature's
  fault: `costs=` with no economy wired in, or `gate=` with no APL, raises
  rather than running free — a reaction nobody paid for and a gate treated as
  open are silent corruptions of every number.
- Four declaration mistakes are refused at class creation; the fourth is the one
  invisible in a diff: **an override that dropped its `@hook`**, where the
  base's body keeps running while the author reads their own.
- The context annotation is checked by **identity** against the class the
  registry names, so a same-named look-alike is not the context.
  `get_type_hints` resolves it — which is why a context imported only under
  `TYPE_CHECKING` is an error with a sentence saying so.
- **`ActionCost` lives in `rules/enums.py`**, not `creatures/economy.py`: the
  decorator declares it and w1a's economy consumes it, and neither package may
  import the other. There is no `FREE` member — that is `costs=None`.
- `Economy` and `Gate` are **`Protocol`s** (the device w0f used for
  `Combatant`), so `hooks/` still sits below `creatures/` and `apl/`. w1a and
  w2f owe the contract tests that their real classes satisfy them.
- **The dispatch table's tuples are the snapshot.** `attach()`/`detach()` build
  new tuples rather than mutating those in the table, so an effect applied
  mid-hook cannot join the event that applied it — the authoring skill's
  snapshot rule made structural rather than documented.
- A `BoundHandler` is created once per (source, declaration) and **survives
  table rebuilds**, because it is the key its `once_per` budget is filed under
  in the creature's `ResetManager`. Rebuilding on every attach would hand a
  spent Sneak Attack back whenever a condition landed mid-turn.
- `ctx.stamp(source, phase)` before each call is the whole of provenance, and
  `dispatch()` restores the stamp it found (`Context.stamped()`), so a dispatch
  leaves attribution as it was. `stamp(None, ...)` releases it, which makes an
  engine mutation *outside* a handler a `PhaseError` instead of a wrong line in
  the damage breakdown.
- Only `EARLY` and `FINAL` can veto, so the loop checks `ctx.vetoed` only after
  those — the 95% `NORMAL` case pays one slot load, not a property call. A veto
  also short-circuits the *second* half of a paired dispatch: an `on_hit` veto
  means `on_hit_taken` does not run.
- The dispatcher deliberately does **not** drain `ctx.pending_effects` or
  `close()` the context: one context is dispatched to two creatures, so the
  engine that owns the event does both, once, afterwards.
- **Measured on the CI-class runner**: ~0.3 µs per handler for the dispatch loop
  itself, but ~1.25 µs for one `ctx.damage.add(...)`, ~0.9 µs of which is
  `DamagePart`'s frozen-dataclass `__init__`. Fifteen on-hit handlers each
  adding one part is ~19 µs against a ~20 µs budget for a whole attack
  resolution. `w0i` owns that number; the cheap lever if it misses is the shape
  of `DamagePart` and `Modifier` (a `NamedTuple` constructs in ~0.38 µs, a plain
  slotted class in ~0.28 µs), not the dispatch design.

### What the docstrings argued, recorded here by `w1l`

- **`dispatch()` does not check that its context is the one the hook names.**
  The pairing is fixed at import by `source.py` and pinned by `w0f`'s contract
  test; re-checking it per dispatch costs something on every attack for a
  mistake that cannot survive one test run.

## w0g2 — spike substrate

- **Everything here is a first cut that a W1 task completes, never rewrites**
  (ROADMAP w0g2): `w1a` finishes `creature.py`/`stats.py`, `w1d` finishes
  `geometry.py`, `w1e` finishes `damage.py`. The reason they exist this early is
  that `w0i` is only a hostile spike if the machinery it stresses is real — a
  stub that answers `5` to every distance query measures nothing.
- **Distance is Chebyshev × 5 ft.** Each square is 5 feet and a diagonal step
  costs the same as an orthogonal one (XPHB battle-grid rules), so (0,0)→(3,3)
  is 15 ft. The DMG's 5-10-5 alternating diagonal is a *variant* and is
  deliberately not implemented: it is not the default, it makes distance depend
  on the order the steps were taken in, and every reported number would then be
  conditional on a rule nobody asked for.
- **A creature occupies one cell.** `Size` is on the stat block and geometry
  reads it nowhere; a Large creature's 2×2 square, and what that does to reach
  and to templates, is `w1d`'s. Exact for the Small/Medium combatants of W1–W3.
- **`route()` is greedy first, with a bounded search behind it.** DESIGN.md §
  APL settles the shape: movement is a decision, not a pathfinding problem — the
  APL picks a destination and the engine walks the shortest legal route, with no
  tactical pathing now or planned. The greedy diagonal walk *is* that shortest
  route in the open field and costs one step per cell, which is what keeps a
  per-turn movement query off `w0i`'s budget. It is not enough on its own: the
  first cut stopped the moment every axis-closing step was blocked, so a
  three-square wall of creatures left a melee build standing still — the "melee
  build that stands still and reports zero damage" DESIGN.md warns about,
  arriving through the pathing rather than through the APL. So a breadth-first
  search over the eight neighbours runs behind it, in a fixed neighbour order
  (ties between equal-length routes must not depend on a set's iteration
  history, or a seeded run stops reproducing), capped at `SEARCH_CELLS` because
  the grid is unbounded and an enclosed destination would otherwise search
  forever.
- **The greedy walk is trusted only when its length proves it optimal**, not
  whenever it arrives. A creature standing diagonally adjacent sends the
  sidesteps the long way round: the walk reaches the destination in three
  squares where two exist, which is a square of movement lost and a melee
  creature left one short of the target it chose. `len(walked)` against the
  Chebyshev distance is the test — one subtraction on a path that was already
  returning — and it took a randomised sweep against an independent BFS to find,
  because every hand-built fixture either arrives optimally or does not arrive.
- **A route that does not arrive is the partial walk, not an exception**, which
  is what a creature with movement and nowhere to go does. Callers tell the two
  apart with `walked and walked[-1] == destination`; a destination that is
  itself blocked *does* raise, because that is a selector that has already gone
  wrong rather than a fight condition. The route is the whole path regardless of
  movement budget: the turn loop truncates with `steps_within()`, because a
  creature that runs out of movement halfway has still crossed the cells it
  crossed and provoked on the way out of everyone's reach.
- **The greedy walk needs no visited set.** Every candidate step closes the axis
  it was chosen for, so that axis' distance strictly decreases until it is zero
  and the other takes over: the walk cannot cycle by construction, and a `seen`
  set would be untested defensive code standing where the real guarantee is.
- **`Creature.position` has no default.** Two creatures defaulted onto the same
  cell is a fight where every distance is zero and everything is in everyone's
  reach — the silence this design refuses, in exchange for one keyword at every
  construction site.
- **`StatBlock` is frozen and shared; `Creature` holds what changes.** One stat
  block serves the four identical dummies in an encounter. The three numbers
  nobody can guess — all six ability scores, hit points, AC — are **required**,
  because a defaulted 10 is a number nobody chose that silently changes every
  save, attack and hit made with it. Speed, size and level keep defaults, since
  30 feet, Medium and level 1 are what the rules themselves default to. The
  first cut refused a *partial* ability map while defaulting a missing one to
  six 10s, which is the same mistake wearing the argument against itself.
- **`level` is validated at construction**, not at the first read of
  `proficiency_bonus`: failing at the earliest moment the information exists is
  the whole of DESIGN.md's fourth load-bearing idea, and a level-21 stat block
  that raises a fight later blames whoever read it.
- **`armour_class` is a literal, and only until `w1a`.** DESIGN.md is emphatic
  that AC is derived from equipment and never typed into a build; there is
  nothing to derive it from before `Armour` exists, so the number sits on the
  stat block with the paragraph explaining why.
- **`Weapon.damage` is a `Dice` pool with no flat part.** The wielder's ability
  modifier reaches the damage as a `flat` `DamagePart` added by the attack, so
  the crit rule stays structural: whatever is on the weapon doubles, and the
  modifier cannot be smuggled into it. `GREATSWORD` is the one hardcoded weapon
  the project will ever have — `w2a` imports the 38 XPHB weapons as instances of
  the same class and the constant goes with the spike that needed it.
- **No `Creature.take_damage()`.** Hit points and temp HP are plain attributes
  and the arithmetic lives in `engine/damage.py`, because a method here would be
  a second place the resolution order could be written — and the second place is
  the one that gets it wrong.
- **`attach()` refuses a source owned by another creature.** `self.owner` inside
  every one of its handlers would be the wrong creature, which is the single
  thing hook `Scope` exists to make impossible.
- **`damage.py` is three functions for three different things**: `roll_damage()`
  turns a `DamageBag` into an amount per type (this is where a crit doubles dice
  and never flat, and where `damage_type=None` resolves to the attack's type —
  the last moment before the amounts stop being the attacker's); `mitigate()` is
  the *pure* resolution order over a `MitigationLedger`, so `w1e` can pin every
  step with a table of cases and no fight around it; `resolve_damage()` is the
  event — dispatch, apply, hit points.
- **Vulnerability before resistance is load-bearing arithmetic** — *overturned
  by `w1e`; see § w1e.* `(2n) // 2 == n` for every integer, so that order *is*
  the rule that resistance and vulnerability to the same type cancel, with no
  special case written. The reverse order loses a point on every odd number. The
  2024 text orders resistance first regardless, and losing that point is the
  book's answer.
- **Two steps are rulings, not quotations** — argued inline in `damage.py` at
  the time, and since PR #25 argued in § w1e with `damage.py` pointing at it:
  flat reductions apply *after* resistance,
  and halvings apply *after* the flat reductions. Each changes every number a
  build with Heavy Armor Master or Uncanny Dodge reports. `w1e` owned confirming
  them against the 2024 text and **found the first one wrong** — adjustments
  precede Resistance — while the second survives inside the adjustment step it
  moved into. § w1e has both arguments in their final form.
- **Reductions and halvings act on the total, not per type** — Heavy Armor
  Master reduces *the damage*, not the fire part of it — which is why
  `Mitigated` carries both the per-type picture after the typed steps and the
  one total after the untyped ones. *`w1e` inverted this*: with the untyped
  steps first, the total has to be spread back over the types in proportion, and
  the two numbers agree from there on.
- **A veto on `on_incoming_damage` means zero damage**, checked in
  `resolve_damage()` rather than modelled as one more kind of mitigation: the
  Chain of Responsibility element is about whether the event happens at all.
- **`on_damage_taken` does not fire when nothing landed.** A creature immune to
  the only type in the hit, or whose reductions ate all of it, has taken no
  damage, and the rules read "when you take damage" — the concentration check is
  the case that decides it. Firing with a zero would put that condition inside
  every handler ever written for the hook. A hit absorbed entirely by temporary
  hit points *does* fire: those hit points are gone.
- **Halvings stack where resistances do not.** `_resist` is a set because the
  rules say multiple instances of resistance count once; `_halvings` is a list
  because no rule says the same of two features that halve, and Uncanny Dodge on
  top of Rage quartering a hit is the known-correct answer. *`w1e` confirmed it*:
  the "counts once" clause names Resistance, and a halving is not Resistance.
- **A reduction's dice come out of the caller's `rng`**, after the attacker's
  damage dice in the same stream, so `w1f` must hand `mitigate()` the generator
  the attack is using. A second generator reproduces a different fight from the
  same archived seed, which is a reproducibility break with no error anywhere.
- **A queued effect raises rather than being dropped.** Nothing drains
  `ctx.pending_effects` until `EffectStore` (`w1c`), and a handler whose whole
  point was silently discarded is the failure mode this design refuses
  everywhere else. `_refuse_pending()` is `w1c`'s to delete, not the next
  agent's to trip over.
- **`on_reduced_to_zero` does not fire here.** Dying — death saves, stabilising,
  and the hook Relentless Endurance attaches to — is `w1j`'s whole task. Until
  then hit points clamp at 0 and `Creature.is_alive` is hit points only.
- **`w0f`'s protocol debt is paid here**: the contract tests assert that the real
  `Creature`, `Weapon` and `Cell` satisfy the narrow `Combatant` / `Weapon` /
  `Cell` protocols `hooks/contexts.py` declares, which is what lets those
  protocols stay narrow instead of growing into a second domain model. `w1a`
  still owes the same for `Economy`, `w2f` for `Gate`.

### What the docstrings argued, recorded here by `w1l`

- **`route()`'s search is breadth-first, not A\***: the frontier is capped at a
  few hundred cells, where the heuristic buys less than the branch it costs, and
  a queue with no priority is one fewer thing to get subtly wrong on a path a
  fight walks every round.
- **`route()`'s blocked cells may be a plain `set`**: the turn loop builds one per
  move out of who is standing where, and copying it into a `frozenset` per query
  would be an allocation on the measured path.

## w0h — walking skeleton

> **Superseded in part by `w1f`.** The attack sequence described below moved to
> `engine/attack.py` and `attack_once()` is gone (debt #6); what is left in
> `tools/skeleton.py` is the two builds and the fight loop. The bullets are
> w0h's reasoning as it stood, and three of them `w1f` re-decided: the crit
> rule now asks the AC before calling a 19 a critical hit, unconditional
> proficiency is debt #25 rather than a settled choice, and the reach check
> reads the weapon the attack is made with. Read § w1f for what the pipeline
> does now.

- **The attack sequence in `tools/skeleton.py` is not `engine/attack.py`.**
  `w1f` has not landed, so the seven attack hooks and the three damage ones are
  sequenced by hand here, over the real `Dispatcher` and the real
  `engine/damage.py` — nothing about *how* an attack is put together is meant
  to survive `w1f`; what is meant to survive is the proof that the substrate
  those hooks run on works end to end before 25 more W0/W1 tasks are built on
  top of it unexercised (ROADMAP § The critical path).
- **Featureless means zero `HookSource`s, not a stub creature.** Both
  combatants are the real `Creature`/`StatBlock` from `w0g2`; what is absent is
  anything attached to their dispatchers. That is what makes this a proof that
  the Null Object ending of the hook system is cheap (one failed dict lookup
  per hook, ten times an attack) rather than a proof about a mock.
- **A natural 1 misses and a natural 20 crits, unconditionally, ahead of any
  AC comparison** — the ordinary 5e rule, checked in that order in
  `attack_once()` because a natural 1 that also fails the AC check is not
  evidence the unconditional rule fired at all. The regression test for it
  therefore builds a defender whose AC the total would otherwise beat.
- **Proficiency is unconditional.** There is no proficiency system yet (that is
  `w1a`'s), and a level-5 fighter swinging its own weapon is proficient with it
  in every build this project will ever run, so `attack_once()` simply adds
  `attacker.proficiency_bonus` rather than inventing a flag with one caller.
- **`in_reach()` gates the attack.** Not asked for by ROADMAP w0h in so many
  words, but the two creatures the skeleton builds have real positions on a
  real grid, and an attack that never checked them would be exercising
  `core/geometry.py`'s type signatures without exercising the query itself —
  the same gap w0g2's own docstring warns a stub distance query leaves. `w1f`
  owns the real version of this check, alongside reach from a Reach weapon and
  from a Large creature's square.
- **`run_fight()` takes a plain callback, not a formatter.** `main()` passes one
  that prints; the contract tests pass none. Splitting it this way keeps the
  reproducibility test (`PcgRng(seed)` twice, same round count) free of
  `capsys`, and keeps the print format free to change without touching the one
  thing about a fight this file promises: that it is deterministic.
- **The safety cap is 50 rounds, not a loop-detection heuristic.** A level-5
  fighter vs. an AC-15, 40-hp dummy dies in single digits on realistic dice; 50
  rounds without a kill is this script's own bug, not an unlucky streak worth
  simulating further. `w1f`'s real turn loop owns actual termination
  conditions (both sides down, a round limit from the build config).

Sources: DESIGN.md § The closed hook list, § Structural prevention over
testing; XPHB (2024) "Making an Attack" (natural 1/20); ROADMAP § The critical
path, w0g2, w0h, w1f.

## w0i — the pessimistic performance spike (M0)

**Verdict: the gate fired, the architecture was revised, and the budget was
revised with it — 50,000 attack resolutions/sec/core became 30,000, against a
measured ~31,500.** *Superseded as the current measurement by § w1k: with W1's
effects, pools and sweeps wired in, the same configuration runs at 0.703 of this
section's tree, ~22.1k projected — the budget missed, not met.* The spike first ran at 17,231. Measured on Windows 11,
CPython 3.11.14, one core, median of five runs of a thousand encounters after a
warmup. `w0i` is a stop-and-revise gate, so both revisions happened here rather
than in W4; what follows is what the spike is, what each change bought, and why
the last 18k was not worth what it would have cost.

### What the spike is, and why each part of it

`tools/spike.py` assembles it, `tools/spike_features.py` holds the twenty-five
sources, `tools/spike_apl.py` the hand-compiled policy, and
`tests/bench/test_spike.py` is the contract that keeps all three hostile. The
shape is DESIGN.md § The spike must be pessimistic, item by item: 25 attached
`HookSource`s with 15 on `on_hit`; an 8-condition APL with a `target:` selector
and a `move:` clause, three of whose entries are `gate:` answers given *inside*
an attack; real routes over a real blocked-cell set; both directions of the
attack, because four of the twenty-five listen on the victim's side.

- **The rate is total encounter time divided by attack resolutions**, so the
  turn loop, the APL, the movement and the per-encounter reset are all loaded
  onto the attack count. That is the same denominator DESIGN.md § Performance
  uses to reach 4M resolutions per build comparison, and the alternative —
  timing `attack_once()` alone — is the inner-loop benchmark that section warns
  about.
- **The one stand-in is the APL compiler**, as ROADMAP w0i allows. Its
  conditions are the callables `w2e` will emit over the same namespace-proxy
  shape, including the weak references DESIGN.md § Condition language
  specifies; `w2e` re-runs this benchmark and must come in at or under the
  number above.
- **`spawn` worker startup is measured apart: 0.167 s per worker** — a fresh
  interpreter, a fresh import of the package, and every character rebuilt.
  `compare --sweep dummy.ac=10:22` pays that thirteen times, which is two
  seconds of pure startup before any dice are rolled.
- **The startup measurement launches a subprocess rather than a
  `multiprocessing.Pool`.** `spawn` brings a worker up by re-importing the
  parent's `__main__`, so a pool started from a script without a main guard —
  or from inside a test runner, whose `__main__` is the runner — re-runs that
  module in every worker. This was not theoretical: the first version of the
  measurement fork-bombed the machine it was measuring.
- **What the spike understates**: effects (`w1c`) and resources (`w1b`) do not
  exist, so there is no per-boundary expiry sweep and no pool arithmetic. The
  per-round cost will grow in W1. What it does *not* understate is the
  per-attack cost, which is where the budget is spent.
- **What it would flatter, and how that is guarded**: a benchmark whose riders
  all skip never builds a damage bag or spends a budget.
  `test_the_riders_that_should_land_do_land` names eleven handlers that must
  have applied at least once, read off the no-op detector's own counter, and
  the fixture set was corrected twice when that test found conditions which
  could never hold in this build.
- **The turn loop charges the XPHB action costs, and review found out why that
  matters.** `_TURN_COSTS` gives Rage, Second Wind and Healing Word a Bonus
  Action and the Attack action an Action, and `_offered()` filters the list to
  what the economy can still pay. An earlier version charged all four an Action,
  which interacted badly with the entry order: `second_wind` sits above `attack`
  and its `if:` is `self.hp_pct < 0.5`, so the first turn the hero dropped under
  half it spent its Action on Second Wind and — since nothing in the spike heals
  — stayed under half and never swung again for the rest of that encounter.
  Measured before the fix: it fired in about 0.4% of encounters, almost always
  on the last round, costing **21 of 30,000 resolutions a run (0.07%)**. That is
  an order of magnitude under the 0.2% run-to-run spread, so the *rate* was
  never in question. What was in question is the encounter's shape: 1 seed in 60
  resolved something other than 30 attacks, and 3 in 60 made `measure(5, 1)`
  return something other than 150 — so the exact-integer assertions in
  `tests/bench/test_spike.py` were facts about seed 0 rather than about the
  configuration. They are now invariants: 12,000 encounters across 60 seeds all
  resolve exactly 30, `test_every_encounter_resolves_the_same_number_of_attacks`
  holds the line on six of them, and
  `test_a_wounded_hero_takes_second_wind_and_still_swings` checks the mechanism
  directly without waiting on the dice. **A benchmark whose unit of work depends
  on the dice cannot have exact-integer assertions written against it**, which
  is the general lesson and the reason this was worth fixing for 0.07%.

### The revision, and what each step bought

Measured on the pooled configuration, in order. Nothing here changed a result:
`test_pooling_contexts_does_not_change_the_fight` passes, as do the 400 tests
that existed before. The only two that changed are the `reopen()` contract
tests, which now get their guarantee from the interpreter and assert
`TypeError` where they asserted `AttributeError`.

| Step | rate | why it was there |
|---|---|---|
| as designed | 17,231 | pooling was *slower* than allocating |
| `Dice.parse` memoised | ~18,200 | a feature writes `dice="6d6"` in a handler body, so the regex ran 2.5x per resolution |
| dispatch loop: `bound.guarded`, stamp written into the frame | ~19,200 | three tests and a method call per handler, twenty-odd handlers per attack |
| `DamageBag.add` / `ModifierBag.add` fast paths | ~20,300 | six contributions per hit, each paying a call to resolve provenance |
| `PcgRng.roll` inlined, thresholds memoised | ~20,600 | eight draws per resolution |
| **`reopen()` compiled per context class** | 26,145 | the pooling lever, finally positive |
| the two damage contexts pooled too | 27,977 | a hit allocates two inside `resolve_damage` |
| dispatch tables hoisted, `roll_damage` tightened | 28,918 | nine dispatches per resolution went through a delegating method |
| **`PcgRng` replaced by `MersenneRng`** | ~31,500 | PCG32's 64-bit arithmetic in Python big-ints, eight draws per resolution |

The load-bearing one is the sixth. **`reopen()`'s validation cost more per call
than constructing the context from scratch** — a set difference and a
comprehension over the field list — so DESIGN.md § Levers' "contexts reset and
reused per attack" was a lever that did not work. Compiling `reopen()` per
context class, with the fields as keyword-only parameters, gets the same two
guarantees (every field named, no field invented) from Python's own argument
binding for nothing, and turns a 1.8 µs rebind into a 0.45 µs one. It is the
technique `dataclasses` uses for `__init__`, for the same reason and in the
same place: once, at class creation.

### Why 50k is not reachable by tuning

The remaining time is spread thin: ~15% handler bodies, ~11% the attack
sequence's own glue, ~10% the dispatch loop, ~7% the RNG, ~7% the damage
pipeline, the rest in ones and twos. There is no hotspot left worth 1.7x. A
floor calculation agrees: at the measured cost of a Python call in this
interpreter, one resolution's *irreducible* work — nine dispatches, ~12 handler
calls, six context rebinds, six `DamagePart`s, eight die rolls and the damage
arithmetic — comes to roughly 20 µs, which is the budget exactly. **50k was set
at the theoretical limit of this object model in CPython, with no headroom**,
and the design's own richness — a Parameter Object per hook, automatic
provenance per contribution, a frozen value per damage part — is what fills it.

### The generator, and what it cost to swap

The last row of that table is the one that gave something up. `core/rng.py`
argued PCG32 by name and § w0c pinned it against O'Neill's reference
implementation — "a generator we own the exact output of", checkable against an
oracle outside this repository. `MersenneRng` draws its words from
`random.Random.getrandbits(32)` instead, and keeps the rejection-sampling face
mapping, so what the project still owns is the half of the stream between a
32-bit word and a die face.

What that buys is 10%. What it costs is precise and worth stating plainly: the
reproducibility of an archived seed now rests on CPython's MT seeding routine
(`init_by_array`) rather than on fifteen lines of arithmetic in this repository.
That is a documented, stable interface and not a wild bet — but it is not ours,
and `test_the_stream_is_pinned_to_the_word_source` says so where a future reader
will find it. The `Rng` protocol is what keeps the door open: putting PCG32 back
is a one-class change, and this file's history has it.

`stream` went with it. `random.Random` has no sequence selector, and the
parameter was already vestigial — separation between iterations comes from
`mix()`, which is what DESIGN.md § Performance specifies and what the
reproducibility contract is stated in terms of.

### The lever that was not taken

**The object model.** Collapsing an attack's six contexts into one, or dropping
per-part provenance, would buy real time and would cost the authoring
properties the whole project leans on — one hook, one Parameter Object;
`parts_by_source` in a golden; the no-op detector; the trace. Those are what
make ~630 agent-written features safe to accept, and they are not a trade worth
making for a factor the hardware gives back by running eight iterations at
once.

**What the gap actually costs**: 4M resolutions is 143 s/core rather than 80,
and the simulator is embarrassingly parallel across iterations, so a build
comparison on eight cores is ~18 seconds instead of ~10. That is the whole
practical consequence, and it is why the open question below is a question
about the budget rather than about the architecture.

### The budget, revised once

**30,000**, in `BUDGET_PER_SECOND`, DESIGN.md § Performance, ROADMAP w0i and the
M0 gate. It is the measured ~31,500 with the run-to-run spread taken off, and
the revision is recorded in all four places rather than quietly applied in one.

Lowering it a second time is the edit that must not be made quietly: a budget
that follows the measurement down is not a budget, and DESIGN.md § The benchmark
gate is explicit that performance decays one feature at a time. `w2e` re-runs
this benchmark when the real APL compiler lands and must come in at or under
this number; `w3i` turns it into a CI gate against a same-run baseline, which is
the form that survives a shared runner.

**How much work a timed run must do.** At 200 encounters the same machine
returned 29.4k, 30.6k and 32.1k on three consecutive runs — a 9% spread, wide
enough to hide the regression a gate exists to catch. At 1,000 (about a second
per repeat) the spread is 0.2%. That is why `measure()` defaults to a thousand,
and `w3i` should treat it as a floor rather than a number to trim when the suite
feels slow.

### Findings for later waves

Four things the spike found that are somebody else's to fix, recorded so they
are not rediscovered:

- **`Creature` needed `__weakref__`.** A slotted class cannot be the referent
  of a weak reference, and DESIGN.md § Condition language builds the APL's
  proxies over weak references to live state. One pointer per creature, nothing
  on the hot path.
- **`Dispatcher.bind()` exists now**, because the constructor could not do it:
  the APL's namespace is built over the creature, the creature owns the
  dispatcher, so the gate does not exist when the dispatcher is made. The build
  loader (w2f) calls it once; rebinding raises.
- **The `Combatant` and `Weapon` protocols are too narrow for real features.**
  No `on_hit` handler can read the defender's hit points or ask whether the
  weapon is Heavy — `hooks/contexts.py` gives them `name` and
  `initiative`. The fixtures work around it and say so in place. `w1a`
  and `w1f` own widening them, and the W3 paper pass (`w3e`) should confirm the
  shape before ~400 features are written against it.
- **Derived stats are recomputed per attack.** `proficiency_bonus` walks the
  XPHB table and `modifier()` divides, three times per resolution, because
  `w1a`'s derived-stat cache does not exist yet. Worth ~1.5%, and already on
  `w1a`'s list — but it means the number above is measured against a creature
  doing slightly more work than the finished one will.

### What the review of the revision caught

Three things, all of them consequences of the revision above rather than of the
spike, fixed in the same branch:

- **Compiling `reopen()` per class silently widened the blast radius of
  forgetting `@_context`.** `Context.reopen`'s raising body was written as the
  guard for a class that escaped the decorator, but `Context` is itself
  decorated, so that body was overwritten and never ran: an undecorated
  subclass inherited the base's *compiled* zero-parameter `reopen()`, which
  resets the frame and the pending queue and leaves the subclass's own fields
  holding the previous event's values — a pooled attack on the previous target,
  with no error anywhere. `Context.__init_subclass__` now installs the raising
  body on every subclass before the decorator runs, so the class that skipped
  the decorator is the one left holding it. Class-creation time only; nothing
  on the hot path.
- **`DamagePart`'s docstring claimed `on_crit()` was the only place the
  doubling happens**, which stopped being true when `roll_damage` inlined
  `dice.doubled()` to avoid allocating a doubled part per contribution per
  crit. The flagship structural invariant is not one to document by a sentence
  that is no longer true; both sides now say which caller is which and why.
- **`mitigate()`'s `untouched` fast path skipped the floor-at-zero clamp.** The
  shortcut is the identity for every step the ledger drives, but the clamp is
  not one of those — `DamagePart.flat` is a signed `int` and nothing rejects a
  negative one, so a contribution that subtracts more than the hit deals would
  arrive at `resolve_damage` as negative damage, which is temporary hit points
  granted by a sword. One comparison, no measurable cost (31,452/sec after).

### What the review of the spike caught

Both findings are about the same handler, and together they are the failure M0
exists to catch, caught late: the one fixture that pays for the dispatcher's
two expensive escape valves was never actually running.

- **The victim's side of an attack never bound `trigger`.** `_enemy_turns()`
  called `attack_once()` without one, and `attack_once()` guards every bind
  with `if trigger is not None` — so the hero's only gate on that side, Uncanny
  Dodge's `trigger.damage_estimate >= self.hp * 0.25`, was answered from the
  estimate left over from the hero's own last swing. The two are not close: the
  hero's bag carries Sneak Attack and the smite and offered 63 on the first
  round of a fresh run, while the most an enemy can put on the table is 25. The
  hero's trigger now travels with the enemies' attacks, and
  `test_the_victims_gate_is_asked_about_the_swing_that_is_landing` pins it on
  exactly that size difference rather than on a recorded number.
- **With the hero at 400 hp the gate could not answer yes at all**, so the
  reaction was never spent, `can_spend()` never denied, and `ctx.halve()` was
  never on the measured path — while three docstrings claimed otherwise. The
  tension is structural and worth stating so it is not undone: **a
  fraction-of-current-hp reaction gate and a pool sized so the hero cannot drop
  are the same knob pulled in opposite directions.** Losing a quarter of your
  hit points to one hit and taking six hits an encounter cannot both be true of
  a creature that lives, unless the hits are spread — the gate has to ride the
  tail of the damage distribution, not its mean.

  Of the two, the pool is the benchmark artifact and the gate is quoted
  verbatim from DESIGN.md § APL, so the pool gave way: **70 hp against a 2d6
  maul** rather than 400 against a 1d6 scimitar. The entry then fires about
  0.4 times an encounter, and across 2,060 encounters on six seeds the hero
  never fell below a third of its maximum. Re-measured after the change:
  **31,674/sec**, inside the 0.2% run-to-run spread of the number the revision
  landed on, so the budget is untouched.

Beside those, five pieces of stale prose: the `once_per` count (three handlers,
not two), `UncannyDodge` claiming all three valves when it carries no ledger,
`SneakAttack` documented as reading advantage when it reads the rage flag,
`BrutalStrike` testing for a `MISS` that `on_hit` cannot deliver, and a comment
in `test_rng.py` still describing PCG32's seeding. Fixture prose drifting from
fixture behaviour is how a benchmark ends up trusted for something it does not
measure, which is the whole subject of this section.

Sources: DESIGN.md § Performance, § The spike must be pessimistic, § Levers,
§ The benchmark gate, § Condition language; ROADMAP w0i, w1a, w1f, w2e, w3i.

### What the docstrings argued, recorded here by `w1l`

- **`DamagePart.on_crit()` constructs a new part** rather than calling
  `dataclasses.replace()`: it runs once per contribution on every critical hit,
  and `replace` reads the field list and builds a keyword dict to do what four
  positional arguments do.
- **`tools/spike_features.py`'s mix: most handlers skip and a few apply**, as a
  real martial's `on_hit` list is mostly riders whose conditions are unmet. A
  benchmark where every handler applies measures `DamageBag.add()` and calls it
  dispatch; one where none applies never pays for `once_per` or the economy —
  both wrong in the flattering direction. Each valve-carrying handler must
  *apply* at least once, because a gate that always answers no buys the cheap
  half of the valve and none of what it guards.
- **`tools/spike_apl.py`** resolves `self.slots.highest` to one attribute rather
  than a `slots` sub-proxy, which would construct an object per evaluation; and
  `trigger.*` is bound by the engine rather than scraped off the context, which
  would be an `isinstance` chain on the hottest path.

## The W0 plan review — what M0 changed in the plan

Not a task. W0 is complete and M0 is met, so `ROADMAP.md` and `DESIGN.md` were
re-read against what the wave measured rather than against what it assumed. The
findings are recorded here so the *reasoning* survives even though the documents
now simply state the conclusions.

**The wave's own record was in good shape and this pass changed very little of
it.** Every finding below was already written down somewhere in the code or in
this file — usually in the module docstring of the file that owes the debt. What
none of them had was a home in the plan. That distinction is the whole content
of this review: a paragraph explaining a stand-in ages into a paragraph
describing the code, and the reader who needed to act on it is the one who never
opens that file.

### The one structural change: `w1k`

`w0i` measured ~31,500 against a budget of 30,000 and states in its own record
that what the spike understates is the per-round cost, "because effects (`w1c`)
and resources (`w1b`) do not exist, so there is no per-boundary expiry sweep and
no pool arithmetic". W1 is the wave that builds both. The next task in the plan
that re-measured anything was `w2e`, twenty tasks downstream.

Five percent of headroom, twenty tasks, and a known-missing cost that lands in
the very next wave is not a gap the M0 gate can be said to have covered. So
`w1k` re-runs the spike at the end of W1 with the fixtures' hand-built effect
and resource stand-ins replaced by the real ones. It is the same argument `w0i`
made for the APL compiler, applied to the two stand-ins it named itself: **a
stand-in a later task has to beat is a budget; a stand-in nobody re-measures is
a stub.** That sentence is now sequencing principle 7 in `ROADMAP.md`, because
W0 produced sixteen more stand-ins after writing it.

### The debt register, and why a table rather than more prose

Seventeen deliberate first cuts and deferred obligations came out of W0. Every one
is explained where it lives, and the explanations are good — `_refuse_pending()`
raises with a sentence naming `w1c`, `stats.py`'s docstring says why
`armour_class` is a literal and until when. The problem is discovery, not
documentation: an agent picking up `w1c` reads the `w1c` row of `ROADMAP.md`,
not the docstring of a function in a file it may have no reason to open.

So each debt now appears twice: once in `ROADMAP.md` § The W0 debt register, as
an index with the task that retires it and what it costs if nobody does, and
once in that task's **Done when** cell, which is the sentence the agent actually
reads. The register is the map; the done-when is the instruction.

Two of the seventeen are worth naming here because they are the ones that would
have cost the most:

- **`skeleton.attack_once()` becomes a second attack order the moment
  `engine/attack.py` exists** — and `tools/spike.py` imports it. Left alone,
  the benchmark that defends the performance budget, that `w2e` must beat and
  that `w3i` turns into a CI gate would go on measuring a hand-sequenced attack
  the project does not ship. The project's hardest structural rule is that the
  damage order is written in exactly one place; the attack order has the same
  property and had no rule protecting it. `w1f` retires it.
- **The `Combatant` and `Weapon` protocols are too narrow to write a real
  feature against.** `w0i` found this and worked around it in two fixtures with
  a paragraph each. No `on_hit` handler can read the defender's hit points or
  ask whether the weapon is Heavy — which is Great Weapon Master, every
  mastery, and every bloodied-target rider in the game. `w1a` and `w1f` widen
  them, `w3e` confirms the shape before ~400 features are written through it,
  and `w3f` fixes a structural gap if the pass finds one. Those two sub-items
  are the only W1 work that touches `hooks/contexts.py`, so they are solo inside
  otherwise delegable tasks.

### Three lessons that generalise past their tasks

Each was learned once in W0 at some cost, and each has an obvious later victim
that the plan did not previously warn:

1. **A benchmark must witness its own fixtures** (`w3i`). The spike ran for a
   while with its only gated reaction never firing, because the hero's hit point
   pool was sized so the gate's condition could not hold. The rate was fine
   throughout. The cheapest way to speed up a benchmark is to stop a rider
   firing, so a gate watching only the rate cannot tell a fix from a fixture
   that broke.
2. **A harness with exact-integer assertions must fix its unit of work**
   (`w3a`). The spike's counts were facts about seed 0. The fix was an invariant
   — a configuration resolving the same number of attacks whatever the dice do —
   not a bigger sample, and it is the harness's job rather than each author's.
3. **An optimisation that skips a step must prove every skipped step was the
   identity** (DESIGN.md § Structural prevention). Two of `w0i`'s three review
   findings had exactly that shape. A structural guarantee is only as strong as
   the fastest path around it.

### The turn-loop finding, which is a design note and not a bug

`w0i` charged an Action for what XPHB gives a Bonus Action, and the entry sat
above `attack` with an `if:` that its own effect did not clear — so the creature
bought the buff once and stopped attacking for the rest of the encounter. It
cost 0.07% of the rate. **That is why it is worth recording: nothing watching
the rate could ever have found it**, and it was caught only because the
exact-integer assertions moved when the seeds changed.

Two consequences are now in the plan. `w2c` charges real action costs and
filters offers to what the economy can pay, which is correctness rather than
policy. And `w2g`'s `SimResult` reports actions and attack resolutions per
round, so a policy that starves itself shows up as a count rather than as a
disappointing average — the same failure DESIGN.md § APL already warns about for
a melee build that stands still, arriving through the economy instead of the
grid.

### Stale statements corrected

- `ROADMAP.md` w0c named `PcgRng` as the production generator; `w0i` replaced it
  with `MersenneRng`. The row now names both and which superseded which.
- This file's § w0a listed the later CI gates against the wrong task ids
  (frozen-registry diff as `w3b`, benchmark regression as `w3c`, stale docs as
  `w3i`). The registry freeze is `w3f`'s, after the paper pass; the benchmark
  gate is `w3i`'s; stale generated docs are `w3c`'s.
- `core/timeline.py`'s `tiebreak` docstring justified `2**32` as the widest die
  `PcgRng.roll` can serve. Still true of `MersenneRng` — one 32-bit word per
  face — but by the old generator's name.
- DESIGN.md § Levers listed "contexts reset and reused per attack" without the
  finding that makes it true: the general `reopen()` was *slower* than
  allocating, and only the per-class compiled one is a win. A later reader
  simplifying that generated code back to a general implementation would re-take
  a lever that does not work, which is precisely the re-litigation this file
  exists to prevent.
- DESIGN.md § Biggest risks still listed "the performance spike passes on a
  stub" as risk 1. It fired, the mitigation worked, and it is closed. Its
  successor — the headroom eroding between M0 and the gate that guards it — is
  a different risk with different mitigations, and pretending it is the same one
  would leave the register describing a danger that is already behind us.

Sources: `docs/decisions.md` § w0c, § w0d, § w0f, § w0g, § w0g2, § w0h, § w0i;
DESIGN.md § Performance, § The spike must be pessimistic, § Levers, § The
benchmark gate, § APL, § Structural prevention over testing, § Biggest risks;
ROADMAP § Sequencing principles, § The W0 debt register, w1a–w1k, w2c, w2e–w2g,
w3a, w3e, w3f, w3i, w5a.
## w0g3 — the movement observer

`engine/triggers.py`, the audience half of the opportunity attack, and
`Dispatcher.responsive()` underneath it. The task was set in chat: *"make sure
the opportunity attacks are handled efficiently with an observer strategy where
all enemies in the room are notified on every 5 ft move action what the position
is and where the designated square is of that move. they then decide if they
want to use their reaction. we should also have a reaction apl."*

### Why this is in W0 at all

`w2c` owns the turn loop, opportunity attacks and the trigger audience, and W2
has not started. What moved forward is the audience and nothing else, on the
`w0g2` precedent: a spike that walks a grid but fires no trigger is a stub of
the most flattering kind, because the distance queries are paid for and the
provocation they exist to produce costs nothing. The same sentence that pulled
`core/geometry.py` into W0 pulls this in behind it. What deliberately did **not**
move is the opportunity attack itself — it is a Command, Commands are `w2b`'s,
and DESIGN.md § Module layout draws that line for the reason it is worth
keeping: *what can be done* versus *when you are asked*.

### An observer, but not a broadcast

The request as put is O(combatants x squares): everybody hears about every step.
That is the pub-sub bus DESIGN.md rejects, priced per square. What is
implemented has the same semantics and a different cost, and the reason it is
allowed to is that every filter is on the *offer* rather than on the answer — a
bystander is dropped only where it provably could not have acted:

1. **Nothing attached to `on_leave_reach`.** One dict lookup on the creature's
   own dispatch table. In a fight where one creature owns an opportunity attack,
   this alone takes an audience of twenty down to one.
2. **Every handler it has costs a reaction it has already spent.** Also asked of
   the dispatcher, because the dispatcher is what owns the economy.
3. **Further from the mover than its own reach plus the length of the route.**
   A step is one square in Chebyshev whatever its direction, so no square of an
   n-square route is more than 5n feet from where it started; a creature beyond
   `reach + 5n` can never have the mover in reach and so can never be left.

Filters 1 and 2 are `Dispatcher.responsive(spec)`, added for this. It is
deliberately a **conservative over-approximation**: it may answer True where a
dispatch would run nothing (one wasted dispatch) and never False where one would
run something (a silently skipped reaction). That is why it asks about `costs`
and not about `gate` or `once_per` — the gate is the policy question, needs a
context that does not exist yet, and is the expensive one of the dispatcher's
three; a spent `once_per` would be exact but buys a ledger lookup per handler
for a case the reaction cost already covers.

What falls out is broad phase once per move, narrow phase once per square per
survivor. When the broad phase comes back empty — most moves in most fights —
`watch_movement()` returns `None` rather than an empty watch, which is the
caller's licence to assign the destination in one statement and pay nothing per
square. An empty **Null Object** would have cost a call and a loop over nothing
on the one path whose whole claim is that it is free.

### Two orderings that are not free to get wrong

**The offer is made from the square being left.** XPHB puts the reaction right
before the creature leaves your reach, so `walk_provoking()` offers, then
assigns the position — and `LeaveReachContext.origin` is where the mover is
standing while the attack resolves. Resolve it a square late and a 5-foot reach
finds the mover out of range about half the time, on a route that provoked
correctly. This is why the stepping loop lives in `engine/triggers.py` next to
the offer rather than at each call site: it is one rule, and a second copy of it
is an off-by-one square nothing would catch.

**Two watchers left by the same step are asked in initiative order**, sorted
once per move rather than per square. Any order produces legal D&D; only a
stated one produces the same fight twice from the same seed, and determinism is
what `trace`, the goldens and every regression diff stand on.

### Measured, not asserted

The efficiency claim is checked as a **count**, in `tests/contract/test_triggers.py`:
twenty combatants, one of them owning a movement observer, a six-square move —
eight grid queries, being two broad-phase questions for the creature that got
past the dict lookup plus one per square for the same creature. A broadcast is
120. The other nineteen never reach the geometry. A wall-clock assertion of the
same claim on a shared runner fires on noise and is deleted within a month
(DESIGN.md § The benchmark gate), so there isn't one.

The spike's `_step()` now moves creatures through `walk_provoking()`, so the
audience computation is inside the M0 measurement. Nothing in the spike owns an
`on_leave_reach` handler, so what is measured there is the case the design
claims is free. Measured **A/B in one session**, which is the only comparison
this container supports: three baseline runs returned 26.5k / 26.6k / 26.6k and
three with the observer wired in returned 26.6k / 25.8k / 26.6k — the same
number. The fast path costs, per move, one dict lookup per combatant and a
`None`.

**That container is not the one M0 was measured on**, and the gap is not small:
it misses the 30k budget with the observer removed entirely, and the same
baseline measured 22.0k earlier the same day under different load. So these are
a *delta* and nothing else — an absolute figure from here is worthless, and
re-running the gate for real belongs on the machine § w0i quotes. Two sessions'
numbers are not comparable; only two runs in one session are.
`BUDGET_PER_SECOND` was not touched, and the one edit `tools/spike.py` warns
must never be made quietly was not made.

A configuration in which the offers actually fire is `w2c`'s, and its acceptance
criterion says so — not out of caution but because an opportunity attack made by
the spike's featureless enemies would be a *cheap* attack resolution added to the
numerator of a rate quoted in attack resolutions per second. It would raise the
reported number by making the average resolution less like a real one, which is
the exact failure DESIGN.md § The spike must be pessimistic exists to prevent.

### The reaction APL

There is no second list, and the chat request for one is answered by pointing at
what was already there: DESIGN.md § APL's unifying idea is that a turn action, a
reaction and a mid-attack rider are all the same question, and the dispatcher
already asks it — a handler declaring
`@hook("on_leave_reach", costs=ActionCost.REACTION, gate="attack.opportunity_attack")`
gets its economy checked and then its owner's action list asked, and the
reaction is taken only if it answered `APPLIED`. So the opportunity attack needs
no engine support to be a policy decision; it needs an audience, which is what
this task built. What was added is the contract: DESIGN.md § Reactions in the
APL, and `w2e`'s acceptance criteria.

One consequence is worth naming because it will look like a bug in a report
before it looks like a decision: **unmentioned is OFF applies to opportunity
attacks**, so a melee build whose list never claims one never swings at a
runner. That is the existing Null Object default and it was not carved out for
this case. The alternative — a free attack taken by default — silently spends a
reaction slot contested by Shield, Counterspell and Uncanny Dodge, and would
change the numbers of every build that already had a reaction entry on the day
opportunity attacks landed. Movement stays the one exception to OFF-by-default,
because a melee build that stands still reports *zero* damage, which is a
different order of wrong from one that declines a free swing.

### Two things left loud rather than guessed

`hooks/dispatch.py` deliberately does not drain `ctx.pending_effects` — the
engine that owns the event must, and for this one that is `w2c`'s turn loop.
There are no effects to queue until `w1c`, so rather than write a drain against
a class that does not exist, `_offer()` raises `EngineAssemblyError` if a handler
queues one. A silently dropped 2024 Sentinel is a wrong number nobody would ever
chase to this file.

**Entering** reach — which is what 2024 Polearm Master reacts to — has no hook.
The registry is closed at 39 and this was not the task to open it: a hook
addition is a deliberate batched core change, and one added on the way past
while implementing something else is exactly the drift the freeze exists to
stop. It is recorded here as a genuine gap for `w3e`'s paper pass to find and
`w3f`'s batch to close.

### And one left quiet, which is worse

The quoted rule is "a creature **you can see** leaves your reach", and there is
no visibility gate anywhere in this file. That was exact when this was
written — nothing in the project was Blinded or Invisible — and it is the debt
most likely to be forgotten precisely because it cost nothing yet. It has since
stopped being exact: `w1h` landed both conditions, and the gate now has
something to be wrong about (§ w1h, debt #39).
The review of this change caught it, and the answer was not to invent a
visibility model against conditions that do not exist but to put it where the
other four debts live: row 21 of ROADMAP.md § The W0 debt register, retired by
`w2c` once `w1h` gives it something to ask.

All five of this task's debts are rows 18-22 of that register, which post-dates
the first draft of this section. The register is the record; the module docstring
points at it.

### Reach is asked through `in_reach()`, not inlined

The first draft wrote `distance_ft(a, b) <= reach` at both query sites, on the
grounds that it is `in_reach`'s own body and the narrow phase runs per square.
The review of it pointed at `core/geometry.py`, which claims `in_reach` is the
one query "the attack pipeline, **the opportunity-attack trigger** and the APL's
`enemies.in_reach` selector all ask, in one place so that 'reach' means the same
thing to all three" — and called the mismatch doc drift.

It is more than that, which is why the code moved rather than the docstring.
Debt 9 is `Size` reaching geometry nowhere, retired by `w1d`, and what `w1d`
does is give a Large creature a reach its square does not describe. On that day
`in_reach` learns something and an inlined Chebyshev does not, and the failure
is an opportunity attack that a Large creature silently does not get — the exact
class of bug the sentence in `core/geometry.py` was written to prevent (`w1l`
cut that sentence to a pointer here). Both
sites now ask `in_reach`. The broad phase keeps a raw `distance_ft` alongside it
for the horizon cut, because that is a question about the length of the route
rather than about reach; `w1d` owes that bound the same second look, since a
footprint wider than one square widens it too.

The cost is one function call per candidate per move and one per watcher per
square — paid only when somebody in the room actually owns a movement reaction,
which is the case that was going to dispatch an attack anyway. The spike's
measurement is unchanged, because the filter that empties the audience runs
before either call.

### Hostility is not asked about here

The request says "all enemies in the room". `watch_movement()` takes the roster
minus the mover and does not filter by side, which is both closer to the rules —
an opportunity attack against an ally is legal and merely pointless — and
cheaper to keep honest: the two places that already encode "don't swing at your
own side" are the `opportunity_attack` Command's legality check (`w2b`) and the
APL entry's `if:`. A third copy, in the file least able to see what a build
means, is the copy that would go stale.

### What the docstrings argued, recorded here by `w1l`

- **A watcher is flattened at watch time**, for the reason `BoundHandler` is
  flattened at attach time: the per-step loop reads `reach_ft` and `threatening`
  once per watcher per square. `reach_ft` is safe to cache for one move — the
  watcher is not the one taking a turn.
- **A `MovementWatch` is not reusable across moves**: who threatens whom is a
  fact about the positions at the top of a move. Its `LeaveReachContext` is
  allocated on the first offer and rebound after, because most moves make no
  offer at all — pooling applied to a cold path, where the cost worth avoiding is
  the first allocation rather than the hundredth.

## w1a — the creature completed: equipment, a derived AC, and the economy

The first task of W1, and the one four of W0's twenty-two debts were filed
against: `creatures/creature.py` and `creatures/stats.py` finished rather than
rewritten, a new `creatures/economy.py`, and the widening of `Combatant` that
`hooks/contexts.py` has been waiting for since `w0f`. Retires debt-register rows
**#1** (the AC literal), **#2** (`Combatant` carries a name and nothing else),
**#4** (derived stats recomputed per attack) and **#10** (the `Economy` protocol
with no implementer and no contract test).

### AC is derived, and `Armour` is the one shape that derives it

DESIGN.md is emphatic that AC comes from equipment and never from a number in a
build, and `StatBlock.armour_class` is now **gone rather than defaulted** — a
default is precisely how a number nobody chose gets into a build and stays
there. `StatBlock(..., armour_class=15)` is a `TypeError`, which is the same
failure as writing it in the YAML.

What replaced it is one frozen value object answering one question — *how much
does wearing this raise the wearer's AC* — with two fields: `base_ac`, and the
ability modifiers it adds with the cap on each. That covers the four shapes the
rules have without a branch anywhere:

| Shape | `base_ac` | `abilities` |
|---|---|---|
| Unarmoured (and Unarmored Defense) | 10 | DEX, uncapped (+ CON or WIS) |
| Light | the table's | DEX, uncapped |
| Medium | the table's | DEX, capped at 2 |
| Heavy, and a monster's printed AC | the table's | none |

Three things about that table are load-bearing:

- **Heavy armour has no Dexterity entry; it does not cap Dexterity at zero.**
  The two differ only on a *negative* modifier, which is exactly the build that
  wears plate: a Strength fighter with a Dexterity of 8 wears it for 18, not 17.
  A cap of zero is the natural way to write it and is wrong for every heavy
  build in the game, so the field is a list of contributions rather than a cap
  and the named constructors are what a caller reaches for.
- **Unarmored Defense is a value, not a special case.** Barbarian is the
  unarmoured shape plus Constitution, Monk plus Wisdom; the class feature (W4)
  equips one of these rather than reaching into an AC calculation that would
  then have to know about classes. This is the sub-item ROADMAP `w1a` names and
  the reason the field is a tuple rather than one optional ability.
- **`Armour.natural(15)` is the only legitimate way an AC arrives as a typed
  number**, and it is legitimate because for a monster the number is what the
  rules publish and for the target dummy (`w2d`) it is the knob being swept. It
  is the heavy shape, since a printed AC already includes whatever Dexterity the
  creature has. A *character* build reaching for it is what `w2f`'s schema
  refuses.

A shield is `+2` and a `bool` on the creature. It is not an item because v1 has
no magic items (DESIGN.md § Settled decisions), so the number the rules state
once is the number every shield gives; `rules/constants.py` holds it and `w2a`'s
import checks its entry against it the way the slot tables check theirs.

**What does not go through `Armour` is a bonus that lasts one attack.** Shield,
cover and Shield of Faith ride on `AttackDeclaredContext.ac_bonus`, which is the
defender's one lever in the attack pipeline and the reason the closed registry
has no hook that recomputes an AC. So `Creature.armour_class` is derived once,
cached in a slot, and recomputed only when something is equipped — which matters
because every attack made against a creature reads it.

### The derived-stat cache, and the two ways it could have gone stale

`proficiency_bonus` walked the XPHB table and `modifier()` divided on every
read, three times per resolution — ~1.5% of the budget (§ w0i). Both are pure
functions of a frozen stat block, so both are settled in `StatBlock.__post_init__`
and read off the creature as plain slots.

Both are private and read back through properties with no setter, for the same
reason `stats` is: a cache anybody can assign to is a cache that says what the
creature used to be.

A cache is only worth having if it cannot lie, and there were two further ways
for this one to:

- **The caller keeps the ability dict.** `StatBlock` now copies the scores
  behind a `MappingProxyType` before deriving anything from them, so a caller
  raising a Strength score after construction cannot leave the modifiers
  describing a creature that no longer exists.
- **Somebody swaps the stat block.** `Creature.stats` is a read-only property
  over `_stats`. Three numbers are read off it at construction — the modifiers,
  the proficiency bonus and the derived AC — and a creature whose build changed
  is a new creature, not a mutated one.

`crit_threshold` joins them as a derived stat, which `hooks/contexts.py` and
`tools/skeleton.py` both said in as many words was this task's: Improved
Critical lowers the *character's* threshold, so `AttackRollContext` deliberately
has no mutator for it and the engine reads it off the creature when it builds
the context.

### `ActionEconomy`: four things, and the refusal

Counts, not flags, because Action Surge is a second Action and a creature
granted two and having spent one has one left — which no boolean can say. That
is the whole of Action Surge from this side: `grant()`, and the turn loop
re-polls (DESIGN.md § APL).

Three decisions worth keeping:

- **Overdrawing raises `EconomyError` rather than clamping.** Asking is free —
  `can_spend()` is what the dispatcher calls for every costed handler and what
  `w2c` filters its offers through — so reaching the refusal means a caller
  decided not to ask. The bug this catches is M0's own: an entry charging an
  Action for what XPHB gives a Bonus Action, at 0.07% of the rate (§ The W0 plan
  review). A ledger that clamped would have hidden it completely.
- **The reaction comes back in `turn_started()` and nowhere else**, which is
  DESIGN.md § Failing loudly's invariant stated on the turn boundary rather than
  the round: a creature high in initiative may react on an enemy's turn, take
  its own turn, and react again in the same round. A fresh economy starts with
  its reaction in hand and nothing else — a creature may take an opportunity
  attack in round one before its own turn, and may not take an Action until it.
- **`turn_started()` is given the speed rather than storing one.** A Rage, a
  Longstrider or a set of heavy armour changes a creature's speed between turns,
  and a ledger holding its own copy would be a second place a speed is written.
  Since § w3v it also asks the creature for its Speed as the movement is spent.

**A creature owns its economy and hands it to its own dispatcher** at
construction. That makes "a creature spending out of somebody else's economy"
the same kind of impossible as "a handler owned by somebody else", and it leaves
`Dispatcher.bind()` for the gate alone — which is the one of the two that
genuinely has a cycle, since the APL's namespace is built over the creature that
owns the dispatcher. `tools/spike.py`'s `SpikeEconomy` went with it: the
protocol now has a real implementer, and a benchmark measuring a fake economy
would be a stand-in nobody re-measures.

### Widening `Combatant`: three numbers, and what stayed out

`hp`, `max_hp` and `temp_hp` — one promise rather than three, since they are
what `engine/damage.py` spends and the order it spends them in. Without them no
`on_hit` handler could ask whether its target is bloodied, and "below half its
hit points" is a condition dozens of the ~630 features are written around;
`w0i`'s own bloodied rider had to interrogate the damage bag and said so in a
paragraph. That rider now reads the pool, and the property its paragraph was
defending is unchanged: the condition is still sometimes true, which is what
keeps the benchmark's mix honest.

All three are read-only on the protocol. A handler that could set hit points
would be a second place the damage resolution order lives, and the engine
mutates them through the concrete `Creature` instead.

What stayed out, deliberately: **Armor Class**, because reading a target's AC is
a policy question and the APL asks the live creature through its namespace
rather than through an event's view of it; and **`is_alive`**, because dying is
`w1j`'s and a protocol promising it now would be promising a definition that
does not exist. `w3e`'s paper pass confirms the shape before ~400 features are
written against it.

### The bloodied rider, which was never the rider it said it was

Widening the protocol let `w0i`'s fixture ask the question it was named for, and
asking it turned up two things worth recording.

**Bloodied is hit points alone.** The first cut of the rewritten rider asked
`(hp + temp_hp) * 2 > max_hp`, which is wrong: temporary hit points are a buffer
in front of hit points and are not hit points (XPHB, Rules Glossary), so a
creature at 30 of 100 behind 21 temporary ones is Bloodied and that predicate
says it is not. It changed no number here — nothing in the spike has temporary
hit points — which is exactly why it was worth catching now rather than in W4,
when it would have been copied into every feature written against a target's
pool. Both numbers stay on the protocol because they answer different questions:
`hp` against `max_hp` is Bloodied, and `hp + temp_hp` is the pool the next hit
comes out of.

**The old fixture applied on every hit.** Counted over twenty encounters from
seed 0: the four riders ahead of it in the order each apply on all 287 hits, so
the bag was never shorter than four and `len(ctx.damage) < 3` was never true.
The rider that the file's own docstring called "the sometimes-true rider" was a
constant, and nothing was watching. It now applies on 104 of those 287 — the
first version of it that is what it claims. That is `w3i`'s lesson arriving from
the other direction: a benchmark must witness its own fixtures, and "sometimes
true" is a claim to be counted rather than asserted in prose.

### What this cost the benchmark

Nothing measurable, and that was checked rather than assumed — because a rider
that stopped applying on 64% of hits is precisely the shape of a benchmark
getting faster by doing less work.

- **The rider's applies-rate is worth nothing at this resolution.** Seven
  measurements of each, interleaved in one process, honest predicate against the
  same fixture forced back to always-applying: medians **37.7k** and **37.3k** —
  a difference in the wrong direction and an order of magnitude inside the
  noise. One `damage.add(flat=2)` out of ~20 handler calls and nine dispatches
  per resolution does not show up.
- **The wave's own change is the same story.** Interleaved runs of the W0 tree
  against this one put the medians at ~33.0k and ~34.5k. Run-to-run spread on
  this container is ±10%, wider than the gap, so the honest claim is **no
  regression** rather than a gain.

`w1k` is the task that measures W1's per-round cost properly, and it inherits a
baseline whose one fixture change has been priced.

### What w1a deliberately did not do

- **No proficiency system.** `tools/skeleton.py` adds a proficiency bonus
  unconditionally and says why (§ w0h); weapon proficiency belongs to the
  attack (`w1f`) and save proficiency to saving throws (`w1g`), and a flag with
  one caller invented here would be in both their way. Both landed and neither
  added the flag: `engine/attack.py` adds the bonus to every attack (debt #25,
  `w2f`'s) and `engine/saves.py` adds none to a save (debt #36, `w2f`'s too),
  because the field is a build fact and `w2f` is what assembles one.
- **No armour catalogue.** `Armour` is the class; the 5etools entries arrive
  through `content/` in `w2a`, exactly as the 38 weapons do. The two armours
  written by hand are in `tools/spike.py` and `tools/skeleton.py`, where they
  hold the AC those benchmarks have always run against — fixtures, not domain
  constants, and neither is a second `GREATSWORD`.
- **No movement accounting in the spike.** `turn_started()` now hands the hero
  30 feet it never spends: the benchmark's `_step` walks the grid without asking
  the economy, because charging movement per square is the turn loop's job and
  `w2c` owes that measurement. Handing out a budget nobody draws on costs one
  store per turn and measures nothing — which is worth saying plainly, since the
  per-step economy call `w2c` will add is a cost this number still does not
  include.
- **No speed modifiers.** Heavy armour's Strength requirement costs 10 feet of
  speed, and nothing here reads it: `Armour` carries neither the requirement nor
  the stealth penalty, because a combat simulator has no stealth check and the
  speed penalty needs the effect machinery `w1c` builds. `w2a` imports both
  fields and the first feature that needs them is where they land.

### What the docstrings argued, recorded here by `w1l`

- **`Armour.unarmoured()` does not carry who may also hold a Shield** (the
  Barbarian's Unarmored Defense works with one, the Monk's does not). That is a
  legality rule about a build, `builds/schema.py`'s (`w2f`), not arithmetic
  about an AC.

## w1e — the damage resolution order, against the 2024 text

The spec review that produced `w1e`'s row (PR #23) found the XPHB sentence that
settles the order and overturned one of `w0g2`'s two rulings with it. This is
that finding turned into arithmetic, plus the decisions the reorder forced.

### One quotation, one surviving ruling, one question answered

- **Adjustments, then Resistance, then Vulnerability is quoted, not ruled**
  (XPHB, "Damage and Healing"). A flat reduction is a penalty and a halving is a
  multiplier, so Heavy Armor Master and Uncanny Dodge both land in the first
  band. The book ships its own worked example — 28 fire, reduced by 5 to 23,
  halved to 11, doubled to 22 — and it is the first contract case.
- **`w0g2`'s flat-after-resistance ruling is gone.** It reasoned that "the damage
  you take" is what arrives past your resistances, and noticed correctly that the
  consequence of the other order is a reduction worth half to the creature that
  also invested in resistance. The consequence is real and the book orders it
  that way anyway.
- **Flat-before-halving survives**, and its argument had to be replaced twice
  before it was right. What it is now: the one thing the text *does* settle about
  a reduction is that Resistance halves it along with everything else, and a
  halving is the same ×½ operation the text simply declined to sequence — so
  subtracting first makes a reduction meet Uncanny Dodge exactly as the book has
  it meet Rage. Halving first would make those two exactly additive while a
  reduction stays sub-additive with Resistance.
- **Immunity leads, and that is load-bearing.** Adjustments subtract from *the
  damage you take*; damage you are immune to is not that. Placed later, a -4
  against 10 fire and 10 poison on a poison-immune creature would leak 8 fire
  instead of 6.
- **The open question is answered from the text.** The "counts once" clause names
  *Resistance*, a halving is not Resistance, so two halvings halve twice. The
  case that turns on it is two halvings (9 → 4 → 2), **not** Rage plus Uncanny
  Dodge quartering a hit — one resistance and one halving come out the same
  however halvings are counted.

### How an untyped adjustment is spent, which is the reorder's own question

Adjustments act on one number and the typed steps act per type, so putting the
untyped steps first leaves the order needing a per-type picture on the far side
of a step that has none. No sentence covers it. Two properties decided it:

- **The spend may not consult the steps that follow it.** Spending the reduction
  on whatever is not resisted is the better play and is what the quotation
  forbids: an adjustment applied *first* cannot know what Resistance will do with
  what it leaves.
- **It may not depend on the order the damage parts arrived** — an authoring
  artefact, and a number that moved when a feature registered earlier is a
  reproducibility break with no error anywhere.

What survives both is proportion: an adjustment changes the size of the hit, not
its composition. A third property decided *which* proportional method, and the
review found it rather than the design: **more mitigation must never mean more
damage taken.** `_apportion()` was first written as largest remainder, which is
not house-monotone — the Alabama paradox — and it showed in the fight: 1 fire
beside 5 slashing and 5 cold, resisting the latter two, took **2** damage through
a 5-point reduction and **3** through a 6-point one. Jefferson's method has the
property by construction, since the allocation of `n` points is the allocation of
`n - 1` plus one more. Three types are needed to see the paradox, which is why
every two-type case passed under both methods.

### What inverted on `Mitigated`

`w0g2` had `total` and `sum(amounts.values())` deliberately disagree, because the
untyped steps ran last and there was then no honest way to spread a subtraction
back over the types. The apportionment is that way, so the two now agree, and
`types` can lose a type to an untyped step: half of one point of fire is no fire.
The `untouched` fast path still skips every step and still clamps, the clamp
being the one step that is not the identity on an empty ledger.

### What the review cost, and what that is worth recording

Five rounds. **The first found a real bug** — `_apportion()` written as largest
remainder, so a larger reduction could leave the creature taking more damage —
**and a test gap**, the tie-break no case pinned. **The other four were prose**:
three arguments that defended a correct decision with a consequence it did not
have — flat-before-halving justified by a stacking that does not occur (the
rejected order is exactly additive, never more), `_halvings` justified by a case
that works either way, a worked comment that derived the apportionment by the
method the code had just abandoned — and one queue row left in a state that
would have started `w1f` on an unmerged dependency. Each of the four was found
by checking a stated consequence and finding it false.

The lesson is not "write less down" — the citations are contract. It is that an
argument in a decision record is load-bearing exactly like code, and the ones
that failed here were the decorative extensions past the citation: the flourish
about what the rules "went out of their way to close", the vivid case reached for
instead of the case that applies. A citation carries the quotation and the one
consequence that actually follows. Everything past that is surface for a later
agent to disprove, and disproving it is how a settled decision gets reopened for
the wrong reason.

### What this task deliberately did not do

- **Reductions are still untyped.** 2024 Heavy Armor Master reduces Bludgeoning,
  Piercing and Slashing only, and `ctx.reduce()` takes no damage type. `w0g2`
  spent the reduction over the total too, but the reorder makes the spend decide
  *which* types shrink. Debt register #23, retired by `w3f` via `w3e`.
- **No log records, no dying, no effects.** `w0g2`'s module docstring claimed
  `w1e` would bring all three, before those tasks had rows: the log is `w1i`,
  dying is `w1j`, draining a queued effect is `w1c`.
- **The benchmark was measured, not assumed.** The spike ran both ways on the
  same container — 26,267/sec before, 26,649/sec after, inside a ±10% spread.
  Both are under the 30k budget because this container is slower than the one
  `w0i` measured ~31.5k on, which is what `w3i`'s same-run baseline is for. The
  apportionment runs only when a ledger has an untyped step *and* more than one
  type survived immunity.

## w1f — the attack pipeline, and the rulings it needed

`engine/attack.py` is the second of the two resolution orders everything
downstream trusts, and the first that had a hand-written copy to displace:
`w0h` sequenced the attack by hand in `tools/skeleton.py` so that `w0i` had
something integrated to measure. That copy is gone (debt #6). What follows is
what the real one had to decide that the copy never did.

### A Critical Hit below 20 still has to hit

The skeleton took any natural roll at or above the threshold as a Critical Hit
without ever consulting AC, which is exact while the threshold is 20 — a natural
20 hits whatever the AC (XPHB, "D20 Tests" -> Attack Rolls, "Rolling 20 or 1") —
and wrong the first time a Champion lowers it. Nothing makes a 19 hit; Improved
Critical says only that an attack roll *can score a Critical Hit* on one. So the
pipeline asks the two questions separately: `natural == NATURAL_TWENTY or total
>= AC` decides whether it hit, and the threshold decides only whether a hit is a
critical one.

`AttackRollContext.is_critical` was already built for this — it is the natural
roll against the threshold, at a hook that fires before AC is consulted — so the
engine combines it with the hit test and no context changed.

### A veto is honoured at the declaration and refused after it

`ctx.veto()` is on every context by inheritance, and the attack has seven hooks.
Only one moment can honour it: before the roll, where "this attack does not
happen" is a thing that can be true. `resolve_attack()` returns `PREVENTED`
there — `outcome is None`, no d20 drawn — because `Outcome` is scoped to attack
rolls on purpose (§ w0b) and an attack nobody rolled has no member
that describes it. That is the whole reason `AttackResult.outcome` is optional.

At every later stage the attack has been made, and the honest answer is neither
to invent an outcome nor to continue: `_seal()` raises. A veto silently ignored
would make the design's one Chain of Responsibility element a no-op at five of
seven attack hooks, which is the class of silence DESIGN.md § Failing loudly
exists to refuse. `_seal()` carries the queued-effect refusal (debt #5) in the
same breath and closes the context, so both checks ride the `close()` the
sequence was making anyway.

**The two refusals raise different types on purpose.** A queued effect is an
`EngineAssemblyError` — the engine really is incomplete, and `w1c` completes it.
A late veto is a `FeatureContractError`: the feature used a mutator where it has
no meaning, and no later task gives it one. `core/errors.py` draws exactly that
line, and without it `w1c`'s sweep would have to tell the raise it must delete
from the one it must keep by matching on the message.

### Damage on a miss, and why `on_damage_roll` does not fire for it

`MissContext` has carried a damage bag since `w0f` because the Graze mastery
deals the ability modifier on a miss, and nothing ever rolled it. It is rolled
here and resolved through `engine/damage.py` like any other damage — a target's
resistance does not care which branch the damage came down.

`on_damage_roll` does **not** fire on that path, and this is the branch's one
real decision. Graze's own sentence is that its damage "can be increased only by
increasing the ability modifier" (XPHB, "Equipment" -> Mastery Properties), and
`on_damage_roll` is where Rage damage and brutal dice attach. Firing it would
put every such feature on a miss, and the alternative — firing it and asking
each feature to know about Graze — is the engine branching on content. Damage
that belongs to a miss is added at `on_miss`, by the feature that owns the rule.

### Finesse picks the better modifier

`attack_ability()` returns Strength, or Dexterity for a Finesse weapon when
Dexterity is the higher modifier (XPHB, "Equipment" -> Weapon Properties). The
rules leave the choice to the wielder, and taking the better of the two is a
policy rather than arithmetic — so it is a default the caller can override with
`resolve_attack(..., ability=...)` rather than a rule written into the roll.
Nothing in the design wants the worse modifier today; `w8`'s scorer is the first
thing that could, and it has the argument to say so.

### The `Weapon` protocol, widened to six members

Debt #3: through W0 a context knew a weapon by its name alone, so Great Weapon
Master could not ask whether it was holding a Heavy weapon and no mastery could
recognise its own. It now declares what a handler has to ask — the dice and type
it contributes to, the mastery, the reach, and `has()` for one property at a
time. `has()` rather than the property set: a `frozenset` on the protocol would
be a second way to ask the same question that `w2a`'s importer would then have
to keep equal to the first.

Range stayed out, because nothing can supply it: a ranged attack needs the
normal/long pair the Weapon table prints, `w2a` imports it, and until then every
attack resolves at the weapon's reach. That is debt #24, and it is why reach is
taken from **the weapon this attack is made with** rather than from
`Creature.reach_ft`, which is about what the creature has equipped. The query
itself is still `in_reach()`, for the reason § w0g3 gives.

### What the `trigger.*` offer says at each moment

`Trigger.bind()` replaces the whole offer rather than adding to it, which `w0i`
wrote and this task kept: the APL is being told what is on the table *now*.
What changed is the hit branch's last bind, which carries `crit` alongside
`damage_estimate`. Both facts are true of the same attack, and the alternative
was a victim's reaction being offered a critical hit's damage while
`trigger.crit` said the hit was ordinary — a wrong value rather than an absent
one. DESIGN.md § APL's example reads `trigger.crit` for Divine Smite at
`on_hit` and `trigger.damage_estimate` for Uncanny Dodge at the damage moment;
the first is untouched and the second can now ask both. A miss binds the
estimate alone, because a miss is never critical.

The contract test pins all three offers of one critical hit in order, so `w2e`
inherits a decision instead of an observation.

### One pool, one attack

`PooledContexts` rebinds one context of each kind per attack, so an attack begun
from inside a handler of another attack on the same pool would overwrite the
event in flight — the hazard `w0i` noted and left to this task. `declared()`
now refuses re-entry and `resolve_attack()` calls `release()` on every path it
returns by. `w2c` is the wave that can produce a nested attack, and its answer is
a second pool rather than a deeper one. An exception escaping the sequence
deliberately does not release the pool: a pool that reopened over a half-finished
attack would turn one loud failure into a quiet wrong fight.

### What it cost the benchmark

The spike was run on the same container before and after, because this container
reads ~27.5k/sec on `main` against the ~31.5k `w0i` recorded on its own — the
absolute number cannot be compared across machines, which is what `w3i`'s
same-run baseline is for.

**The completed pipeline costs 5.5% of the rate**: 27,574 -> 26,063/sec,
medians of four paired runs (base 27,542/27,571/27,577/27,608; w1f
25,882/25,921/26,205/26,245).

**`_seal()`'s two refusals are 1.8% of it**, measured in a second paired run
against a build with `_seal()` stubbed to a bare `close()`: 26,194 -> 26,675/sec,
two pairs each. That is a separate experiment on a container whose own spread is
around 1%, so it is an attribution and not a subtraction — the two runs do not
decompose each other exactly, and the points it leaves over are the rest of the
pipeline's new work: deriving the attack ability, rolling modifier dice rather
than reading flat totals, the reach query, `release()`, and the result tuple.
The queued-effect refusal is the transitional half and goes with `w1c`;
`_seal()` is the one place to inline if `w1k` needs the rest back.

Both runs predate one change to the spike itself: its Great Weapon Master
fixture matched the weapon's *name* because the `Weapon` protocol had nothing
else to ask, and now asks `has(HEAVY)`. The re-measure is 26,104/sec — inside
the spread, as that fixture's own note predicted when it called the identity
check a stand-in for the property lookup — and `test_spike.py`'s work witness
still shows the rider applying, which is what separates a cheap change from a
handler that quietly stopped firing.

None of it is waste to cut; it is the pipeline being complete. It is also most
of M0's 5% of headroom, spent in the wave `ROADMAP.md` § What else the review
changed predicted would spend it — which is what `w1k` was added to measure.

### What this task deliberately did not do

- **No proficiency question.** The proficiency bonus is added to every attack.
  Exact for a character swinging their own weapon and for a monster, whose
  attack bonus is printed; wrong for a build holding something it is not
  proficient with, which `w2f`'s schema is the first thing that can express.
  Debt #25.
- **No ranged branch**, per above — debt #24.
- **No legality and no cost.** Whether a creature may attack, and what the swing
  spends, is `w2b`'s Command over `w1a`'s economy. What `resolve_attack()`
  refuses is only an attack that cannot be described: no weapon, or a target
  outside the weapon's reach.
- **No opportunity attack.** `engine/triggers.py` makes the offer and `w2c`
  turns it into an attack; this task gives it the sequence to call.

### What the docstrings argued, recorded here by `w1l`

- **`AttackResult` is a `NamedTuple`**, not a frozen dataclass: it is allocated on
  every resolution, and a two-field tuple is built by the interpreter where a
  frozen dataclass runs `object.__setattr__` twice.
- **`Trigger` is a `Protocol`**, because what defines it (`apl/namespace.py`,
  `w2e`) does not exist yet; the attack sequence's whole knowledge of the APL is
  that something wants to be told what it is being offered before a dispatch
  that carries gated handlers. `None` — nobody asking — is the ordinary case.
- **`AttackContexts` is a Strategy** rather than an `if pool is None` at eight
  call sites, which keeps the sequence readable as one thing and the two answers
  — allocate or rebind — honest about what each costs.

## The W1 critical-path review — the headroom, and three debts with no row

Not a task. `w1a`, `w1e` and `w1f` have landed since the last gate, and the
plans were re-read against what those three measured rather than against what
they assumed. The model is § The W0 plan review, and so is the result: most of
what follows was already written down in this file by the task that found it,
and what none of it had was a home in the plan.

### The finding: M0's margin is spent, and the plan still said it wasn't

`w0i` cleared the budget at ~31.5k against 30k. Five percent. § The W0 plan
review added `w1k` on the argument that five percent would not survive twenty
tasks unwatched with the per-round cost still unmodelled.

It did not survive three. `w1f` priced the completed attack pipeline at **5.5%
of the rate** — 27,574 → 26,063/sec, medians of four paired runs on one
container — and `w1a` and `w1e` each measured no change outside the spread.
Projected onto the machine `w0i` measured on, the hostile configuration now sits
at roughly **29.8k — under the ≥30k floor, not at it**. None of
`w1c`'s expiry sweep, `w1b`'s pool arithmetic, `w1d`'s route resolution, `w1i`'s
per-roll records or `w1j`'s zero-hit-point hook has landed yet, and those are
exactly the per-round costs `w0i` said its number understates.

**Say plainly what kind of claim that is**, because the two get conflated and
the conflation is what a stop-and-revise gate cannot afford. *Measured*: 5.5%,
four paired runs, one container. *Projected*: ~29.8k on a machine nobody has
re-run the hostile configuration on since `w0i` — and § w1f is explicit that an
absolute rate does not survive a change of machine, which is exactly what
`w3i`'s same-run baseline is for. So **M0 was met on measurement and is
projected to be missed on arithmetic.** `w1k` is the measurement that settles
which, and this gate does not halt W1 on a projection. What it refuses is to
let the plan go on describing a margin the arithmetic has already eaten, in
every place it said so (ROADMAP § What the W1 critical-path gate changed lists
them).

**Nothing here is wrong and nothing needs undoing.** `w1f` spent the margin on
the pipeline being complete, in the wave the last review predicted would spend
it, and said so. The budget is not revised — DESIGN.md § Biggest risks already
names a second revision as the failure mode to watch for, and the argument that
would produce one is a shortfall nobody can attribute.

### So the change is attribution, not a number

That is everything this gate changes about *how a W1 task is executed*, and it
is sequencing principle 10: **a cost is actionable only if the task that added it attributes
it.** Principle 7 makes a stand-in a budget by naming who re-measures it; this
is the same move pointed the other way.

The case for it is `w1f` itself. It did not report 5.5%; it reported 5.5% of
which 1.8% is `_seal()`, measured against a build with `_seal()` stubbed. That
second number is what makes the first one usable — it names the one thing worth
inlining if `w1k` needs points back, and it establishes that the remainder is
the pipeline doing work it has to do. Had `w1b`, `w1c`, `w1d`, `w1i` and `w1j`
each quietly taken 2% and only `w1k` measured, the gate would have reported
~26.9k against a 30k budget — `w1f`'s 5.5% and then five 2% cuts off ~31.5k —
with five candidate causes, no paired run left to separate them, and one cheap
way out.

So each of those five rows now carries a **priced** clause: run the spike paired
on your own container, record what it cost. `w1k` totals attributions. The cost
is an afternoon per task, which is what `w1f` shows.

**`w1d` is on that list and the first draft of this review left it off**, which
is worth recording because of how it was missed: the four obvious rows are the
ones whose work happens *per attack*, and `core/geometry.py` is the one whose
work happens per *move*. `tools/spike.py`'s `_step` calls `route()` once per
move, so line of sight, a size-aware occupancy and the shortest-legal-route
resolution all land on a path the benchmark already walks. "Hot path" is what
the benchmark executes, not what the attack sequence calls.

### `w1c`'s instruction was stale within one task of being written

The most concrete finding, and the one worth the gate on its own. `w1c`'s
**Done when** told its agent to delete `engine/damage.py`'s `refuse_pending()`
and its two contract tests. `w1f` then called the same function from two more
places in `engine/attack.py` — at the declaration, and from `_seal()`, which
runs at five of the attack's stages — and pinned them with two contract tests of
its own. Debt row #5 was updated to say so; the **Done when** was not, and
neither the second pair of call sites nor the second pair of tests had anybody.

§ The W0 plan review's own sentence is that the register is the map and the
done-when is the instruction, *because the done-when is what the agent reads*.
An agent following it would have swept one file, left the attack pipeline's two
raise sites standing — six moments, since `_seal()` runs at five stages — and
shipped a `w1c` in which no `on_hit` handler can apply an effect, which is most
of what an effect is for.

**The enumeration took three review rounds to finish, and that is the finding
underneath the finding.** Round 1 corrected the call sites and left the contract
tests stale in the same cell. Round 2 corrected the tests as "all four" and
missed a fifth — `test_the_two_refusals_a_sealed_context_makes_are_different_kinds`,
which raises on both refusals and is an **amend, not a delete**: its
queued-effect half goes, its veto half and its two `issubclass` assertions stay,
because those pin `EngineAssemblyError` and `FeatureContractError` as siblings,
which is the property that makes sweeping by type possible at all. A sweep that
deleted it would remove the guard on the distinction it was following. So the
row names the files, both pairs of deletable tests, the fifth test and what
happens to it, and the rule for telling the two refusals
apart:
**sweep by exception type, never by message**, which is the distinction `w1f`
built `core/errors.py`'s two classes to carry and which would otherwise have
been discovered by deleting a `FeatureContractError` that is permanent.

### Three deferred obligations that had a record and no row

Each was written down by the task that made it, in this file, and named the
task that would answer it. None was in the register, so none is in a
**Done when** cell, so the agent who owes it has not been told.

- **#26 — a nested attack raises.** `PooledContexts` serves one attack at a
  time and `declared()` refuses re-entry, because rebinding a live context would
  resolve the outer attack against the inner one's numbers (§ w1f). The refusal
  is right and its message names the fix — a second pool, never a deeper one.
  What was missing is that `w2c`, the wave whose reaction attacks first produce
  one, had no row saying it owes that pool.
- **#27 — heavy armour never costs its 10 feet.** § w1a left the Strength
  requirement and the stealth penalty to "`w2a` imports both fields and the
  first feature that needs them is where they land". Wearing armour is not a
  feature, so no later task's row ever named it, and a Strength-13 character in
  plate moves 30 feet forever. `w2a` carries the field; `w2f` assembles a
  creature from its equipment and is the first thing that can apply it, exactly
  as it is the first thing that derives AC from it.
  **The row tracks the speed penalty only**, though § w1a names the stealth
  penalty in the same breath: this simulator rolls no stealth check, so that
  half is out of scope rather than owed, and a register row with no task that
  can retire it is worse than no row — it reads as work outstanding forever.
- **#28 — movement is never charged.** § w1a: `turn_started()` hands the hero
  30 feet the spike's `_step` walks without ever drawing on, and says plainly
  that the per-step economy call `w2c` will add is a cost the number does not
  include. That is a debt against the *budget* as much as against the turn loop,
  which is why it belongs in the register beside #15 rather than only in a
  paragraph — it is one of the reasons `w1k`'s number will still be optimistic.

### The seam: two cases `w8a`'s property test would not have thought to include

`engine/estimate.py` must never disagree with `engine/damage.py`, and the
binding that enforces it is `w8a`'s property test over 10⁵ real resolutions. Its
matrix was written from the closed form — crit, advantage, resistance,
save-for-half, a small pool, temp HP. `w1f` settled two things the resolver now
does that a matrix written that way covers by accident or not at all:

- **A Critical Hit below 20 still has to hit.** The pipeline asks the two
  questions separately, so `P(crit)` is `P(natural ≥ threshold and hit)`. At a
  threshold of 20 that equals `(21 − threshold)/20`, and a threshold of 20 is
  every case in the project until a Champion is written in W4. An estimator
  using the simple form passes the whole matrix and diverges the first time it
  scores the one subclass the rule exists for — at which point the fit absorbs
  it into a coefficient and nothing goes red, which is the failure this test is
  the only defence against. The matrix needs a lowered threshold against an AC a
  19 does not meet.
- **Damage on a miss.** Graze is rolled and resolved down the miss branch, so
  `Ê_raw = E[X]` carries a miss term. An estimator summing the hit branch alone
  under-reads every mastery weapon in W4.

Cutting this in `w8a`'s row costs two sentences. Discovered in W8 it is a fitted
coefficient set to throw away.

### What six review rounds cost, and what that measures

This gate changed no code and took six rounds. Every finding across all six was
confirmed against the source and none was contested — and after round 1, most of
them were drift the *previous round's fix* introduced. Round 1 corrected `w1c`'s
call sites and left its contract tests stale. Round 3 corrected the tests and
left a sentence unterminated. Round 4 added `w1d` to the priced set and left
`w1c`'s new dependency edge (round 5) and `w1k`'s missing `w1i` edge (round 6)
behind it, along with a "the only structural change" claim that three later
bullets falsified.

**The thing being measured is the plan's cross-reference density, not the
reviewer's patience.** One fact — "`w1d` is on the hot path" — has to be true in
a **Done when** cell, a wave preamble, a sequencing principle, a dependency
edge, `w1k`'s totalling clause, CLAUDE.md's file list and this file. Seven
places, each individually cheap, and no tooling checks any of them against the
others. That is the cost of the register-plus-done-when duplication § The W0
plan review chose deliberately, and it was still the right choice: the
duplication is what got `w1c`'s instruction corrected at all, since the register
row was right and the instruction was the thing being read.

It is recorded rather than fixed because the fix is a generated document or a
consistency linter, and neither is worth building for a plan this size. What is
worth knowing is the shape: **after changing a fact in the plan, grep the plan
for the fact — not for the sentence.** The four rounds that found bookkeeping
would each have been caught by one grep.

### What this review deliberately did not change

- **The budget.** Per above.
- **`w1k`'s Done when**, which anticipated this exactly — "≥30k, or the
  shortfall is measured, attributed and either accepted or revised away". The
  row was right; what changed is which of its two branches it will take.
- **`trigger.damage_estimate`.** It is the rolled, pre-mitigation total rather
  than a closed-form estimate (§ w1f), so it is not a second estimator beside
  `engine/estimate.py` and there is no divergence to police. Whether a reaction
  should see an exact number at all is a question DESIGN.md § APL settled when
  it wrote the Uncanny Dodge example, and re-opening it is not this gate's.
- **The register's name.** It is § The W0 debt register and it now carries six
  rows that are not W0's. Every row is cited by number from code and from this
  file; a rename is churn against every one of those citations for a word.

Sources: `docs/decisions.md` § w0i, § The W0 plan review, § w1a, § w1e, § w1f;
`ROADMAP.md` § Sequencing principles, § The W0 debt register, w1b, w1c, w1i,
w1j, w1k, w2a, w2c, w2f, w8a; DESIGN.md § Performance, § Biggest risks.

## w1c — effects, and the two places a queued one had nowhere to go

`Effect`, `EffectStore` and `Stacking` are the objects DESIGN.md § Durations
describes; what needed deciding was everything around them, because the row's
own deliverable — "`ctx.pending_effects` is drained at every one of its
callers" — turned out to name two questions the plans do not answer. Both are
about what the engine can reach from where.

### A queued effect names a `Combatant`, which has no store behind it

`ctx.apply_effect(target, effect)` takes the narrow read-only protocol
`hooks/contexts.py` declares, because that is all a feature has: `HookSource.owner`
is a `Combatant` and every participant field on every context is one. An
`EffectStore` hangs off a `Creature`. So the drain has to cross from the view to
the object, and there are only four ways across.

- **Widen `Combatant` with the store.** Refused, and not only because
  `ROADMAP.md` § W1 reserves the protocol widenings for `w1a` and `w1f`: it does
  not typecheck. `EffectStore.apply()` takes this module's `Effect`, the
  protocol version carries a name and nothing else, and a parameter type is
  contravariant — so a store accepting the narrower class does not satisfy a
  protocol member declaring the wider one. Making it satisfy the protocol means
  moving `duration`, `charges` and `STACKING` into `hooks/contexts.py`, which is
  the whole effect model in the package content batches may never touch.
- **A registry keyed by combatant.** A global bus, which DESIGN.md § Levers
  refuses for dispatch and `core/timeline.py` refuses again for the reset
  ledger, and for the reason that applies here too: every application would pay
  a lookup the size of the encounter.
- **A `cast`.** An unchecked assertion in the one place the checker could have
  proved something, which is what this project's contract tests exist to avoid.
- **Identity against the event's participants.** Taken. `apply_pending()` is
  handed the creatures the caller is resolving between and matches each queued
  target against them.

It is complete for the two files that call it, and the reason is structural
rather than lucky: `engine/damage.py` dispatches to the defender only, and
`engine/attack.py` to the attacker and the defender, so every handler that can
queue during either event is owned by one of the two and can name no third
creature except through state of its own. An offer is the case where that stops
being true — its audience is the room — which is why `engine/triggers.py` keeps
its refusal and debt #18 stays `w2c`'s. The general answer is `w2c`'s roster and
is debt #30; until then a target that is neither participant is refused loudly
rather than dropped, which is the same bargain the refusal this task deleted was
making.

The `isinstance` in the drain is the second half of the same gap. The protocol
admits anything with a name — `tests/contract/test_triggers.py` queues a bare
`object()` through it — so what a store is handed is checked once, at the
boundary, and a `FeatureContractError` says which of the two `Effect`s the
caller meant. That is the narrowing position `ROADMAP.md` § Standing rules
allows, not a branch on what kind of effect something is.

### The store keeps the clock, because nothing hands it one

A `Duration` is relative and resolves at application time (`core/timeline.py`),
and the moment an effect is applied is almost always inside an attack: Reckless
Attack applies from `on_declare_attack`, Vex from `on_hit`. No attack context
carries a `TimeKey`, `resolve_attack()` is handed none, and DESIGN.md § Durations
nonetheless has Rage calling `refresh()` from three of those hooks and
"recomput[ing] against the current clock". So the clock has to be reachable from
the creature.

Passing `now` down through `resolve_attack()` and `resolve_damage()` was the
alternative, and it is a signature change to the pipeline `w1f` has just frozen,
on a path with no honest default — a `TimeKey` invented at the call site is a
wrong fight rather than a missing one. What the store holds instead is the last
clock it was *told*: `expire_before()` and `expire_after()` take `now` and record
it, and nothing else writes it. That is a copy of the one fact, written only by
the turn loop that owns it, and not the second authority `core/timeline.py`
refuses; `Duration.resolve()` reads only `now.round` and `now.initiative`, so a
stale phase between two boundaries cannot change an answer.

Until `w2c` calls the sweeps, nothing moves it: every store reads the top of
round 1 and every duration resolves against it. That is debt #29, and it is
stated in a test rather than left as a default nobody chose.

### Ending is the store's, never the effect's

`hooks/dispatch.py` rebuilds a creature's dispatch table on every attach and
detach, and attachment order is the last tiebreak in dispatch order (DESIGN.md
§ Ordering). An effect that attached or removed itself would be a second hand on
that table. So `EffectStore` owns both halves and goes through `Creature.attach()`
rather than the dispatcher, which is what makes the ownership check — the one
that stops a handler running for the wrong creature — cover an effect too.

`Effect.consume()` and `Effect.refresh()` therefore raise when the effect is
attached to nothing: both need the store, one for the creature and one for the
clock, and an effect holding a deadline it computed against nothing is the
silent half of the bug.

### The two hooks only an `EffectStore` can fire

`on_effect_applied` and `on_effect_expired` were in the closed registry from
`w0e` with no possible caller, and this is the task that builds the only object
that can call them — `EffectContext` was written for them and
`on_effect_applied`'s summary names Rage extending rather than stacking. A
registry that is closed and CI-diffed makes a hook nothing fires worse than a
missing one: the feature that declares a handler for it runs nothing and says
nothing, which is the failure the closure exists to prevent. The first cut of
this task shipped without them and the review caught it.

Both fire between the store's bookkeeping and the dispatcher's: **applied before
the attach, expired after the store has let go and before the detach**. Stated
the other way round, that is one rule — *an effect's own handlers run for
exactly the span it is attached* — and each half is independently right. It
cannot answer its own arrival, which is the snapshot rule `hooks/contexts.py`
states for queued effects and the reason Reckless Attack grants advantage
separately from applying its effect. It can answer its own ending, which is the
only moment it has left.

**What is already held is asked on both sides of the dispatch**, for the same
reason: a handler may dispel the incumbent, leaving a remembered one attached to
nothing that `refresh()` would raise on, or apply one of its own, leaving a
remembered `None` that would attach a second `REFRESH` effect of a class that
may hold only one. Asking again costs a scan of a handful of effects on a path
that is not the attack's.

**Letting go first is what makes a removal happen once**, and the review found
it the hard way. An `on_effect_expired` handler may remove something — a chain
ending with whatever anchored it, a dispel — and what it removes can be an
effect the same expiry sweep already has in its snapshot. Reaching that handler
with the effect still held fires its hook a second time and then dies inside
`list.remove`. So `remove()` settles the store's side before dispatching and
refuses an effect it does not hold with a sentence, and the sweep skips what a
handler took while it was running. The state a handler sees is therefore: the
creature no longer holds the effect, and the effect still answers.

**A veto is honoured on the application and refused on the expiry**, which is
the split `engine/attack.py` makes at `_seal()` and for the same reason. An
effect is "on its way onto a creature" until this hook has run — the phrase is
`hooks/contexts.py`'s own — so refusing one is what a feature immune to it does,
and `apply()` already had a return that says "nothing landed". An ending is a
position on the clock that has been passed; a feature meaning to keep an effect
alive refreshes it, and a veto there would be a mutator quietly doing nothing.
A `REJECT`ed application fires neither hook, because nothing happened.

Each dispatch is drained like any other (`apply_pending(ctx, holder)`), so a
handler that applies an effect on hearing about one is not the silent drop that
debt #5 was about.

**`ctx.effect` is the application, not what ends up in force**, and on a
`REFRESH` re-application those differ: the handler is handed the incoming object,
which is attached to nothing and discarded once the incumbent has absorbed it.
The fourth review round raised this and it is recorded rather than patched
(debt #31, `docs/workflow.md` § The review loop), because the two decisions above
make it structural — the hook fires before the state change so a veto can refuse
an effect, and the incumbent cannot be known before the dispatch because the
dispatch can dispel or create one. Firing after the change instead, and losing
the veto, is the alternative; it is a design choice for the milestone review, and
nothing declares a handler on this hook until W3 authoring does.

### `apply()` returns what is in force, rather than a boolean

`REJECT`'s entire content is the answer to "did anything happen", and `REFRESH`'s
is "the one already there". Returning the incumbent, or `None` when the
application was refused, says both without a second call — which is what lets
DESIGN.md § The scorer price a re-application of an active effect at zero with no
condition written anywhere. `STACK` is the one policy under which a creature
holds two of something, which is why it is the member an author picks
deliberately and `REFRESH` is the default.

`UNIQUE_PER_SOURCE` keys on the caster object rather than on a name, because
"one per ranger" is about a creature and two creatures can share a name. An
effect declaring that policy with no caster is refused at construction: the
alternative is a policy that silently behaves as `REFRESH` and merges two
rangers' marks in some later fight.

### The drain is per dispatch, not per attack

`hooks/contexts.py` says the engine "drains the queue after the dispatch", and
that is what this is: an effect applied at one stage of an attack is attached
for the stages after it, so a rider applied from `on_hit` contributes at
`on_damage_roll` of the hit that applied it. The review read the same paragraph
as scoping the drain to the whole attack, which is worth answering rather than
leaving to be rediscovered.

What the paragraph protects is the snapshot rule, and it is a rule about one
dispatch: the handler list is fixed per dispatch, so an effect applied during a
hook never runs in that hook. Reckless Attack still has to call
`grant_advantage()` beside applying its effect, because the dispatch its effect
would have answered is the one already running — the example holds under this
reading and does not distinguish it from the other.

Deferring to the end of the attack is refused on two counts beyond the sentence
itself. It would give `on_incoming_damage` two different meanings depending on
whether `resolve_damage()` was reached through an attack or called directly,
since the queue would be the attack's rather than the event's. And the pending
list lives on a context `_seal()` closes and `reopen()` clears, so accumulating
across an attack means a second queue outside the contexts — machinery for a
question the plans have already answered in one sentence.
`test_the_queue_is_drained_per_dispatch_and_not_per_attack` pins it.

One detail the review's own example got the wrong way round, and it is worth
recording because the authoring skill will want it: `on_damage_roll` is `SELF`
on the attacker, so a rider applied to the *defender* from `on_hit` has nothing
to contribute with there. The attacker is the only end this can be asked from.

### What it cost the benchmark

Eight paired runs on one container, alternating so drift cancels: **22.5k–22.9k
attack resolutions/sec/core before, 22.3k–22.8k after**, ratios 1.012, 0.986,
0.990, 0.995, 1.003, 0.999, 1.004, 0.975 — a median of **0.997, which is −0.3%,
against pair-to-pair ratios spanning −2.5% to +1.2%**. The cost is not distinguishable from zero, and
that is what the diff predicts: on the hot path the only change is
`refuse_pending(ctx)` becoming `apply_pending(ctx, attacker, defender)`, the same
empty-list early return with two more arguments pushed, plus one `EffectStore`
per creature at construction. The two effect hooks cost nothing here for the
same reason the sweep does — the spike applies no effect, so neither dispatches.
Startup is 0.132–0.139 s per worker on both sides, one module import apart.

The absolute number is well under the 30k budget on this container and says
nothing about it: `w0i` measured ~31.5k on a different machine, which is why
principle 10 asks for a paired attribution rather than a number.

**What is not in that measurement is the half the row expected to be larger.**
The per-boundary expiry sweep does not run, because there is no turn loop to
call it — `tools/spike.py` resolves attacks and walks, and nothing in it crosses
a turn boundary. So `w1c`'s attribution covers the drain and not the sweep, the
spike still answers `self.raging` from a stand-in flag (debt #15), and `w1k`
inherits an expiry sweep with no measured cost. Saying so is the point of
principle 10: an unattributed shortfall is the one nobody can act on.

### What this task deliberately did not do

- **Touch `engine/triggers.py`.** Its raise is debt #18 and `w2c`'s, and it is
  not the same debt one hook along after all — an offer has an audience rather
  than two participants, so it needs the roster this task did without.
- **Sweep anything.** `expire_before()` and `expire_after()` exist and are
  tested; the turn loop that calls them at every boundary is `w2c`'s, and a
  sweep called from somewhere else would be a second place the clock advances.
- **Model Vex's target key.** DESIGN.md § Durations describes Vex's charge as
  "keyed to a target id"; which target a charge is spendable against is the
  feature's state, and `w4` is where the feature exists to hold it.
- **Give an `Effect` a display name beside its id.** `HookSource.ID` is already
  what the trace, the damage breakdown and the no-op report call it, and the
  `Effect` protocol asks for one string. Two would be one more pair that can
  disagree.
- **Fire `on_effect_applied` for an effect the store already holds under
  `REJECT`.** Nothing happened, and a handler told about an event that did not
  take place is the same wrong number as one not told about an event that did.
- **Decide whether a veto unwinds what earlier handlers queued.** It does not,
  and it needed no ruling: `ctx.veto()` halts the chain, so anything queued was
  queued by a handler that had already run, and the dispatcher does not unwind
  that handler's other mutations or its spent `once_per` budget either.

Sources: DESIGN.md § Durations, § Structural prevention over testing, § Levers,
§ The scorer; `core/timeline.py`; `docs/decisions.md` § w0d, § w0g2, § w0g3,
§ w1a, § w1f, § The W1 critical-path review; `ROADMAP.md` § Sequencing
principles 10, § The W0 debt register rows #5, #15, #18, w1c, w1k, w2c.

### What the docstrings argued, recorded here by `w1l`

- **`UNSEATED` is one key shared by every creature not yet in initiative**: the
  roster that draws real keys is `w2c`'s, and until then a shared key says
  honestly that the order is undecided. `position` has no default at all, because
  a default there would make a silently wrong fight rather than an undecided one.
- **`apply_pending()` reads the private `ctx._pending`** rather than
  `ctx.pending_effects`, which builds a tuple: `resolve_damage()` calls it on
  every instance of damage, where the queue is almost always empty. The attack's
  call sites test the list and call only when there is something to apply,
  which is why the callers do not read alike.

## w1b — resources, and the three words DESIGN.md left to be read carefully

`ResourceSpec`, `Recovery`, `ResourcePool`, `SpellSlots` and `transaction()` are
the objects DESIGN.md § Resources names, and the seven shapes it tabulates all
fell out of one spec with no branch anywhere. What needed deciding was smaller
than that and in three places: what a *pool* is, which exception an overdrawn
one raises, and where the trigger half of a `Recovery` lives.

### A pool is one resource, so the ledger needed a name

DESIGN.md § Resources reads two ways in isolation — "the mutable `ResourcePool`
holds only the current count" could be the container — and the section settles
it two sentences later: spell slots are "nine pools `slot:1`…`slot:9`" and
`SpellSlots` is "a **Facade** over the nine level-tagged pools". Nine pools for
nine slot levels is a pool per resource, which leaves the per-creature container
unnamed in both documents. It is `Resources`, and `resources.transaction()` in
the same paragraph is the attribute rather than a class: `creature.resources` is
what § The authoring skill's fifth mutator family, `resources.spend`, is written
against.

That split decides where `on_resource_spent` is fired. A pool cannot know it is
inside a transaction, so it is a counter and `Resources` is the only thing that
announces — which is also the only arrangement in which the rule below is
expressible at all.

### The announcement belongs to the commit, not to the take

A transaction takes what it is asked for as it is asked for, because the second
`spend()` must see what the first one left — three 3rd-level slots asked of a
pool holding two is a refusal, and a ledger that only added up at the commit
would let it through. But it *announces* nothing until the `with` block exits
cleanly, and then once per pool carrying the committed total rather than once
per call. A spend that rolled back did not happen, and § w1c already records
what a handler told about an event that did not take place is worth.

The same sentence answers the veto. `on_resource_spent` is past tense — the
registry summary is "The owner spends a resource" — so by the time a handler
sees it the resource is gone, and a veto has no meaning and never will have one.
It is refused with `FeatureContractError`, which is `EffectStore._announce()`'s
split for `on_effect_expired` and `_seal()`'s for a late veto, reached the same
way (§ w1c, § w1f).

Nesting is refused rather than supported: an outer rollback would un-spend what
an inner commit had already announced, and the handler that read the count in
between has no way to find out. The refusal is the same first cut
`engine/attack.py` makes for a nested attack (debt #26) and names the same fix.

**While a transaction is open, `Resources.spend()` is refused too**, and the
first review round is what found it: guarding the nested transaction and the
un-entered one had left the third way round open. That method announces at once
and the rollback can only give back what the transaction took, so a direct spend
beside an open one survives the exception that un-spends everything else — the
half-paid ability, arrived at through the door rather than the window.
`SpellSlots.spend()` routes through the same refusal because it *is* that method,
which is the second reason `select()` is split out: it is how a slot reaches
`txn.spend()`.

The veto's refusal says where a free use *does* go, and the third review round is
why it has to. It had ended "a feature that means to make a spend free hands it
straight back", which is advice this task ships no way to take: there is no
public mutator that gives a resource back, by the choice recorded below, so the
only route the sentence left open was `pool.current += 1` — an unguarded slot
that would also push a pool above its maximum. A use that costs nothing is a
bigger `maximum` or another `Recovery`, declared with the rest of the resource,
and the message now says so.

### `EconomyError`, not a type of its own

`core/errors.py` called the action economy "the first thing in the project that
could be *overdrawn*" until `w1l` cut its docstring to its own code, and DESIGN.md § Failing loudly lists "resource going
negative" beside the reaction invariant in the same sentence of runtime
invariants. An overdrawn pool and an overdrawn economy are one mistake, so they
are one exception, widened to cover both rather than a sibling class added.

What is *not* an error is the distinction that made this cheap: `core/errors.py`
says in as many words that "a spell slot that is not available" is a fight
outcome. So `can_spend()` and `SpellSlots.count()` answer for nothing and
reaching the refusal means a caller decided not to ask — `creatures/economy.py`'s
argument exactly, and the reason the two refusals read alike.

The two refusals that do *not* read alike are deliberate. A pool that is empty
and a pool the build never granted are different mistakes: the first comes back
on a rest and the second is a feature whose resource nobody gave the creature,
which is a build error. `Resources.__getitem__` says which.

### `RecoveryTrigger` is rules vocabulary, so it lives in `rules/enums.py`

§ w0g's `ActionCost` bullet gives the rule: a word that `hooks/` and `creatures/`
both need, with no import between them, lives at the bottom of the stack. A rest
is an XPHB word, and `engine/adventuring_day.py` (w6a) and the stat-block parser
(w7a) will both speak it. Membership is DESIGN.md § Resources' seven shapes and
nothing more — the printed recharge ranges other than 5–6 arrive with `w7a`,
which is the first task that has the data to read them.

Nothing in `creatures/resources.py` rolls anything, and `RECHARGE_5_6` is why
that is worth saying: the d6 is rolled by whoever fires the trigger, so a pool
never reaches for a generator and `core/rng.py`'s single stream stays single.

### A slot level is a spec field, which is what lets Pact Magic be ordinary

`spell_slot_specs()` returns nine shared specs per progression whose `maximum` is
a function of the stat block, so a level-3 warlock and a level-20 one read their
different numbers off the same `pact:2` spec — the Flyweight claim made real
rather than asserted. Levels a progression never reaches are pools of 0 rather
than absent pools, so levelling up needs no pool added.

Pact slots are keyed apart (`pact:N`, not `slot:N`) because the key is all
`on_resource_spent` hands a handler, and a Pact slot is a different resource
from a spell slot — it comes back on a Short Rest — while `SpellSlots` sums
them, because "how many 3rd-level slots have I" is one
question. That is the whole of what the facade buys, and it is why
`rules/constants.py`'s promise that callers "never branch on the progression"
survives contact with Pact Magic.

`select()` is split from `spend()` for the transaction's sake: a slot is half of
Quickened Fireball's cost, and only the transaction may take it if the two are
to commit together.

### What it cost the benchmark

Eight paired runs on one container, alternating so drift cancels: **27.0k–29.7k
attack resolutions/sec/core before, 27.6k–30.6k after**, ratios 1.058, 1.030,
1.024, 0.965, 0.977, 0.982, 1.015, 0.938 — a median of **0.998, which is −0.2%,
against pair-to-pair ratios spanning −6.2% to +5.8%**. The cost is not
distinguishable from zero on a container this noisy, and it is what the diff
predicts: on the spike's path the only change is one empty `Resources` per
creature at construction, measured at **0.092 µs**, and nothing per attack.

**The pool arithmetic is not in that measurement, and this row is the one that
asked for it.** `tools/spike.py` answers `self.slots.highest` from a stand-in
flag — debt #15, `w1k`'s — so a paired run cannot reach the arithmetic however
it is run. Pricing it per operation instead is what lets `w1k` multiply by a
spend count rather than inherit an unmeasured cost. On the same container, median
of seven runs of 100k iterations each:

| Operation | Cost | As a share of one attack resolution (~35 µs here) |
|---|---|---|
| `can_spend()` | 0.095 µs | 0.3% |
| `pool._take()` alone | 0.146 µs | 0.4% |
| `spend()` — take and announce, no handler attached | 1.528 µs | 4.3% |
| `spells.count(3)` | 1.184 µs | 3.4% |
| `spells.highest()` | 1.378 µs | 3.9% |
| `spells.spend(3, allow_upcast=True)` | 3.077 µs | 8.8% |
| `transaction()` of two pools, committed | 3.836 µs | 10.9% |
| `recover()` across 11 pools | 2.202 µs | 6.3% |

The attribution inside `spend()` is the part worth keeping: **0.15 µs of it is
the ledger and 0.83 µs is constructing `ResourceSpentContext`**, with the rest
in the dispatch, the drain and `close()`. So the announcement costs ten times the
arithmetic, and the lever if this ever matters is the one `w0i` already pulled
for the attack — pool the context — rather than anything in the pools. Nobody
should pull it now: a creature spends a resource about once a round against
several attack resolutions, so at one slot per round this is ~4% of one
resolution added to a round that contains several, and `w1k` is where that
multiplication is done against a real scenario.

`recover()` is per rest rather than per round and is on nobody's hot path; it is
priced here only so that `w6a` does not have to.

### What this task deliberately did not do

- **Wire the spike's stand-ins to real pools.** Debt #15 names `w1k` for it, and
  a task that retired half of it would leave `w1k` totalling attributions against
  a spike that had already changed underneath them.
- **Fire both rest triggers on a long rest.** A feature recharging on a Short
  Rest recharges on a Long Rest too, and DESIGN.md § Resources' table writes
  Rage's two entries out rather than relying on an implication — so `recover()`
  matches the trigger it is given and nothing more. Who fires both is the day
  loop's, and saying so is debt **#32** rather than a rule invented here from a
  sentence nobody has quoted.
- **Charge the action economy inside a transaction.** Quickened Fireball costs a
  Bonus Action as well as its two resources, and the dispatcher is what spends
  that (`hooks/dispatch.py`). A unit of work spanning both would put the economy
  behind a second gate; DESIGN.md § Resources scopes `transaction()` to resources
  and the two ledgers stay separate.
- **Catch "spent during a legality query".** It is a named runtime invariant
  (DESIGN.md § Failing loudly) and there is no legality query yet — the APL that
  asks one is `w2e`'s, and the flag belongs to whatever asks rather than to the
  pool that answers.
- **Give `ResourcePool` a `give()` beside `_take()`.** Nothing hands a resource
  back outside a rollback and a recovery, both of which are in this file. A
  public mutator with no caller is a second way to write a count.
- **Read `maximum` from a class table.** DESIGN.md § Resources allows "a
  class-table column"; `table_value()` is `w3b`'s and the callable is the seam it
  will arrive through, already exercised by every level-scaled spec here.

Sources: DESIGN.md § Resources: one model, no special cases, § Failing loudly —
layered, § The authoring skill; XPHB (2024) "Spells" (Spell Slots, Pact Magic);
`docs/decisions.md` § w0i, § w1a, § w1c, § w1f, § The W1 critical-path review;
`ROADMAP.md` § Sequencing principles 10, § The W0 debt register rows #15, #26,
#32, w1b, w1k, w2e, w6a, w7a.

## w1d — the grid completed: a footprint, a line of sight, three templates

`w0g2` left `core/geometry.py` exact for a fight of Small and Medium
combatants on an open field and said so in as many words. What `w1d` owed it
was the three things that sentence excluded: a creature whose square is not one
square, an area of effect, and the rule that decides what an area reaches.
Nothing `w0g2` wrote was rewritten; `distance_ft`, `in_reach` and `route` grew a
size and kept their answers.

### A size is a footprint, and the anchor is its low corner

`Creature.position` was one cell and had to keep meaning something once a
creature covers four. The choice is between anchoring the footprint at a corner
and centring it, and centring is only defined for the odd widths: Large is 2x2
and Gargantuan 4x4, so "the centre square" does not exist for two of the four
sizes that need one. The anchor is therefore the low corner — cells run `+x` and
`+y` from `position` — which is defined for every size, keeps `position` the one
square a caller has to supply, and leaves "which corner" to whoever places the
creature.

`SIZE_WIDTH_CELLS` is in `rules/constants.py` rather than beside the code that
reads it, for the reason that file's own opener gives: the XPHB "Creature Size"
table is universal rules data, not per-class scaling, and it belongs with
`SIZE_ORDER` which is the same table read a different way. Tiny's 2.5 feet and
Medium's 5 both come back as one square, because two Tiny creatures sharing a
square is a placement rule and this is a distance table.

### Reach is measured between footprints, so nothing is added to a reach

The tempting shape is to let a big creature carry a bigger reach —
`Creature.reach_ft` returning the weapon's reach plus something for size. It is
wrong twice over: the rules give an ogre a 5-foot reach and a 10-foot *space*,
and a creature that added its size to its reach would then be compared against a
distance that had already accounted for the same squares. So `reach_ft` is still
the weapon's, and the arithmetic moved into `distance_ft`, where the gap on an
axis is zero wherever two footprints touch or overlap. An ogre anchored at
(0, 0) is 5 feet from a goblin at (2, 0), and the opportunity attack debt 9
named — the one a Large creature silently did not get — is now offered because
the one query everybody asks learned something an inlined Chebyshev could not
(`docs/decisions.md` § w0g3 argued exactly this would happen).

`engine/attack.py`'s `within_reach()` and `engine/triggers.py`'s audience both
pass the two sizes, because a valve nothing sets is debt 20's shape and this
task is not here to add another one. The broad-phase horizon in
`watch_movement()` did **not** need widening, which is the second look § w0g3
asked for: a footprint translates with its anchor, so a route of `n` squares
still moves every square of it by at most `5n` feet, and a bound computed from
footprint distances stays exact.

### One metric answers a radius as well as a reach

The question this task could have got wrong quietly: by what distance is a
Fireball's 20-foot radius measured. Chebyshev — the metric `w0g2` settled and
every other query here uses — makes a Sphere a 9x9 block of squares rather than
a disc, because a square four diagonal steps out *is* 20 feet away under the
rule that a diagonal step costs 5 feet. A Euclidean radius would draw a prettier
circle and would mean that "20 feet" named one set of squares to the attack
pipeline and a different one to the spell. That is the drift `in_reach` exists
to prevent, one subsystem along, so the template asks `distance_ft` like
everything else. The human confirmed it (§ w1d › The three questions,
closed). Overturning it would change the number of targets an area spell
catches, which lands on `w5a` and on the placement search in DESIGN.md § AoE.

The same argument settles the origin: a Sphere is centred on a *square*, not on
a grid intersection. Intersections are the DMG's optional template rule, the
same book and the same status as the 5-10-5 diagonal this project already
refuses, and a point of origin that is not a square cannot be the square a
creature is standing in.

### Line of sight: exact integers, and a graze does not block

An area does not reach a location no unblocked straight line from its point of
origin reaches (XPHB, Rules Glossary "Areas of Effect"), so a template cannot be
written without deciding what blocks a line. Three decisions:

- **Centre to centre, and the segment blocks on a square it passes through.**
  Grazing the corner of a *lone* obstruction does not block, which matters
  immediately: the diagonal from (0, 0) to (2, 2) passes through the corner of
  (1, 0), and the opposite rule would have every pillar cast a shadow along the
  diagonal beside it. A corner-to-corner visibility test would be the *Dungeon
  Master's Guide*'s cover variant, which is out for the reason the 5-10-5
  diagonal is out.
- **Two opaque squares meeting at that corner are a wall with no gap**, and the
  first cut of the graze rule got this wrong — it tested each opaque square on
  its own, so a diagonal wall leaked sight at every joint and a Fireball reached
  the far side of it. Raised by the review as a CONFIRMED finding and worth the
  code it costs even though nothing supplies `opaque` yet (debt #33): a diagonal
  wall is the first thing anyone builds out of walls, and "an obstruction must
  provide Total Cover to block the line" does not read as "unless you lay it out
  at 45 degrees". The rule is local — a square the segment touches at exactly
  one corner blocks when the square diagonally across that corner is opaque too
  — which is also what keeps the case apart from a segment running *along* a
  face, where the segment meets two of each square's corners rather than one and
  neither may claim the other.
- **The arithmetic is integer.** Squares are measured in half-cells, which puts
  every centre on an odd coordinate, and the two tests — the square's bands
  against the segment's, then the four corners against the segment's line — are
  multiplications of small integers. A float comparison would decide a diagonal
  graze by rounding, and a seeded run that reproduces byte for byte cannot have
  a Fireball's target list depend on that.
- **`opaque` is not `route()`'s `blocked`.** A creature's square may not be
  walked into and does not stop a line; a creature in the way is Cover, a
  different rule with a different answer, and `w2a` is where it arrives. Keeping
  them separate is what stops a wall of allies from blocking a spell the rules
  let it be cast through.

Nothing in the tree produces terrain, so `opaque` is empty at every call site
today — debt **#33**, owned by the milestone review, which is the gate that can
either put cover in the scenario spec or decide the parameter is not earning its
keep.

### A cone on a grid, and the width that can only be odd

A Cone's width at any point equals that point's distance from the point of
origin. A grid cannot draw that: a cone laid along a row of squares is symmetric
about that row, so its width in squares is always odd and the rule's even widths
round. **Rounding up** — `2 * lateral <= along`, one square at 5 feet, three at
10 and 15, five at 20 — makes the cone wider than the rule at every second step;
rounding down makes it narrower at every second step, and keeps a 10-foot
Burning Hands one square wide for its whole length. Up is the lesser error and
the one a grid cone is usually drawn with, and because it *is* a choice rather
than something the quoted sentence implies, it was a question beside the
sphere's metric until the human confirmed it. Its second review round is where that distinction was
caught: the first draft of the docstring presented the formula as following from
the rule. A diagonal cone is
generated in its own rotated frame rather than by filtering a box, so a cone
pointed at a corner is the same seven squares as one pointed along a row instead
of a staircase of single steps.

`toward` is a square rather than an angle. A creature chooses a direction by
pointing at something, every selector the APL can write returns a creature or a
square, and an arbitrary angle would be a second geometry that nothing on this
grid can act on. A `width_ft` on `line()` was left out for the same YAGNI
reason: every Line in the spell list this project imports is 5 feet wide, and
`w5a` is where one that is not would arrive.

### What it cost the benchmark

Priced as sequencing principle 10 asks, paired on one container, and the first
cut **failed** that pricing: eight pairs gave a median of **−3.5%** of the rate
(ratios −9.5% to +2.3%). The profile said why, deterministically and without the
noise: `distance_ft`'s cumulative time went from 21 ms to 74 ms over a
200-encounter run, and the run gained 133k Python calls (1.678M to 1.811M). Two
causes, both avoidable — the axis gap was a helper called twice per query, and
an `Enum` is hashed by a Python-level `__hash__`, so the two `SIZE_WIDTH_CELLS`
lookups cost more than the arithmetic they fed.

The fix is the one-square fast path at the top of `distance_ft`, taken on two
identity comparisons, plus folding the two axes into a single `max`. Fourteen
fresh pairs then gave a median of **+0.6%** — nothing, on a container whose
pair-to-pair ratios spanned −15.1% to +17.4% and whose baseline alone wandered
between 21.5k and 26.7k in one session. The number worth quoting to `w1k` is
therefore the deterministic one beside it: the same profiled run went from
1.678M calls to **1.632M**, 2.8% *fewer* than before this task, because
`max(across, -across, down, -down, 0)` replaced `max(abs(...), abs(...))` and
removed two builtin calls from the hottest query in the engine.
`distance_ft` 21 ms to 20 ms, `in_reach` 22 ms to 22 ms, `route` 17 ms to 20 ms
— the footprint clearance check, which is one call per candidate square and the
only part of the module that got dearer.

**So `w1d` adds nothing to the shortfall `w1k` is totalling**, and the lesson
generalises past this file: a default argument that reaches a dict keyed by an
`Enum` is not free on a path measured in tens of microseconds, and the fast path
that avoids it has to be pinned by a test against the general form — which is
`test_a_size_that_fits_in_one_square_takes_the_same_distance`, written against
Small precisely because Small takes the general path and must agree.

### What this task deliberately did not do

- **The APL's destination grammar is still computed from anchors.**
  `tools/spike_apl.py`'s `toward … until in_reach` picks the square to stand in
  by arithmetic on two positions, which is exact while both creatures are one
  square and off by one for a Large mover or target. It is a stand-in `w2e`
  replaces wholesale (debt 14), and the gap is debt **#34** rather than a patch
  to a file that is going away. Its selectors stay cell-based for the same
  reason.
- **No cover, and no Cylinder, Cube or Emanation.** Cover is a modifier on a
  roll rather than a question about the grid, and the three remaining 2024 area
  shapes have no caller until `w5a` lands the spells that use them. The row
  asked for a cone, a sphere and a line.
- **`route()` does not know a creature's speed, still.** Truncation is
  `steps_within()`'s and the turn loop's, unchanged by anything here.
- **Nothing charges movement against the economy** — debt 28, still `w2c`'s.

### The three questions, closed

`w1d` filed the sphere's metric, the footprint's anchor and the cone's rounding
as `docs/questions.md` #1–#3. The human closed all three on 2026-10-23,
confirming every choice, and judged them trivial: each was already settled by a
convention the project had (the one metric), by the only option defined for
every size (the low corner), or by being plainly the lesser error (rounding
up). They were never questions in the sense `docs/workflow.md` § Questions for
the human now gives the word, and the rows are gone. The reasoning above stands
as the record.

## The W1 mid-wave review

`w1c`, `w1b` and `w1d` landed between this gate and the critical-path one. The
model is § The W0 plan review: compare what the plan assumes against what the
wave measured. The headline is that **nothing measured moved a number the plan
assumes** — all three tasks priced themselves at or inside their container's
noise — so the projection over the budget stands untouched (§ The W1
critical-path review owns that number) and `w1k` is still the measurement that
settles it. What did move is what three completed tasks oblige
of the four rows behind them, and in one case the obligation was that the next
row could not be built from what it said.

### `w1g` was six words written before three of its dependencies existed

The row read "Saving throws, DC calculation, save-for-half" with a done-when of
"legendary resistance expressible". That was accurate when W1 was planned.
`w1b`, `w1c` and `w1e` have since landed, and between them they make three of
those deliverables concrete and one of them impossible with the API that exists.

**Save-for-half is the impossible one, and the failure mode is the one the
standards forbid by name.** A halving belongs in `w1e`'s `MitigationLedger`,
in the halvings step between the flat reductions and resistance. `ctx.halve()`
is the ledger's only writer, and it goes through `_acting_source()`, which
raises `PhaseError` with "a mutation with nobody to attribute it to is the
engine reaching into a context it has not entered" unless a handler is
mid-dispatch. `resolve_damage()` takes `amounts` and a `DamageContexts`, and
nothing else: there is no parameter through which a caller passes mitigation in.
So `engine/saves.py` has three routes and only one of them is open without a
decision:

- **Halve at the call site.** Open, wrong, and the route an agent working from
  the old row reaches for. `CODING_STANDARDS.md` § Boundaries names it — "a
  resistance check, halving or temp-HP subtraction anywhere else is a second
  ordering that will disagree with the canonical one" — and here it would
  disagree immediately rather than eventually: halving before the call puts
  save-for-half *ahead* of immunity and the flat reductions instead of in the
  halvings step, so a creature immune to the damage type takes half of nothing
  correctly and a Heavy Armor Master reduction applies to an already-halved
  number. `w1e` reordered this file precisely to stop that.
- **Have the spell attach a handler.** Expressible today and still wrong: a
  handler on `on_incoming_damage` fires for every instance of damage the target
  takes, so the halving has to carry a condition identifying its own event, and
  that is machinery for what is a property of one resolution.
- **Widen `resolve_damage()` to take caller-supplied mitigation.** The answer.
  It is the only route that leaves the resolution order in one file, and it
  composes exactly as `w1e` ruled: a save-for-half halving and a resistance are
  two steps rather than one, and two halvings stack because the "counts once"
  clause names Resistance.

The gate names the routes and the choice; it does not make the change. The
signature is `engine/damage.py`'s and `w1e` froze that file, so `w1g` settles it
and records it in a section of its own — which is the same split the
critical-path gate used when it corrected `w1c`'s done-when rather than
rewriting `refuse_pending()` itself.

The other three are cheaper and are the reason the row grew rather than
splitting:

- **Legendary Resistance is now an acceptance test rather than an aspiration.**
  `w1b` landed `ResourceSpec` and `Recovery`, so it is a `LONG_REST` pool plus one
  handler on `on_save_resolved` that spends a charge and flips the failure. The
  test worth writing is that `engine/saves.py` contains nothing about it.
- **The save result type is owed to `rules/enums.py`**, which already promises it
  here: `Outcome`'s docstring said it was scoped to attack rolls on purpose (§ w0b),
  because 2024 unifies the three D20 Tests but a natural 20 is a critical hit
  only for an attack roll, and "saving throws get their own result type with
  `engine/saves.py` (w1g)". A row that did not say so invites a fourth member on
  `Outcome`.
- **The registry needs nothing.** `on_forced_save` (the DC's side),
  `on_saving_throw` (the saver's) and `on_save_resolved` have been in the closed
  39 since `w0e`; `on_death_save` is `w1j`'s. Saying so is cheaper than an agent
  discovering it, and a `define_hook()` in this task would be a finding.

This is the second time a gate has found a stale done-when, and the diagnosis is
the same both times: the register is the index and the done-when is the
instruction, and three tasks landing between a row's writing and its execution
is enough to falsify it. The difference is that `w1c`'s row was falsified by one
task adding call sites, and this one by three tasks adding capability — which is
the ordinary case, not the exceptional one, for any row whose dependencies land
in the same wave.

### Nothing rolls a save-ends effect's repeat save

DESIGN.md § Buffs and debuffs writes out both series and says the vocabulary
carries the timing rather than assuming one, because `1/(1−p_fail)` for a save
at the end of each of the target's turns and `p_fail/(1−p_fail)` for one at the
start differ by a whole round, and getting the exponent wrong scores every
control spell wrong by a factor of `p`. `w3f`'s `Perturbation` declares it —
`repeat="turn_end"` or `"turn_start"` — for the **scorer**.

Nothing resolves it. `w1c`'s `Effect` carries `duration`, `charges` and
`caster`; its two turn-boundary sweeps, `expire_before()` and `expire_after()`,
read deadlines and nothing else; and no row in W1, W2 or W5 asks for a save at a
boundary. So the repeat save is the third missing piece, not a replacement for a
working one: no duration can last a minute yet (debt **#16**), and nothing calls
the sweeps that would end one (debt **#29**).

It is debt **#35**, and it is split the way sequencing principle 8 splits a
seam. The signature is cheap and lands now, in `w1g`, which is already adding a
save vocabulary: one enum for the timing, in `rules/enums.py`, read by both the
engine that rolls the repeat save and `w3f`'s profile key. Two string literals
in two packages that must agree is the estimator-and-resolver divergence
DESIGN.md says may never happen, one level up — and this is the level where it
is invisible, because the scorer's fit absorbs a timing error into a coefficient
and nothing goes red. The roll itself is `w2c`'s, which owns the boundaries that
call the sweeps; `w5a` is the first task that produces an effect needing one.

Found by asking question 5 rather than question 2: the obligation is not in any
decision record, because no completed task deferred it. It is a gap between
three documents that each assume another closes it.

### `w1k` was told to total numbers that cannot be added

Its row said it "totals attributions". Three of the five are now written and
they are not the same kind of thing:

Each figure below stays in the section named beside it; what this table records
is the *kind* of number, which is what decides whether it can be added to
another.

| Task | What kind of number it recorded | Commensurable? |
|---|---|---|
| `w1f` (§ w1f) | a share of the rate, paired, with part of it attributed to `_seal()` | yes — on the path the spike walks |
| `w1d` (§ w1d) | a Python call count over a fixed run, before and after | yes, and machine-independent |
| `w1b` (§ w1b) | a table of per-operation microsecond prices | no — the spike cannot reach the pools |
| `w1c` (§ w1c) | a share of the rate that expressly excludes the expiry sweep | no — nothing calls the sweep |

The two "no" rows are unreachable for **different** reasons, and conflating them
is the trap. `w1b`'s is debt #15: `tools/spike.py` answers `self.slots.highest`
from a stand-in flag, so wiring real pools in is what puts the arithmetic on the
path. That makes #15 a precondition of `w1k`'s measurement rather than a chore
beside it, and the row now says to retire it first.

`w1c`'s is not #15 and retiring #15 does not touch it. **The sweep has no caller
anywhere in `tools/`** — `expire_before()` and `expire_after()` are never
invoked — so wiring real pools and effects into the fixtures leaves it still
unrun. It is unmeasured for want of a call, not for want of somewhere to put
one: the spike already runs four turns a round, each calling
`resets.turn_started()`, and `_hero_turn` builds a real `TimeKey`. So wiring the
two sweeps at those boundaries is `w1k`'s, and the sweep's per-call cost is
`w1k`'s number.

What `w1k` cannot supply is the per-boundary *count*, because the spike's four
turns stand in for a roster `w2c` orders: the cost per call is priced here, the
multiplier belongs to the loop that knows how many boundaries a round has. That
split is the whole of it, and this gate's first two drafts of this paragraph both
got it wrong in the same direction — first by folding the sweep into debt #15,
then by declaring it unmeasurable before `w2c`. `tools/spike.py`'s own docstring
said "there is no turn loop here", which is true of an initiative-ordered loop
and was read as true of the boundaries; the boundaries exist, and only the calls
are missing. Both corrections came from the review.

That is also why the arithmetic is a multiplication rather than a sum: a
per-operation price times how often a real scenario performs it, which is what
`w1b`'s record already said and the row did not. Summing the four numbers above
gives a figure about nothing. And it is why the cross-check is worth stating,
since it is the only one available: the multiplication and the re-run should
agree, and where they do not, a stand-in has been wired wrong. A re-run that
merely produces a number has no way to know that.

### DESIGN.md over-promises the effect model by one field

§ Durations' Vex row describes the charge as "keyed to a target id". `w1c`
shipped `Effect.charges` as an `int | None` and ruled the key the feature's own
state — correctly, and argued in § w1c — but left the table saying otherwise. A
W4 author writing Vex reads the table, looks for the key on `Effect`, and either
re-litigates a settled decision or edits `creatures/` from a content batch,
which is the one thing a content batch may never do. The cell now points at the
ruling. This is question 4's shape with a small answer: the document was wrong,
not the code.

### The docstring cleanup is not queued here

A `w1l` row — cutting `src/` and `tests/` docstrings back to their own code —
was added to the queue in the commit that cleared the hold, and the sixth
verdict found it twice over. It is removed, and the reason is the gate's own
headline finding turned on the gate.

The row was not one of this review's findings. This section lists what came out
of re-reading the plan against `w1c`, `w1b` and `w1d`, and the cleanup is not
among them: it came from a standards change made on `main` in #43, which is
ordinary work rather than something the wave measured. `/plan-review` says in as
many words that **finding nothing is a valid outcome and that changes are not to
be manufactured to justify the gate**; writing a post-hoc argument into this
record for a row the gate did not derive is exactly that, and it would also be
the second copy of #43's reasoning rather than a pointer to it.

And the row could not be built from what it said, which is what `w1g`'s row was
held up for three rounds to fix. Its **Done when** cited
`CODING_STANDARDS.md` § Citations and comments "added on `main` by #43", and
that rule is on neither branch: #43 is open, and it targets `main` from a branch
that is not `milestone/*`, so `human-merge-required` fails on it by design and
**the loop may never merge it** (`docs/workflow.md` § Merge authority). Its
**Depends** cell was `—`. An agent taking the row would meet a done-when it
cannot check, against a section name that already exists on this branch and
means something narrower, and would have to guess which rule was meant.

None of that says the cleanup is wrong — #43's own "deliberately not done" asks
for it, and the measurement behind it is real — #43 counted the docstring lines
against the code lines in `src/` and in `core/timeline.py`, and the figures are
its, not this gate's, so they are not copied here. It says the
row belongs to whoever queues it **after** a human has merged #43 and the rule
has reached the milestone branch, because only then is its done-when checkable
and its **Depends** nameable. Queued before that it is a row that reads correct
and cannot be done, which is the failure mode this whole gate is about.

### What this gate did not change

- **The budget, and the projection over it.** Three tasks measured at or inside
  the noise, so nothing revises the projection (§ The W1 critical-path review)
  and nothing revises the 30k budget. The bar for revising the budget is a
  measurement with an attribution (DESIGN.md § Biggest risks), and this gate has
  neither.
- **The round cap.** Two of the three tasks reached it — `w1b` was held at the
  fourth non-clean verdict and resolved in a later session, `w1c` recorded debt
  #31 — and in both cases the reviewer was still finding real defects at the
  cap: `w1b`'s negative-pool bug and `w1c`'s `apply()` re-entrancy were CONFIRMED
  at rounds 4 and 3. That reads at first like a cap set too low. It is not what
  it is: `w1b`'s hold was cleared by a **fresh session** repeating the same loop
  with an empty context, which is the cap working as designed — what degrades
  across five rounds is the implementer's remaining context, not the reviewer's
  accuracy. Raising the cap would buy more rounds of a worse implementer. Left
  alone, and recorded so the next gate can see whether the rate holds.
  **This gate then hit the cap itself and did not converge**, which makes it
  three of the last four PRs. Every verdict it drew found something real: a
  drifted measurement and a `±` over an asymmetric range, a miscount, a
  misordered debt row, one ruling standing in three places, a retelling that had
  drifted from the record, a row that contradicted itself, a factual error in a
  debt row this gate added, an unargued task row that could not be built, and
  this bullet and `docs/questions.md` #4 both describing a PR that had moved on
  without them. An earlier draft of this bullet called that a converging review
  because the findings got smaller up to round four; rounds five onward falsified
  it, and the claim is withdrawn rather than re-asserted at a higher number —
  which is itself the lesson, since a snapshot of "how many rounds it took"
  written *during* the PR is a hostage to the rounds after it.
  Two things the next gate should take from it, neither of them about the cap's
  number. **A gate PR that edits the standards is judged by them**, so each new
  rule wants applying to the gate's own diff before the first push; four of the
  early findings were exactly that. And **narrative prose about a PR's own
  progress is a liability inside that PR** — "four verdicts", "no further round
  will be taken", "fixed and merged" were each true when written and each became
  a finding, because the document and the thing it describes were being edited in
  the same branch. Write the record about the *work*, and let the round count and
  the outcome be read off git and the PR. `docs/questions.md` #4 records the one
  judgement the cap's own text does not cover.
- **`w1j`'s and `w1i`'s rows.** Both were re-read. `w1j` says "healing
  application and temp HP", which `w1e`'s landing the temp-HP *spend* does not
  falsify — `on_temp_hp_gained` in the same cell makes clear it is the grant —
  and `w1i`'s pricing instruction is already the shape principle 10 now asks
  for.

### Retro

The environment axis, over the same three tasks (`.claude/skills/retro`). Eleven
findings closed across thirteen review rounds, three of them real bugs. Six
edits: one to the plan, four to the standards, and one pointer in `src/`.

- **Sequencing principle 10 now asks for a deterministic witness beside the
  paired rate** (`ROADMAP.md`). The protocol as written bought "not
  distinguishable from zero" three times out of three, against pair-to-pair
  ratios spanning −6.2% to +5.8% (§ w1b), −2.5% to +1.2% (§ w1c) and −15.1% to
  +17.4% (§ w1d) — eight to fourteen paired runs each. Every one of those ranges
  is asymmetric, which is why a `±` summary of them is wrong as well as
  unpointed: the review of this gate caught exactly that in its first draft. That is the right conclusion and it is not an attribution, which is what
  the principle exists to produce. What attributed anything was deterministic:
  `w1d`'s first cut cost 3.5% of the rate, and the profile named the cause
  without the noise (`distance_ft` 21 ms to 74 ms cumulative, 133k calls added —
  all four figures are § w1d's, quoted here and owned there),
  while the fix is quoted to `w1k` as a call count rather than a percentage
  because that number means the same thing on another machine. The principle now
  asks for the call count over a fixed run and the cProfile cumulative time of
  the functions the diff touched, before and after, with the rate kept as the
  check that the deterministic story is not missing off-path interpreter work.
  Where they disagree the deterministic one is the finding. This lands before
  `w1i` and `w1j`, the two remaining priced rows.
- **"Adding code is a citation change too"** (`CODING_STANDARDS.md`). The
  existing line covers deleting prose, which `w1e`'s review earned. Its
  complement was missing and cost three findings here: `creatures/__init__.py`
  still said the resources were unwritten and `tools/spike.py` said they did not
  exist (`w1b`, round 1, both CONFIRMED), and a comment in `engine/triggers.py`
  said two queries "are the same arithmetic today" four lines above a diff that
  had made it false (`w1d`, CONFIRMED). All three are prose about what does not
  exist, falsified by the task that makes it exist, in a file the author had no
  other reason to open.
- **"What a handler can change is re-read after the dispatch"**
  (`CODING_STANDARDS.md`). `w1c` shipped the same read-dispatch-use shape twice
  and the review confirmed both: `apply()` asked what was held before firing
  `on_effect_applied` and used the answer after, and `remove()` dispatched
  `on_effect_expired` before letting go. The second was a crash in
  `list.remove` and a doubled hook. `w1g`, `w1h`, `w1j` and `w2c` all dispatch
  and then act, so the rule is due before them rather than after.
- **"A count with an invariant has named writers"** (`CODING_STANDARDS.md`).
  `ResourcePool.current` shipped as a plain attribute, so `pool.current -= 5`
  left a pool at −2 past every guard on the spend path. It is the same argument
  that attribute-locks a context, applied to engine-owned state, and the
  standards said it only for contexts.
- **The citation rule extends to measurements** (`CODING_STANDARDS.md`). `w1c`'s
  median was −0.5% in the commit message, −0.3% in the record and a third figure
  in `CLAUDE.md`; reconciling the three was a review round. A number lives in the
  record that measured it and a copy carries the pointer, and a diff that changes
  one greps for the figure rather than the prose around it.

- **`tools/spike.py`'s docstring named `w2e`'s re-run and not `w1k`'s**
  (navigation). It is the file a task reads to learn what the benchmark leaves
  out, and the paragraph saying the spike "understates the eventual per-round
  cost" pointed only at the APL compiler's re-run. `w1k` is the task that totals
  what W1 spent and the one that retires debt #15, so it is named there now, and
  in the module's Sources line.

Nothing here is a check rather than a standard, which is worth saying since the
retro's split prefers checks. All four of the standards edits are judgement
calls over shapes a grep cannot distinguish from a correct use: prose about
another module, a read before a dispatch, a writable count, a quoted number. The
one mechanical candidate — grepping for a module name near "not written" —
would fire on every stand-in's own honest docstring, which is most of `tools/`.

No CI run went red on any of the three PRs, and no task reported difficulty
locating a ruling, so `CLAUDE.md`'s decision-record table gains no row — this
section is appended to the two that already exist, for planning a wave and for
pricing a change — and the hooks are left alone.

### Filing a seam is not cutting it, and "signature only" was unbuildable

Two spec findings after the pricing fix, both of this gate's own making and both
the same mistake in different clothes: a decision recorded in one place that the
places which have to honour it were never told about.

**Debt #35 obliged an enum and nothing else was told.** The row says `w1g`'s
timing enum is the one member read by both the engine that rolls the repeat save
and `w3f`'s `Perturbation.repeat`, "rather than two string literals that can
disagree" — and DESIGN.md § Buffs and debuffs and `w3f`'s row both still spelled
the field as `"turn_end"` / `"turn_start"`. A `w3f` agent closing the vocabulary
from its own row would have closed it on string literals, which is exactly the
divergence #35 exists to prevent, landing in the one row that owns the field.
Filing a debt is not cutting a seam: the row records the obligation, and the
rows that must honour it have to say so too. Both now point at #35, and #35
points back at them.

**And `w1g`'s scope cell was unbuildable a second time.** It read
"`engine/damage.py` for `resolve_damage()`'s signature only", which cannot do
what the row asks: `resolve_damage()` hands `mitigate()` nothing but
`incoming.mitigation`, and `MitigationLedger.halve()` raises outside a
dispatching handler, so a caller's halving has to change how the **body**
assembles what it passes on. The cell now says signature *and* that body, keeps
`mitigate()`'s order and `ctx.halve()`'s handler-only rule out of scope — which
is what keeps the row 👥 — and says that if seeding the ledger from the engine
side needs `hooks/contexts.py`, that sub-item is solo within the task, as
`w1a`'s `Combatant` and `w1f`'s `Weapon` widenings were.

That is the third time this row has been found unbuildable, each time by the
reviewer and each time after a fix of this gate's own. The pattern is worth more
than the three corrections: **a scope cell is a claim about what the task can
reach, and it is checkable against the code the task must change** — so it wants
reading against that code, not against the sentence above it. Nothing about
`w1g`'s intent moved across the three rounds; only the row's account of what it
may write.

### Widening `resolve_damage()` put `w1g` on the hot path, which the gate missed

Both holds were cleared by a fresh session, and the verdict after the second one
found the consequence of this gate's own `w1g` fix. Adding `engine/damage.py` to
that row's scope — so save-for-half can reach `w1e`'s ledger — means `w1g` now
changes a function `engine/attack.py` calls on **every** attack it resolves
(`:821` and `:845`). Sequencing principle 10, which this same gate amended two
sections above, says a task that touches the hot path prices itself; `w1g` was
not marked **Priced**, and `w1k`'s list of the tasks whose attributions it totals
still named five. So the gate created exactly the residual that its own `w1k`
correction is about: a cost on the measured path with nobody told to measure it.

`w1g` is **Priced** now, it is in the list and in `w1k`'s **Depends**, and the W1
section says why it joined them. The lesson is narrower than "re-read the
row": **a scope change is a pricing question**, because the hot path is a
property of the files a task may write and not of what the task is called. Three
of the five tasks the critical-path gate listed are on it for exactly that
reason.

Two citation findings came with it, both this gate's own rule turned on it a
fifth and sixth time, and both fixed by deleting rather than adding: `w1k`'s row
still carried a bare `5.5%` in the same row that says the figures live in § w1f
and § w1d and are "not restated here" — one copy was removed at `5339388` and
this one was read as the critical-path gate's and left — and debt #35 had copied
DESIGN.md § Buffs and debuffs' two geometric series and the factor-of-`p`
argument into the register, where a pointer does the work. The register tells a
task what it owes; it is not where the design's formulas live.

### Held a second time, on a two-word finding, deliberately

The eighth verdict came back clean on the standards axis — the first time in
this PR — with one PLAUSIBLE on spec, and it is correct. `w1g`'s row builds its
Legendary Resistance acceptance test on "a `ResourceSpec` with a **per-day**
`Recovery`", and there is no such trigger: `RecoveryTrigger` has `SHORT_REST`,
`LONG_REST` and `RECHARGE_5_6`, and its docstring closes membership to
"DESIGN.md § Resources' seven shapes and nothing beyond them". Legendary
Resistance's 3/Day recharges on a Long Rest, so the row should say `LONG_REST`.

**The fix is two words and the row is held anyway.** The hazard is worth naming
first, because it is the one thing here that could do damage: the commit before
this one added `rules/enums.py` to `w1g`'s packet allowlist, so a `w1g` agent
reading "per-day" has both the instruction to want a member that does not exist
and the write access to add one — to a closed rules vocabulary, which is the
boundary `CODING_STANDARDS.md` guards. The hold contains it, since nothing
advances off a held row.

The reason for holding rather than spending one more commit is the record above,
applied to this session. Eight verdicts, and every one found something; the
three before this were each created or revealed by the push before them. At
rounds four, five, six and seven the remaining work looked trivial each time and
each time it was not, so the honest conclusion is not that the work is nearly
done but that **this session's judgement of "nearly done" on this PR is
miscalibrated**, and a two-word fix is exactly the shape that judgement keeps
getting wrong. The round cap exists for that, `w1b`'s hold was cleared by a
fresh session in one commit, and this gate's own § What this gate did not change
argues that is the cap working. A session that argues that and then takes a
ninth round because the finding is small has not understood its own record.

So: the fix is stated here and in a comment on #42, the row is `held`, `w1g` is
back to `queued`, and the two words belong to whoever picks it up. Nothing else
on the PR is open — the standards axis is clean and the three CONFIRMED findings
of round seven are closed.

Closed in the commit after this hold: `w1g`'s row and the paragraph in
§ `w1g` was six words written before three of its dependencies existed now
say `LONG_REST`.

### Held at the round cap, with one CONFIRMED finding open

The fifth verdict found a factual error in debt row #35 itself, and it is
right: the row says that today "a save-ends effect ends on its duration … and a
Hypnotic Pattern holds for a minute", and neither half is true. `core/timeline.py`
offers three durations and all of them end one turn ahead — a minute is not
expressible at all, which is debt **#16** and `w5a`'s — and nothing calls the
expiry sweeps, which is debt **#29** and `w2c`'s, so an applied effect does not
expire on any deadline yet. The row therefore misstates the baseline the repeat
save is meant to fix, in the one cell a `w2c` or `w5a` agent would read to learn
what the current state is.

`docs/workflow.md` § The review loop sets the cap at three rounds and merges on
the fourth **only if every CONFIRMED finding is fixed**. One is not, so this is
the other branch: the `⏸` row goes to `held`, `w1g` goes back to `queued`
because no row is `next` while a hold stands, and the human is told. The fix is
one cell and is named here so that a fresh session closes it in a single commit
rather than re-deriving it: #35's "what it costs" column should state the
baseline **through #16 and #29** — a save-ends effect has no minute-long
duration to end on and nothing to expire it even if it had — so the repeat save
is the third missing piece rather than a replacement for a working one. Nothing
else in this PR is contested; the four earlier rounds are closed.

That the error sat in a row this gate added, and was found only at the fifth
look, is itself the retro's point about a gate PR being judged by the standards
it writes — recorded above rather than argued again here.

Closed in the commit after the hold: #35 and the paragraph above now state the
baseline through #16 and #29.

Sources: `docs/decisions.md` § w1b, § w1c, § w1d, § w1e, § w1f, § The W0 plan
review, § The W1 critical-path review; DESIGN.md § Durations, § Buffs and
debuffs, § Biggest risks; `ROADMAP.md` § Sequencing principles 8 and 10,
§ The W0 debt register rows #15, #31, #35; `CODING_STANDARDS.md` § Boundaries,
§ Citations and comments; PRs #31, #32, #41.

## w1g — saving throws, and the signature save-for-half needed

The row the mid-wave gate rewrote asked for four things: the DC, the roll, the
save result type, and save-for-half — which it had established could not be
written with the API that existed (§ The W1 mid-wave review names the three
routes and why two of them are wrong; they are not rebuilt here). The sequence
is `engine/saves.py`, the vocabulary is two enums in `rules/enums.py`, and the
fourth is one keyword on `resolve_damage()`.

### The signature, and where the halving is seeded

`resolve_damage()` takes `halved_by: str | None = None` — the *reason* a caller
halves, not a number and not a ledger. The body stamps the incoming context as
`engine.damage`, calls `incoming.halve(halved_by)` and releases the stamp, all
before `on_incoming_damage` is dispatched.

Three things decided that shape.

**A reason rather than a `Mitigation` object.** The only caller-side mitigation
the rules have is save-for-half; a reduction, a resistance or an immunity
arrives from a handler and already has a door. A parameter object would be the
Speculative Generality `CODING_STANDARDS.md` § Smell baseline names, and the
widening it would make cheap is the one nothing is asking for. The reason string
is not decoration: `MitigationLedger.halve()` stores `f"{source}: {reason}"`,
so what the ledger carries is `engine.damage: a successful saving throw halves
it` and `w1i`'s log gets the attribution without a second field.

**Seeded before the dispatch, not after.** The victim's handlers run against the
ledger the engine will actually apply, so Uncanny Dodge on a save-for-half hit
reads one halving already present and adds the second — which is what
`test_the_reason_reaches_the_ledger_before_the_victims_handlers_run` pins. After
the dispatch would be the same arithmetic and a lie to every handler that looks.

**Stamped because the ledger refuses an unattributed change.** `ctx.halve()`
goes through `_acting_source()`, which raises `PhaseError` unless a source is
stamped; `engine/attack.py` already seeds a context this way (`hit.stamp(
"engine.attack", None)`), so the engine naming itself is the established move
rather than a new one. The stamp is released immediately, because a stamp left
standing attributes whatever the dispatcher does next to the engine
(`hooks/contexts.py` on `stamp()`).

What this does *not* do is touch `mitigate()` or the order it runs: a halving
from the caller and a halving from a handler are the same entry in the same
list, and two of them stack for the reason `w1e` gives. `ctx.halve()` stays
handler-only.

`engine/saves.py`'s `save_for_half()` is the one place the condition is
written — half on a success, full on a failure — so no spell in `w5a` writes
`if saved` beside a damage call, which is how a second halving rule would get
in.

**And the case that catches a call-site halving is narrower than it looks.** The
independent re-derivation CLAUDE.md § Working rules asks for built the
counterfactual and ran it through the real engine: halving `amounts` per type at
the call site gives the *same* number as the ledger on an immunity, on a
resistance, on two halvings and on an evenly-split mixed hit. It differs on a
flat reduction (9 against 4), on the ledger the victim's handlers read, and on an
odd mixed hit, where one halving of the total is not two halvings of the parts —
7 fire and 7 cold against fire resistance is 5 through the ledger and 4 at the
call site. Those are the tests that defend the signature; the others defend the
steps around it.

### Two enums, and why the result type is not a boolean

`SaveOutcome` has two members and no critical one. § w0b's `Outcome` bullet has
promised this from the start and gives the reason: 2024 unifies the three D20 Tests,
and a natural 20 is a Critical Hit on an attack roll only. The corollary is the
trap in this file and the two tests written against it — **a natural 20 does not
succeed on a save and a natural 1 does not fail one.** XPHB's "Rolling 20 or 1"
says the special effects are the ones the rules for that test specify, and the
Saving Throws entry specifies none; `rules/constants.py`'s `NATURAL_TWENTY`
already said the two rolls it names are the attack's.

An enum rather than `succeeded: bool` because the vocabulary is enums for the
reason `rules/enums.py` opens with — the member serialises into the log and the
`SimResult` JSON, and `content/` parses it back — and because `SaveResult` is
what `w5a`'s spells and `w8a`'s estimator will pass around. (This named `w1h`'s
conditions as a third reader and they turned out not to be one: the four that
touch a save do it by failing one automatically, which is debt #37 and cannot be
written at all — § w1h.) `SaveResolvedContext.succeeded` stays a `bool`: it is one question asked
of one live event inside a frozen package, and widening it would be a
`hooks/contexts.py` change with nothing to buy.

`SaveRepeat` is debt **#35**'s declared half — `TURN_END` and `TURN_START`, the
two members `w2c`'s roll and `w3f`'s `Perturbation.repeat` have to agree on.
Nothing reads it yet, which is the point: declared after W3 it is a retrofit
across every control spell in `spells/` (`ROADMAP.md` § Sequencing principles,
8). The two `E[N]` formulas it selects between are DESIGN.md § Buffs and
debuffs' and are not copied into the enum.

### The DC, and the bonus a save adds

`save_dc()` is `SPELL_SAVE_DC_BASE + proficiency + modifier`, and the 8 is in
`rules/constants.py` rather than beside the function that uses it — a fourth
file, named here because the row's allowlist named three. The argument is
`RecoveryTrigger`'s: a W4 class feature that sets a DC and `w7a`'s stat-block
parser need the same number and neither may import `engine/`. The ability is the
imposer's and is passed in, because nothing on a `Creature` yet says which
ability it casts with, and a monster's DC is printed rather than derived.

`save_bonus()` is a function for one reason and it is not line count: DESIGN.md
§ The estimator and the resolver may never diverge means `w8a` has to compute
`p_fail` from the number this module actually adds to the d20. One function is
what makes that checkable; the expression inlined into `saving_throw()` would
invite the estimator to re-derive it, which is the divergence a fitted
coefficient hides.

It returns the bare ability modifier. **No creature can declare proficiency in a
save yet** — `StatBlock` has no field for one, a PC's comes from a class (W4) and
a monster's is printed (`w7a`) — so the proficiency bonus the rules add for a
proficient save is debt **#36**, owned by `w2f`, which is where equipment and
build facts are assembled into a creature. It is exact for every creature that
exists today and wrong for the first one that is proficient.

### A veto is refused at all three hooks

`_settle()` raises `FeatureContractError` if any of the three dispatches vetoed,
for the reason `engine/attack.py` refuses one past the declaration: `SaveOutcome`
has no member for a save that did not happen, so honouring a veto would leave
`saving_throw()` returning something arbitrary. The message names the three
things a feature that wants to change a save does instead.

It runs **before any die is drawn**, which is the order `engine/attack.py`
settles its declaration in and not the order this file first had: a save that is
about to be refused should not have rolled a handler's `1d4` first. Nothing
observable turned on it — the raise abandons the run — but the asymmetry with the
one precedent in the tree was the kind that gets copied.

`_settle()` and `_modifier_total()` are each a second copy of a private helper in
`engine/attack.py`, deliberately. Extracting either means editing a file this
task's scope excludes, and on the attack's side it would put a cross-module call
on the hot path that `w1f` spent 5.5% of the rate completing. What is duplicated
is also not the rule: advantage cancellation lives once, in `AdvantageLedger`,
and both files read `had_advantage` off it — the copies are `max`/`min` of two
rolls and a loop over a bag. If `w1j` writes a third, that is the third occurrence
and the moment to extract one.

### Legendary Resistance, which this file has never heard of

The row's acceptance test. The feature is a `ResourceSpec` with a `LONG_REST`
`Recovery` and one handler on `on_save_resolved` that spends a charge and calls
`ctx.succeed()`; `engine/saves.py` has no branch for it, which
`test_the_saving_throw_sequence_knows_nothing_about_legendary_resistance` asserts
by reading the module's own source for the words. The roll still happened and
`SaveResult.total` still says what it was, so the log can show a 5 that became a
success and `forced_by` says who insisted. `forced_by` carries every claim a
handler made, including one made on a save the dice had already won: the ledger
behind it logs claims rather than what changed the outcome, which is the
property `OverrideLedger` was written for — two features surviving the same hit
leave two citations instead of racing (`hooks/contexts.py`).

That it works is a statement about `w1b` and `w1c` as much as this task: the pool
is `w1b`'s, the drain that lands an effect queued from a save hook is `w1c`'s,
and this file supplied neither.

Writing it turned up one shape worth passing to `w3e`'s paper pass: the feature
captures its owner's `Resources` at construction, because `self.owner` is a
`Combatant` and `w1a` deliberately kept the protocol to a name, a seat and the
three hit-point numbers. Every W4 feature that spends a resource will do the same
or want the protocol widened, and the pass is where that is decided rather than
here.

### What it cost the benchmark

Priced as sequencing principle 10 asks, with the deterministic witness first.

**The witness says the diff adds no call.** Over the fixed 200-encounter profiled
run, `resolve_damage()` is entered 3,934 times before and after, `mitigate()`
3,934 times, and the whole run's Python call count is drawn from the same two
values in both arms (1,483,283 and 1,505,799). What the diff adds to the hot path
is one `is not None` test per instance of damage, on a path that was already
there — there is no new call to count, which principle 10 names as itself the
answer.

**That the count has two values at all is the finding worth passing to `w1k`.**
The 22,516-call difference is one row of the profile, an `__init__` compiled to
`<string>` — a dataclass-generated constructor — while every named function's
count, every rolled die and the fight's outcome are identical across the two
modes and across three `PYTHONHASHSEED`s. It is a cProfile keying artefact rather
than work, and what it costs is resolution: a call-count delta smaller than
~22.5k on this harness needs the arms separated by a fixed-seed run each, not one
pair.

**The rate found the harness before it found the diff.** Eight pairs run
baseline-then-change gave a median of **−3.0%** (ratios −9.3% to +4.3%) — close
enough to the −3.5% that failed `w1d`'s first cut to be worth a second
experiment. Eight more with the order *reversed* gave **+1.5%** (−7.8% to +5.6%).
The within-pair order is worth about 3% on this container, so a protocol that
always runs one arm first measures the order; pooled over all sixteen pairs the
median is **−1.5%** with a span of −9.3% to +5.6%, on a baseline that wandered
between 24.9k and 28.6k in one session. Which is "not distinguishable from zero"
for the fourth time running, and the reason principle 10 asks for the witness.

**So `w1g` adds nothing to the shortfall `w1k` is totalling**, and it hands `w1k`
one amendment to the method rather than a number: alternate the arms within the
sixteen pairs, because four tasks have now paid for paired runs and the one that
reversed the order found ±3% of pure harness.

### What this task deliberately did not do

- **No auto-failed save.** Paralyzed, Stunned and Unconscious all fail Strength
  and Dexterity saves automatically, and `SaveResolvedContext` has `succeed()`
  with no counterpart — so a condition cannot express one. It is debt **#37**,
  `w3f`'s via `w3e`, and `w1h` is the first task that meets it. Adding `fail()`
  here would be a `hooks/contexts.py` change that also has to rule on what a
  forced success and a forced failure on one save mean, and that ruling has no
  quoted sentence behind it: Legendary Resistance says the creature may succeed
  instead of failing, which reads as beating an auto-fail, but reading it is not
  the same as the rules saying so. Blocked and visible beats a ruling invented in
  the wrong task.
- **No pooled or Strategy-supplied save contexts.** `engine/damage.py` and
  `engine/attack.py` both take a context source because the spike resolves
  millions of attacks; nothing saves on the hot path, and `w0i`'s own argument
  for pooling was a measurement rather than a principle.
- **No ability checks.** `on_ability_check` still has no caller. Nothing before
  `w2b`'s actions rolls one — a combat simulator rolls no skill check — so a
  caller invented here would be a third hook fired by nobody rather than a debt.
  Overturned on both counts by § The W1 late-wave review: stabilising is a
  skill check, and `w1j` rolls it.
- **Nothing rolls the repeat save.** The enum is declared and `w2c` owns the
  boundaries that call it (debt #35, now half discharged).
- **Nothing was added to `hooks/contexts.py` but two sentences.** The seeding the
  row warned might need that package did not: the engine stamps itself and calls
  the mutator that already exists. Two docstrings there were corrected because
  the diff falsified them (`CODING_STANDARDS.md` § Citations and comments), and
  one shape is left alone — `SaveResolvedContext` carries no `imposed_by`, so an
  `on_save_resolved` handler cannot tell who forced the save where an
  `on_saving_throw` one can. Nothing needs it yet; `w3e` is where a feature that
  does would surface it.
- **No concentration check and no death save.** The first is `w5a`'s, the second
  `w1j`'s, and both are D20 Tests this module could plausibly have grown a
  function for; neither has a caller yet.

### What the review's first round found

Four citation findings and no spec findings, all on prose this diff added, and
one of them is worth recording rather than just fixing: **the "Not here:"
paragraph that `engine/damage.py` and `engine/attack.py` both open with is not a
style a new module may copy.** `CODING_STANDARDS.md` § Citations and comments
bans a list of what is deliberately absent and a claim about another task in a
docstring, and exempts only the docstrings already in `src/` — so the two
sibling files keep theirs as a cleanup task's and this one points here instead.
The other three were the same rule in smaller places: a design argument in
`save_bonus()`, future consumers in `SPELL_SAVE_DC_BASE`, and a `SaveResult`
docstring that described `forced_by` as holding only successes the dice did not
produce, which it does not. `SaveRepeat`'s docstring was trimmed on the same
standard before a later round reached it.

Sources: XPHB (2024) "D20 Tests" -> Saving Throws and "Rolling 20 or 1",
"Spells" -> Spell Save DC, "Damage and Healing", Rules Glossary "Round Down";
DESIGN.md § Buffs and debuffs, § The estimator and the resolver may never
diverge, § Structural prevention; `docs/decisions.md` § w1e, § w1f, § w1b,
§ w1c, § w1d, § The W1 mid-wave review; `ROADMAP.md` § Sequencing principles 8
and 10, § The W0 debt register rows #35, #36, #37; `CODING_STANDARDS.md`
§ Boundaries, § Smell baseline.

### What the docstrings argued, recorded here by `w1l`

- **`on_forced_save` fires once for the whole set of targets**, not once per
  target, because the DC is one number for the area and a bonus to it applies to
  every save rolled against it.
- **Evasion is not on `on_save_resolved`**: turning a failed save into half
  damage is a damage-side change and belongs to `on_incoming_damage`.
  `SaveResolvedContext.succeed()` is Legendary Resistance — the roll failed and
  the creature declares a success anyway.

## w1h — the 15 conditions, and the clauses that have nowhere to go

The row asked for the 15 combat-relevant conditions as `Effect` subclasses,
with "no `if creature.is_prone` anywhere in the engine" as the acceptance test.
The engine side of that was already won: `w0g2` through `w1g` built the
pipeline without a single condition branch, so this task adds `conditions/` and
changes nothing above it. What it actually decided is how a condition composes,
where a clause that cannot be written goes, and which clauses those are.

### A condition is an `Effect`, and the composed four are subclasses

Four of the fifteen say "You have the Incapacitated condition" in their own
rules text, and Unconscious says "You have the Incapacitated and Prone
conditions". Inheritance expresses that with machinery that already exists:
`HookSource._collect()` walks the MRO base-first, so `Stunned(Incapacitated)`
carries Incapacitated's handlers at Incapacitated's position in dispatch order
and adds its own after them, and `HookSource.__init_subclass__` re-validates
every inherited declaration in the subclass that uses it (`hooks/source.py`).

The alternative — applying Incapacitated as a second effect when Paralyzed
lands — cannot be undone: an effect may queue an application through
`ctx.apply_effect()` but nothing can *remove* another effect, so Paralyzed
expiring would leave an Incapacitated behind that the rules do not grant. The
one place the rules *do* ask for that shape is Unconscious's "When this
condition ends, you remain Prone", and there it is written as what it is, an
`on_effect_expired` handler applying a real `Prone`.

Two consequences of inheritance are worth knowing before touching this package:

- **Handler names must not collide inside one MRO.** `_collect()` keys on the
  method name, so a subclass method sharing a base method's name either
  replaces it (with `@hook`) or raises (without). That is why Prone's two
  handlers are `prone_own_attacks` and `prone_incoming_attacks` and
  Unconscious's is `unconscious_incoming_attacks`: a plain `incoming_attacks`
  on both would have dropped one of them silently in the class that has both.
- **Unconscious declares its own Advantage grant beside Prone's.** The two read
  alike today because Prone's incoming clause is approximated as unconditional
  Advantage (below). They stop reading alike the moment that approximation is
  fixed, and then the rules answer is both at once: Advantage from Unconscious
  and Disadvantage from Prone against a shooter beyond five feet, which the
  `AdvantageLedger` cancels to a straight roll. Inheriting Prone's grant alone
  would have made an unconscious creature *harder* to shoot than a standing
  one.

### The two escape valves are tuples, and they accumulate

`ROADMAP.md` § Standing rules, 2 gives a feature one `NEEDS_HOOK` string and
one `APPROXIMATED` string. A condition is a list of clauses — Petrified has
seven — and one of them failing says nothing about the other six, so both are
`tuple[str, ...]` here and each entry names one clause.
`Condition.__init_subclass__` unions them down the MRO for the same reason
`HANDLERS` is unioned: a composed condition inherits its base's handlers, so it
inherits its base's gaps, and a subclass declaring its own would otherwise
report itself whole.

Nothing in `conditions/` reports a gap in prose. Every entry is data a
collection test reads, which is what `CLAUDE.md` § Architecture promises ("a
collection test lists them") and what keeps the count honest: sixteen
`NEEDS_HOOK` entries, each quoting the clause it could not write, and four
`APPROXIMATED` ones. The sixteen reduce to **eleven** distinct structural gaps
once the clauses that want the same missing thing are merged — six conditions
want a Speed that can be changed and four a save that can be failed — and
Petrified's `APPROXIMATED` entry is a twelfth. Every
entry names the register row that owns it, so the register is the record and
the tuple is the pointer: rows #28 and #37 were already open, #38, #39, #40,
#41, #44, #45, #46, #47, #48 and #49 are new, and two further gaps that are not
clause-level — #42 and #43 below — make twelve new rows in all. (#21 and #27
are each the same gap seen from another file and are cited from the new row
rather than duplicated into it.)

### Petrified is the fourth condition that cannot save, not the third

The row and debt #37 both name three — Paralyzed, Stunned and Unconscious.
XPHB, Rules Glossary "Petrified" carries the same sentence: "You automatically
fail Strength and Dexterity saving throws". So four of the fifteen declare #37,
and the row's count and the register's are corrected in this PR rather than
through a spec PR (`docs/workflow.md` § When the spec is wrong): what the row
*asked* for is implementable exactly as written — declare the gap, do not
approximate it — and only the number of conditions doing so was wrong. A spec
PR would have spent a loop cycle to change a numeral that the quoted sentence
settles.

### Exhaustion: the level is the charge count

Exhaustion is the glossary's own exception to "A condition doesn't stack with
itself", and neither `Stacking` member expresses it. `REFRESH` overwrites
`charges` from the arriving effect, so a second application would set the level
back to 1; `STACK` holds two independent effects, so one Long Rest would remove
every level at once because each instance would consume its own. So the
incumbent counts the arrival itself: an `on_effect_applied` handler at
`Phase.EARLY` increments its own level and vetoes the newcomer, which is the
hook's stated purpose ("Rage extending rather than stacking",
`hooks/definitions.py`) rather than a trick played on it.

The level lives in `Effect.charges`. A count that ends the effect when it runs
out is what `charges` *is*, and `Effect.consume()` is the only public way for
something to end itself — "Finishing a Long Rest removes 1 of your Exhaustion
levels. When your Exhaustion level reaches 0, the condition ends" is then one
call, with the store doing the removal as `creatures/effects.py` insists. A
`level` field of its own would have needed `self._store.remove(self)`, which is
private access from outside the package.

`-2` per level is `PER_LEVEL_D20_PENALTY`, contributed through `ctx.bonus` on
all six D20 Test hooks. Three of those six have no engine caller yet
(`on_ability_check`, `on_death_save`, `on_concentration_check`), and the
handlers are declared anyway: the rule is written about the category, the
registry's six `D20TestContext` hooks *are* the category, and a handler added
when the caller lands is a retrofit that only the author of this file would
know was owed (sequencing principle 8's shape). `exhaustion.py` is the one file
in the package over 60 lines for that reason — eight handlers, none of which is
more than three lines.

### Prone is approximated; the four save conditions are not

The two calls look alike and went opposite ways, so the difference is the thing
to record. Prone's "An attack roll against you has Advantage if the attacker is
within 5 feet of you. Otherwise, that attack roll has Disadvantage" needs the
attacker's distance, which no context carries and `Combatant` cannot be asked
for. Both arms of that clause are *expressible*; what is missing is the datum
that chooses between them. So it is `APPROXIMATED` on the melee arm, because
Prone exists in this simulator to be applied by the Topple mastery and by a
shove, and a Prone that did nothing to incoming attacks would score Topple as a
pure cost — silently, inside a fitted coefficient, which is the failure mode
DESIGN.md § The estimator and the resolver may never diverge is about.

The automatically failed save has no arm to pick: `SaveResolvedContext` has
`succeed()` and no counterpart, so the outcome cannot be written at all, and
`w1g` has already established that adding one is a ruling rather than a mutator
(§ w1g). `NEEDS_HOOK`, as the row asked. The same test separates Frightened's
line-of-sight gate (approximated — the clause has one arm and the gate only
narrows when it applies) from its "You can't willingly move closer to the
source of fear" (declared — nothing refuses a route).

### A second source of a sourced condition is lost

No longer: each application keeps its own caster since § w4i.

Charmed, Frightened and Grappled are written about the creature that imposed
them, which is `Effect.caster`; `SourcedCondition` requires it, because a
`None` there makes the clause skip silently rather than fail. Under `REFRESH` a
second Frightened — a second dragon — slides the incumbent's deadline and keeps
the *first* dragon as the source, since `EffectStore.apply()` copies `duration`
and `charges` onto the incumbent and not `caster`. That is the glossary's "a
recipient either has a condition or doesn't" taken at its word, and the loss is
that one of the two sources is forgotten. `UNIQUE_PER_SOURCE` would hold two
Frightened conditions at once, which the same sentence forbids. Debt #43.

### Petrified's immunity is approximated, not written

"You have Immunity to the Poisoned condition" is a veto on Poisoned's arrival,
which is exact only when Petrified comes first. A creature Poisoned *before* it
is Petrified keeps Poisoned's handlers running, where XPHB, Rules Glossary
"Immunity" says an immune condition doesn't affect you. The review of this PR
found it, and it is declared rather than closed for two reasons.

- **Removing the held Poisoned would be wrong in the other direction.** The
  immunity lasts as long as Petrified does. A Poisoned with an hour left that
  outlasts a short petrification should affect the creature again afterwards,
  and removing it would cure it instead.
- **Suppressing it needs something the store does not have.** Petrified cannot
  answer its own arrival (`EffectStore._announce()`'s snapshot rule), so the
  only code that sees both effects is Poisoned's own `on_effect_applied` and
  `on_effect_expired`. Writing it there would make Poisoned keep a list of the
  conditions that grant immunity to it. The general fix is to switch a held
  effect's handlers off and back on, and that belongs in `creatures/effects.py`,
  outside this task's file set.

Nothing applies a condition through the engine yet (#42), so the loss is
invisible until something does. Debt #49.

### The two condition hooks still have no caller

`on_condition_gained` and `on_condition_lost` have been in the closed registry
since `w0e` and nothing fires them, which this task does not change. The
announcement belongs beside `on_effect_applied`, in `EffectStore`, and the
store holds `Effect`s: telling a condition from an effect there means reading a
field `Effect` does not have, which is a `creatures/effects.py` change this row
does not authorise and `conditions/` may not make. It is the same shape as
`w1c` wiring the two effect hooks that `w0e` had declared with no possible
caller — one package along. Debt #42.

### What the independent test pass found

`CLAUDE.md` § Working rules keeps the author of a change away from its tests,
and on this task that bought two findings and no behavioural disagreement —
every clause's arithmetic matched what the glossary gives, on the first run.

- **Unconscious's "you drop whatever you're holding" was silently absent.** It
  had been filed with the out-of-combat clauses below on the grounds that
  nothing carries an inventory, which is the wrong reading: the clause has a
  combat consequence and `Creature.weapon` exists, so it is *nearly*
  expressible and the honest answer is a declaration. It is now `NEEDS_HOOK`
  and debt #48. The three clauses still undeclared are the ones below, and the
  review named each of them, which is what makes leaving them out a decision
  rather than an oversight.
- **`Exhaustion.level` answered 0 for a state that cannot happen.**
  `Effect.charges` is `int | None` and Exhaustion's `__init__` always sets it,
  so the narrowing was unreachable — and answering 0 would have reached
  `ModifierBag.add(flat=0)`, which raises two frames away about an empty
  contribution. It raises `EngineAssemblyError` here instead, naming the real
  fault (DESIGN.md § Failing loudly).

Two of the pass's own derivations are worth keeping rather than re-deriving.
The breadth of Exhaustion's D20 Test coverage is asserted **off the hook
registry** — every spec whose context is a `D20TestContext`, less the
attacker's side of an incoming attack — so a sixth D20 Test hook cannot land
uncovered, which is the only way `on_death_save` and `on_concentration_check`
are reachable at all before `w1j` and `w5a`. And the row's acceptance test
**tokenises** the engine's sources rather than scanning them for substrings:
five files in `engine/`, `hooks/` and `core/` discuss conditions in prose, so a
substring scan fails on the documentation it is supposed to be ignoring.

The second review found what the first had not: **Initiative is an ability
check** (XPHB, Rules Glossary "Initiative": a Dexterity check), and
`on_initiative_roll` is dispatched instead of `on_ability_check`, not as well
as it. So Poisoned and Frightened, whose Disadvantage covers "ability checks",
hook both, the same way Exhaustion does.

### What it cost the benchmark

Nothing, and it was not priced. `ROADMAP.md` § Sequencing principles, 10 names
`w1b`, `w1c`, `w1d`, `w1i` and `w1j` as the W1 rows that run the spike paired;
`w1h` is not one of them and the reason holds on inspection: no file on the hot
path is touched, and `tools/spike_features.py` is a fixed configuration of
twenty-five fixtures that this package does not join. A condition attached to a
creature costs exactly what any other `HookSource` costs, which `w0i` measured.

### What this task deliberately did not do

- **Nothing outside `conditions/`.** Every clause that wants a mutator, a field
  or a caller in `hooks/` or `creatures/` is declared instead (#28, #37–#47).
  The one that was tempting is `SaveResolvedContext.fail()`, which four
  conditions need and `w1g` had already refused for the right reason.
- **No condition queries anything about another creature.** Grappled's "the
  condition ends if the grappler has the Incapacitated condition" (XPHB,
  "Grappling") and Invisible's "unless the effect's creator can somehow see
  you" both need to ask a second creature what it is carrying, and `Combatant`
  is a read-only view with no store behind it — the same wall `apply_pending()`
  hit in `w1c` and the roster `w2c` owns answers.
- **No out-of-combat clause.** Charmed's social Advantage, Incapacitated's "You
  can't speak", Petrified's weight and ageing, and Unconscious's "You're
  unaware of your surroundings" are not modelled and are not debt: there is no
  task that would retire a row for them, which is #27's own argument — a debt
  row nobody can retire is worse than no row. Blinded's and Deafened's ability-
  check clauses *are* declared, because `on_ability_check` exists and what is
  missing is a mutator (#38), and so is Grappled's drag-and-carry, because
  movement is already owed (#28).
- **No `source_ref` field.** `features/base.py` is `w3a`'s and that is where
  the field is designed; the quoted rules sentence is in each handler's
  docstring beside the code it governs until then.
- **No `Perturbation` profile.** `w3f` closes that vocabulary and `DESIGN.md` §
  Buffs and debuffs names the scorer as its only reader; declaring keys for
  fifteen conditions against a vocabulary that does not exist is the retrofit
  that sequencing principle 8 warns about, pointed the other way.


## The PR, review and retro skills

Three skills from Matt Pocock's *Fixing the PR Bottleneck* (AI Engineer, 2026;
[mattpocock/skills](https://github.com/mattpocock/skills), MIT), adapted rather
than vendored. The talk's argument: implementation is overloaded and review is
underloaded, so standards belong to the reviewer, and a retro turns each round
of review into a check or a rule so the next task does not repeat it.

- **The checklist moved to `CODING_STANDARDS.md`.** It was
  `.claude/skills/pr-review/SKILL.md` (§ w0a, The review workflow's two
  reviews); that file is now the procedure and the root file is the standard, so
  the retro edits a document and not a skill. `CLAUDE.md` was left whole: moving
  review-only rules out of it is the retro's "CLAUDE.md" candidate, and the
  first gate that runs it decides what goes.
- **Two axes, one pass in CI.** Upstream `code-review` runs Standards and Spec as
  parallel subagents. CI keeps `--disallowedTools Agent,Task` for the reason in
  § w0a, so there the axes run in sequence and are reported under separate
  headings; the skill fans out only where subagents can return. Spec is the
  ROADMAP row named by the branch, which is what `/next-task` step 2 already
  criticises — the reviewer now checks the implementation against it too.
- **The retro runs at every `⏸` gate**, inside `/plan-review`, not after every
  task — `docs/workflow.md` § Token cost. Its edits ride the gate's PR, except a
  `.github/workflows/` edit: a gate that carried one would stop the loop and go
  unreviewed. (Superseded by #40: the loop never commits a workflow edit and
  proposes it in `docs/questions.md` instead, `docs/workflow.md` § Merge
  authority.)
- **The PR body is `pr`'s**, with a Bookkeeping section appended for what
  `/next-task` already required. Merge Danger's one-way doors are named for this
  repo: the frozen registry, seeded output, closed vocabularies, the contract.

Upstream's `GLOSSARY.md` and `writing-for-agents` were not brought in: `DESIGN.md`
is the vocabulary and `CLAUDE.md` § Working rules is the writing guide.

## w1i — the event log, and what a record per roll turned out to cost

`core/log.py` is a list of tuples and a level. What needed deciding was the
shape of a record, how a writer skips one, and how far to wire the writers.

### A record is a tuple of names and values

A record is `(kind, *fields)` with a lowercase string kind, which is the
row's "tuples; formatting deferred to the reporter" taken literally. It holds a
creature's *name* and never the creature: a record is read after the fight has
moved on, and a reference to a mutable `Creature` would report its hit points at
read time rather than at write time. Enum members (`Outcome`, `DamageType`) are
kept as members, because they are immutable and their serialised spelling is
the reporter's decision (`rules/enums.py` gives them lowercase values for it).

The kinds live with their writer — `ATTACK`, `ATTACK_ROLL` and `DAMAGE_ROLL` in
`engine/attack.py`, each documented with its field order — rather than in a
closed enum in `core/`, which sits below every package that would write one and
cannot know what an attack is. That is a first cut: when `w2g`'s reporter reads
records from five writers, a vocabulary in one place may be worth its import,
and nothing here prevents moving the constants.

### The writer asks before it builds

`--log-level=summary` keeps what an attack came to and skips the d20 and the
damage dice under it. The skip is the writer's: it reads `log.full` before it
builds the tuple, so a skipped record costs a slot read rather than an
allocation thrown away inside a method. `write` is the list's own bound
`append`, so a kept record costs one C call and no Python frame. Both are why
`full` is a slot and not a property, and why it is kept from disagreeing with
`level` by refusing every assignment after construction rather than by a
property the writer would pay a frame for on each read. The first review
round found the two writable and able to drift.

### How far the writers go

Only the attack pipeline writes, and that is debt #50 (`docs/questions.md` #6
has the choice). `resolve_attack()` takes `log` as it takes `trigger`: optional,
and `None` costs one identity test per record site. The `ATTACK` record is
written after `on_attack_resolved` is sealed, so an attack that raised part-way
leaves no result in the log; a vetoed attack writes one with `outcome` `None`,
at both levels, because "prevented" is a result and not a roll.

### What it cost the benchmark

Priced as sequencing principle 10 asks, with the deterministic witness first.

**The witness.** Over the fixed 200-encounter profiled run (6,000 attacks, 3,934
of them dealing damage), the call count moves from 1,483,283 to **1,489,683 at
`summary`** and **1,503,551 at `full`**, comparing like with like across
§ w1g's two-valued keying artefact. `summary`'s 6,400 are one `append` per attack
plus the per-encounter `clear()`; `full` adds one `append` per attack roll and an
`append` and a `dict.items()` per damage roll, 6,000 + 2 × 3,934. Every added
call is a C builtin except the 200 `EventLog.clear()` frames, one per encounter
reset. `resolve_attack()`'s cumulative time read 0.67–0.71 s before, 0.61–0.67 s
at `full` and 0.67–0.69 s at `summary` over three runs each: inside its own noise.

**The rate agrees.** Eight interleaved triples on one container, unlogged
baseline then `full` then `summary`: medians of **+0.1% at `full`** (ratios −7.3%
to +7.1%) and **+0.2% at `summary`** (−3.8% to +9.6%) against the baseline, and
−0.6% between the two levels. None of it is distinguishable from zero.

**So the row's question has an answer, and it is neither.** It asked whether
the skip is the thing that has to be cheap or the record is. Both are: a record
is at most three C calls and the skip is one attribute read, in a run that
makes ~250 calls per attack. DESIGN.md § Levers credited `--log-level=summary`
with "~2–3× on its own", and that figure is the cost of formatting a string per
roll, which tuple records never pay; the third review round caught the sentence
still standing, and § Levers now says what is measured here. What `summary`
buys now is memory: `full` holds
about three records per attack. That is `w2g`'s concern, since the runner decides
whether a log outlives its iteration.

### What this task deliberately did not do

- **No writer outside `engine/attack.py`** — debt #50, `w2c`.
- **No time on a record.** No attack context carries a `TimeKey` (§ w1c), so
  order in the log is the only clock; the round and turn records that give a
  reporter boundaries are the turn loop's to write.
- **No serialisation.** JSONL for `trace` and the provenance a `SimResult`
  carries are `w2g`'s; a tuple of names, numbers and enum members is what they
  will be read from.

## The W1 late-wave review

`w1g`, `w1h` and `w1i` landed between this gate and the mid-wave one. The model
is § The W0 plan review. **Nothing measured moved a number the plan assumes**:
`w1g`'s witness added no call, `w1h` is off the hot path, and `w1i`'s records
cost nothing the rate could see (§ w1g, § w1h, § w1i). The projection over the
budget stands where § The W1 critical-path review put it, and `w1k` still
settles it. What moved is the row behind them: `w1j` was written before the
three tasks it now has to build on, and could not be done from what it said.

### `w1j`'s file cell was narrower than its done-when

The row produced `engine/dying.py` and `engine/healing.py` and asked, in the
same row, for `resolve_damage()` to fire `on_reduced_to_zero` — which is
`engine/damage.py`, debt #8's own file. That is the third row in a row whose
Produces cell omitted a file its done-when had to change: § The W1 mid-wave
review found it in `w1g`'s, and `w1i` wrote to `engine/attack.py` and
`tools/spike.py` past a cell that named `core/log.py` alone and recorded the
judgement as `docs/questions.md` #6. Reading the cell against the code is now
part of `/next-task` step 2 and of this gate's own third question, and `w1k`'s
cell, which named a measurement and not the `tools/` files the re-measure
wires, is corrected on the same reading.

Three more things the landed tasks oblige of `w1j`, each now in its row:

- **Consciousness is a condition now.** `w1h` landed `Unconscious`, including
  the "you remain Prone" handler, and a row that says "a heal at 0 HP restores
  consciousness" would otherwise be built beside it rather than on it. `w1j`
  depends on `w1h` and applies the real condition. That makes it the first
  engine code to apply a condition, which debt #42 had said was `w2b`; the row
  stays `w2b`'s, since retiring it means telling a condition from an effect in
  `creatures/effects.py`, and the gap is exact until a feature hooks
  `on_condition_gained`.
- **`Creature.is_alive` answers from hit points and names `w1j` in its
  docstring**, and `engine/triggers.py` and the spike read it. Once a creature
  at 0 can be dying rather than dead, what that property answers is a decision
  with readers, and which creatures make death saves at all is a fact nothing
  carries: DESIGN.md's stop condition says a PC, and a `StatBlock` cannot say
  which creatures are PCs. Both are `w1j`'s to settle, and the change to fight
  length is a pricing question.
- **The third D20 roll.** § w1g kept its two helpers as private copies of
  `engine/attack.py`'s and named the third copy as the moment to extract them.
  A death save is that copy, so extraction into a new `engine/d20.py` is in
  scope rather than a choice `w1j` would have to make outside its files.

### Two hooks nothing fires, and nobody owned

`on_kill` fires at the moment `on_reduced_to_zero` does and was named by no row,
so it rides `w1j` beside debt #8. `on_ability_check` has been hooked by three of
`w1h`'s conditions and fired by nothing; initiative fires its own hook and the
2024 Grapple and Shove are saves, so the first check the plan rolls is
stabilising a dying creature — a Wisdom (Medicine) check. That overturns
§ w1g's "nothing before `w2b`'s actions rolls one — a combat simulator rolls no
skill check" on both counts: `w1j` comes before `w2b`, and stabilising is a
skill check. It is debt **#51**: `w1j` builds the roll and fires the hook, and
`w2b`, the row that builds actions, wraps it in the Action an APL takes, so the
stabilise has one roll and one action rather than two owners of either.
The other uncalled hooks — turn, round and encounter boundaries, movement,
rests, concentration and casting — are each inside a row that names the thing
they announce.

### The arm-order finding lived only in its record

`w1g` found the within-pair order worth about 3% of the rate and handed `w1k`
"alternate the arms". It said so in § w1g alone, and `w1i`, the next priced
task, ran its triples in one fixed order. `w1i`'s conclusion survives, because
its witness carried it, but a method that reaches the plan only through one
record reaches the task after it by luck. Sequencing principle 10 now says it,
together with the keying artefact that sets the witness's resolution.

### Retro

Three PRs and six review rounds between them — one for `w1g`, two for `w1h`,
three for `w1i` — with no red CI run and nothing sent to the register by the
round cap. Most of what the rounds found was prose held to `CODING_STANDARDS.md`
§ Citations and comments (`w1g`'s four findings, `w1i`'s first two rounds); the
rest was one rules reading (`w1h`: Initiative is an ability check), one
writable field (`w1i`: `EventLog`'s level), and one DESIGN.md sentence a
measurement had falsified (`w1i`: § Levers).

- **`/next-task` step 2 reads the Produces cell against the code**
  (`.claude/commands/next-task.md`), and `/plan-review`'s questions 2 and 3 say
  what this gate looked for (`.claude/commands/plan-review.md`). Both are the
  finding above, made where the next reader of a row looks.
- **Sequencing principle 10 carries `w1g`'s method** (`ROADMAP.md`), for the
  reason in the section above.
- The prose findings are not a new standard: they are
  `CODING_STANDARDS.md` § Citations and comments applied as written, and the
  file they keep being found in — a new module copying a sibling's "Not here:"
  paragraph — is exactly what `w1l` cuts. No check is proposed: the mechanical
  candidate is `w1l`'s own AST test, which lands with it.

Sources: `docs/decisions.md` § w1g, § w1h, § w1i, § The W1 mid-wave review;
`ROADMAP.md` § Sequencing principles 10, § The W0 debt register rows #8, #42,
#51; `docs/questions.md` #6; PRs #45, #46, #50.

## w1j — dying, death saves, healing, and the third D20 roll

Three new engine files — `engine/dying.py`, `engine/healing.py`, `engine/d20.py`
— and `resolve_damage()` handing them a creature at 0. What needed deciding was
who dies at 0, what "alive" answers once dying is a state, where the drop fires
relative to the damage hooks, and how much of the third D20 roll to extract.

### Who rolls death saves is a constructor fact, named as the initiative names it

`Creature(player_character=...)`, default `False`. DESIGN.md § Context says a
PC rolls death saves; nothing on a `StatBlock` says which creatures are PCs, and
a stat block is what a creature *is*, where being a player character is what a
build loader *says* about one — so the fact is the creature's, beside
`initiative`, not the stat block's. It carries the name `InitiativeKey` already
uses for the same fact (`core/timeline.py`), so `w2c`, which builds the key,
reads one field rather than reconciling two. The default is the monster's
because the cost of a wrong default is asymmetric: a PC built without the flag
dies at 0 and the fight ends visibly early, where a monster built with it would
lie on the floor making death saves while the party's damage went into it.

Anything that is not a PC **dies at 0**: `dropped_to_zero()` calls `Creature.die()`,
and `damaged_at_zero()` does the same for one somehow left at 0 alive. DESIGN.md
settles that in the same sentence that settles the PC's.

### `is_alive` is not hit points, and its readers wanted `is_down`

`is_alive` is now `not dead`: a creature at 0 making death saves is alive, by
the rules' own wording (it dies on the third failure). Every reader was re-read
against that and **none of them meant it**. The two movement checks in
`engine/triggers.py` ask whether an opportunity attack ended the move, which a
drop to 0 does whether or not the mover is dying; the watcher filter asks
whether a creature can take a reaction, which an Unconscious one cannot; the
spike's `enemies.*` selectors and the skeleton's loop ask whether there is still
something to hit. All of those are `is_down` — hit points at or below 0 —
which is the answer `is_alive` gave before, so **the spike fights the same
fights**: the witness below shows identical outcomes. The one reader that wants
both is `allies.down`, the APL's Healing Word target, which is alive *and* down:
a dead ally is not a heal target.

`dead`, `stable` and the two tallies are **read-only on `Creature`, moved by six
named methods** (`die`, `revive`, `reset_death_saves`, `stabilize`,
`succeed_death_save`, `fail_death_save`), because they carry two invariants — three failures is
dead, three successes is Stable with both tallies reset — and
`CODING_STANDARDS.md` asks for a count with an invariant to have named writers.
The first cut had them as plain slots, and the review showed that writing three
failures by hand left a creature dying with nothing to notice. The creature
keeps the invariants; `engine/dying.py` decides when a rule moves them and fires
the hooks.

### The drop fires between the hit points and `on_damage_taken`

`resolve_damage()` sets hit points to 0, then `dropped_to_zero()` fires
`on_reduced_to_zero`, settles the victim (Unconscious, or `Creature.die()`), fires
`on_kill` for the attacker, and only then does `on_damage_taken` fire. So a
`prevent()` handler (Relentless Endurance) reads a creature at 0 and leaves it
at 1, and an `on_damage_taken` handler reads the hit points the event ended on
rather than an intermediate 0. `overflow` is the damage left over after hit
points ran out, and temporary hit points have already been spent by then — it
is what the Instant Death sentence compares against the maximum.

`on_kill` fires when the creature *dropped*, not when it died: "reduce a
creature to 0 Hit Points" is what Great Weapon Master's Hew says, and a PC that
drops and starts dying is reduced to 0 all the same. It does not fire for a
dying creature finished off by damage at 0, which was not reduced to anything.

**Vetoes are refused everywhere but `on_heal`**, for `engine/attack.py`'s and
`engine/saves.py`'s reason: none of the other five moments can be called off,
and each refusal names what a feature does instead. A heal can be: "can't
regain Hit Points" is a rules effect (2024 Chill Touch), so a veto on `on_heal`
returns zero.

### Damage at 0 counts what got past temporary hit points

`damaged_at_zero()` is handed what reached hit points, and is not called when
temporary hit points absorbed the whole hit. The glossary settles it: at 0 hit
points temporary hit points "can still absorb damage directed at you while
you're in that state" (XPHB, Rules Glossary, "Temporary Hit Points"), so damage
they absorbed is not damage that fails a death save or kills outright. The
first cut passed the whole mitigated amount, on the analogy of `on_damage_taken`
firing for an absorbed hit (§ w0g2); the independent test pass found the
sentence and the two tests that pin it.

`critical` is a new keyword on `resolve_damage()`, because "If the damage is
from a Critical Hit, you suffer two failures" needs to know, and nothing else in
the damage pipeline does. `engine/attack.py` passes it on a hit — one argument
beyond the row's "edited only to import", recorded as `docs/questions.md` #7.

### The dying Unconscious is its own class, `Downed`

The row asks for the real condition, and `w1h`'s acceptance test forbids any
condition's name in `engine/`. The test's claim is "no `if creature.is_prone`":
a condition is behaviour the engine dispatches to and never a flag it branches
on. Subclassing one is neither, so the test exempts exactly that identifier in
exactly `engine/healing.py` and stays as strict everywhere else.

**`Downed` subclasses `Unconscious` rather than applying it.** Since § w4i the
reason is `_wake()`, which ends the drop's Unconscious and not a spell's and tells
them apart by the class. When this was written it was also that
`Unconscious` stacked `REFRESH`: applied to a creature that already holds one
— from a spell, say — the dying condition merged into the spell's effect, so
the spell ending left a dying creature conscious and a heal stripped the
spell's condition. A different class is a different stacking key
(`creatures/effects.py`), so the two are held apart and each ends on its own
terms; holding two is harmless because everything `Unconscious` grants is
idempotent (DESIGN.md § Structural prevention). The fourth review round found
the merge. `Downed` lives in `engine/healing.py`, beside the removal, because
the death save's natural 20 regains a hit point through `heal()` and
`engine/dying.py` importing `engine/healing.py` is the only direction the two
can import in.

**A dead creature regains nothing and `on_heal` does not fire for it.** Death
in the rules is undone by magic that revives, which is not healing, so a heal
aimed at a corpse is a wasted action and returning zero is how the APL sees
that. Nothing revives a creature yet; whatever does will clear `dead` itself.

A natural 20 goes through `heal()` rather than setting `hp = 1`: it is
regaining hit points, so `on_heal` fires for it and waking up happens in the one
place it is written.

### The D20 helpers, extracted at the third copy

`engine/d20.py` holds `modifier_total()`, `roll_d20()` and `settle()`, which is
§ w1g's prediction taken up. `engine/saves.py` now uses all three and
`engine/dying.py` uses all three twice (the death save and the Medicine check).
**`engine/attack.py` imports `modifier_total()` and keeps its inlined roll and
its own `_seal()`**: the roll is three lines on the hottest path in the project,
and `_seal()` is not the same helper — it closes the context and reads the
frame directly, which is what `w1f` priced (§ w1f). An import of a module-level
function costs what calling the private copy did, which is why the witness
shows the 12,000 calls moving name and not count.

### What it cost the benchmark

Priced as sequencing principle 10 asks, with the deterministic witness first.

**The witness.** Over the fixed 200-encounter profiled run at seed 0, the whole
run's call count went from **1,504,052 to 1,502,340**, the same under three
`PYTHONHASHSEED`s, with an identical fingerprint of every encounter's closing
hit points and an identical next draw from the generator afterwards — **the same
fights**. The per-function diff accounts for every call: −3,941 `max()` (the
clamp `resolve_damage()` no longer makes on every instance of damage), +1,600
`is_down` reads (`allies.down` now asks two questions), +1,600 for the spike's
reset clearing death on the hero and its three enemies (`revive()` and the
`reset_death_saves()` it calls, 200 times each), +29 for the one drop to 0 the run contains (one
`on_reduced_to_zero`, one `on_kill`, their contexts and settles), and −999 in
the generated `__init__` row that § w1g identified as cProfile's keying
artefact. `resolve_damage()`'s cumulative time read 0.133 s before and 0.128 s
after: inside noise. So the drop is off the hot path in this configuration —
one per 200 encounters — and what is on it got one call cheaper.

**The rate agrees, after the harness was found first.** Sixteen pairs with
alternating order, the baseline in a worktree and the change in the main
checkout, gave a median of −3.6% — against a witness with fewer calls. Sixteen
more with **both arms in sibling worktrees**, same venv layout, gave **+2.3%**
(ratios −6.5% to +4.2%; base-first +1.9%, change-first +2.3%; baseline 21.9k–
24.7k). The checkout an arm runs from was worth about 6% on this container,
which is a fourth harness artefact for `w1k` to control beside § w1g's arm
order: **run both arms from the same kind of directory**. Not distinguishable
from zero, and the witness says why.

**So `w1j` adds nothing to the shortfall `w1k` is totalling.** If the real
encounter loop drops creatures far more often than the spike's one per 200
encounters, each drop costs two dispatches and two context allocations, which
`w1k` can price per call against `w2c`'s count.

### What this task deliberately did not do

- **Nothing calls `death_save()` at the start of a turn.** "Whenever you start
  your turn with 0 Hit Points" is a turn boundary, and the boundaries are
  `w2c`'s; this file supplies the roll it calls.
- **A dead creature keeps its effects**, its Unconscious included. Nothing reads
  them once `dead` is set, and what ends at death is a question about
  concentration and summons that `w5a` and `w6a` meet first.
- **No "regains 1 hit point after 1d4 hours"** for a Stable creature: hours are
  `w6a`'s rests.
- **`on_condition_gained` still does not fire** for the Unconscious applied here
  — debt #42, `w2b`'s, as its row says.
- **No log records** for drops, death saves or heals — debt #50, `w2c`.
- **The Medicine check adds the bare Wisdom modifier** — debt #36, widened to
  skills, `w2f`.
- **Exhaustion's sixth level could not kill** — debt #44, narrowed to the
  missing mutator, which is `ctx.follow_up()` (§ w3t).

Sources: XPHB (2024) "Dropping to 0 Hit Points" (Instant Death, Falling
Unconscious, Death Saving Throws, Rolling 1 or 20, Damage at 0 Hit Points,
Stabilizing a Character), "Damage and Healing" -> Healing, Rules Glossary
"Temporary Hit Points"; DESIGN.md § Context; `docs/decisions.md` § w0g2, § w1f,
§ w1g, § w1h, § The W1 late-wave review; `ROADMAP.md` § Sequencing principles
10, § The W0 debt register rows #8, #36, #42, #44, #50, #51.

## w1l — docstrings cut back to their own code

`CODING_STANDARDS.md` § Citations and comments' first rule applied to every
docstring and comment in `src/` and `tests/`, which the rule had left to this
task rather than to every PR that touched a file.

**Where an argument went.** Almost everything cut was already recorded in the
section the module's row in `CLAUDE.md`'s table names, and the code now points
there. What was argued only in the code — twenty-odd items, none of them a new
decision — is written into the section it belongs to, under each section's
"What the docstrings argued, recorded here by `w1l`" heading, so a pointer to
§ w0e from `hooks/registry.py` still finds `UnknownHookError`'s reason in § w0e.
Inbound pointers aimed at removed prose were moved with it, in
`docs/decisions.md`, `ROADMAP.md` and `CLAUDE.md`. Passages that record what a
docstring *said* at review time — § The W0 plan review, § w0g3, § The W1
mid-wave review — stay history, put in the past tense where they had been
present.

**"No code changes" was checked mechanically, not read.** Every module under
`src/` and `tests/` was parsed at the milestone branch's head and at this
branch's, with every bare string statement removed and a body left holding
only `pass` or `...` treated as empty, and the two `ast.dump`s compared: 80
modules, 0 differ. It is not committed as a standing test, because it compares
a tree against a fixed earlier commit, and once this diff merges there is no
"before" for it to read; the standing guards remain `CODING_STANDARDS.md`
§ Citations and comments on lines a diff adds, and review.

**What was kept** — what a function takes, does, returns and raises; the trap in
the line beneath a comment; one-line pointers; XPHB citations of the rule the
code implements; golden arithmetic in tests (standing rule 4); and phrases other
files quote word for word, such as `Context`'s drain sentence and the snapshot
rule. Error-message strings that say "see the module docstring" are values, not
prose, and were left; `engine/triggers.py`'s module docstring still names the
refusal they point at.

## w1k — the M0 re-measure, and the shortfall it attributes

**Verdict: M0 is missed on measurement, by about a quarter, and the budget is
not revised.** With the real W1 substrate wired into the spike, the hostile
configuration runs at **0.703 of the W0 tree's rate** on one container — which,
carried onto the ~31.5k `w0i` measured on its own machine, is **~22.1k against a
30k budget**. The shortfall is attributed below to three costs, each with its
own lever and an owner, and the question a second revision would answer is put
to the human (`docs/questions.md` #10) rather than taken by the loop.

### What was wired, and what was left a stand-in

Debt #15 is retired. `tools/spike.py` now:

- gives the hero a real `rage` pool (DESIGN.md § Resources' shape, five uses)
  and the nine full-caster slot pools of a level-12 caster;
- takes the APL's `rage` by spending a use and applying `SpikeRage`, a real
  `Effect` lasting `until_end_of_next_turn_of` the hero and refreshed from
  `on_declare_attack` — one of the three hooks DESIGN.md § Durations names;
- answers `self.raging` by asking the store and `self.slots.highest` with
  `spells.highest()`, and has Divine Smite spend `spells.spend(1,
  allow_upcast=True)` each time it lands;
- calls **both sweeps for every creature's store at every turn**:
  `expire_before(start)` before the turn and `expire_after(end)` after it, four
  turns a round — 32 calls a round. That count is the naive correct one (an
  effect anchored on any seat can be held by any creature) and the upper bound;
  the real one is `w2c`'s, which is why the per-call price is recorded beside it.
- clears every store and recovers the pools on `reset()`, inside the timed
  region, as it already reset hit points.

**The slots are sized so the fight does not change.** Sixteen slots at level 12
against at most fifteen hero swings, spent lowest first, keep `highest()` at 6
for the whole encounter, so the smite gate answers exactly as the stand-in's
constant 5 did. The witness confirms it: every encounter's closing hit points
and the generator's next draw are identical before and after, so the delta below
is the substrate's cost and not a different fight. Two consequences of that
choice, both reachable only by changing the configuration: a critical hit
smites whatever `highest()` says, so a hero out of slots would raise
`EconomyError` from `spend()`; and the smite lands on every hit the gate allows,
up to three a turn, where XPHB Divine Smite is cast as a Bonus Action and so
lands at most once — the fixture spends about three times the rules' rate. That
is the pessimism `w0i` chose for the rider, now paid in pool arithmetic too.

**What stays a stand-in**: `SpikeState.marked` (Hunter's Mark's target, by
name), and `raging()` itself — a store scan that the State pattern would not
need, because a real Rage carries its rage-dependent handlers and nothing asks
whether it is up (DESIGN.md § `Effect` and `Condition`). Four fixtures ask it
anyway, because `w0i`'s twenty-five sources are the configuration and moving two
of them onto the effect changes the attached count. A store's clock is not
reset by `reset()`; the first sweep of the next encounter moves it back to round
1 before anything is applied, so nothing resolves against a stale clock.

### The witness

Over the fixed 200-encounter profiled run at seed 0, both arms run the same way
from sibling worktrees: **1,503,280 calls before, 2,035,086 after** (+35%), the
same fights. The per-function diff names every source: `SpellSlots._slots` and
the generators and `current` reads it drives (~150k, from `highest()` asked on
2,604 non-critical hits and `spend()` on 2,876 smites); the 32,000 `_sweep`
calls and the two public methods in front of them; `TimeKey._ordinal` and the
Python-level `Enum.value` it reads, on the 7,800 sweeps that find Rage held; the
9,617 `raging()` scans; 3,000 refreshes; 3,475 `ResourceSpentContext` dispatches;
and the dispatch-table re-sorts that 200 attaches and 199 detaches cost.

### The rate, and the attribution

Twelve rotated triples on one container, all three arms in sibling worktrees
(§ w1g's arm order and § w1j's checkout both controlled):

| Arm | Median | Ratio to W0, median (span) |
|---|---|---|
| `main` — W0 complete | 29,078 | — |
| the milestone branch before this task | 27,955 | 0.959 (0.885–1.029) |
| this task | 20,168 | **0.703** (0.634–0.787) |

This task against the branch before it is **0.730** (0.641–0.836), and eight
rotated rounds of five arms — the task with each of the three costs removed in
turn — attribute it, as microseconds per resolution taken back by the removal:

| Removed | µs/resolution (span) | Per-call prices × counts |
|---|---|---|
| the slot pools (gate reads 6, smite spends nothing) | **6.5** (2.5–10.6) | 2.5 |
| Rage as an `Effect` (a flag again; empty sweeps still run) | **7.1** (3.0–10.0) | 3.0 |
| the sweeps (Rage held but never swept) | **4.1** (−2.3–11.7) | 1.4 |
| all of it | 14.6 | 5.8 |

The per-call prices, median of seven runs of 100k on the same container:
`expire_before`/`expire_after` on an empty store 0.09 µs, on a store holding an
effect not yet due 0.90/0.66 µs; `raging()` 0.29–0.39 µs; `Effect.refresh()`
0.94 µs; `spells.highest()` 1.81 µs; `spells.spend(1, allow_upcast=True)` 3.56 µs;
building, applying and removing a `SpikeRage` 26.2 µs; `recover(LONG_REST)` over
ten pools 2.06 µs.

**The cross-check disagrees, and uniformly.** The row asked for the
multiplication to be checked against the re-run because a disagreement would
catch a stand-in wired wrong. The multiplication explains 5.8 µs of 14.6, but it
falls short by the same factor of about 2.5 on each of the three costs, which a
miswired component would not do: it would disagree on one row. Disabling the
garbage collector moves neither arm, so it is not allocation. What it says is
that a per-operation price taken in a tight loop underprices the same operation
inside the encounter by about 2.5× on this container — `w1b`'s method, which
this row was told to multiply, is a lower bound. **Price a cost by removing it
from the spike, not by timing it alone**; the ablation is what attributes here.

### The decision

The row allows the shortfall to be accepted or revised away. **It is accepted
and not revised**: the budget stays at 30k and `test_the_spike_meets_the_m0_budget`
now fails when asked, which is the true state. Lowering the budget a second time
is the edit `w0i` said must not be made quietly and DESIGN.md § Biggest risks
names as the failure mode, and a loop with no human in it is not where it gets
made; `docs/questions.md` #10 puts it to the human with the numbers.

What makes the acceptance an action rather than a shrug is that each cost has a
lever, a measured upper bound and an owner — debt #53, #54 and #55, all owned by
the M0 / W1 milestone review, which writes the W2 rows they would land in:

- **#53, the slot queries** (~6.5 µs). `Resources.spells` builds a facade per
  access and `SpellSlots` walks every pool through a generator on every
  question; a slot table built once in `add()` is the engine-side lever, and the
  fixture's three-smites-a-turn is the configuration-side one. Neither was taken
  here: the first is `creatures/resources.py`, outside this row's files, and the
  second makes the spike do less work, which needs its own pricing.
- **#54, Rage as an `Effect`** (~7.1 µs). Per encounter, one apply and one
  remove at ~26 µs; per swing, a refresh building a `TimeKey` and an `Expiry`;
  per question, a store scan. The scan is this spike's artifact; the refresh and
  the attach are what every duration-carrying feature in W4 will pay.
- **#55, the sweep count** (~4.1 µs). 32 calls a round at 0.09 µs empty and up to
  0.9 µs holding something, of which `TimeKey` comparison through `Enum.value` is
  a visible part. `w2c` owns the multiplier and can sweep only the stores that
  hold something.

Taken together they are larger than the gap: removing all three gives the
branch's pre-task rate back, ~0.96 of W0's, which projects to ~30.2k.

Sources: ROADMAP `w1k`, § Sequencing principles 10; DESIGN.md § Performance,
§ Biggest risks; § w0i, § w1b, § w1c, § w1g, § w1j, § The W1 mid-wave review.

## The M0 / W1 milestone review

`w1j`, `w1l` and `w1k` landed since the late-wave gate, and W1 with them. The
model is § The W0 plan review. **One measurement moved a number the plan
assumes, and it is the one M0 is about**: `w1k` measured the budget missed by
about a quarter (§ w1k). Everything else this gate changed follows from that
or from the seven debt rows the earlier gates filed against it.

### The shortfall: levers first, budget untouched, W2 not held

`w1k` accepted the shortfall without revising the budget and filed three costs
against this review (#53–#55). What it left open is whether W2 waits. It does
not wait on a number; it waits on one task. **`w2i` runs first** and takes the
engine-side levers § w1k names — the slot table, the `refresh()` that rebuilds
what it holds, the ~26 µs apply and remove (whose lever turned out to be in
`hooks/dispatch.py`, § The `w2i` spec correction), and `TimeKey` comparison through
`Enum.value` — which depend on nothing W2 builds. Every W2 row that prices itself would
otherwise price against a larger deficit than it need be, and the
levers are cheap and come with a measured upper bound.

Holding W2 until the rate is back over 30k was rejected: removing the three
costs *entirely* gives back about 0.96 of W0's rate (§ w1k); `w2i`'s levers
only shrink them, and the main part of #55, the sweep count, is `w2c`'s and
could never land under a hold — so a hold on the number might never clear, and
only the human can lift it. Changing the spike's configuration — one smite a turn, as
XPHB Divine Smite's Bonus Action allows, or dropping the `raging()` scan — was
rejected for `w2i` too: it makes the hostile configuration do less work, which
revises the measurement rather than the engine. So #53 and #54 are split the
way #55 is: `w2i` retires their engine halves, and their configuration halves
are owned by the M1 / W2 milestone review, which decides them with `w2i`'s
re-measure in hand and records the choice in `docs/questions.md`. `w2i`
measures against the same W0 commit `w1k` did, `d71e619`, because `main` stops
being W0 when this milestone merges. `docs/questions.md` #11 records the choice.

**`w2c` and `w2e` no longer compare against "`w0i`'s number".** Both rows asked
the benchmark to come in at or under it, which was a regression test while the
rate cleared the budget and is now a test neither row can pass or fail by its
own work. Each prices itself against the branch before it, with a witness, as
every W1 task did (sequencing principle 10). The absolute number is still
carried, by `w2i`'s re-measure and by `docs/questions.md` #10.

### The four rows filed against this gate

- **#31 and #43 move to `w3f`, via `w3e`.** Both ask what an effect remembers
  when it is applied again — the incumbent a refresh replaces, the second source
  of a condition — and both are choices about the effect model rather than
  patches to it. Nothing in W1 or W2 needs the answer, except `w1j`'s dying
  Unconscious, which met #43's shape and stepped round it by being its own class
  (§ w1j, `Downed`) — a workaround for one engine-applied condition and not for
  authored ones. The paper pass is the first moment the project can see whether
  any feature needs either answer, and `w3f` is the last moment it is cheap to
  give one, so that is the owner.
- **#33 is retired by a ruling: v1 is an open field.** No wave plans terrain,
  and § w1d built line of sight against an `opaque` set nothing fills. The ruling
  is in DESIGN.md § Settled decisions (Positioning). The parameter stays — it
  costs nothing on the path and is where a cover rule plugs in — because cutting
  landed code is not a gate's edit (`docs/questions.md` #12).
- **#52's three wording fixes are made**: sequencing principle 10 uses § w1g's
  "worth about 3%"; § w1g's "No ability checks" bullet points at the late-wave
  review that overturned it; #49 says "as an action".

### M1 had no owner for its golden, and a Fighter nothing builds

M1 is "a level-5 Fighter with a greatsword kills a dummy, golden-verified". No
W2 row authors a Fighter feature, which is right — features are authored only
after W3's freeze — and no W2 row produces the golden, which is a gap. The M1
blockquote now says the Fighter is featureless and carries an explicit attack
`apl:` — the default `best_scored` entry offers nothing until `w8b`, so a build
without one never swings. `w2g`'s done-when carries the golden: it is the first
row with a build, a dummy and an encounter to run together. The golden runs at
the encounter level on `ScriptedRng`, below the API, which seeds `MersenneRng`
from a seed list and takes no generator; `w3a`'s harness comes after M1
(`docs/questions.md` #13).

### What this gate did not change

- **No DESIGN.md claim was contradicted by what landed**, except § Performance,
  which still described a spent margin rather than a measured miss and now cites
  § w1k.
- **No W8 seam is uncut.** The three W2 signatures are still in `w2e` and `w2g`,
  and the `Perturbation` vocabulary is still `w3f`'s.
- **`w2a`–`w2h` are otherwise as written.** Each was re-read against its
  dependencies and the debt rows it owns, and none of them names a file the
  landed code has since moved.

### Retro

Three PRs, all merged: `w1j` (#52) after four non-clean verdicts, a hold the
human cleared and a clean fifth; `w1l` (#53) and `w1k` (#54) after one fix round
each. No red CI run on any of them.

- **`w1j` was held at the round cap on a defect an open debt row described.**
  The CONFIRMED finding — the dying Unconscious merging into one another source
  gave — is #43's shape exactly, in `creatures/effects.py`'s `Stacking`, and
  CLAUDE.md's "check it for the file you are about to touch" did not make the
  task look. `/next-task` step 2 now greps the register for every file in the
  Produces cell (`.claude/commands/next-task.md`), and CLAUDE.md names the
  incident beside the instruction.
- **`w1k`'s method finding is now sequencing principle 10's**: price a cost by
  removing it from the spike, because a tight-loop price came in 2.5× short.
  § The W1 late-wave review moved `w1g`'s arm-order finding into the principle
  for the same reason — a method that lives in one record reaches the next task
  by luck.
- **CLAUDE.md § Project state was cut from about 230 lines to about 60.** It had
  grown a paragraph per task, each restating its decision record, in the file
  every agent loads. It now holds the state, the M0 position, and one line per
  ruling with the section that argues it. The hot-path list gained
  `core/timeline.py`, `creatures/effects.py` and `creatures/resources.py`, which
  `w1k` showed are on it.
- **`/next-task`'s file sizes were stale** by a factor of up to eight (ROADMAP
  "17KB" against 139KB); the line now says only that each is over 100KB.
- **Not proposed:** a check that a spike `reset()` restores every new piece of
  creature state, for `w1j`'s second CONFIRMED finding. It has happened once,
  in a fixture, and a test would pin the fixture rather than the engine.

Sources: § w1j, § w1l, § w1k, § The W1 late-wave review; `ROADMAP.md`
§ Sequencing principles 10, § The W0 debt register rows #31, #33, #43, #49,
#52–#55, W2, M1; DESIGN.md § Settled decisions, § Performance;
`docs/questions.md` #10–#14; PRs #52, #53, #54.

## The `w2i` spec correction — the apply and remove are the dispatcher's

§ w1k priced an effect's apply and remove at ~26 µs and § The M0 / W1 milestone
review gave that lever to `w2i` within `creatures/effects.py`,
`core/timeline.py` and `creatures/resources.py`. Profiled on the spike's hero,
it is not there. Over 20,000 cycles of building, applying and removing a
`SpikeRage` against the hero's twenty-five sources (cProfile, one container,
seed 0):

| | |
|---|---|
| one apply and one remove, `timeit` | 31.3 µs |
| `Dispatcher._rebuild()`, cumulative | 2.15 s of 2.93 s — 73% |
| `BoundHandler.sort_key()`, through `Enum.value` | 1,020,000 calls, 0.91 s |
| `creatures/effects.py`'s own frames | under 0.3 s |

Each attach and each detach re-sorts every hook's table over every attached
source. With nothing in `effects.py` left to run, a cycle would still cost
~23 µs. So `w2i`'s row now names `hooks/dispatch.py`'s `attach()` and
`detach()` as well, and only those. The table may be maintained
incrementally, under the two invariants that do not move: DESIGN.md
§ Ordering's dispatch order, and § w0g's rule that the table's tuples are
the snapshot: `attach()`/`detach()` build new ones and never change one
already in the table. `dispatch()` itself stays out of scope.

This is a profile of the operation in isolation, which § w1k showed
underprices the same operation in the encounter. The 73% says where the lever
is. What it is worth in the encounter is still for `w2i`'s ablation to
measure (`ROADMAP.md` § Sequencing principles, 10).

Sources: § w1k, § The M0 / W1 milestone review, § w0g; DESIGN.md § Ordering;
`ROADMAP.md` `w2i`, § The W0 debt register #54.

## w2i — the M0 levers

**The four engine-side levers § w1k named are taken, and the rate comes back by
about a tenth: 0.745 of W0's against `w1k`'s 0.703, which carried onto `w0i`'s
~31.5k is ~23.5k against a 30k budget.** The budget is still missed; it is not
revised here (`docs/questions.md` #10). What is left of the gap is restated
below with an owner for each part.

### The four levers

- **The slot table** (`creatures/resources.py`, #53's engine half). `Resources`
  files each slot pool by level as `add()` creates it and keeps one
  `SpellSlots` facade, so `highest()` walks levels down and stops, and
  `_select()` reads one level's list instead of every pool through a generator.
  Within a level the pools stay in the order added, which is the order the walk
  over the ledger gave, so `select()` picks the pool it picked before.
- **A `refresh()` that resolves only when something moved**
  (`creatures/effects.py`, #54). An effect remembers the clock and the duration
  its `expiry` was resolved from, by identity. A store's clock moves only by a
  sweep replacing it and a `Duration` is frozen, so the same pair resolves to
  the same deadline and the refresh returns. The spike's 3,200 refreshes
  resolve 1,000 times.
- **The incremental table** (`hooks/dispatch.py`'s `attach()` and `detach()`,
  #54). `attach()` merges the new source's handlers into the tuples of the hooks
  it has handlers on, with `bisect.insort` right of equal keys; `detach()`
  filters the source out of its own hooks' tuples and drops a hook left empty.
  Both build new tuples, so § w0g's snapshot rule holds, and the key is
  DESIGN.md § Ordering's, computed once per `BoundHandler` instead of read
  through `Enum.value` per comparison. The insertion is right of equal keys
  because one source may declare two handlers on one hook at the same phase and
  order, and the sort it replaces was stable over declared order.
  **An apply and a remove now cost ~12.0 µs against ~31.5 µs before**: building,
  applying and removing a `SpikeRage` on the spike's hero, its twenty-five
  sources attached, both hooks' dispatches and the store's bookkeeping
  included. That is the operation § w1k priced at 26.2 µs and § The `w2i` spec
  correction at 31.3 µs, on the same container as the latter. Median of seven
  `timeit` runs of 20,000, three rotated pairs, the two arms in sibling
  worktrees.
- **`TimeKey`'s comparison form is precomputed** (`core/timeline.py`, #55's
  `TimeKey` half), as `InitiativeKey`'s already was (§ w0d).

### What it cost the benchmark

Priced as sequencing principle 10 asks, the witness first.

**The witness: the same fights, 272k fewer calls.** Over the fixed 200-encounter
profiled run at seed 0, every arm below closes every encounter on the same hit
points, resolves 6,000 attacks and leaves the generator on the same next draw.
The whole run's call count:

| Arm | Calls |
|---|---|
| W0, `d71e619` | 1,501,711 |
| the milestone branch before this task | 2,036,286 |
| this task | **1,764,093** |
| this task without the slot table | 1,931,299 |
| without the incremental table | 1,817,760 |
| without the precomputed `TimeKey` | 1,808,813 |
| without the cached refresh | 1,775,093 |

By function, before → after: `SpellSlots._slots` 83,580 calls → gone, with
`highest()` 37 → 5 ms and `_select()` 45 → 5 ms cumulative; `_rebuild()` 25 ms
and 10,175 `sort_key()` calls → gone, `Dispatcher.attach()` 14 → 3 ms and
`detach()` 13 → 1 ms; `TimeKey._ordinal` 15,600 calls → gone, the sweeps 56 →
32 ms; `Duration.resolve()` 3,200 → 1,000 calls.

**The rate.** Twelve rounds of seven arms, the order rotated each round, every
arm in a sibling worktree on one container, `measure(1000, 3)` each:

| Arm | Median | Ratio to W0, median (span) | `w1k`'s |
|---|---|---|---|
| W0, `d71e619` | 23,369 | — | — |
| the branch before this task | 16,023 | 0.696 (0.623–0.746) | 0.703 |
| this task | 17,435 | **0.745** (0.701–0.847) | — |

This task against the branch before it is **1.117** (0.981–1.197), 6.8 µs a
resolution. The container ran slower than `w1k`'s throughout — W0 at 23.4k
against 29.1k — which is why only the ratios travel. The ablation, as µs per
resolution given back by putting each lever back:

| Lever taken out | µs/resolution (span) |
|---|---|
| the slot table | **1.9** (−0.3–6.8) |
| the cached refresh | **1.7** (−4.4–5.1) |
| the precomputed `TimeKey` | **1.4** (−3.4–11.7) |
| the incremental table | **0.8** (−2.5–4.8) |

They sum to 5.7 of the 6.8 measured together, inside the spans. The table is
the smallest because the spike attaches once an encounter, 200 times in 6,000
attacks; the 73% that § The `w2i` spec correction profiled is 73% of an
operation the spike seldom does. It is what every W4 feature with a duration
pays per application, which is why it was worth taking anyway.

### The shortfall, restated

At ~23.5k the rate needs about another 1.28× to reach 30k. What is left of the
three costs § w1k attributed is now none of the engine's but the sweep count:

- **#53's configuration**: the fixture smiting on every hit the gate allows,
  each smite a `Resources.spend()` that announces `on_resource_spent`;
- **#54's configuration**: the `raging()` scan four fixtures make;
- **#55's sweep count**, `w2c`'s.

The two configuration halves are the M1 / W2 milestone review's, decided with
this re-measure in hand (§ The M0 / W1 milestone review); the budget is the
human's (`docs/questions.md` #10).

Sources: ROADMAP `w2i`, § Sequencing principles 10, § The W0 debt register
#53–#55; § w0d, § w0g, § w1k, § The M0 / W1 milestone review, § The `w2i` spec
correction; DESIGN.md § Ordering.

## The `w2b` spec correction — the two debts are not in `actions/`

`w2b`'s done-when gives it debts #42 and #48, and its Produces cell gave it
`actions/` alone. Neither debt can be retired from there, and each row already
says where it lives.

- **#42** is an announcement `EffectStore` has to make, beside the
  `on_effect_applied` it already makes, and the row says the store cannot tell
  a condition from an effect without a field `Effect` does not have. The field
  is a `CONDITION` class attribute, `None` on `Effect`, which `Condition`
  already declares. An `isinstance` against `Condition` is the other way and is
  refused: `conditions/` imports `creatures/effects.py`, so the store would
  import upward. `on_condition_gained` fires after the condition is held and
  `on_condition_lost` after it is gone, because neither is vetoable — the veto
  is `on_effect_applied`'s, and announcing a gain the veto then refuses would
  announce something that did not happen.
- **#48** wants Unconscious to drop what its owner holds. Its handler's owner
  is a `Combatant`, which is read-only on purpose (§ w1a, "Widening
  `Combatant`"): a `drop()` on the protocol would hand every handler on every
  context a way to disarm any participant it is shown. So the drop is one
  queued mutator on
  `ConditionContext`, drained by the store against its own creature, the shape
  `apply_effect()` and `apply_pending()` already have. The weapon goes to a
  field on `Creature`, and a pick-up action in `actions/` takes it back; a
  drop with no pick-up is the "worse than not modelling the clause" the row
  warns about.

No action `w2b` builds applies a condition. The task owns #42 because its own
#48 handler is the first thing that needs the hook called, not because it is
the first to apply one; `w1j`'s Unconscious, and the Prone its
`remain_prone` leaves when it ends, are the only applications today, and the
wiring announces both.
Shove and Grapple, the actions #42's row named as applying conditions, are in
no row of the plan. That gap is debt #57, owned by the plan review after
`w2c`, rather than a widening of this task.

`hooks/contexts.py` is the package content batches may never touch, so that
sub-item is solo within the task, as `w1a`'s `Combatant` and `w1f`'s `Weapon`
widenings were. `creatures/effects.py` and
`hooks/contexts.py` are both on the hot path, so the change is priced
(`ROADMAP.md` § Sequencing principles, 10).

Sources: `ROADMAP.md` `w2b`, § The W0 debt register #42, #48; § w1a, § w1c,
§ w1g, § w1h.

## w2b — the Commands, and a condition's gain and loss announced

**`actions/` holds six Commands, and `EffectStore` now announces a condition
being gained and lost.** The Commands are Attack, Dash, Dodge, Disengage, the
Medicine-check Stabilize and PickUpWeapon. Debt #42 is retired by the
announcement and #48 by Unconscious dropping what its owner holds on
`on_condition_gained`, which is the first handler that needed it.

### A Command is bound to its arguments

`Action(actor, ...)` carries its target and weapon, so `is_legal()` and
`execute(rng=...)` take nothing the loop has to thread through twice, and an
APL entry compiled by `w2e` can build one per offer. `is_legal()` is defined
once on the base: the actor is alive and above 0 hit points, can pay `COST`
(`ActionEconomy.can_spend()`), and the subclass's `_permits()` agrees.
`execute()` asks `is_legal()` again, raises `ValueError` on a no — the error
`resolve_attack()` and `death_save()` already raise for a request that cannot
be described — spends `COST`, and calls `_perform()`. The cost is spent before
the action is carried out, so a handler inside it reads the economy already
charged. `COST` is `None` for what costs no slot, the convention the
dispatcher's `costs=None` already uses.

**Why legality provably cannot spend.** `is_legal()` reads only
`can_spend()`, positions and creature facts; no subclass's `_permits()` calls a
mutator, and the contract test runs every `Action` subclass's `is_legal()`
with every spending and attaching method made to raise. A new subclass is
picked up by that test without being named in it.

Incapacitation is not a legality question here: an Incapacitated creature's
emptied economy is `w2c`'s call (debt #41), and once it is made `can_spend()`
answers it for every Command at once.

### The six, and the readings each took

- **Attack is one attack.** Extra Attack is a feature, and no feature exists
  yet (`docs/questions.md` #13 made the M1 Fighter featureless); the Command
  that makes two attacks per action is W4's. Illegal without a weapon, out of
  the weapon's reach (`within_reach()`, the reach `resolve_attack()` itself
  checks), against the actor itself, or against a dead creature. A named
  `weapon=` stands for one equipped as part of the attack, which XPHB's
  Attack action allows, and is refused when it is the one the actor dropped:
  that one is on the floor, and `PickUpWeapon` is how it comes back. A creature at
  0 hit points is a legal target: finishing a dying one is a death save failed.
- **Dash is not offered at Speed 0.** The rules allow it, and it buys nothing;
  `ActionEconomy.grant_movement()` refuses a grant of 0, and a Command that is
  legal and does nothing is one an APL can starve on (DESIGN.md § The APL, the
  M0 self-buff).
- **Dodging takes every attacker as seen**, the reading Invisible already makes
  of the same clause, declared as `APPROXIMATED` and filed under debt #39, and lapses while its owner holds any
  `Incapacitated` — the five conditions that carry it inherit the class — or
  stands at Speed 0, read off the stat block until debt #47 gives Speed an
  answer; that gap is declared `APPROXIMATED` too. It lapses by skipping, not by ending: the rules say the
  benefits are lost, and the effect still ends at the start of the owner's
  next turn.
- **Disengage has no handler, and nothing calls `disengaged()` yet**: until
  `w2c`'s walk passes it to the `provokes=` valve, a Disengaged creature's
  movement still provokes. The opportunity attack it suppresses is `w2c`'s.
  An `on_leave_reach` veto would be the watcher's dispatch reading the mover's
  effect, which is the wrong owner for `Scope.OBSERVER`. The walk is `w2c`'s too,
  and `engine/triggers.py`'s `provokes=` valve is where it answers
  `disengaged()` — debt #20, narrowed to `w2c`.
- **Stabilize wraps `engine/dying.py`'s `stabilize()`** and duplicates only its
  `_dying()` predicate, so that legality never calls the function that raises;
  its tests refuse the four targets `_dying()` refuses — standing, Stable, dead, and a monster at 0. The helper must be within 5 feet of the dying
  creature. XPHB's "Stabilizing a Character" names the Help action and no
  range; 5 feet is Help's own range for its other two uses, and the
  conservative reading.
- **PickUpWeapon is free**, the object interaction XPHB's "Your Turn" gives
  every turn, and legal from within 5 feet of the square the weapon fell in.
  The once-a-turn limit is not counted: nothing else spends the interaction
  yet, and a creature can drop only one weapon, so it cannot be spent twice.
  The first Command to draw, stow or hand over an object is the one that adds
  the count.

### The condition hooks: of the name, after the fact, not vetoable

`Effect.CONDITION` is `None`, and `Condition` overrides it with the member it
implements; the store reads it rather than asking `isinstance` against a
package that imports `creatures/` (§ The `w2b` spec correction).

**A gain or a loss is of the condition, not of one effect carrying it.** Two
effects can carry one condition at once — `w1j`'s `Downed` is an Unconscious
held apart from a spell's (§ w1j) — so `on_condition_gained` fires only when
the first effect carrying the condition attaches, and `on_condition_lost` only
when the last one is removed. A re-application absorbed by the incumbent is
a refresh, not a gain. Unconscious and the Prone it leaves behind when it ends
are two names: the Prone is announced as gained, though the creature lay prone
throughout, because `Unconscious` carries `UNCONSCIOUS` and not the two
conditions it includes.

The gain fires after the effect is attached and held, so the condition's own
`on_condition_gained` handler runs — which is how Unconscious hears it. The
loss fires after the detach, so a condition never hears its own loss. A veto
of either raises `FeatureContractError`, as `on_effect_expired`'s does: the
veto that refuses a condition is `on_effect_applied`'s, and announcing a gain
the veto then took back would announce something that did not happen.

### The drop

`ConditionContext.drop_held()` is an `OverrideLedger` claim, the shape
`prevent()` and `succeed()` have, so it is cleared by the compiled `reopen()`
like every owned bag. The store drains it after the dispatch by calling
`Holder.drop_held()`, which `Creature` implements; `Combatant` stays read-only
(§ w1a). `dropped_weapon` and `dropped_at` are a pair, read-only, moved only
by `drop_held()` and `pick_up_weapon()` (§ w1a's rule for a field with a
ledger behind it). `Creature.drop_held()` moves the wielded weapon to `dropped_weapon`
and records the square in `dropped_at`. A Shield is not dropped: XPHB's armour
table has it donned and doffed with the Utilize action, which reads as worn
rather than held, so AC does not move when a creature falls unconscious. That
is a reading (`docs/questions.md` #15).

### What it cost

Priced as sequencing principle 10 asks, the branch before this task against
this one, each in a sibling worktree on one container.

- **The witness**: the fixed 200-encounter run at seed 0 closes on the same
  hit points, 6,000 resolutions and the same next draw on both arms, in
  **1,740,754 calls on both**. (cProfile's total also counts `<string>`
  frames, the dataclass-generated `__init__`s, whose keys collide between
  runs and move the total by ~22k with the code unchanged; they are left
  out.) The spike applies no condition, and an effect that is not one pays
  one class-attribute read.
- **The rate**: eight rounds, the order alternated, `measure(1000, 3)` each:
  18,869 before and 18,915 after, paired ratio **0.982** (0.927–1.073) —
  noise.
- **What it costs where it is paid**: applying and removing a `Prone` on the
  spike's hero, its twenty-five sources attached, is **~18 µs against
  ~12 µs** (median of seven `timeit` runs of 20,000, three rotated pairs): two
  more dispatches, two contexts and two scans of the held list. No feature
  listens to either hook before W4. A cheaper announcement — asking the
  dispatcher whether anything listens before building the context — is a
  lever for when a configuration applies conditions per attack.

### What this task deliberately did not do

- **No turn loop and no offer.** Who is asked, when, and the filter to what
  the economy can pay are `w2c`'s; the opportunity attack Command is too.
- **No Shove, Grapple, Help, Hide, Ready, Search, Utilize or Magic**:
  Shove and Grapple are debt #57; the others are in no row.
- **No unarmed strike.** A creature that has dropped its weapon cannot Attack
  until it picks it up.

**The owner's answer to `docs/questions.md` #15** (2026-11-03): the shield
stays held, but an Unconscious creature loses its +2 AC; the AC half is
`ROADMAP.md` § The W0 debt register #61.

Sources: `ROADMAP.md` `w2b`, § Sequencing principles 10; § The `w2b` spec
correction; § w1a, § w1c, § w1h, § w1j, § w2i; DESIGN.md § The APL; XPHB
"Actions", "Combat", "Dropping to 0 Hit Points", Rules Glossary "Unconscious".

## The `w2c` spec correction — the row split in two, and the files it needs

`w2c`'s Produces cell named six files under `engine/` and `actions/`, and its
done-when gave it seven debt rows that live at least partly in files the cell
did not name (#22, #26, #28, #41, #47, #50, #55). Four findings, each checked
against the register rather than the row:

- **Files the done-when needs and the cell omitted.** #26 is in
  `engine/attack.py`; #41 in `creatures/economy.py`; #47 in
  `creatures/creature.py`, with the six Speed-changing conditions and `Dodging` as its
  readers; #29 and #30 in `creatures/effects.py`, which #55's sweep of held stores
  also reads; #50's writers in
  `creatures/resources.py`, `engine/saves.py` and `engine/damage.py`; #28, #55
  and the re-run in `tools/spike.py`. Each corrected row names them. Most are on
  the hot path, so each half is priced (`ROADMAP.md` § Sequencing principles,
  10).
- **Two debts it could not retire.** "Debts 18-22" included #22, already owned
  by `w3f` via `w3e` (the registry is closed), and #21, which the register
  itself says needs #39 first — and #39 is `w3f`'s. A row that names a debt its
  task cannot reach is the `w1j` shape (§ The M0 / W1 milestone review). #21
  moves to `w3f` beside #39; #22 stays where it was.
- **Two debts it owned and did not name.** The register gives #29 (nothing
  advances a store's clock) and #30 (a queued effect naming a third creature)
  to `w2c`, and the done-when carried neither. Both are the loop's: #29 is the
  sweeps it calls, #30 the roster it holds.
- **The size.** Twelve named debt rows plus the two above, about fifteen files, two paired benchmark
  runs, all solo. `w1j`, with fewer, went to the round cap. The row splits along
  the seam it already had: **`w2c`** is the encounter, the roster and
  initiative, the turn and round loop and every turn-boundary obligation (#29,
  #30, #35, #41, #47, #50, #55); **`w2c2`** is the opportunity attack and the
  walk (#18, #19, #20, #26, #28) and the re-run with the offers firing. The
  boundary debts come first because #18 drains against the roster #30 builds
  and #19 stops on the Speed #47 makes answerable. `w2e` and `w2g` now depend
  on `w2c2`, and the plan review that owns #57 sits after it.

Nothing in the corrected rows is new scope: every sentence is from the old
done-when or the register row it cites.

Sources: `ROADMAP.md` `w2c`, `w2c2`, § The W0 debt register #18–#22, #26,
#28–#30, #35, #39, #41, #47, #50, #55, #57; `docs/questions.md` #16.

## The human's answers, 2026-11-02

The open rows of `docs/questions.md` were restated in plain D&D terms and the
human answered them; the answers stand in that file's § Answered, which
keeps the questions in their plain wording and the old wording to its history.

- **Confirmed**: an open field (#12), the featureless M1 Fighter (#13), two
  failures for a Critical Hit at 0 HP (#7), and the wait for Exhaustion 6's
  route to death (#9).
- **Conditions never stack** (#8). Re-applying a condition a creature already
  has changes nothing it does. `Downed` is consistent with that: it adds nothing
  while a spell's Unconscious holds, and it is a separate instance only so that
  the creature stays Unconscious until both the spell and the 0 HP have ended
  (§ w1j).
- **The rules text outranks the plan** (#5). A row that miscounts what the
  quoted rules settle is corrected in the implementing PR, now written into
  `docs/workflow.md` § When the spec is wrong.
- **The budget comes down** (#10). The human accepts the measured rate, put to
  them as about 3 minutes a build comparison on one core, ~25 seconds on eight
  (DESIGN.md § Performance's 4M resolutions at ~22k a second). The next `⏸` gate
  revises it to a figure `w2i`'s re-measure justifies, no lower than that, in
  the places `w0i` revised it; #11 is moot.
- **Returned unanswered**: #4, #6, #14 and #16 are process choices, which the
  human does not decide. Their choices stand, and `docs/workflow.md` § Questions
  for the human now keeps such choices out of the file.

#15 was still open and was put to the human with the rest.

## w2c — the encounter, the roster, and the turn loop

**`engine/` now runs a fight**: `World` is the roster, `roll_initiative()`
places each creature, `take_turn()` runs one turn between its two boundaries,
and `Encounter` runs rounds until at most one side is standing. Seven debts are
retired with it — #29, #30, #35, #41, #47, #50 and #55 — each by the boundary
or the roster that the loop is the first thing to hold.

### The order is asked, never stored

`Encounter` keeps no list of turns. Each turn goes to the living creature whose
`InitiativeKey` is the least one greater than the last key to act this round.
That is the property DESIGN.md § Initiative is a key, not an index asks the key
for, used directly: a creature that joins mid-round acts this round when its
place is still ahead and next round otherwise, a creature that leaves is never
found again, and nobody else's key moves for either. It costs a scan of the
roster per turn, which at encounter sizes is cheaper than keeping a sorted list
honest across arrivals. `join()` after the start rolls the joiner's own
initiative, one independent tiebreak draw, or takes a key it is handed — a
summon's `sharing_turn()`. A key another seated creature holds is refused,
since "the least key greater than the last" has a place for only one of two
equal keys; a second summon sharing a turn takes `sharing_turn(1)`. A key
handed to `join()` before the start is kept, not re-rolled. A shared-turn key
is refused before the start: the creature it was taken from has yet to roll,
so the summon would keep a turn its summoner no longer has. A dead creature takes no turns, and one that dies
on its own start-of-turn death save takes nothing after it — no economy, no
offers, no end-of-turn repeat saves, neither turn hook — while the clock still
passes both of its boundaries. It stays seated, so
a revival needs no re-seat; `leave()` is for a creature the fight no longer
holds at all, and gives its store a clock of its own again.

### One clock per encounter, swept only where something is held

**#29 and #55 are one change.** Each store used to keep its own time, so the
only way to tell every store the time was to call every store, which is the
32 calls a round § w1k priced. Stores now read a `Clock`, and `World.seat()`
joins every store in the encounter to one. The clock knows which of its stores
hold an effect — a store registers on its first effect and leaves on its last
— so `Clock.expire_before()` and `expire_after()` set the time once and visit
only those. A store nobody visits still reads the right time, which is what a
per-store clock could not offer: skipping an empty store left its time stale
for the first effect applied to it. `EffectStore.expire_before()` and
`expire_after()` call the same methods on the clock the store reads, so on a
store seated in an encounter they sweep every store in it, and on one outside
an encounter they sweep it alone; `Clock.now` is read-only, so nothing else
moves the time. Such a store starts at
`TimeKey(1, UNSEATED, START)`, and `UNSEATED` is a seat (`initiative=0`), not a
position ahead of the order: a duration anchored at or above it reads its turn
as begun and ends in round 2, one anchored below it in round 1. That is the
trap `Creature`'s constructor comments, and the reason every store in a fight
reads the encounter's clock rather than its own.

Each boundary is swept twice, before its hooks and after them, so all four of
`Expiry`'s cases are honoured: an effect ending at a start through that phase,
which no `Duration` constructor makes today, is not a case the loop has to
know is absent.

### The turn's order of business

At the start: the sweep before; every creature's once-per ledger told a turn
began, `own` for the actor only — `Reset.TURN` is any turn boundary, so the
loop is what tells the other ledgers, and it tells them before anything rolls
so a handler on a start-of-turn save sees the budgets this boundary hands
back; the repeat saves named `TURN_START`; a dying creature's death save; the
actor's economy handed back at its current Speed, which is where the reaction
comes back; `on_turn_start`; the sweep after. Both saves come before the
economy because it reads Speed: a Paralyzed creature that saves, or a dying
one whose natural 20 wakes it, moves its full Speed on that turn. The
independent test pass found the first case and the review the second.
`engine/dying.py`'s predicate is public as `dying()`, read by the loop and by
`Stabilize`, so the rule for who rolls is written once. At the end: the sweep before, the repeat saves named `TURN_END`,
`on_turn_end`, the sweep after. The repeat save sits beside the sweep rather
than beside the hooks — `docs/questions.md` #17 — and is read off
`SaveRepeat`, never decided here, because `w3f`'s `Perturbation.repeat`
names the same member (#35). A success removes the effect; the imposer passed
to the save is its caster as the roster finds it.

### The offer, and what it charges

`offers()` builds every Command in `actions/` against the roster — an Attack
per living enemy, a Stabilize per ally, then Dodge, Disengage, Dash and the
pick-up — and keeps those `is_legal()` accepts. `is_legal()` asks
`ActionEconomy.can_spend()` for the Command's own `COST`, so the loop charges
the XPHB cost of each offer by construction and an offer the economy cannot
pay is never shown; `w0i`'s self-buff charged an Action is not a mistake this
loop can make, because it holds no cost table of its own. The loop re-polls
after every Command, so a granted slot is offered at once. A policy returning
something it was not handed raises, and so does a 33rd Command in one turn:
only a free Command that stays legal can be chosen that often.

`Policy` is a one-method protocol, `choose(actor, offers)`. It is the seat
`w2e`'s compiled APL takes; nothing here reads an APL.

### Incapacitated is a filter on the economy, not a zeroing (#41)

`ActionEconomy` takes a `denied` predicate, and `Creature` passes whether any
effect it holds `INCAPACITATES`. While it answers true, `can_spend()` is false
and `spend()` raises, whatever is in hand. A zeroing method was the
alternative and is wrong on the rules: a creature Stunned until the start of
the monk's next turn regains its reaction at the start of its own turn while
still Stunned, and may use it once the stun ends; zeroing it would lose it for
the rest of the round. Because the dispatcher's costed handlers ask the same
`can_spend()`, a reaction feature is denied by the same filter as the turn's
offers, with no second check. A free Command spends nothing, so
`Action.is_legal()` also refuses an Incapacitated actor itself: "You can't
take any action" covers the object interaction, and an Unconscious creature
above 0 hit points was otherwise offered the weapon it had just dropped. Movement is not denied: Incapacitated does not
say so, and the conditions that stop movement say Speed 0.

`Effect.INCAPACITATES` and `Effect.SPEED_ZERO` are class attributes rather than
an `isinstance` against `conditions/`, for the reason `Effect.CONDITION` is
(§ The `w2b` spec correction): `creatures/` may not import upward.

### Speed has an answer (#47)

`Creature.speed_ft` is 0 while any held effect is `SPEED_ZERO`, and otherwise
the stat block's Speed with each effect's `speed_change_ft` added, floored at 0.
The zero is checked before any reduction or, later, any increase, which is
"Your Speed is 0 and can't increase" made structural rather than a matter of
attachment order. Grappled, Paralyzed, Petrified, Restrained and Unconscious
are `SPEED_ZERO`; Exhaustion takes 5 feet a level. `Dodging` now lapses on
the real answer and its approximation is gone. Nothing raises Speed yet: the
first feature that does adds the term, under the zero.

### A third creature is found on the roster (#30)

`apply_pending()` matches a queued target against the event's participants and,
failing that, asks the first participant's store for its roster. `World` is the
roster: seating a creature sets it. Outside an encounter there is no roster, so
the old refusal stands for a creature nothing seats.

### Every writer is handed the log (#50)

The kinds stay with their writers (§ w1i): `RESOURCE_SPENT` in
`creatures/resources.py`, `EFFECT_APPLIED` and `EFFECT_ENDED` in
`creatures/effects.py`, `SAVE` in `engine/saves.py`, `DAMAGE` in
`engine/damage.py`, `INITIATIVE`, `TURN_START`, `TURN_END` and `DEATH_SAVE` in
`engine/turn.py`, `ROUND_START` and `ROUND_END` in `engine/encounter.py`,
`HEAL` in `engine/healing.py` and `DROPPED` in `engine/dying.py` — the two
§ w1j handed to #50. All are written at every level: each is what happened,
not a roll under it. `HEAL` and `DROPPED` are written to the log the
creature's store holds, as `INITIATIVE` is, so a drop an attack causes is
recorded although the attack pipeline hands `resolve_damage()` no log. The
store and the resources hold the log as a field `World.seat()` sets, since
they are reached from every hook drain and threading a parameter through each
would touch every caller; saves and damage take `log=` as `resolve_attack()`
does. **The attack pipeline does not hand its log to `resolve_damage()`**: its
`ATTACK` record already carries the damage dealt, and a reporter summing both
would count every hit twice. A refresh absorbed by an incumbent writes nothing,
because nothing attached.

### What it cost the benchmark

Priced as sequencing principle 10 asks, the branch before this task against
this one, each in a sibling worktree on one container.

- **The witness**: the fixed 200-encounter profiled run at seed 0 closes on the
  same hit points (hero 55, enemies 207, 1,000, 1,000), 6,000 resolutions and
  the same next draw on both arms, in **1,740,552 calls before and 1,715,734
  after**: the sweeps of the enemy stores, which never hold anything, are gone,
  net of what `speed_ft` and the economy's `denied()` now read.
- **The rate**: eight rounds, the order alternated, `measure(1000, 3)` each:
  26,104 before and 26,073 after, paired ratio **0.995** (0.964–1.023) —
  noise. The spike's single-side loop sweeps one store that holds Rage, so the
  sweep count was never where its time went; the multiplier #55 named is the
  real loop's, at every creature of a larger roster, and the clock pays it
  once a boundary.

### Which verdicts count toward the round cap

Only a verdict that reviewed the head it names counts. A push made while the
previous push's review is still running cancels that review, and the sticky
comment then says the review did not run on the superseded commit; that is not
a round, and not a pass either. PR #62's rounds were therefore `35e072a`,
`421bfd2`, `126b01c` and `0335bd9`; the "did not run" notices on `bc99d9c` and
`1823c5b` were each superseded within a minute by their own session's next
push. This was `docs/questions.md` #18 (a number `w2d`'s row has since reused) until the human's answers moved process
choices out of that file.

### What this task deliberately did not do

- **No movement.** The walk, the per-step charge and the opportunity attack are
  `w2c2`'s; `Dash` is offered and grants feet nothing spends yet.
- **No APL.** `Policy` is the seat `w2e` fills.
- **No side but a label.** Two creatures on one `side` string are allies; a
  charmed creature fighting for the other side is a feature's question.
- **No surprise.** Incapacitated imposes its Disadvantage on the roll, and that
  is all an encounter knows of surprise; who is surprised is `w2g`'s (debt
  #65, placed by § The W2 mid-wave review).

Sources: `ROADMAP.md` `w2c`, § The W0 debt register #29, #30, #35, #41, #47,
#50, #55; § The `w2c` spec correction; § w0d, § w1a, § w1c, § w1g, § w1h,
§ w1i, § w1j, § w1k, § w2b; DESIGN.md § Initiative is a key, not an index,
§ The APL; XPHB "Combat", "Initiative", Rules Glossary "Incapacitated",
"Speed".

**The owner's answer to `docs/questions.md` #17** (2026-11-04, recorded by `w2j`): one predefined order is wanted for what happens at the same moment, chosen from concrete examples. The repeat save first stands until #30, which re-asks it with one, is answered.

## The `w2c` merge conflict

PR #62 sat for hours with no CI and no review after its hold was cleared
(`b1f9c0a`, 2026-11-03), and the watchdog reported it as stalled. The cause was
not in the PR: `main` had been merged into `milestone/m1-w2` at `739b190`
earlier that day, carrying the human's answers and the dashboard's restating
of `docs/questions.md`, and that merge and the PR both edited
`docs/progress.md`, `docs/questions.md` and `docs/decisions.md`. GitHub runs no
`pull_request` workflow on a PR it cannot merge, so the reviewer never posted,
no event reached the task session, and the watchdog's step 5 only ever saw a
task in flight. Every party followed its procedure; the procedure had no owner
for a conflict made by a merge into M after a task PR opened.

The fix gives it three, each cheap where it sits (`docs/workflow.md` § The
milestone branch): whoever merges into M checks the open PRs into M; the task
session reads its own PR's mergeable state after every push, since no event
will report a conflict to it (`/next-task` step 5); and the watchdog's step 5
merges M into a conflicting task PR's head on every firing, the backstop that
does not depend on either of the other two remembering. The Routine's prompt
lives in the claude.ai Routines UI, which only the human can edit; the copy in
`docs/workflow.md` § The chain is the one to paste there.

The resolution itself took the milestone branch's side wherever the human's
answers had changed a file, and the task's additions on top: the ⏸ row keeps
its budget-revision name; `docs/questions.md` keeps its plain-wording layout,
with #17 restated in it; #18 was a process choice, which that file no longer
holds, and moved to § w2c › Which verdicts count toward the round cap; and
both new `docs/decisions.md` sections stand, in the order they landed.

The human's ruling on it: **an agent resolves what makes it stuck.** The
conflict sat for hours because every party that saw it — the task session, the
watchdog's two-hour notice — was written to report, and the human does not
watch the loop. `docs/workflow.md` § When the loop is stuck makes resolving
the general rule: the human is reached only for what § Merge authority and
§ Plan reviews already reserve to them, and the watchdog's two exceptions
adopt a dead session's PR or milestone review instead of naming it. Adopting
is safe against a double start for the same reason the checks were: two hours
without activity is longer than any live session goes between pushes, and the
round cap counts the PR's verdicts, so an adopter cannot reset it.

## A task is claimed before it is worked on

The owner's decision, 2026-12-28, with the watchdog moved from one firing a day
to one every three hours. The open-PR check alone was the double-start guard
until then (§ The W2 mid-wave review), and it could not see a session that had
not opened its PR yet. In the seven firings of 21 to 27 December that opened
one, that took 4 to 18 minutes; #108 and #109 were one gate, started twice.

- **The claim is the first push of the branch**, not the PR: two sessions can
  both find no open PR, but GitHub accepts one first push. The draft PR follows
  it, because the open PR is what the watchdog looks for. It holds only if both
  sessions pick the same name: #108 and #109 used `w3h` and `w3e` for one gate,
  so `/plan-review` now fixes which id a gate's branch takes.
- **The claim commit is empty** because GitHub refuses a PR with no commits.
  That costs one empty commit per task in the history, and one red
  `human-merge-required` run, which has no files to classify and passes on the
  next push (#132).
- **A live session pushes at least hourly.** The PR now opens before the work,
  so the two-hour rule (§ The `w2c` merge conflict) needs pushes during it.
- **A dead session leaves a claim.** Whoever adopts the draft owns it
  (`docs/workflow.md` § When the loop is stuck), and a branch pushed without a
  PR falls to the next session whose claim it rejects, once it is two hours old.
- **A lock file on the milestone branch was rejected**: it needs a push to M to
  take and another to release, and a dead session would leave it locked.

Sources: PRs #108, #109, #131.

## w2d — the target dummy

`creatures/dummy.py`: a frozen `DummySpec` holding every knob DESIGN.md § The
target dummy names, `DummySpec.from_mapping()` reading it from a parsed YAML
document, and `build_dummies()` turning it into `TargetDummy` creatures.

### Data now, behaviour where the turn is

The row depends only on `w1a`, but half its knobs act on the dummy's turn, and
the turn is `w2c`'s and the walk `w2c2`'s, both in flight beside this task. A
knob was built as behaviour exactly when a hook that already exists carries it
without a turn:

- **Resistances, immunities and vulnerabilities** are a `DamageDefences`
  source on `on_incoming_damage`, so the one resolution order in
  `engine/damage.py` applies them (§ w1e).
- **Legendary Resistance** is a pool with a long-rest `Recovery` and a source
  on `on_save_resolved`, the hook whose summary names it.

Everything else — `movement_profile`, `threat_profile`, `damage_per_round`,
`regeneration`, `save_dc` — is validated data on `TargetDummy.spec`, and debt
#59 names who reads each. Regeneration looked buildable on `on_turn_start` and
is not: `heal()` takes a generator and `TurnContext` carries none, and setting
`hp` directly would skip `on_heal`'s veto. The done-when's second clause,
"provokes and is provoked", cannot be met without the walk, so it moves to
`w2e` with the profile (#59) rather than being faked with an `engine/` edit.
This run was one of three tasks the owner had run in parallel, and the
owner's instruction for it, quoted on PR #65, was: "`movement_profile`
(`closes_to_melee`, `kites_at`) touches the walk that `w2c2` is building in
`engine/turn.py`. Do not edit `engine/`. … If the dummy can only hold its
profile as data for `w2c2`/`w2e` to act on, build that and record the choice.
If the row can't be built without the walk, open a spec PR". So the correction rides this PR instead of a spec PR, and it
amends the rows that take the work on — `w2d`'s own done-when, and `w2e`'s and
`w2g`'s, which now name what each owes — rather than leaving it in the
register alone.

### Choices a reader would otherwise reopen

- **"Configurable from YAML" is a mapping, not a parser.** No YAML library is
  a dependency yet and the Produces cell is one file; `w2f`'s loader and `w2h`'s
  `--dummy ac=16` both hand over the parsed or overridden mapping, and
  `dataclasses.replace(spec, ac=n)` is the sweep. An unknown knob fails with a
  difflib suggestion (DESIGN.md § Failing loudly).
- **A save bonus is stored as an ability score**, `10 + 2 × bonus`, because
  `save_bonus()` adds the bare modifier until debt #36's field exists. The
  cost is that the Dexterity save bonus is also the dummy's initiative
  modifier; AC is unaffected, being `Armour.natural()` (§ w1a). The score is
  an encoding, not a score a creature has, so no bonus is capped: a monster's
  save bonus includes its proficiency, and +13 is the score 36.
- **Legendary Resistance is spent on every failed save** while a use is left
  — the control spends it the first time it can (`docs/questions.md` #18).
- **`count` dummies stand in a row along +x, one footprint apart**, from
  `position`. A layout knob is one field when a scenario needs another.
- **`ThreatProfile` has two members**, `nearest` and `lowest_hp`; a third is
  one member when `w2e`'s selectors can express it.

Sources: `ROADMAP.md` `w2d`, debt #36, #59; DESIGN.md § The target dummy,
§ Failing loudly; § w1a, § w1e.

**The owner's answer to `docs/questions.md` #18** (2026-11-04, recorded by `w2j`): a question back — why the dummy has Legendary Resistance. It has none by default (`legendary_resistances: 0`); the knob lets it stand in for a boss. The choice stands.

## w2c2 — the walk and the opportunity attack

**A creature can now walk in a fight, and be hit for leaving.** The turn loop
offers a `Move` toward each enemy out of reach, the walk charges each step to
the economy, and `actions/opportunity_attack.py` is the Command the movement
audience of § w0g3 offers. Five debts are retired with it: #18, #19, #20, #26
and #28.

### The Command and the rule are two classes

`OpportunityAttack` is an `Attack` with `ID = "opportunity_attack"` and the
Reaction as its `COST`. `OpportunityAttacks` is the rule a creature carries: a
`HookSource` whose `on_leave_reach` handler declares
`costs=REACTION, gate="opportunity_attack"`, so the dispatcher checks the
Reaction, asks the owner's policy under the Command's id, and spends the
Reaction only on `APPLIED` (§ w0g3, DESIGN.md § Reactions in the APL). That is
why the Command has a `resolve()` that makes the attack without spending:
`execute()` would spend the Reaction the dispatcher is about to spend.

The rule is attached by whoever builds the creature, not by `World.seat()`:
a creature the APL never names must not make one (unmentioned is OFF), and a
gated handler on a dispatcher with no gate raises rather than reading as an
open gate. `w2f`'s build loader attaches it with the gate wired. Holding the
world, the rule also holds the side check § w0g3 promised the Command:
`OpportunityAttack._permits()` refuses a target on the actor's own side, so an
APL entry with no `if:` does not swing at an ally walking past. The weapon is
the actor's own, and with none there is no attack: the unarmed strike is
§ w2b's gap, not a new one.

### A second pool, never a deeper one (#26)

`OpportunityAttacks` takes the `AttackContexts` its attacks resolve through,
and that is the reaction's pool, apart from the one the creature's turn uses.
A reaction resolved inside another attack — a walk forced from an `on_hit`
handler, a Sentinel answering an attack — rebinds its own contexts while the
outer attack's stay live, and re-entering one pool still raises (§ w1f). The
spike gives each enemy one `PooledContexts` for its turn and another for its
reaction. Nothing in `engine/attack.py` changed but the docstring and the
refusal's message, which now names where the second pool lives.

### The walk (#18, #19, #20, #28)

- **#18.** `_offer()` drains what a handler queued through `apply_pending()`
  with the watcher and the mover as participants, so an effect on a third
  creature is found on the roster `w2c` built for #30.
- **#19.** After each offer the walk stops if the mover is down **or at
  Speed 0**, on the square it was leaving and with that step uncharged, and a
  later watcher left by the same step is not offered it: a held mover leaves
  nobody's reach. The independent test pass found the second half missing. The Speed half applies only to a walk the mover pays for
  (`charge`): a creature moved without paying — a shove, a drag — is not
  stopped by a Speed of 0 it may have had all along, whoever is watching.
  The review found the walk stopping such a mover only when a watcher stood
  near. A
  speed-to-zero reaction (2024 Sentinel) lands through #18 and is read
  through `Creature.speed_ft` (#47).
- **#20.** `Move` passes `provokes=not disengaged(mover)`. Forced movement and
  teleportation will pass `provokes=False` when a feature first makes either;
  nothing makes them yet.
- **#28.** `walk_provoking(..., charge=True)` spends five feet a step. On the
  watched path the charge is per step, after the offer, so a walk a reaction
  stopped has paid only for what it walked. On the path nobody watches, nothing
  can stop the walk, so the whole route is charged in one call: the per-step
  calls would buy nothing on the path whose claim is that it is free (§ w0g3).
  A route longer than the movement left, or any walk at Speed 0, raises before
  anything moves: the caller truncates, as `steps_within()` exists for.

### `Move` is in `engine/turn.py`, not `actions/`

DESIGN.md § Module layout lists no move Command under `actions/`, and the
row puts "the walk" in `engine/turn.py`. Movement is paid in feet, not an
economy slot, so `COST` is `None`, and `Move` overrides `is_legal()` because
Incapacitated stops no movement — Speed 0 does, and is asked. It is one form of
DESIGN.md § The APL's `move:` clause, `toward <enemy> until in_reach`, which
the default policy needs ("a build with no `move:` clause closes to its nearest
enemy"); `away_from` and `hold` are `w2e`'s, with the selector.

The destination is the square with the shortest route whose footprint has
the target in the actor's reach (`in_reach`, between footprints, so #34 does
not apply here) and stands in nobody's space; ties go to the nearest by
Chebyshev, then lowest `y`, then `x`, so a seed reproduces the walk. Squares
are tried in Chebyshev order and the search stops once that floor reaches the
best route found, since no route is shorter than it. The review found the first
cut taking the first square it could reach in that order, which a detour can
make the longer walk. Every other living creature's space is impassable,
which never produces illegal movement but forbids passing through an ally:
#60. The route is planned once for the positions the two creatures hold, so
`is_legal()` then `execute()` plans once rather than three times — the spike's
witness was 3.99M calls before that and 3.03M after.

### Fear and crawling, which a walk that costs something has to ask

Two conditions declared their movement clauses unwritable while nothing spent
movement and nothing chose a walk (#28 was their owner), and this task makes
both writable, so `Move` asks them. Following `INCAPACITATES` and `SPEED_ZERO`
(§ w2c), `Effect` gained two flags, so `engine/` names no condition:

- **`CRAWLS`** (Prone): each square costs ten feet, so `walk_provoking()` takes
  a `step_ft` and `Move` truncates the route by it. Righting oneself is a
  separate choice nothing offers yet: #62.
- **`NO_APPROACH`** (Frightened): "You can't willingly move closer to the
  source of fear." `Move` walks the route only up to the first step that ends
  nearer the effect's caster than the square it left, and is not offered when
  that is the first step. A detour around the source is not searched for; a
  Frightened creature that cannot close without approaching stays put.

Grappled's dragging clause is a Grapple's, and now cites #57, which owns it.
The review of this PR found both.

### What it cost the benchmark

`tools/spike.py` was a configuration in which no offer could fire: the hero
closes once and never leaves anybody's reach, and the enemies owned no
reaction. The row asks for one where they do, without counting an opportunity
attack by a featureless creature as a resolution. `build_spike(provoking=True)`,
now the default:

- each enemy owns `OpportunityAttacks`, always taken, through its own pool;
- the enemies close with the turn loop's `Move` rather than the spike's
  anchor arithmetic, which stalled them behind each other once the hero moved;
- one enemy, the skirmisher, falls back two squares after it swings, so on
  every hero turn after the first the hero walks out of the other two's reach
  to follow it: two opportunity attacks a round, 1,600 over the 200-encounter
  witness;
- every creature's economy is handed back at its turn, and every step is
  charged.

`run_encounter()` counts the attacks made on a turn, as before; the 1,600
opportunity attacks are not in the numerator. They are in the log: with
`provoking`, the spike's `World` holds its `EventLog`, so an opportunity attack
pays for its records as every counted attack does, and the effect and resource
writers `w2c` wired (#50) pay for theirs. The review found the first cut
seating the world without it, which left the provoking arm cheaper than it
should be. `provoking=False`
(`--no-provoking`) is the configuration before this task.

**The witness**, the fixed 200-encounter profiled run at seed 0:

| Arm | Calls | Closing HP (hero; enemies) | Resolutions | Next draw |
|---|---|---|---|---|
| `w2c`, `78adf99` | 1,740,518 | 55; 207, 1,000, 1,000 | 6,000 | 108454 |
| this task, `provoking=False` | 1,761,875 | 55; 207, 1,000, 1,000 | 6,000 | 108454 |
| this task, `provoking=True` | 3,116,414 | 49; 180, 1,000, 1,000 | 6,000 | 401888 |

The first two are the same fights; the 21k calls between them are the
enemies' economies handed back each turn, the per-step charge and the Speed
read before each walk. The third is new work, attributed by cumulative time
in the same profile: the 1,600 opportunity attacks 0.26 s (inside
`MovementWatch._offer()`'s 0.31 s), the enemies' `Move` planning 0.44 s over
3,000 plans (the `CRAWLS` and `NO_APPROACH` scans of each mover's effects added
since, and the shortest-route search's early stop taken back off), `walk_provoking()` 0.54 s in all, against `resolve_attack()`'s
1.50 s for the 7,600 attacks made. The hero's lowest closing HP over the run
is 19, so it never drops and Uncanny Dodge's gate still answers.

**The rate**: eight rounds of three arms, the order reversed every other
round, each arm a fresh interpreter on one container, `measure(1000, 3)`'s
body each:

| Arm | Median | Ratio to `w2c`, median (span) |
|---|---|---|
| `w2c`, `78adf99` | 15,785 | — |
| this task, `provoking=False` | 15,985 | **0.994** (0.910–1.118) |
| this task, `provoking=True` | 8,883 | **0.562** (0.534–0.593) |

The first ratio is noise, as the witness says it should be: the wiring costs
the old configuration nothing measurable. The second is not a slowdown of
anything the old configuration did; it is the configuration doing more per
counted resolution. Counting the uncounted opportunity attacks too would read
11.3k attacks a second, 0.71 of `w2c`, and the rest is the walking: the
enemies now plan routes around each other every turn, and the hero walks every
round. A second agent's test runs shared the container for part of it, and
every arm reads below `w2i`'s figures; only the ratios travel.

**For the `⏸` gate that revises the budget** (`docs/questions.md` #10): the
human's floor was set against `w2i`'s re-measure of `w0i`'s configuration, and
`--no-provoking` is that configuration, unchanged by this task. Whether the
budget is quoted against it or against the provoking default — which is what
a real fight's walking and reactions cost, at two opportunity attacks a round,
more than most fights make — is the gate's call; the default is the one the
row asked to be re-run.

### What this task deliberately did not do

- **No `away_from` or `hold`.** `Move` is the one form the default policy
  needs; the selector grammar is `w2e`'s.
- **No pass-through and no Difficult Terrain**: #60.
- **No visibility gate and no hook for entering reach**: #21 and #22 stay with
  `w3f`.
- **No attachment of `OpportunityAttacks` at seating.** `w2f`'s loader.

Sources: `ROADMAP.md` `w2c2`, § The W0 debt register #18–#22, #26, #28, #34,
#57, #60–#62; § Sequencing principles 10; § w0g3, § w1f, § w2b, § w2c; DESIGN.md
§ Reactions in the APL, § The APL, § Module layout; XPHB "Combat" ->
Opportunity Attacks, "Movement and Position", "Actions" -> Disengage; Rules
Glossary "Frightened", "Prone".

**The owner's answer to `docs/questions.md` #19** (2026-11-04, recorded by `w2j`): A, no step closes in. Confirms the choice taken.

## The `w2a` spec correction — the engine halves move to `w2f`

`w2a`'s done-when asked for two things outside `content/`: removing
`stats.GREATSWORD` from the spike and the skeleton (#13), and a ranged branch
in `engine/attack.py` (#24). `docs/progress.md` is a serial queue, and on it
`w2c2` releases those files before `w2a` starts. On 2026-11-03 the owner
departed from it to make up lost time. They ran `w2a`, `w2c2` and `w2d` at
once, each told to flip only its own row and to stay inside its Produces cell,
so the queue file still shows the serial order. While the three run, `w2c2`
holds `engine/attack.py` and `tools/spike.py`. The skeleton is nobody's, but it
calls the constant #13 removes, so it goes with the spike; the contract tests
that import it keep the weapon as a fixture, since they must run without
fetched data.
Both halves therefore go to `w2f`, the first task after the parallel ones that assembles a creature from
its equipment. The next `⏸` plan review may re-own them. What `w2a` owes both
is the data: the normal/long pair on `Weapon` and the Strength requirement on
`Armour`, plus the Versatile die the Weapon table prints, which `w2f` rolls
when a build holds the weapon in two hands. The three `creatures/stats.py`
fields are added to its Produces cell, since #27 already said "`w2a` lands the
field". `w2f`'s new engine work is a hot-path change, so its row asks for the
paired spike run and marks it solo within the task, as `w2b`'s row did for its
`hooks/contexts.py` widening.

The Blowgun's damage is a flat 1 with no die, and `Weapon.damage` is dice only.
A d1 would double to 2 on a Critical Hit, so `w2a` declares it instead of
importing it (#63, `w2f`). The row's "38 weapons" stands, as 37 imported plus
one declared. "`species.json`" is 5etools' `races.json`.

## w2a — the content ACL

### The fields on `Weapon` and `Armour`

The engine halves of the row went to `w2f` (§ The `w2a` spec correction).
An importer that cannot put the range or the Strength requirement on the
value it returns would have to drop them, so both are fields now. They are
additive and default to `None`, so no caller changes, and the `Weapon` protocol stays at six members (§ w1f) until the
branch that reads the range exists. `versatile_damage` is in for the same
reason: the Weapon table prints the two-handed die, and an importer that
dropped it would leave a later task re-reading the source.

### What leaves the package

`Weapon`, `Armour`, `Dice`, the `rules` enums, and three plain records:
`FeatureText` (a name, a level, prose with every `{@tag}` reduced to what the
page prints), `ClassTable` and `Species`. No 5etools code (`dmg1`, `2H`, `HA`,
`casterProgression`) appears in any of them, and the `content`-marked test
checks every class, subclass and species prose block for a leftover `{@`.
`ContentError` is defined in `content/loader.py` rather than `core/errors.py`,
which content work may not touch, and subclasses `DndSimError` like every
other deliberate raise.

### The Shield is checked, not returned

Holding a shield is `Creature.shield`, worth `SHIELD_AC_BONUS` (§ w1a). The
importer therefore returns no Shield value. It checks the printed +2 against
the constant and raises if the two disagree, which is how § w0b asked the
spell-slot tables to be treated: two copies of one number, checked at the ACL
rather than one picked as the winner.

### Spell slots, the same way

A caster's `rowsSpellProgression` is compared with `rules.constants.spell_slots`
and never returned as a column. 5etools labels the 2024 half-caster row
`artificer`, since the Paladin and Ranger now cast from level 1; it maps to
`CasterProgression.HALF`, and the check passing on the real data is what shows
that `HALF_CASTER_SLOTS` is the 2024 row. Pact Magic's "Spell Slots" and
"Slot Level" columns are checked against `PACT_MAGIC_SLOTS` the same way, and
are kept as columns too because the Warlock table prints them as columns.

### The Blowgun is declared, not approximated

Its damage is a flat 1 with no die. A `Dice(1, 1)` would import it, and would
deal 2 on a Critical Hit where the rules deal 1, which is the crit trap
DESIGN.md § Structural prevention exists to make unwritable. It is listed in
`weapons.NOT_IMPORTED` with the reason (debt #63). The list is
checked against the data in both directions: any other weapon without a die
raises, and an entry the data no longer holds raises too.

### Reference resolution flattens

A `refClassFeature`, `refSubclassFeature` or `refOptionalfeature` inside a
feature's entries becomes a `FeatureText` of its own, placed right after the
feature that referenced it. The referencing feature's prose keeps only the
name. Inlining the text instead would bury Frenzy inside "Path of the
Berserker", where a W4 author looking for Frenzy would not find it. A
referenced optional feature, such as an invocation, has no level of its own, so
it takes the level of the feature that offered it. A reference that names
nothing raises.

### The tests and the data

`data/` is gitignored, so the contract tests run on hand-built fixtures shaped
like the 5etools files, one per translation and per refusal. The real data is
tested under a `content` marker, deselected by default the way `bench` is, and
asked deliberately with `uv run pytest -m content` after
`python -m dndsim.content.fetch`. Run without the data, it raises in
`Dataset()` rather than skipping, so it cannot pass on nothing. CI does not
fetch the data, and giving it a fetch step is a `.github/workflows/` edit, which
is the human's to make (`docs/workflow.md` § Merge authority).

### Fetch

`git ls-remote` names the upstream HEAD commit, and a SHA passed in must be a
full 40-hex commit: a branch or tag name moves, so a `VERSION` holding one
would cite a tree nobody can fetch again. Every file is then read from
`raw.githubusercontent.com/…/<sha>/data/`, never from `main`, so the SHA in
`VERSION` is the tree that was actually read. The files go into a staging
directory beside the target, and the target is replaced only after the last
file has arrived. `python -m dndsim.content.fetch [sha]` is the entry point
until the CLI lands in `w2h`, which wires `dndsim content fetch` to it.

## The W2 mid-wave review (w2c, w2c2, w2d, w2a) and the M0 budget revision

`w2i`, `w2b`, `w2c`, `w2c2`, `w2d` and `w2a` landed since § The M0 / W1
milestone review; the last three ran at once, in sessions the owner started.
The model is § The W0 plan review. **One number moved and the human had
already ruled on it**: the budget comes down to 22k. Everything else this gate
changed is where four debts and two `w2c2` obligations go, and how the queue
reads a row run out of order. No open `Answer #<n>` issue was found.

### The budget is 22k, on `--no-provoking`

The owner's answer to `docs/questions.md` #10 accepts the measured rate with
~22k as the floor, and asks for the figure `w2i`'s re-measure justifies.
`w0i`'s method set 30k as "the measured ~31,500 with the run-to-run spread
taken off" (§ w0i, The budget, revised once). `w2i` measured 0.745 of W0, so
~23.5k carried onto `w0i`'s ~31.5k, with a span reaching down to 0.701 (~22.1k).
Taking the spread off as `w0i` did and rounding down to the thousand, as `w0i`
did, gives **22,000**, which is also the owner's floor. It is set in the places
`w0i` set 30k — `BUDGET_PER_SECOND`, DESIGN.md § Performance, the `w0i` row and
the M0 blockquote — and in the places that cite them: CLAUDE.md, the M0 node
of the wave diagram, the wave table, and DESIGN.md § Cost, honestly, whose
derivation estimates rise by the ratio 30/22.

**The configuration is `--no-provoking`.** `w2c2` left the gate a choice
(§ w2c2, What it cost the benchmark): its default now has the hero chase a
skirmisher out of the other enemies' reach, drawing two opportunity attacks a
round, at 0.562 of the rate per counted resolution. `--no-provoking` is the
configuration before `w2c2`: no fall-back and no reactions, the enemies closing
by the spike's own stepping rather than `Move`, and a `World` with no log. So a
change to `Move` or to the world's log records is priced on the default only. The owner's floor was priced on `w0i`'s configuration — "about 3
minutes a build comparison" — and `--no-provoking` is that configuration
unchanged. Quoting the budget on the provoking default would mean ~13k, under
the floor the owner set, which is not this gate's to take. So the gate test
measures `provoking=False`, and `main()` gives a verdict only on that
configuration. The provoking default stays the spike's default, and the rows that
change the walk (`w2e`, `w2f2`, `w2j`) price their ratios on both. DESIGN.md
§ Performance now says what that much provoking costs a comparison, nearer
five minutes a core than three. On this gate's container the two read 14,072 and 8,084, a
ratio of 0.574, consistent with `w2c2`'s; the absolute numbers are a slow
container's and only the ratio travels.

### The four rows this gate owned, and `w2j`

#57 (Shove and Grapple), #61 (the Unconscious Shield) and #62 (standing up
from Prone) were filed against this gate to place. Two findings decide where:

- **Shove and Grapple are options of Unarmed Strike**, and Unarmed Strike deals
  1 plus the Strength modifier with no die: the Blowgun's shape exactly (#63).
  A Command built before #63's representation exists would write the d1 the
  crit rule forbids. So the row that holds them depends on whatever retires #63.
- **They must exist before W3's paper pass**, which reads the action
  vocabulary; W4's Grappler and the Monk need them. W2 is the place.

So **`w2j`** is a new 👥 row after `w2f`: Unarmed Strike with its three
options, the Grappled escape and drag, standing up, and the Shield. **#60 moves
into it from `w2e`**: passing through a creature's space is a rule of the walk,
not of the `move:` clause, and `w2e` is the largest row left in W2. `w2j`
changes the route search, which `w2c2` measured at about a third of
`resolve_attack()`'s time, so it is priced on both configurations.
#49's "nothing applies a condition as an action" is no longer the reason it is
exact; the one condition that grants a condition immunity (Petrified, to
Poisoned) is not one `w2j` applies, and the row says so.

### `w2f` splits

`w2f` carried the schema, the `Character`, `Dispatcher.bind()` and five debts,
then took three more from the `w2a` spec correction (#13, #24, #63) and a
hot-path widening. `w2c`'s row was split at about fifteen files for the same
reason (§ The `w2c` spec correction), and `w1j`, `w2c` and `w2a` — the large
rows of this stretch and the last — each reached the round cap. The seam was
already there: the three re-owned debts are the imported weapons reaching the
engine, need no schema, and are hot-path work. **`w2f2`** takes them, 🔒, on
`w2a` and `w2c2`; `w2f` keeps the schema and the `Character` and depends on
`w2f2`, so the two never hold `engine/attack.py` at once. `w2f2` also writes
its flat damage for a weapon that is not a table entry, since `w2j`'s Unarmed
Strike is the second reader. #36's two readers, `engine/saves.py` and
`engine/dying.py`, were missing from `w2f`'s Produces cell and are added.

### What landed and what the rows had not caught up with

- **`w2e`'s Produces cell named `apl/` alone.** Its done-when retires #14 and
  #34 in `tools/spike_apl.py` and `tools/spike.py`, reads `creatures/dummy.py`
  for #59, and its `move:` clause extends `Move`. The cell now names them, and
  `w2d` is a dependency. Its benchmark line said "`dndsim bench`", which is
  `w2h`'s CLI; it now names the spike and both configurations.
- **`Move` contradicts DESIGN.md § Module layout.** That section says
  `actions/` holds every Command whatever it costs, and `Move` is an `Action`
  in `engine/turn.py`, placed there because the layout listed no move Command
  (§ w2c2). DESIGN.md is the one that is right — the boundary is the rule, and
  the list is an index — so `w2e` moves `Move` to `actions/move.py` as it adds
  `away_from` and `hold`. The layout also lists the files that landed and were
  missing: `stabilize.py`, `pick_up.py`, `d20.py`, `dying.py`, `healing.py`,
  `species.py`.
- **Two obligations a record handed on that no row carried.** `w2c2` says
  `w2f`'s loader attaches `OpportunityAttacks` with the gate wired; `w2f`'s row
  now says so, and `w2e`'s says the dummy gets the rule from its compiled
  policy, since it has no build. `w2c` handed "who is surprised" to `w2f`'s
  scenario, but `w2f` holds no encounter; it is **debt #65**, `w2g`'s.
- **Not filed:** `w2b`'s cheaper condition announcement — ask whether anything
  listens before building the context. It is a lever with no cost behind it
  yet, and no feature listens to either hook before W4.

### No W8 seam is uncut

`w2c`'s `Policy` is the seat `w2e`'s `Apl` takes, `best_scored` and the
round-trippable `Apl` are still `w2e`'s, the seed list and per-seed vector
`w2g`'s, and `Perturbation` `w3f`'s.

### The queue

- **The second ⏸ moves to after `w2f`.** Where it stood it would have reviewed
  `w2e` alone, since `w2a` and `w2d` below it ran early. A gate sits every two
  or three tasks (`docs/workflow.md` § Plan reviews); after `w2e`, `w2f2` and
  `w2f` it sees the APL and the loader that binds it together, which is where
  the seam the two share would show a crack.
- **A row run ahead of its place is skipped.** "The row below" in
  `docs/progress.md`, `/next-task` and `/plan-review` is now "the first row
  below that is not `done`". This gate's flip makes `w2e` `next`; `w2e`'s will
  pass over `w2a` and `w2d` to `w2f2`.

### Parallel runs stay the owner's mode

The owner ran `w2c2`, `w2d` and `w2a` at once for pace, and asked whether that
should become the procedure. **It should not become the loop's default; it is
written down as the owner's mode, with the conditions this run showed it
needs** (`docs/workflow.md` § Parallel runs). Three rows merged in about the
time of one. What it cost:

- **A spec correction mid-review.** `w2a`'s row needed `engine/attack.py` and
  `tools/spike.py`, which `w2c2` held. The correction (#69) moved the work to
  `w2f` while `w2a`'s PR was under review, and two verdicts carried CONFIRMED
  spec findings against a row that was about to change. `w2a` then reached the
  round cap.
- **Behaviour deferred.** `w2d` could build its turn knobs only as data (#59),
  because the walk was in flight beside it. That was the right call, and it
  is also work moved onto `w2e` and `w2g`.
- **A measurement on a shared container.** `w2c2` records another agent's tests
  running beside its paired runs, which principle 10 says not to do.

The loop cannot run rows in parallel anyway: the watchdog starts nothing while
a `claude/task-*` PR is open, which is the double-start guard, and changing it
is a Routine prompt only the owner can paste. Of what is queued, `w2j` and
`w2g` are the pair that meets the conditions — disjoint files, one priced.

Sources: § w2i, § w2b, § w2c, § w2c2, § w2d, § The `w2a` spec correction,
§ w2a, § w0i; `ROADMAP.md` W2, M0, § The W0 debt register #13, #24, #36, #49,
#57, #59–#63, #65; DESIGN.md § Performance, § Cost, honestly, § Module layout;
`docs/questions.md` #10, #15; PRs #62, #65, #66, #67, #69.

### Retro

Six PRs since the last gate. `w2c` (#62) and `w2a` (#67) reached the round cap
and were held — `w2c` on four findings, `w2a` on one CONFIRMED — and each hold
was cleared by a single push once the owner said to; `w2c2` (#66) and `w2d`
(#65) merged clean. `w2a` also needed a spec PR (#69) mid-review.

- **The hold is now the session's to clear once.** Both holds sat until the
  owner said to push the named fixes, which is what `docs/workflow.md`
  § The review loop already let a later session do. A session that reaches the
  cap with a CONFIRMED finding open now pushes those fixes alone and takes the
  next verdict as final; only then does a row become `held`. `w2a`'s clearing
  push was followed by a second commit, a PLAUSIBLE refactor; the rule now says
  the fixes go "alone, once, and nothing after".
- **Parallel runs have written conditions** (above), each from a cost this run
  paid.
- **The queue's "row below" wording** is fixed in the three files that carried
  it (`docs/progress.md`, `/next-task`, `/plan-review`).
- **Proposed, not made:** CI fetches the pinned 5etools data and runs
  `pytest -m content`. `w2a`'s final verdict raised a PLAUSIBLE finding about
  the Monk and Warlock tables that only the data could settle; the reviewer
  could not fetch it, and the session answered it by hand. It is a
  `.github/workflows/` edit, so it is `docs/questions.md` #20.
- **Not proposed:** a check on `docs/questions.md` numbers being reused. `w2d`
  took #18 after `w2c`'s process row left it, which made one pointer in § w2c
  ambiguous; it has happened once and the pointer is fixed.

**The owner's answer to `docs/questions.md` #20** (2026-11-04, recorded by `w2j`): A, CI fetches the pinned copy and runs the import test on every change. A workflow edit, so it is the owner's to merge; debt #77 holds it.

## w2e — the APL, compiled

**A build's policy is now text an author writes.** `apl/` parses the three
clauses of DESIGN.md § APL against one AST whitelist and one namespace schema,
and the result is the `Policy` the turn loop asks and the `Gate` the dispatcher
asks. The spike's eight hand-compiled callables are gone: `SPIKE_APL` in
`tools/spike.py` is the YAML of that section, compiled by this package, which
is what the benchmark below prices. Retires #11, #14 and #34, and the half of
#59 that `w2d` handed over.

### The whitelist is a rewrite, not a filter

Each clause is parsed with `ast.parse`, every node is checked against the
allowed set, **and the checked tree is rewritten before it is compiled** —
the author's text is never what runs. The rewrite is where three things are
settled once at load rather than on every evaluation:

- a root becomes an attribute read off the namespace object;
- a group in a numeric position becomes `len(...)`, which is what makes
  DESIGN.md's own `enemies.within(30) >= 1` and `allies.down >= 1` mean what
  they say;
- a field read off a creature-valued expression becomes a call that reads `0`
  from nobody, so `trigger.mover.hp_pct < 0.5` is false rather than an
  `AttributeError` when the offer carries no mover.

A filter that approved the author's own tree and then `eval`'d the source
would have to re-derive each of those at run time, and the second
implementation is where the two disagree.

### Paths carry a kind, which is what makes the failure a load-time one

`NamespaceSchema` gives every path a `Kind` (number, bool, creature, group,
cell, node), so a clause is type-checked while the build loads: `lowest_hp of
self` and `enemies.in_reach.hp` are refused there rather than raising at
simulation-minute-nine, and `target:` is refused unless it evaluates to a
creature or a group. The kinds are the reason the grammar needs no coercion
rules written anywhere else.

`self` is the one root a build widens. `NamespaceSchema.extend(name, kind,
read)` declares state a feature provides — the spike declares
`self.raging` — and `build_namespace()` generates the `SelfProxy` subclass that
answers it, per schema, the way `reopen()` is generated per context class
(§ w0f). That is also what makes the done-when's own example work:
`self.ragging` fails at load *with a suggestion*, because `raging` is in the
schema to be suggested. Without the extension mechanism the suggestion could
only name the engine's own fields, and the typo the author actually makes is
on their own feature's state.

### One grammar, three clauses, and only one piece of sugar

`if:` compiles to a bool (or a group, true when it is not empty); `target:`
compiles to a creature or a group; `move:` is a mode and a selector. The only
sugar is `<picker> of <group>`, rewritten to `<picker>(<group>)` before
parsing, so the five pickers are ordinary calls in the same whitelist. `move:`
is read by three regexes — `toward … until in_reach`, `away_from … to_max_range`,
`away_from … to <n> ft`, `hold` — each of whose selectors goes through the
same compiler. A clause's compiled form records the paths it read
(`Apl.reads`), which is what `w2f`'s loader will prove an APL against the state
a build has.

### A `move:` clause names a creature; the Command picks the square (#34)

The stand-in computed its destination by arithmetic on two anchors, which is
exact only while both creatures are one square (#34). Rather than fix that
arithmetic, this task deletes it: the clause names *who* to close on and
`actions/move.py` answers *where to stand*, and `Move` already searches the
squares whose footprint has the target in reach (§ w2c2). The destination is a
footprint question and it is now asked in exactly one place.

That is why `Apl.walk()` returns a `Walk` Command rather than a `Cell`: a cell
would need the engine to re-derive legality, provocation and the per-step
charge the Command already owns.

### `Move` moves to `actions/`, with `Walk` and `Retreat` beside it

DESIGN.md § Module layout says `actions/` holds every Command whatever it
costs; `Move` was in `engine/turn.py` because the layout listed no move Command
(§ w2c2), and the W2 mid-wave review ruled the layout right. So `Walk` is the
shared base — the plan, the fear and crawling scans, the charge and the
`on_move` dispatch — and the two subclasses differ only in the route they plan.
`engine/turn.py` keeps offering a `Move` per enemy out of reach, and now also
accepts a `Walk` of the acting creature's own from a policy that planned one,
since a `move:` clause's destination is not one of the offers.

`Retreat` searches rather than stepping away in a straight line: a
breadth-first sweep of the squares this turn's movement reaches, taking the
nearest one that is far enough away, or — when none is — the farthest it can
reach. A straight-line step walks a kiter into whatever stands behind it and
reads as a movement bug rather than a policy one; the sweep is bounded by the
movement left, which is six squares for a typical Speed.

### An `Apl` is an artefact before it is a policy

Unbound, an `Apl` holds its entries, their compiled clauses, a canonical hash
and nothing creature-shaped: `from_yaml()` / `to_yaml()` round-trip it, and
equality and the hash are the entries' alone, so provenance does not depend on
who is holding the list (W8's seam — DESIGN.md § A derived APL is an artefact
with provenance). `bind(owner, world)` returns the copy a creature is asked
through, sharing the compiled clauses and holding a namespace of its own.
Asking an unbound list raises `EngineAssemblyError` rather than reading as an
empty policy.

It answers two questions with one list. `first(offered)` takes a set of action
ids, which is the shape the dispatcher's offer and the spike's economy-filtered
turn have; `choose(actor, offers)` takes the Commands `engine/turn.py` offers
and is the `Policy` protocol. Both walk the same compiled entries in order, so
there is no second ordering to disagree.

**Reactions are entries like any other**, so `allows()` is the same walk
narrowed to the entries that claim a gate id, the first passing one answering
(DESIGN.md § APL: "takes the first passing entry"). The first cut kept only
the first entry per gate, so a second `opportunity_attack` entry with a
different `if:` was never asked; the independent test pass caught it. On a movement offer it binds
`trigger.mover`, `trigger.origin`, `trigger.destination` **and** `target` from
the `LeaveReachContext` before it asks, which is what lets an entry read
`trigger.mover.hp_pct < 0.5` or `target.hp` at the moment the mover is leaving.
An action id is its own gate id unless the build maps it (`gates=`): the spike's
features declare `barbarian.reckless_attack` under the id `reckless_attack`,
and keeping that mapping outside the grammar is what stops a feature's internal
id leaking into the language an author writes.

**Unmentioned is OFF, movement excepted.** `allows()` on a gate no entry claims
is `False` with no condition written. The one exception is compiled, not
branched: a list with no `move:` clause anywhere compiles `DEFAULT_MOVE`
("toward nearest of enemies until in_reach") through the same grammar and
offers it when no entry was taken, so the default closing is a clause like any
other rather than an engine heuristic.

**`best_scored` is reserved now** (DESIGN.md § `best_scored`): it is in the
closed vocabulary, so an entry naming it compiles, and `unprovided()` — the
loader's "APL action id no attached feature provides" check, which `w2f` will
call — never reports it, permanently. Nothing offers it, so such an entry is
skipped until `w8b`.

### The dummy's policy is compiled from its profiles (#59)

A `TargetDummy` has no build and no `apl:`, so `apl/dummy.py` writes one from
`spec.threat_profile` and `spec.movement_profile`: `static` is `hold`,
`closes_to_melee` is this row's own default clause, `kites_at(r)` is
`away_from nearest of enemies to r ft`, and the threat profile is the picker in
both the `target:` and the closing `move:`. `arm_dummy()` binds that policy as
the dummy's gate and attaches `OpportunityAttacks`, which is `w2d`'s moved
done-when clause: a dummy that closes to melee provokes and is provoked, so
the grid is exercised rather than decorative. `w2g` is still where a dummy's
scripted attack and Regeneration become behaviour.

### What the first review found

- **`target` is bound before an `if:` reads it.** `choose()` and `first()`
  asked an entry's `if:` before its `target:` bound anybody, so a clause
  reading `target.hp` read the last pick's creature. An entry whose `if:`
  reads a `target.*` path is aimed first (`_aim`): the first of its `target:`
  picks an offer is against, else its first pick; with no `target:`, the
  nearest matching offer's. Only entries that read `target` pay for it,
  which the compiled clause's `reads` says at load. A gate's `allows()` is
  unchanged: there the offer *is* the target, bound by whoever asks.
- **Division is by a non-zero number written out, or refused at load.** An
  unbound target reads 0 by design, so `self.hp / target.hp` would load and
  then raise mid-encounter, which DESIGN.md § Failing loudly puts at load.
  No clause in DESIGN.md or the spike divides; `hp_pct` is the ratio an
  author wants.
- **`with:` ships with the other three.** DESIGN.md § APL writes it into an
  entry, and adding a key after builds exist is the migration the row names.
  Each parameter is an expression through the same whitelist, compiled at
  load and counted in `reads`; checking the names against a feature's
  declared `params` is the loader's, `w2f`'s, since only it knows the
  feature.
- The four copies of the creature field list (`CREATURE_FIELDS`, the
  compiler's readers, both proxies) are held together by a contract test
  rather than generated, so each stays a plain read.

### What the second review found

- **A turn with nothing on offer still asks the policy while movement is
  left.** `take_turn` ended the turn on an empty offer list, and `offers()`
  holds only a `Move` toward an enemy out of reach, so a later entry's
  `move: "away_from …"` was never asked once the action was spent: no build
  could hit and run, and no `kites_at` dummy could back off after swinging.
  The loop now ends on an empty list only when no movement is left. That
  also reaches an Incapacitated creature with Speed, which § w2c2 already
  says may walk: it is asked with nothing offered, and only its own `Walk`
  is accepted, so it still takes no Command. `w2c`'s tests that asserted
  the policy was never asked were rewritten to the new contract by the
  independent test pass.
- **`trigger.origin` and `trigger.destination` compare as squares**, equal
  or not, and nothing else; they were readable at load as a kind no
  operator accepted.
- The `best_scored` docstring no longer names the task that will offer it;
  that is DESIGN.md § `best_scored`'s.

### What the third review found

- **An `Attack` the APL picks carries the APL's `trigger.*` root.** The turn
  loop's offers are built with none, so the root kept whatever an
  opportunity attack last wrote and a gated `if: "trigger.crit"` could pass
  on a plain hit. The policy hands its own root to the offer it picks, rather
  than `offers()` learning about policies.
- **`World.seating` is read-only**: the roster cache trusts it, so only
  `seat()` and `leave()` move it.

### What the fourth review found

- **A group in `and`/`or`/`not` reads as a bool.** Python's `and`/`or`
  return an operand, so `enemies.in_reach or self.down` produced a tuple the
  compiler had typed as a bool, and `== True` on it was false. A group
  operand is wrapped in `bool()` where it is read as a condition.
- Three citations were corrected: the spike's docstring (the hero walks by
  `Move` in both configurations, so a `Move` change is priced on both), the
  debt register's count, and `Retreat`'s tie-break order.

### The hold, and how it was cleared

The final verdict at the round cap left four findings open, and the row was
held. The owner said to fix everything and merge, which cleared it:

- **Each `trigger.*` offer replaces the whole root.** `bind()` (an attack)
  clears the mover and squares, and `offer_movement()` clears `crit` and the
  estimate, so neither kind of offer reads the other's leftovers.
- **A reaction reads the attack landing on it.** During an attack,
  `allows()` binds `target` to the other party (DESIGN.md § The APL: a
  reaction's default target is the creature that triggered it), and a
  defender's `trigger.*` takes the attacker's root when that holds the newer
  offer: every offer is stamped from one counter, and each `bind()` of an
  APL records its creature's root. Syncing at the ask, rather than having
  every attack fan out to both roots, covers the opportunity attacks
  `arm_dummy` builds as well as the turn loop's, and leaves a root a caller
  passed straight in (the spike's) untouched. Only `target`'s identity and
  a root the engine already bound are read off the attack; the offer's facts
  are never scraped from the context. An attacker with no APL and no root passed by its
  caller tells nobody, so a defender then reads its own last offer; every
  creature `w2g`'s encounter seats is APL-driven (#66), which closes it. The
  check runs on every gated question asked during an attack: the witness
  goes from 1,885,098 calls to 1,930,358 on `--no-provoking` with the same
  fights, on top of the rates above and counted in debt #67.
- **`canonical_hash` keeps `with:` in written order**, as `==` does.
- **A `toward` move over a group ends at a pick already in reach**: walking
  on toward a later pick would leave the first one's reach.

The performance done-when stays missed (debt #67), merged with the owner's
instruction rather than met.

### What it cost the benchmark

The spike's hero now runs on the real compiler, and its `move:` clause goes
through `Move`, which lands it one square from where the stand-in's arithmetic
put it (lowest `y` of three squares equally near, against the arithmetic's
straight-line one). In the `--no-provoking` arm that one square put the third
enemy's single fixture step onto an occupied square, which cost the arm an
attack a round — 25 counted resolutions an encounter instead of 30 — and
quietly made the configuration the budget is quoted on *less* hostile. So the
fixture's own stepping now takes the nearest **free** square in reach, the way
`Move` does, and both arms count 30 again. The fixture keeps its anchor
arithmetic, which is exact for the Medium creatures the spike builds: it is
what the enemies closed by before `w2c2`, and `--no-provoking` has to stay the
configuration the owner's floor was priced on (§ The W2 mid-wave review).

**The witness**, the fixed 200-encounter profiled run at seed 0, against the
milestone branch at `3804f05`:

| Arm | Calls | Last encounter's closing HP (hero; enemies) | Resolutions | Next draw |
|---|---|---|---|---|
| `3804f05`, `provoking=False` | 1,762,676 | 55; 207, 1,000, 1,000 | 6,000 | 108454 |
| this task, `provoking=False` | 1,885,098 | 55; 207, 1,000, 1,000 | 6,000 | 108454 |
| `3804f05`, `provoking=True` | 3,120,215 | 49; 180, 1,000, 1,000 | 6,000 | 401888 |
| this task, `provoking=True` | 3,286,104 | 49; 180, 1,000, 1,000 | 6,000 | 401888 |

Every encounter's closing hit points fingerprint identically within each
configuration, so these are the same fights. The first cut made 1,981,130 and
3,535,259; three levers took it down: a gate's entries compile to one condition
and `_passes()` is inlined; the `enemies`/`allies` proxies keep who is seated on
which side until `World.seating` moves, filtering only death on each read; and
`Move`'s stand search stops asking `in_reach()` of a box that is exactly the
anchors in reach. The last one is most of the provoking arm's recovery, since
every enemy closes by `Move` there.

**The rate**: six rounds, each arm a fresh interpreter, the order reversed
every other round, `measure(1000, 3)` each:

| Configuration | `3804f05` median | This task median | Ratio, median (span) |
|---|---|---|---|
| `--no-provoking` | 25,573 | 23,622 | **0.919** (0.900–0.956) |
| provoking | 14,523 | 14,168 | **0.980** (0.942–0.997) |

**This misses the row's "costs no more than the stand-in did"**, and the
miss is recorded as debt #67 rather than closed by trimming the configuration.
By cProfile cumulative time over 1,000 encounters on `--no-provoking`: the
hero's `move:` clause goes through `Move` at 0.20 s against the stand-in's
0.09 s of anchor arithmetic, which is #34's footprint search being done at
all; the clause reads (`first`, `target`, `allows`) at 0.32 s against the
stand-in's 0.18 s, the namespace reading live state the stand-in held as
fixed tuples; and the fixture's own free-square stepping at 0.09 s.

The first review's fixes leave both counts where they are: no entry the
spike's hero is offered on its turn reads `target`, so `_aim` never runs. A
fourth lever was measured and taken back out: `Move` asking `in_reach()`
before its economy and route, for the turns that start in reach. It read
0.927 (0.905–0.961) on `--no-provoking`, inside the span above, and 0.954
(0.929–0.972) on provoking, where every mover not yet in reach pays the extra
question.

**The owner's answers to `docs/questions.md` #21–#23** (2026-11-04, recorded by `w2j`): A each — the normal range, as far as it can get, and always. Each confirms the choice taken.

## The `w2f2` spec correction — the data CI lacks, the column, and the world

`w2f2`'s row asked three things its Produces cell could not deliver.

**The spike and the skeleton cannot read the table in CI.** `data/` is
gitignored and CI runs `uv run pytest` with `content` deselected (§ w2a, The
tests and the data), while `tests/bench/test_skeleton.py` and the unmarked half
of `tests/bench/test_spike.py` build both tools on every push. A tool that
loads its greatsword from `Dataset()` therefore turns CI red, and one that falls
back to a hand-written weapon when no data is there is #13's second definition
again, now silent. So the tools read the table only in `main()`, and take their
weapons as parameters everywhere else; the default suite and `-m bench` pass a
fixture of each weapon, and a `content`-marked test asserts each fixture equals
its imported entry, so the one copy that remains is in `tests/` and is checked
against the source. The spike's maul is the same kind of hand-written weapon in
the same file and goes the same way. Editing CI to fetch data was rejected: it
is a `.github/workflows/` change the loop cannot merge (`docs/workflow.md`
§ Merge authority), and it would make every push depend on an upstream mirror.

**A range does not say what kind of weapon it is on.** The ranged branch asks
"is this a ranged weapon?", and the fields `w2a` imported cannot answer it: a
Dagger (Melee; Finesse, Light, Thrown, 20/60) and a Dart (Ranged; Finesse,
Thrown, 20/60) share Finesse, Thrown and the range, and Light says nothing
about either kind, so only the table's Melee/Ranged column tells them apart —
which decides whether the attack is a melee or a ranged one and, for
a weapon without Finesse, whether it uses Strength or Dexterity. The importer
reads the column (`type` `M`/`R`) and drops it, so `content/weapons.py` keeps
it and `Weapon` and its protocol carry it. With the range, the protocol grows
from the six members § w1f fixed to eight, and `w2f2` changes `CLAUDE.md`'s
ruling to eight. A thrown melee weapon is thrown only at a target outside its
reach: within reach the same attack is a melee one with no close-combat
Disadvantage, and which to make is otherwise a policy question nothing here
offers.

**The close-combat rule needs the creatures around the attacker, and
`resolve_attack()` has only two.** XPHB "Ranged Attacks in Close Combat" asks
whether an enemy that is not Incapacitated is within 5 feet of the attacker. `resolve_attack()` is given
the attacker and the defender, and the `Attack` Command, which calls it, holds
no world; `engine/turn.py`'s `offers()` builds it without one. The
Command is therefore given the `World`, `offers()` passes it, and
`resolve_attack()` reads the enemies off it. A ranged attack made without a
world raises: skipping the check would silently drop the Disadvantage, which
is the approximation-into-silence § w1h forbids. A melee attack never asks.

**An opportunity attack is a melee attack.** XPHB "Opportunity Attacks" lets
the reacting creature "make one melee attack with a weapon or an Unarmed
Strike". Once `Weapon` can be ranged, `OpportunityAttack` would otherwise
resolve a Longbow shot as one. `OpportunityAttack.is_legal()` refuses it with
a ranged weapon, rather than the trigger skipping the offer, so the movement
observer is untouched; a thrown melee weapon is swung. The Unarmed Strike a
Longbow wielder may make instead is `w2j`'s, and its row now says so, which is
why `Creature.reach_ft` stays 5 for that wielder: the reach
is the Unarmed Strike's, and the route search keeps avoiding it.

Ammunition and Loading are not counted; nothing here spends an attack that
could be refused for lack of ammunition, and Loading binds only with Extra
Attack, which is not modelled (§ w2b, Attack is one attack). They are debt
#68, which the next `⏸` plan review places once `w2f` has said what a build
carries.

## w2f2 — the imported weapons in the engine

The row and its spec correction (§ The `w2f2` spec correction) settled what to
build; this records the choices the build made inside them.

### A flat damage is an `int` where the die would be

`Weapon.damage` is `Dice | int`. The Blowgun's 1 is an `int`, and the attack
adds it as a `flat` part, which `DamagePart.on_crit()` never doubles — the
same structural guarantee the wielder's modifier already had. A d1 was the
trap #63 named: it doubles to 2. A second field (`flat_damage` beside
`damage`) was rejected because it would be a ninth protocol member the row
does not allow and, worse, a second place the crit path reads: an author would
have to know that a weapon's damage is the sum of two fields, one of which
doubles. With one field there is one answer and its type says whether it is a
die. XPHB "Unarmed Strike"'s 1 plus Strength is `w2j`'s, built on this.

The `int` branch adds two parts — the weapon's flat, then the modifier when it
is non-zero — rather than one part of their sum, because `DamageBag.add()`
refuses an empty contribution and a Blowgun in the hands of a creature with a
−1 Dexterity sums to 0. That is a hit dealing no damage, not an error. The die
branch is unchanged, so the spike's arithmetic is too.

`Weapon` now refuses a flat below 1, and a Ranged or Thrown weapon with no
range (the ranged branch would have nothing to measure against); the importer
turns either into a `ContentError` naming the weapon. `NOT_IMPORTED` is empty
and kept, with its stale check: it is how the next weapon the domain cannot
represent is declared rather than approximated.

### The ranged branch

- **The ability follows the column, then Finesse.** A Ranged weapon attacks
  off Dexterity and a Melee one off Strength; Finesse takes the better of the
  two whichever column it is in, so a Dart thrown by a strong creature uses
  Strength. A Thrown melee weapon keeps its melee ability when thrown, which
  is why `attack_ability()` reads the weapon and not the attack.
- **Whether an attack is ranged is decided before the declaration.** A Ranged
  weapon always shoots; a Thrown melee weapon is thrown only at a target out of
  its reach. Anything else out of reach is refused as before, and past the long
  range is refused the same way: "nothing past it" is an attack that cannot be
  described, not a miss. `within_range()` is the one question `Attack.is_legal()`
  asks; `within_reach()` stays the melee one.
- **The engine imposes the Disadvantage on the declaration, stamped as itself,
  before any handler runs.** Stamping `engine.attack` with no phase is how
  `on_hit` already seeds the weapon's damage; doing the same on
  `on_declare_attack` puts the source in the same ledger every feature writes
  to, so Advantage cancels it by the one rule (XPHB Rules Glossary,
  "Advantage") and a handler reading `had_disadvantage` sees it. Close combat
  is asked first and long range second, and the ledger records whichever
  applies, since a second source would change nothing.
- **Close combat reads the effect flag, not the condition.** "Doesn't have the
  Incapacitated condition" is asked as `effect.INCAPACITATES`, not as
  `Creature.incapacitated`, because `engine/` names no condition and a test
  holds it to that (§ w2c, § w2c2). An ally is not an enemy and a dead creature
  is not counted (`enemies_of()`).
- **"Who can see you" is not asked**, because nothing can be (#39). Every
  enemy within 5 feet that is not Incapacitated counts, so a Blinded enemy
  beside an archer still imposes it. The module docstring declares the gap
  and #39's row already lists it.

### An opportunity attack is a melee attack, once

`OpportunityAttack` overrides `Attack`'s range question with the melee one —
not a Ranged weapon, and within reach — rather than asking both. The first cut
asked reach in `OpportunityAttack._permits()` and range again in `Attack`'s,
and the witness below caught it: 3,200 extra `within_range()` calls per 200
encounters, each one a second reach measurement.

### The weapons the tools swing

The spike and the skeleton take their weapons as parameters and read the table
only in `main()`. `tests/weapon_fixtures.py` holds the seven the suite needs —
the greatsword, the maul, and one of each kind the ranged branch tells apart —
on `pytest`'s `pythonpath`, so `tests/contract/` and `tests/bench/` import
one copy; `tests/content/test_dataset.py` asserts each equals its imported
entry. `measure_startup()` hands the two weapons to each spawned worker
pickled on its standard input: a worker that loaded the table itself would make
`-m bench` need the fetched data, which is what this row exists to avoid.

**The spike's maul changed and the fights did not.** The hand-written maul had
no properties; the imported one is Heavy, Two-Handed and Topple. Nothing the
spike attaches reads an enemy's weapon properties, and the witness shows the
same fights on both configurations.

### What it cost the benchmark

Priced as sequencing principle 10 asks, with the deterministic witness first,
on both configurations.

**The witness.** Over the fixed 200-encounter profiled run at seed 0, the same
fights before and after on both configurations — an identical fingerprint of
every encounter's closing hit points and an identical next draw from the
generator afterwards, under three `PYTHONHASHSEED`s — and the per-function call
diff accounts for every call:

| Configuration | Calls before | Calls after | Diff |
|---|---|---|---|
| `provoking=False` | 1,926,815 | 1,930,756 | +3,941 `isinstance` — one per hit, the `Dice` or `int` question |
| default (`provoking=True`) | 3,360,131 | 3,367,817 | +4,486 `isinstance` (one per hit) and +3,200 `OpportunityAttack._reaches()` (one per opportunity-attack legality check) |

Everything else the ranged branch adds is an attribute read on the melee path
(`weapon.ranged`) and calls only on a ranged attack, which neither
configuration makes. The first cut cost +37,340 and +82,685: `attack_ability()`
read both modifiers on every attack, where the old one read them only for a
Finesse weapon (+12,000 `modifier()` calls and the enum hashes under them), and
the double reach question above. Both were put back before the paired runs.

**The rate agrees.** Eight pairs per configuration, alternating arm order,
both arms in sibling worktrees (§ w1j): `provoking=False` median −0.9% (ratios
−5.2% to +2.7%, baseline 23.0k–24.0k), the default median +0.4% (−2.5% to
+2.3%, baseline 13.5k–14.1k). Not distinguishable from zero, and the witness
says why: one builtin call per hit.

### What this task deliberately did not do

- **Ammunition and Loading** are not counted (#68, placed by the next `⏸`
  review), and **a thrown weapon stays in the hand** (#69, placed with it).
  Dropping it at the target after each throw would strand a creature carrying
  five Javelins after one; keeping it lets a creature with one Handaxe throw it
  every turn. Which is wrong depends on how many it carries, which `w2f`'s
  equipment is the first thing to say, so the row waits on the same answer
  #68 does.
- **The Unarmed Strike** a ranged-weapon wielder makes in place of an
  opportunity attack is `w2j`'s.
- **Cover** is not modelled anywhere, ranged or melee; nothing here makes it
  more wrong than it was.
- **Nothing walks an archer to range.** `offers()` offers a shot at every enemy
  in range and a `Move` toward each, and choosing between them is the policy's.

## The `w2f` spec correction — the content a build is checked against

`w2f`'s done-when asks the loader to refuse what a build cannot hold, and every
refusal it names needs a fact no package imports. Checked against the upstream
files at the head of `5etools-src` on 2026-11-04:

- **#36: "a class grants proficiency in two saving throws".** The two are
  `proficiency` on each class entry in `class/class-*.json`. `content/` reads
  those files for their tables and their feature text and drops the field.
- **#25: "a build holding what it is not proficient with".** A class's weapon
  training is `startingProficiencies.weapons`: a list whose entries are
  unioned — `simple`, `martial`, and for the Rogue, beside `simple`, "Martial weapons that have the {@filter Finesse or Light|...}
  property". Deciding it needs each weapon's Simple or Martial category, which
  is `weaponCategory` on the item and is not on `Weapon`. Without it the
  schema can neither refuse nor price the weapon, which is the debt's text.
- **"Every choice a level 1–12 character makes", and AC from equipment.** The
  levels that grant an Ability Score Improvement, a subclass, a Fighting Style
  and Weapon Mastery are the class's `classFeatures` names; hit points need its
  hit die (`hd`); armour a class is not trained in is its armour training. A
  background's three abilities, its +2/+1 and +1/+1/+1 patterns and its Origin
  feat are `backgrounds.json`; a feat's category and level prerequisite (a
  General feat from level 4, a Fighting Style feat only through the Fighting
  Style feature) are `feats.json`. `fetch.py` fetches neither file.
- **"Unknown feature id fails with difflib suggestions"** needs a list of known
  ids. No feature exists before W3, so the list is the imported names of the
  feats, the classes and their subclasses.

The Produces cell named `builds/`, `creatures/character.py` and four engine and
stats files, and `content/` is not one of them. Writing those facts into
`builds/` instead would be the second copy of the dataset that § w2a's
boundary exists to prevent, and is what a later content version silently
disagrees with. So the import is its own 👥 row, **`w2a2`**, on `w2a` and `w2f2`
(whose weapon fixtures and `Weapon` it extends),
ahead of `w2f`, which now depends on it. That is the split `w2f` already had
once (§ The W2 mid-wave review, `w2f` splits): the content half needs no
engine file and no benchmark, and `w2f` keeps the schema, the `Character`, the
binding (#12) and debts #25, #27 and #36.

`w2a2` lands one field on `Weapon` and none on its protocol, because the engine
never asks a weapon its category: the build is checked against it when it
loads, and what `engine/attack.py` reads for #25 is `w2f`'s to settle. The
default suite runs without fetched data, so `w2f`'s tests take class,
background and feat fixtures, each bound to its imported entry by a `content`
test, as `w2f2`'s weapon fixtures are (§ The `w2f2` spec correction).

**Five choices are the exception to "every choice"**: spells, Battle Master
maneuvers, Metamagic, Eldritch Invocations and the Beast forms a Druid knows
for Wild Shape. A later row creates each catalogue and one row owns each key; a choice the loader
cannot check against anything is the silent acceptance § Failing loudly
forbids. Each key has one owner of `builds/schema.py`, so unless `w3j` pulls `w5a`
forward (below) no two parallel batches edit it: `w4d2` adds the maneuvers; `w5a` adds the spells it imports
and the `metamagic:` and `invocations:` keys, checked against the options
`w5d` and `w5e` register, so that until each batch lands any choice in its key
fails as unknown; and `w7b` adds the Beast forms, now depending on `w5c` as
well as `w7a`, so the bestiary lands after the Druid and until it does a
Druid's forms are inexpressible rather than unchecked.
The `spells:` key's owner is `w5a` whichever way `w3j` settles Eldritch
Knight and Arcane Trickster (`ROADMAP.md` W4): pulled forward, `w5a` brings
the key with it; stubbed behind `NEEDS_HOOK`, those two subclasses' spell
choices are inexpressible until `w5a`, as the Druid's forms are until `w7b`. Pulled forward, `w5a` may edit
`builds/schema.py` while `w4d2` does: the one-editor guarantee is given up
for that window, and the two touch disjoint keys.

`w5c` ships Wild Shape without forms, which wait on the Beasts `w7b`
imports; the gap is missing content, not a missing hook, so the feature
declares it `APPROXIMATED` rather than `NEEDS_HOOK` and implements the
approximation (the use is spent, the Druid keeps its own statistics), it is debt #70,
and `w7b` owns finishing Wild Shape against them. A class, species or feat feature's own option — Divine Order, Primal
Order, Rage of the Wilds, Draconic Ancestry, Resilient's ability and the
like — is neither in `w2a2`'s import nor among
the five: every W4 or W5 row that implements such a feature registers its options
(`w4b`, `w4b2`, `w4c`, `w4h`, `w5b`, `w5c` and `w5d` among them), as
`w5d` and `w5e` do, and until then a choice in it fails as unknown. The `w7b` → `w5c` edge is the second dashed exception in `ROADMAP.md`'s wave graph,
`W5 -.->|"w7b only"| W7`, beside `w8l`'s; the human told the loop to decide
(2026-11-08), and keeping the edge was the choice that leaves the dependency
true rather than moving or deferring the key.

Not a gap: `pydantic` is not yet a dependency. DESIGN.md § Libraries before
reimplementing names it for exactly this schema, and the row says so; `w2f`
adds it with its `uv lock`, and its Produces cell now names `pyproject.toml`
and `uv.lock`.

Sources: `ROADMAP.md` `w2a`, `w2a2`, `w2f`; § The W0 debt register #25, #27,
#36; DESIGN.md § Failing loudly, § Module layout.

## w2a2 — class, background and feat facts, and a weapon's category

The row and its spec correction (§ The `w2f` spec correction) settled what to
import; this records the shapes the import took.

### A category is `Weapon.martial`, not an enum

Simple and Martial are the only two, and the Produces cell names no
`rules/` edit, so the field is a `bool` defaulting to Simple. Nothing in the
engine reads it: a build is checked against it when it loads (`w2f`). The
seven weapon fixtures gained it and the `content` test that binds them still
asserts equality, so a fixture with the wrong category fails there.

### Weapon training is a union of `WeaponTraining` entries

Each entry is a category, optionally narrowed to weapons with *any* of a set
of properties. The Rogue's and the Monk's narrowed entries are read from the
`{@filter …}` tag's query (`type=martial weapon|property=finesse;light`), not
from its display text, because the query is what 5etools itself filters the
Items page on. The surrounding sentence is matched whole and the query must
hold exactly `type` and `property`, with a `type` agreeing with the sentence;
anything else raises. A sentence 5etools rewords therefore fails the import
instead of reading as no proficiency, which is the failure the row named.
`startingProficiencies.weaponProficiencies` holds the same fact in structured
form; it was not read, because two sources for one fact is the disagreement
§ w2a checks at the ACL rather than resolves, and the row asked for the
string.

### Levels are read off `classFeatures` by name

`Ability Score Improvement`, `<Class> Subclass`, `Fighting Style` and
`Weapon Mastery`. A class with no subclass feature, or a Fighting Style or
Weapon Mastery listed twice, raises. Epic Boon (level 19) is not read: no row
asks for it before level 12, and `w2f` covers 1–12.

### Skills are lowercase names checked against `SKILLS`

There is no skill enum and the row names no `rules/` edit, so the 18 XPHB
skills are a closed `frozenset` in `content/classes.py` and every class and
background skill is checked against it. The Bard's "any three" is
`SkillChoice(3, None)`. Moving the names into `rules/` is for whichever row
first needs a skill outside `content/` (#36's skill half, in `w2f`).

### Feat prerequisites: all the data prints, not only level and ability

The row asked for level and ability prerequisites. The data also prints
"Spellcasting or Pact Magic Feature" (War Caster, Spell Sniper, Ritual
Caster), armour training (Heavy Armor Master, Medium Armor Master and the
like), and the Paladin- and Ranger-only Fighting Styles. Dropping those would
let `w2f` accept a Wizard taking Heavy Armor Master, which is the silent
acceptance DESIGN.md § Failing loudly forbids, so each is a field:
`Prerequisite.spellcasting`, `Prerequisite.armour_training` and
`Feat.class_name`. A prerequisite is a tuple of alternatives, any one of which
suffices; 5etools' `ability` list of alternatives is expanded into one
`Prerequisite` each. A Fighting Style feat's "Fighting Style Feature"
prerequisite is its category, and a prose-only prerequisite (`otherSummary`)
is accepted only on a Fighting Style feat, whose class restriction comes from
its category code. Any other prerequisite key raises.

`Feat.repeatable` is imported because a build that takes Ability Score
Improvement twice must be told it may; `Feat.options` holds the versions
printed under one name (Magic Initiate's Cleric, Druid, Wizard), which a
background names. Neither implements anything.

### A background's feat is checked against `feats()`

The Acolyte's `magic initiate; cleric|xphb` becomes `feat="Magic Initiate"`,
`feat_option="Cleric"`, and both are checked: the feat must be an XPHB Origin
feat and the option one of its printed versions. The two increase patterns are
checked against `INCREASES` (XPHB "Background Ability Scores") and a
background printing others raises, the way § w2a checks spell slots.

### The fixtures

`tests/origin_fixtures.py` holds the Fighter, the Rogue, the Soldier and three
feats — one Origin, one Fighting Style, one General with an ability
prerequisite — beside `tests/weapon_fixtures.py`, each bound to its imported
entry by a `content` test, as § w2f2's are. `w2f` adds the ones it needs the
same way.

### Fetch

`backgrounds.json` and `feats.json` join `FILES`. A dataset fetched before
this task lacks them, and `Dataset.read()` already raises naming the missing
file, so the remedy is a refetch.

## w2f — build schema and `Character`

The row and its spec correction (§ The `w2f` spec correction) settled what a
build may say; this records how it is checked and what the engine reads.

### Three layers, each with one job

`builds/schema.py` is shape only: pydantic models, strict and closed, so a
misspelt key or a string where a number goes fails before any name is read.
`builds/loader.py` resolves every name against a `Catalogue` of the imported
tables, with `difflib` suggestions, and compiles the `apl:`. The rules a
choice is checked against — prerequisites, increase patterns, the score cap,
hands, training — live in `CharacterBuilder`, which takes only records and
never a name. So the rules can be tested with fixtures and no YAML, and a
name never reaches the domain unresolved. The loader builds the character
once at load so that a choice the level owes and the file omits fails there
rather than at the first fight.

`Character` is a `Creature` that keeps its class, subclass, species,
background and feats, and always makes death saving throws. `content/`'s
records cross into `creatures/character.py` as records, which is what
`content/`'s boundary allows (§ w2a).

The subclass names are imported onto `CharacterClass.subclasses`: "unknown
feature id" covers subclasses, and no table held their names. It is a
`content/` edit the Produces cell does not name, made for the same reason as
the spec correction's: a list written into `builds/` would be the second copy.
The row's Produces cell names it since the second review.

Skill names go through the same lookup as every other name, against
`content`'s `SKILLS`, so a misspelt skill is suggested too.

### What a build says, and what it may not yet

Every choice of a single-classed level 1–12 character outside the five
catalogues is a key: base scores (3–18, what any creation method produces),
the background's increases checked against its three abilities and two
patterns, the class's skills, the subclass, the Fighting Style feat, Weapon
Mastery's weapons, one feat per Ability Score Improvement level, and the
equipment. Every one the level owes is required: an absent choice is not a
default somebody picked.

The Ability Score Improvement feat's increases are this row's; any other
feat's own choice is refused as unknown until the row implementing it
registers it (§ The `w2f` spec correction). That includes a General feat's
+1, which `feats.json` prints under `ability` and nothing imports — debt #71,
owned by `w4b` and `w4b2`. Weapon Mastery's weapons are checked for a
mastery and for training; their count is not, because the Rogue's, Paladin's
and Ranger's is prose (#72, `w4a`). A Spellcasting prerequisite is refused for
everyone, since nothing imported says who casts (#73, `w5a`).

An Origin feat may be taken at an Ability Score Improvement level: the
feature reads "another feat of your choice for which you qualify" and an
Origin feat has no prerequisite. A Fighting Style feat may be taken there by
a class with the Fighting Style feature, which is its prerequisite (§ w2a2).

Hit points are the fixed value per level after the first's maximum (XPHB
"Hit Points"), never rolled: a build is a fixed character, and a rolled one
would make two runs of one build two characters (`docs/questions.md` #26).

### Weapons are priced, armour is refused (#25)

XPHB lets anyone attack with a weapon they are not proficient with, without
the bonus; armour they are not trained with imposes Disadvantage on Strength
and Dexterity tests and stops spellcasting, which no effect here can yet
impose. So an untrained weapon is held and priced, and untrained armour or a
Shield is refused (`docs/questions.md` #25).

`StatBlock.trained_weapons` names the weapons the creature is proficient with
— every weapon in the catalogue its class trains — or is `None` for every
weapon, which is what a monster's printed bonus and the dummy mean.
`engine/attack.py` adds the bonus when the wielded weapon's name is in it.
Names rather than `Weapon`s because a name's hash is cached and a frozen
dataclass's is recomputed field by field on every attack.

### A feat's training counts, a feat's choice does not

Lightly, Moderately and Heavily Armored grant armour training outright, and
Martial Weapon Training proficiency with Martial weapons. That is a fixed
benefit, not a feat's own option, so it is imported onto `Feat` from
`feats.json`'s `armorProficiencies` and `weaponProficiencies`, and the builder
reads its training as the class's together with every feat taken so far. A
feat's prerequisite sees the feats taken before it, which is how Moderately
Armored at 4 opens Heavily Armored at 8. Armour, Shield and mastery training
are checked in `build()`, against every feat, so that the order of the
Builder's calls cannot change the answer. A grant the player chooses
(Resilient's save, Skilled's skills) is skipped by the import, since it is
the feat's own option; Tavern Brawler's improvised weapons are skipped
because no imported weapon is one. Found by the third review.

### Saves and skills (#36)

`StatBlock.saving_throws` and `StatBlock.skills` are the proficient ones, and
the one function each engine read goes through adds the bonus: `save_bonus()`
for every save, and `stabilize()` for the Medicine check. A skill is a
lowercase name, checked against `content`'s `SKILLS` by the builder; the
engine compares strings and needs no enum, so `rules/` gained none.

### Equipment (#27)

The speed is settled at construction: the species' speed, 10 feet less in
heavy armour whose Strength the character lacks. `StatBlock.speed_ft` is that
number, as AC is the armour's; nothing changes armour mid-fight. Which
training an `Armour` needs is read off the shape its named constructor gave it
(no abilities is heavy, an uncapped Dexterity light, a capped one medium),
since `Armour` carries no category and `content/` builds each through one of
the three constructors.

A Versatile weapon held in two hands is wielded as a copy whose `damage` is
its `versatile_damage`; the engine never learns how it is held. A Two-Handed
weapon is always held in two, and either refuses a Shield. A build wields one
weapon, because `Creature` holds one: an off-hand weapon, a second to switch
to, and what a build *carries* — the count #68 and #69 wait on — are not keys
yet (#74), and the next `⏸` review places the three rows together.

### Arming (#12)

`arm_character()` binds the build's policy to the character in a world, makes
it the dispatcher's gate and attaches `OpportunityAttacks`, as `arm_dummy()`
does for a dummy (§ w2c2, § w2e). It is a separate call from loading because
the namespace is built over the world the character fights in. A build with
no `apl:` takes `DEFAULT_APL`, `[{action: best_scored}]`.

A party file lists its members' build files and compiles `retreat_when` at
load against the default namespace; nothing evaluates it before `w2g`.

### What it cost the benchmark

The witness first: over the fixed 200-encounter profiled run at seed 0 the
fights are the same before and after on both configurations (an identical
next draw from the generator afterwards), and the only call added is the
`Creature.stats` property read once per attack: +6,000 calls on
`--no-provoking` (1,934,330 to 1,938,448 overall) and +7,600 on the default
(3,406,045 to 3,412,273); the remaining difference is the generated
`reopen()`s, which cProfile files under one `<string>` name. The rate: six
pairs on `--no-provoking`, alternating arm order, the base in a sibling
worktree, ratios −5.7% to +9.1% with a median of −0.4% on a container whose
baseline ran 16.8k–18.1k. Not distinguishable from zero, and the witness says
why: one property read per attack.

### What this task deliberately did not do

- Multiclassing is out (DESIGN.md § Settled decisions), so `class:` is one
  name and `level:` one number.
- Species traits with a choice (Draconic Ancestry, a Human's Versatile feat)
  are `w4h`'s to register; until then a build cannot name one.
- Ammunition and a thrower's stack (#68, #69) wait on a key for what a build
  carries, which the next `⏸` review places.

## The W2 late-wave review (w2e, w2f2, w2a2, w2f)

`w2e`, the `w2f2` spec correction and `w2f2`, the `w2f` spec correction,
`w2a2` and `w2f` landed since § The W2 mid-wave review. This gate owned four
debt rows: #67, which it found has carried the spike below the owner's floor,
and #68, #69 and #74, which `w2f` left for it to place together.

### The spike is below 22k again (#67)

The milestone branch at `c0f8fad` against `3804f05`, the branch before
`w2e`, on `--no-provoking`: six pairs, sibling worktrees, the order reversed
every other pair, the spike's own `main()` each time.

| Pair | `3804f05` | `c0f8fad` | Ratio |
|---|---|---|---|
| 1 | 18,432 | 15,332 | 0.832 |
| 2 | 17,197 | 15,943 | 0.927 |
| 3 | 17,529 | 15,538 | 0.886 |
| 4 | 17,430 | 15,943 | 0.915 |
| 5 | 17,504 | 15,981 | 0.913 |
| 6 | 17,975 | 16,399 | 0.912 |

The median is **0.912**, against `w2e`'s own 0.919: `w2f2` and `w2f` added
the little their records measured, and #67 is nearly all of it. The absolute
numbers are a slow container's; only the ratio travels. Carried onto the
~23.5k § The W2 mid-wave review set the floor from, it is **~21.4k**
(0.832–0.927: 19.6k–21.8k), under the 22k the owner accepted as the floor
(`docs/questions.md` #10). `w2e` merged with its own miss at the owner's
instruction (§ w2e, The hold), which accepted that row's done-when going
unmet, not the floor.

The shortfall is attributed — § w2e, What it cost the benchmark, names the
`Move` footprint search and the namespace's live reads — so this gate does not
revise the budget, which is the owner's in any case. It places #67 in a new
🔒 row, **`w2i2`**, ahead of `w2j`: `w2j` widens the route search that is
half of #67, so it should be priced against a branch that has already taken
the levers. The done-when is a ratio against `3804f05` of 0.94, which is 22k
carried the same way, and if the levers cannot reach it the row asks the
owner rather than landing short a second time unasked.

### What a build carries (#68, #69, #74)

All three wait on one fact, what a build carries beside the weapon it
wields, and all three must exist before W4: `w4b`'s Dual Wielder,
Two-Weapon Fighting and Crossbow Expert read them, content may not touch
`engine/` or `creatures/`, and W3's paper pass reads the action vocabulary
the Light property's Bonus Action attack adds to. So **`w2k`** is a new 🔒
row after `w2j` (both edit `actions/`) and before `w2g`, which then counts
actions over the full W2 vocabulary. 🔒 because `engine/attack.py` is on the
hot path. Recovering ammunition after a fight is `w6a`'s, which owns what
happens between fights.

### Produces cells

- **`w2j`** named `engine/turn.py` for the route search "wherever `w2e`
  leaves it". It is in `core/geometry.py`'s `route()`, which `Move` calls, and
  nothing charges Difficult Terrain anywhere: #60's passing through as
  Difficult Terrain changes `route()`. The cell now says so.
- **`w2g`**'s done-when retires #59, #65 and #66, filed against
  `engine/encounter.py` and the dummy's turn; its cell named only `sim/`,
  `reporting/` and `api.py`. It now names them.

`w2h`'s cell is right. No seam W8 needs is uncut: `best_scored` is reserved
and is `DEFAULT_APL`, and `w2g` still carries the seed list, the override and
the per-seed vector. Nothing that landed contradicts `DESIGN.md`.

### Retro

Six PRs merged into the milestone branch since the last gate: #71 (`w2e`,
16 commits, held at the round cap and merged on the owner's instruction), #72
(the `w2f2` spec correction, 9), #73 (`w2f2`, 5), #74 (the `w2f` spec
correction, 19, held about four days), #82 (`w2a2`, 3) and #83 (`w2f`, 5).
The two task rows after the spec corrections were cheap; the cost was in the
spec PRs and in `w2e`.

- **A check for the hold on #74.** Its fourth-round fix added a `w5c` →
  `w7b` dependency the wave graph and its prose did not allow, and the final
  verdict held the row on it. Whether a Depends cell's edge is drawn is
  mechanical, so `tests/contract/test_roadmap.py` checks that every
  dependency names a task and every cross-wave edge is reachable in the
  graph or drawn as a named dashed exception. A mutation (the `w7b` dashed
  edge removed) fails it.
- **Counts that drift.** The same test checks that the task count
  `ROADMAP.md`, `DESIGN.md` and `CLAUDE.md` state is the tables', and that the
  nominal-day total both state is the sum of the wave graph's nodes: this
  gate's two rows moved both, and the first review found the copies behind.
- **Navigation.** CLAUDE.md's table points planning and pricing at this
  section, since it holds the latest re-measure against the floor.
- **`w2e`'s hold** came from its performance done-when and four rounds of
  real findings in a 🔒 row, not from the environment; nothing to change.

## w2i2 — the W2 levers

Debt #67: the cost `w2e`'s compiled APL and real `Move` added to the spike,
which § The W2 late-wave review measured at 0.912 of `3804f05` on
`--no-provoking`, below the 0.94 that carries onto the owner's 22k floor.
**The levers take it to about 0.93: short of 0.94 by about a point**, so
this records what each lever bought and where the rest is, and
`docs/questions.md` #27 asks the owner whether the floor comes down.

### The levers

Every one keeps the fights: same rolls in the same order, same answers. The
witness is the fixed 200-encounter profiled run at seed 0; each lever's row is
the function-level call counts it moved, milestone branch at `163c095` → this
task, `--no-provoking` unless it says otherwise.

| Lever | Where | What the witness shows |
|---|---|---|
| The owner's own attack is answered in `allows()` without `_face()` or the `self.creature` read; the `if:` it asks is reached through the APL's own `_owner` | `apl/apl.py` | `_face` 6,891 → 1,015; `SelfProxy.creature` 6,891 → 0, and as many `_live` and `isinstance` |
| A side is filtered once per read: the seated tuple is kept as it was, and death and 0 hit points are asked in the same pass, not in two tuples | `apl/namespace.py` | the namespace's generators 28,205 → 13,805 |
| An attack's offer clears the mover's fields only when one was set, and the stamp is a bound `count().__next__` | `apl/namespace.py` | builtin `next` 15,282 → 400 |
| `self.hp_pct` reads the creature once; `first()` and `target()` skip the `namespace` property, and `target()` the candidate tuple | `apl/namespace.py`, `apl/apl.py` | `hp_pct` 9,200 → 4,600; `Apl.namespace` 6,200 → 4,000 |
| `_stands` returns `(steps, y, x)` tuples sorted as tuples, with a set of taken squares for a one-square mover, so no `Cell`, `footprint()` or `distance_ft()` is spent on an anchor the plan never routes to; `steps` is `distance_ft()` between anchors in squares, which the contract test now asserts | `actions/move.py` | provoking, where every enemy closes by `Move`: its generators 65,994 → 11,994, `footprint` 35,994 → 8,994, `distance_ft` 71,791 → 45,791 and the sort's lambdas 23,000 → 0, against 46,000 `abs` |
| A step's cost is asked once per legality question, not once in `_permits()` and again in `_walkable()` | `actions/move.py` | provoking: `_step_ft` 21,994 → 9,997 |
| The fixture's own stepping ranks the free squares by integers and builds one `Cell`, the winner | `tools/spike.py` | its key lambdas 2,600 → 0 and `Cell` hashes 12,400 → 5,800, against 8,400 `abs` |
| `_execute()` no longer asks a walk `apl.walk()` returned whether it is legal: `walk()` returns only legal ones, and `execute()` asks again | `tools/spike.py` | `is_legal` 600 → 400 |

What each bought is stated in calls because no single lever is worth more
than about a point of rate, under this container's noise (below); the rate
is priced on all of them together.

In all, 1,936,747 → 1,831,440 calls on `--no-provoking` (`3804f05`:
1,761,675) and 3,375,250 → 2,974,874 on provoking (`3804f05`: 3,119,046).
Every encounter's closing hit points, the resolutions and the next draw are
identical on all three trees in both configurations (the last encounter
55; 207, 1,000, 1,000 with next draw 108454, and 49; 180, 1,000, 1,000 with
401888).

A fourth `Move` lever was tried and taken back out: building the stand
candidates as `(x, y)` pairs and a `Cell` only for the survivors bought
nothing measurable, since a `Cell` is built to ask `blocked` anyway.

### The rate

The row's protocol: the spike's own `main()`, sibling worktrees, a fresh
interpreter per arm, the order reversed every other pair.

| Configuration | Pairs | Ratios | Median |
|---|---|---|---|
| `--no-provoking` | 8 | 0.921, 0.958, 0.997, 0.952, 1.008, 0.840, 0.921, 0.888 | **0.937** |
| provoking | 6 | 0.824, 0.940, 1.019, 0.968, 0.962, 0.931 | **0.951** |

The container was noisy enough that the same tree against itself spread
±6%, so the levers were also priced on two long-lived workers, one per tree,
asked in alternation for 300 encounters at a time (150 on provoking): 160
rounds put the milestone branch at **0.891** of `3804f05` and this task at
**0.922** and **0.927** on `--no-provoking`; on provoking 100 rounds put the
branch at 0.944 and this task at **1.030**, faster than `3804f05`, because
every enemy there closes by `Move`. Carried onto the ~23.5k of § The W2
mid-wave review, `--no-provoking` is **~21.7k–22.0k**: at the floor on the
protocol's median, under it on the longer measurement.

### Where the rest is

The same alternating workers with a timer around each part of the turn, 100
rounds, microseconds per encounter (`3804f05` → this task, about 1,980 →
2,060):

| Part | Diff | What it is |
|---|---|---|
| The hero's turn outside its attacks | +43 | `Move`'s one plan an encounter (about 17 µs above the stand-in's arithmetic, half of it the stand search, the rest `_occupied()` and `route()`), and `first()`, `walk()` and `target()` reading live state each time (about 15 µs over the stand-in's) |
| The enemies' attacks | +21 | The same calls as `3804f05` apart from the trigger stamp; see below |
| The hero's attacks | +11 | 34 gate questions an encounter at ~0.09 µs over the stand-in's, and the same as below |
| The enemies' turns outside their attacks | +3 | The fixture's free-square stepping |

The attack rows are not this row's files. Timed alone, one enemy attack
costs 17.1 µs on `3804f05` and 18.7–20.7 µs here with the same function calls
to within the trigger stamp, so the difference is reads inside
`resolve_attack()` — the ranged and Thrown branch, the weapon-training read and
the flat-damage question `w2f2` and `w2f` added, each priced by its own task
as indistinguishable from zero. Together they are about a point and a half,
which is the shortfall. Taking them back is a change to `engine/attack.py`,
the frozen hot path, and not a lever this row may pull.

What is left in the APL is the price of reading live state: the stand-in held
the hero's targets as fixed tuples, and the compiled namespace may not
(`DESIGN.md` § Condition language). Caching a side's living members across
reads would need a signal for a death that the namespace does not have.

## The `w2j` spec correction — the files the row needs, the glossary, and a split

`w2j` as the W2 mid-wave review wrote it held four debts (#57, #60, #61, #62)
in seven named places. Read against the code its done-when has to change, it
named too few, misquoted one rule, and carried the walk — a hot-path change —
inside a 👥 row of new Commands.

### What the Produces cell left out

- **`engine/turn.py`'s `offers()` and `apl/apl.py`.** "Standing up from Prone
  is offered" and the Unarmed Strike Commands are offered by `offers()`, and an
  APL can name an action only if its id is in `COMMAND_IDS` (§ w2e); `_target_of`
  is what binds `target` to an offer. Neither file was in the cell. `w2k`'s row
  names `apl/`'s closed vocabulary for its one new id; `w2j` adds seven.
- **`creatures/creature.py`** for #61, which the register row itself names: the
  Armor Class is derived and cached at construction and on a Shield change
  (§ w1a), so a bonus that lapses while Unconscious has to reach that cache. The
  cell named `hooks/contexts.py`'s `Combatant` instead, which reads AC and
  derives nothing.
- **`engine/triggers.py`'s `walk_provoking()`**, which charges one `step_ft` for
  every square. Difficult Terrain charges some squares and not others, and the
  drag moves a second creature with the mover; neither fits without changing it.
- **`creatures/stats.py`**: the Damage option adds the Proficiency Bonus,
  and `resolve_attack()` adds it only for a weapon `trained_weapons` names.
  `StatBlock` names the Unarmed Strike in every training set instead, so
  `engine/attack.py`, a hot-path file, is not edited.
- **`actions/move.py`** was named for `Move`, but not for the grapple's range,
  checked after a walk; `w2j2` changes the same file afterwards, in sequence.

### What the row misstated

The row had a mover pass through "an ally's, an Incapacitated creature's, a
Tiny creature's or a two-sizes-different creature's space as Difficult
Terrain". XPHB "Difficult Terrain" lists "A creature that isn't Tiny or your
ally": passing an ally or a Tiny creature costs nothing extra. A misstated rule
is the implementer's to correct in its own diff (`docs/workflow.md` § When the
spec is wrong), and it is corrected here only because the row is being
rewritten anyway. #60's register text said the same and is corrected with it.

### What the row did not say

Each is the conservative reading, so the implementer does not choose:

- **The options are Commands, one id each**: `unarmed_strike`, `grapple`,
  `shove_prone`, `shove_push`. A `with:` parameter compiles (§ w2e) but nothing
  hands one to a Command, and the choice between pushing and knocking Prone is
  the policy's, which is what an id is for. Each costs the Action, as `Attack`
  does: Extra Attack is not modelled, and the Attack action's one attack is
  where the rules put an Unarmed Strike.
- **Ending a grapple** is XPHB "Grappling" -> Ending a Grapple, which the row
  called "the escape": `escape_grapple`, the Grappled creature's Action, and the
  two endings nobody chooses — the grappler Incapacitated, the two more than
  5 feet apart, asked after every walk and push, so before `w2j2`'s drag a
  grappler that walks away lets go rather than holding at range. The
  grappler's release ("no action required") is a free
  `release_grapple`, without which a grappler could never walk undragging once
  `w2j2` lands.
- **A free hand** (XPHB "Grappling", One Grapple per Hand) is counted from what
  `Creature` holds today. `w2k` widens what it holds, not the count.
- **The push square** is 5 feet directly away from the shover and must be
  empty; with none, the push is not offered rather than turned into a Prone.
- **The target's choice of save** and **whether a default policy stands up**
  are D&D questions, taken and recorded as `docs/questions.md` #28 and #29.
- **An opportunity attack's fallback** is the Damage option. A Grapple as an
  opportunity attack is legal by the text and a known tactic, but an offer is
  answered under one gate id (§ w2c2) and choosing among three options there is
  a policy surface no row has designed; it is declared, not offered, and register
  row #76 holds it.

### The split

`w2f` was split for carrying a hot-path widening beside work that needed none
(§ The W2 mid-wave review), and `w1j`, `w2c` and `w2a` each reached the round
cap at this size. The seam is the walk: #60 and Grappled's Movable clause both
change `route()`, `Move` and `walk_provoking()`, which `w2c2` measured at a
third of `resolve_attack()`'s time, and both need a cost per square. They go to
**`w2j2`**, 🔒, after `w2j` (the drag needs the grapple). `w2j` keeps the
Commands, the conditions and the Shield, stays 👥, and is still priced, since
`offers()` builds its candidates before every Command a turn takes. `w2g`
depends on `w2j2`: its M1 golden runs the walk, and a route search changed
after the golden would move it. The nominal days are unchanged; the work is
the same, in two rows.

Sources: `ROADMAP.md` `w2j`, `w2j2`, `w2k`, `w2g`, § The W0 debt register #20,
#57, #60–#62; § w1a, § w2c2, § w2e, § The W2 mid-wave review; XPHB "Unarmed
Strike", "Grappling", "Difficult Terrain", "Opportunity Attacks", Rules Glossary
"Grappled", "Prone"; `docs/questions.md` #15, #28, #29.

## w2j — the Unarmed Strike's options, ending a grapple, standing up, and the Shield

Debts #61 and #62 retire, and #57 narrows to the drag `w2j2` owns. The row is
the contract; what follows is why the code took the shape it did.

### The Damage option is an `Attack` with a fixed weapon

`UNARMED_STRIKE` is a `Weapon` whose damage is the flat 1 (§ w2f2), so a
Critical Hit has nothing to double, and which is neither Finesse nor Ranged,
so `attack_ability()` already picks Strength. `UnarmedStrike` subclasses
`Attack` rather than standing beside it: `_pick()` hands an `Attack` the
policy's `trigger` root and `_target_of()` reads its `target`, and both then
hold for the strike with no new branch. Every creature's proficiency is
written into `StatBlock.trained_weapons` at construction, `None` still meaning
every weapon, so `resolve_attack()`'s training read adds the bonus and
`engine/attack.py` is not edited (§ The `w2j` spec correction).

An opportunity attack picks its weapon when the reaction is built: the melee
weapon in hand, else the Unarmed Strike. Building it then is what makes a
dropped weapon, or a bow, fall back without a second legality branch. It is the Damage option only: a
Grapple or Shove made as an opportunity attack is declared in
`OpportunityAttack`'s docstring and not offered, and debt #76 owns it
(§ The `w2j` spec correction).

### Grapple and Shove are one save under one base

The DC is `save_dc(actor, Ability.STRENGTH)` (`unarmed_dc()` since § w4l), which is 8 plus the Proficiency
Bonus plus the Strength modifier, the text's number exactly. The save is the
one with the better `save_bonus()`, `max()` keeping the first of equals, so
Strength wins a tie (`docs/questions.md` #28).

The push is one square along the compass direction, of the eight, nearest
the line from the shover's centre to the target's: a Large target mostly
beside a Medium shover goes straight back, not diagonally because the centres
differ a little on the other axis. Centres are compared doubled, so a
footprint two squares wide stays on integers. A square anyone stands in refuses the
offer rather than turning it into a Prone (§ The `w2j` spec correction).

The Prone option is the class `ShoveDown`, id `shove_prone`: `engine/turn.py`
imports it, and `test_no_condition_is_named_anywhere_in_the_engine` reads
`engine/` for a condition's name (§ w2c).

### A grapple is two effects

`Grappled` on the target and `Grappling` on the grappler. The grappler's half
is needed three ways: it fills the hand (XPHB "Grappling", One Grapple per
Hand), it keeps the escape DC from the moment of the grapple (the text makes
it equal to the save DC, not to whatever the grappler's Strength is later),
and it hears the grappler gain a condition. `on_condition_gained` is SELF, so
only a source attached to the grappler hears it become Incapacitated.

`Grappled` stacks `UNIQUE_PER_SOURCE`: under `REFRESH` a second grappler's
application would be absorbed by the first's, keeping the first `caster`, and
the first grappler letting go would free a creature the second still holds.
The store announces the condition once and its loss once, whichever comes
first or last (§ w2b).

`Creature.hands_held` counts what a creature holds — a weapon, a Shield — and
`grips()` adds the grapples. The two are kept apart so `creatures/` imports
nothing from `actions/` or `conditions/`. `grips()` counts only a grapple
whose target still holds the matching `Grappled`, so a `Grappled` ended by
anything else frees the hand without a hook to say so.

The endings nobody chooses are asked in `loosen_grapples()`: after every walk
(`Walk._perform()`, which `Move` and `Retreat` share), after every push, and
at the start of every turn before the economy reads Speed. The last is for
death. A monster reduced to 0 hit points dies with no condition gained, so no
hook hears a grappler die; asked at the held creature's own turn, it moves
that turn. Between the death and that turn it is still Grappled, which
matters only to an opportunity attack it makes against someone else: one roll
at Disadvantage that should not have it. Grappled declares it `APPROXIMATED`, and debt #78
holds it for `w2j2`.

### The escape's ability check

The stabilise's Medicine check was the only ability check, written inline in
`engine/dying.py`. The escape is the second, so the sequence moved to
`engine/d20.py`'s `ability_check()`, beside what D20 Tests already share
(§ w1j), and both call it: one copy, so a fix to the participants it settles
among reaches both. Its `among` is the event's other party — the creature
being stabilised, the grappler being escaped — so a handler's queued effect
lands on it (§ w1c).

### Standing up, and the default policy

`StandUp` is paid in feet like a walk, so it is legal while Incapacitated as
a walk is; Unconscious sets Speed to 0, and a Stunned creature can still
stand. It ends only an effect whose type is exactly `Prone`, never
`Unconscious`, which subclasses it.

An APL with no `move:` clause anywhere takes `stand_up` before any entry,
whenever it is offered (`docs/questions.md` #29). It is offered only while
Prone and while half the Speed is left, which on the creature's own turn is
at its start. An APL that says how to move is taken at its word.

### The Shield of an Unconscious creature (#61)

The Armor Class is cached (§ w1a), so the lapse has to reach the cache.
`Creature.attach()` and `detach()` see every effect come and go, since the
store attaches through its holder (§ w1c); they count the `Unconscious`
effects held and re-derive the AC when that count changes. The condition's own
handlers could not do it: `on_condition_lost` fires after the effect has been
detached, and a handler would need a `Creature` where `self.owner` is a
`Combatant`.

### The price

The spike calls neither `offers()` nor any new Command: its hero is offered
from a fixed table (§ w2e), and its enemies close by `Move` or by stepping. What
this row adds to it is the grapple check after every walk, the opportunity
attack's weapon choice, and the `Unconscious` count in `attach()` and
`detach()`. The witness is the fixed 200-encounter profiled run at seed 0,
milestone branch at `2a2003f` → this task, counting `dndsim` and builtin calls
only (the generated `reopen`, `__eq__` and APL lambdas share pstats keys across
classes, and read as differences they are not): 1,996,791 → 1,998,782 on
`--no-provoking` and 3,229,345 → 3,247,976 on provoking, the difference being
`loosen_grapples()` (220 and 3,300 calls) and the effect iterations it makes.

The rate, by the spike's own `main()` in sibling worktrees, a fresh
interpreter per arm, the order reversed every other pair:

| Configuration | Pairs | Ratios | Median |
|---|---|---|---|
| `--no-provoking` | 8 | 0.959, 0.856, 1.012, 0.955, 1.000, 0.957, 1.048, 0.973 | **0.966** |
| provoking | 6 | 0.946, 0.994, 1.036, 1.040, 1.022, 1.029 | **1.026** |

Both are inside the ±6% the same tree spreads against itself here
(§ w2i2), and the call counts move by a tenth of a percent and seven tenths:
nothing measurable is added to the spike.

`offers()` is where the row's cost is, and the spike does not see it. Timed
alone for a creature with three enemies in reach, it is about 20 µs on the
milestone branch and about 45 µs here, against about 22 µs for one
`resolve_attack()`; with no enemy in reach the difference is the escape, the
release and the stand-up, which ask only the actor's own effects. The first cut
was about 75 µs: twelve more candidates, each asking `is_legal()` from the top.
`unarmed_options()` asks the actor's half once and an enemy's reach and size
once, and builds only what passes, so it returns exactly what filtering every
option by `is_legal()` keeps — `test_unarmed_options_are_exactly_the_legal_ones`
holds the two equal. The rest is the price of nine to twelve more offers, and
it lands on `w2g`'s runner, which asks `offers()` before every Command.

## w2j2 — passing through, Difficult Terrain, and the drag

Debts #57, #60 and #78 retire. The row is the contract; what follows is why the
code took the shape it did.

### Three sets, not one

`_occupied()` gave `route()` one set, every other creature's space, and the
walk could neither enter nor end in it. XPHB "Moving Around Other Creatures"
separates the two: some spaces may be passed and none ended in. `_Terrain` in
`actions/move.py` builds three from one pass over the roster: `blocked`, the
spaces of creatures that may not be passed; `difficult`, the passable spaces of
creatures that are neither Tiny nor allies (XPHB "Difficult Terrain"); and
`crowded`, everyone's, which a destination and every square of a dragged
creature must stay out of. An ally is a creature on the walker's `World` side.
A walker not seated anywhere has no allies.

A route may end inside a passable space only by running out of movement there.
`_walkable()` drops those trailing squares rather than planning around them:
the destination the plan chose already stands clear, so only a truncated walk
can end inside, and the rule is to stop short, not to go elsewhere.

### `route()` weighs squares only when one costs extra

The greedy walk and the breadth-first search are unchanged and still answer
every request with no `difficult` square: with uniform costs the fewest squares
are the cheapest. A `difficult` square switches `route()` to `routes_within()`,
a cheapest-first search over `(cost, steps, discovery order)`, so of equal
costs the shorter route wins and ties fall to `_NEIGHBOURS`' fixed order, as
before. The greedy walk is still tried first and kept when it arrives in the
Chebyshev floor over no `difficult` square, since nothing can cost less.

`step_costs()` is the one price list: `route()`, `Move`'s choice among
destinations, the truncation and `walk_provoking()`'s charge all read it. A
step costs the walker's base, five feet, five more crawling, five more
dragging, and five more for a footprint entering a `difficult` square. Extra
costs add (the row); a Large walker pays once per step however many of its
squares are rough.

`Retreat` asked its own breadth-first search for every square in reach; it now
asks `routes_within()` with the turn's movement as the budget, so a retreat and
a closing walk price squares the same way. `Move` compares routes by cost, and
its early exit compares the Chebyshev floor times the base step against the
best cost, which is still a lower bound.

### The drag keeps the held creature where it is relative to the grappler

Every creature the walker grapples is moved by each step the walker takes, so
adjacency holds throughout and `loosen_grapples()` has nothing to end
(`docs/questions.md` #31). `route()` takes each as a `Towed` offset and keeps its
footprint out of `crowded` at every step, so the held creature never passes
through anyone, ally or not: it is moved, and "Moving Around Other Creatures"
is a rule for the mover's own choice.

`walk_provoking()` moves the towed creatures without an offer to anyone — the
watchers are the mover's — and takes them out of the mover's audience, since a
creature dragged along never sees its grappler leave its reach (found by the
review of `w2j2`'s PR: measured from the square it is about to leave, it did).
It asks `holding` before each step: once a
reaction has ended the grapple, the walk stops there, since its route was
planned and priced for the pair. Nothing re-plans mid-walk; the next walk does.

A grappler does not `Retreat` from what it holds: the distance cannot grow. To
walk away it releases first (`w2j`'s `release_grapple`), as the row says.

### A grappler that falls lets go at once (#78)

`dropped_to_zero()` calls `Effect.holder_fell()` on what the creature holds once
it is dead or Unconscious, either of which ends a grapple, and `Grappling` ends
its own there. It is not a handler of `on_reduced_to_zero`: an observer of the
drop may still `ctx.prevent()` it after the last of those has run (§ w3w). Death by damage taken at 0
hit points is already covered, the creature being Unconscious since the drop.

### The price

The witness is the fixed 200-encounter profiled run at seed 0, milestone branch
→ this task, counting `dndsim` and builtin calls (§ w2j): 1,889,129 → 1,900,133
on `--no-provoking` (+0.6%) and 3,107,692 → 3,293,159 on provoking (+6.0%), with
6,000 attack resolutions in every arm. The fights are the same fights; what
moved is `Move`'s planning: `_Terrain`'s one pass over the roster (a side, a
size and, for an enemy, `incapacitated`), the grapple lookup per plan, and the
per-step cost list. Building `_Terrain` only once the walker is known not to
have arrived, and pricing a route by its length when nothing is rough, took
the first cut from about 0.91 on provoking to what is below.

The rate, by the spike's own `main()` in sibling worktrees, 300 encounters and
3 repeats, a fresh interpreter per arm, the order reversed every other pair:

| Configuration | Pairs | Ratios | Median |
|---|---|---|---|
| `--no-provoking` | 8 | 0.987, 0.953, 0.960, 1.016, 1.020, 1.029, 0.951, 0.995 | **0.991** |
| provoking | 8 | 0.935, 0.892, 1.196, 0.939, 0.993, 0.924, 0.972, 0.977 | **0.956** |

The budget's configuration is inside the ±6% the tree spreads against itself
(§ w2i2). Provoking pays about 4%, inside that spread but on the same side in
most pairs, and it is the walk's: the cost lands on every `Move` that `w2g`'s
runner offers.

### Left at the round cap

The fourth review's one finding, PLAUSIBLE, is that the row's Produces cell
does not name `actions/unarmed.py`, where #78's handler lives; #78's own
register row named that file. It is debt #79, owned by the M1 / W2 milestone
review.

Sources: `ROADMAP.md` `w2j2`, § The W0 debt register #57, #60, #78, #79; § w0g2,
§ w1d, § w2c2, § w2e, § w2j, § The `w2j` spec correction; XPHB "Moving Around
Other Creatures", "Difficult Terrain", "Grappling", Rules Glossary "Grappled";
`docs/questions.md` #31.

## The `w2k` spec correction — the files the row needs, and the choices it left open

`w2k` as the W2 late-wave review wrote it held three debts (#68, #69, #74) in
seven named places. Read against the code its done-when has to change, it named
too few, and it left the policy no way to choose between the weapons it gives a
creature.

### What the Produces cell left out

- **`engine/turn.py`'s `offers()` and `apl/apl.py`'s `_target_of`**, the pair
  § The `w2j` spec correction found missing from `w2j`'s cell. `offers()` builds
  one `Attack` per enemy with what is held; a carried weapon and the Light
  property's Bonus Action attack are offered by nothing until it changes, and an
  offer binds `target` only through `_target_of`.
- **`builds/loader.py`**, which resolves every name a build writes against the
  catalogue (§ w2f). A carried weapon or a stack of arrows named in
  `builds/schema.py` is checked there or nowhere.
- **`content/weapons.py` and `creatures/stats.py`**. A weapon with Ammunition
  fires only "if you have ammunition to fire from it", of the type "specified
  with the weapon's range" (XPHB "Ammunition"). The data carries it as
  `ammoType`, the anti-corruption layer drops it, and `Weapon` has no field for
  it. #68's register row names `creatures/stats.py` already.
- **`creatures/economy.py` and `actions/pick_up.py`**, for the object
  interaction below, and because Unconscious drops "whatever it's holding":
  two held weapons both fall, and `Creature`'s one dropped-weapon slot and
  `PickUpWeapon` assume one.

### What the row did not say

Each is the conservative reading, so the implementer does not choose:

- **The policy chooses the weapon, not the engine.** With a second weapon an
  archer an enemy has closed on still has a legal bow attack, at Disadvantage;
  if `offers()` builds attacks only with what is held, and the APL picks by id
  and target, it never draws the sword the row exists for. So `offers()` builds
  an `attack` per enemy per weapon held or carried that reaches it, and an
  entry names one through `with: weapon:`, which § w2e compiles and nothing yet
  hands to a Command. A name the build does not carry is refused at load. An
  entry naming no weapon attacks with what is held, so every existing APL means
  what it meant. One `attack` id, not one per weapon: the vocabulary stays
  closed (§ w2e).
- **The object interaction is counted from this row.** § w2b left the
  once-a-turn limit uncounted because nothing else spent it; a weapon switch is
  the second thing that does, and uncounted it lets an archer swap weapons any
  number of times a turn. The Attack action's equip covers one weapon; stowing
  the other first spends the turn's interaction (`docs/questions.md` #33).
- **Loading limits nothing yet, by construction.** It caps the pieces fired per
  Action, Bonus Action or Reaction; with Extra Attack unmodelled (§ The W2
  late-wave review, the M1 golden's Fighter) every one of those makes a single
  attack, the Light attack included. The test pins that a creature wielding a
  Hand Crossbow, with bolts to spare, fires one bolt with the Attack action and
  is offered no second shot from it that turn, the Light attack needing a
  different Light weapon, so the row that lands Extra Attack meets a red test
  rather than a silent pass.
- **A thrown weapon is gone for the fight** (`docs/questions.md` #32). It lands
  somewhere near the target, which the rules leave unsaid; picking it back up
  would put a second dropped weapon on the board for a walk no policy plans,
  and recovering it is the adventuring day's, as ammunition's is: debt #80,
  owned by `w6a`.

Sources: `ROADMAP.md` `w2k`, § The W0 debt register #68, #69, #74; XPHB
"Ammunition", "Light", "Loading", "Thrown", "Attack", "Your Turn"; § w2b,
§ w2e, § w2f, § The W2 late-wave review, § The `w2j` spec correction.

## w2k — what a build carries

Debts #68, #69 and #74, against the conservative readings § The `w2k` spec
correction fixed. What follows is why the code is shaped as it is.

### Two hands and a stowage, not a list of items

`Creature` holds `weapon` (the main hand) and `off_hand`, and counts what is
carried beside by value: `stowed` maps a `Weapon` to how many, and ammunition
is a count per piece's name. An item has no identity of its own, because
nothing in the rules asks which of two Daggers was thrown — only how many are
left and which hand is empty. `weapon` keeps its name and meaning, the weapon an
attack that names none is made with, so every reader since `w0g2` (the
opportunity attack, `to_max_range`, the spike) reads what it read.

How many hands a weapon fills is `hands_for()`: two for Two-Handed, and two for
a Versatile weapon whose damage is its two-handed die, which is how
`CharacterBuilder.equip()` has represented that grip since § w2f. Before this
row a Versatile weapon held in two hands counted one, which left a Longsword
wielder a hand free to grapple or load with; it now counts two.

### Which weapon is the policy's

`offers()` builds an `attack` per enemy per distinct weapon held or carried,
and after an Attack action made with a Light weapon a `light_attack` per enemy
per Light weapon. An APL entry names one with `with: weapon: <name>`, a literal
name and not an expression, refused on any action but those two and refused at
`load_build()` when the build neither holds nor carries it. An `attack` entry
that names none matches only the offers made with what is held, the main hand
first, so every APL written before this row picks what it picked. One id, not
one per weapon, keeps the vocabulary closed (§ w2e).

### The Attack action's equip, and the object interaction

XPHB "Attack" allows one equip or unequip with each attack. A carried weapon is
drawn as that equip; if the hands are too full, a held weapon is stowed first,
the off hand's before the main's. What pays for the stow was the turn's object
interaction alone (`docs/questions.md` #33), which refused a second switch in a
turn; § w3v counts the attack's own unequip too. A Shield is never stowed this way: doffing it takes an
action. The interaction is a count on `ActionEconomy`, handed back with the
turn like the rest, and `PickUpWeapon` spends it.

A Thrown weapon "can draw that weapon as part of the attack", so a throw draws
from what is carried without the Attack action's equip, which is what lets the
Light attack — not an Attack action — throw a carried Dagger. A throw is the
one case that leaves the hand: the weapon is gone for the fight
(`docs/questions.md` #32; recovery is debt #80) and the next one of its name is
drawn into the hand it left, found by name: a Versatile weapon held in two
hands is not equal to the one-handed copies carried. Only a copy a hand is free
for is drawn, else none: one carried in its two-handed form is left stowed when
the other hand is full.

The weapon is brought to hand before the attack is declared, so its handlers
see what is held, and everything else waits on the declaration: an attack
vetoed there (Charmed, against the charmer) puts the hands back as they were
and spends no piece of ammunition, no throw, no interaction, and opens no
Light attack, which the row offers only after an attack actually made.

### The Light attack

`light_attack` on the economy records the hand whose Light weapon the turn's
Attack action used, or −1 when that weapon left the hand. The Bonus Action
attack takes a Light weapon from another hand — two Daggers are two weapons —
or any once the first was thrown, or a carried one thrown. Only the Attack
action records: the Light attack itself, an opportunity attack and an Unarmed
Strike do not. The modifier rule is `resolve_attack()`'s `light`, because the
damage bag is built there and nowhere else (DESIGN.md § Structural
prevention); what a weapon spends or leaves behind is the Command's.

### Ammunition and Loading

`Weapon.ammunition` is the name of the piece it fires, read from `ammoType` and
matched against the XPHB's single-piece items (`Arrow`, not `Arrows (20)`), so a
build carries `{Arrow: 20}` and nothing else in the domain knows the 5etools
key. An Ammunition weapon is offered only while a piece is carried, spends one
per attack whatever the roll, and, being one-handed, needs the other hand free
to load. Loading is honoured by construction while every Action, Bonus Action
and Reaction is one attack; `test_carrying.py` pins the Hand Crossbow case the
spec correction named, so the row that lands Extra Attack meets it.

### The opportunity attack's hand

`reach_ft` is the longer reach of both hands, so the hand that sets the threat
is not always the main hand. `OpportunityAttack` swings the held melee weapon
that reaches the creature leaving, the main hand's first, and the off hand's
when the main hand is empty or holds a Ranged weapon; only a creature holding
no melee weapon strikes unarmed. Written as two branches on the two hands
rather than a scan of `held`, because it is built on every provoking move.

### The price

`engine/attack.py` changed by one keyword and one hoisted `modifier()` read.
The witness, the fixed 200-encounter profiled run at seed 0, milestone branch →
this task: **1,840,340 → 1,840,340** calls on `--no-provoking` and
**3,192,266 → 3,196,305** (+0.13%) on provoking, 6,000 resolutions in every arm
and an identical closing fingerprint and next draw — the same fights. What
provoking adds is the opportunity attack choosing its hand and asking
`_plan()` once per offer. A first cut called `Weapon.has()` and `hands_held`
there and cost +1.2%, and a first opportunity-attack hand that scanned `held`
+0.58%; reading the property set directly, asking the hands only for a weapon
that loads, and branching on the two hands took it to +0.08%, and settling the
spend after the declaration (above) to the figure here.

The rate, by the spike's own `main()` in a sibling worktree, 300 encounters
and 3 repeats, a fresh interpreter per arm, the order reversed every other
pair, against `a1e459e`, the diff before the declaration fix's 1,600 calls:

| Configuration | Pairs | Ratios | Median |
|---|---|---|---|
| `--no-provoking` | 8 | 0.844, 0.928, 0.929, 0.984, 0.996, 1.016, 1.046, 1.061 | **0.990** |
| provoking | 8 | 0.923, 0.940, 0.953, 0.961, 0.962, 0.985, 0.998, 1.029 | **0.962** |

Both inside the ±6% the tree spreads against itself (§ w2i2). The spike does not
run `offers()`, which now builds an attack per weapon carried; that cost lands
on `w2g`'s runner and is its to measure.

Sources: `ROADMAP.md` `w2k`, § The W0 debt register #68, #69, #74, #80; XPHB
"Ammunition", "Light", "Loading", "Thrown", "Attack", "Your Turn";
`docs/questions.md` #32, #33; § w2b, § w2e, § w2f, § The `w2k` spec correction.

## The `w2g` spec correction — the dummy's turn routine split off, and what `save_dc` does

`w2g` as it stood held the runner, multiprocessing,
the statistics, `SimResult` and its schema, both renderers, the public API with
its three `w8` seams, the M1 golden, and three debts (#59, #65, #66). Read
against the code its done-when has to change, one of the three could not be
built as written, and it is the one the rest of the row does not need.

### What the row did not say

- **What `save_dc` does.** #59 has the knob be "the DC its routine forces
  saves at", but no routine entry forces a save: a `DummyAttack` has a `to_hit`,
  dice and a type, and nothing names the ability saved with or what a failure
  costs. The conservative reading, taken here so the implementer does not
  choose: an entry is an attack *or* a save — `save: <ability>` in place of
  `to_hit` — and a save entry deals its damage on a failure and half on a
  success through `save_for_half()` (§ w1g), the shape of nearly every
  save-for-damage monster action the dummy stands in for (`docs/questions.md` #35).
- **What a routine is.** The entries are the dummy's Action, all of them once
  a turn in the order written, each against up to `targets` distinct enemies
  its `threat_profile` picks — Multiattack's shape, one roll per target.
- **Where an attack reaches.** An attack entry names no reach and no range. It
  is read as a melee attack with a 5-foot reach, which is what `closes_to_melee`,
  the default profile, closes to; a dummy that kites at more than 5 feet keeps
  out of that reach and would never land one, so that pairing is refused at load rather than run
  as a dummy whose damage is silently zero (DESIGN.md § Failing loudly;
  `docs/questions.md` #34). A ranged entry is a knob for whoever first needs a
  dummy that shoots.
- **Where a save reaches.** Anywhere: a save entry stands in for a breath
  weapon or a fireball, and the dummy has no area template to place, so its
  `targets` are picked by `threat_profile` from every enemy, at any distance.
  An area is a knob for whoever first needs one placed.
- **A knob nothing reads is refused**, for the same reason: a `save_dc` with no
  save entry, and a save entry with no `save_dc`.

### Why it is split, and why after `w2g`

Every other clause of `w2g` is the runner and what it reports; #59 is the
dummy's behaviour, in `creatures/dummy.py`, `apl/dummy.py`, `actions/` and
`engine/turn.py`'s `offers()` — the row's Produces cell named the second and
fourth only as "wherever" the routine went, and the first and third not at
all — and the M1 golden does not need it, since the
Fighter kills a dummy that never strikes back. `w2g2` depends on `w2g` because
a dummy acting in a fight beside a build needs a policy per creature (#66),
which `w2g` builds, and its tests run in the fight `w2g`'s scenario
assembles. The register row is re-owned with it.

Sources: `ROADMAP.md` `w2g`, `w2g2`, debt #59; § w2d, § w2e, § w1g;
DESIGN.md § The target dummy.

## w2g — the runner, `SimResult`, the API, and the M1 golden

Debts #65 and #66, the runner's merge rule, and the three `w8` seams. What
follows is why the code is shaped as it is.

### A policy per creature, held by the encounter

`Encounter` takes either one `Policy` or a mapping from creature to policy, and
asks the mapping at each turn; a creature seated without one raises
`EngineAssemblyError` at its first turn rather than borrowing another's (#66).
The mapping lives in the encounter, not the world, because `take_turn()`
already took the policy per call (§ w2c) and only the loop above it needed to
choose. A joiner brings its own through `join(policy=)`. Each turn played is
recorded as a `TurnTaken`, which is where the runner's actions per round come
from: `take_turn()` already returned the count and the loop dropped it.

### Surprise is a disadvantage imposed by the engine

`roll_initiative(surprised=True)` imposes Disadvantage on the context before
`on_initiative_roll` (XPHB "Surprise"), stamped as the engine the way
`engine/attack.py` stamps its own, so a feature that grants Advantage on
Initiative cancels it by the ordinary ledger (#65). Who is surprised is a set
of creatures on the encounter, and of names on the `Scenario`.

### A scenario is data, and a worker compiles it

A compiled `Apl` holds closures and a `DummySpec` holds a mapping proxy, and
neither pickles, so a worker under `spawn` is handed a `Scenario` of plain
data — build specs, the catalogue, the dummy spec (pickled by its knobs), and
each override as its `Entry` rows — and compiles it once in the pool's
initializer. An override names a build or a dummy, since the row asks for one
per creature; a dummy's replaces the list `dummy_apl()` compiles from its
profiles, and its hash is in the scenario's provenance beside the knobs it
overrides. An override is therefore recompiled against the default schema
and vocabulary; an `Apl` built with extra actions or gates is a `w8` concern
when one exists. Names are the scenario's identities — the counts attribute by
name and the overrides and surprise address by name — so two creatures of one
name are refused at construction.

### Seeding and the merge

An iteration's generator is `MersenneRng(seed)`, where a master seed's
iterations are `mix(seed, i)` and an explicit list is used as given; so the
seeds a result reports, handed back as a list, reproduce it, and two policies
run on one list pair seed by seed (DESIGN.md § APL derivation, seam 2). The
pool's `map()` yields in input order, which is the iteration-order merge
DESIGN.md § What is a file, and what is not requires; `as_completed` would not
be. A run of several jobs started inside a worker raises instead of starting a
pool of its own — a run of one job starts none, so a caller parallelising above
the runner (`w8e`'s evaluator) runs each of its own with `jobs=1` —
and the module starts nothing at import, which is the half of the `spawn`
hazard (§ w0i) a library can guard; the main guard is the caller's.

### What is counted

Every count is the party's, read from the summary-level log a fight always
writes plus `Encounter.turns`. Damage is `ATTACK`'s `damage_dealt` plus
`DAMAGE` records: an attack does not hand `resolve_damage()` a log, so the two
never see one instance. It is the damage as `resolve_damage()` reports it,
overkill included — `Ê_raw`'s quantity, not `Ê_eff`'s (`docs/questions.md`
#37). "Actions per round" counts every Command the turn loop carried out,
a walk included, since that is what `take_turn()` counts; attacks per round
count `ATTACK` records with an outcome, opportunity attacks included; a vetoed
attack is logged with none and resolved nothing. The party starts in a
column beside the first dummy (`docs/questions.md` #36).

### The result and its two renderers

`SimResult` is a frozen, strict pydantic model rather than a dataclass, because
the schema the row asks for is then `model_json_schema()` and the JSON
round-trips by validation; `reporting/simresult.schema.json` is the checked-in
copy and a test holds the two equal, so a shape change is a visible diff with
`SCHEMA_VERSION` beside it. The statistics are the normal approximation in pure
Python: nothing else needs numpy yet. `render_text()` takes the JSON text, not
the model, so it cannot print what the JSON lacks.

### The golden

The M1 golden calls `fight()`, below the API, on `ScriptedRng`. Its arithmetic
was re-derived from the build file, the dummy's knobs and the faces by an agent
that read neither the test nor this section, and matched in every number.

Sources: `ROADMAP.md` `w2g`, debts #65, #66; DESIGN.md § Performance, § What
is a file, and what is not, § APL derivation; § w2c, § w2e, § w0i.

## w2g2 — the dummy's turn routine, and Regeneration

Debt #59 retired: `damage_per_round`, `save_dc` and `regeneration` act. What
each entry does is the `w2g` spec correction's, above; this section is how.

### The exact numbers, without editing `engine/attack.py`

`resolve_attack()` totals d20 + the attack ability's modifier + proficiency
with a weapon the attacker is trained in + `ctx.bonus`, and puts the modifier in the damage's `flat`.
A dummy's ability scores are an encoding of its save bonuses (§ w2d), so
both additions are numbers nobody chose for its attack. `ScriptedAttacks`, a
`HookSource` the dummy carries when it has an attack entry, takes them back
out: at `on_declare_attack` it adds `to_hit` less the modifier and the
proficiency bonus — a dummy's stat block names no `trained_weapons`, so it is
trained with every weapon and the engine always adds it — and at
`on_hit` it adds `flat` less the modifier, as a `flat` of the entry's type, so
`roll_damage()`'s per-type sum comes to exactly `dice` + `flat` and a Critical
Hit doubles only the dice. It recognises its attacks by weapon: each attack
entry is made with a 5-foot melee `Weapon` the dummy builds for it, named
`<dummy> attack <n>`, which is also what the log shows. The attack is
resolved with `ROUTINE_ABILITY` (Strength) passed explicitly, so the ability
the hook subtracts at `on_hit`, where the context does not carry it, is the
one the engine added. The alternatives were a new `to_hit` parameter on
`resolve_attack()` — a hot-path file the row rules out — or a dummy whose
attack modifier is zero, which its saves do not allow.

### The Command, its offer and its id

`Routine` (`actions/routine.py`, id `routine`) is the dummy's Action. It is
legal while some entry has an enemy to act on: an attack entry an enemy within
its reach, a save entry any enemy at all; an entry with nobody this turn is
skipped. Targets are the standing enemies, ranked afresh for each entry —
`nearest` by distance, `lowest_hp` by hit points, ties in seating order, the
same picks the APL's `enemies` groups make, which leave out a creature at 0
hit points — so an entry after a kill does not swing at the dead; a dummy a defender's
handler drops partway stops there. A save
entry forces every target's save through `force_save()` first, so
`on_forced_save` fires once for the set, then rolls each target's damage and
deals it through `save_for_half()`.

`offers()` offers it to a `TargetDummy` with a routine. Its id is in
`COMMAND_IDS`, so a scenario's override of a dummy's list may name it;
`dummy_apl()` puts it between the opportunity attack and the attack, with the
movement profile's `move:` and no `target:`, since the routine picks its own.

### Regeneration

A `HookSource` on `on_turn_start`, attached by `arm_dummy()`, which holds the
generator `heal()` needs; it heals through `heal()`, so a feature that stops
healing stops it, and skips a dummy at 0 hit points.

### What was not done

The dummy's opportunity attack is still the Unarmed Strike `w2k` gave it; the
routine is its Action, and nothing in the row makes a scripted entry its
reaction. A ranged entry and a placed area are knobs for whoever first needs
them (the `w2g` spec correction).

### Left at the round cap

PR #93's fourth verdict found two docstring sentences that describe code
outside their own (CODING_STANDARDS.md § Citations and comments): debt #81,
owned by the M1 / W2 milestone review. Its one CONFIRMED finding, a routine
that picked enemies at 0 hit points, was fixed before the cap.

Sources: `ROADMAP.md` `w2g2`, debt #59; § The `w2g` spec correction, § w2d,
§ w1g, § w2e; `docs/questions.md` #34, #35.

## The `w2h` spec correction — three commands moved to the tasks that build them

`w2h`'s done-when was "every command in DESIGN.md § Verification runs", and
its scope listed `day`, `compare` and `check`. None of the three can run in W2
without the cell's other clause failing, that no simulation logic lives in
`cli.py`: `day` drives rests and encounter chaining, which are `w6a`'s
`engine/adventuring_day.py`; `compare` and `--sweep` are `w6b`'s harness and
adaptive stopping; `check` is `w3b`'s linter and no-op detector. A stub command
that exits zero would pass the done-when while proving nothing, and one that
exits non-zero would fail it. Each command moves to the row that builds what it
wraps; `derive` was already `w8k`'s.

The Produces cell named `cli.py` alone. Three more files are needed:

- **`api.py`**. `trace` replays one seed with its event log, and `inspect`
  reports a loaded build. `run_sim()` returns neither — `sim/runner.py` keeps a
  log only when asked, and `SimConfig` never asks — so a CLI that reached past
  `api.py` into `sim/` would be the leak DESIGN.md § Interfaces: library, CLI, and files forbids.
- **`reporting/render_trace.py`**. The log holds records, and `core/log.py`
  leaves formatting to the reporter (§ w1i); rendering them in `cli.py` would
  put reporting there.
- **`pyproject.toml` and `uv.lock`**, for `typer`. `rich` is named beside it in
  DESIGN.md § Libraries before reimplementing for reports; no report here needs
  it, so it is not added (YAGNI).

Two clauses of DESIGN.md § CLI surface describe data the code does not hold,
and are registered rather than built here: a `trace` line attributed to its
handler (#82 — the dispatcher stamps the context, and no record carries the
stamp) and `inspect`'s unreachable APL entries (#83 — nothing decides
reachability). #82 goes to `w3f`, the batched `core/` and `hooks/` change
that a stamp reaching a record is; #83 to `w3b`, whose no-op detector is the
feature-side counterpart of a dead APL entry.

`bench` reaches `tools/spike.py`'s measurement and its verdict against
`BUDGET_PER_SECOND` through an `api.py` entry point like every other command,
so the CLI stays a thin adapter over `api.py` (DESIGN.md § Interfaces: library,
CLI, and files) with no exception to state.

A row that writes `cli.py` depends on `w2h`, which creates it, as `w8k`
already does: `check`, `day` and `compare` moving add `w2h` to `w3b`'s, `w6a`'s
and `w6b`'s Depends, and `w8f`, which writes `dndsim fit`, gains it too.

## w2h — the CLI

`cli.py` is Typer over `api.py`: each command parses its arguments, makes one
API call, and prints what a reporter renders. `tests/contract/test_cli.py`
holds it there by reading `cli.py`'s imports — `dndsim.api`, `dndsim.reporting`
and `core/errors.py` only — so a command that reached into `sim/` or `engine/`
fails the suite rather than a review. `DummySpec` and `LogLevel` are re-exported
from `api.py` for that reason.

### What `api.py` gained

- `run_trace(config, seed, log_level)` fights `config`'s scenario once, seeded
  from `seed` **directly** — the seed a `SeedResult` reports — so a fight seen
  in a `sim` result replays by its per-seed seed with no master-seed arithmetic.
  It is `sim/runner.run()` on one seed with a log asked for, so the trace and
  the run cannot disagree about a fight; the contract test checks one against
  the other.
- `inspect_build()` returns the resolved character as JSON values (built from,
  numbers, what it carries, attached sources, resources with their recovery,
  the APL as parsed and its hash). `sources` and `resources` are empty for every
  build today — no feature attaches either before W4, and the opportunity
  attack is attached at `arm_character()`, inside a fight — and are reported
  anyway, so the report does not change shape when W4 lands.
- `validate_build()`, `read_build()`, `load_catalogue()` and `fetch_content()`
  are the loader's and `content/fetch.py`'s calls under the API's name, so no
  command is the exception the `w2h` spec correction ruled out.
- `run_bench()` is `tools/spike.py`'s `measure()` with `provoking=False` — the
  configuration `BUDGET_PER_SECOND` is quoted on (§ w2c2) — and the Greatsword
  and Maul from the catalogue, as the spike's own `main()` takes them. It
  measures exactly what `python -m dndsim.tools.spike --no-provoking` does; the
  verdict is the budget compared with the rate, and `bench` exits 1 on a miss.

### Choices the row left open

- **Global options are also per-command.** DESIGN.md § CLI surface calls
  `--seed`, `--log-level` and `--jobs` global, and § Verification writes
  `trace BUILD --seed 42`, after the command. Click reads a group's options only
  before the command, so each command that uses one takes it too, and the
  command's wins. A command that reads none (`validate`, `inspect`) does not
  take it.
- **`--dummy` takes `key=value` for `DummySpec`'s scalar knobs** (`ac`, `hp`,
  `count`, `speed_ft`, `save_dc`, `legendary_resistances`, `regeneration`,
  `name`), comma-separated or repeated. The structured knobs — saves, attack
  entries, damage-type sets, profiles — wait for a scenario file; no row asks
  for them on a command line.
- **Exit codes.** A refusal from the API (`DndSimError`, `ValueError`, or an
  `OSError` such as a missing file) is one line on stderr and exit 1. An
  argument Click or `--dummy` cannot parse is Click's usage error, exit 2.
- **`inspect` is rendered as YAML** by `render_inspect()` in
  `reporting/render_text.py`, beside the run's text renderer, rather than in a
  new module: it is one `yaml.safe_dump` call, and the build files it reports
  are YAML.
- **The trace renderer takes records, not JSON.** `render_text()` reads the JSON
  document so it cannot report what the JSON does not hold (§ w2g); a trace has
  no JSON form, and the records are the log itself (§ w1i). A record kind the
  renderer does not know is printed as `kind: fields` rather than dropped or
  raised on, so a record a later task adds shows up in a trace before anyone
  writes its line.
- **`rich` is not a direct dependency**, as the `w2h` spec correction
  ruled; `typer` pulls it in transitively, and the CLI does not import it.
  `pretty_exceptions_enable=False` keeps a traceback plain.
- **`python -m dndsim` is not added.** DESIGN.md § CLI surface says it is
  equivalent to the console script; no row names `__main__.py` and no command
  needs it. `python -m dndsim.cli` works.

### Measured

`bench` on this task's container measured ~16.2k against the 22k budget —
MISS, exit 1 — and `python -m dndsim.tools.spike --no-provoking` measured
~16.6k on the same machine in the same session: the command measures what the
spike does. This task touches no hot-path file, so the absolute number says
nothing about this diff; whether the budget holds is debt #67, the M1 / W2
milestone review's.

## The M1 / W2 milestone review

`w2i2`, the `w2j` spec correction and `w2j`, `w2j2`, the `w2k` spec
correction and `w2k`, the `w2g` spec correction, `w2g` and `w2g2`, and the
`w2h` spec correction and `w2h` landed since § The W2 late-wave review, and W2
and M1 with them. This gate owned ten debt rows. **One measurement moved a
number the plan assumes**: the runner, which nothing had measured, resolves
about a fifth of the attacks a second the spike does.

### The spike: where `w2i2` left it (#67)

The milestone branch at `3e1afe9` against `3804f05`, by `w2i2`'s protocol: the
spike's own `main()`, sibling worktrees, a fresh interpreter per arm, the order
reversed every other pair. Pairs 3–5 shared the container with a profile run,
so they are noisier than the rest.

| Configuration | Pairs | Ratios | Median |
|---|---|---|---|
| `--no-provoking` | 8 | 0.938, 0.926, 0.892, 0.907, 0.935, 0.911, 0.984, 1.039 | **0.931** |
| provoking | 8 | 0.862, 0.936, 0.945, 0.949, 0.813, 0.955, 0.815, 0.926 | **0.931** |

`--no-provoking` is where `w2i2` left it (0.937): `w2j` to `w2h` added
nothing the budget's configuration sees, as each of their records measured.
Carried onto the ~23.5k of § The W2 mid-wave review it is **~21.9k**, at the
22k floor and not above it. #67's residue is unchanged — reads inside
`resolve_attack()` and a namespace that reads live state (§ w2i2, Where the
rest is) — and the owner has not answered `docs/questions.md` #27, so #67 goes
to the M2 / W3 milestone review, re-measured there.

Provoking moved from `w2i2`'s 0.951 to 0.931. `w2j` (1.026), `w2j2` (0.956)
and `w2k` (0.962) each priced itself inside the ±6% the tree spreads against
itself and called the difference nothing; `w2j2`'s 4% was on the same side in
most pairs. Not the budget's configuration, so no row is filed; the lesson is
the retro's below.

### The runner (#85)

`api.run_sim()` on `builds/fighter_gwm_l5.yaml` against the default dummy,
2,000 iterations, one process, after a 50-iteration warm-up: **~405
encounters and ~3.5k hero attack resolutions a second**, where the spike on
the same container gives ~19.5k on `--no-provoking`. A profile of the same run
(cumulative, of 13.7 s):

| Part | Share | What it is |
|---|---|---|
| `engine/turn.py`'s `offers()` | ~39% | asked before every Command; builds every Unarmed Strike option (`unarmed_options()`) and asks `is_legal()` of each candidate, 51,368 calls for 33,867 turns |
| `resolve_attack()` | ~12% | the attack itself |
| `arm_dummy()` → `dummy_apl()` | ~7% | the dummy's policy compiled from text again for every encounter (8,008 `compile()` calls for 2,000 encounters) |
| the rest of `take_turn()` | the remainder | the policy's `choose()`, announcements, `Move`'s legality |

§ w2j and § w2k each said `offers()`' cost "lands on `w2g`'s runner and is its
to measure"; § w2g did not, and `w2h`'s `bench` runs the spike. So a deferred
obligation with no owner, which is debt #85, and DESIGN.md § Performance's
"about three minutes a core for one comparison" is the spike's number, not the
runner's: that section now says so. The spike was built to be pessimistic
about an attack (DESIGN.md § The spike must be pessimistic) and it is; it is
optimistic about the turn around the attack, which it offers from a fixed
table. **`w3n`** is the new 🔒 row, first in W3, by the precedent `w2i` set:
the levers above, priced paired with a witness, every fight identical, and
`bench` reporting the runner's rate beside the spike's. Whether the runner
gets a floor of its own is the owner's, asked by that row once there is a
number to ask about, not by this gate.

### The rows this gate owned

- **#53 and #54, the configuration halves**, are decided: the spike keeps its
  three smites a turn and its `raging()` scan. Making the hostile fight do
  less work revises the measurement rather than the engine, and would sever
  every ratio since `w0i` from the next one (`docs/questions.md` #39).
- **#76** gets the row it asked for: **`w3m`**, options under one gate id,
  before M2, because an APL key added after the W4 grind is a migration
  across every build file. 👥: `apl/` and `actions/opportunity_attack.py`.
- **#77** is drafted for the owner as a pull request into `main`, PR #99,
  opened after this milestone merged, since the dataset test it runs is not on
  `main` until then. Drafting it found that nothing pins the content version:
  `content fetch` with no SHA takes upstream HEAD, and the dataset test's
  exact counts pass against `59e39df`, upstream HEAD at this review, only
  because upstream has not changed what they count. The draft names that SHA in the workflow; the pin in the
  repository is **debt #84**, `w3a`'s, whose goldens are the first exact
  numbers that depend on content.
- **#56, #58, #64, #75, #79 and #81** are the wording fixes they describe,
  made: `w2i`'s "engine-side" levers and its reason in four places, "the six
  Speed-changing conditions", the `w2a` row's Weapon fields, `content/feats.py`
  in `w2f`'s cell, `actions/unarmed.py` in `w2j2`'s, and the two docstring
  sentences `w2g2` added. #56's third part, `docs/questions.md` #13's
  alternative, is moot: the owner answered #13.

### Upcoming rows

- **`w3i`'s Produces cell said "CI config"**, and a CI job is a
  `.github/workflows/` edit, which the loop never commits (`docs/workflow.md`
  § Merge authority). The row now names its runner under `tests/bench/` and
  says the job itself is drafted for the owner, as #77 was.
- **The W3 queue** is in `docs/progress.md`: `w3n`, `w3m`, then the leaves
  (`w3a`, `w3c`, `w3d`), a gate, the paper pass and the freeze (`w3h`, `w3i`,
  `w3k`, `w3e`, `w3f`), a gate, then `w3g`, `w3b`, `w3l`, the canary `w3j`
  and the M2 / W3 milestone review. The milestone branch is
  `milestone/m2-w3`.
- **No W8 seam is uncut.** `best_scored` is reserved and is `DEFAULT_APL`;
  `api.py` takes a seed list and a per-creature APL override and returns
  per-seed results (§ w2g); `Perturbation` is still `w3f`'s. `w3m`'s option
  vocabulary is a new surface the scorer will offer over, and its row says
  each option is its own offer.
- **DESIGN.md** contradicted what landed in one place, the comparison time
  above, now corrected. Nothing else.

### Retro

Twelve PRs merged since the last gate: #85 (`w2i2`, 1 commit, clean first
time), #86 (the `w2j` spec correction, 11, held ten days until the owner
delegated holds), #87 (`w2j`, 6), #88 (`w2j2`, 7, at the cap), #89 (the `w2k`
spec correction, 3), #90 (`w2k`, 8, at the cap and held), #91 (the `w2g` spec
correction, 7, held and cleared), #92 (`w2g`, 5), #93 (`w2g2`, 6, at the cap),
#94 and #95 (the `w2h` spec correction twice, 4 and 6), and #97 (`w2h`, 3).
Three code PRs went red on their first push, every time on ruff in a new test
file (#90, #92, #93).

- **Findings that reached no one.** #88 merged two minutes before the review
  of its last push finished, and that review's two PLAUSIBLE findings are now
  debt #86, owned by `w3n`; #87's two contested docstrings were promised to
  the register and never written, and are cut here. `docs/workflow.md`
  § The review loop and `/next-task` step 6 now say a verdict counts only for
  the commit it reviewed. Making the review a required check is a
  branch-protection setting, so it is proposed in `docs/questions.md` #40.
- **A spec PR the watchdog could not see.** #95, on `claude/spec-w2h`, was
  opened 31 s after #94 for the same correction and sat in conflict for five
  days: the watchdog looks only at `claude/task-*` heads. A spec PR's branch
  is now `claude/task-<id>-spec` (`docs/workflow.md` § When the spec is wrong,
  `/next-task` step 2).
- **The hold delegation** the owner gave on 2026-11-18 was recorded only in a
  comment on #86; it is now in `docs/workflow.md` § The review loop.
- **A check for debt rows whose owner's row omits the file.** #79's gap — a
  debt row naming `actions/unarmed.py`, its owner's Produces cell not — is
  mechanical, so `tests/contract/test_roadmap.py` now checks that every file a
  register row names is in the row of the task that retires it, the first one
  its owner cell names. It found eleven more today (#21, #23, #31, #32, #39,
  #40, #46, #70–#73), each now named in its owner's row; taking
  `content/fetch.py` out of `w3a`'s row, or `actions/opportunity_attack.py`
  out of `w3m`'s, fails it. The
  other half of #75 and #79 — a task editing a file its own row omits — needs
  the diff, not the repository, and is the reviewer's Spec axis already.
- **`pre-commit` was not installed** in the sessions that went red:
  `/next-task` step 3 now installs it after branching.
- **Docstrings describing other code** were a finding on five of seven code
  PRs (#87, #88, #92, #93, #97). A judgement rule, so `/next-task` step 3 asks
  the author to read their own against `CODING_STANDARDS.md` § Citations and
  comments before marking the PR ready.
- **Pricing inside the noise.** Three rows each called a provoking cost of up
  to 4% nothing, and the three together moved provoking two points. No check
  is proposed: the gate's re-measure is what catches a sum, and it did.
- **CLAUDE.md** § Project state still said "work is at W2" and had grown a
  clause per task; it now names the packages and the state. The navigation
  table gains § w2j's files and § w2i2 and this section on the APL and the
  hot path.
- **Proposed, not made** (`docs/questions.md` #40): the reviewer gives
  documentation findings no CONFIRMED/PLAUSIBLE tag, so none can be contested
  and every spec PR in this stretch ran to its cap or past it. A
  `.github/workflows/claude-code-review.yml` edit.

Sources: § w2i2, § The `w2j` spec correction, § w2j, § w2j2, § The `w2k` spec
correction, § w2k, § The `w2g` spec correction, § w2g, § w2g2, § The `w2h`
spec correction, § w2h; `ROADMAP.md` § The W0 debt register #53, #54, #56,
#58, #64, #67, #75–#77, #79, #81, #84–#86, W3; DESIGN.md § Performance;
`docs/questions.md` #27, #39, #40; PRs #85–#95, #97.

## w3n — the runner's levers

Debt #85 (the runner at about a fifth of the spike's rate, unmeasured) and #86
(two second copies `w2j2` left). Every lever keeps every fight: the per-seed
`SimResult` JSON of 300 seeds × 12 scenarios — the fighter, the rogue and the
two together, each against the default dummy, two hostile dummies that close
in, a dummy that kites at 30 feet, and a static one that attacks three times a
round — is byte-identical to the milestone branch at `8318c0e`.

### The levers

- **`offers()` asks the actor once.** `actions/base.py`'s `legal()` filters a
  list of one actor's Commands as `is_legal()` would, asking the actor's half
  (dead, down, Incapacitated) once and each cost's affordability once, and
  `_permits()` per Command. A Command that overrides `is_legal()` — `Move` and
  `StandUp`, which are legal while Incapacitated — is asked its own. It is the
  move `unarmed_options()` already made (§ w2j), and the same trap: a copy of
  `is_legal()`'s first half, held equal by `test_legal_is_exactly_is_legal`
  over seven actor states.
- **A dummy's policy is compiled once per scenario.** `sim/scenario.py`'s
  `load()` puts `dummy_apl()` of each dummy's spec beside the overrides, so
  `fight()` binds a compiled list rather than compiling one per encounter
  (8,008 `compile()` calls for 2,000 encounters before). Binding already
  shares the compiled clauses (§ w2e), as a build's list always has.

`unarmed_options()` was already asking its own half once, so the row's
`actions/unarmed.py` needed nothing; what is left in it is `ShovePush`'s
square, which is the option's own question.

### What it bought

`api.run_sim()` of `builds/fighter_gwm_l5.yaml` against the default dummy,
2,000 seeds, one process, after a warm-up, the two trees alternating which runs
first, eight pairs on one container:

| Pair | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| base (enc/s) | 397 | 396 | 374 | 382 | 390 | 388 | 401 | 384 |
| `w3n` (enc/s) | 409 | 455 | 400 | 427 | 431 | 406 | 435 | 465 |
| ratio | 1.030 | 1.149 | 1.070 | 1.118 | 1.105 | 1.046 | 1.085 | 1.211 |

Median **1.10**. The witness: a profiled run of 1,000 seeds makes 11,848,724
Python calls at `8318c0e` and 10,980,401 here (−7.3%). `dndsim bench` on the
same container then read the runner at **~3.7k attack resolutions and ~430
encounters a second** beside a spike of ~17.5k — still about a fifth. The
fifth is not one lever: `offers()` builds and asks about a dozen Commands
before every choice, the policy aims each entry, and `take_turn()` announces
both boundaries, each a small share of a flat profile. Taking more would mean
offering less or caching legality across a Command, and either changes what
the policy is offered, which this row was told not to do.

### `bench`

`run_bench()` takes an optional build and measures `run_sim()` of it against
the default dummy on seeds `seed` to `seed + encounters − 1`, the spike's
encounter and repeat counts, median of the repeats; the rate counts the
party's resolved attacks (`SeedResult.attacks_per_round`). The CLI measures
`builds/fighter_gwm_l5.yaml` unless given `--build`, `--no-runner` skips it,
and the exit code is still the spike's budget alone: whether the runner gets a
floor is the owner's (`docs/questions.md` #41).

### #86

- `walk_provoking()` lost `step_ft`. Every step it charges is `costs[i]`, or
  `CELL_SIZE_FT` when `costs` is `None`; the three tests that walked
  ten-foot steps pass `costs` instead.
- `core/geometry.py`'s clearance is public as `clearance(size, …)`, a wrapper
  over the private width-taking `_clearance()` that `route()` and
  `routes_within()` still call, so their hot path pays no second size lookup.
  `_Terrain.stands()` asks `clearance()` with `crowded` as both the walker's
  and the tow's obstacles, built on first use: the spike's provoking
  configuration builds a `_Terrain` for every walk and never asks it, and an
  eager build added 3,300 calls to 200 of its encounters.

The spike, paired as above on `--no-provoking` (it does not reach `offers()`
or `_Terrain`; only `walk_provoking()`'s constant): ratios 0.954, 0.933,
1.007, 1.005, 0.919, 1.015, median **0.98**; provoking: 1.074, 1.005, 1.077,
1.029, 1.113, 0.855, median **1.05**. Both inside the ±6% the tree spreads
against itself (§ The M1 / W2 milestone review). The spike's call counts
under cProfile moved by up to ±0.1% when only `walk_provoking()`'s default
changed, which cannot change a call, so on this diff they are not a witness;
the per-function diff is, and it shows only the lazy `stands()` above.

Sources: § The M1 / W2 milestone review, § w2j, § w2j2, § w2e; `ROADMAP.md`
§ The W0 debt register #85, #86; `docs/questions.md` #41.

## The `w3m` spec correction — the reaction asks the policy, and a shove ends the walk

The row named `apl/apl.py`, `apl/schema.py`, `actions/opportunity_attack.py`
and `engine/triggers.py` "if the offer carries the option". Reading the
done-when against the code found two gaps and one file it does not need.

- **The reaction cannot reach the policy.** The dispatcher asks the gate a
  yes or a no (`hooks/dispatch.py`'s `Gate`), so `allows()` cannot say which
  option, and which option is first in the list depends on which are legal now
  — a Grapple with no hand free falls through to the next entry — which only
  the handler knows. The handler builds each legal option as its own Command
  and asks the bound `Apl` for the first entry that takes one: that is also
  the row's `w8` seam, each option its own offer. `OpportunityAttacks` is
  constructed in `builds/loader.py`'s `arm_character()` and `apl/dummy.py`'s
  `arm_dummy()`, which already hold the bound policy and must hand it over;
  carrying it on the offer instead would edit `hooks/contexts.py`, whose
  changes are batched into `w3f` (CLAUDE.md, The registry is frozen). Without a policy — the spike's enemies — the
  reaction is the Damage option, as today.
- **A push or a Prone mid-walk was never possible.** `walk_provoking()` plans
  the route and each step's cost before the first offer (§ w2j2), and stops
  only for a mover dropped or at Speed 0 (§ w2c2) or one that has let go of a
  creature it drags (§ w2j2); a push or a Prone is added as a fourth. A Grapple reaches Speed 0
  and stops it already; a Shove that pushes would have the walk carry on from
  a square the mover no longer stands on, and one that knocks it Prone would
  charge the rest at a walking creature's cost. The walk ends where the mover
  stands after either, and the mover's policy plans the rest of its movement
  afresh, which prices the crawl through `Walk`'s own costs. Asked only when an
  offer is made, so a move nobody reacts to pays nothing, and no damage-only
  reaction can meet it, which keeps every per-seed result as it was.
- **`apl/schema.py` is not needed.** An option is a name, written as
  `with: option: grapple`, validated at load like `with: weapon:` (§ w2k), not
  a namespace path a clause reads.

Sources: `ROADMAP.md` `w3m`, § The W0 debt register #76; § w2c2, § w2j,
§ w2j2, § w2k, § The M1 / W2 milestone review; XPHB "Opportunity Attacks",
"Unarmed Strike".

## w3m — options under one gate id

Debt #76 retires. An opportunity attack is any of four options, written as
`with: option:` on an `opportunity_attack` entry, as § The `w3m` spec
correction ruled. The row is the contract; this is why the code is shaped as
it is.

### An option is a name, and the bare entry is the Damage option

`damage`, `grapple`, `shove_prone` and `shove_push` are the closed
vocabulary, `OPPORTUNITY_OPTIONS`, read off the four Commands' `OPTION` so
the list and the classes cannot drift. An entry that names none is `damage`,
which is what every file in `builds/` and every dummy already writes, so the
per-seed results are unchanged; `with: option: damage` says the same thing
out loud. The option is validated at load like `with: weapon:` (§ w2k): only
`opportunity_attack` takes one, and an unknown one is refused with the
closest name.

### The gate is asked once, then the option

`allows()` is unchanged: every option's entry answers under the one gate id,
so it is true when any of them passes. The handler then builds each option
the policy names as its own Command, keeps the legal ones, and asks
`Apl.option()` for the first entry, in list order, whose option is legal and
whose `if:` passes, over the roots `allows()` has just bound. Legality goes
first because a Grapple needs a free hand and a push a clear square: an entry
whose option is not legal falls through to the next, as `choose()` falls
through on a turn. The policy reaches the handler through the `Options`
protocol, since `actions/` cannot import `apl/`.

A policy that names only the Damage option, every build and dummy here, takes
the old path: one `OpportunityAttack`, no second evaluation, `named()` read
once when the rule is attached.

### The options are Commands that cost the Reaction

`OpportunityGrapple`, `OpportunityShoveDown` and `OpportunityShovePush`
subclass `w2j`'s Commands with the `opportunity_attack` id, `COST` the
Reaction, the enemy-side check `OpportunityAttack` makes, and a `resolve()`
that does not spend, for the dispatcher that spends on `APPLIED`. Subclassing
keeps the save, the DC, the hand count and the push square in one place
(§ w2j), and gives `best_scored` one offer per option, the row's W8 seam.

### The walk

`MovementWatch.leaving()` reports whether an offer moved the mover or gave it
an effect that `CRAWLS`, and `walk_provoking()` stops there, as the spec
correction ruled; the D&D side of it is `docs/questions.md` #42. The two
questions are asked only around an offer. `_crawls()` is a plain loop rather
than `any()` over a generator: the generator's calls were half of the
provoking configuration's added work.

### The price

Witness, the fixed 200-encounter profiled run at seed 0, milestone branch →
this task: **1,841,381 → 1,840,581** calls on `--no-provoking` and
**3,195,357 → 3,204,168** (+0.28%) on provoking, 6,000 resolutions and the
same next draw in every arm — the same fights. The provoking increase is the
two crawl checks per offer; the spike's enemies are armed without a policy, so
their handler is unchanged. Paired rates, base → task, three pairs each: default 10,918 → 10,878,
11,088 → 10,481, 10,445 → 10,603 (median ratio 0.996); `--no-provoking`
19,304 → 20,876, 19,712 → 20,888, 18,629 → 22,348 (median 1.08, on a
configuration whose calls did not change — the container's noise, which is
why the witness carries the claim).

Sources: § The `w3m` spec correction, § w2c2, § w2e, § w2j, § w2k;
`ROADMAP.md` `w3m`, § The W0 debt register #76; XPHB "Opportunity Attacks",
"Unarmed Strike", "Grappling"; `docs/questions.md` #42.

## w3a — the golden harness and the content pin

Debt #84 retires. The row is the contract; this is why the harness is shaped
as it is.

### The unit of work is fixed by the script, not by a sample

`w0i`'s counts held on the seed they were written on and not on 3 in 60
(§ w0i). A golden cannot have that failure if nothing it runs draws a die
the test did not write down, and if every die the test wrote down is drawn.
So `scripted_rng` hands out `ScriptedRng`s only, and fails the test at
teardown if any of them has a face left over; `ScriptedRng` already raises on
the face after the last. Between the two, a golden whose script and engine
disagree about how much work there is fails loudly in either direction,
whatever the dice. `test_no_golden_draws_seeded_dice` keeps `MersenneRng` out
of `tests/golden/`. `strike` resolves exactly one attack, the unit a feature
golden is about (DESIGN.md § Failing loudly — layered); an encounter-level golden such as
M1's takes `scripted_rng` alone.

### `parts_by_source` without touching the engine

`AttackResult` is a two-field `NamedTuple` on the hot path, and nothing in
the engine totals damage per source after `roll_damage()` has summed it per
type. Per-part provenance already exists — each `DamagePart` carries the
source its frame stamped (§ w0f) — so the harness needs only what each part
rolled. `resolve_attack()` takes its contexts from a caller (`contexts=`),
and the harness passes `FreshContexts` whose `bag()` returns a `DamageBag`
whose dice add what they roll to their source's tally. The crit doubling,
the roll order and the dice/flat split are therefore the engine's own,
unmodified; the harness only listens. Flat is added per part afterwards,
because every part in a bag is rolled: a hit rolls its bag whole, a miss
only when it holds a part (§ w1f). The tallying `Dice` compares equal to a
plain `Dice` of the same pool, so a feature reading its part's dice sees
nothing different. The figure is the damage rolled, before any defence,
which is the number a rules text states; `damage_dealt` is the defender's
side.

The engine's own weapon part is stamped `engine.attack`, so a golden names
it by that string.

The types live in `tests/golden_harness.py` rather than in the conftest, so a
golden can annotate its fixtures under mypy strict; the conftest holds the
fixtures.

### The pin

`content/fetch.py`'s `PINNED` is the commit a fetch with no SHA takes:
`59e39df`, the one the dataset test's counts were written against
(§ The M1 / W2 milestone review), now asserted by that test. The default was
upstream HEAD by `git ls-remote` (§ w2a), which is removed with
`upstream_head()`: moving the pin is a reviewed diff of one line and a
re-run of `pytest -m content`, and the person moving it looks up the new SHA
by hand. Verified here by fetching at the pin and running `-m content`: 45
passed. PR #99's workflow step names the SHA itself; once this merges it
could call the fetch with none, which is the owner's edit to make.

Sources: `ROADMAP.md` `w3a`, § Sequencing principles, § The W0 debt register
#84; DESIGN.md § Failing loudly — layered; § w0i, § w1f, § w2a, § The M1 / W2 milestone
review.

## w3c — the generated docs

No debt row is this task's. The row is the contract; this is why the gate and
the generator are shaped as they are.

### The gate is a contract test, not a CI step

§ w0a said each later gate "joins this workflow"; a new step in
`.github/workflows/ci.yml` is the owner's to merge (`docs/workflow.md`
§ Merge authority), and CI already runs `pytest`. So
`tests/contract/test_gen_docs.py::test_committed_docs_are_not_stale` is the
gate: a stale copy fails CI on the next push with no workflow edit, and it
fails locally under `uv run pytest` too. The `gen-docs` pre-commit hook
regenerates both files whenever any module under `src/dndsim/` is staged —
not only `hooks/` and `apl/`, because the files also print type names other
modules own (`TimeKey`, `Outcome`, `Ability`) — so a stale copy is caught
before the push rather than by it. A run costs about a second.

### What the generator reads, and what it does not

Everything in the two files comes from an object the code already holds: a
`HookSpec`, a context class's dataclass fields, type hints and docstrings, the
bag classes those fields name, and the APL's constants. Where the vocabulary
was private or only in an error message it was made public rather than
copied: `ENTRY_KEYS` (was `_KEYS`), `COMMANDS` (the classes `COMMAND_IDS` was
built from, so a row can carry its Command's summary) and `MOVE_FORMS` (the
four shapes `compile_move()`'s error spelled out, which now reads them). The
generator writes no prose of its own beyond headings: every sentence is a
docstring, taken whole — a context's later paragraphs carry author-facing
rules (the crit dice on `DamageRollContext`, the restored `Reset.OWN_TURN`
budgets on `TurnContext`), so a first-paragraph summary would drop exactly
those. A module constant's docstring is read from the source by `ast`, and a
constant the docs need with none raises, so the generator fails rather than
leaving a hole. A docstring that reads badly in the generated file is fixed
in the code.

Members only the engine calls — `Context`'s dispatcher side and a bag's
`clear()` — are left out; a feature author never calls them. A `|` in a table
cell is escaped even inside a code span, which GitHub otherwise reads as a
column break (`Combatant | None`).

Rendering uses `typing.get_type_hints`, so a type's spelling is the running
Python's; CI and the hook both run the lockfile's interpreter. `w8b2` adds
`docs/score.md` as a third entry in `DOCS`.

Sources: `ROADMAP.md` `w3c`, `w8b2`; DESIGN.md § Module layout; § w0a, § w0e,
§ w2e.

## w3d — the reference exemplars

The row is the contract: `features/base.py`, `params.py`, `TEMPLATE.py`, and
Rage, Sneak Attack and Uncanny Dodge, each with goldens. This is why they are
shaped as they are.

### `Feature`

`Feature` is a `HookSource` with four declarations on the class and two
fields on the instance. `SOURCE_REF` is `(citation, quote)` and is refused at
class creation when it is missing or either half is empty — the earliest place
the rule (`DESIGN.md` § Failing loudly — layered) can bite, and the same
moment `HookSource` already refuses a malformed handler. Whether the quote is
the governing sentence is the reviewer's and `w3k`'s, not a check's.
`FEATURE_REGISTRY` fills as each subclass is created and refuses a second
class under an id already taken; it is the set `w3b`'s golden-coverage test
diffs, so it holds only what has been imported, and importing every feature
module is that test's job.

`NEEDS_HOOK` and `APPROXIMATED` are tuples of entries, as `conditions/base.py`
declares them (§ w1h), not the single string DESIGN.md's skill outline
writes: a feature can lose two clauses for two reasons, and one shape across
conditions and features is one thing for `w3b` to collect.

The owner is kept a second time as `creature`, typed `Creature`: a handler's
`self.owner` is the `Combatant` view, which has no resources, effects or
stat block, and a feature needs all three. `actions/dodge.py`'s `Dodging`
already does the same.

Scaling numbers come through `table_value()` on the instance, which reads
`CLASS` (or `SUBCLASS`) at the owner's level from the `Tables` the feature
was constructed with — `content.tables.table_value()` underneath, so the
standing rule (`ROADMAP.md` § Standing rules, 3) is the only way the base
offers. `table_int()` and `table_dice()` narrow the `int | Dice` a column
holds, so a feature never writes the `isinstance` the standing rules forbid
it; a column of the wrong kind raises. Tables arrive by constructor because
`data/` is not in CI: a golden passes a hand-typed table, a simulation the
imported one, and the feature cannot tell. A number that does not change in
a fight is read once, at construction, not per hit.

### `Param`

`params.py` is DESIGN.md § Failing loudly's load-time check — "`with:` params
not matching the feature's declared `params`" — and nothing more: a `Param`
is a name and what it sets, and `check_with()` raises `AplLoadError` with a
suggestion, as `apl/` does for an action id. None of the three exemplars
takes a parameter; Divine Smite's `slot_level` (DESIGN.md § APL) is the first
that will, and how a gated handler reads the value is left to it rather than
guessed here.

### The exemplars

- **Rage** is two files, because it is two things: `Rage`, the feature,
  owns the pool (read off the Rages column, recovering one on a Short Rest
  and all on a Long Rest, both written out — debt #32) and `EnterRage`, the
  Bonus Action; `Raging`, an `Effect`, is the state (DESIGN.md § Durations).
  The Bonus Action that extends a Rage is the same Command: while a Rage is
  active it refreshes it and spends no use, so one APL id is both the entry
  and the third way of extending. The other two ways — an attack roll and a
  forced save — refresh from `on_declare_attack` and `on_forced_save`, which
  re-resolves "until the end of your next turn" against the clock (§ w1c).
  Rage damage is `flat`, added at `on_damage_roll`, which a miss never fires
  (§ w1f); whether a Graze takes it is `docs/questions.md` #44. It ends at
  `on_condition_gained` when the condition gained leaves the owner
  Incapacitated — the store holds the condition before it announces it, and
  only a condition Incapacitates. The separate agent's goldens found that the
  first cut, which asked on the Rage's next handler instead, left a Rage
  standing after a Stun that lapsed before then.
  The 10-minute cap was declared until § w3v enforced it.
- **Sneak Attack** is the `once_per=Reset.TURN` rider: dice in the weapon's
  type, so the crit doubling is the engine's.
- **Uncanny Dodge** is the gated reaction: `gate=` its own id and
  `costs=ActionCost.REACTION` on `on_incoming_damage`, so the policy is asked
  with `trigger.damage_estimate` bound (§ w2e) — the damage known before the
  choice, `docs/questions.md` #43 — and the reaction is spent only when it
  halves.

Each declares what it cannot do. The Rage files and the Sneak Attack file
cite debts filed by this task: **#88**, nothing attaches a feature from a
build and `offers()` never offers a feature's Command; **#89**, the contexts
do not carry the attack's ability, its Advantage, or that damage is a hit's;
**#90**, a handler cannot ask who stands near a creature or on which side.

**#89 is why three handlers remember.** Rage needs the attack's ability at
the damage roll, Sneak Attack the roll's Advantage at the hit, Uncanny Dodge
the fact of a hit at the damage. Each reads it from an earlier hook of the
same attack into its own field. Nothing nests between the two hooks of one
attack, so the field is the attack's own. Uncanny Dodge's is the one that
could leak: it is set by any hit, and a refused gate never runs the handler
that would read it. So a second handler, `order=1` on the same hook and
ungated, clears it after every damage event that no `EARLY` handler vetoes;
a veto stops the dispatch before it, leaving the field set — unreachable
while nothing in the tree vetoes `on_incoming_damage`, and gone with #89. Without that a hit the policy
declined to dodge would leave the attacker remembered, and a later
save-for-half from the same attacker could be dodged. `w3f` widening the
contexts removes all three fields.

**Rage is over sixty lines on disk**, both files, against the standing rules'
sixty; counted as code — no imports, docstrings, quoted rules text or
comments — every exemplar file is under it. Most of the
difference is `SOURCE_REF`: Rage has six clauses, and each is quoted whole so
that `w3k` can re-derive every handler from the quote. A rule that counted
the quote would make the longest rules the hardest to cite, which is the
wrong pressure; so the sixty is read as code lines — written so in `CODING_STANDARDS.md`,
DESIGN.md § Failing loudly's linter table, and `ROADMAP.md`'s packet,
standing rules and `w3b` row, which builds the count. `Raging` declares its own `SOURCE_REF`,
the "While active" text, because it is the class whose handlers that text
governs; `Rage`'s quotes the entry and the uses.

**No `expectation` and no `Perturbation` profile.** `w3l` produces the
`expectation` declaration and `w3f` the profile vocabulary (that row's own
text). Declaring either here would be against a shape that does not exist
yet.

**The goldens were written by a separate agent**, given the quoted rules
text and the API, not the implementation's arithmetic (CLAUDE.md § Working
rules). The table columns they need are hand-typed from the XPHB tables,
because `data/` is not in CI.

Sources: `ROADMAP.md` `w3d`, `w3b`, `w3f`, `w3l`, § Standing rules, § The W0
debt register #32, #39, #46, #88, #89, #90; DESIGN.md § Durations, § The
feature-authoring skill, § Failing loudly — layered; XPHB 51, 128, 129;
§ w1c, § w1f, § w1h, § w2e.

## The plan review after w3d

Over `w3n`, `w3m`, `w3a`, `w3c` and `w3d` (PRs #102–#107). The five
questions, then the retro.

### What the plan assumed and what landed

- **No number moved.** `w3n` measured the runner it was written to price:
  its levers took a median 1.10, and the runner still resolves about a fifth
  of the spike's rate (§ w3n). CLAUDE.md already said so; it now also names
  `docs/questions.md` #41, the owner's question of whether the runner gets a
  floor. `w3m` and `w3d` priced themselves inside the tree's own spread.
- **Debt #88 had no owner but this gate**, and it blocks two rows. `w3d`
  built three features nothing can attach from a build, and filed the gap
  for this review to place. `w3l` measures a feature's DPR "with and without
  the feature attached", which needs a build that can attach one, and `w3g`'s
  skill teaches an author how a feature reaches a fight, which today it does
  not. So the gap is its own row, **`w3o`**, queued first: it depends on
  nothing W3 has left (`w2e`, `w2f`, `w3d`), and `w3l` and `w3g` now depend
  on it. Not folded into `w3f`, which is already the widest row in the plan
  and freezes the registry, while this one touches the build loader and
  `offers()`, neither of them registry.
- **`w3f`'s Produces cell omitted the exemplar files** its own text changes:
  it gives Rage and Uncanny Dodge their profiles, and § w3d says widening the
  contexts (#89) removes the three fields the exemplars remember. Both edit
  `features/classes/`, now named in the cell.
- **DESIGN.md, CLAUDE.md, `CODING_STANDARDS.md` and the task packet wrote
  `NEEDS_HOOK` as one string**; `w3d` made it a tuple, one entry per clause,
  matching `conditions/` (§ w1h, § w3d). The code is right and the four
  texts were not: an author following the packet would have written a string
  the base class annotates as a tuple. All four now write the tuple.
- **No seam is uncut.** The `Perturbation` vocabulary is still `w3f`'s and
  `w3g`'s; `w3o` is what lets `w3l` validate a profile against a running
  fight rather than a golden.

The open rows the round cap left — #87 and #91 — stay with the M2 / W3
milestone review, which owns them.

### Retro

- **A quoted clause neither implemented nor declared cost two of PR #107's
  four rounds**: the 10-minute limit (fixed) and the Heavy armour ending
  (debt #91). It is a judgement rule — which handler a sentence maps to is
  not mechanical — so it is a line in `CODING_STANDARDS.md` § Evidence a
  feature PR must carry, not a check; `w3k`'s reviewer pass is the agent that
  reads quotes clause by clause.
- **The `NEEDS_HOOK` shape** above is the retro's too: the steering texts
  disagreed with the base class, which is a no-op instruction at best.
- Nothing else. PR #105's docstring round and PR #106's comment rounds were
  the existing rules applied, and the navigation table already carried every
  module these tasks added; it gains § w3m on the `apl/` row.

### Follow-up (PR #108)

Two watchdog firings ran this gate at once; #109 merged first, and #108
carries only what it found that #109 did not.

- **Debt #92**: a gated handler cannot read its entry's `with:` parameters.
  `w3d` built `Param` and left how a gated handler reads one to the first
  feature that takes one (§ w3d, `Param`); that feature is in W4, after the
  freeze, and reaching the value is a `hooks/dispatch.py` question, since
  `Gate` answers yes or no. `w3m` met the same question for the opportunity
  attack and asked the policy from the handler (§ w3m). Owned by `w3f`, via
  `w3e`, whose pass decides which pattern is general.
- **`w3l`'s Produces cell** named `tests/statistical/` only; its done-when
  adds the `expectation` declaration to `features/base.py` and to the three
  exemplars, now named.
- **The register's tally** had not counted `w3d`'s four rows; it now does,
  with #92.
- **`SOURCE_REF`** is written in the case the code declares in DESIGN.md,
  CLAUDE.md, `CODING_STANDARDS.md` and `ROADMAP.md`.
- **Retro:** #107 re-read the sixty-line rule in three plan documents inside
  its own diff, and the reviewer contested it to the cap (#91). `/next-task`
  step 3 now says a rule the code turns out to need changed is a late spec
  gap, taken through step 2's spec PR.

## w3o — a build's features reach the fight

Debt #88, placed by the plan review after `w3d`. The row is the contract;
this is why it is shaped as it is.

**The row's Produces cell omits `features/`, and its done-when needs it.**
"A build that has Rage enters it through its APL entry" needs a feature to
say which Commands it offers and which ids it gives an APL (`Feature.COMMANDS`,
`commands()`, `provides()` in `features/base.py`) and Rage to say it
(`rage.py`); "refused at load" for a level needs `Feature.LEVEL`. This is an
architect task over the feature interface, not a content batch, so
`CODING_STANDARDS.md` § Boundaries' "content never touches the engine" —
which stops a feature reaching into `engine/` instead of declaring
`NEEDS_HOOK` — is not what an edit to both here is.

### Named in the file, not derived from the class

A build lists its features by id under `features:`, attached in the order
written, which is what DESIGN.md § Ordering makes the last tiebreak of
dispatch. Deriving them from the class and level was rejected: three
features exist, so a derived list would be a different list on every W4
merge, and `rogue_l3.yaml` would have gained Sneak Attack and changed every
number it reports — the row's done-when asks the opposite. `w3l`'s with-and-
without measurement needs the list to be the build's to change, too: it
attaches and detaches a feature by writing `features:` (and the APL entry
that takes it) on the spec it loads, as the paired test does.

An id is checked at load against `FEATURE_REGISTRY` once
`import_features()` has imported every module under `features/`
(`TEMPLATE` excepted, as its id is a placeholder): unknown with the closest
name, named twice, written for another class or subclass, or above the
build's level. That last needed `LEVEL` on `Feature`; Uncanny Dodge is the
one exemplar not had at level 1.

**Attaching Rage from a build falsified one of its declarations.** § w3d
left Heavy armor unasked because a Barbarian has no Heavy armor training;
a build can give it one (Heavily Armored), so `EnterRage` now refuses to
enter a Rage in armour of the heavy shape, which natural armour shares — the
declared loss. Donning it mid-Rage stays debt #91's.

### What a feature provides

`Feature.provides()` is the set of APL ids a feature gives a build: its
`COMMANDS` and the gate of each handler. The build's union is the `actions`
its APL is compiled with, so an entry no attached feature provides fails at
load as an unknown action, with the closest id — the reserved `best_scored`
is exempt because `Apl` always knows it. An override reaches a build through
`with_apl()`, whose list was compiled elsewhere against some vocabulary, so
it is checked again with `unprovided()`.

`COMMANDS` is declared beside `commands()` rather than read off it: the
vocabulary is needed at load, before there is a creature to construct a
Command for.

### `offers()`

The Commands of each `Feature` attached to the actor, in attachment order,
join the candidates after the dummy's `Routine` and are filtered by
`is_legal()` like the rest. Found through `dispatcher.sources()`, so a
feature attached any other way is offered the same; a creature with none
pays one walk over its sources per offer. Priced on the spike and `bench`'s
runner, alternating with the milestone branch three times each in one
container: the runner's ratios were 0.99, 1.12 and 1.00, the spike's 0.96,
1.01 and 1.24 — inside the container's spread. With no `features:`
nothing else moves: `fighter_gwm_l5.yaml`, `rogue_l3.yaml` and the two
together gave byte-identical per-seed results to the milestone branch over
500 seeds each.

### The tables travel with the catalogue

A feature reads its scaling numbers from the tables it is constructed with
(§ w3d), so `Catalogue` carries `class_tables()` and `Build` hands them on.
The runner pickles the catalogue to its workers, and a `ClassTable`'s
columns are a mapping proxy, which does not pickle; `ClassTable.__reduce__`
sends them as a dict, as `DummySpec` does its saves (§ w2g).

Sources: `ROADMAP.md` `w3o`, `w3l`, § The W0 debt register #88; DESIGN.md
§ Ordering, § Failing loudly — layered; § w2e, § w2f, § w2g, § w3d.

## w3h — the interaction matrix, v1

The row is the contract; this is why the matrix is shaped as it is.

### What v1 can combine

DESIGN.md § Failing loudly — layered names its combos from features that do
not exist yet (GWM, Cleave, Vex, Divine Smite) and no weapon mastery is in
the engine. v1 combines what does: Rage, Sneak Attack and Uncanny Dodge
(§ w3d), the conditions (§ w1h), the resolution order (§ w1e), save-for-half
(§ w1g) and dying (§ w1j). The shapes the missing features would take are
stood in for by test-local sources in `tests/interaction_fixtures.py`, one
per shape a contribution can have — a dice rider on `on_hit` (`Flaming`), a
flat rider on `on_damage_roll` (`Searing`), damage on a miss (`Graze`), and
each defence — so the matrix pins the engine's arithmetic over every shape
now, and a W4 batch adds its real combos beside them. The Brute reads the
Barbarian and Rogue columns both at level 5, which no real multiclass does,
so that Rage Damage and Sneak Attack can meet on one hit; the matrix asserts
how contributions combine, not what a level grants.

### Who keeps it

DESIGN.md says a human, not batch agents. The human reviews at the end, so the
loop writes it outside any feature batch and no feature author edits it
(`docs/questions.md` #45). Each expected number is worked by hand in the
comment above its assertion, from the rules text the file's docstring cites;
none was read off the engine. All but one matched on the first run. The
exception was the author's: 11 damage at 0 hit points on a 10-hit-point
character kills it outright (XPHB "Damage at 0 Hit Points"), which the engine
had right, and it is now a case of its own.

### Clauses the engine cannot write are strict xfails

Paralyzed's and Unconscious's automatic Critical Hit and Prone's
Disadvantage at range are debt #40, and so is any melee hit on a creature at
0 hit points: the cases that count death-save failures take theirs from
damage no attack dealt, or from a natural 20, which the rules and the
approximation agree on. A matrix that asserted today's numbers would pin the
approximation; one that left them out would let #40's fix land unexamined.
They are `xfail(strict=True, raises=AssertionError)`: they fail on the
assertion today, and go red the moment the fix makes them pass, which is when
they become plain cases. They draw from a bare `ScriptedRng`, not
`scripted_rng`, because the approximation leaves faces unspent and the
fixture would turn that into a teardown error instead of the expected
failure.

### The fixtures moved to `tests/conftest.py`

`scripted_rng` and `strike` (§ w3a) serve both directories. A second
`conftest.py` under `tests/interaction/` would be a second module named
`conftest` to `mypy .`, which refuses duplicates, so the one conftest moved up
a level and `test_no_golden_draws_seeded_dice` now covers both directories.

Sources: `ROADMAP.md` `w3h`, § The W0 debt register #40; DESIGN.md § Failing
loudly — layered; § w1e, § w1f, § w1g, § w1h, § w1j, § w3a, § w3d.

## The `w3k` spec correction — the canary is six numbered rows later

`w3k`'s done-when ran the reviewer pass against `w3j`, and the queue puts
`w3j` six numbered rows after it, behind `w3e`, `w3f`, a gate, `w3g`, `w3b`
and `w3l` (§ The M1 / W2 milestone review, Upcoming rows). The row could not
be done when it was taken. Moving `w3k` later is refused: `w3g`'s skill and
the packet's standing rule 4 name the pass, and the canary is where it is
meant to be used, not built.

So the row splits by what exists. `w3k` builds the pass and runs it on the
three `w3d` exemplars, the only goldens with a quoted `SOURCE_REF`; that shows
it runs, not that it earns its place, because the exemplars were already
reviewed for four rounds (PR #107; § The plan review after w3d, Retro). The
verdict the row asked for — a real discrepancy found, or the pass cut — needs
a batch nobody has reviewed yet, so it moves to `w3j`'s done-when, where the
batch is accepted only after the pass, and `w3j` depends on `w3k`.

Sources: `ROADMAP.md` `w3k`, `w3j`; DESIGN.md § Failing loudly — layered (the
reviewer pass); § w3d.

## w3i — the benchmark regression gate

The row is the contract (DESIGN.md § The benchmark gate); this is why the
runner in `tests/bench/gate.py` is shaped as it is.

### What is held, and against what

The gate holds the ratio of the spike's rate to a pure-Python kernel's, both
timed in the same process, against the ratio committed in
`tests/bench/gate_reference.json`. Only ratios travel between machines (§ w2i),
and a ratio to a same-run kernel is the one form of the spike's number that a
slow or busy runner scales on both sides. The kernel imports nothing from
`dndsim`, so no change under test can move it; it is shaped like the spike's
own work — method calls on slotted objects, small tuples, dict lookups — so a
runner that is slower at that kind of work is slower on both sides.

The two are timed **in alternation**, kernel then spike, once per repeat, and
the gate takes the median of the per-repeat ratios rather than the ratio of two
medians: a burst of load on a shared runner then lands inside one pair, not on
one side of every pair. The spike runs its default configuration, with the
enemies' opportunity attacks and the walk, because that covers more of the
engine than the `--no-provoking` fight `BUDGET_PER_SECOND` is quoted on; the
gate is about regressions, not the budget.

### Sizing

A thousand encounters a repeat is § w0i's floor. The kernel's 5,000,000
rounds take about a second, near one spike repeat. At 120,000 rounds (a 25 ms
kernel) three consecutive gate runs on one container returned medians 7%
apart, which leaves a 10% gate no room; at 5,000,000 they were 2.2% apart
(0.00264, 0.00265, 0.00259), which was the first reference's provenance; `w3x`
re-recorded it (§ w3x, The benchmark gate). A run takes about twenty seconds.

### The witness

`witness()` fails a run whose spike did not resolve thirty attacks an
encounter, whose kernel did not return its recorded checksum, or in which any
of the twelve hero handlers that apply in a fair fight never applied, read
off the dispatcher's `applied` counters. `MUST_APPLY` is the one list of them, and `tests/bench/test_spike.py` asserts the same one.
That is § w0i's first lesson: the cheapest speed-up is a rider that stopped
firing, and a gate reading only the rate would pass it.

### Proving it can fire

`test_a_deliberate_slowdown_fails_the_gate` measures the spike unslowed,
then again with half an attack's worth of kernel added to every turn attack,
sized in kernel rounds from that unslowed run, and asserts the gate fails the
slowed run against the unslowed one while the witness still passes. Both turn
attack sites go through the patched call, so the rate falls to two thirds.
Judging it against the same run, not the committed reference, keeps the proof
true on a runner whose ratio sits well above the reference; sizing it from the
reference would not.

### The CI job is the owner's

A job is a `.github/workflows/` edit, which the loop never commits
(`docs/workflow.md` § Merge authority). It is drafted as a pull request into
`main` with the step `continue-on-error`, tracked but not blocking, and it
writes each run's ratio to the job summary. The reference was measured on the
container that wrote this, not on a GitHub runner, and the ratio is a property
of the CPU as well as of the code; the first CI runs therefore say what the
reference should be on CI, and the blocking switch waits until they have
(`docs/questions.md` #46). Until it is re-measured there, the gate test on
unchanged code can fail on a runner whose ratio sits more than 10% under this
one; that is the variance the row keeps the step non-blocking for. When a change is accepted that costs time on
purpose, the reference is re-measured and re-committed in the same change,
with its provenance; a reference lowered to make a red run green is the quiet
budget revision § w0i forbids.

Sources: `ROADMAP.md` `w3i`; DESIGN.md § The benchmark gate; § w0i, § w2i.

## w3k — the reviewer pass

The row is the contract (DESIGN.md § Failing loudly — layered, 3); this is
why `.claude/skills/feature-review/` is shaped as it is, and what its first
run found.

### Blinding is a script, not an instruction

A deriver told not to read the author's arithmetic reads it: the comment sits
on the line above the assertion it would have to skip. So the orchestrator
hands the deriver a copy of the golden with every comment and docstring
removed and every expected value replaced by `EXPECTED_<n>` (`blind.py`), and
keeps the key. What it masks is listed once, in `blind.py`'s docstring; the
reasons are the traps commented in its code. The first cut left the Rages
column visible in the `parametrize` decorator above the assertion that
compares against it, and PR #116's reviews found one more shape of the same
leak each round. Two of its rules are not obvious. A name a test also reads
as an input (`dummy(hp)`) stays visible, or the deriver could not settle that
test. An `assert` with nothing masked is masked whole, because `assert not x`
gives its answer away as surely as `== 5`. The script is in the skill, not in `tools/`: nothing in
`dndsim` calls it. `tests/contract/test_feature_review.py` holds it to every
golden in the tree.

### The coverage limit

Masking a number anywhere Python can hide it is open-ended: PR #116's review
loop found a new shape on every round for six days (a helper's argument, a
`yield` fixture, a comprehension's filter). The owner ruled on 2026-12-20 that
the loop resolves this itself rather than chase shapes. So `blind.py` covers
the shapes listed in its docstring, and `leaks()` refuses the commonest
uncovered ones: a comparison in an `assert` that still has a number written out
as an operand, and a `parametrize` it cannot mask (on a class, or with cases
read from a name). The refusal is a backstop, not a proof. No check separates
an input number from an expected one in general: `3.5 * n` inside an expected
operand passes both the masking and the refusal. A golden is therefore held to
the covered shapes, and a reviewer's finding of a further uncovered shape goes
under debt #94, not into another round of this script.

### What the deriver may read

The quote and the declarations, verbatim, and the engine and harness — but no
file that holds authored content's handlers, in `features/` or `spells/`. A
deriver that reads the handler derives the handler, and a golden that agrees
with a wrong handler is the failure the pass exists for.
The engine stays readable because the order a scripted roll is consumed in,
and a fixture's numbers, are code facts no rules text holds. The declarations
go with the quote because a value an `APPROXIMATED` entry changes is right
for the code and wrong for the book, and is not a finding.

### One deriver per feature, the orchestrator compares

Several features in one deriver let one feature's working leak into the
next's. Comparing is the orchestrator's, who alone holds the key; on a
disagreement it re-derives that value with both workings side by side, so a
deriver's mistake is counted and not reported as the author's. The clause
check — every clause of the quote implemented or declared — is the
orchestrator's too, because it needs the handlers the deriver may not see;
its checklist is `CODING_STANDARDS.md` § Evidence a feature PR must carry,
cited rather than copied.

### The run on the three `w3d` exemplars

| Feature | Goldens | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|---|
| Rage, `Raging` | `test_rage.py` | 35 | 35 | 0 | 0 | 0 |
| Sneak Attack | `test_sneak_attack.py` | 20 | 20 | 1 (the engine) | 0 | 0 |
| Uncanny Dodge | `test_uncanny_dodge.py` | 22 | 22 | 0 | 0 | 0 |

Rage's count includes the ten `parametrize` cases, re-derived with the
decorator masked after the first run had seen them. Every value agreed with
the code. **One discrepancy is with the book**: the
Sneak Attack golden's two Greatsword strikes are made by a Strength 10 Rogue,
and XPHB "Heavy" gives that attack Disadvantage, which with the test's
Advantage leaves one d20; the scripts roll two and hit. The engine never
applies the property, so the golden is right about the code and the code is
wrong about the rules. It is not the feature's, and it does not change what
the two tests check (no Sneak Attack on a non-Finesse weapon, and the turn's
use not spent), so it is filed rather than fixed here — debt #93, with the
engine change that owns it. The derivers also checked the hand-typed class
tables (Rages, Rage Damage, Sneak Attack) against the XPHB tables: all match.

The derivers' workings: [`docs/reviewer-pass/w3k.md`](reviewer-pass/w3k.md).

The Rage deriver called one value thin, and got it right: a second Bonus
Action while raging, on the same turn, extends and spends no use. The quote
allows the extension only "on your next turn"; refreshing earlier re-resolves
the same deadline, so nothing changes (§ w3d, `EnterRage`).

The clause check found what was already known — "ends early if you don Heavy
armor" is debt #91 — and one oddity the other way: `Raging` declares "No
Concentration or Spells" as `APPROXIMATED`, a clause its `SOURCE_REF` does not
quote. A declaration of an unquoted clause is harmless but uncheckable; the
quote should carry the sentence, or the entry go.

This shows the pass runs and can find something the four-round review of
PR #107 did not; whether it earns its place is `w3j`'s to settle, on a batch
nobody has reviewed (§ The `w3k` spec correction).

Sources: `ROADMAP.md` `w3k`, `w3j`, § The W0 debt register #91, #93; DESIGN.md
§ Failing loudly — layered; XPHB 51, 128, 129, "Heavy"; § w3d.

## w3e — the paper pass

The row is the contract; the result is
[`feature-hook-map.md`](feature-hook-map.md). This is how it was made, and what
it settles for `w3f`.

### How it was classified

Seven read-only agents classified disjoint batches against one guide: the hook
list, what a handler and a Command can reach today, and a closed list of gap
codes: the debt register's, written `#n`, and named ones the loop foresaw.
Each read the imported rules text, not its memory of 2014. The loop then
triaged every row, gap or not, in place of the row's "human-triaged" (`docs/workflow.md`: the human reviews the finished
product). The triage merged the duplicate codes the agents added, added
`RIDER`, and with PR #117's review changed what the batches had wrong for one
reason — the guide did not say it, so each agent guessed:

- **A save-ends effect's repeat save is `RepeatSave`** (§ w1g, § w2c), not a
  handler's follow-up. Six rows dropped.
- **A Resistance or a condition immunity is a handler**, not a fact the build
  settles: `on_incoming_damage`, and an `EARLY` veto on `on_effect_applied` as
  `conditions/petrified.py` writes it. Seven rows moved.
- **A creature can be kept from its own Opportunity Attacks today**: each
  watcher is dispatched to on its own, so an `EARLY` veto from an effect on it
  stops only its own (`engine/triggers.py`). One agent had it as a gap and
  another as expressible.
- **An Unarmed Strike is told by its weapon**, `UNARMED_STRIKE`; the guide let
  `weapon=None` be read as one.
- **What is on another creature can be ended or spent from its source**: the
  source holds the `Creature`, as `Grappling` does (`actions/unarmed.py`).
- **Recording a halving needs no late band**: `ctx.halve()` is applied in
  `engine/damage.py`'s order whenever it is recorded.

`w3g`'s skill should say all six.

### The numbers

They are in the map's opening and its § Gaps, where a test holds them to the
rows; none is copied here.

- **The count is well past the plan's ~400.** That figure is the non-spell
  class content after the wrappers are dropped; the map also holds the eight
  masteries and the species traits, and every level to 20 where W4 builds to
  12. No plan number is changed here: the ⏸ review after `w3f` re-sizes the
  batches.
- **Most features have a gap, but the gaps are not spread evenly**: `FOLLOW`,
  `#90` and `#92` lead, and many codes serve one feature. `w3f` is budgeted
  against the codes, not the rows.

### What it settles

- **#92: the gate returns the entry.** `w3m`'s pattern, asking the policy from
  the handler, was for one Command choosing among its own options. The
  features that need the choice sit on many hooks (the map's `#92` rows), and a rider asking the
  policy itself on each would write the gate a second time.
- **#31: keep the veto, show no incumbent.** Every feature on
  `on_effect_applied` is there to refuse an effect, which is what firing first
  buys; none asks what was already held.
- **#43: accept the loss.** No feature turns on the second source of a
  condition. (Since § w4i nothing is lost.)
- **#16 moves from `w5a` to `w3f`.** Barbarian, Fighter, Monk and
  Rogue all have features that last one minute or ten (the map's `DUR` rows),
  so W4 needs it before W5 starts.
- **`FOLLOW` is the largest gap and has no debt row of its own until #95.** A
  handler has neither dice nor a `World`, so it cannot force the save that
  half the hit riders are made of. A queue drained after the event, as
  `apply_effect()` is, is the obvious shape; choosing it is `w3f`'s.
- **`RIDER` was not a code the guide had.** Six Barbarian class and subclass
  features turn on the moment "you activate your Rage", and today each would have to be
  written into `Rage`'s own Command.

#38 and #44 come from conditions, and no feature needs either. **The pass does not cover spells**: the 212 are
W5's, and what it says of the cast contexts is only what class features ask.

### What is checked

`tests/contract/test_feature_hook_map.py` holds the map to the registry (a
hook's name and scope, a gap's kind and its count, the opening's totals), so a hook `w3f` adds or
renames shows up here. That every feature has a row is asked of the data, in
`tests/content/test_dataset.py`, which CI does not run (debt #77).

Sources: `ROADMAP.md` `w3e`, `w3f`, § The W0 debt register #16, #31, #38, #43,
#44, #90, #92, #95, #96; DESIGN.md § Content inventory, § Biggest risks, 5;
§ w3d, § w3m.

## The `w3f` spec correction — one row per kind of gap

`w3f` was written when two gaps were known. The paper pass gave it 37 codes
(`docs/feature-hook-map.md` § Gaps), nineteen register rows of their own beside
#95, the `Perturbation` vocabulary and the freeze. Read against the code, that is
most of `hooks/`, `engine/` and `creatures/` and several designs nobody has
chosen yet (the follow-up queue, the reroll, the rider on a Command), in one
diff that no review could cover and no pair of spike runs could attribute
(`ROADMAP.md` § Sequencing principles, 9 and 10).

### How it is cut

By what a handler is given, since codes that share a mutator or a view share a
design: `w3p` the other creature, `w3q` the event's own facts, `w3r` the rolled
d20, `w3s` the damage bag, `w3t` follow-ups, `w3u` the policy and Commands,
`w3v` duration and movement, `w3w` the new hooks. `w3f` keeps its id for the
freeze and the vocabulary, because that is what every row that depends on it
waits for.

- **In series.** Each edits `hooks/contexts.py` or `hooks/definitions.py`, and
  each is priced against the milestone branch, which two open at once would
  move under each other.
- **Reads before writes, new hooks last.** `w3q`'s distance is `w3p`'s; a
  follow-up's save needs `w3q`'s cause and its damage `w3s`'s bag; and the
  `OBSERVER` hooks of `w3w` hand out the mutators `w3r` and `w3s` build, so
  registering them first would mean widening them twice. The one exception is
  `w3r`'s: an ability check has no hook after its roll, so `D20` has nothing to
  land on for checks until that row registers one.
- **#40 is not split**, though its distance could come from `w3p` alone: its
  register row says why either half without the other buys nothing.

### What the row had wrong

- **`engine/saves.py`, `engine/d20.py`, `engine/healing.py`, `creatures/creature.py`,
  `creatures/resources.py`, `actions/` and `builds/loader.py` were not in its
  Produces cell**, which said "the engine files #95's codes need".
- **`ABSORB` adds a step to the damage order**, which DESIGN.md and
  CLAUDE.md both state, so the row that builds it edits all three.
- **The CI guard is a test.** A new job would be a `.github/workflows/` edit,
  which the loop never commits (`docs/workflow.md` § Merge authority).
- **The files a change drags with it are said once**, above the W3 table:
  generated docs, tests, the trace renderer and the spike's stand-ins. Listing
  them per row is what three review rounds of this correction each found one
  short of.
- **#93 had no clause in it**, only the register's owner cell.

### The cost to the plan

Eight rows and two gates more, and W3 goes from about 25 nominal days to 33 at
one a row. That is not new work: it is what the one row hid. A code that proves
too dear in its row goes to `declare` in the map with its reason, which is a
decision that row may take and `w3f` checks.

`tests/contract/test_feature_hook_map.py` now holds each code that goes to a task
to that task's row, so a code cannot be dropped between the two documents.

Sources: `ROADMAP.md` `w3f`, `w3p`–`w3w`, § The W0 debt register; § w3e;
`docs/feature-hook-map.md` § Gaps.

## w3p — who is where, and who sees whom

Debts #21, #39 and #90, and the map's `COMBATANT`. The row is the contract;
this is why the answers sit where they do.

**The row's Produces cell omitted `rules/enums.py`**, where a creature type's
name has to live; the row is corrected in the same diff, since nothing about
the task changes with it.

### Asked of the creature, answered by the encounter

A handler holds a `Combatant` and never a `World`, so the questions are methods
of `Combatant` and `Creature` passes them to its store's `Roster`, the one way
it already had to reach its encounter (§ w2c). `Roster` grew the four
answers only an encounter has: `allied()`, `near()`, `in_line_of_sight()` and
`has_taken_turn()`. Distance, size, type, AC and conditions are the creature's
own and need no encounter.

- **`position` is on the view**, because `distance_to(other)` takes another
  `Combatant` and has to read where it stands. It is the geometry's `Cell`, not
  `hooks/contexts.py`'s protocol of the same name, so it can be handed straight
  to `distance_ft()`.
- **A creature in no encounter has neither allies nor enemies.** `allied()` is
  `None` for it, and both questions read that as no. So a raging creature
  attacking outside an encounter does not extend its Rage; the runner always
  seats both.
- **`within()` returns every side and leaves the dead out**, and never the
  creature asked about. The caller filters by side, because Sneak Attack asks
  about the *target's* neighbours and the *Rogue's* allies.
- **`conditions` includes what a condition brings with it.** Paralyzed's class
  extends Incapacitated's, so `Effect.CONDITIONS` collects `CONDITION` down the
  hierarchy once per class, and Sneak Attack's "doesn't have the Incapacitated
  condition" needs no list of the four that carry it. `CONDITION` keeps its
  meaning: gaining and losing a condition is announced for the one named.
- **`has_taken_turn` is true from the start of the turn** (`docs/questions.md`
  #48), and kept by the `World`, so leaving the encounter forgets it.

### Sight

`can_see()` is false when an `opaque` square stands between, when the viewer
is Blinded, or when the other creature is Invisible, unless a sense reaches it.

- **Two senses, by what they get past.** `blindsight_ft` gets past Blinded
  and Invisible, `sees_invisible_ft` (Truesight, See Invisibility) past Invisible
  alone. A permanent one is set on the creature, as `crit_threshold` is; one
  that ends is a property of its `Effect`, as `speed_change_ft` is. A single
  place was rejected: an effect writing the creature's number would have to put
  back whatever it found, and two of them ending out of order would not.
- **Darkvision is not a sense here**: light is not modelled (the map's `LIGHT`).
- **`World.opaque` is empty in every fight the runner builds**, the field being
  open (DESIGN.md, Positioning). It is there because line of sight is part of
  the question; footprints see each other if any two of their squares do.
- **Blinded's own two clauses do not ask.** The glossary gives them to a Blinded
  creature without exception, so one with Blindsight still attacks with
  Disadvantage. The general rule for unseen attackers and targets is not
  written: Blinded and Invisible carry it, and only an opaque square would tell
  the two apart.
- **Frightened asks `can_see()`**, not the bare line (`docs/questions.md` #47).
- **Invisible refuses what must see it.** An effect says so with
  `REQUIRES_SIGHT`, and Invisible vetoes it at `on_effect_applied` when its
  caster cannot see the owner. A spell that only deals damage applies no effect
  and asks `can_see()` of its target when it is cast, which is `w5a`'s. An
  effect already held when its holder turns Invisible was declared, and #49
  widened to it, until § w3v: the switch is the same, but follows what the caster can see
  rather than how long an immunity lasts.
- **The Opportunity Attack is gated at the offer** (#21), in
  `MovementWatch.leaving()`, on the square being left: a watcher that cannot see
  the mover is offered nothing and keeps its Reaction. The watcher still counts
  as left, so the same move does not come back to it.

### Creature type

`StatBlock.creature_type` defaults to Humanoid, which every XPHB species is, and
the dummy has a knob for the rest.

### What it cost

One `can_see()` per opportunity-attack offer, and nothing on a melee attack.
Over 300 of the spike's encounters under cProfile (seed 1, 9,000 resolutions)
the calls go from 5,304,630 to 5,354,132 in the default configuration (+0.9%:
2,640 offers, 0.018 s cumulative of `leaving()`'s 0.40 s) and from 3,049,632 to
3,050,620 under `--no-provoking`, which offers none. Six pairs alternated with
the milestone branch on one container gave median rate ratios of 1.10 and 1.02,
against pairs running from 0.98 to 1.23 and from 0.77 to 1.10: noise, and no
sign of a cost.

### Found on the way

The tests were written by a separate agent from the quoted rules. It found that
a Shove or a Grapple never fires `on_forced_save`, so neither extends a Rage.
`actions/unarmed.py` is not this row's and the fault is older than it, so it is
debt #98, `w3q`'s.

Sources: `ROADMAP.md` `w3p`, § Sequencing principles, 10;
`docs/feature-hook-map.md` § Gaps; XPHB Rules Glossary "Blindsight",
"Invisible", "Frightened", "Truesight", "Creature Type"; "Combat" ->
Opportunity Attacks, Ranged Attacks in Close Combat; § w1d, § w1h, § w2c,
§ w2f2, § w3d, § w3e.

## w3q — what an attack, a save or a check is

Debts #40, #89, #93 and #98, and the map's `WEAPON`, `MASTERY` and `SAVEWHY`.
The row is the contract; this is why the facts sit where they do.

**The row's Produces cell omitted three files** the clauses need:
`creatures/stats.py` and `creatures/creature.py` for the grip, and
`rules/constants.py` for Heavy's 13. Corrected in the same diff, since nothing
about the task changes with it.

### The declaration is the record

Every later context of an attack carries `attack`, the `AttackDeclaredContext`
it was declared on, closed by then. So one fact has one spelling
(`ctx.attack.ability`, on the hit as on the damage) and a fact added to the
declaration reaches all six without touching them.

- **Copying the facts onto each context was rejected.** It is about ten
  setters on each of six contexts for every attack, on the hot path, to answer
  questions most attacks never ask.
- **Its mutators raise `PhaseError`** from there on, since the declaration's
  frame is closed; no read-only view was needed.
- **It is safe under pooling** because it lives exactly as long as the contexts
  that carry it: a pool serves one attack at a time, and a nested attack has a
  pool, so a declaration, of its own (§ w1f, § w2c2).
- **`AttackRollContext` lost `had_advantage` and `had_disadvantage`.** Kept, they
  would be a second spelling, on one context of the six.
- **`distance_ft`, `thrown` and `masteries` are computed when asked.** Nothing
  moves either creature between the declaration and the end of its attack: a
  push is an effect of the hit, and `w3t` drains follow-ups after the event.

`IncomingDamageContext` has `attack` and `is_hit`, not `is_hit` alone. Damage on a miss
(Graze) was dealt by an attack and is not a hit's; Uncanny Dodge says "hits
you", so it now lets that damage through and keeps its Reaction.

### A forced critical is declared, not turned

`make_critical()` is on the declaration: "if this hits, it is a Critical Hit".
On `on_hit_taken`, where the hit is known, it would come after the attacker's
`on_hit` handlers had read `is_critical` and after the policy had been told
`trigger.crit`, so a smite held for a critical would miss the one Paralyzed
gives. Every feature the map lists under #40 that is about criticals knows it
before the roll, save Stroke of Luck, which turns the roll itself into a 20 and
is `w3r`'s. It decides nothing about whether the attack hits, like the
threshold beside it (§ w1f).

- **Prone's two arms and the two automatic criticals** ask `distance_ft <= 5`.
  Unconscious, which is also Prone, is attacked from range with both Advantage
  and Disadvantage: one d20.
- **An attack within 5 feet on a character at 0 hit points is now a Critical
  Hit**, so two failed death saves. That is Unconscious's clause doing what it
  says, and the last strict xfail of § w3h's three.

### Heavy

The Disadvantage reads the ability *score*, Strength for a Melee weapon and
Dexterity for a Ranged one, whatever ability the attack is made with. The
spike's enemies swing a maul at Strength 12, so they go to 13: the same +1, and
the benchmark's workload stays what it was.

### The facts of `WEAPON`

- **`ranged` is the attack's, not the weapon's.** A Thrown melee weapon makes a
  ranged attack out of reach and a melee one within it (§ w2f2), and the
  pipeline had already decided which.
- **The Command says what it is part of**: `OPPORTUNITY` and `LIGHT` on the
  class, and `attack_action`, which is `ATTACKS` unless the Command sets it
  (§ w3u), rather than reading `COST`. A Flurry of Blows is a Bonus Action and no
  Light attack, and Nick makes the Light attack part of the Attack action. A dummy's `Routine` is none of the three.
- **`spell` is the spell, not a flag**, since Repelling Blast asks which cantrip.
- **The grip is `Weapon.two_handed`**, off the die a Versatile weapon is held
  with (§ w2k), which `hands_for()` already derived.

### Masteries

`masteries` is a set: the weapon's own, or what the latest `swap_mastery()` put
in its place, beside everything `add_mastery()` added. Whether the wielder may
use a mastery is `w4a`'s question, as it is for the weapon's own.

### What a save is against

`Against` names the effect, the conditions and the spell, all three because the
features ask three different things: Fey Ancestry about a condition, Spell
Resistance about any spell, Heightened Spell about this one.

- **`conditions` is what succeeding avoids or ends**, those a condition brings
  included (§ w3p), so a repeat save against Paralyzed is one against
  Incapacitated too.
- **A repeat save's is derived** from the effect it would end, so no author
  writes it twice; `RepeatSave.spell` is there because an effect does not
  record its spell until `w5a` (the map's `DISPEL`).
- **The default names nothing**, and so do the Medicine check that stabilises,
  a death save and a concentration check. No XPHB feature asks what those are
  against.

### Shove and Grapple force their save

Through `force_save()`, so `on_forced_save` fires and a Rage is extended (#98).
The escape DC is the save's as it was rolled against, a handler's bonus
included: XPHB "Unarmed Strike" gives the two one number.

### What it cost

Over 300 of the spike's encounters under cProfile (seed 1, 9,000 resolutions)
the calls go from 2,770,486 to 2,872,735 under `--no-provoking` (+3.7%) and from
4,855,166 to 4,981,508 in the default configuration (+2.6%). The fight is the
same one: both sides end on the same hit points and the generator on the same
next die. Per attack the additions are clearing the declaration's two new
ledgers (four calls), asking whether the weapon is Heavy and the wielder strong
enough (four, two of them the enum's hash), and asking whether the critical was
declared (two, on every roll below the threshold); the rebinding is a few setters. Six pairs of
1,000 encounters, alternated with the milestone branch on one container, gave
median rate ratios of 1.00 (pairs from 0.84 to 1.06) and 0.98 (0.86 to 1.06):
a cost of a few percent at most, below what the pairs can resolve. If it has
to come back, the ledgers are the piece to take: one shared by both claims is
cleared once.

Sources: `ROADMAP.md` `w3q`, § Sequencing principles, 10;
`docs/feature-hook-map.md` § Gaps; XPHB Rules Glossary "Paralyzed", "Prone",
"Unconscious", "Unarmed Strike"; "Equipment" -> Weapon Properties, Heavy;
§ w1f, § w2c2, § w2f2, § w2k, § w3d, § w3h, § w3p.

## The `w3r` spec correction — the files its clauses reach

`w3r`'s Produces cell named the contexts and the engine and omitted four places
its done-when has to change. Nothing about the task changes with them.

- **`rules/enums.py`**: "a check says which sense it needs" and "its result can
  change the fraction" each need a closed set of names, and rules vocabulary
  lives there (`DESIGN.md`).
- **`rules/constants.py`**: removing one source of Disadvantage means naming it.
  The features that do (Crossbow Expert, Sharpshooter, Spell Sniper) remove
  close combat or long range, and both are strings in `engine/attack.py`, which
  a feature may not import. The engine's other reasons, Heavy there and
  Surprised in `engine/turn.py`, stay where they are: the map has no feature
  that removes either.
- **`actions/`**: `actions/unarmed.py` compares a check's total to the DC
  itself, which a check made to fail would get past, and `actions/routine.py`
  is the one caller that halves damage on a save.
- **`creatures/dummy.py`**: Legendary Resistance reads the save's result, and
  must read the one other handlers have changed.

Sources: `ROADMAP.md` `w3r`; `docs/workflow.md` § When the spec is wrong.

## w3r — a d20 already rolled

Debts #37 and #38, and the map's `D20`, `ADV` and `HALFSAVE`. The row is the
contract; this is why the answers have the shape they do.

### One roll, handed on

`D20Roll` is the die itself, and `ctx.roll` is the same object at every hook of
its test: before the throw, on the resolved context, and on an attack's roll,
miss and hit. That is the row's "one mutator shape on all of them", and a floor
set before the throw is still there after it and after a later reroll.

- **A change takes effect when it is made.** The alternative, a ledger the
  engine applies after the dispatch, keeps every handler blind to the one before
  it: Indomitable would be spent on a save Bardic Inspiration had just turned
  into a success. "The die is expended only if the roll then succeeds" (Psi-Bolstered
  Knack, Homing Strikes, Tactical Mind) also needs the answer inside the
  handler. So order matters here, and is meant to: the phase bands say who
  spends first.
- **The engine still rolls.** The object holds the encounter's `Rng` and the
  handler never sees it; `reroll()` and `add(dice=...)` are requests with a
  number for an answer.
- **A reroll of two dice rerolls the lower one.** XPHB, "D20 Tests" ->
  Advantage/Disadvantage lets one die be rerolled, the roller's choice, and the
  lower is never the worse choice for the roller. Countercharm rerolls the
  *save* and adds Advantage, so `reroll(advantage=True)` throws again.
- **A replacement is the whole roll** (`docs/questions.md` #50), and a roll
  replaced before the throw draws no die.
- **AC raised after a hit is `subtract()`**, since a natural 20 hits and a
  natural 1 misses either way. A second mutator for the other side of one
  comparison would be a second spelling.

### The one new hook, and where three other rolls arrive

`on_check_resolved` is the fortieth hook. Initiative is a Dexterity check, so it
arrives there; a death save is a saving throw and arrives at `on_save_resolved`,
and `w5a`'s concentration check, a Constitution save, will. Indomitable and Dark
One's Own Luck say "a saving throw" and "an ability check", so a feature written
once covers all of them, where a resolved hook for each would ask every such
feature for three handlers. A death save says so by having no `ability`, and
Initiative by having no `dc`, which neither succeeds nor fails.

### The order of an attack

**roll → `on_attack_rolled` → AC → `on_miss` or `on_hit_taken` → `on_hit` →
damage.**

- **`on_hit_taken` now runs before `on_hit`.** The other way round, a Sneak
  Attack's turn budget and a smite's slot were spent on a hit that Defensive
  Duelist then turned away. The defender therefore no longer sees the riders in
  the bag; nothing read them there, and mitigation is `on_incoming_damage`'s.
- **Each hook fires at most once an attack**, so two features that each undo the
  other cannot loop. A miss turned into a hit still offers the defender its
  answer; a hit turned into a miss offers the attacker its own, if `on_miss` has
  not run; and there it ends.
- **Damage added on `on_miss` is dealt if the attack ends as a miss.** Graze
  need not ask what a later handler, or the defender, did to the roll.
- **A declared hit or miss stands over the arithmetic**, and the latest
  declaration over an earlier one: AC raised after "you can hit instead" (Boon
  of Combat Prowess) does not turn that hit away, and Illusory Self's "the attack
  automatically misses" does.
- **The roll is settled before `on_hit`**, and changing it from there raises.

### Forced results

`succeed()` and `fail()` are both claims, and a success stands over a failure
(`docs/questions.md` #49). The four conditions' automatic failure is one handler
on `Helpless`, a base they share that is not itself a condition, in `EARLY`, so
that `forced_failure` can stop a later handler spending on a roll that no longer
decides anything. `succeeded` now follows the claims, where it was the roll's
own verdict: a handler asks one property, and `ctx.roll.total` still says what
was rolled.

### Advantage taken away

A forbidden or ignored source is recorded beside the grants and applied when
the roll is thrown, which is what makes the order of handlers irrelevant.

- **Forgoing and forbidding are one mutator.** Brutal Strike and Elusive differ
  in who asks, not in what happens to the roll.
- **One source is named by its id or its reason**, so the two such features
  name are constants, and a ranged attack in close combat at long range now records
  both: it recorded the first, which Crossbow Expert would have ignored along
  with the other.
- **`on_forced_save` gives it per target** and the engine puts it on that
  target's save before the target's own handlers run, under the giver's name.

### Half damage

A save says `halves_damage`, and its result carries a `DamageShare`.
`save_for_half()` takes the share instead of the outcome, so a caller cannot
halve what Evasion took to nothing. Two mutators rather than one "Evasion":
Shield Master, Careful Spell and Sculpt Spells change only the success. On a
save that does not halve damage they raise, since an Evasion that forgot to ask
is an author's mistake.

### What it cost

Over 300 of the spike's encounters under cProfile (seed 1, 9,000 resolutions)
the calls go from 2,878,047 to 2,932,024 under `--no-provoking` (+1.9%) and from
4,987,040 to 5,055,823 in the default configuration (+1.4%). It is the same
fight: the hero ends on the same hit points and the generator on the same next
die. The rate falls a little more than the calls do: 40 and 24 alternated pairs
of 100 encounters, on CPU time, against the milestone branch give median ratios
of 0.967 (quartiles 0.941 to 0.990) and 0.987 (0.958 to 1.026).

Per attack that is clearing, binding and throwing the roll, and holding it
against the AC. The first cut cost +10% of the calls; what took it back was
reading the outcome off its slot, one flag for the ledger's four rare fields,
and `D20Roll.clear()` written out in `AttackRoll`. Six pairs of whole-process
runs spread from 0.66 to 1.17 on the same container: two processes kept alive
and alternated in short runs is the steadier way to price a change this small.

Sources: `ROADMAP.md` `w3r`, § Sequencing principles, 10;
`docs/feature-hook-map.md` § Gaps; XPHB "D20 Tests"; the feature texts named
above; § w1f, § w1g, § w1h, § w3e, § w3q.

## The plan review after w3r

Over `w3o`, `w3h`, `w3i`, `w3k`, `w3e`, `w3p`, `w3q` and `w3r`, with three spec
corrections (PRs #110, #111, #113, #115–#122). The five questions, then the retro.

### A number moved: the hook rows cost the attack 8%, and the records said about 3%

Each of the last three rows was priced against the row before it, and none of
the three records is alarming alone. Nothing had added them up. Measured with
`tests/bench/pair.py` (below), medians over sixteen launches, the same fight in
every pair:

| Pair | `--no-provoking`: calls | Rate (quartiles) | Default: calls | Rate (quartiles) |
|---|---|---|---|---|
| before `w3p` (`6fa127d`) / `3804f05` | +4.7% | 0.904 (0.877–0.926) | +2.8% | 0.930 (0.901–0.953) |
| `w3p` / before it | +0.0% | 0.993 (0.974–1.029) | +0.9% | 0.997 (0.980–1.014) |
| `w3q` / `w3p` | +3.8% | 0.972 (0.950–0.994) | +2.7% | 0.972 (0.964–0.981) |
| `w3r` / `w3q` | +2.1% | 0.960 (0.951–0.972) | +1.5% | 0.963 (0.950–0.973) |
| `w3r` / before `w3p` | +6.0% | 0.915 (0.904–0.924) | +5.2% | 0.938 (0.921–0.945) |
| `w3r` / `3804f05` | +11.0% | **0.828** (0.813–0.836) | +8.2% | 0.868 (0.846–0.883) |
| `w3r` / itself | 0 | 1.000 (0.993–1.011) | 0 | 1.002 (0.994–1.011) |

The floor is 0.94 of `3804f05` on `--no-provoking` (§ w2i2), so the spike is
about an eighth under it, where the last milestone review had it a point under.
The 0.904 of the first line is lower than the 0.93 that review read, and the
table does not say how much of that is the protocol and how much the W3 rows
before `w3p`.

By profile, the time `w3p`–`w3r` added sits in throwing and judging the
`D20Roll`, clearing the declaration's two ledgers and the roll, `_too_heavy()`
on every swing, and `_land()` and `_miss()` as calls of their own.

- **`w3x` is a row for it**, and #67 moves to it from the milestone review.
  Five more priced rows stand between here and the freeze, and the review that
  owned #67 is after it, when the shape of a context is what every feature is
  written against and the largest levers are gone. After `w3w` rather than now,
  because `w3s`–`w3w` widen the same contexts, and a lever pulled before them is
  pulled twice.
- **The floor does not move.** The shortfall is attributed, which is what
  CLAUDE.md asks before anyone revises it, but it has not been fought yet.
- **The benchmark gate's reference does not move either.** § w3i says to
  re-record it when a cost is accepted, and this one is not. The default
  configuration has used about six of the gate's ten points, so a run on this
  branch can go red before `w3x`; the CI step is a draft of the owner's (#112)
  and does not block.

### What the next rows had wrong

- **`w3s` could not do what its done-when says with the files it named.** "A
  damage die can be rerolled after it is seen" needs a handler of the attacker's
  that runs after the throw, and `on_damage_roll` fires before it; the first hook
  after is the defender's `on_incoming_damage`. Heroic Inspiration, Piercer and
  Empowered Spell all look first. So the row registers a hook, as `w3r` did for
  checks, and names the files that state the count. The rest of `DICE` ("treat a
  1 or 2 as a 3") needs no look.
- **`w3s` also omitted `engine/saves.py` and `engine/d20.py`.** Envenom Weapons
  and Poisoner ignore Resistance on a *save's* damage, which reaches
  `resolve_damage()` through `save_for_half()`; and healing's dice are rolled by
  `modifier_total()`.
- **`ABSORB` adds to `pool(t)`.** DESIGN.md defines the estimator's pool as
  temporary hit points and hit points *because* that is what the resolver
  spends. A ward the resolver spends and the definition omits is the divergence
  the property test is there to catch, so the row that builds the one corrects
  the other.
- **`w3w`** hands the healer and the caster what `w3s` gives the attacker; the row
  now says so, for #17 and `SPELLDMG`.
- **`w3t` and `w3u`** were read against the code and stand.

### Obligations and seams

- **The register's tally had missed `w3r`**, which retired #37 and #38: it said
  twenty-nine with twenty-seven rows. A test holds it to the table now.
- What `w3p`–`w3r` left to later tasks (`can_see()` for a damaging spell, the
  spell an effect records, the concentration check's hook, a mastery's right of
  use) is in a later row or the map's `w5a` codes, but for the first and the
  last, which only the records named. `w5a`'s and `w4a`'s rows now carry them.
- No contradiction with DESIGN.md: the attack's new order (§ w3r) is stated
  nowhere there. No seam is uncut; the `Perturbation` vocabulary is still `w3f`'s.
- Debts #91, #94 and #97 stay with the M2 / W3 milestone review.

### Retro

- **Pricing: `tests/bench/pair.py`.** The three rows used three home-made
  protocols, and `w3q`'s, six pairs of whole runs spread from 0.84 to 1.06, read
  1.00 for a change that costs about 3%. `w3r`'s two long-lived processes were
  steadier and still wrong in a way their quartiles hide: relaunched twelve times
  on the same two commits, the same comparison gave medians from 0.81 to 0.88,
  because a process keeps the speed it started with. This review's first
  reading was off by three points for that reason. The script relaunches both
  sides and takes the median over launches; both configurations take about a
  minute, and `ROADMAP.md` § Sequencing principles, 10 names it.
- **A Produces cell was short in four rows** (`w3o`, `w3p`,
  `w3q`, `w3r`). `w3p` and `w3q` corrected theirs in the same diff; `w3r` did the
  same, the reviewer objected, and it cost a spec PR (#122) and a round in
  mid-review, for four file names. `docs/workflow.md` § When the spec is wrong
  now draws the line at the done-when: a file it forces is added in place, and
  anything that changes it, a dependency or a row in flight is a spec PR. The
  reviewer's skill says the same.
- **Debt #87 is retired** with it, being the same bullets of the same file: a
  spec PR's spec is the gap its body states, checked against the row on the
  base.
- **PR #116 took eighteen commits** on a script whose inputs are open-ended, each
  round confirming a new shape. What ended it, a stated limit and a refusal of
  what is not covered, is already written down (§ w3k, the coverage limit; #94),
  and `docs/workflow.md` already has the ruling that came of it.

Sources: `ROADMAP.md` § Sequencing principles, 10, `w3s`–`w3x`, § The W0 debt
register; `docs/feature-hook-map.md` § Gaps; PRs #110–#122; § w2i2, § w3i,
§ w3k, § w3p, § w3q, § w3r.

## w3s — the damage already in the bag

Debt #23, and the map's `BAG`, `DICE`, `PIERCE`, `ABSORB` and `PREVENT-HP`.
The row is the contract; this is why the answers have the shape they do.

### Changing what the damage is made of

- **An attack has a damage type of its own, and the weapon's part inherits it.**
  "Your choice of Force damage or its normal damage type" (Empowered Strikes,
  Pact of the Blade, Sacred Weapon) means everything of "the same type dealt by
  the strike" too: the ability modifier, Rage, Sneak Attack. So the weapon's
  part is no longer typed, and `retype()` with no part changes what every
  inheriting part inherits, whatever is added later. Sneak Attack named the
  weapon's type itself and would have stayed Piercing, so it now inherits.
  A handler asks `ctx.damage.types`, not `ctx.weapon.damage_type`.
- **A replaced part keeps its source.** Unarmed Fighting's d8 stands where the
  strike's 1 stood, and a second feature that replaces the same damage finds it
  by `ctx.damage.weapon` and can compare. The breakdown counts it as the
  weapon's, which it is instead of, not beside.
- **`multiply()` of the whole is a factor, not a rewrite of the parts**, so a
  part added after Death Strike is doubled too and no handler has to be last.
  It is applied where the damage is rolled, before the victim's reductions:
  XPHB's "adjustments" are one step, and the doubling is of "the attack's
  damage". It takes whole numbers from 2: what makes damage less is the victim's
  ledger.
- **`doubles=False` is a flag on the part and not a third kind of amount.** The
  `dice`/`flat` split stays the default, and the die Piercer adds to a Critical
  Hit is the one that asks for it.

### Dice

- **A rule needs no look.** "Treat any 1 or 2 on a damage die as a 3", "reroll a
  1" and "the highest number possible" say what a die does whatever it shows, so
  they are declared on the bag before the throw and hold for every die in it, a
  later part's and a later reroll's too. A 1 is rolled again before it is raised.
- **A choice does**, so `on_damage_rolled` is the forty-first hook, and
  `ctx.thrown` shows each die. `reroll()` takes one die and the new face counts;
  `roll_twice()` is Savage Attacker's "use either roll", which is the higher
  total: no attacker wants the lower.
- **It does not fire for damage on a miss**, as `on_damage_roll` does not
  (§ w1f).
- **Healing shares the rules and not the hook.** `on_heal` is before the roll;
  who looks at a healing die is the healer, `w3w`'s with #17.

### Two ways to roll one bag

`roll_damage()` keeps `w0i`'s inlined loop. A bag a handler changed, or one an
attacker listening at `on_damage_rolled` will be shown, is rolled as a
`DamageThrow`, which keeps every face. Both draw the same dice in the same
order, and a test holds them to it: otherwise attaching a feature that does
nothing would change the fight. The golden harness reads its breakdown off the
throw when there is one, because its dice can change after they are thrown.

A miss has a bag of its own in the pool. It shared the hit's, and handed on its
parts as a tuple to survive the hit's use of it; what a handler changes on a bag
is more than its parts now.

### Defences

- **What damage ignores travels with the damage**, as a `Bypass` of types, and
  `mitigate()` reads it against the ledger. The alternative, a mutator that
  takes a Resistance back out of the victim's ledger, depends on running after
  whoever put it in. Immunity and Resistance are separate: Boon of Irresistible
  Offense ignores one and Overchannel both.
- **A reduction limited to types is spent before one that is not**, and a
  narrower before a broader, whatever order the handlers ran in. The text does
  not sequence them; the other way round, the untyped one eats Slashing that
  Heavy Armor Master could have taken and spares Fire it could not.
- **Its dice are drawn when the types are not there too**, for the reason the
  attack's AC dice are: a stream that depends on what it is deciding cannot be
  compared with another.

### Wards

- **A ward is a resource pool that says `absorbs=True`.** It has a maximum off
  the stat block and is given back a slot at a time, which is what a
  `ResourcePool` is, and `w3t`'s `RESTORE` mends it with no more code. A field
  beside `temp_hp` would have been a second counter with its own writers.
- **The handler offers it, `ctx.absorb(pool)`, and the engine spends it.**
  Projected Ward offers the Abjurer's pool for somebody else's damage, so the
  engine cannot simply look on the victim. `Creature.ward_hp` sums the pools
  that absorb, for the estimator's `pool(t)`, and `absorb()` refuses a pool that
  does not say so: it would be spent and never counted.
- **"The ward takes the damage instead"**: the creature did not take it, so
  `on_damage_taken` sees the rest, and nothing when there is none, unlike
  temporary hit points (§ w0g2). The attacker still dealt it:
  `resolve_damage()` returns it and the log records it, or a warded target would
  read as a weaker attack and part `Ê_raw` from the resolver.
- **Nothing is announced on `on_resource_spent`**: the pool is damaged and
  nobody spent it.

### What it cost

By `tests/bench/pair.py` against the milestone branch, the calls go from
2,931,941 to 3,018,321 under `--no-provoking` (+2.9%) and from 5,061,665 to
5,158,273 in the default configuration (+1.9%), over the same fight; the rate is
1.023 (quartiles 0.991 to 1.071) and 0.998 (0.983 to 1.036), and two repeats
gave medians of 1.025 and 1.002, and 0.993 and 0.991. The benchmark gate read
12% under its reference once, on a run whose repeats spread by 39%; five
alternated runs of a quarter its length put the two checkouts level. Of the
86,000 calls added under `--no-provoking`, 59,000 are the constructor of a
`DamagePart`, 29,500 parts at two calls each. Most of that is the count and not
the work: the profiler merges every generated `__init__` under one label, so the
frozen dataclass's was not in the base's total. The rest is the question
whether anyone listens at `on_damage_rolled`, the length of a miss's bag, and a
clear of the wards.

`DamagePart` is a `NamedTuple` because it gained two fields, and a frozen
dataclass pays a `__setattr__` for each on every part; it is why the rate holds.
That was the lever DESIGN.md § Performance held in reserve. `Modifier` keeps its
shape, and that half is `w3x`'s.

Sources: `ROADMAP.md` `w3s`, § Sequencing principles, 10;
`docs/feature-hook-map.md` § Gaps; XPHB "Damage and Healing" and the feature
texts named above; § w0i, § w1e, § w1f, § w3a, § w3r.

## The `w3t` spec correction — the files its clauses reach

`w3t`'s Produces cell named the contexts, the dispatcher and the engine and
omitted four places its done-when has to change. Its clauses stand.

- **`actions/unarmed.py`**: Shove already pushes a creature 5 feet directly
  away, with the compass direction and the search for a clear square written
  there. A follow-up that pushes needs the same two in `engine/`, and a second
  copy would drift from the first.
- **`actions/routine.py`**, and Shove and Grapple beside it: each forces a save
  and then does what the save decided. "After the event" is after both, or a
  follow-up asked on the save would land between the save and its damage.
- **`reporting/render_trace.py`**: a handler's roll and a use given back are
  records, and `trace` names what it renders.
- **`docs/hooks.md`** is generated from the contexts the row changes.

**One need the map filed under `FOLLOW` is not a follow-up**, and is debt #100.
Relentless Rage's saving throw decides whether its owner drops, and Unbreakable
Majesty's whether the attack hits, so the answer is wanted while the event is
open, and the queue is drained after it. The row says "after it", and the rest
of the map's `FOLLOW` rows want that: a push in the middle of an attack would
move the target out from under its own damage.

Sources: `ROADMAP.md` `w3t`; `docs/feature-hook-map.md` § Gaps;
`docs/workflow.md` § When the spec is wrong.

## Fewer runs for small rows

The owner's decision, 2026-12-28. The loop runs about one task a day by choice,
so a row of 160 source lines costs the same day as one of 1,100.

- **A run may take two small rows** (`docs/workflow.md` § Two small rows in one
  run). `w3o` and `w3m` added 158 and 236 lines of source, and `w3i` none. The
  limit is measured on the first task's finished diff, because a row's text has been a poor guide to its size (§ The `w3f` spec correction).
- **🔒 rows never pair**, however small: what they get wrong, every later
  feature inherits. Most are large anyway (`w3r` added 1,109 source lines),
  though `w3n` added 174.
- **Merging the ROADMAP rows was rejected.** Dependencies, debt owners and the
  feature map all name task ids, and a run can pair rows without touching them.
- **The gate after `w3u` is dropped.** The one after `w3f` still stands ahead of
  the authoring skill. What this gives up: the last gate found that `w3s` could
  not meet its done-when with the files it named, and nothing but `/next-task`
  step 2 now looks for the same in `w3v`, `w3w`, `w3x` and `w3f`.

Sources: `docs/progress.md`; PRs #102, #104, #110, #113, #121; § The plan review
after w3r.

## w3t — a handler starts something

Debt #44, and the map's `FOLLOW`, `ROLL` and `RESTORE`. The row is the contract;
this is why the answers have the shape they do.

### One mutator, and a closed set of requests

- **`ctx.follow_up(request)` is on the base `Context`**, beside `apply_effect()`,
  because the map asks from some fifteen hooks and not from a few.
- **The kinds are values and not ten mutators**, because a saving throw's result
  is itself a list of them: "2d8 Poison damage and the Poisoned condition" is
  what `on_failure` returns. It is a function of the creature that saved, since
  an effect is built for its owner.
- **`by` is always written**, `None` for nobody. The dispatcher knows only the
  handler's id, and an effect on the victim is its caster's work, so a default of
  the handler's owner would credit a burning creature with its own death.
- **`GiveEffect` exists beside `apply_effect()`** for what a save decides, which
  has no context left to call a mutator on.
- **`ForceSave` has no half damage.** No feature in the map asks a handler for a
  save that halves; the spells that do are Commands, which call `force_save()`
  and `save_for_half()` themselves.
- **Casting a spell is not a kind.** Three features in the map want it, and there
  is no spell to cast before `w5a`.

### After which event

- **After the outermost.** A push asked at `on_hit` waits for the damage, the
  `on_damage_taken` inside it and `on_attack_resolved`: an attack's distance is
  computed on demand because nothing moves while it is open (§ w3q). So the
  engine brackets each sequence, `one_event()` or `begin()` and `end()`, and the
  queue is drained when no bracket is open. An event that is one dispatch needs
  none: `apply_pending()` asks.
- **A walk is not an event.** Each Opportunity Attack on it is, so what one
  starts has happened before the mover takes the next step.
- **A roll and what the Command does about it are one**: a Shove's save and its
  push, an escape's check and the grapple it ends, the target dummy's save and
  its damage, and an attack and what it costs. A follow-up attack drained between
  the last arrow's hit and its being spent would shoot it again. A whole Command
  is not one, or a routine's second attack would be resolved before the first
  one's push; so the routine asks again whether each target is in reach.
- **A sweep of the clock is one**, and the turn's start with it, through the
  once-per budgets it hands back: two effects that end together have both ended.
  A creature that what follows kills takes no turn, and one killed during its
  turn rolls no more repeat saves and has no `on_turn_end`.
- **`sim/scenario.py` is in the row for `FOLLOW`'s attack**: one asked for at
  `on_encounter_start` is logged before any round, and the tally of attacks per
  round would credit it to the last, or raise when no round is played.
- **Initiative is one event for the whole order.** An attack asked for on the
  first creature's roll would otherwise find the others with no place in it.
- **First in, first out, chains included.** What a follow-up starts goes behind
  what was already asked. "In the order asked" has no other reading that does not
  depend on the kind.
- **A cycle is a count**, 100 follow-ups to one event, and not a depth: two that
  each start two would pass any useful depth only after minutes.

### What no longer applies does nothing

By the time a follow-up is resolved its target may be dead, out of reach or
standing elsewhere, and that is the fight and not an author's error. A creature
that is not in the encounter is one, and raises.

A follow-up attack tells the attacker's `trigger.*` root what it offers, as any
attack does, or a gate would read the first attack's Critical Hit on the second.
It finds the root on the attacker's opportunity attack, which every armed creature
has and which answers to the same policy.

### Moving someone

Shove's push is now `engine/forced_movement.py`'s, and goes any distance: the
direction is taken once, so a long push is straight, and it stops short of the
first creature in the way. A pull takes its direction again at every step and
stops where another would bring it no nearer.

### Dice, uses and death

- **`ctx.roll_dice()` is answered at once**, since a handler reads what it
  rolled. The dispatcher stamps the encounter on the frame, one store for a
  dispatch that has handlers, so no context takes a generator.
- **`restore()` is on `Resources` and `SpellSlots`**, not on a context: over half
  of the map's rows give a use back from a Command.
- **`Kill` leaves 0 hit points.** Exhaustion's text gives no number, and every
  reader of `is_down` counts the dead among those at 0. Nothing is dispatched: no
  damage reduced the creature to 0, so `on_reduced_to_zero`, and with it Relentless
  Endurance, has nothing to answer.
- **A creature in no encounter cannot be asked for anything**, so a sixth
  Exhaustion level outside one raises rather than killing. Nothing gives one
  there today; the adventuring day (`w6a`) is the first that could.

### What it cost

By `tests/bench/pair.py` against the milestone branch, the calls go from
3,000,491 to 3,011,972 under `--no-provoking` (+0.4%) and from 5,170,522 to
5,196,629 in the default configuration (+0.5%), over the same fight. The rate is
1.000 (quartiles 0.965 to 1.043) and 0.976 (0.941 to 1.037), and a repeat gave
1.022 (0.977 to 1.045) and 0.994 (0.951 to 1.058). One of the four medians is
under 0.98; with a call count this close and the repeat above it, it is the
spread and not a cost.

What is added is the attack's `begin()` and `end()`, a call each, and one store
per dispatch that has handlers. What is saved is two calls of `apply_pending()`
per hit, which `land_damage()` makes only when something is queued. The first cut
cost +1.3% of the calls and a median of 0.964 under `--no-provoking`: it looked
for the queue with a generator expression in `apply_pending()`, and `end()`
called `settle()` to find nothing asked.

Sources: `ROADMAP.md` `w3t`, § Sequencing principles, 10;
`docs/feature-hook-map.md` § Gaps; XPHB "Combat" and Rules Glossary,
"Exhaustion"; § w0g, § w1b, § w1c, § w1h, § w2j, § w3q; § The `w3t` spec
correction.

## w3u — what the policy chose, Commands that change

Debt #92, and the map's `RIDER` and `ACTION`; #101 opened. The row is the contract; this is
why the answers have the shape they do.

### The gate answers with the entry's parameters

- **`Gate.answer()` replaces `allows()`** and returns the `with:` parameters of
  the entry that passed, or `None`. It is one question: a handler that asked the
  policy again would evaluate the `if:` twice (§ w3e).
- **The values and not the entry**, because `hooks/` cannot name a `CompiledEntry`,
  and because they are read over the roots the question was asked with. Those
  roots move before a handler's follow-up does.
- **`ctx.choices` raises in an ungated handler** instead of being empty. The
  dispatcher clears it after each gated one, so a later handler cannot read a
  choice made for another.
- **A `Param` is an expression, a name or a selector**, the three things the map's
  `#92` rows ask for: how much, which option, and which creatures. Two options
  chosen at once, as Improved Brutal Strike has, are two parameters.
- **A parameter left out with no default is refused at load.** A handler that
  met a missing one could only guess, mid-fight.
- **An undeclared parameter is refused on every action**, the engine's Commands
  included. Before this row they compiled and nothing read them.
- **`with_apl()` compiles the entries again** against its own build's features. An
  `Apl` built elsewhere has no way to know them.

### A rider names the Command

- **`RIDES` is on the feature that adds**, so Rage's file is not edited when a
  subclass adds to it. The Command says only when, by calling `take_riders()`:
  Rage calls it on entering, since "when you activate your Rage" is not extending
  it.
- **Not a hook.** The registry's additions are `w3w`'s, and `ON-ACTION`, any
  creature taking any action, is a different question from adding to one Command.
- **`ride()` is handed the referee** a handler's context has, so what it starts
  is the same follow-up, resolved after every rider has run (§ w3t).
- **A rider's parameters are written on the ridden Command's entry**, where the
  choice is made. Two features giving one name there are refused at load, and so
  is a rider whose Command no feature of the build offers: it would add nothing,
  silently.
- **`fold()` carries another Command out at no cost.** Wild Heart's Eagle is a
  Dash and a Disengage inside Rage. An attack folded in is part of the Attack
  action only when its host is, so a Bonus Action that holds one does not earn
  the Light attack, and neither does a Light attack folded into the Attack
  action, as Nick does it. A folded Command shares its host's list of what the
  action has done once, or two Loading shots would fit in one action. Another
  creature's shares nothing: Commander's Strike is the ally's own Reaction.

### The Attack action is counted

- **The ledger counts attacks** because "replace one of the attacks" has no
  meaning while an Action is one attack. A Command says how many it is or takes
  the place of (`ATTACKS`). Extra Attack itself is still `w4d`'s: it calls
  `allow_attacks()`, which keeps the largest, since several do not add up.
- **Each Attack action taken keeps its own attacks**, and what it did. With
  Action Surge two can be open at once, and one count over both let an attack
  left in the first be replaced a second time.
- **"One of the attacks" is once per Attack action** (`ONCE_PER_ATTACK_ACTION`),
  and Loading is the same limit with the weapon's name in place of the Command's.
  An attack vetoed at its declaration fires nothing and leaves the shot (§ w2k).
  § w2k left Loading to the row that made a second attack possible, and this is
  it.
- **The Light attack counts too.** The extra attack needs another Light weapon
  than one that earned it, so after both hands have attacked either may make it.
  It is made once a turn, by the Bonus Action or folded in: Nick's words, and
  what one Bonus Action a turn already came to.
  "Another weapon" is the piece and not the hand: one stowed after it attacked is
  still the one that did.
- **Swapping weapons between two attacks still cost the object interaction**,
  which the rules do not ask for, until § w3v.
- **A cheaper Command is a subclass** with its own id, as the Light attack is one
  of `Attack`. The policy then names which it takes, and what rides the parent
  rides it too, as do the `with:` parameters written for it (`LINEAGE`). At any
  cost but an Action it spends no attacks. A Command whose cost another object could rewrite would
  leave one id meaning two prices.
- **An Action barred from a kind is spent first**, when it can be, so Action
  Surge's leaves the unrestricted one for the Magic action.

### What waits for a spell

A Command that casts, or whose attack is replaced by a cast, needs `w5a`. The
pieces it needs from here are `KIND` and `ATTACKS`; until then such a feature
declares `NEEDS_HOOK`. A feature waiving another's Sorcery Points (Arcane
Apotheosis) is a resource cost and not the economy's, and is `w5a`'s too.

### What it cost

By `tests/bench/pair.py` against the milestone branch, the calls go from
3,033,241 to 3,032,941 under `--no-provoking` and from 5,213,603 to 5,222,903
(+0.2%) in the default configuration, over the same fight; the rate is 0.987
(quartiles 0.973 to 1.008) and 0.995 (0.983 to 1.014).

The runner pays more, since it asks what is legal before every Command:
3,612,641 calls to 3,683,621 (+2.0%) over 300 iterations of
`fighter_gwm_l5.yaml`, and medians of 0.957 and 0.954 over 14 alternated runs
an arm. That is the Attack action asked through the ledger, and three slots more
on every Command: its choices, whether it is part of the Attack action, and what
that action has done once. The first cuts asked each Command's price apart and
cost up to +3.9% of the calls; `legal()` asks once per cost again while no
Attack action is open and no Action is barred. The rest is left to `w3x`.

Each file in `builds/`, and the Fighter and the Rogue together, gave the same
per-seed results as the milestone branch over 500 seeds, against two dummies that
hit back and two that do not. The Rogue has no `apl:` and was given an attack.

Sources: `ROADMAP.md` `w3u`, `w5a`, § Sequencing principles, 10;
`docs/feature-hook-map.md` § Gaps; XPHB "Actions", "Extra Attack", "Action
Surge", "Loading", "Rage"; § w0g, § w2b, § w2k, § w3d, § w3e, § w3m, § w3o.

## w3v — how long an effect lasts, and movement

Debts #16, #31, #43, #49 and #101, and the map's `DUR`, `SPEED` and `REACH`. The
row is the contract; this is why the answers have the shape they do.

**The row's Produces cell omitted** `hooks/dispatch.py` and `hooks/contexts.py`,
which switching handlers off has to go through, `engine/follow_ups.py` and
`rules/`; it is corrected in the same diff.

### A count of rounds is anchored to the turn it began on

- **`Duration.rounds()` and `minutes()` take no creature.** The deadline is the
  same boundary of the turn in progress, that many rounds on. A caster's
  one-minute buff therefore covers ten of its turns, the one it was cast on
  included, and the holder's save at the end of each of its turns is rolled ten
  times.
- **The clock has two points to a turn**, so an effect applied during a turn
  ends as that turn begins, and one applied as a turn ends, once it has ended.
  Ending a mid-turn effect later would give its caster an eleventh turn of it.
- **Rage's ten minutes is `Raging`'s own**, a `refresh()` that caps the deadline.
  No other feature extends an effect up to a limit; a second one would move the
  cap to `Effect`.

### An effect is suppressed, not removed

- **`suppresses()` is asked each time and never stored.** An immunity lasts as
  long as its effect, but an aura's follows who stands where and Invisible's what
  the caster can see. A stored flag would need telling of every step and every
  sense gained.
- **One method answers for both halves**: Petrified and Invisible veto at
  `on_effect_applied` what they would suppress if it were already held.
- **`EffectStore.active` is what does something**, and iterating the store is what
  is held. Speed, conditions, senses and the class flags read the first;
  expiry, repeat saves and whoever removes an effect read the second. So a
  suppressed effect's deadline runs and its save is still rolled, and its gain
  or loss is not announced as it is switched.
- **The dispatcher asks `muted` once per dispatch**, over the tuple it is about to
  walk, and is given it only while something held can suppress.
- **A question that turns on itself is answered "active".** Two Invisible creatures,
  each Blinded by the other through an effect that needs sight, have no single
  answer; the effect being asked about counts while it is asked about, so the
  answer is the same every time.
- **An aura is an effect the ally carries**, whose `suppresses()` asks for the
  distance to its source.

### Speed is read, not granted

- **Movement left is Speed now, plus what was granted, less what was spent.** The
  rules say it of a second Speed (XPHB "Speed"), and it is the only reading under
  which a Speed gained mid-turn is worth its feet at once. It replaces the count
  handed out when the turn began (§ w1a). A creature held at Speed 0 has
  no movement left and has its unspent feet back when it is free, so escaping a
  grapple now leaves the rest of the turn's movement. A reaction can slow a walk
  under way, so the walk asks again before each step what it can still pay for.
- **`speed_change_ft` is signed and additive.** Halving and doubling are
  § w4l's.
- **A Fly Speed is more ground and nothing else** (`docs/questions.md` #52). `pace_ft`
  is the better of the two. A crawling creature is not flying, so Prone hides it.
  **A Swim Speed is reported and moves nobody**: no field has water.
- **`MovementRule` is a closed vocabulary** and an effect names the members it
  brings. A feature that has one for good gives its owner an effect with no
  deadline. Jump distance, Levitate and carrying an ally along (Heightened Focus)
  stay unmodelled: the field has nothing to jump, no height, and the last is a
  feature's own.
- **Escaping a grapple for 5 feet of movement needs no member** (Revelation in
  Flesh): its Command ends the grapple and then pays, since the feet are back
  with the Speed.
- **Cloak of Shadows's shunt never happens**, since no walk ends in a creature's
  space (§ w2j2).

### Reach is asked with the weapon

`reach_bonus_ft(weapon)`, because one feature lengthens the Unarmed Strike and
the other Heavy and Versatile weapons. The three Unarmed Strike options, a
grapple's range and the Opportunity Attack read the same reach. Where
only the fist reaches the creature leaving, the fist is what strikes it. A walk
closes to the longest reach in hand (§ w2k), so a monk with a lengthened fist and a
short weapon stops where only the fist lands, and its policy has to use it.

### One swap an attack

- **Each attack of the Attack action adds one to `swaps`**, and drawing or stowing
  a weapon takes one. "Before or after" then needs no choice from the policy: an
  attack that used none has left one for whatever comes next in the turn.
- **Swaps are spent before the object interaction**, which can also pick a weapon
  up. The interaction still draws nothing (§ w2k), so a draw that finds no swap
  left may move an earlier stow onto it: a Greatsword, a Shortsword and the Light
  attack's Dagger are two draws and one stow, whatever order pays for them.
- **What is left goes with the turn**, the object interaction included, or a
  Reaction later in the round would draw or stow with it.
- **`EQUIPS` is gone.** Being part of the Attack action (§ w3u) is what the rule
  asks, so an attack at any other cost has no swap of its own. The Light attack
  may take one an earlier attack left, and so draw the second weapon.
- **The Light weapon that attacked is followed wherever it goes**, not the hand it was
  in: a turn can now stow it, fill that hand twice over and draw it again. 20,000
  random turns, checked against which weapons had attacked, found no disagreement.
- **`fold()` tells a Command whose action it is part of before asking whether it is
  legal**, or it would be allowed a draw it then cannot pay for.
- **A Shield is never stowed**: doffing one takes an action (§ w2k).
- **A swap serves an attack with a weapon alone.** Nothing on offer stows a weapon only to
  free a hand for a Grapple; no feature in the map asks for it.

### What it cost

By `tests/bench/pair.py --launches 8` against the milestone branch, the calls go
from 3,032,941 to 3,032,741 under `--no-provoking` and from 5,225,303 to
5,286,825 (+1.2%) in the default configuration, over the same fight; the rate is
1.008 (quartiles 0.961 to 1.013) and 0.963 (0.945 to 0.968). The default pays for
movement left being asked of Speed at every step of a walk, and is left to
`w3x`. The first cut read every effect held for each of Speed and reach and cost
+2.8% and +9.1% of the calls; the store now keeps apart the effects that bear on
pace, on reach and on other effects, and asks only those.

The runner goes from 3,663,556 calls to 3,724,877 (+1.7%) over 300 iterations of
`fighter_gwm_l5.yaml`.

The tests were written by a separate agent from the quoted rules. It found three
faults, all fixed here: a swap left over was still there on another creature's
turn, a swap spent on a stow could not be given back for the draw that needed
it, and a Dash's feet outlasted a Speed of 0.

Every build in `builds/`, and the Fighter and the Rogue together, gave the same
per-seed results as the milestone branch over 500 seeds, against two dummies that
hit back and two that do not. The Rogue has no `apl:` and was given an attack.

Sources: `ROADMAP.md` `w3v`, § Sequencing principles, 10;
`docs/feature-hook-map.md` § Gaps; XPHB "Attack", "Dash", "Speed", "Immunity",
"Invisible", "Petrified", "Prone", "Rage"; § w0d, § w1a, § w1c, § w1h, § w2c,
§ w2c2, § w2j, § w2j2, § w2k, § w3e, § w3p, § w3u.

## w3w — the new hooks

Debts #17, #22, #45, #82 and #100, and the map's additive gaps. The registry
goes from 41 hooks to 60. The row is the contract; this is why the answers have
the shape they do.

**The row's Produces cell omitted** `hooks/source.py`, `creatures/economy.py` and
`apl/apl.py`; it is corrected in the same diff.

### Who observes

- **Everyone the moment does not already ask.** An `on_observed_*` hook reaches
  every creature seated and above 0 hit points except those whose own hook covers
  the same moment. So the defender is not told of a declaration twice, and is told
  of the miss against it and of the attack ending, for which it has no hook of its
  own: Riposte and Shadowy Dodge need exactly those two.
- **The same contexts, after the two sides.** An observer is handed the object the
  owner's own hook had, so its mutators are the owner's by construction. It comes
  last because the most an observer does is answer what the two sides made of it.
- **In initiative order**, as the walk offers its reactions (§ w0g3).
- **A moment that has gone is offered to nobody else.** Once one observer turned the
  hit into a miss, the next would spend a Reaction on an attack that misses already.
  The two rolls and the declaration have no such end, so everyone is told of them.
  A feature that asks whether an attack finally missed asks at
  `on_observed_attack_resolved`; at `on_observed_miss` a later observer can still
  turn it.
- **An observer of a drop can prevent it**, so one told earlier may answer a drop
  that does not happen. No feature in the map keeps another creature up; the
  mutator is there because the row asks for the owner's.
- **One pair of hooks for every D20 Test but the attack**, rather than one for each
  kind. Cosmic Omen, Restore Balance and Portent answer any of them, and Portent
  once a turn: a budget is held per handler, so five handlers would be five
  budgets. A handler that wants one kind narrows with `isinstance()`, and the
  Concentration check `w5a` dispatches needs no hook of its own.
- **`Aftermath.observed` counts who listens**, kept by each dispatcher as handlers
  come and go, so an attack nobody watches asks one question for all five of its
  moments. `on_leave_reach` is left out of the count: every armed creature listens
  to it, and the walk builds its own audience (§ w0g3).

### An action is asked about, then announced

- **Two moments, because the features want two.** Daze refuses an action and
  Charger adds to a Dash, both before; Boon of the Night Spirit ends its
  Invisible and Dimensional Travel teleports after. Observers get the second alone:
  Sentinel is the one that asks.
- **A refused action is spent**, as an attack vetoed at its declaration is (§ w1f).
  Left in hand it would be legal still, and a policy would choose it until the turn
  raised at its limit.
- **The Attack action is over with its last attack**, not its first, or the Night
  Spirit's Invisible would end between two attacks of one action. One left with
  attacks to make is over when the turn is.
- **An attack at any other cost has no `kind`.** The Light attack, an Opportunity
  Attack and one a feature makes as a Bonus Action are attacks and not the Attack
  action. A Dash as a Bonus Action is still the Dash action.
- **A Dash folded into another Command is taken** (Wild Heart's Eagle), so it is
  announced, with no cost.
- **A Reaction a handler takes** is asked about by the dispatcher, which is what
  pays for it. It asks once the policy has said yes and before the handler runs,
  since one refused must not have happened; the handler may still decline, so a
  feature that counts Reactions counts `on_action_taken`. What is spent in answering
  `on_action` is not itself asked about, or it would ask itself without end. One
  refused is not spent: the handler never ran. The slot is asked for again after
  the question, which may itself have spent it.
- **Outside an encounter a Reaction is not announced**: the dispatcher reaches the
  engine through the referee, and there is none.

### The radius is the source's

- **`HookSource.radius_ft` is asked at every step**, because Polearm Master's reach
  follows the weapon and an aura grows with level. Two sources on one creature have
  a radius each, so a step runs only the handlers of the sources it entered.
- **After the step**, with the mover on the new square, where leaving reach is
  before it. A mover it drops, halts, moves or knocks down stops there.
- **Whom a step reached is settled before anybody answers**, or a watcher that moves
  the mover would hide the step from the next one, whose radius the mover may still
  stand in. One it has been moved out of again is not told.
- **Any movement enters**: a push, a pull, a teleport, a drag, and a walk that
  provokes nothing. The 2024 Polearm Master's attack is a Reaction of its own and not
  an Opportunity Attack, so Disengaging does not avoid it.
- **The owner's own movement brings nobody in.** A creature the watcher walks up to
  has not entered. An emanation that moves over a creature is a spell's rule, and
  `w5a`'s. Neither does a creature come nearer to what drags it.
- **A mover at 0 hit points enters nothing**, as the walk offers it to nobody: a
  body pushed past a Polearm Master is not a creature to strike at.

### A save the event waits for

`ctx.roll_save()` is rolled at once and returns whether it succeeded; `ForceSave`
stays for what follows (§ w3t). `by` is written for the reason it is there. What is
asked for during it waits for the event around it, one that is a single dispatch
included, so nothing moves while its context is open.

### Healing, and a spell's damage

- **The healer answers first** and is asked for itself too: Supreme Healing says
  nothing of whom. `HealContext` carries the spell and its slot, which Disciple of
  Life adds; nothing passes them until `w5a`.
- **Before the dice only.** Both healing features in the map are rules for the dice
  (every one its maximum, a 1 rolled again), which the bag already holds.
- **`on_spell_damage_roll` and `on_spell_damage_rolled` are for any spell's
  damage**, a spell attack's included, so that Elemental Affinity is one handler.
  `w5a` dispatches them, once for each roll.
- **Charmed takes its charmer out of every spell** (`docs/questions.md` #53). The
  other reading needs to know which spells deal damage, which is `w5a`'s `SPELLINFO`.
  An ability that is no spell, a Breath Weapon, is met at `on_forced_save`, where
  the same mutator leaves the charmer out; a Shove deals no damage and is allowed.
  Whether a save deals damage is said by whoever forces it (`damaging`), since a
  follow-up's consequences are not known until it is rolled; one that deals damage
  and did not say so raises.
- **What is left of its clause is declared.** The glossary calls an effect magical
  when a spell, a magic item or a rule that says so makes it (XPHB "Magical
  Effect"), so a class feature mostly is not. A save forced by a magic item that
  deals no damage does not say what forced it, and still reaches the charmer.
  Nor is damage without an attack, a spell or a save that says it is `damaging`
  refused. It could be, at `on_observed_damage`, but the clause forbids targeting:
  damage that answers whoever struck its owner, or that burns from before the
  charm, targets nobody, and the event does not tell it from an ability that does.
  `force_save()` still returns a result per target, since its callers pair them.

### A record says who

- **Read off the stamp, not passed.** A `FULL` log holds the frame of the context
  now being dispatched, so whatever is written while a handler runs is that
  handler's, with no writer saying so. What a handler asked for and is done later, a
  queued effect or a follow-up, carries the source it was asked by.
- **A record of an event also names every handler that applied in it.** The one
  running is nobody for an attack on its owner's turn, and the question `trace` is
  read for is which feature made the number. The span ends where the number is
  settled: who answers a drop to 0 is not behind the damage. The `ATTACK` record
  reports the whole attack, and names everyone in it.
- **`Record` is unchanged and `by` beside it**: a `CreditedRecord` equals the plain
  tuple, so nothing that reads a log by position had to learn a field.
- **Not at `SUMMARY`**, the level every simulated fight writes and nobody reads line
  by line.
- **A Command credits nobody**: it is not a handler, and the line names who acted.

### What it cost

By `tests/bench/pair.py --launches 8` against the milestone branch, the calls go
from 3,032,741 to 3,085,167 (+1.7%) under `--no-provoking` and from 5,286,825 to
5,448,174 (+3.1%) in the default configuration, over the same fight; the rate is
0.955 (quartiles 0.928 to 0.987) and 0.954 (0.871 to 0.986).

**It is the `FULL` log**, which the spike writes and the runner does not. The added
calls are the credit of each record and the note of each handler that applied. The
same fight under `--no-provoking`, over twelve alternated runs an arm, is at 1.001
(0.962 to 1.045) with a `SUMMARY` log and 0.941 (0.880 to 0.961) with a `FULL` one:
the hooks cost an attack nobody watches nothing measurable. The first cut built each
credited record as it was written and called `mark()` through Python, at +3.8% and
+4.5% of the calls; a log now keeps the credit beside the record and builds the
`CreditedRecord` when it is read. The rest is left to `w3x`.

The runner goes from 3,720,978 calls to 3,776,897 (+1.5%) over 300 iterations of
`fighter_gwm_l5.yaml`.

The tests were written by a separate agent from the row and the rules. It found
eight faults, all fixed here. Among them: a drag that
"entered" the creature it dragged, an observer who arrived in the middle of an
attack or a walk and was told of the rest only if somebody else was listening
already, and a Reaction whose announcement resolved the open event's follow-ups.
One was older: a follow-up of an Opportunity Attack was resolved before its Reaction
was spent, so a Riposte could draw a second Reaction from the same creature. An offer
to a walk is now one event, and what it starts still comes before the next step
(§ w3t).

Every build in `builds/`, and the Fighter and the Rogue together, gave the same
per-seed results as the milestone branch over 500 seeds, against two dummies that
hit back and two that do not. The Rogue has no `apl:` and was given an attack.

Sources: `ROADMAP.md` `w3w`, `w5a`, § Sequencing principles, 10;
`docs/feature-hook-map.md` § Gaps; XPHB "Charmed", "D20 Tests", "Actions",
"Riposte", "Polearm Master", "Sentinel", "Relentless Rage"; § w0g, § w0g3, § w1f,
§ w1i, § w2k, § w3e, § w3p, § w3r, § w3s, § w3t, § w3u.

## w3x — the levers of the hook rows

Debt #67: the spike under the 22k floor. `w3p`–`w3w` had left it at 0.764 of
`3804f05` on `--no-provoking` and 0.751 in the default configuration, where the
floor is 0.94 on the first. **The levers take it to 0.984 and 0.915**, so the debt
is retired and the floor stands.

### The levers

Every one keeps the fights. In the order taken, with `tests/bench/pair.py`'s
median against `3804f05` after each group (eight launches; the last line sixteen, at the final commit):

| Lever | `--no-provoking` | Default |
|---|---|---|
| none | 0.764 | 0.751 |
| No context for a hook nobody listens to; a bag nobody touched is not emptied; enums hashed by identity; one call to hold a roll against an AC | 0.893 | 0.843 |
| A pool of dice is one call to the generator; a reach query, a sweep of deadlines and a resource spent without their inner calls | 0.952 | 0.886 |
| A walk reads its movement once a question; incapacitation and movement left without `any()` and `max()`; `Modifier` and `Reduction` are tuples | 0.966 | 0.916 |
| `DamageBag.add()` reads the parsed notation itself | 0.984 | 0.915 |

`pair.py` also prints the calls: 2,641,106 on `3804f05` to 2,118,122 (−19.8%) under `--no-provoking` and 4,678,599 to 4,040,391 (−13.6%) in the
default. Much of that was never the hook rows'. The enum hash, a die a call and the
context for nobody are as old as the spike, and `3804f05` still pays for them, so
the ratio being near 1 does not say that what the rows added is gone.

### No context for a hook nobody listens to

`Dispatcher.listened` is the live table, and `resolve_attack()`, `land_damage()`
and a resource being spent ask it before they build a context. A dispatch with no
handler did nothing, so nothing observable goes: no handler ran, nothing was
queued and nobody could veto. What did more than dispatch is kept:

- **The declaration is always built.** The roll, the bonuses and the ledgers live
  on it, and every later context points at it. So is the hit's, which the weapon's
  own damage is added through.
- **A spent resource still settles the follow-ups**, which `apply_pending()` did
  on its way past.
- **The question is asked where the dispatch was, not once at the start.** An
  effect applied halfway through an attack may bring a listener, and an observer
  may arrive in the middle (§ w3w), so the event's own handlers are asked first and
  the observers after them, off the live mapping.
- A hook whose every source is muted is still in the table: its context is built
  for nobody, which costs time and nothing else.

With no listener, no observer and nothing halving it, the damage skips the ledger:
what no one resisted is `_undefended()`, which `mitigate()`'s own shortcut also is.

The dispatcher returning early on an empty hook stays, for every other caller.

### A bag nobody touched

`reopen()` emptied five bags an attack, and most attacks fill one or none. A bag
now knows whether it was `_touched`, and `reopen()` leaves the others alone.
**The danger is a mutator that forgets to say so**, whose contribution would then
reach the next attack. So the flag is set in `_acting_source()`, which a mutator
has to ask anyway to know whom to credit; only the two `add()`s that write that
call out, and the engine's own writes to a `D20Roll`, set it themselves. `tests/contract/test_levers.py`
calls every mutator of every bag a context owns and fails for one it does not know.

### The enums' hash

The standard `Enum.__hash__` is a Python function that hashes the member's name,
called on every lookup keyed by a damage type, an ability or a weapon property:
seventeen times an attack. Members are singletons compared by identity, so the
identity hash is as good, and it is C. It changes the order a *set* of members
iterates in, which a string hash already did from one process to the next: nothing
could rely on it before either. It does mean that `PYTHONHASHSEED` no longer varies that
order, so running one seed under several hash seeds no longer looks for such a loop.

### A pool of dice

`Rng` gains `total(count, sides)`, which is `count` of `roll(sides)`, off the same
stream. § w0c keeps the primitive at one face so that a golden can script it, and
it still is: `ScriptedRng.total()` is its own `roll()`s. `MersenneRng` writes the
rejection loop out a second time, the one duplicate here, and a test holds the two
to the same stream. `roll_damage()` throws a critical hit's dice as the pool twice
rather than a doubled pool once: the same faces in the same order, and no `Dice`
built.

### Not taken

- **Logging less.** § w3w priced the credit at most of its cost and only on a
  `FULL` log, which the runner does not write. The spike keeps writing one: a
  benchmark that logs less than it did is not faster.
- **The fixture's own code**, `tools/spike.py` and `tools/spike_features.py`. It is
  a tenth of the profile and part of what is measured.
- **Skipping the hit's bag when nobody would add to it.** The spike has a listener
  on every hit, so nothing here could price it.

### What is left

By profile, the default configuration's distance from `--no-provoking` is the walk:
`Move` planned and asked for its route three times, and the audience of a step.
The floor is not quoted on it.

### The benchmark gate

The reference goes from 0.00264 to 0.00306 (§ w3i): the median of three runs of
`measure_gate()` on this container, 0.00306, 0.00313 and 0.00295. A cost the gate would have let through
under the old one no longer passes.

### The witnesses

Over 60 encounters each of two seeds, in both configurations and with both pooled
and fresh contexts, every record of the `FULL` log with its credit, every creature's
hit points and square, and the generator's next number are the milestone branch's.
So are the runner's per-seed results over 300 seeds and the credited records of 40
traces, for each build and for the three together, against two dummies that do
nothing and two that hit back with a resistance and a vulnerability. The runner
makes 3,162,342 calls where it made 3,808,372 (−17%) over 300 iterations of `fighter_gwm_l5.yaml`.

The tests were written by a separate agent from the contracts. It ran 2,880 bouts on
the old source and the new to the same hash, and broke a copy of the source in
thirteen ways, each of which a test now catches. One difference it confirmed, fixed
here: the first cut asked who was watching a miss or incoming damage before the
event's own handlers ran, and missed an onlooker one of them had just set
listening.

Sources: `ROADMAP.md` `w3x`, § Sequencing principles, 10; § w0c, § w0i, § w1k,
§ w2i2, § w3i, § w3w, § The plan review after w3r.

## w3f — the freeze

Debt #95. The row is the contract; this is why the vocabulary and the guard have
the shape they do.

### The guard is a second copy

`tests/contract/test_freeze.py` writes out the 60 hooks, each with its scope, group
and context, and the names in the vocabulary. A count, which is what
`test_hook_registry.py` holds, passes a hook renamed or moved to another scope.
What a context offers is not in the copy: the generated `docs/hooks.md` already
shows any change to that as a diff.

### What a key says

DESIGN.md names the keys; `features/perturbation.py` gives each its meaning, always
from the creature the effect is applied to, since that is the creature `p_land` and
the horizon index.

- **`their_disadvantage` covers both of DESIGN.md's cases.** Frightened is on the
  enemy and spoils the rolls it makes; Dodge is on the defender and spoils the
  rolls made against it. "Their" is the enemies in both, so the side the creature is
  on decides which rolls are meant, and no second key is needed.
- **`damage_taken` is not a factor.** Resistance, a halving and a flat reduction
  are three steps of the damage order. A second Resistance has to be worth nothing
  and a halving on top of one has to be worth something, and 0.5 says neither.
- **`speed` is what is left and not a change.** DESIGN.md's 0 is a Speed of 0. An
  effect that takes 10 feet off declares no key for it.
- **Bane needs `Minus`**, because dice have no sign (§ w0c). Dice and a flat number
  are the `Amount` a follow-up already uses (§ w3t).
- **`repeat=` is the profile's and not `Save`'s**, as DESIGN.md lists it, and takes
  `SaveRepeat`.
- **A save that is not against a spell carries its DC**, or `p_land` could not be
  computed for a Stunning Strike.

### A profile is data on the class, and a number that scales is read

DESIGN.md writes a profile as a constant and the standing rules forbid a hardcoded
scaling number. Rage's bonus is both. So a value may be a function of the feature,
`lambda rage: rage.bonus`, and `Perturbation.of(feature)` returns the profile with
its numbers in. A method returning the whole profile was the alternative. It would
leave the linter nothing to read without building a creature, and
`BUFF_PROFILE` and `DEBUFF_PROFILE` are the names `w3b`'s row checks.

### What the exemplars leave out

- **Rage's bonus is for an attack made with Strength**, and no field says which
  attacks a key covers. The profile reads as every hit, which is true of the
  creatures that rage and too much for one that rages and shoots. A field for it
  would be an eighth structural one, and the row fixes them at seven.
- **Rage's Advantage on Strength checks and saves** has no key.
- **Uncanny Dodge has no `duration`**: it is over with the hit it halves.

### What the vocabulary leaves out

The twelve keys are the row's. Reading them against effects the XPHB has, the test
author found what they cannot say, and each stays unsaid until a key is added
deliberately:

- a save that fails automatically, and a hit that is automatically critical, so a
  paralysis is priced as a stun is and somewhat low;
- Advantage or Disadvantage on a save, since `target_save` is a number;
- a damage type for `damage_per_hit`, which is priced as the attack's own;
- Vulnerability, and Speed halved or changed by an amount.

**`targets` is checked for its root and not compiled.** DESIGN.md's
`enemies.in(template)` is not yet an expression the policy language has: there is no
template to name before `w5a`, and `in` is a word its parser reserves.

### The gaps

Every `w3` row the map names is `done`, and `test_feature_hook_map.py` now holds
that. Read against the records of those rows, three codes were not closed whole, and
the map says so: a cast that replaces an attack (`ACTION`) or answers an event
(`FOLLOW`) is `w5a`'s (§ w3u, § w3t), and jumps and height stay unmodelled (`SPEED`,
§ w3v). A code that goes to `declare` had no reason written anywhere; § Declared
gaps gives each one.

The tests of the vocabulary were written by a separate agent from DESIGN.md and the
row.

Sources: `ROADMAP.md` `w3f`, `w3b`, `w8a2`, § Standing rules, § The W0 debt register
#95; DESIGN.md § Buffs and debuffs; `docs/feature-hook-map.md` § Gaps; § w0c, § w1g,
§ w3d, § w3e, § w3t, § w3u, § w3v; § The `w3f` spec correction.

## The plan review after w3f

Over `w3s`, `w3t`, `w3u`, `w3v`, `w3w`, `w3x` and `w3f`, with one spec correction,
two fixes outside the queue (#125, #126) and two changes to the loop itself (PRs
#124–#127, #129–#136). The five questions,
then the retro.

### No number moved

`tests/bench/pair.py` against `3804f05`, sixteen launches, the same fight:

| Configuration | Calls | Rate (quartiles) |
|---|---|---|
| `--no-provoking` | 2,645,606 to 2,121,936 (−19.8%) | 1.002 (0.989–1.010) |
| Default | 4,678,599 to 4,040,391 (−13.6%) | 0.918 (0.908–0.932) |

The first is above the floor of 0.94 (§ w2i2) and agrees with § w3x, so `w3f` cost
nothing and the feature work starts with the budget whole. `dndsim bench
--encounters 500` on the same container reads 25,676 a second for the spike and
4,801 for the runner, 0.19 of it: the "about a fifth" CLAUDE.md states.

### What the next rows had wrong

- **`w3l` compares a profile with a prediction nothing computes.** DESIGN.md § Buffs
  and debuffs has the harness measure an effect and compare it "to the perturbation's
  prediction", and the code that turns a perturbation into damage is
  `engine/estimate.py`, which `w8a` and `w8a2` write in W8. So the
  harness carries its own closed form for the fixed fight it measures, and debt
  #104 has `w8a2` replace it. Pulling the estimator forward instead was rejected:
  `w8a` alone does not evaluate a buff, and the two together are two 🔒 rows in
  front of a freeze that needs neither.
- **The same row did not say when a profile holds.** Uncanny Dodge declares
  `Halved()` and spends a Reaction, so it halves one hit a round; measured over
  whole rounds against an enemy that hits twice, a correct profile predicts twice
  the damage saved.
  A profile with no `duration` "is over with the event it answers"
  (`features/perturbation.py`), and that event is what it is measured on.
- **And it has to cover every key at once**, because § Standing rules, 8 forbids a
  batch from adding harness code. What it cannot measure it names.
- **An author was sent to `docs/decisions.md`.** `docs/feature-hook-map.md` § Gaps
  says a closed code's record "says what a handler asks instead". That was written
  for the rows that closed them. The reader from here on is a batch agent, whose
  packet keeps even DESIGN.md out of its context, and 327 mapped features
  name one of those codes. `w3g` writes the call beside each code.
- **`w3b`'s allowlist check cannot run in CI**, whose test job checks out one commit
  and has no packet to read. The packet and § Standing rules said CI rejects a write
  outside it; both now name `dndsim check`, which is given the packet and the base.
  What reads only the tree is a test, so it needs no workflow edit. Nor is a
  profile's unknown key the linter's: `w3f` made it a constructor error.
- **`w3j` did not depend on `w3b` or `w3l`**, both "wired to every batch PR", and it
  is the first batch. The W4 rows depend on it, so the edge is theirs too, and both
  rows are now on ROADMAP.md § The critical path.
- **Who settles the two spellcasting subclasses.** ROADMAP.md said the canary does,
  because Arcane Trickster "sits inside" it; the row is "Rogue core + Thief only"
  and `w4e` has Arcane Trickster. The M2 / W3 milestone review settles it, since it
  writes W4's queue and the answer orders it.

### Obligations and seams

- **Debt #77 is retired.** The owner merged PR #99 on 2026-12-27, and
  `pytest -m content` runs on every change.
- **Handed to a later row by a record and named in no row**: a healing spell's
  `spell` and `slot_level`, an emanation that moves over a creature, and
  `on_concentration_start` (§ w3w, `w5a`); `enemies.in(template)` as an expression
  (§ w3f, `w5a`); a rest's two hooks, and the sixth Exhaustion level outside an
  encounter (§ w3t, `w6a`). Both rows now say so. Of the 60 hooks, the ones nothing
  dispatches are the casting ones and the two rests, and each has a row.
- **DESIGN.md** contradicts nothing that landed. No W8 seam is uncut: the vocabulary
  is closed and `w3g`, `w3b` and `w3l` carry it to the authors.
- Debts #91, #94, #97 and #103 stay with the M2 / W3 milestone review.

### Retro

- **Review rounds followed the size of the row.** By their review commits, `w3x`
  and `w3f` took one round, `w3u` and `w3v` four, and `w3w` nine, at 5,332
  added lines across 53 files; one clause of Charmed was open for three of them.
  `w5a` is the row most like it, and has collected about a dozen obligations from
  the W3 records alone. It is to be split before it is taken, as `w3f` was; how is
  left to that correction, which will know what W4 found.
- **The separate test author keeps paying**: three faults in `w3v`, eight in `w3w`,
  one in `w3x`, and the list of what the vocabulary cannot say in `w3f`. No change.
- **Every claim is red for one run.** `human-merge-required` exits 1 on a diff with
  no files, which a claim commit is. It clears with the first real push and blocks
  nothing, so it stays.
- Nothing for `CODING_STANDARDS.md`, the checks or the skills.

Sources: `ROADMAP.md` `w3g`, `w3b`, `w3l`, `w3j`, `w5a`, `w6a`, `w8a`, `w8a2`,
§ Task packet template, § Standing rules, § The W0 debt register #77, #104;
DESIGN.md § Buffs and debuffs; `docs/feature-hook-map.md` § Gaps; PRs #99,
#124–#136; § w2i2, § w3t, § w3w, § w3x, § w3f, § The plan review after w3r.

## w3g — the feature-authoring skill

The row is the contract; this is why the skill says what it says, and what trying it
found.

### The call goes in the map, not in the skill

An author meets a gap code on their feature's row, so the answer is one `grep` away
from where the question is asked, and an author whose features name three codes reads
three rows. A table of 38 calls in the skill would be read by everyone and be a third
of it. `test_feature_hook_map.py` holds every closed code to a call and every name in it to
something `src/` defines, so a rename cannot leave the map behind. It cannot tell
whether the call is the *right* one; the trials below and the canary are what do.

**The notes on the feature rows were left as the paper pass wrote them.** They say why
a code is there, which stays true. The section says that the call beats a note.

### Three pages

Rendered to A4 at 10.5 points with 18 mm margins, tables and code included, the skill is three
pages; it is some 2,100 words, so at a looser 500 a page it is over four. The first cut was
1,400 words, and what the trials below added is what an author got wrong or had to dig out
of the engine without it. DESIGN.md's rule is that an API needing more is to be simplified.
Two candidates are a Command's empty `choices` while it is on offer and the two scripts of
dice in a golden; the canary's friction report (`w3j`) is where that is judged, with a
batch's evidence.

### What it leaves to `w3l`

DESIGN.md's outline has the skill ask for an `expectation`. `Feature` has no such
declaration until `w3l` adds it, and an author told to write one now would invent its
shape. `w3l`'s Produces cell names the skill, and it lands before the canary reads it.

### `repeat_save` on the conditions that name their imposer

`SourcedCondition` took every argument `Effect` does but `repeat_save`, so a save-ends
Frightened, which the map lists many times over, could not be built. The row's Produces
cell omitted `conditions/base.py`, and `creatures/creature.py` for § Whose turn it is below; it is corrected in the same diff, since nothing about
the task changes with it. Documenting an assignment after construction instead was
rejected: the skill is not where a gap in the API is hidden (DESIGN.md § The
feature-authoring skill).

### Tried on held-out features

Three fresh agents each wrote one feature with its golden, in a checkout with
`DESIGN.md`, `ROADMAP.md`, `CLAUDE.md` and this file deleted. None is in the diff: W4 owns
those rows.

| Held-out feature | Came out |
|---|---|
| Stunning Strike (Monk) | right, profile included: a hit, a Focus Point, a save, and what each result leaves; the halved Speed declared |
| Intimidating Presence (Berserker) | right, profile included; 77 lines of code against the 60 |
| Vow of Enmity (Vengeance), on the revised skill | by its agent's report alone: every clause written or declared, two approximations, a `BUFF_PROFILE` |

"Right" is the loop's reading of the code against the quoted text, beside the agent's own
golden; no third party re-derived the numbers, since nothing was to be accepted. The
skill's profile example is close to Intimidating Presence's, so Stunning Strike is the
evidence that an author can derive one. Each agent also reported where the skill had
misled it. The last trial's changes have not been tried on a fourth; the canary (`w3j`)
is the next reader.

What the reports changed, beyond wording:

- **A feature's Command is offered once and takes its targets as a `Param`.** The first
  cut allowed one for each target, as the engine's own are. `_target_of()` in
  `apl/apl.py` knows only the engine's Commands, so an entry with a `target:` never took such a
  Command and one without took the first offered, both silently. Teaching it a
  feature's was rejected: `Param` already says whom, and one way is easier to learn.
- **"When you take the Attack action, you can expend ..." is a gated handler at
  `on_action`.** The map had Vow of Enmity and Sacred Weapon as free Commands, written before
  `w3w` made the hook; a free Command can be paid for with no attack to follow. Both rows
  are corrected, and are the only two of that wording in the imported text. "You can
  replace one of your attacks" is still a Command (§ w3u).
- **Advantage against one creature is `advantage=True` on its holder.** No key says "against
  whom". `advantage_against` on the enemy would hand it to every ally too; on the holder
  it is exact against a lone enemy and too much against several.
- **A free Command makes itself illegal**, or `take_turn()` raises at its limit.

### Whose turn it is

`Reset.OWN_TURN` says when a budget comes back and not when it may be spent: a Divine
Strike unspent on its owner's turn would land on an Opportunity Attack. Nothing public said
whose turn it is in one word, so `Creature.on_own_turn` does. The dispatcher cannot ask it for
every `OWN_TURN` handler, because the same budget is also "not again until the start of your
next turn" (Boon of Combat Prowess), which another creature's turn may spend: only the
quote tells the two apart, so the author asks.

### Found on the way

**A condition applied again can be cut short** (retired by § w4i). `REFRESH` gives the first one the second's
duration even when that ends sooner, and keeps its own repeat save: a 1-round Poisoned over
a 1-minute one leaves the round. It is as old as `Effect`, is the engine's, and is debt #105;
the skill tells authors not to declare it one by one.

Sources: `ROADMAP.md` `w3g`, `w3j`, § The W0 debt register #105; DESIGN.md § The
feature-authoring skill, § Buffs and debuffs; `docs/feature-hook-map.md` § Gaps; XPHB 54,
103, 117; § w1c, § w3d, § w3f, § w3u, § w3w, § The plan review after w3f.

## w3b — the feature linter, the no-op detector, `dndsim check`

`dndsim check` is one list of findings over the checkout it runs from. A test
calls the same `check()`, so CI holds every PR to it with no workflow edit.

### Two ways of looking

What a file's *text* breaks is read from its syntax tree: private access, a `try`,
the line count. What a *declaration* breaks is read from the imported class: a
`SOURCE_REF`, a `DEBUFF_PROFILE`, a golden, a handler that never applied. The class has
already resolved an inherited or computed value, which a tree cannot; the price is that
such a finding names a file and no line.

Content is everything under `features/` and `spells/` but the four files that are its
machinery, listed by name. A new file is therefore linted unless somebody says it is
not content, and `w5a` adds its own three to that list.

### Where a rule needed a reading

- **The sixty lines** are counted as § w3d settled, the tuple around the quote included.
  Counted for the first time, `raging.py` had 65: it had grown since § w3d, which
  said every exemplar was under. It is 60 now, the 10-minute limit being worked out
  as the Rage begins rather than at its first refresh. Whether that reading of the
  rule stands is debt #91's, at the milestone review.
- **An `isinstance` chain** is two questions about one value's type in one function,
  or two class patterns in one `match`. One is a narrowing, which the standing rules
  allow.
- **Private access** is any `_name` not on `self`, `cls` or `super()`. A subclass
  calling its base's `_permits()` is how a Command is written.
- **An `expectation`** is found by its name, since `w3l` declares its shape, and is
  followed through the names it uses into the same file's helpers: an import at
  the top of the module is where the engine would come from. If `w3l`'s declaration is
  wrapped in a class of `dndsim`'s, the check has to let that one name through. A
  `self.x` the class does not define is inherited from `dndsim` or was given to the
  instance by it, so it counts: `self.table_int("Rages")` is the likeliest way in.
- **A saving throw in the text** is one a creature is told to make: "must succeed on a
  Constitution saving throw", "on a failed save". "Advantage on Strength saving throws"
  is not one, nor is one "you make". The wordings are those of the imported XPHB entries. The text is the quotes
  in the profile's own module, so a state in another module has its repeat quoted by the
  feature too.

### The no-op detector reports handlers, not features

DESIGN.md has it report a feature none of whose hooks applied. A handler is the finer
question at the same cost, and the one that found something: two of Rage's seven,
Advantage on Strength checks and saves, had no golden. Both have one now.

It runs `tests/golden/` in a process of its own, with a pytest plugin that keeps every
`BoundHandler` an authored source is attached as and reads the count each already
carries (§ w0i). Nothing in `hooks/` changed. Counting in the running process instead was
rejected: the answer would depend on which tests had run before. Only the goldens
count, not the interaction matrix or the contract tests: a handler only they reach has
no number worked out from its rule.

**A Command is not a handler**, so a feature that is only Commands is held to having a
golden and to nothing finer. A clause that needs a hook gets no handler: one that only
returns `R.SKIPPED` is reported as silent, and `NEEDS_HOOK` already says it. A feature
with nothing but `NEEDS_HOOK` needs no golden.

### The packet

`--packet` and `--base` come together. The allowlist is what follows "Files you may
write:" in the packet; the diff is the work tree against the point where the branch left
the base, uncommitted and untracked files included, because the session runs this before
its last commit as well as after it. `hooks/`, `engine/`, `core/` and the dependency
files are refused even when a packet lists them (`ROADMAP.md` § Standing rules, 1 and 8).

### Which APL entries can never fire (#83)

`unreachable()` reports only what it can prove, so an author can delete what it
names; an entry it misses costs what it cost before. Two proofs:

- **The condition holds in no state.** Each expression has an interval: hit points are
  whole and not negative, a percentage is 0 to 1. Assuming the clause true narrows them,
  and an empty one is the proof.
- **An earlier entry takes the action first**: the same action, weapon and option, aimed
  no more narrowly, and "this `if:` holds and that one does not" has no state. This
  proof leaves out an entry that also walks, since its `move:` can still happen.

Evaluating clauses on sampled states instead was rejected: never true in ten thousand
samples is not never. What depends on the scenario (a selector that finds nobody, an
action never on offer) is not decided, nor is `best_scored`, which nothing offers until
`w8b` (debt #99).

### The separate test author

It found seven faults, all fixed before review. The three that mattered: an
expectation computed through a method was missed; `* path` bullets in a packet
allowed every file in the repository's root; and a committed change that the work tree had
undone was not in the diff. It also set 60,000 generated entry pairs against the compiled
conditions, outside the suite, and no entry reported dead was seen to fire.

### What moved out of `CODING_STANDARDS.md`

Its own rule is that a line goes when a check for it lands. The ban on `random`, the
sixty lines and the defensive blocks have left; for a `# PHASE:` comment the check
finds a missing one, and whether the reason is good stays with the reviewer.

Sources: `ROADMAP.md` `w3b`, `w3l`, § Task packet template, § Standing rules, § The W0
debt register #83, #91, #99; DESIGN.md § Failing loudly — layered, § CLI surface; XPHB 51;
§ w0i, § w2e, § w3d, § w3f, § The plan review after w3f.

## w3l — the statistical harness

The row is the contract; this is why a trial and its comparisons have the shape they do.

### `EXPECTATION` is data on the class

A mapping from a measure to a number or a closed form of the trial's inputs, spelled in
capitals like every other declaration. A feature no measure shows says why, as text; one
that says nothing fails a test. The inputs are the raw numbers (AC, modifiers, proficiency
bonus, level) and no hit chance: a chance the harness worked out would be shared by every
expectation, and one mistake in it by all of them.

**It is held to the interval and not to 10%.** The row's 10% is what has to be caught, and
an exact closed form has nothing to be off by. The interval has to be narrower than 5% of
the number, or the trial says it cannot tell. At 99.99% one in ten thousand correct
declarations fails, and the seeds are fixed, so one that passes goes on passing.

**What the feature adds, not what the owner deals.** A Sneak Attack 10% short moves the
owner's damage by far less than 10%.

### One small fight for every feature

The owner, an ally and a foe, side by side, nobody moving or falling. The ally is there
because Advantage against the foe and Advantage on the owner are one number without it. The
foe attacks once in Slashing and once in Fire, so a Resistance to the wrong types shows.
Its six saves differ, so the wrong ability shows.

A trial can change that second type, for a Resistance to something else.

A `Creature` is seated directly and not through a build file, although § w3o made the
list of features the build's for this row. A build needs its class, background and feats
typed in by hand, since CI's default suite has no content, and the harness needs nothing of
them; what is attached and detached is still the list.

**The dice start over at each attack, and each size of die is a stream of its own.** With
and without the feature, the fights then share every roll the feature does not change, and
the difference between them has a small fraction of the variance of either. Starting over
at each turn alone was the first cut, and it was biased: a save rolled before the attack
took the d20 the attack had without it, so "the save failed" meant "that attack missed". 200,000 attacks, half in each fight, decide a +2 on a
longsword this way, and would not on independent dice.

### A profile is compared attack by attack

For each attack rolled while one of the feature's effects is in play, the difference from
the same attack without it is held against the closed form's difference, summed by side. An
attack the feature kept from being made counts with the damage it would have done. The two
arms' whole damage was the alternative, and it prices the turns before the effect lands.
A single attack that is off beyond doubt is a fault too, or a Resistance to the foe's
first type declared as one to its second would cancel within the side.

- **In play is read off the log.** Any effect the fight without the feature does not have
  is the feature's. One on the owner alone stands for an aura.
- **`allies` covers the owner when it holds one of the effects too**, since "you and your
  allies" has no root of its own in `targets`.
- **With no `duration`** the attacks compared are those the log credits to the feature
  (§ w3w). Such a feature may answer hits alone, or misses, so each is predicted from the
  d20 the attack without it rolled, and not from the chance of any attack.
- **How long it lasts is a third comparison**: the turns a use holds its creature against
  those the save, the repeat, the deadline and `ends_on_damage` predict. That is where a
  missing `repeat=` shows. The creature's own turns and the others' are counted apart: an
  Armor Class that lasts until your next turn is over before any turn of yours. A use made
  while the last one holds begins from what is known then, or its landing would be charged
  the save twice. The save's ability and DC are compared exactly, since the log has
  them: a DC one off is within 10%.
- **A side no key touches has to be unchanged**, or a buff that also hurts would pass.
- **Damage that is no attack's is not compared**: no key could say it, and an `EXPECTATION`
  of `dealt` measures it.
- **A key no attack of the trial shows** is reported and the profile not passed, as with
  `speed`: a Resistance to Cold beside a true `damage_per_hit` would otherwise ride along.

`closed_form.py` keeps whole distributions and not means, because a halving rounds down.
It shares no code with `engine/damage.py`, and debt #104 has `w8a2` replace it.

### What it cannot see

`speed` is the one key that is not predicted. `concentration`, `max_targets` and the
distance in `targets` are not checked: there is one foe, everyone is adjacent, and nothing
casts before `w5a`.

**`lacks` is the profile's `APPROXIMATED`.** § w3f lists what the vocabulary cannot say, a
paralysis among it, and an author whose correct feature meets one could otherwise neither
pass nor change the harness. The trial is then reported as skipped with the clause, and
fails if the profile turns out to be within the tolerance after all. It excuses a number
that is off and nothing else: a wrong save, a feature never in play and too few attacks
are faults with it as without.

### What is beside the feature

A feature that needs another is measured with that one on in both fights, and what the
other does is not charged to it. Its effects and the ids its saves are against are learned
from the fights without the feature, all of them, since one fight can miss a rare one. A
profile of its own is priced on the attacks rolled while its effect is held, in either
fight, and not on all of them: a foe held until it saves is not held throughout.

The rest has no price in closed form: a rider declares no profile, and Uncanny Dodge's
answers one hit a round and not each. What such a feature changes in the damage of a miss,
a hit and a Critical Hit is measured in those same fights and added. That is exact for one
attack a turn, and a rider once a turn beside a second attack is somewhat overpriced on
it. One that changes how often attacks hit still has to declare it.

### Rage in three modules

With an `EXPECTATION` `rage.py` was over the sixty lines, so `EnterRage` has a module of
its own, as the skill tells an author to do. Leaving `EXPECTATION` out of the count was
rejected here: that rule is debt #91's.

### The separate test author

It wrote the tests of the harness and found fourteen faults, all but one fixed before
review; the damage of a follow-up, above, is the one left as it is. Nine refused a right
declaration, among them the biased dice, a use renewed before it ran out (which the log
does not show, so the trial marks it), an effect spent as the attack is declared, and an
effect on the foe that helps the owner alone. The invariant tests found nothing in the
engine.

### What it costs

About 8 seconds a trial on four cores, which three features do not notice and several
hundred would. Debt #106. A small bonus to hit costs more, since it changes one attack in
eight: a `to_hit` of 1d4 is known to 9% in 200,000 attacks and 5% in 600,000, and its
author is told to raise `attacks`. Accepting a wider interval instead was rejected, since
a profile 10% off could then pass.


## w3j — the canary batch

Ten features by one agent that had the packet and the skill, and was forbidden this file,
`DESIGN.md`, `ROADMAP.md` and `CODING_STANDARDS.md`. Its transcript shows it opened none of
them. `CLAUDE.md` is put into every agent's context, so it had read that; its report says it
followed the skill where the two differ.

**M2's measurement: the frozen registry held, and what surrounds it did not.** Nothing in
the batch needed `hooks/`, `engine/` or `core/`. Four things around them were revised, and
three of the ten features corrected after it.

| Feature | Disposition |
|---|---|
| `rogue.steady_aim`, `rogue.cunning_strike`, `rogue.improved_cunning_strike`, `rogue.trip`, `rogue.evasion` | implemented |
| `rogue.cunning_action` | `NEEDS_HOOK`: no Command is the Hide action (debt #107) |
| `rogue.poison` | `APPROXIMATED`: the Poisoner's Kit is taken to be carried (debt #109) |
| `rogue.withdraw` | `NEEDS_HOOK` and `APPROXIMATED`: the feet and the Disengage go to the turn, not to the one move (debt #108) |
| `rogue.reliable_talent` | `NEEDS_HOOK`: a check does not name a tool (debt #109) |
| `rogue.thief.fast_hands` | `NEEDS_HOOK`, all of it (debt #110), so it has no golden |

Levels 1 to 12, as DESIGN.md's scope has it and `w4e` counts on. The features the map
excludes are not written, Supreme Sneak and Second-Story Work among them.

### What the friction report changed

- **A dummy never stood up.** `Apl.choose()` stands a creature up by itself only when its
  list says nothing of movement, and every list `dummy_apl()` writes does. A Prone dummy
  gave Advantage and attacked with Disadvantage for the rest of the fight, in `sim` as in a
  trial. `docs/questions.md` #29 takes a *build* that says how to move at its word; a
  dummy's list is ours to write, and it now says `stand_up`.
- **How long a use lasts was read fight by fight.** A prediction stopped at the next use
  only in a fight that had seen a use renewed while it held, so which fights stopped
  depended on the dice: Poison was predicted 3.999 turns where 3.573 were measured. It is now asked
  of all the trial's fights at once. Stopping always, as the report suggested,
  is wrong for a use that waits for the last one to end: when the next one comes
  then depends on how long this one held.
- **`lacks` excused the whole profile.** The die Poison costs is no key's, and saying so
  also hid the error above. It is by comparison now (`dealt`, `taken`, `turns`), and the ones not
  named still have to hold. Trip needs none.
- **The separate test author found four more faults** in those changes, all fixed: one
  creature's renewed effect cut the predictions for another's, so it is asked by creature; a trial's
  own entry lost a shared gate to the bare entry of what is beside it, and then kept it when it declined; and `lacks` on a feature
  with nothing to compare was let through.
- **An option with an id of its own.** The skill had `Param` for "which option" and no word
  for options that are separate features. Each effect gates its handler with Cunning
  Strike's id and declares its own `Param`, which the build loader already merges and a trial did
  not. `rogue/trip.py` is the exemplar in the skill's table. Combat Superiority's
  maneuvers are the next of this shape.
- **Smaller**: `with: {trip: true}` is accepted; the skill names `order=`,
  `ctx.damage.replace()`, more `attacks=` and what Prone's profile says; the packet's data path
  and the golden a `NEEDS_HOOK`-only feature does not owe; the map's hooks for Evasion and
  Reliable Talent, which need no late phase (evidence for debt #97).

**A gap names its debt row, and an author cannot open the register.** The skill told them to use the
map's code, and a code the map calls closed has no owner left. A gap no open code covers is now
written `(#new)` and reported; whoever runs the batch opens the row and puts its number in.

Left alone: a `moved_this_turn` on `Creature`, which one feature needs and `on_move` answers;
and counting `EXPECTATION` in the sixty lines, which is debt #91's. Its evidence is that
Poison is at exactly 60 and dropped a measure to fit.

### Two rulings

- **A policy that names more effects than it may** gets the first that can be bought, in the
  build's feature order; a Trip refused for size takes no place. The order written in `with:` is lost when an entry is compiled, no
  rule speaks to it, and an `if:` says it properly. `forgo()` states it.
- **Trip on a target too large** is not bought, so the die is kept. The text has the cost
  paid to "add the effect", and there is none to add. Read the other way it would cost the die for
  nothing: `docs/questions.md` #54.

### Reviewer pass — the canary

`Sneak Attack`'s golden did not change and was derived in § w3k, so it was not run again.

| Golden | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|
| `test_cunning_strike.py` (Cunning Strike, Poison, Trip, Withdraw) | 46 | 43 | 0 | 0 | 3 |
| `test_improved_cunning_strike.py` | 9 | 8 | 0 | 0 | 1 |
| `test_steady_aim.py` | 16 | 16 | 0 | 0 | 0 |
| `test_cunning_action.py` | 11 | 10 | 1 | 0 | 0 |
| `test_evasion.py` | 11 | 11 | 0 | 0 | 0 |
| `test_reliable_talent.py` | 7 | 7 | 0 | 0 | 0 |

**The discrepancy** (`test_cunning_action.py`, EXPECTED_10): with a second Bonus Action the golden
refused a second Disengage and the deriver allowed it. The deriver is right, and the
feature was wrong with its golden: nothing quoted bars it, and the feature did not declare
the restriction. The author had followed the skill's "refuse to pay for it twice", which is
about a state of the feature's own. The override and the refusal are gone.

**Unsettled**: which of too many effects is taken (twice), ruled above; whether a Trip too large to land
is bought, #54; and Trip's profile, whose
`duration` stands for "until it stands up", now in the skill, and whose missing
`their_disadvantage` the comment beside it explains.

**The pass earns its place.** It found on a fresh batch a fault that the author, the linter,
the goldens and the statistical harness had all passed. It stays in the packet.

Clauses neither implemented nor declared: none.

The derivers' workings: [`docs/reviewer-pass/w3j.md`](reviewer-pass/w3j.md).

Sources: `ROADMAP.md` `w3j`, `w4e`, § Task packet template, § The W0 debt register #91, #97,
#107–#110; `docs/questions.md` #29; DESIGN.md § Failing loudly — layered; XPHB 129, 130, 137;
§ w2d, § w2j, § w3g, § w3k, § w3l.

## The M2 / W3 milestone review

Over `w3g`, `w3b`, `w3l` and `w3j` (PRs #138–#141), and the ten debt rows and the one
open question this gate owned. The five questions, then the retro.

### M2 is met

The canary needed nothing in `hooks/`, `engine/` or `core/`, and what it did revise is
revised (§ w3j). Of the API's two candidates for simplifying (§ w3g), a Command's empty
`choices` while on offer and the two scripts of dice in a golden, its friction report names
neither, so both stay.

**Two changes to the engine still come before the first batch**, `w4i` and `w4k` below. Neither
adds a hook or changes one. They are rows of W4 and not of W3, as `w2i` and `w3n` opened their
waves, and every batch depends on them.

### No number moved

`tests/bench/pair.py` against `3804f05`, sixteen launches, the same fight:

| Configuration | Calls | Rate (quartiles) |
|---|---|---|
| `--no-provoking` | 2,645,606 to 2,118,122 (−19.9%) | 0.992 (0.971–1.022) |
| Default | 4,678,599 to 4,040,391 (−13.6%) | 0.911 (0.894–0.946) |

The first is above the floor of 0.94 (§ w2i2), and both are inside the quartiles the last gate
read (§ The plan review after w3f).

### The debt rows

- **#105, a condition cut short by its second application**, goes to `w4i`. The owner has
  ruled on it: a creature stays Unconscious "until every reason for it has ended"
  (`docs/questions.md` #8), and `Downed` already is a second instance for that reason
  (§ w1j). So each application keeps its own end, and the condition acts once. Taking the
  later of the two deadlines instead was rejected: a repeat save belongs to one of them, and
  a save against the one would end the other.
- **#103, the writable `swaps`**, goes with it, being two of the same files.
- **#108, a granted move**, gets `w4k`. Five of W4's features have the wording, and
  three of W5's. Left approximated, each would be written twice, and the approximation is not
  a small one: a Fighter's Tactical Shift would make its whole turn safe to walk.
- **#106, what trials cost.** Measured here on four cores: the suite took 409 seconds, of which
  the seven trials that measure something took 134, Trip 45 of them. (§ w3l's "about 8 seconds" was
  three features at 200,000 attacks each.) A hundred more would add about half an hour to every
  run. `w4j` records a trial that passed with a digest of the code it ran, which works because a
  trial's seeds are fixed. Rejected: a CI job for trials alone, which is a workflow edit and
  still grows; fewer attacks in CI, which decides nothing (§ w3l); and measuring only what the
  PR changed, since the test job checks out one commit and has no base to compare with.
- **#91** is two things. **The counting rule stands**, now ruled at a gate and not by the
  task PR that needed it: the cap is there so that a file can be reviewed in a sitting, and
  a quote or an import costs a reviewer nothing. **The `EXPECTATION` and the functions it calls no
  longer count either.** Poison was at exactly 60 and dropped a measure to fit (§ w3j), so
  the cap was taking checks away; it reads 44 now. `raging.py`'s clause on donning
  Heavy armor is `w4c`'s, which writes in that file. No Command puts armour on, so
  it is a declaration.
- **#94: a golden's expected value is numbers written out**, or a name bound to them, and never
  computed from an input of the test. Every golden already keeps to it (`40 - 5 - 11` is numbers, and
  the `taken` of `test_rage.py` is itself an expected value), so it costs an author nothing, and it closes the class
  `blind.py` cannot see. It is a rule for the reviewer and not a check, since telling an input from
  an expected number is what no check here can do (§ w3k, the coverage limit).
- **#97: 39 rows of the map are `late`, 24 of them in features of levels 1 to 12**, where 43 were
  `late` or `final`. The map was written before `w3r` and `w3s` designed the mutators, and those made most of its reasons
  moot: a type, a factor, a floor, a rule for the dice and a forbidden Advantage hold whatever
  runs after them (§ w3r, § w3s). So 26 rows became `normal`. A row is `late` now if it
  spends something on the result of a roll, or raises its total, and a free bonus could still turn
  it, or if it waits to see the Advantage the others give, as Restore Balance and Brutal Strike do; 22 rows
  of the first shape were `early` or `normal` and joined them. The
  ceiling of about 30 stands for the levels v1 builds.
- **#107, the Hide action, is not a missing Command but a missing place to hide.** The
  action asks for a creature that is Heavily Obscured or behind Three-Quarters or Total Cover, and the
  field has neither, by the owner's own answer (`docs/questions.md` #12). Built, it would be legal
  for a Halfling alone. It is `HIDE` in the map's declared gaps. Since the other
  reading is worth real damage to a Rogue, the owner is asked (#55).
- **#109 and #110** are declared gaps too, `TOOL` and `OBJECT`. No check in a fight uses a
  tool and no object is on the field; five features and one name them.

### Who settles the two subclasses that cast

Eldritch Knight and Arcane Trickster are taken out of `w4d` and `w4e` and are **`w5g`**, after the
spell engine, with the feats that only give or change a spell.

- **Stubbed in W4**, of Eldritch Knight's four features to level 12 only War Bond does something
  without a spell, and Arcane Trickster's three all need one. They would be written once as
  declarations and again as features.
- **`w5a` pulled forward** puts the largest design left in the project ahead of ten batches
  that do not need it, and moves M3 and M4 behind it.
- **What it costs**: M3's martial slice has fourteen subclasses and not sixteen. W6 needs neither,
  so M4 does not move.

### The W4 queue

- **`w4f` is split.** It maps to 34 features to level 12, where a row is sized for 25;
  the subclasses are `w4f2`. The Barbarian has 24, the Fighter without Eldritch Knight 19 besides
  the Battle Master, and the Rogue's remainder 7. The species map to 35, most of them
  one line of Resistance or Darkvision, and stay one row, in two packets.
- **Four rows before the first gate**, one more than `docs/workflow.md` § Plan reviews
  has: that gate is to look at a batch, and `w4a` is the first. Four stand before the last
  one too, because the fourth, `w4g`, is itself the review of the batches; a gate just before it
  would read the same records twice.
- **No seam of W8's is uncut**, and nothing that landed contradicts DESIGN.md but the
  subclass and species counts, corrected. The map lists 35 species traits where the plan said
  about 18, so full coverage is some 650 implementations and not 630.

### Retro

- **Rounds.** `w3b` was clean at its first review. `w3g`, `w3l` and `w3j` each ran to
  the cap, with four to six review commits. `w3l`'s and `w3j`'s findings were nearly all real faults of
  the statistical harness, a program of 2,000 lines whose inputs are open-ended; its
  separate test author had found fourteen before review. Each round also found one the last
  had not, which is what `blind.py` did (§ w3k). W4 writes trials and no harness code, so no
  rule is added.
- **Nothing said how a session runs a batch.** `/next-task` says "write the code and the
  tests", and `w3j` worked out for itself who fills in the packet, who writes, who derives and
  where a gap goes. Ten more rows need the same answer: `docs/workflow.md` § A batch row,
  with a pointer in `/next-task` step 3.
- **Two rules on who writes the tests disagreed.** `CODING_STANDARDS.md` asked for a golden
  that was not its author's, while the packet, § Standing rules, 4 and CLAUDE.md have the author
  write it and the reviewer pass derive it again. The canary showed the second works, finding a fault
  that everything else had passed (§ w3j). The standard now says so.
- **Every debt row the canary opened was a gap the project had decided to leave**, but one. The
  skill told an author to give it a number, and the map already had a form for it: a
  `declare` code with its reason. § A batch row, 4 offers both.
- **This PR's first review was cancelled.** The run its last push started, which skips a draft,
  began in the same second as the one for `ready_for_review`, and the two share a concurrency
  group. `/next-task` step 4 says to wait for it.
- **No workflow edit is proposed.** PR #112, the benchmark gate, still waits for the owner
  (`docs/questions.md` #46), who can merge it once this milestone is on `main`.

Sources: `ROADMAP.md` `w4a`–`w4k`, `w5g`, § Task packet template, § The W0 debt register;
`docs/feature-hook-map.md` § Gaps, § Declared gaps; `docs/questions.md` #8, #12, #46, #55; XPHB
"Hide"; PRs #112, #138–#141; § w1j, § w2i2, § w3d, § w3g, § w3j, § w3k, § w3l, § w3r, § w3s, § The
plan review after w3f.

## w4i — conditions that keep their own ends, and the swaps

### A condition's `Stacking` is `STACK`

The store already had the policy the owner's ruling asks for (`docs/questions.md` #8): `STACK`
holds each application with its own deadline, charges, repeat save and caster, and the
store has announced a condition's gain and its loss by name, and so once, since § w2b.
`creatures/effects.py` keeps its code, and the hot path with it.

What `STACK` does not promise is that the condition *acts* once. That is kept by the clauses:
each of them grants, imposes, fails, vetoes or resists, and doing one of those twice is doing it once.
`Downed` beside `Unconscious` has rested on the same thing since § w1j. A contract test holds
two applications against one, and a clause that adds a number would fail it.

Rejected:

- **Attaching only one application and promoting the next when it ends.** It makes
  acting once structural, and it is wrong for a condition written about its imposer: of two
  dragons, only one would be feared until its fear ended. It also gives every handler a state,
  held and not attached, that nothing else has.
- **`UNIQUE_PER_SOURCE`.** It asks for a caster most conditions have not got, and one
  caster's second application would still shorten its first.
- **A new `Stacking` member** that does what `STACK` does.

Exhaustion declares `REFRESH`, since its own handler counts the second arrival and vetoes it (§ w1h).
Grappled stays `UNIQUE_PER_SOURCE` (§ w2j).

### What followed from it

- **An Unconscious that ends while another is held leaves nobody Prone yet.** "When this
  condition ends, you remain Prone", and it has not ended. It used to give Prone at
  the first of a spell's and `Downed`, which was harmless, and would now have given one for
  each.
- **Poison's `EXPECTATION` counts every poisoning.** Its closed form had a new hit absorbed by the poison
  already there, and one save clear both. Each is now saved against alone. In its trial the
  foe is Poisoned on 36.2% of its turns where the old form said 35.4%, which the trial's precision
  does not tell apart. So the trial passed with either, and the form was corrected from the
  rule and not from a failure.
- **`Downed` stays a class of its own**, though two Unconscious no longer merge: healing ends
  the drop's and leaves a spell's, and the class is how `_wake()` tells them apart.
- **Prone is ended by one standing up**, however often it was given: `StandUp` already removed
  every one held.
- **`features/TEMPLATE.py` is not edited**, though the row named it: it does not describe
  stacking. `poison.py` joins the row.

### The swaps

`ActionEconomy.swaps` is read-only, with `grant_swap()` and `take_swaps()`. An attack
grants its own before it takes what its plan spends, since the plan was priced with it.

### What it cost the benchmark

`tests/bench/pair.py` against `87fdee0`, sixteen launches, the same fight:

| Configuration | Calls | Rate (quartiles) |
|---|---|---|
| `--no-provoking` | 2,121,040 to 2,118,122 (−0.1%) | 0.995 (0.957–1.036) |
| Default | 4,040,391 to 4,046,091 (+0.1%) | 1.055 (1.006–1.210) |

Both differences in calls are within the two values one run can report (§ w1g). What is
new on the attack's path is the two calls that move the swaps.

Sources: `ROADMAP.md` `w4i`; `docs/questions.md` #8; `CODING_STANDARDS.md` § Structural
correctness; XPHB Rules Glossary "Condition", "Unconscious", "Prone"; § w1c, § w1h, § w1j, § w2b, § w2j,
§ w3g, § The M2 / W3 milestone review.

## w4k — a move granted in the middle of a turn

Debt #108; #111 and #112 opened.

### One request, for all the texts that wait on it

`MoveUpTo` is a kind of follow-up, so it happens once the event is over and needs no hook.
Its fields are what the eight texts differ in:

- **`spared`** is `None` for "without provoking Opportunity Attacks", and a list for Maneuvering
  Attack's "from the target of your attack": everybody else may still answer.
- **`reaction`** is for a creature sent on its own Reaction (Maneuvering Attack, Mantle of
  Inspiration, Inspiring Movement). A handler can spend only its owner's, through `costs=`. It is
  spent once there is a step to take, and `on_action` and `on_action_taken` see it, as they do
  every other Reaction (§ w3w). A veto there leaves it unspent, as it does a costed handler's
  and not a Command's. The walk is asked for again after it, since whoever answers may have changed
  what it was planned with.
- **`to`** is where. A policy's choice, `StraightToward` for Brutal Strike's, or `None` to stay.

A Command that grants a walk calls `resolve_follow_up()` itself.

### The feet are a purse of their own

`Allowance` stands in for the walker's `ActionEconomy` along the whole walk: the plan, the price
of each step and the halt after an Opportunity Attack all ask it. So a crawl, Difficult Terrain, a dragged creature,
fear and Speed 0 hold on a granted walk with nothing written twice, and the turn's own
movement and whether that provokes are not touched. The number of feet is fixed when the feature asks;
of what may happen to Speed on the way, only 0 changes it.

Rejected:

- **Granting the feet, walking, and taking back what is left.** Nothing would tell the turn's
  feet from the granted ones while a reaction on the way changes Speed.
- **Walking with `charge=False`**, as a push does. That walk asks no price and does not stop at
  Speed 0.

### Where to is a `move:` clause in a `with:` parameter

A `Param` that `moves` is written in the forms `move:` has. The policy that owns the entry answers, also when
another creature walks, since it is the one who chooses "a willing creature" and where to.

- **It is answered when the walk begins**, unlike every other parameter (§ w3u): the enemy a
  Rogue backs off from is the one nearest after the attack, which may have killed the first.
  `target` and `trigger` are kept as they were when the policy was asked, since those roots
  move before a follow-up does.
- **`hold` is `None`**, so Withdraw's one parameter says both whether and where, and an entry
  that leaves it out buys nothing.
- **`apl/moving.py` holds what reads a clause**, because `features/params.py` needs it and
  `apl/apl.py` imports that.

### What happens on the walk happens on the walk

§ w3t has a walk be no event, so that what an Opportunity Attack starts happens before the
mover's next step, and has what a follow-up starts join the end of the queue. On a granted
walk both cannot hold. The first does: a save against Prone that waited for the end of the walk would
come too late to stop it. `Aftermath.walking()` sets the queue aside for the length of the walk. Such walks
nest, so they have a limit of their own, 10, which a cycle meets well before Python's.

Who may answer a walk is settled before its first step (§ w0g3), and a creature that a
reaction brings beside the walker on the way is not among them. A push or a pull could already do that; a granted
walk makes it likelier. It is on the hot path and rare, so it is debt #112.

What a reaction changes for the walk itself is another matter: the walk had kept to the route
it planned, and could end in the space of a creature moved into it, close on one it fears, or pass
through one no longer Incapacitated. So once anybody has moved or died, or any effect has
begun or ended, the rest of the route is asked about again at every step, and planned again
from there when it cannot be walked, would cost otherwise or more than is left, or was for a target that has moved or died.
A walker in somebody's space goes on out of it first; if the way on is
blocked as well and there is no other plan, it stays there, as one knocked Prone there does. `Aftermath.changes` counts all of these;
everything that moves goes through `walk_provoking()`, and every effect through its store. Asking after
every offer instead cost 3.2% of the default configuration's calls. A walk that still gets nowhere after a
second plan ends there. Each plan has its own audience, so a watcher that declined a step
is asked again if the step is planned again, and whether the walker is Disengaged is read once for each. A route that fear
or a creature had cut short is not lengthened when a reaction takes the cause away: only what was
planned is asked about.

### Straight toward

The direction is taken again at each step, as a pull's is (§ w3t). From a square off the
eight compass directions the walk bends once; after a push it does not, since that leaves
the two on one of them.

### Withdraw

- It no longer declares anything: the walk is immediate, on anybody's turn, and only
  those feet are safe.
- **It costs the die even if there is no step to take**, as when the Rogue is penned in. What stands
  where is known only after the attack, and the die is paid before the damage is rolled.
- **Its trial sends it where it already stands**, since nobody walks in a trial and what is
  measured is the die.

### What a policy still cannot say (#111)

A Rogue with movement left walks back in after a Withdraw on its own turn. The list's
approach, `move: toward ...` or the default, is asked again once the attack is made, and no path
says that no attack is left. Every feature of this kind has it, and so does any plain hit and run. It is the policy
vocabulary's and not this row's, and it is `w4g`'s, before a policy is searched for.

### What it cost the benchmark

`tests/bench/pair.py` against `cf1b982`, sixteen launches, the same fight:

| Configuration | Calls | Rate (quartiles) |
|---|---|---|
| `--no-provoking` | 2,122,236 to 2,121,340 (−0.0%) | 0.982 (0.954–1.035) |
| Default | 4,044,571 to 4,047,891 (+0.1%) | 0.977 (0.922–1.045) |

The default's median is under 0.98, which would be a cost. It is read as the spread: the tests were
being written on the same container, its quartiles are 12% apart, and three earlier runs, which made 0.6% more calls
where this one makes 0.1%, gave 0.993, 0.988 and 0.977. What is new on
the path is one call and one closure per walk, and a comparison of the encounter's count of changes
after each step that somebody watches. That 0.6% was the walk asking twice what it drags.

### Reviewer pass — Withdraw

Only the values that changed were derived again; the rest are § w3j's.

| Golden | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|
| `test_cunning_strike.py` (Withdraw) | 14 | 13 | 0 | 0 | 1 |
| `test_improved_cunning_strike.py` | 2 | 2 | 0 | 0 | 0 |

**Unsettled**: whether Withdraw can be bought at Speed 0. It is not, and the die is kept, by the ruling
§ w3j took for Trip on a target too large: there is no effect to add (`docs/questions.md` #54).

Clauses neither implemented nor declared: none.

The derivers' workings: [`docs/reviewer-pass/w4k.md`](reviewer-pass/w4k.md).

Sources: `ROADMAP.md` `w4k`, § Sequencing principles, 10; `docs/feature-hook-map.md` § Gaps; XPHB 129
"Withdraw", "Tactical Shift", "Remarkable Athlete", "Brutal Strike", "Maneuvering Attack", "Relentless
Avenger", "Mantle of Inspiration", "Inspiring Movement"; § w2c2, § w2e, § w3j, § w3t, § w3u, § w3w.

## w4j — which trials a run measures

The row is the contract. A run measures two trials (`SAMPLE_SIZE`), whatever the number of
features, and the rest are read from `tests/statistical/recorded_<class>.json`.

- **The command is a pytest option**, `--record`, and not a script. It is the same test that
  passes or fails the trial, so a record cannot mean anything else than that test passing,
  and `-k` picks a feature. Each trial is written as it passes, so a run cut short keeps
  what it measured.
- **A trial is digested by its values and not by its lines.** Adding one to a file, or moving
  what several share into a helper, leaves the others' records alone. A value that has no
  spelling of its own, such as a function, is refused: guessed at, it would let a changed
  trial keep its record.
- **The features' modules are found from the types the trial holds**, and every import is
  followed, the engine's into `content/` too. The row's "outside the content" read strictly
  would leave `content/tables.py`, which every `table_value()` runs, in no digest.
- **All of `dndsim` outside `features/` and `content/` counts, the CLI and the tools with it**,
  as the row says. Following imports there instead would spare the trials an edit to
  `cli.py`, and was rejected: what the engine runs is not all reached by an import written
  out, and a digest that misses something is the one fault here that nothing points at.
  `builds/` imports nearly all of `content/`, so an edit to the importer is an engine change here.
- **The sources are read once, when the run starts, and again before a record is written**,
  which has to find the same. The separate test author found that a file edited while an
  earlier trial was measured had its new digest recorded for its old code; and the workers
  import from disk, later, so either copy may be the one that ran. They also found that a class made by a call digests like any other the same call makes,
  so a trial that holds one is refused.
- **The syntax tree is what is hashed**, without bare strings. Its shape is Python's own, so a
  new `.python-version` makes every trial stale too, which it should.
- **What a trial left unmeasured is recorded with it**, so the suite goes on reporting it as
  skipped, and a sampled trial has to leave exactly the same.
- **The sample is drawn by the digest of `src/` and `tests/`**, records included. The run
  before a push and CI's draw the same two, and the next change draws others.

Measured on four cores: the seven trials took 156 seconds of every run, and the two drawn for the
last run took 18; the two longest, Trip and Steady Aim, would take 86. Recording all seven
took 130 seconds, which is what a change to the engine now costs its session, once.

## w4a — weapon masteries

The row is the contract. Eight features in `features/mastery/`, written by one subagent from
a packet (`docs/workflow.md` § A batch row); the count, the stat block and the APL key are the
session's own.

### Who may use a mastery

- **`StatBlock.mastered_weapons` names the kinds of weapon**, as `trained_weapons` does, and
  `uses()` in `features/mastery/use.py` asks both halves of the rule: the wielder has mastered
  the weapon, and the attack has the property, its own or one swapped in or added (§ w3q). A
  swap does not widen the first half: Tactical Master's "a weapon whose mastery property you
  can use" and Battering Roots' "a different mastery property you're using" both ask it.
- **Nick asks its weapon, not the attack.** Its Command is offered before any attack is
  declared, so there is no swap to read. No feature swaps Nick in, and a feature that swapped
  it out would do so on an attack already made for free.
- **A build names each mastery under `features:`**, for § w3o's reasons. The three builds in
  `builds/` name none yet, so no number they report changes; `w4g` integrates the slice.

### The count (debt #72)

`CharacterClass.weapon_masteries` is a number for each level. The class table's column gives
it for the Fighter and the Barbarian and the feature's prose for the other three, and where
both print it they have to agree at the first level. The prose's filter also says that a
Barbarian's are Melee weapons, which its weapon training does not, so `masters_ranged` holds
that. `fighter_gwm_l5.yaml` named three weapons where level 5 has four, the only build the check
found wrong; the fourth is a Halberd it does not carry. `content/classes.py`, `content/tables.py`,
`creatures/stats.py` and `apl/apl.py` were not in the row's cell, which now names what the
done-when needed.

### Rulings

- **What is gated.** Cleave, Push and Topple can cost something: whom to attack, a foe pushed
  out of reach, an ally at range who then has Disadvantage. Graze, Sap, Slow and Vex cannot,
  and are always taken.
- **Cleave's extra attack is marked by an effect.** `MakeAttack` has no way to say "without the
  ability modifier", and `hooks/` is frozen. `Cleaving` is given by the follow-up just before
  the attack, and ends with that attack, at any other's declaration, or with the turn.
- **An extra attack a handler prevents is spent**, Cleave's and Nick's, as a prevented attack
  spends the action it was made with. Nick has no cost to lose, so its Command marks the
  turn's Light attack made; otherwise the policy would be offered it for ever.
- **Nick stays on offer until the turn ends** once the Attack action has earned the extra
  attack. The economy knows no end of an action, and nothing a creature could do in between
  changes what the attack is worth.
- **Which attack is the Nick weapon's** is `docs/questions.md` #56.
- **Slow is one effect a creature holds until the latest of its deadlines**: a second
  wielder's may be over before the first's.
- **Sap's effects are one a wielder**, each with its deadline, and one attack roll uses all of
  them up. Vex's are one a target, held by the wielder.
- **Damage a ward absorbed counts as dealt** for Slow and Vex, as `damage_dealt` counts it.
- **Graze under Vulnerability is `VULN`**, a declared gap: `on_miss` can have damage ignore
  Resistance and Immunity, not Vulnerability, and one feature wants it.
- **Four have no number.** Cleave needs a second foe and Nick a second weapon, which a trial
  does not have, and Push and Slow move nobody there. The trial's owner masters its weapon.

The hot path is untouched but for a field on `StatBlock` that nothing in it reads, so the row
is not priced.

### Disposition

| Feature | Disposition |
|---|---|
| Cleave, Nick, Push, Sap, Slow, Topple, Vex | implemented |
| Graze | approximated: Vulnerability doubles it (`VULN`) |

`dndsim check` with the packet: no findings.

### Reviewer pass — the masteries

| Golden | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|
| `test_cleave.py` | 18 | 17 | 0 | 1 | 0 |
| `test_graze.py` | 10 | 10 | 0 | 0 | 0 |
| `test_nick.py` | 15 | 14 | 0 | 0 | 1 |
| `test_push.py` | 10 | 10 | 0 | 0 | 0 |
| `test_sap.py` | 13 | 13 | 0 | 0 | 0 |
| `test_slow.py` | 14 | 14 | 0 | 0 | 0 |
| `test_topple.py` | 7 | 6 | 0 | 0 | 1 |
| `test_vex.py` | 16 | 15 | 0 | 0 | 1 |

**The deriver's error** (Cleave, EXPECTED_12): it took a mark left over from an attack never made
to be still there after another attack, and so took the modifier off an ordinary one. The
golden is right that an attack Cleave did not grant has its modifier.

**Unsettled**: whether a prevented Nick is spent, ruled above; and how a profile spells what no
key says, for Topple's "until it stands up" and Vex's one attack, which the comments
beside them explain.

Clauses neither implemented nor declared: none.

The derivers' workings: [`docs/reviewer-pass/w4a.md`](reviewer-pass/w4a.md).

Sources: `ROADMAP.md` `w4a`; `docs/feature-hook-map.md` § mastery; `docs/questions.md` #44, #56; XPHB
"Mastery Properties", "Light", "Weapon Mastery"; § w2f, § w2k, § w3o, § w3q, § w3t, § w4j.

## The plan review after w4a

Over `w4i`, `w4k`, `w4j` and `w4a` (PRs #143, #145–#147), the gate that looks at the first
batch of the grind. The five questions, then the retro.

### No number moved

`tests/bench/pair.py` against `87fdee0`, where W4 began, sixteen launches, the same fight:

| Configuration | Calls | Rate (quartiles) |
|---|---|---|
| `--no-provoking` | 2,121,936 to 2,118,422 (−0.2%) | 0.996 (0.985–1.018) |
| Default | 4,040,391 to 4,047,291 (+0.2%) | 0.983 (0.969–0.997) |

§ w4k left open whether the default's 0.977 was a cost or the spread of a busy container.
Over the whole wave it is 0.983 for 0.2% more calls, which is above 0.98, under which § w4k would call it a cost.

### What the next rows had wrong

- **`w4b` and `w4b2` divided the feats between them with two ellipses.** Each named some and
  went on with "…", Polearm Master was in the one that is "not martial-weapon-shaped", and
  Crusher, Piercer, Slasher, Tavern Brawler, Weapon Master, Medium Armor Master and others were in
  neither. The packet asks for an explicit list (`ROADMAP.md` § Task packet template), so the
  two sessions would each have made one, and a feat both left out would have been missed by
  nobody. Of the 57 feats the map lists, the Epic Boons apart, 23 are now `w4b`'s, 25 `w4b2`'s
  and 9 `w5g`'s, by name. Polearm Master and Savage Attacker, which change what a weapon
  does, went to `w4b`, which also keeps both rows within the 25 a row is sized for.
- **Weapon Master meets the count `w4a` built.** `CharacterBuilder.masteries()` asks for exactly
  what the class has, and refuses a class with none. `w4b`'s row says so.
- **A swapped mastery does nothing alone.** Tactical Master and Battering Roots change which
  mastery an attack has, and the mastery's own feature carries it out (§ w4a), so a golden that
  attaches only the first passes a feature that never pushed anybody. `w4c` and `w4d` say
  what to attach.

### Two debts opened

- **#113, the next attack roll alone.** The Advantage of Vex and Steady Aim and the
  Disadvantage of Sap are over after one roll, and no field of a profile says so:
  each has a comment. The trials pass, because a trial measures a profile while its effect
  holds (§ w3l); it is the scorer that would multiply it by the whole duration. It is
  `w8a2`'s and not a row before `w4b`: the XPHB has a handful of such features to
  level 12, each comment has the rule's own words to find it by, and nothing reads
  a profile's length before W8. A field added now would change the frozen vocabulary, DESIGN.md's fixed set,
  the harness and the skill, for the same edit to each profile later.
- **#114, a feature a build has and does not name.** § w3o chose a list written out over one
  derived, when three features existed. Some two hundred are coming, and `fighter_gwm_l5.yaml` already
  names a feat and a Fighting Style whose features `w4b` writes: the build will load without them
  as it does today. `validate` is to say so. Refusing it was rejected, since `w3l`'s with-and-without
  is a build that leaves one out.

### Seams and contradictions

DESIGN.md § Module layout said `features/masteries/` where `features/mastery/` landed, and gave Fighting Styles a directory apart, where the 2024 rules make them feats and `w4b` writes them with the rest; both corrected. Nothing
else that landed contradicts it, and no obligation is left without a row. The one
feature `w4a` declared, Graze, was read against its quote with the seven it called implemented, and
none of those drops a clause.

### Retro

- **`w4a`'s three rounds of fixes all had one rule in them**, an expected
  number's arithmetic in a comment: each found it broken in goldens the last had
  not named, and only the first two had anything else. `tests/contract/test_golden_arithmetic.py` now fails a golden that expects a
  number other than 0 or 1, written in the assertion, in a value built there or bound to a name in it, and holds no comment at all. It would have caught ten tests of `w4a`'s first push;
  it reads the plain ways to write a number and no others, and whether the comment is the working is still the reviewer's to say. Twenty goldens
  broke it and have their comment. It is a test and not a rule of `dndsim check`: the
  tools are part of every trial's digest (§ w4j), and an author runs both.
- **The derivers' workings leave this file.** `w4a`'s were 27,000 characters of its section's
  32,000, and CLAUDE.md sends whoever touches `features/mastery/` to read that section. A collapsed block is
  collapsed for a person and not for an agent. They were for eight features, and some two hundred at that rate would
  double this file. They are in `docs/reviewer-pass/`, one file a task, those of `w3k`,
  `w3j` and `w4k` too, and the skill writes them there.
- **What a stale record costs.** The four trials of `w4a` take 133 seconds to record on four cores and the
  seven before them 130 (§ w4j), some 24 seconds each. Most batches also have work outside `features/`, which makes
  every record stale, and a hundred trials more would be 40 minutes. It is paid once a session if that work
  comes first: § A batch row says so. Narrowing the digest was rejected in § w4j, and nothing measured
  here reopens it.
- **`w4k` reached the cap** on a walk that reactions change under way. Each round's finding was a real fault of a new case of
  the same kind, as `w3l`'s and `w3j`'s were. No rule is added: it was the last engine row
  before the batches.
- **`w4i`** needed one round of fixes and **`w4j`** none. No workflow edit is proposed.

Sources: `ROADMAP.md` `w4b`, `w4b2`, `w4c`, `w4d`, `w4g`, `w5g`, `w8a2`, § The W0 debt register #113, #114, § Task
packet template; `docs/feature-hook-map.md` § feat; DESIGN.md § Module layout, § The perturbation vocabulary
is closed and CI-guarded; PRs #143, #145–#147; § w2i2, § w3f, § w3l, § w3o, § w4a, § w4j, § w4k.

## w4b — fighting styles and martial feats

The row is the contract. Twenty-two features in `features/feats/`, written by three subagents
from packets on disjoint files (`docs/workflow.md` § A batch row): the first's drafts were cut off by a usage limit and
finished in the session that took the pull request over. The Builder's part, `loads_freely` and the
harness are the session's own.

### A feat's own increase (debt #71)

- **Every feat's is applied, and not only this row's.** `Feat.increases` is read from the import
  the same way for all of them, so `w4b2` and `w5g` inherit it. What is left of #71 is
  Resilient, whose choice depends on the saves its taker has.
- **One ability named is applied unasked; a choice is asked for**, and a build that omits it is
  refused. It stops at `Feat.maximum`, 20 or an Epic Boon's 30, where the Ability Score Improvement
  feat's increase past 20 is refused: that one's text gives points to spend elsewhere,
  and a feat's own is part of a feat worth taking without it.
- **`fighter_gwm_l5.yaml` has Strength 18 and not 17**, so the M1 golden deals 35 and not 32.
- **The increase's sentence is in each `SOURCE_REF` as the import's `ability` field spells it
  out**: the dataset has the field and not the sentence, but for Resilient's.
- **Weapon Master has no module.** Its mastery is `weapon_mastery` on the feat's entry in
  the build, beside the class's count (§ w4a) and checked for proficiency alone.

### Loading freely

`Creature.loads_freely` names weapons, as `trained_weapons` does. It answers both of Crossbow
Expert's first sentences, the Loading property and the free hand, which the feat gives together
and for the same three weapons.

`LightAttack` now remembers the weapon of the Attack action when its own draw stows it, as every other attack
did. Nothing could tell before Dual Wielder, whose extra attack comes after the Light property's
and asks which weapon it may not be made with.

### A trial that waits for a Critical Hit

Crusher and Slasher leave an effect after 1 attack in 20. Known to 5%, theirs took five million attacks
and three (145 seconds on four cores for Slasher's), and every run draws two trials to measure
again (§ w4j). `Keen`, in `tests/statistical/trial.py`, gives the owner Critical Hits on 11 to 20, with
the feature and without it, and `Inputs.crit` is that chance, so the declared form is the same and the
trials are 39 and 22 seconds.

### Rulings

- **"Immediately after"** ends with the next attack of the Attack action, another action, a walk or the turn
  (`docs/questions.md` #57), for Hew and Pole Strike. Hew needs the weapon in hand: a thrown one has
  left it. Any action closes them as it starts, and a Grapple or Shove, which resolves no attack, is seen in the attacks left.
  Charger's run, "immediately before", is lost to the same things; any attack of the action may end it, Nick's and an
  Unarmed Strike too, so it hears a Grapple or Shove by the save it forces and counts nothing.
- **"An attack that deals" a type** is read off the damage rolled, so Resistance, Immunity and reductions
  change nothing (`docs/questions.md` #58): Crusher, Piercer, Slasher.
- **"If you remain within 5 feet"** is over for good once they part (`docs/questions.md` #59).
- **What is gated.** Whatever spends a Reaction, moves somebody or is a choice of two. Puncture and
  Hamstring cost nothing and are taken on the turn's first hit they fit; so is Savage Attacker, which is not held
  back for a Critical Hit.
- **Puncture rerolls the die with the most to gain**, of any type, if it shows less than its average, and
  after Savage Attacker. The quote limits the attack and not the die. The additional die of Piercer's
  Enhanced Critical is the largest of the attack's Piercing dice, and a Critical Hit does not double it. The bag does
  not say what type a part that names none deals, so it is worked out from the types there; a weapon retyped to a type
  that one rider names, beside a second rider naming the weapon's, would be read wrong, and nothing makes one.
- **Great Weapon Fighting's 3 and Tavern Brawler's reroll** are for every damage die of the attack, riders'
  included.
- **Unarmed Fighting's die and Tavern Brawler's** take each other's place only when larger, and a build with both rerolls 1s on the
  larger.
- **Dual Wielder's extra attack is beside the Light property's**: Nick and it are two in a turn. It comes of a
  Light weapon, so Two-Weapon Fighting adds the modifier.
- **Interception, Protection and Reactive Strike** take the text's "creature" as an ally, an ally and an enemy.
- **Charger's straight line** is two squares that each come 5 feet nearer (`STRAIGHT`).
- **Six have no trial or a part no trial shows**: Blind Fighting, Charger, Dual Wielder and Two-Weapon Fighting say why
  as text; Hamstring's Speed and Unarmed Fighting's 1d4 are their goldens' alone.

`actions/attack.py` and `creatures/creature.py` are not in the list of `ROADMAP.md` § Sequencing principles,
10, and what they gained is asked of a Loading weapon, a one-handed Ammunition weapon or a Light
attack, so the row is not priced.

### Disposition

| Feature | Disposition |
|---|---|
| Archery, Blind Fighting, Dueling, Great Weapon Fighting, Interception, Protection, Thrown Weapon Fighting, Two-Weapon Fighting, Unarmed Fighting | implemented |
| Crossbow Expert, Grappler, Great Weapon Master, Piercer, Polearm Master, Savage Attacker, Slasher | implemented |
| Defense | approximated: natural armour counts as worn, as for Rage |
| Charger | approximated: a run may bend by 45 degrees (`STRAIGHT`) |
| Crusher | approximated: the push is straight away (`SQUARE`) |
| Dual Wielder | approximated: Quick Draw's second weapon comes after the attack, and may be Two-Handed (`SWAP`) |
| Sharpshooter | needs_hook for Bypass Cover (`COVER`), the rest implemented |
| Tavern Brawler | needs_hook for Improvised Weaponry (`IMPROVISED`), the rest implemented |

`dndsim check`: no findings. With a packet it names the files of the other two and of the session's
own part, all three being in one diff; the only authored files in no allowlist are `protected.py`
and `run_up.py`, which the session split off for the line limit.

### Reviewer pass — the feats

| Golden | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|
| `test_archery.py` | 5 | 5 | 0 | 0 | 0 |
| `test_blind_fighting.py` | 5 | 5 | 0 | 0 | 0 |
| `test_charger.py` | 26 | 26 | 0 | 0 | 0 |
| `test_crossbow_expert.py` | 16 | 16 | 0 | 0 | 0 |
| `test_crusher.py` | 20 | 20 | 0 | 0 | 0 |
| `test_defense.py` | 10 | 10 | 0 | 0 | 0 |
| `test_dual_wielder.py` | 17 | 17 | 0 | 0 | 0 |
| `test_dueling.py` | 8 | 8 | 0 | 0 | 0 |
| `test_grappler.py` | 28 | 27 | 0 | 0 | 1 |
| `test_great_weapon_fighting.py` | 9 | 9 | 0 | 0 | 0 |
| `test_great_weapon_master.py` | 31 | 30 | 0 | 0 | 1 |
| `test_interception.py` | 19 | 19 | 0 | 0 | 0 |
| `test_piercer.py` | 15 | 14 | 0 | 0 | 1 |
| `test_polearm_master.py` | 38 | 38 | 0 | 0 | 0 |
| `test_protection.py` | 17 | 17 | 0 | 0 | 0 |
| `test_savage_attacker.py` | 8 | 8 | 0 | 0 | 0 |
| `test_sharpshooter.py` | 6 | 6 | 0 | 0 | 0 |
| `test_slasher.py` | 22 | 21 | 0 | 0 | 1 |
| `test_tavern_brawler.py` | 16 | 16 | 0 | 0 | 0 |
| `test_thrown_weapon_fighting.py` | 4 | 4 | 0 | 0 | 0 |
| `test_two_weapon_fighting.py` | 10 | 10 | 0 | 0 | 0 |
| `test_unarmed_fighting.py` | 15 | 15 | 0 | 0 | 0 |

A value a deriver gave as a formula of the shared fight's numbers, or a profile it described without
the vocabulary, counts as agreeing when the numbers and the keys make it the golden's.

**Unsettled**, each ruled above: which die Puncture rerolls; whether a thrown weapon can hew; whether
an attack reduced to nothing deals its type. Grappler's profile lasts one minute, which is the longest a
fight is measured for: a grapple lasts until it is escaped, and no key says that.

One test of Dual Wielder's was added after the pass, for the stowed weapon; it expects no number.

Clauses neither implemented nor declared: none. The derivers' workings:
[`docs/reviewer-pass/w4b.md`](reviewer-pass/w4b.md).

Sources: `ROADMAP.md` `w4b`, § The W0 debt register #71; `docs/feature-hook-map.md` § feat, § Declared gaps;
`docs/questions.md` #57–#59; XPHB "Feats"; § w2f, § w2k, § w3l, § w3v, § w4a, § w4j, § w4k.

## w4c — the Barbarian, levels 1 to 12

The row is the contract. Twenty-two features in `features/classes/barbarian/`, written by two
subagents from packets on disjoint files (`docs/workflow.md` § A batch row): the class and the
Berserker, and the other three subclasses. The loader, `active_rage()` and debt #91 are the
session's own. Weapon Mastery is the Builder's (§ w4a).

### A subclass has two names

A build names it as the XPHB prints it, "Path of the Berserker", and its features and table go by the short
name, "Berserker" (§ w3d). The loader compared the two, so no build could name a Barbarian subclass's
feature; until this row there was no such feature, and the one subclass in `builds/`, Champion, has one name for
both. `CharacterClass.subclasses` now gives the short name for the printed one, and `builds/loader.py`
checks by it. `content/classes.py` and `builds/loader.py` were not in the row's cell.

### An option is a parameter

Rage of the Wilds' animal is a `Param` with no default on the entry that enters the Rage, since it is
chosen "whenever you activate your Rage" and not when the character is built. That is the registration the
`w2f` spec correction asked for: the load refuses an entry that names none, or one that is not there. The
Eagle's own Bonus Action takes the same parameter, as a feature's ids share theirs (§ w3u).

### Debt #91

`Raging` quotes the sentence on Concentration it declares, and declares the clause on donning
Heavy armor. `active_rage()` has a module of its own for the sixty lines.

### Rulings

- **Reckless Attack is decided at the first attack roll of the owner's own turn**, taken or not, and never later. A
  Dexterity attack may be that roll, without Advantage itself.
- **Frenzy asks that the Rage was active as Reckless Attack was used**, so entering it after the first attack is too
  late for that turn. It is one roll of the dice, on the first Strength hit.
- **Brutal Strike's roll is spent by a miss**, "one attack roll of your choice". Forceful Blow has no size
  limit, since the text names none.
- **Relentless Rage and the undecided "can"s with nothing to lose are not gated.** A failed save raises the DC too:
  it was a use, and there is none once something else has kept the owner up. "Die outright" is damage left over that reaches the hit point maximum.
  Its uses are a pool of 10⁶ because a pool is what a rest refills, and a feature hears no rest.
- **Primal Knowledge is used whenever the Strength modifier is no worse**, Rage's Advantage left out of the comparison. Its skill proficiency is `SKILL`, undone.
- **Retaliation answers an enemy**, with the first melee weapon held or an Unarmed Strike.
- **Divine Fury counts hits from the Rage on** (`docs/questions.md` #60). It is Radiant without an entry, so that a
  build that does not name it loses nothing.
- **Only Life-Giving Force's temporary hit points vanish with the Rage.** "These" stands in its
  paragraph; Vitality Surge's stay.
- **Branches of the Tree** brings the target to the free space nearest to the owner, and of those as near, nearest to
  where it stood, which is itself occupied. "You can see" of that space is always so on an open field.
- **Battering Roots needs no Rage**, since the text names none.
- **Fanatical Focus is not spent on a failure no reroll changes.**
- **Zealous Presence's saving throws** include death saves and those for Concentration.

### Trials

- **`BearRage` stands in the trials file.** A trial's entry may give only parameters of the features that
  provide its action, and `animal` is a rider's. The harness is the architect's (§ Standing rules, 8), and one trial wants it.
- **A feature has one profile and one `EXPECTATION`**, the Bear's here. The Wolf's and the Eagle's are named in
  a comment, and their goldens are all that shows them.
- **Brutal Strike's trial is against AC 10** and Battering Roots' at level 17: each measures a small difference, and
  those show it in fewer attacks.
- **Ten have no trial** and say why as text or have nothing to measure: movement, saves, checks, Initiative,
  temporary hit points, and a drop to 0.

No file of `ROADMAP.md` § Sequencing principles, 10 changed, so the row is not priced.

### Disposition

| Feature | Disposition |
|---|---|
| Danger Sense, Reckless Attack, Feral Instinct, Instinctive Pounce, Relentless Rage | implemented |
| Frenzy, Mindless Rage, Retaliation | implemented |
| Rage of the Wilds, Vitality of the Tree | implemented |
| Divine Fury, Warrior of the Gods, Fanatical Focus, Zealous Presence | implemented |
| Extra Attack | approximated: an Attack action on another's turn would be two attacks too; nothing takes one there |
| Unarmored Defense | approximated: natural armour counts as worn |
| Fast Movement | approximated: natural armour counts as Heavy, as for Rage |
| Brutal Strike | approximated: a Disadvantage the target or an onlooker imposes comes after the choice (`UNSEEN-DISADVANTAGE`) |
| Branches of the Tree | approximated: the player does not choose the space (`SQUARE`) |
| Battering Roots | approximated: the property is chosen before the hit (`MASTERY-LATE`) |
| Primal Knowledge | needs_hook for the skill (`SKILL`); approximated: other features see the check's own ability (`CHECK-ABILITY`) |
| Aspect of the Wilds | needs_hook: darkness, walls and water (`#39 LIGHT`, `TERRAIN`) |

`dndsim check`: no findings.

### Reviewer pass — the Barbarian

| Golden | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|
| `test_battering_roots.py` | 28 | 28 | 0 | 0 | 0 |
| `test_branches_of_the_tree.py` | 37 | 37 | 0 | 0 | 0 |
| `test_brutal_strike.py` | 34 | 34 | 0 | 0 | 0 |
| `test_danger_sense.py` | 5 | 5 | 0 | 0 | 0 |
| `test_divine_fury.py` | 19 | 18 | 0 | 0 | 1 |
| `test_extra_attack.py` | 11 | 11 | 0 | 0 | 0 |
| `test_fanatical_focus.py` | 20 | 20 | 0 | 0 | 0 |
| `test_fast_movement.py` | 9 | 9 | 0 | 0 | 0 |
| `test_feral_instinct.py` | 4 | 4 | 0 | 0 | 0 |
| `test_frenzy.py` | 17 | 17 | 0 | 0 | 0 |
| `test_instinctive_pounce.py` | 11 | 11 | 0 | 0 | 0 |
| `test_mindless_rage.py` | 7 | 7 | 0 | 0 | 0 |
| `test_primal_knowledge.py` | 12 | 11 | 0 | 0 | 1 |
| `test_rage_of_the_wilds.py` | 30 | 29 | 0 | 0 | 1 |
| `test_reckless_attack.py` | 24 | 24 | 0 | 0 | 0 |
| `test_relentless_rage.py` | 17 | 15 | 0 | 0 | 2 |
| `test_retaliation.py` | 14 | 12 | 2 | 0 | 0 |
| `test_unarmored_defense.py` | 9 | 7 | 2 | 0 | 0 |
| `test_vitality_of_the_tree.py` | 16 | 16 | 0 | 0 | 0 |
| `test_warrior_of_the_gods.py` | 28 | 28 | 0 | 0 | 0 |
| `test_zealous_presence.py` | 30 | 30 | 0 | 0 | 0 |

Values the golden puts in rather than expects, such as dice faces, and a profile's spelling count as agreeing
when they fit. One deriver took the eight shortest goldens, one feature after another, and thirteen the other
thirteen.

**Discrepancies**, both the batch's and both fixed:

- **Unarmored Defense, EXPECTED_3 and EXPECTED_7**: natural armour 13 stayed 13, where the rule gives 15, since natural
  armour is not worn. Nothing said so; the feature now declares it, as Rage and Fast Movement do.
- **Retaliation, EXPECTED_9 and EXPECTED_10**: the foe beyond 5 feet missed, because a Halberd is Heavy and its wielder
  weak, so the distance was never asked. The damage now comes without an attack.

A third golden, the Bear's, went on damaging a hero of 60 hit points after 64; it has 200 now.

**Unsettled**, each ruled above: Divine Fury after a hit before the Rage; Relentless Rage once something else has
kept its owner up; which option a feature's one profile describes; and when Primal Knowledge is declined.

One test of Primal Knowledge's was added after the pass, for a tie, which crashed: a bonus of 0 is refused.

Clauses neither implemented nor declared: none. The derivers' workings:
[`docs/reviewer-pass/w4c.md`](reviewer-pass/w4c.md).

Sources: `ROADMAP.md` `w4c`, § The W0 debt register #91; `docs/feature-hook-map.md` § barbarian, § Declared gaps;
`docs/questions.md` #60; XPHB "Barbarian"; § The `w2f` spec correction, § w3d, § w3u, § w4a, § w4b, § w4j.

## w4d — the Fighter, the Champion and the Psi Warrior, levels 1 to 12

The row is the contract. Eighteen features in `features/classes/fighter/`, written by two subagents from
packets on disjoint files, each in a work tree of its own (`docs/workflow.md` § A batch row): the class and the
Champion, and the Psi Warrior. The Builder's part is the session's own. Weapon Mastery is the Builder's (§ w4a).

### A subclass grants a Fighting Style

A Champion of level 7 has a second Fighting Style feat, and a build had one key for one. `CharacterClass.additional_styles`
gives the level by subclass, read from the subclass's features as the class's own level is, and
`additional_fighting_style:` names the feat. It is owed from that level, as the first is. Four files of the
Builder's were not in the row's cell.

### Heroic Inspiration is an effect with gates

A Champion, a Human and a Musician all give it, so it has a module of its own, `features/heroic_inspiration.py`. It
is an `Effect` and no `Feature`: a registered feature needs an XPHB entry in the map. Each kind of roll has a gate,
since a build that keeps it for a saving throw is another policy than one that spends it on an attack, and the
feature that gives it adds the gates to its `provides()`.

### Rulings

- **Inspiration goes on a roll that failed**, on an Initiative d20 of 10 or less, and on the damage die furthest below its
  average. On an attack that is before the defender's Reactions, "immediately after rolling it".
- **Of two answers to one failure, Inspiration comes first**, then Tactical Mind or Indomitable if it still fails.
  Inspiration is back next turn, for a Champion.
- **Tactical Mind has nothing to answer in Initiative**, which has no DC to fail. Its use is spent once the check has succeeded.
- **Indomitable rerolls a Death Saving Throw too**, which is a saving throw.
- **Tactical Master leaves the Nick that makes the attack part of the Attack action** (`docs/questions.md` #61).
- **Second Wind may be used at full hit points**, for Tactical Shift.
- **Remarkable Athlete's walk follows a Critical Hit on anybody's turn**: the text names none.
- **Two Extra Attacks' profile is one attack more than Extra Attack's**, which a Fighter of its level has and which
  declares the other.
- **Psionic Strike needs a weapon**, so an Unarmed Strike has none, and is damage of its own that no Critical Hit
  doubles. It is spent only when its die is, and never on a target the hit has killed.
- **Telekinetic Thrust asks whether the Strike took hit points**, temporary ones included. Force damage a target
  is immune to, or that is reduced to 0, forces no save.
- **Protective Field reduces before Resistance** (§ w1e), and spends nothing on damage its target is immune to. It
  protects whomever the policy names, not allies alone.
- **Telekinetic Movement moves an ally**, which is willing; one at 0 hit points too. Being transported is no walk,
  so Speed 0 does not stop it.
- **Psi-Powered Leap follows Speed** as it changes during the turn.
- **Guarded Mind** ends every effect giving either condition for one die, after the saves repeated as the turn starts.

### Trials

- **Improved Critical's takes 2,000,000 attacks**: it changes one d20 in twenty.
- **Action Surge's is one round**, the one its use is in, and Telekinetic Thrust's is at level 17, as Topple's.
- **Seven have none** and say why as text: movement, checks, saves and the pool of dice.

No file of `ROADMAP.md` § Sequencing principles, 10 changed, so the row is not priced.

### Disposition

| Feature | Disposition |
|---|---|
| Second Wind, Action Surge, Tactical Mind, Tactical Shift, Indomitable, Tactical Master | implemented |
| Remarkable Athlete, Heroic Warrior | implemented |
| Psionic Power, Protective Field, Psionic Strike, Guarded Mind | implemented |
| Extra Attack, Two Extra Attacks | approximated: an Attack action on another's turn would have as many; nothing takes one there |
| Improved Critical | approximated: a spell's attack without a weapon crits on 19 too (`CRIT-WEAPON`) |
| Psi-Powered Leap | approximated: the flight has no height (`SPEED`) |
| Telekinetic Thrust | approximated: the player does not choose the space (`SQUARE`) |
| Telekinetic Movement | needs_hook for objects (`OBJECT`); approximated: the player does not choose the space (`SQUARE`) |
| Heroic Inspiration, which Heroic Warrior gives | needs_hook: healing dice and dice added to a roll (`ANY-DIE`), and giving a second away (`PLAYER`) |

`ANY-DIE`, `PLAYER` and `CRIT-WEAPON` are new codes of the map, all to declare. `dndsim check`: no findings.

### Reviewer pass — the Fighter

| Golden | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|
| `test_action_surge.py` | 23 | 23 | 0 | 0 | 0 |
| `test_fighter_extra_attack.py` | 12 | 11 | 0 | 0 | 1 |
| `test_guarded_mind.py` | 12 | 12 | 0 | 0 | 0 |
| `test_heroic_inspiration.py` | 42 | 40 | 0 | 0 | 2 |
| `test_heroic_warrior.py` | 9 | 9 | 0 | 0 | 0 |
| `test_improved_critical.py` | 8 | 8 | 0 | 0 | 0 |
| `test_indomitable.py` | 23 | 23 | 0 | 0 | 0 |
| `test_protective_field.py` | 35 | 34 | 0 | 0 | 1 |
| `test_psi_powered_leap.py` | 27 | 27 | 0 | 0 | 0 |
| `test_psionic_power.py` | 19 | 19 | 0 | 0 | 0 |
| `test_psionic_strike.py` | 23 | 22 | 0 | 0 | 1 |
| `test_remarkable_athlete.py` | 16 | 16 | 0 | 0 | 0 |
| `test_second_wind.py` | 21 | 21 | 0 | 0 | 0 |
| `test_tactical_master.py` | 24 | 23 | 0 | 0 | 1 |
| `test_tactical_mind.py` | 19 | 19 | 0 | 0 | 0 |
| `test_tactical_shift.py` | 8 | 8 | 0 | 0 | 0 |
| `test_telekinetic_movement.py` | 36 | 36 | 0 | 0 | 0 |
| `test_telekinetic_thrust.py` | 21 | 21 | 0 | 0 | 0 |

Values the golden puts in rather than expects, and a profile's spelling, count as agreeing when they fit. Seven
derivers took the eighteen goldens between them.

**Discrepancies**: none.

**Unsettled**, each ruled above but the last: which damage die Inspiration goes on; what Two Extra Attacks'
profile counts from; the Strike on a target already dead; Nick under Tactical Master; and whom Protective Field's
one profile names, which is an ally, the owner's own use standing in a comment beside it.

Clauses neither implemented nor declared: none. The derivers' workings:
[`docs/reviewer-pass/w4d.md`](reviewer-pass/w4d.md).

Sources: `ROADMAP.md` `w4d`, `w4b2`, `w4h`; `docs/feature-hook-map.md` § fighter, § Declared gaps;
`docs/questions.md` #61; XPHB "Fighter", "Heroic Inspiration"; § w1e, § w4a, § w4b, § w4c, § w4k.

## The plan review after w4d

Over `w4b`, `w4c` and `w4d` (PRs #149–#151): 62 features, in three batches of the grind. The five
questions, then the retro.

### No number moved

None of the three changed a file of `ROADMAP.md` § Sequencing principles, 10, by the diff of `src/dndsim/` outside
`features/`, so the spike was not run: § The plan review after w4a has the last rates.

### What the next rows had wrong

`w4c` and `w4d` each met work outside its cell, and of one kind: a fact of the build, not a handler, which nothing in
the loader or the Builder had yet. The map calls such a feature `build` and says no more. So the rows left were read against the quotes and the code, `build` rows first.

- **A Monk cannot use Dexterity for an Unarmed Strike.** `attack_ability()` reads the weapon alone, and so does the DC of a
  Grapple or Shove. A feature could add the difference between the two modifiers to the attack and the damage; it was rejected,
  because `ctx.attack.ability` would go on saying Strength to every feature that asks.
- **A Soulknife has no blade.** Its traits are in the dataset's `items.json`, which `content fetch` does not take, so an author
  would have had to write them from memory. And an attack needs its weapon held or carried, where the blade is made for one attack and gone; an Opportunity
  Attack chooses among what is held.
- **Stunning Strike halves the Speed of a target that saves.** Debt #102 said no class feature needs that, and was `w5a`'s, after the Monk.

All three are the engine's or the importer's, which a batch may not touch, so they are one new row, `w4l`, before `w4e` and
`w4f`. It is one row because each is small and the spike is then priced once.

- **`w4d2` counted 20 maneuvers and a level 15 feature.** The map has 18, since Commanding Presence and Tactical
  Assessment are for checks no fight asks for, and Relentless is past the level limit of 12. The dataset's list of options also names five of another
  book's, which `subclass_features()` returns beside the XPHB's; `optional_feature()` refuses them. The row now says which are
  which, and how many a level knows.
- **`w4h` and `w4b2` have a Builder's part their cells did not name**: Hit Point maximum (Dwarven Toughness, Tough),
  Medium Armor Master's 3, a Wood Elf's Speed, and the pool of Hit Point Dice that Durable and Healer spend. The pool
  is `w4b2`'s and the rests that spend and refill it are `w6a`'s.
- **The rows that edit `builds/` or the Builder wait for each other**: `w4d2`, `w4l`, `w4h`, `w4b2`. The one editor of
  `builds/schema.py` that § The `w2f` spec correction asks for is kept by their Depends.
- **A Human's Origin feat has no key in a build.** The map excludes Versatile, Skillful and Keen Senses as build choices, and
  no build can make them. They are `w4h`'s.

### One debt opened

**#115, one profile for all of a feature's options.** § w4c gave Rage of the Wilds the Bear's and named the Wolf's in a comment, so nothing a
program can read says that a Wolf's allies have Advantage. It is `w8a2`'s, with #113 and for its reason: the
vocabulary is frozen, few features have the shape, and nothing reads a profile before W8. The other approximations
the three batches wrote have a code in the map.

### Seams and contradictions

None found in DESIGN.md. Its count of 20 maneuvers is the XPHB's and stands. The gates are spaced again, now that W4 has a row more: after `w4e`, after `w4h`, and the milestone's.

### Retro

- **The `build` rows of a packet are checked before its authors start** (`docs/workflow.md` § A batch row, 5). `w4c` found a subclass's
  short name so, and `w4d` the second Fighting Style. Found after the trials are recorded, such a change costs recording them all again.
- **`w4b` reached the cap on "immediately"**: three of its four rounds found another thing that ends the time Hew, Pole Strike or Charger's
  run has. The authoring skill has had the rule since that row, and `w4d`, which has such a walk in Remarkable Athlete, was
  clean at its first review. Nothing is added.
- **`w4c`** needed two small rounds, a docstring and a tie, and **`w4d`** none.
- **#151 waited five and a half hours with green CI**: its review run failed within a minute, and nobody ran it again until the
  next firing of the watchdog. That is the case `docs/workflow.md` § When the loop is stuck describes. No edit, and no workflow edit is proposed.

Sources: `ROADMAP.md` `w4l`, `w4d2`, `w4e`, `w4f`, `w4h`, `w4b2`, `w6a`, `w8a2`, § The W0 debt register #102, #115;
`docs/feature-hook-map.md` § monk, § rogue, § maneuver, § Excluded; XPHB "Monk", "Soulknife", "Battle Master"; PRs #149–#151; § w3v, § w4b, § w4c, § w4d.

## w4d2 — the Battle Master, levels 1 to 12

The row is the contract. Combat Superiority, Improved Combat Superiority and the 18 maneuvers of the map, in
`features/classes/fighter/battle_master/`, written by two subagents from packets on disjoint files, each in a work tree of
its own (`docs/workflow.md` § A batch row). The second started from the first's pool and Trip Attack. The Builder's part is
the session's own.

### The maneuvers of a build

`maneuvers:` names what the character knows, as the XPHB prints it. `CharacterClass.maneuvers` gives how many by subclass and level,
read from the subclass's own progression in the dataset, and `Catalogue.maneuvers` is the XPHB's 20. The Builder counts
them, and they are owed as a Fighting Style is. A build may name the two no fight asks for, Commanding
Presence and Tactical Assessment: they count, and have no feature. A `maneuver.` id under `features:` has to be of one the
character knows, matched by its printed name, so that no feature declares its name a second time.

Student of War's skill is a choice no build can make. It is `w4h`'s, with the three others of that kind.

### One maneuver per attack

Combat Superiority keeps whether the attack under way has had its one, and each maneuver on an attack asks it. The
first the build names that can be used gets it. A die paid before its attack is that attack's one too: a feint's,
a lunge's and a riposte's (`docs/questions.md` #62).

### Rulings

- **The save DC takes the better of Strength and Dexterity**, and so does Parry.
- **A Critical Hit doubles a die added to the attack's damage**, and not Sweeping Attack's, which is damage of its own.
- **A target larger than Large takes Trip's and Pushing's die**, and makes no save.
- **Precision Attack is spent only where the die can make the attack hit**, which reads the target's Armor Class as Heroic
  Inspiration does (§ w4d).
- **Sweeping Attack's die is spent when the roll would miss the second creature**: it is chosen first.
- **Disarming Attack drops a weapon**: a Shield is worn, not held (§ w2b), and nothing else is in a hand. Its owner may pick the weapon up on its own turn.
- **An ally is willing**, and nobody else. An Unconscious one neither sees nor hears its commander.
- **Commander's Strike is not the ally's maneuver**, so an ally that is a Battle Master may use one of its own. A pair that cannot
  attack costs the attack given up, but neither the die nor the Reaction: the Attack action is paid before a Command reads its `with:`,
  and one refunded would be chosen for ever.
- **Rally's or a feint's Bonus Action is lost** the same way on a creature out of range, and the die kept. Bait and Switch,
  which has no action to lose, is over for the turn.
- **Parry answers damage dealt on a miss** (`docs/questions.md` #63), and spends nothing on damage its owner is immune to.
- **Riposte waits until the attack is over**, since another feature may still turn the miss into a hit. It answers enemies, and
  is never a throw. Its die ends with an attack that is no riposte, when that one was prevented.
- **A lunge's move is any walk of the owner's own**, of one square or more, with nothing done between it and the hit.
- **Bait and Switch is a move of the owner's and none of the ally's.** It costs 10 feet to one that crawls, and neither may end
  nearer to what it fears.

### Found in the session's own reading

- **Ambush asked for the skill `Stealth`** where every skill is written in lower case, so half of it could never have fired.
  Its golden wrote the same capital, so it passed: a golden that supplies the word the feature compares with cannot catch the
  feature's being wrong. Nothing checks `skill=` against `SKILLS`.
- **A prevented riposte left its die** for the next attack of that turn.
- **The weapon a disarmed creature kept** moved to its main hand.

### Trials

- **Four have none**: Ambush, Sweeping Attack, Lunging Attack and Rally say why as text.
- **Bait and Switch's puts the ally on its owner's square**, the one place within the owner's reach of the foe that is within 5 feet.
  It measures the bonus to AC; the goldens have the switch.
- **All 52 records there were are measured again**, for the Builder's change.

No file of `ROADMAP.md` § Sequencing principles, 10 changed, so the row is not priced.

### Disposition

| Feature | Disposition |
|---|---|
| Combat Superiority, Improved Combat Superiority | implemented |
| Ambush, Disarming Attack, Distracting Strike, Goading Attack, Maneuvering Attack, Menacing Attack, Precision Attack, Pushing Attack, Trip Attack | implemented |
| Commander's Strike, Evasive Footwork, Feinting Attack, Lunging Attack, Parry, Rally, Riposte | implemented |
| Bait and Switch | approximated: once a turn (`AGAIN`); two of different sizes trade the low corners of their spaces, or do not switch (`SQUARE`) |
| Sweeping Attack | approximated: the second creature's Armor Class is without what is added only as it is attacked (`DECLARED-AC`) |

`AGAIN` and `DECLARED-AC` are new codes of the map, both to declare. `dndsim check`: no findings.

### Reviewer pass — the Battle Master

| Golden | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|
| `test_ambush.py` | 13 | 13 | 0 | 0 | 0 |
| `test_bait_and_switch.py` | 47 | 40 | 0 | 0 | 7 |
| `test_combat_superiority.py` | 34 | 34 | 0 | 0 | 0 |
| `test_commanders_strike.py` | 44 | 42 | 2 | 0 | 0 |
| `test_disarming_attack.py` | 20 | 20 | 0 | 0 | 0 |
| `test_distracting_strike.py` | 17 | 17 | 0 | 0 | 0 |
| `test_evasive_footwork.py` | 24 | 24 | 0 | 0 | 0 |
| `test_feinting_attack.py` | 23 | 23 | 0 | 0 | 0 |
| `test_goading_attack.py` | 12 | 12 | 0 | 0 | 0 |
| `test_improved_combat_superiority.py` | 6 | 6 | 0 | 0 | 0 |
| `test_lunging_attack.py` | 29 | 29 | 0 | 0 | 0 |
| `test_maneuvering_attack.py` | 19 | 19 | 0 | 0 | 0 |
| `test_menacing_attack.py` | 14 | 14 | 0 | 0 | 0 |
| `test_parry.py` | 32 | 32 | 0 | 0 | 0 |
| `test_precision_attack.py` | 22 | 22 | 0 | 0 | 0 |
| `test_pushing_attack.py` | 17 | 17 | 0 | 0 | 0 |
| `test_rally.py` | 24 | 22 | 0 | 0 | 2 |
| `test_riposte.py` | 24 | 24 | 0 | 0 | 0 |
| `test_sweeping_attack.py` | 18 | 17 | 0 | 0 | 1 |
| `test_trip_attack.py` | 26 | 25 | 0 | 0 | 1 |

Values the golden puts in rather than expects count as agreeing when they fit, and so do two spellings of one value. Five
derivers took the twenty goldens between them. One of them saw the first lines of three profiles of `features/mastery/` in a
search that ranged too wide, so the three profiles it derived (Distracting, Goading and Menacing) are not fully blind.

**Discrepancies**: two, both of `test_commanders_strike.py` and of a ruling above that its deriver was not given. A pair that
cannot attack costs the attack given up, where it read the Command as refused; and a Reaction refused keeps the die, where it read
the die as spent on the order. The goldens stand on the ruling.

**Unsettled**, each ruled above or declared: what a policy that names a creature too far away pays (Bait and Switch and Rally,
five values); how two of different sizes switch (three); Sweeping Attack's die on a roll that would miss; how long Trip's Prone
is said to last in its profile; and whom Bait and Switch's one profile names, which is the ally or the owner.

Clauses neither implemented nor declared: the space two of different sizes switch to, since declared. The derivers' workings:
[`docs/reviewer-pass/w4d2.md`](reviewer-pass/w4d2.md).

Sources: `ROADMAP.md` `w4d2`, `w4h`; `docs/feature-hook-map.md` § maneuver, § Declared gaps; `docs/questions.md` #62, #63;
XPHB "Battle Master"; § w1e, § w2b, § w4a, § w4d, § w4j.

## w4l — what an attack is made with, and Speed halved

Debt #102. The row is the contract; this is why the answers have the shape they do.

**The row's Produces cell omitted** `creatures/character.py`, where proficiency and mastery are settled, `engine/turn.py`,
which offers the attacks, and `features/base.py`, where a feature says what it makes. It is corrected in the same diff, with three
features that read what changed: `strike_with()`, Grappler and Soaring, each below.

### Dexterity is asked of the creature, at each attack

- **`dexterous_with` is a question and not a set of names**, as `loads_freely` is (§ w4b). Martial Arts holds "while you are
  unarmed or wielding only Monk weapons and you aren't wearing armor or wielding a Shield", and what a Monk wields changes in a fight.
- **It cannot take a Ranged weapon's Dexterity away**, so the feature does not have to say no to one.
- **`unarmed_dc()` asks `attack_ability()`** of the Unarmed Strike, so the DC and the attack cannot part. Grapple, Shove, the
  Opportunity Attack's three, Grappler's Punch and Grab, and an escape from a grapple nobody's hand holds all call it.
- **`strike_with()` took the Dexterity out again.** Dice in the place of an Unarmed Strike's damage are written "plus your Strength
  modifier", and the Monk's rule puts Dexterity in the place of that. It now adds the modifier the creature's
  Unarmed Strike has.

Rejected: a feature that adds the difference of the two modifiers (§ The plan review after w4d).

### A made weapon is in the hand for the attack alone

- **`Creature.makes` lists them**, beside what is held and what is carried. `offers()` reads it, so
  `with: weapon:` names one as it names any other.
- **It is held while the attack is made**, since "in your free hand" is what Dueling and its like ask about, and gone before
  what the attack started happens. Unconscious in the middle of the attack, its maker drops nothing.
- **A made weapon is known by its name**, not by being equal: the second Psychic Blade has another die.
- **A free hand is one with neither an item nor a grappled creature in it.** `hands_filled` on the effect tells the
  `Creature` so, which may not import `actions/`. A weapon drawn still does not ask about a grapple, as before.
- **The Attack action's own unequip may free the hand**, as it does for a weapon drawn (§ w3v); an Opportunity Attack has none.
- **An Opportunity Attack takes it before the fist and after a weapon held.** No policy names the weapon of an
  Opportunity Attack yet, and which is better between a Shortsword and a blade is nothing the engine should judge.
- **`reach_ft` does not read it**: the one there is reaches as far as a fist, and no effect lengthens the one
  without the other.
- **What a feature makes at another cost is a subclass of `Attack`**, which needed nothing more.

### Its traits are imported, and the build hands them over

- **`items.json` is fetched for one entry.** `made_weapons()` takes each XPHB weapon in it, today the Psychic Blade.
  They are a table of their own in the `Catalogue`, so no build can be equipped with one. Data fetched
  before has to be fetched again, and the error says so. CI's cache is keyed by the file that lists them.
- **A feature names what it makes in `MAKES`**, and the loader gives the Builder the weapon. The feature
  could not look it up itself: it is handed the class tables and nothing else.
- **Its mastery comes with it.** The dataset's entry says it "doesn't count against the number of properties you can use with Weapon
  Mastery", so the Builder adds it beside the ones chosen. Proficiency is by category, as for any weapon.

### Speed is scaled last, and rounded once

- **Added first, then doubled and halved**, whichever effect began first. The text gives no order (`docs/questions.md` #64).
- **Two flags and not a factor**, since the texts have these two and the freeze is of what they have.
- **One rounding.** Halving twice and rounding each time comes to the same, but halving 35 and doubling it would give 34.
- **Every special speed is halved with it** (XPHB "Speed", Changes to Your Speeds), and movement left follows, since it
  is read from the Speed now (§ w3v).
- **Soaring's Fly Speed is `FLIES_TIMES_SPEED`**, twice the Speed now, taken once that is settled. Written in feet, as § w4d had it, it
  would be halved a second time, or come out one foot over twice an odd Speed's half.

### What it cost the benchmark

`tests/bench/pair.py` against `cb26a4c`, sixteen launches, the same fight:

| Configuration | Calls | Rate (quartiles) |
|---|---|---|
| `--no-provoking` | 2,118,422 to 2,118,422 (0.0%) | 1.008 (0.977–1.019) |
| Default | 4,047,291 to 4,047,291 (0.0%) | 1.001 (0.993–1.018) |

Of what the path runs, `attack_ability()`, `_pace_now()`, `_plan()` and `_swung()` read an attribute or two more, and `grips()` one
property for each grapple held. The first cut made `grips()` a list comprehension, which on Python 3.11 is a call each time:
19,491 calls on the default configuration, 0.5% of it. It is a loop again.

`builds/barbarian_l2.yaml` and `builds/fighter_gwm_l5.yaml` give the same results seed by seed as `cb26a4c`, over 200 seeds;
so does `builds/rogue_l3.yaml` with an `apl:` that attacks, without which it is refused (debt #99).

Sources: `ROADMAP.md` `w4l`, `w4e`, `w4f`; `docs/questions.md` #64; XPHB "Monk", "Soulknife", "Speed", "Unarmed Strike",
"Attack"; § w2j, § w2k, § w3v, § w4b, § The plan review after w4d.

## w4e — the Assassin and the Soulknife, levels 1 to 12

The row is the contract. Seven features, in `features/classes/rogue/assassin/` and `features/classes/rogue/soulknife/`, written
by one subagent from a packet (`docs/workflow.md` § A batch row). The `build` rows of the map needed nothing new of the
Builder: the blade is § w4l's, and the Soulknife's dice are in the imported tables. Steady Aim changed, since Roving Aim is
a clause about it.

### Rulings

- **A creature has taken a turn once its first has begun** (`docs/questions.md` #65).
- **The Assassin's extra damage goes with the Sneak Attack dealt**, also on another's turn and when Cunning Strike gave up dice.
  It is a number, so no Critical Hit doubles it.
- **The second blade needs a hand other than the first's, free now.** The hand that made the first is remembered, since it may
  have taken something up. A creature grappled is taken to be in the other hand: the engine does not say which holds it.
- **"After you attack with the blade on your turn"** is any attack with it there, an Opportunity Attack included, hit or miss.
- **Homing Strikes and Psi-Bolstered Knack roll no die that none of its faces could make enough.** The die would be kept, so the
  player loses nothing by it.
- **A teleport goes as far as the roll allows.** The player throws after rolling and the policy names its feet before, so a low roll
  lands short of them. With no free space on the line at the highest face, the Bonus Action is lost and the die kept; with one
  only the roll fell short of, the die is expended and nobody moves.
- **Toward a creature ends beside it**, and passes over whoever is between.
- **A Blinded Soulknife sees as far as its Blindsight.** One that sees no space cannot throw, and keeps its Bonus Action.
- **Steady Aim's profile gives a Rogue with Roving Aim the Speed it has**: `speed` is what the creature is left with.

### A policy names the blade

An `attack` row with no `with: weapon:` uses what is held (§ w2k), so a Soulknife with empty hands makes no attack by one. That is
right for the row, and an author found it only as a trial of 0 damage: the authoring skill says it now. A trial's owner has a weapon in
hand and no field for one it makes, so `EmptyHanded` in the trials file takes its place, as `Keen` does for Critical Hits,
and no other trial's record went stale.

### Trials

- **Assassinate's is two rounds**, one with it and one without.
- **Homing Strikes' is eight**, as long as its dice last.
- **Four have none**: Infiltration Expertise, Psionic Power, Psi-Bolstered Knack and Psychic Teleportation say why as text.

No file of `ROADMAP.md` § Sequencing principles, 10 changed, so the row is not priced.

### Disposition

| Feature | Disposition |
|---|---|
| Assassinate, Psionic Power, Psychic Blades, Homing Strikes | implemented |
| Infiltration Expertise | needs_hook: Masterful Mimicry (`SOCIAL`); Roving Aim is implemented |
| Psi-Bolstered Knack | needs_hook: a check with a tool (`TOOL`) |
| Psychic Teleportation | approximated: the player does not choose the space (`SQUARE`) |

`SOCIAL` is a new code of the map, to declare. `dndsim check`: no findings.

### Reviewer pass — the Assassin and the Soulknife

| Golden | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|
| `test_assassinate.py` | 20 | 19 | 0 | 0 | 1 |
| `test_homing_strikes.py` | 26 | 26 | 0 | 0 | 0 |
| `test_infiltration_expertise.py` | 12 | 11 | 0 | 0 | 1 |
| `test_psi_bolstered_knack.py` | 18 | 18 | 0 | 0 | 0 |
| `test_psychic_blades.py` | 32 | 32 | 0 | 0 | 0 |
| `test_psychic_teleportation.py` | 51 | 51 | 0 | 0 | 0 |
| `test_soulknife_psionic_power.py` | 19 | 19 | 0 | 0 | 0 |

Values the golden puts in rather than expects count as agreeing when they fit. Two derivers took the seven goldens between them.

**Discrepancies**: none.

**Unsettled**, both a profile's spelling: whether Assassinate's extra damage is a `damage_per_hit`, which it is not, being a
rider on a Sneak Attack (its trial's `lacks` says so); and whether Steady Aim with Roving Aim gives `speed` or leaves it out, ruled above.

Clauses neither implemented nor declared: none. The derivers' workings:
[`docs/reviewer-pass/w4e.md`](reviewer-pass/w4e.md).

Sources: `ROADMAP.md` `w4e`; `docs/feature-hook-map.md` § rogue, § Declared gaps; `docs/questions.md` #65; XPHB "Assassin",
"Soulknife"; § w2k, § w3v, § w4d, § w4l.

## The plan review after w4e

Over `w4d2`, `w4l` and `w4e` (PRs #153–#155): 27 features, and the engine's part of the Monk and the Soulknife. The five
questions, then the retro.

### No number moved

`w4l` is the one of the three that changed a priced file, and its ratios are 1.008 and 1.001 (§ w4l). The spike was not run again.

### What the next rows had wrong

The XPHB text of the Monk, of the ten species and of `w4b2`'s feats was read against the map and the code.

- **`w4f` stands as it is.** What its `build` rows need is there: `dexterous_with`, `Armour.unarmoured()`, a Speed as Fast Movement has
  it, and the class table. A Flurry is Unarmed Strikes folded into one Command.
- **Nothing says who stands in an area of effect.** Elemental Burst (`w4f2`) and Breath Weapon (`w4h`) are the first features with
  one. `core/geometry.py` gives the squares, and no code outside it asks for them. Two authors would each write it, and a Large creature half
  inside is where they would differ. `w4f2`'s session writes it once, and `w4h` now waits for `w4f2`. It is in `features/` since a batch
  may not touch `engine/`; `w5a` may move it when spells need it. Rejected: a 🔒 row of its own, for one
  function that changes nothing the engine does.
- **A build is not refused a feature its character does not have** (debt #116). Tried on `builds/fighter_gwm_l5.yaml` with its feat changed to an
  Ability Score Improvement: `feat.great_weapon_master`, `feat.sharpshooter` and `feat.polearm_master` all loaded. § w3o chose a written
  list so that a feature can be left out of a comparison, which is no reason to let one in. It is `w4h`'s, which edits the loader and brings the first
  features of a species. #114 is the other direction, and is reported, not refused.
- **A trait's choice has no way to the feature.** A build key for a Dragonborn's ancestry needs more than the schema and the loader:
  `Feature` is handed its owner and the tables. `w4h` names `features/base.py` now.
- **Savage Attacks is no trait of the XPHB's**: its Orc has Adrenaline Rush in that place. DESIGN.md and `w4h` named it, and DESIGN.md counted
  18 traits where the map has 35.
- **Large Form was said to fit the feature API.** Its Speed and its Advantage do. Its size does not, since a creature's footprint is its
  stat block's. It is declared, with `FORM`.

### Two debts opened

**#116**, above. **#117, the combat spells a trait or a Monk's subclass gives.** `w5f` writes spells and `w5g` gives them to two subclasses and to
feats, and no row gave a Tiefling its Fire Bolt or the Warrior of Shadow its Darkness. They are `w5g`'s.

### Seams

None found uncut.

### Retro

- **A skill's name is checked** (`tests/contract/test_skill_names.py`). § w4d2 found Ambush comparing with `Stealth`, which no skill is
  called, and its golden had the same capital. The test reads what each feature compares with a `.skill` or `.skills`.
- **#153 stood mergeable for two hours.** Its clean verdict came at 02:27, its CI turned green at 02:30, and it was merged at 04:34, as the
  watchdog's next firing began. `docs/workflow.md` § When the loop is stuck and `/next-task` step 5 now say that a session which reads a
  clean verdict while CI runs waits for the run.
- **The reviewer found nothing in the three**, in five reviews. What was wrong in them the sessions found in their own reading, or the derivers did. No standard changes.
- **Every claim turns `human-merge-required` red**, since its commit changes no file and the job refuses an empty diff. The next push
  clears it. No workflow edit is proposed.

Sources: `ROADMAP.md` `w4f`, `w4f2`, `w4h`, `w5g`, § The W0 debt register #114, #116, #117; `docs/feature-hook-map.md` § monk, § species,
§ Declared gaps; DESIGN.md § Settled decisions; XPHB "Monk", "Warrior of the Elements", "Dragonborn", "Goliath", "Orc", "Tiefling"; PRs #153–#155;
§ w1d, § w3o, § w4d2, § w4l, § w4e.

## w4f — the Monk, levels 1 to 12

The row is the contract. Eighteen features of the class itself, in `features/classes/monk/`, written by one subagent from a
packet (`docs/workflow.md` § A batch row). The `build` rows of the map needed nothing new: the weapon training, the three
columns of the class table, `dexterous_with` (§ w4l) and `Armour.unarmoured()` were there.

### Rulings

- **Only the three benefits of Martial Arts ask for Monk weapons, no armor and no Shield.** Flurry of Blows, Patient Defense, Step of the
  Wind and Stunning Strike do not: their text has no such condition.
- **Nobody walks between two strikes of a Flurry of Blows.** XPHB "Attack", Moving between Attacks, is about the attacks of the
  Attack action, and a Flurry is a Bonus Action.
- **A strike that can no longer be what the policy chose is a damage strike**, at the creatures it named and then at any enemy in
  reach. The policy chose before the first one landed, and losing the strike is never what a player would do.
- **The damage Deflect Attacks throws back is the type it deflects most of** (`docs/questions.md` #66), and **Resistance
  does not finish the reduction for it** (#67).
- **An ally is willing**, also at 0 hit points, as for Telekinetic Movement (§ w4d). The batch had left an Unconscious one behind, and
  the reviewer pass changed it. A policy takes nobody along unless it names somebody.
- **Self-Restoration ends the condition, whoever gave it**: a creature has a condition or it has not.
- **Nothing is paid for what would do nothing**: a Stunning Strike on a creature this Monk has Stunned, a second Patient Defense while
  both its benefits are up, a Step of the Wind at Speed 0, Uncanny Metabolism with nothing to regain, Deflect Attacks on
  damage the Monk is immune to.

### Trials

- **Ten, none with `lacks=`.** Eight features have none and say why as text: nobody walks, rolls Initiative, or gives a condition in
  a trial, and Martial Arts and Monk's Focus are what the others read.
- **`Spared`** stands beside Stunning Strike. A trial counts an effect of the feature's on the foe as its profile holding, and a
  successful save leaves one that is not the profile's. What a success is worth is still measured, by the `EXPECTATION`.
- **`ThirdStrike`** hands Heightened Focus's choices to the Command it rides, as a build does.

No file of `ROADMAP.md` § Sequencing principles, 10 changed, so the row is not priced.

### Disposition

| Feature | Disposition |
|---|---|
| Bonus Unarmed Strike, Martial Arts Die, Dexterous Attacks, Monk's Focus, Patient Defense, Uncanny Metabolism, Deflect Attacks, Stunning Strike, Empowered Strikes, Evasion | implemented |
| Martial Arts, Unarmored Movement | approximated: natural armour counts as worn |
| Unarmored Defense | approximated: the same, and a Shield taken up or laid down in a fight, which no Command does |
| Flurry of Blows | approximated: what each strike does is chosen before the first (`STEPS`) |
| Extra Attack | approximated: an Attack action on another's turn, as the other classes' |
| Heightened Focus | approximated: the companion is put down after each walk, in a space the player does not choose (`SQUARE`) |
| Step of the Wind | needs_hook: the doubled jump (`SPEED`); the rest is implemented |
| Self-Restoration | needs_hook: days without food (`DAYS`); the rest is implemented |

`STEPS` and `DAYS` are new codes of the map, to declare. `dndsim check`: no findings.

### Reviewer pass — the Monk

| Golden | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|
| `test_monk_bonus_unarmed_strike.py` | 20 | 20 | 0 | 0 | 0 |
| `test_monk_deflect_attacks.py` | 29 | 28 | 0 | 0 | 1 |
| `test_monk_dexterous_attacks.py` | 10 | 10 | 0 | 0 | 0 |
| `test_monk_empowered_strikes.py` | 7 | 7 | 0 | 0 | 0 |
| `test_monk_evasion.py` | 9 | 9 | 0 | 0 | 0 |
| `test_monk_extra_attack.py` | 5 | 5 | 0 | 0 | 0 |
| `test_monk_flurry_of_blows.py` | 19 | 19 | 0 | 0 | 0 |
| `test_monk_heightened_focus.py` | 17 | 16 | 0 | 0 | 1 |
| `test_monk_martial_arts.py` | 9 | 9 | 0 | 0 | 0 |
| `test_monk_martial_arts_die.py` | 16 | 16 | 0 | 0 | 0 |
| `test_monk_monks_focus.py` | 11 | 11 | 0 | 0 | 0 |
| `test_monk_patient_defense.py` | 19 | 17 | 0 | 0 | 2 |
| `test_monk_self_restoration.py` | 8 | 8 | 0 | 0 | 0 |
| `test_monk_step_of_the_wind.py` | 14 | 12 | 0 | 0 | 2 |
| `test_monk_stunning_strike.py` | 25 | 25 | 0 | 0 | 0 |
| `test_monk_unarmored_defense.py` | 9 | 9 | 0 | 0 | 0 |
| `test_monk_unarmored_movement.py` | 12 | 12 | 0 | 0 | 0 |
| `test_monk_uncanny_metabolism.py` | 8 | 8 | 0 | 0 | 0 |

Three derivers took the eighteen goldens between them. A value the golden puts in, and a profile whose content the deriver gave without its
spelling, count as agreeing when they fit.

**Discrepancies**: none.

**Unsettled**, each ruled above: the type thrown back of an attack with two; whether an Unconscious ally is willing, where the golden said
no and now says yes; and the second Patient Defense and the two Steps of the Wind that would buy nothing. The deriver would have
allowed the second Patient Defense, since the quote does not forbid it.

Clauses neither implemented nor declared: none. The derivers' workings:
[`docs/reviewer-pass/w4f.md`](reviewer-pass/w4f.md).

Sources: `ROADMAP.md` `w4f`; `docs/feature-hook-map.md` § monk, § Declared gaps; `docs/questions.md` #66, #67; XPHB "Monk", "Attack",
"Unarmed Strike", "Dodge"; § w4d, § w4l.

## w4f2 — the Monk's four subclasses, levels 1 to 12

The row is the contract. Fourteen features in `features/classes/monk/`'s `mercy/`, `elements/`, `open_hand/` and `shadow/`, written by one
subagent from a packet (`docs/workflow.md` § A batch row), after `features/areas.py`, which the session wrote.

### An area of effect

- **A creature is in an area that covers one of its squares.** The glossary does not say how much of a Large creature has to be inside, and one
  square is what reach and every other distance here ask (§ w1d).
- **All three are aimed from the nearest pair of squares.** A Sphere's centre is then within range exactly when the creature is.
- **A Sphere holds its caster and its caster's allies**, as "each creature in the Sphere" says. A Cone and a Line leave out who makes
  them, whose space is their point of origin.
- **A Cone or a Line can miss the creature it points at**, since each takes one of eight directions (§ w1d).

### What the map had wrong

- **Manipulate Elements and Shadowy Figments are excluded.** Each is one cantrip, Elementalism and Minor Illusion, that nobody casts for
  its effect on a fight. The map called them facts of the build, and no build holds a cantrip.
- **Implements of Mercy is no choice**: it is proficiency in Insight and Medicine, which no build can have. It joins Student of War in `w4h`.
- Hand of Harm asks whether the strike dealt damage, so it is at `on_attack_resolved` and not `on_hit`.

### Rulings

- **One use of Flurry of Healing and Harm covers all the strikes replaced in one Flurry**, beyond the one Hand of Healing replaces for nothing
  (`docs/questions.md` #68). A free Hand of Harm takes a use of its own.
- **A strike of a Flurry is known by the feature that makes it**: `FlurryOfBlows.striking`, asked by `of_a_flurry()`. Heightened Focus's third
  strike is one, and an Opportunity Attack is not.
- **The Flurry that heals is a Command of its own.** It needs no enemy within reach, and a bare `monk.flurry_of_blows` row must
  not begin to pay for a Flurry against nobody.
- **A Command whose `Param`s name nobody it can help is taken and does nothing**: its action is gone, its Focus Point is not. What a
  policy chose is not known while it is asked whether it may choose (`_permits()`).
- **Hand of Harm follows the strike** (`DEALT`). Added at `on_hit` it would be halved with the strike and roll for Concentration once, as the
  rule has it, but would expend a point on a strike that turns out to deal nothing. The player decides after the damage.
- **An element wins over Force** when a policy has both Elemental Strikes and Empowered Strikes.
- **Nothing is paid for what would do nothing**: Elemental Attunement while it lasts, Wholeness of Body at full Hit Points.
- **Shadow Step cannot be used**, since no square is in Dim Light (`LIGHT`). Improved Shadow Step removes the requirement, so the teleport
  and the Advantage are built there. Its Advantage waits through a Grapple or a Shove, which is no attack roll.
- **"Immediately after" a Bonus Action ends with the next attack, action, walk or turn**, as for Great Weapon Master.

### Trials

One `lacks=`: Improved Shadow Step's one attack with Advantage, which no profile key says, reads 30% low. Its `EXPECTATION` holds.
Open Hand Technique's profile is Topple's.

`recorded_monk.json` was measured again where `Flurry` changed. No file of `ROADMAP.md` § Sequencing principles, 10 changed, so the
row is not priced.

### Disposition

| Feature | Disposition |
|---|---|
| Hand of Healing, Physician's Touch, Flurry of Healing and Harm, Elemental Attunement, Open Hand Technique, Wholeness of Body | implemented |
| Hand of Harm | approximated: its damage follows the strike's (`DEALT`) |
| Elemental Burst | approximated: centred on a creature (`SQUARE`) |
| Improved Shadow Step | approximated: the space is the nearest one beside a creature (`SQUARE`) |
| Stride of the Elements | approximated: it flies along the ground (`SPEED`); needs_hook: water (`TERRAIN`) |
| Fleet Step | needs_hook: the doubled jump (`SPEED`); the rest is implemented |
| Darkness | needs_hook: the spell, its area and the dark (`LIGHT`, `PLACED`, debt #117) |
| Darkvision, Shadow Step | needs_hook: `LIGHT` |

`DEALT` is a new code of the map, to declare. `dndsim check`: nothing but the files the session itself changed, which are not in the
packet's allowlist.

### Reviewer pass — the Monk's subclasses

| Golden | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|
| `test_monk_elements_elemental_attunement.py` | 22 | 20 | 0 | 0 | 2 |
| `test_monk_elements_elemental_burst.py` | 12 | 12 | 0 | 0 | 0 |
| `test_monk_elements_stride_of_the_elements.py` | 8 | 8 | 0 | 0 | 0 |
| `test_monk_mercy_flurry_of_healing_and_harm.py` | 14 | 13 | 0 | 0 | 1 |
| `test_monk_mercy_hand_of_harm.py` | 11 | 11 | 0 | 0 | 0 |
| `test_monk_mercy_hand_of_healing.py` | 39 | 37 | 0 | 0 | 2 |
| `test_monk_mercy_physicians_touch.py` | 24 | 23 | 0 | 0 | 1 |
| `test_monk_open_hand_fleet_step.py` | 22 | 22 | 0 | 0 | 0 |
| `test_monk_open_hand_technique.py` | 12 | 11 | 0 | 0 | 1 |
| `test_monk_open_hand_wholeness_of_body.py` | 13 | 12 | 0 | 0 | 1 |
| `test_monk_shadow_improved_shadow_step.py` | 26 | 23 | 0 | 0 | 3 |

Three derivers took the eleven goldens between them. A value the golden puts in counts as agreeing when it fits.

**Discrepancies**: none.

**Unsettled**, each ruled above or here: a second Attunement, and Thunder against Force; how many uses three healings take, where the deriver
counted two and the golden one (#68); the two healing Commands taken for nobody; which condition ends when the one named is not there (the
first the creature has, in the order of the `Param`); Topple's profile, which leaves out the Disadvantage on the target's own attacks, since it stands
up first; Wholeness of Body at full Hit Points; the creature beside which Improved Shadow Step lands when the one named is too far, which its
`Param` now says; and its profile, without the Advantage.

Clauses neither implemented nor declared: none. The derivers' workings:
[`docs/reviewer-pass/w4f2.md`](reviewer-pass/w4f2.md).

Sources: `ROADMAP.md` `w4f2`, `w4h`, § The W0 debt register #117; `docs/feature-hook-map.md` § monk, § Declared gaps; `docs/questions.md`
#68; XPHB "Monk", Rules Glossary "Area of Effect", "Sphere", "Cone", "Line"; § w1d, § w4f.

## w4h — the traits of the ten species, levels 1 to 12

The row is the contract. 33 of the 35 traits are features in `features/species/`, and a Giant Ancestry's six boons are six more, written by two subagents from packets on disjoint files (`docs/workflow.md` § A batch row). Dwarven Toughness and Draconic
Ancestry are facts of the build and have none. The Builder's part, the loader's and the import's are the session's own, and came first.

### What a build chooses of its species

- **`lineage:` is one key for the five choices**: a Dragonborn's dragon, an Elf's or a Gnome's lineage, a Goliath's giant, a Tiefling's legacy.
  No species has two. Its options are imported from the versions the dataset prints a species in, so a choice is checked whether or not a feature
  reads it, and no feature holds the list the build is held against. A `content` test holds each feature's `LINEAGES` to that list.
- **`species_skill:`, `origin_feat:` and `subclass_skill:`** are owed as a Fighting Style is: a build without one does not load. The three
  example builds are Human, and choose a skill and Alert. A chosen skill the character has already is refused, as the class's are.
- **Implements of Mercy is no choice**: its two skills are granted, and a Monk may have either of them already.
- **A Wood Elf's Speed and a Dwarf's Hit Points are imported numbers**, read by the Builder off the `Species`, and no feature's.
- **The skills a Bard of Lore and a Fey Wanderer choose** are of the same kind, and are not read: they come with their classes.
- **Skilled, an Origin feat a Human may now choose, gives no skill** (debt #118, `w4b2`'s). A background gives it as silently since `w2f`.

### A feature its character does not have

Debt #116 is closed. The loader reads the kind of a feature off its id, as it did a maneuver's: `feat.` has to be of a feat the
character has, from its background, its species, a Fighting Style or a level, and `species.` of its species. `LINEAGES` does the rest: a Fire Giant's
descendant is refused Cloud's Jaunt. **Each boon is a feature of its own**, and not an option of one, since each is chosen once for good, and
so has a profile and an `EXPECTATION` that are its own (debt #115 is about features that cannot).

`Feature.for_owner()` hands a feature its `lineage` only if it asks for one. Rejected: the argument for every feature, which 120 of them
would have to pass on, and `Character.lineage`, since a golden and a trial have a bare `Creature`.

### Rulings

- **Stonecunning does nothing**: an open field is not said to be stone (`docs/questions.md` #69).
- **Luck rerolls a 1 on either die of a roll with Advantage**, as "Interactions with Rerolls" lets a player choose the die.
- **A Human starts a fight with Heroic Inspiration**, as every pool starts it full.
- **A boon's damage is followed by no second use**: none is spent on a target the attack killed, on one already Prone, or for a jaunt that gets nowhere,
  where the Bonus Action is gone and the use is not, as § w4f2 rules for a Command that helps nobody.
- **Of several spaces as near, Cloud's Jaunt takes the one nearest to where it starts.**
- **The dice of Fire's Burn and Frost's Chill double on a Critical Hit**, as Hand of Harm's do. Two chills take 10 feet between them; Slow's 10 are beside it.
- **Storm's Thunder never answers an ally**, and a Goliath at 0 Hit Points answers nobody.
- **Inner Radiance burns allies and leaves its owner out**, so there is a Command that ends the transformation. Necrotic Shroud is the default.
- **Breath Weapon is used once in an Attack action** ("one of your attacks"), catches allies, and is not offered when neither shape reaches an enemy.
- **Adrenaline Rush can be taken at Speed 0**, for the Temporary Hit Points.
- **Relentless Endurance waits** for whatever else keeps its owner up.
- **Hill's Tumble's profile is Topple's**: a target stands up before it attacks.

### Trials

None needed `lacks=`. Celestial Revelation's is Necrotic Shroud, the option its profile is of. Every record there was is measured again,
for the change to `features/base.py` and the Builder. No file of `ROADMAP.md` § Sequencing principles, 10 changed, so the row is not priced.
Each species, with each lineage, was also loaded against the imported content with all its features, and fought for 40 seeds.

### Disposition

| Feature | Disposition |
|---|---|
| Celestial Resistance, Healing Hands; Breath Weapon, Damage Resistance; Dwarven Resilience; Fey Ancestry; Gnomish Cunning | implemented |
| Giant Ancestry, Hill's Tumble, Stone's Endurance, Storm's Thunder; Brave, Halfling Nimbleness; Resourceful; Adrenaline Rush, Relentless Endurance | implemented |
| Dwarven Toughness, Draconic Ancestry | facts of the build |
| Celestial Revelation | approximated: the extra damage follows the attack's (`DEALT`), and its wings have no height (`SPEED`); needs_hook: its light (`LIGHT`), and a save spell's extra damage (`SPELLDMG`) |
| Draconic Flight | approximated: no height, and so nothing to retract the wings for (`SPEED`) |
| Cloud's Jaunt | approximated: toward or away from a creature (`SQUARE`) |
| Fire's Burn, Frost's Chill | approximated: the damage follows the attack's (`DEALT`) |
| Luck | approximated: a 1 that another feature's reroll turns up stands (`REROLLED`) |
| Large Form | needs_hook: the size, and ending it (`FORM`); the Speed and the Advantage are implemented |
| Powerful Build | needs_hook: carrying capacity (`WEIGHT`); the escape is implemented |
| Fiendish Legacy | needs_hook: its spells (#117); the Resistance is implemented |
| Darkvision, of seven species | needs_hook: `LIGHT` |
| Light Bearer (`LIGHT`), Elven Lineage (#117, `LIGHT`), Gnomish Lineage, Otherworldly Presence (#117), Trance (#96), Stonecunning (`TERRAIN`), Naturally Stealthy (`HIDE`) | needs_hook |

`WEIGHT` and `REROLLED` are new codes of the map, both to declare. `dndsim check`: nothing but the files the session itself changed, which are not in
a packet's allowlist.

### Reviewer pass — the species

| Golden | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|
| `test_species_aasimar_celestial_resistance.py` | 5 | 5 | 0 | 0 | 0 |
| `test_species_aasimar_celestial_revelation.py` | 36 | 35 | 0 | 0 | 1 |
| `test_species_aasimar_healing_hands.py` | 23 | 23 | 0 | 0 | 0 |
| `test_species_dragonborn_breath_weapon.py` | 26 | 26 | 0 | 0 | 0 |
| `test_species_dragonborn_damage_resistance.py` | 3 | 3 | 0 | 0 | 0 |
| `test_species_dragonborn_draconic_flight.py` | 12 | 12 | 0 | 0 | 0 |
| `test_species_dwarf_dwarven_resilience.py` | 9 | 9 | 0 | 0 | 0 |
| `test_species_elf_fey_ancestry.py` | 5 | 5 | 0 | 0 | 0 |
| `test_species_gnome_gnomish_cunning.py` | 7 | 7 | 0 | 0 | 0 |
| `test_species_goliath_clouds_jaunt.py` | 16 | 13 | 0 | 0 | 3 |
| `test_species_goliath_fires_burn.py` | 12 | 12 | 0 | 0 | 0 |
| `test_species_goliath_frosts_chill.py` | 10 | 10 | 0 | 0 | 0 |
| `test_species_goliath_giant_ancestry.py` | 6 | 6 | 0 | 0 | 0 |
| `test_species_goliath_hills_tumble.py` | 8 | 7 | 0 | 0 | 1 |
| `test_species_goliath_large_form.py` | 15 | 15 | 0 | 0 | 0 |
| `test_species_goliath_powerful_build.py` | 6 | 6 | 0 | 0 | 0 |
| `test_species_goliath_stones_endurance.py` | 17 | 17 | 0 | 0 | 0 |
| `test_species_goliath_storms_thunder.py` | 7 | 7 | 0 | 0 | 0 |
| `test_species_halfling_brave.py` | 7 | 7 | 0 | 0 | 0 |
| `test_species_halfling_halfling_nimbleness.py` | 3 | 3 | 0 | 0 | 0 |
| `test_species_halfling_luck.py` | 21 | 20 | 1 | 0 | 0 |
| `test_species_human_resourceful.py` | 9 | 9 | 0 | 0 | 0 |
| `test_species_orc_adrenaline_rush.py` | 15 | 15 | 0 | 0 | 0 |
| `test_species_orc_relentless_endurance.py` | 15 | 14 | 0 | 0 | 1 |
| `test_species_tiefling_fiendish_legacy.py` | 6 | 6 | 0 | 0 | 0 |

Four derivers took the 25 goldens between them. A value the golden puts in counts as agreeing when it fits.

**Discrepancies**: one, of the feature and its golden. Luck left alone the 1 on the die a roll with Advantage does not use, and its deriver found that
the rule lets a Halfling roll it again. The feature, its quote and the golden are changed, which now has that reroll turn a miss into a hit.

**Unsettled**, each ruled above: whether Inner Radiance burns its owner; where Cloud's Jaunt lands among spaces as near (two values), and a jaunt to nowhere,
which is taken and does nothing where the deriver read it as refused; the Disadvantage of a Prone target in Hill's Tumble's profile; and whether Relentless
Endurance is spent where something else keeps its owner up.

Clauses neither implemented nor declared: none. The derivers' workings: [`docs/reviewer-pass/w4h.md`](reviewer-pass/w4h.md).

Sources: `ROADMAP.md` `w4h`, `w4b2`, § The W0 debt register #115, #116, #117, #118; `docs/feature-hook-map.md` § species, § Declared gaps;
`docs/questions.md` #69; XPHB "Character Origins", "Advantage/Disadvantage", "Battle Master", "Warrior of Mercy"; § w2f, § w3o, § w4d2, § w4f2.

## The plan review after w4h

Over `w4f`, `w4f2` and `w4h` (PRs #157–#159): 71 features, and what a build chooses of its species. The five questions, then the
retro.

### No number moved

None of the three changed a file of `ROADMAP.md` § Sequencing principles, 10, so the spike was not run.

### What the next row had wrong

The XPHB text of `w4b2`'s 25 feats was read against the map and the code. Four of them, and a part of the Builder, need what a batch may not
touch:

- **No build has Expertise.** `check_bonus()` adds the Proficiency Bonus once, and no key names a skill for it. The map excludes it as a
  build choice and DESIGN.md says it needs no code, so a Rogue has been without it since `w3j`. In a fight it is the check that escapes a grapple and
  the one that stabilises. Skill Expert, Keen Mind and Observant lose their skill the way Skilled does, which is all that debt #118 named.
- **A feat does not know which ability its taker raised.** Poisoner's and Telekinetic's DCs and Inspiring Leader's Temporary Hit Points are
  worked out from it. `Character` keeps the name of a feat alone, and `Feature` is handed the tables and a lineage.
- **Sentinel's Opportunity Attack is none.** `MakeAttack` is a plain attack: a Speedy creature would not impose its
  Disadvantage on it, Sentinel's own Halt would not know it, and the policy could not Grapple or Shove with it. `OpportunityAttacks` answers a creature
  that leaves a reach, and nothing else. An attack made to look like one from inside the feat was rejected, for the reason `w4l` gives for Dexterity: every other
  feature that reads `ctx.attack.opportunity` would be told something false.
- **Nobody has Hit Point Dice**, as § The plan review after w4d had found.

These are one new row, `w4m`, before `w4b2`, as `w4l` was before the Monk. All of the Builder's part goes with them (Tough, Medium Armor Master,
Resilient, Skilled), so that `w4b2` changes nothing outside `features/`, and the trials are measured again once for the code they share.
`w4m` imports the Expertise of every class, and the skills of a Bard of Lore and a Fey Wanderer, which § w4h left to their classes: no
row of W5 said so, and `w5d` may not edit the schema.

- **`w4b2` is 18 features and not 25.** The three that give armor training have been the Builder's since `w2f`, three more are now `w4m`'s, and
  Telepathic is excluded: speech without a voice, and Detect Thoughts.
- **Three of the 18 act when a rest ends**, and nothing rests before `w6a`. `w4b2` rules what of theirs a single fight starts with. § w4h has
  the Human's case: a fight starts as after a Long Rest.

### Debts

None opened. #71 and #118 are `w4m`'s now. #118 names every skill and Expertise that the XPHB's classes, subclasses and feats let a
character choose and no key makes, from a search of their text. Primal Knowledge's is among them, which `w4c` had declared as `SKILL`; that gap is `w4m`'s too. #116, which `w4h` closed, was missing from the
register's list of those retired.

### Seams and contradictions

No seam found uncut. DESIGN.md now says that an Ability Score Improvement and Expertise, which need no handler, are still a build's choices.

### Retro

- **A build choice says what makes it** (`docs/feature-hook-map.md` § Excluded, `tests/contract/test_feature_hook_map.py`). "Build choice" has
  hidden something no build could choose three times: a Human's feat and skill (§ The plan review after w4d), Implements of Mercy
  (§ w4f2), and now Expertise. Each such row names a key of the schema, or a row of the queue that is still to come, and the test
  fails when that row is done and the map still names it. Keen Mind and Observant, filed as exploration, are build choices.
- **The reviewer found nothing in the three.** The one wrong number, in Luck, was a deriver's find. No standard changes.
- **The red runs of #158 and #159 are not waste**: a draft pushed before its trials are measured again fails on the stale records, as § w4j means it
  to, and a draft gets no review.

Sources: `ROADMAP.md` `w4m`, `w4b2`, `w4g`, `w6a`, § The W0 debt register #71, #116, #118; `docs/feature-hook-map.md` § feat, § Excluded; XPHB
"Feats", "Rogue", "Bard", "Ranger", "Wizard", "Playing the Game" (Expertise); PRs #157–#159; § w2f, § w3t, § w4j, § w4l, § w4h.

## w4m — what the feats ask of the engine and the Builder

Debts #71 and #118, and the map's `SKILL`. The row is the contract; this is why the answers have the shape they do.

**The row's Produces cell omitted** `creatures/resources.py`, where a pool is described, `api.py`, whose `inspect` names what a
character is proficient in, `hooks/definitions.py` and `apl/namespace.py`, which describe the offer of an Opportunity Attack, and the trial harness, which hands a
feature what a build would. It is corrected in the same diff.

### A skill is had from a level

- **The Builder keeps the level of each proficiency**, because Expertise is given in "your skill proficiencies" at the time: a Rogue's first two
  may not be in a skill a feat gives at level 4, and the two of level 6 may. The levels of the class's Expertise are imported, and `expertise:` is one
  list in the order they give it.
- **Each choice has the key of what gives it**: `background_feat_skills`, `origin_feat_skills`, `subclass_skills`, `extra_skill`, and
  `skills` and `expertise` on a feat. One list for all would leave the Builder to guess which choice a wrong name was for.
  `subclass_skill` became a list, since a Bard of Lore chooses three.
- **Keen Mind and Observant turn a skill already known into Expertise**, and may be taken for one that has it already, which gives nothing: their
  text asks for proficiency alone. Every other source is refused a skill that has Expertise.
- **Skilled names three skills.** It may be taken for tools as well, and no build has a tool (`TOOL`). A build that names fewer is refused, so that none
  loads and lacks a proficiency without a word.
- **The background's feat is handed to the Builder as a record.** It was a name, so what Tough and Skilled give could be had from a
  Human's feat and not from a background's.

### What the import reads in the prose

Tough's 2, Medium Armor Master's 3, "you gain Expertise in it" and the class levels of Expertise are in no field of the dataset. Each is read by a pattern,
and a class feature that names Expertise and fits none is a `ContentError`.

**Medium Armor Master's 3 is a cap**, as the 2 is. "If you have a Dexterity score of 16 or higher" is when the modifier reaches it.

### The ability a feat raised

- **`Feature.RAISED_BY` names the feat**, and `raised` is the ability, so a feature asks for it as it does for a lineage. Asked of one that was given none, it
  raises: a DC worked out from a default would be wrong and look right.
- **By the feat's name**, and not by the feature's id: a feat may have several features, and `w5g`'s spells read the same one.

### Hit Point Dice are a pool of the `Character`

A pool has a die already, so no field was needed. A `Creature` without a class has none: a monster's are for `w7`, if anything there asks.

### An Opportunity Attack is the one there is, offered once more

- **`MakeOpportunityAttack` makes the offer a step out of reach makes**, with origin and destination the square
  the target stands on. The Reaction, the gate, `on_action`, the options and the announcement are then the dispatcher's and
  `OpportunityAttacks`', and cannot differ from those of any other Opportunity Attack.
- **Everything that listens to `on_leave_reach` is asked.** What keeps a creature from making Opportunity Attacks is a veto there (`Addled`), and the first
  cut, which asked the one rule alone because nothing has left, went past it. The price is that a feature about a creature that does leave, as
  `w5g`'s War Caster is, compares the two squares.
- **The handler has neither `costs=` nor `gate=`.** With both there, the Reaction would be gone before the attack asked for it.
- **Sight is the handler's to ask.** A step asks it because the rule for leaving a reach does; Sentinel's sentence says "within 5 feet of you" and no more.
- **A kind of its own, and not a flag on `MakeAttack`**, whose weapon the policy may not choose here and which costs nothing.

### Trials

The owner of a trial now carries an opportunity attack, as every armed character does, or Sentinel's could not be measured. Nobody walks in one, so it
changes no other trial. Every record was measured again, for the change to `features/base.py` and the engine.

### What it cost the benchmark

`tests/bench/pair.py` against `91c65f8`, sixteen launches, the same fight:

| Configuration | Calls | Rate (quartiles) |
|---|---|---|
| `--no-provoking` | 2,121,340 to 2,118,422 (−0.1%) | 1.002 (0.990–1.011) |
| Default | 4,047,291 to 4,047,291 (0.0%) | 1.000 (0.992–1.008) |

The three builds of `builds/` give the same results seed by seed as `91c65f8`, over 200 seeds, `rogue_l3.yaml` with an `apl:` that attacks, as in
§ w4l.

Sources: `ROADMAP.md` `w4m`, `w4b2`, `w5g`, `w6a`, § The W0 debt register #71, #118; `docs/feature-hook-map.md` § feat, § Gaps, § Excluded; XPHB "Feats",
"Barbarian", "Bard", "Ranger", "Rogue", "Wizard", "Opportunity Attacks", "Long Rest"; § w1b, § w3m, § w3t, § w4h, § w4j, § The plan review after w4h.

## w4b2 — the general and origin feats of a fight

The row is the contract. 17 of the 18 feats are features in `features/feats/` and Mounted Combatant is declared whole, written by two subagents
from packets on disjoint files (`docs/workflow.md` § A batch row). Nothing in `src/dndsim/` outside `features/` changed, as § w4m meant it,
so the row is not priced, and no older trial was measured again.

### What a rest gives

- **A fight starts as after a Long Rest**, as § w4h has it: Chef's treats, Poisoner's doses and Lucky's points are pools that start full.
- **Inspiring Leader and Musician give theirs as the next fight starts, and not as the rest ends.** A rest's context names who rests and nobody
  else. Each keeps whether its last performance has been given: true at first, spent at `on_encounter_start`, set again by either rest. So a second
  fight with no rest between gives nothing, and `w6a` has only to dispatch the rests. The distance was the rest's: every ally seated witnessed it.
- **Musician never gives to itself**, whose text says "allies" where Inspiring Leader's "can include yourself". It passes over who has Heroic
  Inspiration already, which the giver would know at the table, and two Musicians do not give to the same ally.
- **An ally cannot spend what Musician gave it** unless its own build has a feature that gives Heroic Inspiration (debt #124).

### Rulings

- **A Reaction or a use that would change nothing is kept.** Defensive Duelist's is taken against a hit the bonus turns into a miss, unless the policy says
  `regardless`, for the Armor Class it leaves; Interpose Shield's never beside Evasion; a Luck Point never for an edge the roll has already; a treat
  never for no more Temporary Hit Points; Shield Bash never on a target its hit killed. A Luck Point can still be spent before the target of the attack, or an
  onlooker, gives the roll the same edge (`UNSEEN-DISADVANTAGE`), and on a check that Blinded or Deafened fails.
- **Lucky has a gate for each kind of roll**, as Heroic Inspiration does, or its points would go on the first rolls of any kind.
- **Guardian asks for an enemy the owner can see**: it is an Opportunity Attack, and those are made against a creature one can see. An ally that
  Disengages is not answered.
- **Concentration Breaker looks at whose damage was the last**, and so covers a spell's and a follow-up's, where the map had an effect left by a hit.
- **The 2d8 of a poison is not doubled by a Critical Hit**: a failed save deals it, and not the attack. A shot that misses takes its poison with it.
- **Battle Medic may tend to its own healer**, who is "within 5 feet of yourself", and goes to an ally at 0 Hit Points first.
  The policy orders its patients and cannot rule one out, so that the action is never paid for nobody; an entry that is not to heal says so in its `if:`.
- **Heavy Armor Master reduces a hit once**, whatever of the three types it deals.
- **Telekinetic Shove takes the nearest chosen creature it can**, and is offered while an enemy is one. Offered for any creature, as it was first, a policy that
  names enemies paid the Bonus Action for an ally standing near.
- **`Poisoner` hands an attack to one dose**, and the doses have no handler: of two Shortswords with a dose each, both would answer one hit, since an effect that
  is used up is gone before the next one is asked.

### What the next author meets

- A trial's owner has no Hit Point Dice, so `Hardy` stands beside what spends them (the authoring skill, § 4).
- Shield Bash, which needs the owner's Shield and an enemy that stands, is measured at level 17, as Defensive Duelist is: at 5 what they change is too small to decide.

### The owner's answers

`docs/questions.md` #24 to #31, answered 2027-01-02 in issues #162–#169.

- **Confirmed**: the monsters after the Druid (#24), fixed Hit Points (#26), 22,000 held at the milestone reviews (#27), and standing up by default (#29).
- **Overturned**: untrained armour and Shields are allowed at the rules' price (#25, debt #119), the target of a Grapple or Shove counts Advantage (#28, debt #120),
  and a dragged creature is carried along to where the grappler puts it (#31, debt #121).
- **More asked**: a creature chooses the order of two things at one moment if it ever matters (#30, debt #122), and staying Prone is a learned policy's to
  choose (#29, debt #123). `stand_up` is an offered action already; what is missing is that a list with no `move:` stands before it is read.

**They are a row of their own, `w4n`, before `w4g`**: four of the five are in the engine or the Builder, which a batch may not touch, and `w4g` reviews the slice
as it will be. What armour does to spells is `w5a`'s, and that `w8c` offers `stand_up` is in its row.

### Disposition

| Feature | Disposition |
|---|---|
| Defensive Duelist, Durable, Mage Slayer, Sentinel, Shield Master, Speedy | implemented |
| Alert | needs_hook: Initiative Swap (`SEAT-SWAP`) |
| Athlete | needs_hook: its Climb Speed (`TERRAIN`) and jumping (`SPEED`); standing up is implemented |
| Chef | needs_hook: Replenishing Meal (#125), and a treat another creature eats (`GRANT`); approximated: the utensils (`TOOL`), and how long treats take and keep (`DAYS`) |
| Healer | approximated: the kit (`TOOL`), and no kind of action is Utilize (`OBJECT`) |
| Heavy Armor Master | approximated: natural armour reads as Heavy armor, as for Rage |
| Inspiring Leader | approximated: nobody chooses between more than six (`UNASKED`), and when and to whom it is given |
| Lucky | approximated: a point is spent before the target or an onlooker gives the same edge (`UNSEEN-DISADVANTAGE`) |
| Mounted Combatant | needs_hook: whole (`COMPANION`) |
| Musician | needs_hook: an ally's policy (#124); approximated: the instrument (`TOOL`), and when and to whom it is given |
| Poisoner | needs_hook: a damage roll of its own that is no attack's and no spell's (`OWN-ROLL`); approximated: the kit (`TOOL`), its hour of work, and which weapon a dose goes on |
| Skulker | needs_hook: Sniper (`HIDE`); approximated: every Stealth check has Fog of War's Advantage (`HIDE`) |
| Telekinetic | needs_hook: Mage Hand (#117); approximated: whom it is for is asked after it is offered, which is while an enemy could be shoved (`UNASKED`) |

`UNASKED` and `OWN-ROLL` are new codes of the map, both to declare. `dndsim check`: nothing but the files the session itself changed, which are not in a
packet's allowlist. Each of the 18 was also loaded by a level 5 Fighter's build against the imported content, and fought for 40 seeds.

### Reviewer pass — the feats

| Golden | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|
| `test_alert.py` | 5 | 5 | 0 | 0 | 0 |
| `test_athlete.py` | 5 | 5 | 0 | 0 | 0 |
| `test_chef.py` | 15 | 13 | 0 | 0 | 2 |
| `test_defensive_duelist.py` | 23 | 23 | 0 | 0 | 0 |
| `test_durable.py` | 11 | 11 | 0 | 0 | 0 |
| `test_healer.py` | 23 | 23 | 0 | 0 | 0 |
| `test_heavy_armor_master.py` | 14 | 13 | 0 | 1 | 0 |
| `test_inspiring_leader.py` | 13 | 12 | 1 | 0 | 0 |
| `test_lucky.py` | 30 | 29 | 0 | 0 | 1 |
| `test_mage_slayer.py` | 16 | 16 | 0 | 0 | 0 |
| `test_musician.py` | 12 | 10 | 0 | 0 | 2 |
| `test_poisoner.py` | 47 | 38 | 0 | 0 | 9 |
| `test_sentinel.py` | 20 | 20 | 0 | 0 | 0 |
| `test_shield_master.py` | 29 | 29 | 0 | 0 | 0 |
| `test_skulker.py` | 8 | 8 | 0 | 0 | 0 |
| `test_speedy.py` | 12 | 12 | 0 | 0 | 0 |
| `test_telekinetic.py` | 26 | 26 | 0 | 0 | 0 |

Three derivers took the 17 goldens between them, and three more the tests the reviews of #170 added or changed. A value the golden puts in counts as agreeing when it fits, and a profile when it says what its deriver says the
quote does, since a deriver may not read the profile's keys.

**Discrepancies**: one, of a declaration. Inspiring Leader gives nothing as the rest itself ends, and did not say so, nor that it takes every ally to be within 30
feet. Both are declared now.

**Unsettled**, each ruled above or declared: a treat that gives nothing (two values), a Luck Point that changes nothing, an ally Musician passes over (two), and
which weapon a dose goes on, and whether a second goes on the same (nine values from two choices). That last was declared by nobody, and is now.

Clauses neither implemented nor declared: none. An Ability Score Increase and a proficiency are the Builder's (§ w4m). The derivers' workings:
[`docs/reviewer-pass/w4b2.md`](reviewer-pass/w4b2.md).

Sources: `ROADMAP.md` `w4b2`, `w4n`, `w4g`, `w5a`, `w6a`, `w8c`, § The W0 debt register #117, #119–#125; `docs/feature-hook-map.md` § feat, § Declared gaps;
`docs/questions.md` #24–#31; XPHB "Feats", "Heroic Inspiration", "Opportunity Attacks", "Armor Training"; § w4b, § w4h, § w4m, § The plan review after w4h.
