"""The generated docs: the committed copies are the generator's, and the
generator covers every hook, context and APL id (ROADMAP w3c)."""

from pathlib import Path

import pytest

from dndsim.apl.apl import BEST_SCORED, COMMAND_IDS
from dndsim.apl.expr import MOVE_FORMS
from dndsim.hooks.registry import all_hooks
from dndsim.tools.gen_docs import DOCS, main, render_apl, render_hooks, stale

ROOT = Path(__file__).resolve().parents[2]


def test_committed_docs_are_not_stale() -> None:
    assert stale(ROOT) == [], (
        "run `uv run python -m dndsim.tools.gen_docs` and commit the result"
    )


def test_check_finds_a_hand_edit_and_a_missing_file(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    assert main(["--root", str(tmp_path)]) == 0
    assert main(["--root", str(tmp_path), "--check"]) == 0

    hooks = tmp_path / "docs" / "hooks.md"
    edited = hooks.read_text(encoding="utf-8") + "hand edit\n"
    hooks.write_text(edited, encoding="utf-8")
    (tmp_path / "docs" / "apl.md").unlink()
    assert stale(tmp_path) == ["docs/hooks.md", "docs/apl.md"]
    assert main(["--root", str(tmp_path), "--check"]) == 1


def test_rendering_is_deterministic() -> None:
    for render in DOCS.values():
        assert render() == render()


def test_every_hook_and_its_context_is_documented() -> None:
    text = render_hooks()
    for spec in all_hooks():
        assert f"| `{spec.name}` | `{spec.scope.name}` |" in text
        assert f"### `{spec.context}`" in text


def test_a_union_inside_a_table_cell_is_escaped() -> None:
    assert "| `attacker` | `Combatant \\| None` |" in render_hooks()


@pytest.mark.parametrize("action", sorted(COMMAND_IDS))
def test_every_command_id_is_documented(action: str) -> None:
    assert f"| `{action}` |" in render_apl()


def test_the_reserved_id_and_every_move_form_are_documented() -> None:
    text = render_apl()
    assert f"- `{BEST_SCORED}` — Reserved" in text
    for form in MOVE_FORMS:
        assert f"- `{form}`" in text


def test_a_context_keeps_every_paragraph_of_its_docstring() -> None:
    assert "the engine doubles the dice of every part on a critical hit" in (
        render_hooks()
    )
