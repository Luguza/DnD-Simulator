---
name: feature-authoring
description: Write a class, subclass, feat or species feature for the D&D simulator — quote the rule, pick the hook, implement or declare every clause, give a buff or debuff its Perturbation profile, and write the golden. Use when a task packet hands you feature ids to author.
---

# Authoring a feature

**Read, in this order, and nothing else of the documentation:** this page; your
features' rows in `docs/feature-hook-map.md` and, for each code in their `gap` column,
its row in § Gaps (`grep`, the file is long); in `docs/hooks.md`, `### Context` and the
section of each context you handle; `src/dndsim/features/TEMPLATE.py`, which you copy;
and the exemplar nearest your feature under `src/dndsim/features/classes/`:

| Yours is | Copy |
|---|---|
| a rider on a hit | `rogue/sneak_attack.py` |
| a Reaction, or anything the player chooses to use mid-event | `rogue/uncanny_dodge.py` |
| an action the player takes, with uses, that leaves a state behind | `barbarian/rage.py` with `barbarian/raging.py` |

A docstring's pointer to `docs/decisions.md` is for maintainers. You need none of
`DESIGN.md`, `ROADMAP.md` or `docs/decisions.md`; if you think you do, that is a gap in
this page: report it.

## 1. Quote the rule

Never write a rule from memory. `uv run dndsim content fetch` fills `data/`; then

```sh
uv run python -c "from dndsim.content.loader import Dataset; from dndsim.content.refs import *
for f in subclass_features(Dataset(), 'Barbarian', 'Berserker'): print(f.name, f.level, f.text, sep=' | ')"
```

`class_features(data, class)` and `optional_feature(data, name)` are its siblings; the
page number is the entry's `page` in the JSON under `data/5etools/`. Copy the governing
sentences whole into `SOURCE_REF`, then **split them into clauses. Every clause ends up
in a handler, in `NEEDS_HOOK` or in `APPROXIMATED`; none is dropped.** That includes a
clause that a condition you apply already implements: read the condition's class under
`src/dndsim/conditions/` and check that it does.

## 2. Pick the hook, not the `if`

The hook's **scope** in `docs/hooks.md` decides who `self.owner` is, so a feature never
compares `ctx.attacker` with its owner. `on_hit` and `on_hit_taken` are the same hit
from its two sides. A handler is `(self, ctx: <the hook's context>) -> R`: `R.APPLIED`
if it changed something, `R.SKIPPED` if its conditions were not met.

| You want to | Write |
|---|---|
| give or impose an edge | `ctx.grant_advantage(self.name)`, `ctx.impose_disadvantage(...)`; a `Feature` passes `self.ID` |
| change a d20 before it is rolled | `ctx.bonus.add(flat=2)`, `ctx.bonus.add(dice="1d4")` |
| add damage | `ctx.damage.add(dice="2d6")`, `ctx.damage.add(flat=3)` |
| defend | `ctx.add_resistance(...)`, `ctx.halve(...)`, `ctx.reduce(flat=5)` |
| leave a state on someone | `ctx.apply_effect(target, effect)` |
| start something else (damage, a save, a push, an attack) | `ctx.follow_up(...)`, after the event |
| spend a use | `self.creature.resources.can_spend(key)`, then `.spend(key)` |

`self.owner` answers questions about a creature; `self.creature` is the same creature
with its `resources`, `effects`, `economy` and `stats`. On an `Effect` there is only
`owner`; keep the `Creature` you were given, as `raging.py` does, if you need more.

Three words on `@hook`, each enforced for you and each spent only by `R.APPLIED`:

- **`once_per=`** is a frequency limit. `Reset.TURN` is "once per turn", *any* creature's
  turn, so it is back for an Opportunity Attack. `Reset.OWN_TURN` is "once on each of
  your turns". Match it to the words you quoted.
- **`costs=`** is a Reaction or Bonus Action.
- **`gate=ID`** asks the build's policy. "You can", with something to lose, is a gate; a
  benefit that is never refused is not. What the policy also chooses (which option, whom,
  how many) is a `Param` in `PARAMS`, read from `ctx.choices["name"]`.

## 3. The traps

- **`dice` doubles on a Critical Hit; `flat` never does.** Never fold one into the other.
- **A number that scales is read**: `self.table_int("Rage Damage")`. The columns are the
  class table's (`SUBCLASS` set reads the subclass's; its class's is then
  `table_value(self.tables, self.CLASS, column, level)` from `content/tables.py`). A
  number the prose prints outright ("8 plus", "30-foot") is written.
- **An effect applied in a hook does not act on that same event.** Reckless Attack both
  applies its effect and grants Advantage on the attack at hand.
- **A context is dead when the handler returns.** Store values, never `ctx` or its bags.
- `ctx.veto()` only in `phase=Phase.EARLY` or `FINAL`; `LATE` and `FINAL` need a
  `# PHASE: <why>` comment. Default to neither.
- No `try`, `hasattr`, `getattr`, private access or `isinstance` chain; under 60 lines of
  code a file, not counting imports, docstrings, comments and the quote.

## 4. States, saves and actions

A state is an `Effect` subclass with its own `ID`, `SOURCE_REF` and handlers, or a
condition from `src/dndsim/conditions/`. It ends by itself:

- `duration=`: `Duration.minutes(1)`, or, for "until the start of your next turn",
  `Duration.until_start_of_next_turn_of(self.owner.initiative)` — **your** initiative,
  also when the effect sits on the enemy. `charges=1` and `self.consume()` end one after
  a use.
- `caster=` is who made it, `repeat_save=RepeatSave(ability, dc, SaveRepeat.TURN_END)`
  rolls "repeats the save at the end of each of its turns" and ends it.
- "Once" across a second application is `STACKING`: `REFRESH` unless you say otherwise.

A DC is `save_dc(self.creature, Ability.STRENGTH)` (`engine/saves.py`), 8 + proficiency
+ the modifier of the ability named. A save asked for by a **handler** is a follow-up:

```python
ctx.follow_up(ForceSave(
    (ctx.defender,), Ability.WISDOM, dc, self.owner,
    against=Against(self.ID, Frightened.CONDITIONS),
    on_failure=lambda target: (GiveEffect(target, Frightened(target, ...)),),
))
```

Something the player does on their turn is a **Command**: an `Action` subclass whose
`ID` is in the feature's `COMMANDS` and which `commands(world)` returns, one for each
target or a single one when a `Param(..., selects=True)` picks them. `_permits()` says
whether it can be done and changes nothing; `_perform(rng)` does it, the `COST` already
paid. It is handed the `rng` and can keep `world`, so it calls the engine directly, in
`with one_event(actor):` (`creatures/effects.py`): `force_save()`, `save_for_half()`,
`resolve_damage()`, `heal()`, `target.effects.apply(...)`. `world.holder(chosen)` turns a
chosen creature into its `Creature`; `log=world.log` goes to each.

A limited use is a pool the feature adds in `__init__`, keyed by its own `ID`, with each
rest that refills it written out:
`ResourceSpec(self.ID, "Label", 1, (Recovery(RecoveryTrigger.LONG_REST, ALL),))`.

## 5. The profile

**A feature that changes how a creature attacks, is attacked, or may act for a while
declares what it changes**, or the policy cannot value it. `BUFF_PROFILE` is for you and
your allies, `DEBUFF_PROFILE` for enemies, both on the `Feature` and not on its `Effect`:

```python
DEBUFF_PROFILE = Perturbation(
    their_disadvantage=True,
    targets="enemies.within(30)",
    duration=Duration.minutes(1),
    save=lambda f: Save(Ability.WISDOM, save_dc(f.creature, Ability.STRENGTH)),
    repeat=SaveRepeat.TURN_END,
)
```

- Every key is read **from the creature the effect sits on**; `features/perturbation.py`
  says what each means. The keys are closed: a clause no key fits is left out of the
  profile and named in a comment beside it, never bent into a near one. An effect with no
  key that fits has no profile. Extra damage on your own hit is a rider and has none.
- A number that scales, or that depends on the owner, is a function of the feature.
- **If the text has a saving throw, `save=` is set**, and `repeat=` when it is repeated,
  at the end of the turn the text names. `ends_on_damage=True` for "until it takes
  damage"; `max_targets=` for "one creature"; no `duration=` when it is over with the
  event it answers. `targets=` is a path of `docs/apl.md` § Namespace.

## 6. When it does not fit

Both are successes, tuples with one entry per clause, and a batch without any is audited:

- `NEEDS_HOOK = ("on_X: <what is missing and the clause it stops>",)`: cannot be
  expressed. The rest of the feature is still written; a handler that can do nothing
  returns `R.SKIPPED`.
- `APPROXIMATED = ("<what is lost, and why>",)`: expressed lossily.

Never edit `hooks/`, `engine/` or `core/` to make it fit.

## 7. The golden

`tests/golden/test_<feature>.py`, copied in shape from `test_uncanny_dodge.py` (a
handler) or `test_rage.py` (a Command and a state). Work each number out **from the quote,
before running the code**, as arithmetic in a comment, and assert exact integers:

- `strike(attacker, target, [d20, *damage dice])` resolves one attack and fails if a face
  is left over; `struck.parts_by_source` is damage by source `ID`.
- Anything about sides, distance, follow-ups or time needs a `World`: seat both creatures
  on it, and give it `rng=scripted_rng([...])`, which the follow-ups roll on.
- Cover: it applies; it does not when its condition fails; a Critical Hit, if it deals
  damage; the budget or use runs out; the state ends when the text says; the profile, read
  with `.of(feature)`.
- `data/` is not in CI: type the table column in by hand.

## 8. Before you hand it over

`uv run pre-commit run --all-files`, `uv run pytest`, and one row per feature id:
`implemented | needs_hook | approximated`, with the reason for the last two.
