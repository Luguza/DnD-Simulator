---
name: feature-authoring
description: Write a class, subclass, feat or species feature for the D&D simulator — quote the rule, pick the hook, implement or declare every clause, give a buff or debuff its Perturbation profile, declare what it is worth, and write the golden. Use when a task packet hands you feature ids to author.
---

# Authoring a feature

**Read, in this order, and nothing else of the documentation:** this page; your features'
rows in `docs/feature-hook-map.md` and, for each code in their `gap` column, its row in §
Gaps (`grep`, the file is long); for a handler, in `docs/hooks.md`, `### Context` and the
section of each context you handle; `src/dndsim/features/TEMPLATE.py`, which you copy; and
the exemplar nearest your feature under `src/dndsim/features/classes/`:

| Yours is | Copy |
|---|---|
| a rider on a hit | `rogue/sneak_attack.py` |
| a Reaction, or anything the player chooses to use mid-event | `rogue/uncanny_dodge.py` |
| an action the player takes, with uses, that leaves a state behind | `barbarian/rage.py` with `enter_rage.py` and `raging.py` |
| one of several options of another feature, each with an id of its own | `rogue/trip.py` with `cunning_strike.py` |

Read any source under `src/`, but neither follow nor copy its pointers to
`docs/decisions.md`. Needing that file, `DESIGN.md` or `ROADMAP.md` is a gap in this page:
report it.

## 1. Quote the rule

Never write a rule from memory. `uv run dndsim content fetch` fills `data/`; then

```sh
uv run python -c "from dndsim.content.loader import Dataset; from dndsim.content.refs import *
for f in subclass_features(Dataset(), 'Barbarian', 'Berserker'): print(f.name, f.level, f.text, sep=' | ')"
```

`class_features(data, class)` and `optional_feature(data, name)` are its siblings. A
species' traits are `species(data)['Orc'].traits` (`content/species.py`); a feat is
`prose(entry['entries'])` of its XPHB entry in `data.read('feats.json')['feat']`. The page
is the entry's `page` in the JSON. Copy the governing sentences whole into `SOURCE_REF`,
then **split them into clauses. Every clause ends up in a handler, in `NEEDS_HOOK` or in
`APPROXIMATED`; none is dropped.** If a condition you apply is to carry one, check in its
class under `src/dndsim/conditions/` that it does. A number or a term your sentence leans
on but another feature defines (a save DC, "Monk weapon") is quoted too, after its
heading, with both pages in the citation: `"XPHB 103, 101"`.

A class feature sets `CLASS`, `LEVEL` and, for a subclass's, `SUBCLASS` (the short name,
`"Berserker"`) even when it reads no table: a build is checked against them. A feat or a
species trait sets neither `CLASS` nor `SUBCLASS`, or every other class's build is refused;
"when you reach character level 5" is its `LEVEL`.

What a character chose of its species (a dragon, a giant, a legacy) is `self.lineage`, for
a feature that names in `LINEAGES` the choices it is for, as the XPHB prints them; one of
any other is refused it. A golden passes `lineage="Red"` to the feature, a trial to its `Trial`.

"The ability increased by this feat" is `self.raised`, for a feature whose `RAISED_BY` is
the feat's name as the XPHB prints it: `save_dc(self.creature, self.raised)`. A golden
passes `raised=Ability.WISDOM` to the feature, a trial `raised={"Telekinetic": Ability.WISDOM}`.
The increase itself, and every proficiency, Expertise and Hit Point maximum a feat gives, is the Builder's.

## 2. Pick the hook, not the `if`

The hook's **scope** decides who `self.owner` is, so a feature never compares
`ctx.attacker` with its owner: `on_hit` and `on_hit_taken` are one hit from its two sides.
A handler is `(self, ctx: <the hook's context>) -> R`: `R.APPLIED` if it changed
something, `R.SKIPPED` if its conditions were not met.

| You want to | Write |
|---|---|
| give or impose an edge | `ctx.grant_advantage(self.name)`, `ctx.impose_disadvantage(...)`; a `Feature` passes `self.ID` |
| change a d20 before it is rolled | `ctx.bonus.add(flat=2)`, `ctx.bonus.add(dice="1d4")` |
| add damage | `ctx.damage.add(dice="2d6")`, `ctx.damage.add(flat=3)` |
| defend | `ctx.add_resistance(...)`, `ctx.halve(...)`, `ctx.reduce(flat=5)` |
| leave a state on someone | `ctx.apply_effect(target, effect)` |
| start something else (damage, a save, a push, an attack) | `ctx.follow_up(...)`, after the event |
| let a creature move "up to half its Speed" at once | `ctx.follow_up(MoveUpTo(...))`, as `rogue/withdraw.py`; from a Command, `resolve_follow_up(self.world, self.ID, MoveUpTo(...))` (`engine/follow_ups.py`) |
| make an Opportunity Attack at a creature that stays in reach, as Sentinel | `ctx.follow_up(MakeOpportunityAttack(self.owner, foe))`, with neither `costs=` nor `gate=` on the handler: the attack takes the Reaction and asks the policy's `opportunity_attack` entry itself. Who is near enough, and seen, is yours to ask |
| spend a use | `self.creature.resources.can_spend(key)`, then `.spend(key)` |

`self.owner` answers questions; `self.creature` is the same creature with its `resources`,
`effects`, `economy` and `stats`. An `Effect` has only `owner`; if it needs more, keep the
`Creature` you were given, as `raging.py` does.

Three words on `@hook`, enforced for you and spent only by `R.APPLIED`:

- **`once_per=`** is a frequency limit. `Reset.TURN` is "once per turn", *any* creature's
  turn, so it is back for an Opportunity Attack. `Reset.OWN_TURN` comes back as your turn
  starts. Alone it is "not again until the start of your next turn", spent on anyone's
  turn; for "once on each of your turns" the handler also asks
  `self.creature.on_own_turn`, or an Opportunity Attack gets it.
- **`costs=`** is a Reaction or Bonus Action.
- **`gate=ID`** asks the build's policy. "You can", with something to lose, is a gate; a
  benefit that is never refused is not. What the policy also chooses (which option, whom,
  how many) is a `Param` in `PARAMS`, read from `ctx.choices["name"]`; where to
  walk is one that `moves`, written as a `move:` clause, and `None` for `hold`. An option that is
  a feature of its own is gated by the id of the feature it belongs to and declares its
  own `Param`.
- **`order=1`** runs a handler after another feature's on the same hook, to change what
  that one added (`ctx.damage.replace()`).

## 3. The traps

- **`dice` doubles on a Critical Hit; `flat` never does.** Extra damage "when you hit and
  deal damage" is a `DealDamage` at `on_attack_resolved`, where you double the dice yourself:
  `monk/mercy/hand_of_harm.py`.
- **`allies` are those standing.** One at 0 hit points is in `allies.down`, and no selector
  names the owner: a healing feature asks for both, as `monk/mercy/hand_of_healing.py`.
- **A number that scales is read**: `self.table_int("Rage Damage")`. The columns are the
  class table's (`SUBCLASS` set reads the subclass's; its class's is then
  `table_value(self.tables, self.CLASS, column, level)` from `content/tables.py`, as
  `monk/martial_arts_column.py`). A
  number the prose prints outright ("8 plus", "30-foot") is written.
- **`ctx.weapon.ranged` is the weapon, `ctx.attack.ranged` the attack**: a thrown dagger
  is a Melee weapon making a ranged attack. For what `ctx.weapon` does not list
  (`martial`), narrow it: `isinstance(weapon, Weapon)` from `creatures/stats.py`.
- **Dexterity in the place of Strength** for Unarmed Strikes and some weapons is
  `owner.dexterous_with = self._dexterous` in `__init__`: a method that takes the `Weapon`
  and answers for now ("while you aren't wearing armor"). It covers the attack, its damage
  and the DC of a Grapple or Shove, which is `unarmed_dc(creature)` (`actions/unarmed.py`).
- **A weapon the text makes for one attack**, as the Psychic Blade, is
  `MAKES = ("Psychic Blade",)`, and the build does the rest: its owner attacks with it
  in the Attack action and as an Opportunity Attack, with a free hand, and may use its
  mastery. An attack with one at another cost is a subclass of `Attack` whose `weapon` is
  taken from `self.creature.makes`; `dataclasses.replace(blade, damage=...)` gives it another
  die. A golden or a trial has no build: give the `Creature` `makes=(PSYCHIC_BLADE,)`, from
  `weapon_fixtures.py`, and its name in `mastered_weapons`. A bare `attack` row uses only
  what is held: a policy names the blade, `with: {weapon: Psychic Blade}`, and a trial puts
  `EmptyHanded` of `trials_rogue_soulknife.py` `beside`.
- **What type an attack deals** is settled at `on_damage_rolled`: `ctx.thrown.amounts()`,
  as `feats/slasher.py`. At `on_hit` another feature may still retype it.
- An entry of `ctx.disadvantage_sources` is `"<source>: <reason>"`, never the bare reason
  `ctx.ignore_disadvantage()` takes: compare with `endswith()`, as `feats/sharpshooter.py`.
- **Of two d20s, the one that does not count may be rerolled too**: a feature that answers a
  face on the table asks `ctx.roll.dice`, not `ctx.roll.natural`, as `species/halfling/luck.py`.
- **"Immediately after"** is over with the next attack, action or walk, and with the turn:
  `feats/great_weapon_master.py`. "If you remain within 5 feet" is over for good once the
  two have parted: `feats/protection.py`. A handler that only keeps such a state returns
  `R.APPLIED` when it changes it, or `check` takes it for one that never works.
- **An effect applied in a hook does not act on that same event.** Reckless Attack both
  applies its effect and grants Advantage on the attack at hand.
- **A context is dead when the handler returns.** Store values, never `ctx` or its bags.
- **An Unarmed Strike has a weapon**, `UNARMED_STRIKE` (`creatures/stats.py`); `ctx.weapon
  is None` is an attack with no weapon at all.
- **Immunity to a condition** is an `EARLY` veto at `on_effect_applied`, as
  `conditions/petrified.py` writes it; Resistance is a handler at `on_incoming_damage`.
- To keep a creature from making Opportunity Attacks, an effect *on it* vetoes
  `on_leave_reach` in `EARLY`: that stops its own and nobody else's.
- To end or spend from your side what sits on another creature, hold that `Creature`, as
  `Grappling` does (`actions/unarmed.py`).
- `ctx.veto()` only in `phase=Phase.EARLY` or `FINAL`; `LATE` and `FINAL` need a `# PHASE:
  <why>` comment. Default to neither: `ctx.halve()` is applied in the right order whenever
  it is called.
- No `try`, `hasattr`, `getattr`, private access or `isinstance` chain; under 60 lines of
  code a file, not counting imports, docstrings, comments, the quote and the `EXPECTATION`
  with the functions it calls. A longer one puts
  its state or Command in its own module, as Rage does.

## 4. States, saves and actions

A state is an `Effect` subclass with its own `ID`, `SOURCE_REF` and handlers, or a
condition from `src/dndsim/conditions/`. It ends by itself:

- `duration=`: `Duration.minutes(1)`, or, for "until the start of your next turn",
  `Duration.until_start_of_next_turn_of(self.owner.initiative)` — **your** initiative,
  also when the effect sits on the enemy. `charges=1` and `self.consume()` end one after a
  use; "the next attack roll against it" is consumed at `on_incoming_attack_declared`,
  since a miss uses it up too.
- `caster=` is who made it, `repeat_save=RepeatSave(ability, dc, SaveRepeat.TURN_END)`
  rolls "repeats the save at the end of each of its turns" and ends it.
- `SPEED_HALVED = True` halves its holder's Speed and `SPEED_DOUBLED = True` doubles it, after
  every `speed_change_ft`.
- `STACKING` is what a second application does: `REFRESH` (the default) restarts the
  first, `UNIQUE_PER_SOURCE` holds one for each `caster`, `STACK` holds both, `REJECT`
  ignores the second. Refreshing keeps the *first* object and its fields, so for "until
  you use this feature again" on another creature, remove the old one and apply the new.
  A condition is not refreshed: each application keeps its own deadline, repeat save and
  caster, and the creature has the condition until the last one ends, so a clause you add to
  one must be safe to do twice. Grappled is held once for each grappler, and Exhaustion
  counts levels.

A DC is `save_dc(self.creature, Ability.STRENGTH)` (`engine/saves.py`), 8 + proficiency +
the modifier of the ability named. A save asked for by a **handler** is a follow-up:

```python
ctx.follow_up(ForceSave(
    (ctx.defender,), Ability.WISDOM, dc, self.owner,
    against=Against(self.ID, Frightened.CONDITIONS),
    on_failure=lambda target: (GiveEffect(target, Frightened(target, ...)),),
))  # and on_success=, for what a success leaves; damaging=True if either deals damage
```

Something the player does on their turn is a **Command**: an `Action` subclass whose `ID`
is in the feature's `COMMANDS` and which `commands(world)` returns, **once and not once
per target**: whom it is for is a `Param(..., selects=True)`, one creature or several.
`_permits()` says whether it can be done and changes nothing; `self.choices` is still
empty there. `_perform(rng)` does it, the `COST` already paid, and calls the engine:

```python
def _perform(self, rng: Rng) -> None:
    actor, dc = self.actor, save_dc(self.actor, Ability.STRENGTH)
    actor.resources.spend(self.ID)
    near = actor.within(30)  # never the actor; the policy may have picked too far
    targets = [one for one in self.choices["targets"] if one in near]
    with one_event(actor):  # creatures/effects.py
        saves = force_save(actor, targets, ability=Ability.WISDOM, dc=dc, rng=rng,
                           against=..., log=self.world.log)
        for one, save in zip(targets, saves, strict=True):
            if save.outcome is SaveOutcome.FAILURE:
                one.effects.apply(...)
```

`save_for_half()`, `resolve_damage()` and `heal()` are called the same way. "No action
required" is `COST = None`, and then `_permits()` must be false once it is done, or the
policy takes it until the turn raises. No policy can read that your state is already up,
so refuse to pay for it twice; an engine Command you only reprice, such as a Bonus
Action Dash, keeps the rules it has. A second thing the player may do, such as pay a Rage
for the use back (`resources.restore(key)`), is a second Command, `<ID>_restore`.

**"When you take the Attack action, you can expend ..." is not a Command** but a gated
handler at `on_action` that asks `ctx.kind`: a free Command could be taken with no attack
after it. "You can replace one of your attacks" is one, with `ATTACKS = 1`.

Who stands in an area of effect is `in_sphere()`, `in_cone()` or `in_line()` of
`features/areas.py`, aimed at the creature a `Param(..., selects=True)` names; that it is
within range and in sight is yours to ask, with `world.in_line_of_sight()`.

Several attacks or actions in one Command are each carried out with `self.fold()`, as
`monk/strikes.py`; an attack in it is given its `trigger` there, or a policy's `trigger.crit`
reads the attack before.

A limited use is a pool the feature adds in `__init__`, keyed by its own `ID`, with each
rest that refills it written out: `ResourceSpec(self.ID, "Label", 1,
(Recovery(RecoveryTrigger.LONG_REST, ALL),))`. Another feature's pool is keyed by *its*
`ID`. With a wrong key `can_spend()` just says no and your feature never fires, so have
the golden see it spend. Hit Point Dice are a character's own pool, `HIT_POINT_DICE` of
`creatures/resources.py`, whose `spec.die` is the die; a creature without them has no such
pool. In a golden add `hit_point_dice(Dice(1, 10))` to its `resources`; a trial puts `Hardy` of
`trials_feats_alert_to_lucky.py` `beside`. What a finished rest gives is given as the next
fight starts, once: `feats/musician.py`.

## 5. The profile

**A feature that changes how a creature attacks, is attacked, or may act declares it**, or
the policy cannot value it. `BUFF_PROFILE` is for you and your allies, `DEBUFF_PROFILE`
for enemies, both on the `Feature` and not on its `Effect`:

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
  says what each means. The keys are closed: a clause none fits is named in a comment
  beside the profile, never bent into a near one. With no key that fits, or for a rider on
  a single hit (Sneak Attack), there is no profile. Advantage for you alone against one
  creature is `advantage=True` on you, with "against one creature" in the comment.
- What scales or depends on the owner is a function of the feature, a `duration=` until
  your next turn included.
- **If the text has a saving throw, `save=` is set**, and `repeat=` when it is repeated,
  `TURN_START` or `TURN_END` as the text names it. `ends_on_damage=True` for "until it
  takes damage"; `max_targets=` for "one creature"; no `duration=` when it is over with
  the event it answers. `targets=` is a group of `docs/apl.md` § Namespace (`allies` for "you and your allies"
  too), or `"target"`
  for the creature you hit or chose. Prone, which its target ends by standing up, lasts
  until the start of your next turn.
- The profile is what a *failed* save does; what a success leaves goes in the comment.

## 6. The expectation

**Every feature says in `EXPECTATION` what it is worth**, worked out from the quote and
from nothing of `dndsim`'s: `check` refuses one that reads the engine or your own handlers.
It is measured in 200,000 attacks and your number has to lie inside the interval.

```python
EXPECTATION = {
    "dealt": lambda at: 2 * (21 - at.target_ac + at.strength + at.proficiency) / 20,
}
```

- The measures, `MEANS` and `RATES` in `tests/statistical/measure.py`: what the feature
  adds a round to the damage `dealt`, `taken` (negative for what it keeps off you) and
  `healed`; and, with it, how often you `hit` or `crit`, the foe hits you (`foe_hit`) or
  fails your save (`foe_save_failed`). Name those your feature changes. `at` is `Inputs` in
  `trial.py`, whose docstring describes the fight.
- Halving rounds down: for a sum of d6s or other even dice, what it keeps off is half and
  1/4 more.
- None of the measures shows it (movement, a skill, temporary hit points)? Then it is the
  reason, as text: `EXPECTATION = "Speed: nobody moves in a trial"`.

**A feature with a number or a profile has a `Trial`** in
`tests/statistical/trials_<class>.py`, copied from the two there: its level, abilities,
weapon and `tables=`. `entries=` are its APL rows if its bare ids will not do, `beside=`
what it needs to work (a Berserker's feature needs `Rage`), `foe_type=` the damage its
Resistance is to. The same trial measures the
profile while it holds, and fails one more than 10% off. If that is because no key can say
a clause, such as a die of yours the effect costs,
`lacks={"dealt": "<the clause>"}` (or `taken`, `turns`) reports that comparison instead.
"Too wide to decide" is answered by more `attacks=`; a feature that waits for a Critical
Hit puts `Keen` of `trial.py` `beside` it and writes `at.crit`, as `feats/crusher.py`,
since 1 attack in 20 takes minutes to measure. One that spends a pool sets `rounds=` no longer
than the pool lasts. A trial takes any effect of yours on the foe for the profile's, one a
*successful* save leaves too, and gives no `PARAMS` to a Command its feature only `RIDES`:
`Spared` and `ThirdStrike` of `trials_monk.py` answer the two. Add trials, never harness code.

`uv run pytest tests/statistical/test_trials.py --record -k <your ID>` measures the trial
and, if it passes, records it in `recorded_<class>.json` beside it. Commit that file: the
suite fails a trial whose code has changed since it was recorded, comments and docstrings
apart. Never write a record by hand.

## 7. When it does not fit

Both are successes, and tuples with one entry per clause:

- `NEEDS_HOOK = ("on_X: <what is missing and the clause it stops>",)`: cannot be
  expressed. The rest of the feature is still written.
- `APPROXIMATED = ("<what is lost, and why>",)`: expressed lossily. Choose this one when
  the lossy version is nearer the rule than leaving the clause out.

A feature that is nothing but `NEEDS_HOOK` has no golden.

A state several features give, each with choices of its own, is an `Effect` in a module of its
own whose handlers have their own `gate=` ids; the feature that gives it adds them to its
`provides()`, as `classes/fighter/champion/heroic_warrior.py` does with
`heroic_inspiration.py`.

Name the gap where `TEMPLATE.py` writes `(#n)`: by the `(#n)` the map gives, or by its code
if the map still has it to `declare`. One neither covers is `(#new)`, and goes in your
report. Never edit
`hooks/`, `engine/` or `core/` to make it fit.

## 8. The golden

`tests/golden/test_<feature>.py`, copied in shape from `test_uncanny_dodge.py` (a handler)
or `test_rage.py` (a Command and a state). Work each number out **from the quote, before
running the code**, in a comment inside the test that asserts it, "it does nothing" tests too, and assert
exact integers written out, never computed from one of the test's inputs:

- `strike(attacker, target, [d20, *damage dice])` resolves one attack and fails if a face
  is left over; `struck.parts_by_source` is damage by source `ID`. Weapons are in
  `weapon_fixtures.py`; a Heavy one has Disadvantage under Strength 13, or under Dexterity
  13 if it is Ranged.
- Sides, distance, follow-ups and time need a `World` with both creatures seated. There
  are two scripts of dice: what a **follow-up** rolls comes from
  `World(rng=scripted_rng([...]))`, needed even for one that rolls nothing, what an attack or a **Command** rolls from the one
  given to `strike` or `execute(rng=)`.
- A gated handler needs a policy: `creature.dispatcher.bind(gate=Policy())`, with `Policy`
  from `interaction_fixtures.py`. That one chooses nothing: with a `Param`, bind a real
  `Apl`, as `tests/contract/test_choices_and_riders.py` does. `strike` is no action;
  `on_action` needs `Attack(...).execute(rng=...)`.
- Time: give each creature its own `InitiativeKey`, set the clock to the caster's turn
  before the effect is applied, then `world.clock.expire_before(TimeKey(...))`, as
  `test_rage.py`. A repeat save is rolled by `take_turn()` (`engine/turn.py`). A new
  turn's budgets are `creature.dispatcher.resets.turn_started(own=...)`.
- `parametrize` cases are written out in the decorator, not in a name it reads.
- Cover: it applies; it does not when its condition fails; a Critical Hit, if it deals
  damage; the budget or use runs out; the state ends when the text says; the profile, read
  with `.of(feature)`.
- `data/` is not in CI: type the table column in by hand.

A reviewer blind to your arithmetic works each number out again from your quote.

## 9. Before you hand it over

`uv run pytest tests/golden tests/contract/test_features.py
tests/contract/test_golden_arithmetic.py` as you work, and `uv run
pytest tests/statistical/test_trials.py --record` once the code is final; at the end `uv
run pre-commit run --all-files`, `uv run pytest`, `uv run dndsim check --packet <your
packet> --base <the branch you left>`, and one row per feature id:
`implemented | needs_hook | approximated`, with the reason for the last two.
