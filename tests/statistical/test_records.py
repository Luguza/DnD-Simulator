"""`Sources.digest()` tells a trial's code from any other, `read()` and `write()`
keep what passed on it, and a run measures no trial but the unrecorded and a
sample.

The sources are a small tree the test writes, and what a digest is of is a real
`Trial` whose features claim to come from modules in it. Nothing is measured.
"""

import os
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import fields, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Final, cast

import pytest
import test_trials
from measure import Report
from records import SAMPLE_SIZE, Listed, Sources, read, sample, write
from trial import Trial

from dndsim.apl.apl import Entry
from dndsim.features.base import Feature
from dndsim.rules.enums import Ability, DamageType
from weapon_fixtures import BREASTPLATE, LONGSWORD


class Alpha(Feature):
    """A test-local feature."""

    __slots__ = ()

    ID = "test.records_alpha"
    SOURCE_REF = ("test", "A sentence here.")


class Beta(Feature):
    """Another."""

    __slots__ = ()

    ID = "test.records_beta"
    SOURCE_REF = ("test", "Another sentence.")


ALPHA: Final = "dndsim/features/alpha.py"
BETA: Final = "dndsim/features/beta.py"

FILES: Final[Mapping[str, str]] = {
    "dndsim/__init__.py": "",
    "dndsim/engine/__init__.py": "",
    "dndsim/engine/attack.py": "SIDES = 20\n",
    "dndsim/tools/spike.py": "ROUNDS = 3\n",
    "dndsim/features/__init__.py": "",
    ALPHA: '''"""The Alpha feature."""

import dndsim.features.plain
from dndsim.content.tables import table
from dndsim.features import helpers
from dndsim.features.shared import share


class Alpha:
    """What it is."""

    SOURCE_REF = ("XPHB 51", "You have a feature.")
    EXPECTATION = "no measure shows it"

    BONUS = 2
    """What it adds."""

    def use(self, much: bool) -> int:
        """Uses it."""
        from dndsim.features.lazy import late

        # Twice when much.
        if much:
            return late(self.BONUS * 2)
        return share(self.BONUS) + table + helpers.HELP
''',
    BETA: "BETA = 1\n",
    "dndsim/features/plain.py": "PLAIN = 1\n",
    "dndsim/features/helpers.py": "HELP = 1\n",
    "dndsim/features/lazy.py": "def late(x):\n    return x\n",
    "dndsim/features/shared.py": "from dndsim.features.deep.tool import share\n",
    "dndsim/features/deep/__init__.py": "from dndsim.features.deeper import MORE\n",
    "dndsim/features/deep/tool.py": "def share(x):\n    return x\n",
    "dndsim/features/deeper.py": "MORE = 1\n",
    "dndsim/features/unused.py": "UNUSED = 1\n",
    "dndsim/content/__init__.py": "",
    "dndsim/content/tables.py": "table = 1\n",
    "dndsim/content/unused.py": "UNUSED = 1\n",
    "measure.py": "from closed_form import worth\n",
    "closed_form.py": "import intervals\n\nworth = 1\n",
    "intervals.py": "Z = 1.96\n",
    "other.py": "OTHER = 1\n",
}


@pytest.fixture(autouse=True)
def modules(monkeypatch: pytest.MonkeyPatch) -> None:
    """Puts the features in the tree, for the test alone: by `__module__` other
    tests tell a feature that ships from a local one."""
    monkeypatch.setattr(Alpha, "__module__", "dndsim.features.alpha")
    monkeypatch.setattr(Beta, "__module__", "dndsim.features.beta")


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """The folder `FILES` are written in."""
    folder = tmp_path / "tree"
    for name, text in FILES.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return folder


def digest(tree: Path, trial: Trial | None = None) -> str:
    """Of `trial`, by default Alpha's, on `tree` as it is now."""
    return Sources((tree,)).digest(trial or Trial(Alpha))


def add(tree: Path, name: str, code: str = "\nADDED = 1\n") -> None:
    """Appends `code` to a module."""
    with (tree / name).open("a", encoding="utf-8") as file:
        file.write(code)


def swap(tree: Path, name: str, old: str, new: str) -> None:
    """Replaces the one `old` in a module."""
    text = (tree / name).read_text(encoding="utf-8")
    assert text.count(old) == 1
    (tree / name).write_text(text.replace(old, new), encoding="utf-8")


# --- what leaves a digest alone ---------------------------------------------------


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('"""The Alpha feature."""\n', ""),
        ('"""What it is."""', '"""What it is,\n\n    at length."""'),
        ('    """What it adds."""\n', ""),
        ('"""Uses it."""', "'Used.'"),
        ("# Twice when much.", "# Doubled."),
        ("        # Twice when much.\n", ""),
        ("share(self.BONUS) + table", "(\n            share(self.BONUS) + table)"),
        ('"no measure shows it"', "'no measure shows it'  # yet"),
    ],
)
def test_comments_docstrings_and_layout_are_not_code(
    tree: Path, old: str, new: str
) -> None:
    before = digest(tree)
    swap(tree, ALPHA, old, new)
    assert digest(tree) == before


@pytest.mark.parametrize("name", ["dndsim/engine/attack.py", "measure.py"])
def test_a_comment_in_the_engine_or_the_harness_is_not_code(
    tree: Path, name: str
) -> None:
    before = digest(tree)
    add(tree, name, '\n# A remark.\n"""And a docstring."""\n')
    assert digest(tree) == before


@pytest.mark.parametrize(
    "name",
    [BETA, "dndsim/features/unused.py", "dndsim/content/unused.py", "other.py"],
)
def test_a_module_nobody_imports_is_not_the_trials(tree: Path, name: str) -> None:
    before = digest(tree)
    add(tree, name)
    assert digest(tree) == before


def test_a_new_feature_makes_no_other_trial_stale(tree: Path) -> None:
    before = digest(tree)
    add(tree, "dndsim/features/new.py", "from dndsim.features.alpha import Alpha\n")
    assert digest(tree) == before


# --- what changes it --------------------------------------------------------------


@pytest.mark.parametrize(
    "name",
    sorted(
        FILES.keys()
        - {BETA, "dndsim/features/unused.py", "dndsim/content/unused.py", "other.py"}
    ),
)
def test_code_a_trial_runs_changes_its_digest(tree: Path, name: str) -> None:
    before = digest(tree)
    add(tree, name)
    assert digest(tree) != before


def test_a_feature_beside_is_code_the_trial_runs(tree: Path) -> None:
    trial = Trial(Alpha, beside=(Beta,))
    before = digest(tree, trial)
    add(tree, BETA)
    assert digest(tree, trial) != before


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("BONUS = 2", "BONUS = 3"),
        ("BONUS = 2", "BONUS = 2.0"),
        ("if much:", "if not much:"),
        ("You have a feature.", "You have a feature!"),
        ("no measure shows it", "no measure shows it yet"),
    ],
)
def test_a_value_or_a_string_that_is_no_docstring_is_code(
    tree: Path, old: str, new: str
) -> None:
    before = digest(tree)
    swap(tree, ALPHA, old, new)
    assert digest(tree) != before


@pytest.mark.parametrize("package", ["content", "features"])
def test_content_the_engine_imports_is_code_the_trial_runs(
    tree: Path, package: str
) -> None:
    unused = f"dndsim/{package}/unused.py"
    code = f"from dndsim.{package} import between\n"
    add(tree, f"dndsim/{package}/between.py", f"import dndsim.{package}.unused\n")
    before = digest(tree)
    add(tree, unused)
    assert digest(tree) == before
    add(tree, "dndsim/engine/attack.py", code)
    before = digest(tree)
    add(tree, unused, "\nMORE = 1\n")
    assert digest(tree) != before


def test_a_new_or_a_gone_engine_module_changes_the_digest(tree: Path) -> None:
    before = digest(tree)
    add(tree, "dndsim/engine/saves.py")
    added = digest(tree)
    (tree / "dndsim/engine/attack.py").unlink()
    assert len({before, added, digest(tree)}) == 3


def test_code_moved_to_another_module_changes_the_digest(tree: Path) -> None:
    before = digest(tree)
    (tree / "dndsim/engine/attack.py").rename(tree / "dndsim/engine/strike.py")
    assert digest(tree) != before


def test_an_import_added_brings_in_the_module(tree: Path) -> None:
    add(tree, "dndsim/features/deeper.py", "from dndsim.features.unused import *\n")
    before = digest(tree)
    add(tree, "dndsim/features/unused.py")
    assert digest(tree) != before


def test_modules_that_import_each_other_are_each_read(tree: Path) -> None:
    add(tree, "dndsim/features/deeper.py", "import dndsim.features.alpha\n")
    before = digest(tree)
    add(tree, "dndsim/features/deeper.py")
    assert digest(tree) != before


def test_a_module_is_found_in_any_of_the_folders(tree: Path, tmp_path: Path) -> None:
    folders = tree, tmp_path / "tests"
    folders[1].mkdir()
    (tree / "intervals.py").rename(folders[1] / "intervals.py")
    before = Sources(folders).digest(Trial(Alpha))
    add(folders[1], "intervals.py")
    assert Sources(folders).digest(Trial(Alpha)) != before


def test_a_relative_import_is_refused_and_not_missed(tree: Path) -> None:
    add(tree, ALPHA, "from .unused import UNUSED\n")
    with pytest.raises(ValueError, match="relative import"):
        digest(tree)


CHANGED: Final[Mapping[str, Sequence[Any]]] = {
    "feature": (Beta,),
    "tables": ({("Rogue", None): 1}, {("Rogue", None): 2}),
    "lineage": ("Red",),
    "raised": ({"Poisoner": Ability.DEXTERITY}, {"Poisoner": Ability.INTELLIGENCE}),
    "level": (6,),
    "abilities": ({Ability.STRENGTH: 18}, {Ability.DEXTERITY: 18}),
    "weapon": (
        replace(LONGSWORD, damage_type=DamageType.PIERCING),
        replace(LONGSWORD, properties=frozenset()),
    ),
    "armour": (BREASTPLATE,),
    "entries": ((), (Entry("a"),), (Entry("a", with_=(("trip", "1"),)),)),
    "beside": ((Beta,),),
    "target_ac": (16,),
    "distance_ft": (10,),
    "foe_type": (DamageType.COLD,),
    "rounds": (11,),
    "attacks": (200_001,),
    "lacks": ({"dealt": "why"}, {"dealt": "why not"}, {"taken": "why"}),
}


def test_every_value_of_a_trial_is_in_the_table() -> None:
    assert CHANGED.keys() == {field.name for field in fields(Trial)}


@pytest.mark.parametrize("name", CHANGED)
def test_a_value_of_the_trials_own_changes_its_digest(tree: Path, name: str) -> None:
    values: list[dict[str, Any]] = [{}, *({name: each} for each in CHANGED[name])]
    # Alpha's module is in each of them, so that the value alone tells them apart.
    base: dict[str, Any] = {"feature": Alpha, "beside": (Alpha,)}
    found = {digest(tree, Trial(**(base | value))) for value in values}
    assert len(found) == len(values)


def test_a_value_no_digest_can_tell_from_another_is_refused(tree: Path) -> None:
    tables: Any = {("Rogue", None): lambda: 1}
    with pytest.raises(TypeError, match="lambda"):
        digest(tree, Trial(Alpha, tables=tables))


def made(bonus: int) -> type[Feature]:
    """A feature whose module and name say nothing of `bonus`."""

    class Made(Feature):
        __slots__ = ()

        ID = f"test.records_made_{bonus}"
        SOURCE_REF = ("test", "A sentence here.")
        BONUS = bonus

    return Made


def test_a_feature_made_by_a_call_is_refused(tree: Path) -> None:
    kind = made(1)
    for trial in (Trial(kind), Trial(Alpha, beside=(kind,))):
        with pytest.raises(TypeError, match="made by a call"):
            digest(tree, trial)


_PRINTED: Final = """
import sys
from pathlib import Path
from records import Sources
from trial import Trial
from dndsim.features.base import Feature
tables = {"set": frozenset("abcdefgh"), "types": frozenset({int, str, Trial, Path})}
print(list(tables["set"]), file=sys.stderr)
print(Sources((Path(sys.argv[1]),)).digest(Trial(Feature, tables=tables)))
"""


def test_a_digest_is_the_same_in_every_process(tree: Path) -> None:
    here = Path(__file__).parent
    path = os.pathsep.join((str(here), str(here.parent)))
    runs = [
        subprocess.run(
            [sys.executable, "-c", _PRINTED, str(tree)],
            env=os.environ | {"PYTHONPATH": path, "PYTHONHASHSEED": seed},
            capture_output=True,
            text=True,
            check=True,
        )
        for seed in ("1", "2")
    ]
    assert runs[0].stderr != runs[1].stderr, "the seeds order a set alike"
    assert runs[0].stdout == runs[1].stdout


def test_the_tree_is_every_module_and_record_as_written(tree: Path) -> None:
    def now() -> str:
        return Sources((tree,)).tree

    seen = [now()]
    assert now() == seen[0]
    for name, text in (
        ("dndsim/features/unused.py", "# A remark.\n"),
        ("recorded_x.json", "{}\n"),
        ("recorded_x.json", "\n"),
    ):
        add(tree, name, text)
        seen.append(now())
    assert len(set(seen)) == len(seen)


# --- the files --------------------------------------------------------------------


@pytest.mark.parametrize("unmeasured", [(), ("turns: too few", "the die — it costs")])
def test_what_is_written_is_read(
    tree: Path, tmp_path: Path, unmeasured: tuple[str, ...]
) -> None:
    listed = Listed(Trial(Alpha), tmp_path / "recorded_x.json")
    sources = Sources((tree,))
    write(listed, unmeasured, [listed], sources)
    assert read(listed, sources.digest(listed.trial)) == unmeasured
    assert read(listed, "another digest") is None


def test_a_missing_file_holds_no_record(tree: Path, tmp_path: Path) -> None:
    listed = Listed(Trial(Alpha), tmp_path / "recorded_x.json")
    assert read(listed, digest(tree)) is None


def test_two_trials_of_a_feature_are_recorded_apart(tree: Path, tmp_path: Path) -> None:
    path = tmp_path / "recorded_x.json"
    first, second = (Listed(Trial(Alpha, level=n), path) for n in (5, 6))
    sources = Sources((tree,))
    write(first, ("first",), [first, second], sources)
    assert read(second, sources.digest(second.trial)) is None
    write(second, ("second",), [first, second], sources)
    assert read(first, sources.digest(first.trial)) == ("first",)
    assert read(second, sources.digest(second.trial)) == ("second",)


def test_what_is_no_longer_a_trial_on_this_code_is_dropped(
    tree: Path, tmp_path: Path
) -> None:
    alpha, beta = (
        Listed(Trial(kind), tmp_path / "recorded_x.json") for kind in (Alpha, Beta)
    )
    old = Sources((tree,))
    write(alpha, (), [alpha, beta], old)
    write(beta, (), [alpha, beta], old)
    add(tree, ALPHA)
    new = Sources((tree,))
    write(alpha, (), [alpha, beta], new)
    assert read(alpha, old.digest(alpha.trial)) is None
    assert read(alpha, new.digest(alpha.trial)) == ()
    assert read(beta, new.digest(beta.trial)) == ()
    write(alpha, (), [alpha], new)
    assert Beta.ID not in alpha.records.read_text(encoding="utf-8")


def test_a_write_leaves_the_other_files_alone(tree: Path, tmp_path: Path) -> None:
    alpha = Listed(Trial(Alpha), tmp_path / "recorded_x.json")
    beta = Listed(Trial(Beta), tmp_path / "recorded_y.json")
    beta.records.write_text('{"stale": {"0": []}}', encoding="utf-8")
    write(alpha, (), [alpha, beta], Sources((tree,)))
    assert beta.records.read_text(encoding="utf-8") == '{"stale": {"0": []}}'
    assert Beta.ID not in alpha.records.read_text(encoding="utf-8")


def test_a_record_does_not_depend_on_the_order_trials_were_measured_in(
    tree: Path, tmp_path: Path
) -> None:
    written = []
    for order in ((Alpha, Beta), (Beta, Alpha)):
        path = tmp_path / f"recorded_{order[0].__name__}.json"
        trials = [Listed(Trial(kind), path) for kind in order]
        for listed in trials:
            write(listed, (), trials, Sources((tree,)))
        written.append(path.read_bytes())
    assert written[0] == written[1]


# --- the sample -------------------------------------------------------------------


def some(count: int) -> list[Listed]:
    """`count` trials of one feature."""
    return [Listed(Trial(Alpha, level=n), Path("x.json")) for n in range(count)]


@pytest.mark.parametrize("count", [0, 1, SAMPLE_SIZE, 10, 500])
def test_a_sample_is_no_larger_for_more_trials(count: int) -> None:
    trials = some(count)
    drawn = sample(trials, "tree")
    levels = {listed.trial.level for listed in drawn}
    assert len(drawn) == len(levels) == min(count, SAMPLE_SIZE)
    assert all(listed in trials for listed in drawn)


def test_a_tree_has_one_sample() -> None:
    assert sample(some(50), "tree") == sample(some(50), "tree")


def test_every_trial_is_drawn_on_some_tree() -> None:
    trials = some(10)
    drawn = [
        listed.trial.level for n in range(100) for listed in sample(trials, f"tree {n}")
    ]
    assert set(drawn) == set(range(10))


# --- a run ------------------------------------------------------------------------


class Run:
    """`test_trials` over trials on `tree`, with `measure()` replaced: `calls`
    are the trials it was asked for, and `reports` what it finds of a feature."""

    def __init__(
        self, tree: Path, trials: Sequence[Listed], patch: pytest.MonkeyPatch
    ) -> None:
        self.trials = tuple(trials)
        self.calls: list[Trial] = []
        self.reports: dict[type[Feature], Report] = {}
        self.meanwhile: Callable[[], None] = lambda: None
        patch.setattr(test_trials, "TRIALS", self.trials)
        patch.setattr(test_trials, "SOURCES", Sources((tree,)))
        patch.setattr(test_trials, "measure", self._measure)

    def _measure(self, trial: Trial) -> Report:
        self.calls.append(trial)
        self.meanwhile()
        return self.reports.get(trial.feature, Report())

    def of(self, listed: Listed, *, record: bool = False) -> None:
        """The test of `listed`."""
        config = SimpleNamespace(getoption={"--record": record}.__getitem__)
        request = cast(pytest.FixtureRequest, SimpleNamespace(config=config))
        test_trials.test_a_feature_is_worth_what_it_declares(listed, request)


@pytest.fixture
def run(tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Run:
    """Over a trial of Alpha and one of Beta, neither recorded."""
    path = tmp_path / "recorded_x.json"
    return Run(tree, [Listed(Trial(kind), path) for kind in (Alpha, Beta)], monkeypatch)


def test_an_unrecorded_trial_fails_unmeasured_and_names_the_command(run: Run) -> None:
    with pytest.raises(
        AssertionError,
        match="uv run pytest tests/statistical/test_trials.py --record",
    ):
        run.of(run.trials[0])
    assert not run.calls
    assert not run.trials[0].records.exists()


def test_recording_measures_only_what_is_not_recorded(run: Run) -> None:
    alpha, beta = run.trials
    run.of(alpha, record=True)
    assert run.calls == [alpha.trial]
    run.of(alpha, record=True)
    run.of(beta, record=True)
    assert run.calls == [alpha.trial, beta.trial]


def test_a_stale_trial_fails_until_it_is_recorded_again(
    run: Run, tree: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    alpha = run.trials[0]
    run.of(alpha, record=True)
    add(tree, "dndsim/engine/attack.py")
    after = Run(tree, run.trials, monkeypatch)
    with pytest.raises(AssertionError, match="--record"):
        after.of(alpha)
    after.of(alpha, record=True)
    assert after.calls == [alpha.trial]


def test_a_trial_with_faults_is_not_recorded(run: Run) -> None:
    alpha = run.trials[0]
    run.reports[Alpha] = Report(faults=("dealt is off",))
    with pytest.raises(AssertionError, match="dealt is off"):
        run.of(alpha, record=True)
    assert not alpha.records.exists()


def test_what_went_unmeasured_is_said_again_from_the_record(run: Run) -> None:
    alpha = run.trials[0]
    run.reports[Alpha] = Report(unmeasured=("turns: too few",))
    for record in (True, False):
        with pytest.raises(pytest.skip.Exception, match="turns: too few"):
            run.of(alpha, record=record)


@pytest.mark.parametrize(
    "found", [Report(faults=("dealt is off",)), Report(unmeasured=("turns",))]
)
def test_a_wrong_record_in_the_sample_is_found(run: Run, found: Report) -> None:
    alpha = run.trials[0]
    run.of(alpha, record=True)
    run.of(alpha)
    assert run.calls == [alpha.trial] * 2
    run.reports[Alpha] = found
    with pytest.raises(AssertionError, match=r"recorded_x\.json is wrong"):
        run.of(alpha)


def test_a_run_measures_the_sample_and_no_other(
    tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "recorded_x.json"
    trials = [Listed(Trial(Alpha, level=n), path) for n in range(10)]
    recording = Run(tree, trials, monkeypatch)
    for listed in trials:
        recording.of(listed, record=True)
    after = Run(tree, trials, monkeypatch)
    for listed in trials:
        after.of(listed)
    drawn = sample(trials, Sources((tree,)).tree)
    assert len(after.calls) == SAMPLE_SIZE
    assert all(listed.trial in after.calls for listed in drawn)


def test_code_edited_while_a_run_records_is_not_recorded_as_passed(
    run: Run, tree: Path
) -> None:
    # Beta was imported before the edit, and a worker may import it after.
    alpha, beta = run.trials
    run.meanwhile = lambda: add(tree, BETA)
    run.of(alpha, record=True)
    run.meanwhile = lambda: None
    with pytest.raises(AssertionError, match="edited while it was measured"):
        run.of(beta, record=True)
    assert read(beta, digest(tree, beta.trial)) is None
