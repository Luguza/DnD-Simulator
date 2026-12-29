"""Every feature against what it declares, in the trials the `trials_*.py`
files beside this one list."""

import importlib
from itertools import chain
from pathlib import Path
from typing import Final

import pytest
from measure import measure
from trial import Trial

from dndsim.features.base import Feature, import_features

TRIALS: Final[tuple[Trial, ...]] = tuple(
    chain.from_iterable(
        importlib.import_module(path.stem).TRIALS
        for path in sorted(Path(__file__).parent.glob("trials_*.py"))
    )
)
FEATURES: Final[tuple[type[Feature], ...]] = tuple(
    feature
    for feature in import_features().values()
    if feature.__module__.startswith("dndsim.features.")
    and not feature.__module__.endswith(".TEMPLATE")
)


@pytest.mark.parametrize("trial", TRIALS, ids=lambda trial: trial.feature.ID)
def test_a_feature_is_worth_what_it_declares(trial: Trial) -> None:
    report = measure(trial)
    assert not report.faults, "\n".join(report.faults)
    if report.unmeasured:
        pytest.skip("; ".join(report.unmeasured))


@pytest.mark.parametrize("feature", FEATURES, ids=lambda feature: feature.ID)
def test_a_feature_declares_its_worth_and_has_a_trial(feature: type[Feature]) -> None:
    declared = feature.EXPECTATION
    assert declared, (
        f"{feature.__qualname__} declares no EXPECTATION: a number for a measure "
        "in `tests/statistical/measure.py`, or as text why none shows it"
    )
    profiled = feature.BUFF_PROFILE is not None or feature.DEBUFF_PROFILE is not None
    if profiled or not isinstance(declared, str):
        assert feature in {trial.feature for trial in TRIALS}, (
            f"{feature.__qualname__} has no trial in tests/statistical/trials_*.py"
        )
