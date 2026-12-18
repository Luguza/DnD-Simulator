---
name: feature-review
description: The read-only reviewer pass over a batch of authored features — re-derives every golden's expected number from the quoted SOURCE_REF alone, blind to the author's arithmetic, then compares. Use before a feature batch is accepted, or on any PR that adds or changes a feature and its golden.
---

# The reviewer pass over a feature batch

`DESIGN.md` § Failing loudly — layered, 3 is the contract: an agent that sees
the quoted rules text and the code but not the author's reasoning re-derives
every expected number from the rules text alone, and reports discrepancies
only. The author is never the only party who has computed a number. The
reasons this pass is shaped as it is are in `docs/decisions.md` § w3k.

Two roles, never one agent:

- **The orchestrator** (you) gathers the inputs, blinds the goldens, spawns
  the derivers, then compares. You may read everything.
- **A deriver**, one read-only subagent per feature (`Explore` where it
  exists), sees only what step 2 hands it. It never sees a golden's
  assertions, comments or docstrings, the author's PR body or commits, or
  `docs/decisions.md`.

## 1. Gather

For each feature in the batch:

- Its file(s) — under `src/dndsim/features/` (classes, species, feats) or
  `src/dndsim/spells/` — and every `SOURCE_REF`,
  `NEEDS_HOOK` and `APPROXIMATED` they declare — an `Effect` the feature
  attaches can carry its own `SOURCE_REF` (`raging.py` beside `rage.py`).
- Its golden file(s) under `tests/golden/`.

## 2. Blind and derive

For each golden file, from the repository root:

```sh
python .claude/skills/feature-review/blind.py tests/golden/test_x.py > <scratch>/test_x.blind.py
python .claude/skills/feature-review/blind.py --key tests/golden/test_x.py > <scratch>/test_x.key
```

The blinded file has no comments, docstrings, assertion messages or test
names (each is `test_<n>`), and each expected value is `EXPECTED_<n>` —
wherever it is written: in the assertion, on either side, in a `parametrize`
case, or bound — by assignment, `+=`, a `for`, a class constant read as
`self.X`, a fixture's `params` (only the unpacked columns read as expected
values), or a fixture's or helper's `return` or `yield`,
through any chain of names — to a name read only inside masked values (a name
a test also reads as an input stays visible), or an argument a test passes
to a helper's (or a `self.` method's) parameter so read (`check(s, 23)`),
through any chain of helpers, or
that parameter's default; a literal in any other
comparison (`in (11, 12)`), or the answer set of an `in`
(`in (Outcome.HIT, Outcome.CRITICAL)`, `in range(20, 25)`), is masked in
place, each comparison of an `and`, `or` or `not`, a call's arguments or a
comprehension is masked on its own, as is a literal argument of a call that
relates it to a measured value (`isclose(s.mean, 5.5)`), and an
`assert` with none reads `(<condition>) is EXPECTED_<n>`. Keep the key to yourself.

Spawn the derivers in parallel, one message, each given:

- the feature's `SOURCE_REF` citations and quotes, and its `NEEDS_HOOK` and
  `APPROXIMATED` entries, verbatim;
- the path of its blinded file;
- **may read**: `src/dndsim/` except any file that holds a handler of
  authored content — under `src/dndsim/features/`, only `base.py` and
  `params.py`; under `src/dndsim/spells/`, only what holds no `SOURCE_REF` —
  and
  `tests/conftest.py`, `tests/golden_harness.py`, `tests/weapon_fixtures.py`
  — the engine and harness say how scripted rolls are consumed and what a
  fixture's numbers are, which no rules text does;
- **may not read**: `tests/golden/`, the content files just excluded,
  `docs/`, `ROADMAP.md`, `DESIGN.md`, `git log`, the PR;
- the job: for every `EXPECTED_<n>`, the value, with the working written out
  — which quoted clause, which XPHB rule outside the quote (named, e.g. XPHB
  "Advantage"), which scripted roll goes where. A value the quote and the
  named rules do not settle is reported as **unsettled**, with what it turns
  on, never guessed. A value a declared `APPROXIMATED` entry changes is
  derived under the approximation, and says so.

## 3. Read the quote against the handlers

Yourself, per feature: split each `SOURCE_REF` into clauses and name, for each,
the handler that implements it or the `NEEDS_HOOK` / `APPROXIMATED` entry that
declares it. A clause with neither is a finding (`CODING_STANDARDS.md`
§ Evidence a feature PR must carry, which is the rest of this pass's
checklist — hold the batch to it, do not restate it).

## 4. Compare

Against the key, per `EXPECTED_<n>`:

- **agree** — nothing to report.
- **disagree** — re-derive that one value yourself with both workings side by
  side, and say which is wrong: the golden, the feature (the golden agrees
  with the code and both disagree with the quote), or the deriver. A
  deriver's mistake is not a finding, but count it.
- **unsettled** — a finding if the golden settles it without a declaration or
  a ruling in `docs/questions.md` saying how.

## 5. Report

```markdown
## Reviewer pass — <batch>

| Feature | Goldens | Values | Agree | Discrepancies | Deriver errors | Unsettled |
|---|---|---|---|---|---|---|

### Discrepancies
<per finding: file:line, EXPECTED_<n>, the golden's value, the derived value,
both workings, and which side is wrong — or "None found.">

### Clauses neither implemented nor declared
<per finding: the clause, the feature — or "None.">
```

Post it on the batch's PR, or put it in the decision record of the task that
ran the pass. The derivers' full workings are evidence: keep them with the
report, collapsed, not in chat alone.
