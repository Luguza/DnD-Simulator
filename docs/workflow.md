# The task loop

One task, one session, one branch, one pull request, reviewed until clean — into
the **milestone branch**, never into `main`. Two small rows may share all of them
(§ Two small rows in one run). The only pull request into `main`
is the milestone branch itself, and the loop merges that one too.
`docs/progress.md` is the queue; this file is the procedure.

**The human does not review code along the way.** They review the finished
product once, after the last ROADMAP milestone (§ The final product). Nothing in
the loop waits for them: a decision that would have been put to them is taken by
the loop and recorded in `docs/questions.md` (§ Questions for the human). Only
two things still reach them: a `held` row, and a milestone PR the loop could not
merge (§ Plan reviews).

**The owner is asked only about D&D rules** (their ruling, 2026-12-20). The
rules text is followed where it is clear, and a reading it leaves open is a
`docs/questions.md` row. Every other choice — process, tooling, the code's
shape, a review that will not converge — is the loop's to take and record in
`docs/decisions.md`. It is never put to the owner. A row is `held` for them
only on a D&D-rules question that no reading is safe to proceed on, a
`.github/workflows/` edit, or a merge refused for a permission the loop lacks.

## The milestone branch

Each ROADMAP milestone (M0–M5) has one branch, `milestone/<name>`, cut from
`main`, and one pull request from it into `main`: the **milestone PR**. Every
task, spec and plan-review PR in that milestone targets the milestone branch and
is merged there by the loop. So when the milestone closes, the milestone PR's
diff is everything the milestone did, in one place — the record the human reads
at the end, not a gate they pass on the way.

- **Which branch.** The `Milestone branch:` line at the top of
  `docs/progress.md` **on `main`** names it. `main` only moves when a milestone
  PR merges, so that line changes exactly then — the milestone review writes the
  next branch's name onto the milestone branch, and merging the milestone PR is
  what publishes it.
- **The milestone PR is a draft until the milestone review.** It is opened as a
  draft once the branch has its first merge — GitHub refuses a pull request with
  no commits between the two branches. The milestone review marks it ready and
  merges it (§ Plan reviews).
- **The queue lives on the milestone branch.** Task PRs flip rows there, so the
  loop reads `docs/progress.md` from the milestone branch; the copy on `main` is
  the queue as of the last milestone.
- **`main` flows in, never out.** A change merged straight to `main` (a
  workflow edit, a tooling fix) is merged into the milestone branch before the
  next task starts, so the two never diverge and the milestone PR never
  conflicts.
- **M flows on into the PR in flight.** Merging into M while a task PR is open
  can leave that PR conflicting with M, and GitHub runs no CI and no review on
  a conflicting PR, so nothing ever wakes the session waiting on it. A
  conflict is therefore never left for an event to report: whoever merges into
  M checks every open PR into M, the task session checks its own after every
  push, and the watchdog checks on every firing; each one that finds a
  conflict merges M into the PR's head, resolves it and pushes
  (`docs/decisions.md` § The `w2c` merge conflict).

## The cycle

1. A session starts with `/next-task`. It reads the queue, takes the `next` row
   and claims it: it pushes `claude/task-<id>`, cut from the milestone branch,
   and opens the PR **as a draft**. Then it criticises the ROADMAP spec
   **before** implementing it.
2. It implements the task and proves it locally:
   `uv run pre-commit run --all-files` and `uv run pytest`. A change to code the
   features' trials run makes their records stale, and the suite says which:
   once the code is final, `uv run pytest tests/statistical/test_trials.py
   --record` measures those, in the background if there are many, and what it
   writes to `tests/statistical/recorded_*.json` is committed with the change
   (`docs/decisions.md` § w4j). A record is never written by hand, and one that
   conflicts in a merge is recorded again.
3. It pushes everything, writes the PR body per `.claude/skills/pr/SKILL.md`, then marks the PR ready. That
   is what makes `claude-code-review.yml` fire once against a complete diff
   instead of once per push — drafts are skipped and reviewed on
   `ready_for_review`.
4. It subscribes to PR activity and ends its turn. Review and CI wake it.
5. Each verdict comment is answered (§ The review loop) until the reviewer says
   `✅ Looks good` with CI green.
6. It merges into the milestone branch unless `human-merge-required` is red,
   then fires the Routine for the next task (§ The chain) and archives itself.
   Red on a task PR means a wrong base or a workflow edit: a wrong base is
   retargeted to the milestone branch; a workflow edit comes out of the PR and
   becomes a proposal in `docs/questions.md` instead (§ Merge authority).

## Two small rows in one run

A run whose task turned out small takes the next row too, on the same branch and
in the same pull request (`docs/decisions.md` § Fewer runs for small rows). It
decides once the first task is finished and validated, before opening the PR,
and only if all of these hold:

- **The first task changed fewer than 300 lines under `src/`**, added and
  removed together.
- **The second is the very next row**, and it is not a `⏸` or `held` row.
- **Neither row is 🔒**, and at most one of them is priced on the spike.
- **Every dependency of the second is `done`**, or is the first.
- **The second's Produces and done-when cells promise a change as small.** In
  doubt, it is not small.

The branch keeps the first task's id. Each task gets its own commits and its own
`docs/decisions.md` section, the PR title and body name both ids, and both
done-whens are its acceptance test. Never a third row.

If the second meets a spec gap or outgrows the limit, its commits come off the
branch, its row stays `next`, and the PR goes out with the first task alone. A
gap still gets its spec PR (§ When the spec is wrong): the same run opens it once
the first task's PR has merged, before it hands off.

## A batch row

A 🚀 row is run by one session, which writes no feature itself
(`docs/decisions.md` § The M2 / W3 milestone review):

1. It fills in `ROADMAP.md` § Task packet template: the ids, from the row and
   `docs/feature-hook-map.md`; the level limit, 12; the allowlist. A row of
   more than 25 features is two packets on disjoint files.
2. One subagent per packet writes the features, with the packet and the
   authoring skill, told to open neither `DESIGN.md`, `ROADMAP.md`,
   `docs/decisions.md` nor `CODING_STANDARDS.md`.
3. The session runs `dndsim check` with the packet, then the `feature-review`
   skill, whose derivers are other agents, and puts the disposition table and the
   pass's report in the decision record.
4. A gap the author wrote as `(#new)` becomes a debt row with an owner, or a
   `declare` code in the map. The batch never edits `hooks/`, `engine/` or
   `core/` to close one.
5. What the row asks for beside the features, such as a debt in `creatures/` or a
   key of `builds/`, is the session's own work, in commits of its own. What it changes
   in `src/dndsim/` outside `features/` it changes before step 2: that makes the record
   of every trial there is stale, and they are measured again once, at the end.
   Before step 2 it also asks of each `build` row of the map in the packet what in `src/`
   does it: the map says a feature is a fact of the build, and not that the Builder has it
   (`docs/decisions.md` § The plan review after w4d).

## The review loop

The reviewer posts one sticky comment per PR, rewritten on each push, tagging
every finding **CONFIRMED** or **PLAUSIBLE**. It reviews on two axes
(`.claude/skills/pr-review/SKILL.md`): **Standards** against
`CODING_STANDARDS.md`, and **Spec** against the task's ROADMAP row.

- **CONFIRMED** — fix it and push.
- **PLAUSIBLE** — fix it, *or* reply on the PR saying why it is not a defect.
  Never silently skipped. The split exists so that a weak finding costs a reply
  rather than a speculative commit.
- **Done** = `✅ Looks good` **and** CI green **and** no merge conflict.
  A conflicting PR has no CI and no review at all, so a missing verdict or a
  missing check run is read as a conflict until the PR's mergeable state says
  otherwise (§ The milestone branch).
- **Round cap: three.** On a fourth non-clean verdict the session stops pushing
  and posts one comment naming what is still contested. If CI is green and every
  **CONFIRMED** finding is fixed, it merges and records the contested findings
  in `ROADMAP.md` § The W0 debt register, owned by the next milestone review.
  Otherwise, with a **CONFIRMED** finding still open, it pushes the fixes
  for the open **CONFIRMED** findings alone, once, and nothing after, and the next
  verdict is final: if every **CONFIRMED** finding is then fixed and CI is
  green it merges as above. If not, it decides the open findings itself, as
  the watchdog clears a hold (below), and does not notify the human unless what
  is open is a D&D-rules question (§ the owner is asked only about D&D rules,
  above). Both holds of the W2 mid-wave stretch (#62, #67) sat until the
  owner said to do exactly that (`docs/decisions.md` § The W2 mid-wave
  review). PR #19 took 27 pushes; the cap is what catches that.
- **The cap counts the PR's verdicts, not the session's.** A session that
  picks up a held PR pushes only the fix the hold names, and on the next
  verdict takes the branch above with no further round: it merges, or the
  row stays `held` for the human to merge or close. #42 ran far past its cap
  because each session that cleared a hold started counting from one.
- **The owner has delegated clearing a hold to the watchdog** (2026-11-18,
  recorded on PR #86): it decides the hold's open findings as a contested
  finding is decided above, records any it rejects in `docs/questions.md`, and
  pushes those fixes in one commit; the hold does not return. The watchdog's
  stored prompt carries the full procedure (`docs/decisions.md` § The M1 / W2
  milestone review).
- **A verdict counts only for the commit it reviewed.** A PR merges on the
  verdict for its head commit, never while the review of a later push is still
  running — a push that only records a register row included. #88 merged two
  minutes before its last review finished, and that review's two findings
  reached no one until the M1 / W2 milestone review (debt #86).

A verdict that says *the review did not run* or *did not finish* is not a pass
and never merges.

## Parallel runs

The queue is serial, and the loop runs it serially: the watchdog starts nothing
while a `claude/task-*` PR is open (§ The chain). The owner may start several
👥 rows at once, as they did with `w2c2`, `w2d` and `w2a`; that is the owner's
mode, not the loop's, and the loop does not start one itself
(`docs/decisions.md` § The W2 mid-wave review). A set run in parallel holds to:

- **Every row's Depends are `done`.**
- **Produces cells disjoint from each other's and from any row in flight.** A
  file two of them need is given to one by a spec PR merged *before* the other
  starts implementing; `w2a`'s correction (#69) landed mid-review and cost it two
  rounds of findings against a row that was about to change.
- **At most one priced row**, and its paired runs taken while nothing else
  runs on its container: § Sequencing principles, 10 asks for the spike paired
  on the task's own container, and `w2c2`'s rates were read with another
  agent's tests beside them.
- **Each flips only its own row.** The queue skips a row already `done`
  (`docs/progress.md`), so the serial order still reads true afterwards.

## Merge authority

The loop merges everything: task PRs, spec PRs and plan-review PRs into the
milestone branch — edits to `DESIGN.md`, `ROADMAP.md`, `CLAUDE.md`, the
dependency set and `.claude/` included — and the milestone PR into `main`. The
`human-merge-required` CI job fails, and the loop does not merge, only for a PR
that either:

- **targets `main` from anything but a `milestone/*` branch.** The loop only
  ever targets the milestone branch, so this is a wrong base or a change the
  human opened themselves; or
- **edits `.github/workflows/`.** Not for the contract's sake:
  `claude-code-action` skips itself when the workflow file differs from the
  default branch **and exits successfully**, so such a PR can never get a real
  verdict, and the loop merging it would be merging unreviewed. For the same
  reason a workflow edit never goes into the milestone branch: every task PR
  cut after it would carry a workflow that differs from `main`, and the
  reviewer would pass them all without reading them.

**The loop never commits a workflow edit.** One it wants is a proposal: a row
in `docs/questions.md`, which the human applies when they review the finished
product. The check that holds this is the milestone review's, not this job's:
`ci.yml` runs on `pull_request`, which runs the PR's own copy of the workflow,
so a PR that edits `human-merge-required` is judged by the edited job. A
milestone PR whose diff touches `.github/workflows/` is therefore never merged
by the loop, whatever its CI says (§ Plan reviews).

The reviewer skips the milestone PR itself: every change in it was reviewed on
its way into the milestone branch. The cost is that the loop can rewrite the
plan it executes; the human catches that at the end, in the milestone PRs and
`docs/questions.md`.

## Questions for the human

Where CLAUDE.md says to ask the user, the loop does not stop to ask. It takes
the most conservative reading the documents support — the one cheapest to
reverse — proceeds on it, and appends one row to `docs/questions.md` in the same
PR: the question, the choice taken, and what changes if the answer is
otherwise. A milestone review lists the open rows in the milestone PR's body.
The human answers them when they review the finished product; an answer that
overturns a choice becomes ordinary work for the queue.

Not every choice is a question. One that the documents, the rules text or a
convention the project already has settles, or where one option is plainly the
lesser error, is recorded in the task's `docs/decisions.md` section and not
here. A row is for a choice a careful reader of the same documents could make
the other way. `w1d`'s three rows were the other kind, and the human closed them
as trivial (`docs/decisions.md` § w1d).

A row is written for a D&D expert who knows nothing of the code or of the
queue's progress: the table situation in game terms, the readings on offer as
lettered options (`A) … ; B) …`, the Options column the dashboard turns into
answer buttons), what each changes in play, and the one taken. No file, task
id, debt number or engine term is needed to answer it. A choice about the process, the tooling or
the code's shape is never a row: the loop takes it and records it in
`docs/decisions.md`. The human returned four rows of that kind unanswered
(`docs/decisions.md` § The human's answers, 2026-11-02).

A question is never a reason to skip a check, widen a task, or merge something a
review has not passed. If no reading is safe to proceed on, the row is `held`.

### Answers from the dashboard

The dashboard renders each open row's options as buttons. A button opens a new
issue titled `Answer #<n>: <letter>`; the text box under the buttons opens one
titled `Answer #<n>: other`, with the human's own answer in the body. The human
submits it. Every `/next-task` and
`/plan-review` run starts by listing the open issues with that title and
records each one in the run's own PR:

- **Only the repository owner's issue counts.** Anyone can open an issue on a
  public repository; one from another author is left alone. If the owner filed
  two for one row, the latest wins.
- **Record it**: the row moves to `docs/questions.md` § Answered, with the
  question kept in its plain wording and the answer (with any note from the
  body) beside it, and `docs/decisions.md` gets a line under the task that asked.
- **Act on it**: an answer that confirms the choice taken needs nothing more.
  One that overturns it becomes work for the queue: a debt row with an owner,
  or a queue row when it is too large for one, never an edit to code outside
  the run's own task.
- **Close the issue** with a comment linking the PR once that PR has merged. A
  run that finds an issue whose row is already in § Answered only closes it.

## When the spec is wrong

A session that finds a real gap in the task spec does not guess. It opens a
**spec PR** on branch `claude/task-<id>-spec` — the watchdog sees only
`claude/task-*` heads, and #95, on `claude/spec-w2h`, ran beside #94 for the
same correction for five days — describing the gap and its resolution, leaves
the queue row at `next`, and drives the PR through § The review loop like any other. On merge, if it
closed the claim, a fresh `/next-task` session starts and re-reads the corrected
row; if the claim's branch already held work, its draft PR stayed open, and the
same session takes that up again (`/next-task` step 4). The W0 debt
register is what this project gets when specs are read critically; an
implementer that can only ever implement is worse than one that can stop.

A row that misstates what the rules text settles (a count, a name, a number)
is not a gap. What the plan says is irrelevant if the features are correct: the
implementing PR builds what the quoted rules say and corrects the row in the
same diff (`docs/questions.md` #5, answered).

Nor is a Produces cell that omits a file the done-when forces, as `w3o`'s,
`w3p`'s and `w3q`'s did: the implementing PR adds the file to the row in the same
diff and its decision record says which clause needs it. It is a gap, for a spec
PR, once the done-when itself, the row's dependencies or another row in flight
would have to change.

## Plan reviews

A `⏸` row runs `/plan-review` instead: re-read `ROADMAP.md` and `DESIGN.md`
against what the last few tasks actually measured, in the shape of
`docs/decisions.md` § The W0 plan review, then the `retro` skill over the same
tasks — what in the environment (checks, `CODING_STANDARDS.md`, `CLAUDE.md`,
the skills) made them cost what they did. The retro's edits ride the gate's PR;
a `.github/workflows/` edit becomes a proposal in `docs/questions.md` (§ Merge
authority). Gates sit every two or three tasks
and at every milestone, unless `docs/decisions.md` records why one was dropped. Every gate's PR is merged into the milestone branch by
the loop. An ordinary gate then carries on; a **milestone review** goes on to
close the milestone: its PR sets the `Milestone branch:` line to the next
milestone's branch, and it marks the milestone PR ready *before* merging that
PR — the merge is what puts the next milestone's first task at `next` on M, and
the gate's own open PR is what holds the watchdog until then. It then writes the
milestone PR's body, merges it into `main` once its CI is green, and fires the
Routine. That firing cuts the
next milestone's branch from `main`, and the chain carries on.

If the milestone PR's diff touches `.github/workflows/` — read from the diff,
never from `human-merge-required` (§ Merge authority) — or the merge into
`main` is refused for a permission the session does not have, the milestone
review notifies the human
once, naming the PR and which of the two it is, and stops. Any other red CI or
a conflict on the milestone PR is the milestone review's to fix before it
merges — red CI through a reviewed PR into M, never a commit pushed to M, since
the reviewer skips the milestone PR; a conflict by merging `main` into M; if the session dies first, the watchdog's
two-hour exception finishes it (§ When the loop is stuck). While the milestone PR is ready and unmerged the
watchdog starts nothing: the queue on M already names the next milestone's
first task, and running it on the closed milestone's branch is the thing that
check exists to stop. The next firing after the merge picks the chain up again.

## The final product

The last milestone review (M5) closes the queue instead of naming a next
milestone: it merges its milestone PR as above, leaves no row `next`, and
notifies the human once that the product is ready for review, linking the
milestone PRs and `docs/questions.md`. That review is the human's, and the only
one.

## When the loop is stuck

**A session that finds the chain stuck on something it can fix fixes it**, in
that session, and does not stop at reporting it. A report waits for the human,
who does not watch the loop; the fix usually costs one push. The chain halts
for the human only on what § Merge authority and § Plan reviews reserve to
them: a `held` row, a PR that edits `.github/workflows/`, and a merge refused
for a permission the session lacks. Everything else that stops it is the
loop's own work:

- **A PR conflicting with its base.** Merge the base in, resolve, push
  (§ The milestone branch).
- **No verdict, or no check run, on the head commit.** Look for the conflict
  first; if there is none, re-run the workflow run that failed or was
  cancelled. Never an empty commit or a close-and-reopen to kick it.
- **A clean verdict that came before CI had finished.** Nothing may wake a session
  for a run that turns green, so the one that reads the verdict waits for the
  run with a background command, and merges when it is green.
- **A verdict or red CI nobody answered.** The session that opened the PR has
  died or been archived. Adopt the PR: subscribe to it and take it through
  `/next-task` steps 5 and 6, counting the PR's verdicts, not your own
  (§ The review loop).
- **A draft task PR nobody finished.** Its session died after the claim. Adopt
  the PR and take it from `/next-task` step 4.
- **A milestone PR left ready and unmerged.** The milestone review died. Fix
  its CI or conflict as § Plan reviews says and merge it, unless its diff
  touches `.github/workflows/` or the merge is refused, which are the human's.

A fix is still a change like any other: it goes through a reviewed PR, it is
validated before the push, and it never skips a test, disables a check, or
merges what a review has not passed. When the cause is one the procedure gave
no owner — the `w2c` conflict was — the fix also names the owner, in this
file and in the decision record of the PR that made it. The watchdog's two
exceptions are where an unattended stall is found (§ The chain).

## The chain

**A Routine session cannot start another session.** Routines run with no
permission mode ([Routines](https://code.claude.com/docs/en/routines): "there is
no permission-mode picker"), and `create_session` refuses a parent whose mode it
cannot read. There is no setting that changes this. So the Routine *is* the
worker, and both paths below drive the Routine rather than spawn around it.

- **Watchdog.** The Routine finds the milestone branch (creating it when `main`
  names one that does not exist yet, merging `main` into it when `main` is
  ahead, and opening the draft milestone PR once it has commits of its own),
  then runs its checks and, only if all of them hold, works the task itself in
  that same session: no milestone PR is ready, the queue has a `next`
  row, no `claude/task-*` PR is open, and nothing is `held`. An open task PR
  that conflicts with M is brought up to date instead, since nothing else
  would wake its session (§ The milestone branch). The checks are what
  stop it double-starting a task or starting the next milestone on a branch
  whose merge is waiting (§ Plan reviews); claiming the task
  or gate before any work is the other half of that guard, because GitHub
  accepts only the first push of a branch. A live session pushes at least once
  an hour, so two hours without activity on an open PR means its session is
  gone (a draft parked behind its open `-spec` PR counts that PR's activity as
  its own), and the watchdog adopts it rather than reporting it (§ When the loop is
  stuck).
- **Fast path.** On merging, the session fires the Routine (`fire_trigger`)
  instead of waiting for the schedule, so the next task starts in a fresh
  session with a clean context. The checks run again on that firing, which is
  what keeps the fast path from passing a `held` row.

  **Set the Routine up from the claude.ai Routines UI**, not from a session — a
  Routine created through the MCP tool stores no connector grants, and its fired
  sessions would come up without the GitHub tools the checks need. New session
  per firing, push notifications on, this repository as the source, with this
  prompt:

  ```text
  Watchdog for the DnD-Simulator task loop. Be brief and cheap in the
  checks below: do not read DESIGN.md, ROADMAP.md or docs/decisions.md for them.

  1. Read docs/progress.md on main. If it does not exist there, stop silently.
     Its `Milestone branch:` line names the milestone branch M.
  2. If M does not exist, create it from main and push it. If main has
     commits M lacks, merge main into M and push. If M has commits main lacks
     and no pull request from M into main exists, open one as a draft, titled
     after the milestone.
  3. If the pull request from M into main is open and not a draft, stop
     silently — the milestone is closing, and its merge is waiting.
     Exception: if its last activity is over two hours old, the milestone
     review died: finish it (docs/workflow.md § When the loop is stuck), and
     notify the user in one sentence only for what that section reserves to
     them.
  4. Read docs/progress.md on M. Find the row whose status is `next`. If there
     is none, or any row is `held`: stop, notifying the user in one sentence
     for a `held` row.
  5. If a pull request with a `claude/task-*` head branch is open, a task is
     in flight. If GitHub reports it conflicting with its base, merge the base
     into its head branch, resolve the conflict, run the pre-commit hooks,
     push, and stop: a conflicting PR runs no CI and no review, so nothing
     else will wake its session. If you cannot resolve it, say so in one
     sentence naming the PR and the files. Otherwise stop silently.
     Exception: if its last activity is over two hours old, its session is
     gone: adopt the PR and drive it to a merge into M from `/next-task`
     step 5, or from step 4 if it is still a draft (docs/workflow.md § When
     the loop is stuck), notifying the user in one sentence only for what
     that section reserves to them.

  Only if all of these pass: run `/next-task` yourself, in this session, on M,
  and drive it to a PR merged into M. Never call `create_session` — a Routine
  session has no permission mode, so that call is always refused. Never stop
  to ask the user a question: docs/workflow.md § Questions for the human says
  what to do instead.
  ```

Neither path ever passes a `held` row, or a milestone PR that is ready and
unmerged.

## Token cost

The loop is designed to be cheap, and the design is load-bearing, not incidental:
the reviewer cancels superseded runs and routes prose-only diffs to the cheaper
pass; sessions grep `DESIGN.md`, `ROADMAP.md` and `docs/decisions.md` for the one
claim they need and never read them end to end; the round cap bounds the worst
case at four reviews per task; and the watchdog's prompt is five checks long.
