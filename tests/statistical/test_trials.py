"""Every feature against what it declares, in the trials the `trials_*.py`
files beside this one list. A trial already recorded as passed on this code is
measured again only as one of the run's sample (`docs/decisions.md` § w4j)."""

import importlib
from pathlib import Path
from typing import Final

import pytest
from measure import Report, measure
from records import Listed, Sources, read, sample, write

from dndsim.features.base import Feature, import_features

TRIALS: Final[tuple[Listed, ...]] = tuple(
    Listed(trial, path.with_name(f"{path.stem.replace('trials', 'recorded')}.json"))
    for path in sorted(Path(__file__).parent.glob("trials_*.py"))
    for trial in importlib.import_module(path.stem).TRIALS
)
SOURCES: Final = Sources()
FEATURES: Final[tuple[type[Feature], ...]] = tuple(
    feature
    for feature in import_features().values()
    if feature.__module__.startswith("dndsim.features.")
    and not feature.__module__.endswith(".TEMPLATE")
)


@pytest.mark.parametrize("listed", TRIALS, ids=lambda listed: listed.trial.feature.ID)
def test_a_feature_is_worth_what_it_declares(
    listed: Listed, request: pytest.FixtureRequest
) -> None:
    digest = SOURCES.digest(listed.trial)
    recorded = read(listed, digest)
    recording = request.config.getoption("--record")
    if recorded is None:
        assert recording, (
            "not measured on the code as it is now; `uv run pytest "
            "tests/statistical/test_trials.py --record` measures and records every "
            "such trial, and `-k <ID>` one feature's"
        )
        report = measure(listed.trial)
        assert not report.faults, "\n".join(report.faults)
        # The workers import from disk, and later than this process did.
        assert Sources(SOURCES.folders).digest(listed.trial) == digest, (
            "edited while it was measured: measure it again"
        )
        recorded = report.unmeasured
        write(listed, recorded, TRIALS, SOURCES)
    elif not recording and listed in sample(TRIALS, SOURCES.tree):
        assert measure(listed.trial) == Report(unmeasured=recorded), (
            f"{listed.records.name} is wrong: delete the record and measure it again"
        )
    if recorded:
        pytest.skip("; ".join(recorded))


@pytest.mark.parametrize("feature", FEATURES, ids=lambda feature: feature.ID)
def test_a_feature_declares_its_worth_and_has_a_trial(feature: type[Feature]) -> None:
    declared = feature.EXPECTATION
    assert declared, (
        f"{feature.__qualname__} declares no EXPECTATION: a number for a measure "
        "in `tests/statistical/measure.py`, or as text why none shows it"
    )
    profiled = feature.BUFF_PROFILE is not None or feature.DEBUFF_PROFILE is not None
    if profiled or not isinstance(declared, str):
        assert feature in {listed.trial.feature for listed in TRIALS}, (
            f"{feature.__qualname__} has no trial in tests/statistical/trials_*.py"
        )
