"""`tools/gen_docs.py`: the generated docs are current, and `--check` says when
they are not (ROADMAP w3c)."""

from pathlib import Path

import pytest

from dndsim.apl.apl import BEST_SCORED, COMMAND_IDS
from dndsim.hooks.registry import all_hooks
from dndsim.tools.gen_docs import DOCS, main, render_apl, render_hooks, stale

REPO: Path = Path(__file__).resolve().parents[2]


def test_the_committed_docs_are_what_the_generator_writes() -> None:
    """The CI gate: a registry edit without a regenerated doc fails here."""
    assert stale(REPO) == [], (
        "run `uv run python -m dndsim.tools.gen_docs` and commit the result"
    )


def test_check_fails_on_a_stale_doc_and_passes_once_written(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "hooks.md").write_text("hand-edited\n")
    assert main(["--root", str(tmp_path), "--check"]) == 1
    printed = capsys.readouterr().out
    assert all(path in printed for path in DOCS)
    assert main(["--root", str(tmp_path)]) == 0
    assert main(["--root", str(tmp_path), "--check"]) == 0
    assert stale(tmp_path) == []


def test_every_hook_has_a_row() -> None:
    text = render_hooks()
    for spec in all_hooks():
        assert f"| `{spec.name}` | {spec.scope.name} |" in text


def test_every_action_id_has_a_row() -> None:
    text = render_apl()
    for action_id in COMMAND_IDS | {BEST_SCORED}:
        assert f"| `{action_id}` |" in text


def test_rendering_is_deterministic() -> None:
    assert render_hooks() == render_hooks()
    assert render_apl() == render_apl()
