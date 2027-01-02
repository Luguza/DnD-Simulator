---
description: Take the next task off docs/progress.md and drive it to a merged PR.
---

Work the queue. One task, one branch, one PR, reviewed until clean; two small
rows may share one (step 3).
`docs/workflow.md` is the procedure; this is the checklist.

**If something stops you, resolve it — do not just report it.** A conflict, a
missing verdict, a PR whose session died: each is yours to fix, and only a
`held` row, a workflow edit or a refused permission waits for the human
(`docs/workflow.md` § When the loop is stuck).

**Read only what you need.** `DESIGN.md`, `ROADMAP.md` and `docs/decisions.md`
are each well over 100KB — grep them for the claim you need, never read them end
to end. Budget your reading to: the queue row, the ROADMAP row for your id, the
`docs/decisions.md` section CLAUDE.md's table names for the files you will
touch, and the files themselves.

## 1. Take the task

- The milestone branch M is named by `docs/progress.md`'s `Milestone branch:`
  line on `main`; everything below happens on M (`docs/workflow.md` § The
  milestone branch). If the milestone PR (M into `main`) is ready rather than a
  draft, the milestone is closing and its merge is waiting: stop.
- Never stop to ask the user. Where CLAUDE.md says to ask, take the most
  conservative reading, proceed, and record it in `docs/questions.md` in this
  PR (`docs/workflow.md` § Questions for the human).
- List the open issues titled `Answer #<n>: …` and record the owner's in this
  PR (`docs/workflow.md` § Answers from the dashboard).
- `docs/progress.md` on M → the `next` row. A `⏸` row means run `/plan-review`
  instead, in this session. A `held` row means stop and report.
- `grep -n "^| <id> " ROADMAP.md` → the task row: scope, depends, produces,
  done-when. Read `ROADMAP.md` § Task packet template and § Standing rules once.
- Confirm every dependency is `done` in the queue.
- Claim the task before you read further, so no other session takes it:
  1. `git checkout -b claude/task-<id> origin/<M>`
  2. `git commit --allow-empty -m "<id>: claim"`
  3. `git push -u origin claude/task-<id>`
  4. Open a **draft** PR with base M, titled `<id>: <task name>`.

  If the push is rejected, another session has the task: stop. The one
  exception is a branch with no open PR whose last commit is over two hours
  old: its session died before step 4 of the claim. Check it out, open the
  draft PR, and continue there; if GitHub refuses the PR, someone else did.

## 2. Criticise the spec before writing code

CLAUDE.md requires this and it is the highest-value step in the loop. Check the
row against the rest of the design for gaps, contradictions and unstated
assumptions. Read the Produces cell against the code the done-when has to
change: a file the done-when needs and the cell omits is a gap, and it is the
one this check has found most often (`docs/decisions.md` § The W1 late-wave
review). Then grep `ROADMAP.md` § The W0 debt register for every file in that
cell: an open row in a file you are changing is a defect your change can meet,
and `w1j` was held at the round cap on one (`docs/decisions.md` § The M0 / W1
milestone review). If you find a real one, do **not** guess: open a spec PR on
`claude/task-<id>-spec` per `docs/workflow.md` § When the spec is wrong, leave the row at `next`, and take
it through steps 5 and 6 like a task PR. Once the spec PR is open, close the
claim PR and delete its branch, but only if the branch holds nothing except the
claim commit. A branch with work on it stays, with its draft PR open: once the
spec PR has merged, take the draft up again at step 4 instead of handing off.

## 3. Implement

- On the claimed branch, run `uv sync` and
  `uv run pre-commit install`: a fresh clone has no hook, and three of W2's
  seven code PRs went red on their first push on ruff alone
  (`docs/decisions.md` § The M1 / W2 milestone review).
- Write the code and the tests. The done-when column is the acceptance test. A
  🚀 row is written by a subagent from a packet: `docs/workflow.md` § A batch row.
- Commit and push to the draft after each finished part, and at least once an
  hour: a PR quiet for two hours is taken over as dead
  (`docs/workflow.md` § The chain). A draft gets no review, so these pushes
  cost none.
- `uv run pre-commit run --all-files` and `uv run pytest` — both green before
  you mark the PR ready, and before every push after that. A push that turns CI
  red then costs a review round.
- Before marking it ready, read your own docstrings against
  `CODING_STANDARDS.md` § Citations and comments: one describing another
  module's code was a finding on five of W2's seven code PRs.
- A rule in `DESIGN.md`, `ROADMAP.md` or `CODING_STANDARDS.md` the code turns
  out to need changed is a spec gap found late: stop and take it through step
  2's spec PR, not this one. #107 re-read the sixty-line rule in its own diff
  and the reviewer contested it to the round cap (debt #91).
- Add the `docs/decisions.md` § `<id>` section: the *why*, not the what.
- Retire the `ROADMAP.md` § The W0 debt register rows this task owns.
- If the task turned out small, check whether the next row fits in this run:
  `docs/workflow.md` § Two small rows in one run. If it does, take it through
  steps 1 to 3 on this branch before step 4. A spec gap in it is the one
  exception to step 2: its spec PR waits until step 6.
- Flip your queue row to `done` and the first row below it that is not `done` to `next` (`docs/progress.md`).

## 4. Finish the PR

A draft you took over, or came back to after its spec PR, may be only a claim, or
half the work. If a `claude/task-<id>-spec` PR for it is open and is not your
own, look at that PR's last activity: under two hours old, its session is alive
and the draft is only parked, so stop. Otherwise drive the spec PR to a merge
first. Then merge M into the draft's branch, re-read the row, and go back
to step 2 unless the done-when is met. A `claude/task-review-*` one goes back to
`/plan-review` instead.

1. Push everything to the draft from step 1, and check that its base is M and
   never `main`.
2. Write the body with the `pr` skill: Summary, Evidence, Merge Danger, then
   the done-when, the debt rows retired and anything you deliberately did not
   do.
3. Mark it ready for review. One review against the finished diff, not one per
   push. Wait until the last push's own review run shows as skipped: started in the
   same second, it cancels the real one (#142), and that has to be re-run.
4. `subscribe_pr_activity` and end your turn.

## 5. Answer the review

Each wake: read the sticky verdict comment and CI.

- **CONFIRMED** → fix, validate locally, push.
- **PLAUSIBLE** → fix, or reply on the thread saying why it is not a defect.
- A verdict saying the review did not run or did not finish is not a pass.
- CI red or a merge conflict is work now, whatever the review says.
- **A clean verdict while CI still runs is not the end of the turn.** Wait for the
  run in the background (`docs/workflow.md` § When the loop is stuck): green CI
  may wake nobody, and #153 stood mergeable for two hours.
- **After every push, read the PR's mergeable state.** A PR that conflicts
  with M runs no CI and no review, so no event will ever wake you: merge M
  into the branch, resolve, validate, push. No verdict and no check runs on
  your head commit means look for the conflict first (`docs/workflow.md`
  § The milestone branch).
- **Fourth non-clean verdict:** stop pushing and comment naming what is
  contested. If CI is green and every CONFIRMED finding is fixed, record the
  contested findings in `ROADMAP.md` § The W0 debt register, owned by the next
  milestone review, and go to step 6. Otherwise set the row to `held` and tell
  the human. Count the PR's verdicts, not this session's
  (`docs/workflow.md` § The review loop).

## 6. Merge and hand off

When the verdict **on the head commit** is `✅ Looks good`, CI is green and there
is no conflict — never while the review of a later push is still running:

- If `human-merge-required` is red, the PR has a base that is `main` by
  mistake — retarget it to M and wait for CI again — or edits
  `.github/workflows/` — take the edit out, add it to `docs/questions.md` as a
  proposal for the human, and wait for the new verdict (`docs/workflow.md` § Merge
  authority).
- Otherwise merge into M — contract files included. If a second row met a spec
  gap (`docs/workflow.md` § Two small rows in one run), open its spec PR now and
  take it through steps 5 and 6 before you hand off. Then hand off by firing the
  watchdog Routine (`fire_trigger`, `trig_01P3i9g4LRN6i4nakMEH32hq`), which
  re-runs its checks (`docs/workflow.md` § The chain) and takes the next row in a fresh session, and
  archive yourself. Never `create_session`: a Routine session has no
  permission mode, so the call is always refused
  (`docs/workflow.md` § The chain). If the fire is refused too, stop and say
  so — the schedule picks the queue up on its next firing.
  If the next row is `held`, notify the human instead of starting anything.
