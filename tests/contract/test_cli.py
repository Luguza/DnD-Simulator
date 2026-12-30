"""The CLI, and the API surface it reads beyond `run_sim` (ROADMAP `w2h`;
`docs/decisions.md` § w2h; DESIGN.md § CLI surface, § Verification).

The commands run against M1's catalogue, put in place of the fetched content,
so the suite needs no `data/`."""

import ast
import json
from pathlib import Path
from typing import Final

import pytest
import yaml
from typer.testing import CliRunner

from dndsim import api, cli
from dndsim.api import SimConfig
from dndsim.builds.loader import Catalogue
from dndsim.core.log import LogLevel
from dndsim.creatures.dummy import DummySpec
from dndsim.engine.attack import ATTACK
from dndsim.reporting.render_trace import render_trace
from dndsim.reporting.result import SeedResult
from dndsim.rules.enums import Ability, DamageType, Outcome, SaveOutcome
from dndsim.tools.check_features import CheckReport, Finding
from m1_fixtures import BUILDS, CATALOGUE, fighter

FIGHTER: Final = str(BUILDS / "fighter_gwm_l5.yaml")
CLI: Final = Path(cli.__file__)


@pytest.fixture(autouse=True)
def catalogue(monkeypatch: pytest.MonkeyPatch) -> None:
    def load(data: Path | None = None) -> Catalogue:
        return CATALOGUE

    monkeypatch.setattr(api, "load_catalogue", load)


def invoke(*args: str) -> tuple[int, str, str]:
    result = CliRunner().invoke(cli.app, list(args))
    return result.exit_code, result.stdout, result.stderr


# --- The thin adapter ---------------------------------------------------------


def test_the_cli_imports_nothing_that_simulates() -> None:
    tree = ast.parse(CLI.read_text())
    modules = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    } | {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    ours = {m for m in modules if m == "dndsim" or m.startswith("dndsim.")}
    allowed = {"dndsim", "dndsim.api", "dndsim.core.errors"}
    assert {m for m in ours if not m.startswith("dndsim.reporting.")} <= allowed


# --- validate -----------------------------------------------------------------


def test_validate_passes_the_m1_build() -> None:
    code, out, _ = invoke("validate", FIGHTER)
    assert code == 0
    assert out.endswith(": ok\n")


def test_validate_exits_non_zero_on_an_unknown_name(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text(Path(FIGHTER).read_text().replace("class: Fighter", "class: Fightr"))
    code, _, err = invoke("validate", str(bad))
    assert code == 1
    assert "unknown class 'Fightr'; did you mean 'Fighter'?" in err


def test_validate_exits_non_zero_on_a_misshapen_file(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("name: X\n")
    code, _, err = invoke("validate", str(bad))
    assert code == 1
    assert "not shaped as read" in err


def test_validate_exits_non_zero_on_a_file_that_is_not_yaml(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("abilities: [\n")
    code, _, err = invoke("validate", str(bad))
    assert code == 1
    assert "is not YAML" in err


def test_validate_exits_non_zero_on_a_missing_file(tmp_path: Path) -> None:
    code, _, err = invoke("validate", str(tmp_path / "none.yaml"))
    assert code == 1
    assert "none.yaml" in err


# --- sim ----------------------------------------------------------------------


def test_sim_json_is_run_sims_document() -> None:
    code, out, _ = invoke(
        "sim", FIGHTER, "--dummy", "ac=16,hp=30", "-n", "20", "--format", "json"
    )
    assert code == 0
    expected = api.run_sim(
        SimConfig(
            builds=[fighter()],
            catalogue=CATALOGUE,
            dummy=DummySpec(ac=16, hp=30),
            iterations=20,
        )
    )
    assert json.loads(out) == json.loads(expected.model_dump_json())


def test_sim_text_and_the_output_file(tmp_path: Path) -> None:
    target = tmp_path / "result.txt"
    code, out, _ = invoke("sim", FIGHTER, "-n", "5", "-o", str(target))
    assert (code, out) == (0, "")
    assert "Fighter (GWM) vs Target Dummy" in target.read_text()


def test_the_seed_is_global_or_per_command() -> None:
    first = invoke("--seed", "7", "sim", FIGHTER, "-n", "5", "--format", "json")
    second = invoke("sim", FIGHTER, "-n", "5", "--seed", "7", "--format", "json")
    assert first == second
    assert json.loads(first[1])["provenance"]["seed"] == 7


def test_an_unknown_dummy_knob_is_refused_with_a_suggestion() -> None:
    code, _, err = invoke("sim", FIGHTER, "--dummy", "acc=16")
    assert code == 2
    assert "did you mean 'ac'?" in err


def test_a_dummy_knob_out_of_range_is_refused() -> None:
    code, _, err = invoke("sim", FIGHTER, "--dummy", "hp=0")
    assert code == 2
    assert "hp is at least 1" in err


# --- trace --------------------------------------------------------------------


def test_run_trace_replays_the_seed_a_sim_reports() -> None:
    config = SimConfig(builds=[fighter()], catalogue=CATALOGUE, iterations=3)
    (_, second, _) = api.run_sim(config).per_seed
    traced = api.run_trace(config, second.seed)
    assert traced.result == second
    attacks = [r for r in traced.records if r[0] == ATTACK]
    assert sum(int(str(r[5])) for r in attacks) == second.damage


def test_trace_is_byte_identical_for_one_seed() -> None:
    first = invoke("trace", FIGHTER, "--seed", "42")
    assert first[0] == 0
    assert first == invoke("--seed", "42", "trace", FIGHTER)
    assert first[1].startswith("Fighter (GWM) rolls")
    assert first[1].endswith(" party won\n")


def test_summary_keeps_no_per_roll_line() -> None:
    full = invoke("trace", FIGHTER, "--seed", "42")[1]
    summary = invoke("trace", FIGHTER, "--seed", "42", "--log-level", "summary")[1]
    assert "to hit" in full
    assert "to hit" not in summary
    assert len(summary) < len(full)


def test_render_trace_lines() -> None:
    records = [
        ("round_start", 1),
        ("turn_start", 1, "A"),
        ("attack_roll", "A", "B", 17, 22, True, False),
        ("damage_roll", "A", "B", True, ((DamageType.SLASHING, 14),)),
        ("damage", "A", "B", 14),
        ("attack", "A", "B", "Greatsword", Outcome.CRITICAL_HIT, 14),
        ("save", "B", Ability.DEXTERITY, 15, 9, SaveOutcome.FAILURE),
        ("dropped", "A", "B", False),
        ("handler_roll", "test.feature", "1d6", 4),
        ("resource_restored", "A", "slot:3", 1),
        ("mystery", 3, Outcome.MISS),
    ]
    result = SeedResult(
        seed=1,
        rounds=1,
        winner=None,
        damage=14,
        dpr=14.0,
        actions_per_round=(1,),
        attacks_per_round=(1,),
    )
    assert render_trace(records, result).splitlines() == [
        "Round 1",
        "  A's turn",
        "    A rolls 17 (22) to hit B with advantage",
        "    A rolls damage against B: 14 slashing (critical)",
        "    B takes 14 damage from A",
        "    A attacks B with Greatsword: critical hit, 14 damage",
        "    B makes a dexterity save against DC 15: 9, failure",
        "    B drops to 0 hit points (A)",
        "    test.feature rolls 1d6: 4",
        "    A regains 1 slot:3",
        "mystery: 3, miss",
        "1 rounds, 14 damage, no side won",
    ]


def test_trace_keeps_the_log_level_it_is_asked_for() -> None:
    config = SimConfig(builds=[fighter()], catalogue=CATALOGUE)
    full = api.run_trace(config, 1, LogLevel.FULL).records
    summary = api.run_trace(config, 1, LogLevel.SUMMARY).records
    assert len(summary) < len(full)


# --- inspect ------------------------------------------------------------------


def test_inspect_reports_the_resolved_character() -> None:
    report = api.inspect_build(fighter(), CATALOGUE)
    assert report["class"] == "Fighter"
    assert report["subclass"] == "Champion"
    assert report["abilities"]["strength"] == {"score": 18, "modifier": 4}
    assert report["armour_class"] == 16
    assert report["held"] == ["Greatsword"]
    assert report["apl"]["entries"] == [
        {"action": "attack", "target": "lowest_hp of enemies.in_reach"}
    ]


def test_inspect_prints_the_report() -> None:
    code, out, _ = invoke("inspect", FIGHTER)
    assert code == 0
    assert "class: Fighter\n" in out
    assert "armour_class: 16\n" in out


def test_inspect_reports_an_entry_that_can_never_fire(tmp_path: Path) -> None:
    written = yaml.safe_load(Path(FIGHTER).read_text())
    written["apl"] = [
        {"action": "attack", "target": "lowest_hp of enemies.in_reach"},
        {"action": "dodge", "if": "self.hp_pct > 1"},
        {"action": "dash", "if": "enemies"},
    ]
    build = tmp_path / "build.yaml"
    build.write_text(yaml.safe_dump(written))
    code, out, _ = invoke("inspect", str(build))
    assert code == 0
    (dead,) = yaml.safe_load(out)["apl"]["unreachable"]
    assert dead["entry"] == 2
    assert dead["reason"]


def test_inspect_reports_nothing_unreachable_in_the_m1_build() -> None:
    assert api.inspect_build(fighter(), CATALOGUE)["apl"]["unreachable"] == []


# --- check --------------------------------------------------------------------


@pytest.mark.parametrize(
    "findings", [(), (Finding("src/a.py", 3, "is wrong"),)], ids=["clean", "found"]
)
def test_check_exits_non_zero_on_a_finding(
    monkeypatch: pytest.MonkeyPatch, findings: tuple[Finding, ...]
) -> None:
    def checked(*args: object, **kwargs: object) -> CheckReport:
        return CheckReport(findings, ("a.b NEEDS_HOOK: on_x: y",))

    monkeypatch.setattr(api, "run_check", checked)
    code, out, err = invoke("check")
    assert code == len(findings)
    assert "a.b NEEDS_HOOK: on_x: y\n" in out
    assert ("src/a.py:3: is wrong" in err) is bool(findings)


def test_check_hands_on_the_packet_and_the_base(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[object] = []

    def checked(*args: object, **kwargs: object) -> CheckReport:
        asked.extend([*args, *kwargs.values()])
        return CheckReport((), ())

    monkeypatch.setattr(api, "run_check", checked)
    code, _, _ = invoke("check", "--packet", "packet.md", "--base", "main")
    assert code == 0
    assert asked == [Path("packet.md"), "main"]


def test_check_refuses_a_packet_without_a_base(tmp_path: Path) -> None:
    packet = tmp_path / "packet.md"
    packet.write_text("Files you may write: src/a.py\n")
    for arguments in (("--packet", str(packet)), ("--base", "main")):
        code, _, err = invoke("check", *arguments)
        assert code == 1
        assert "base" in err


# --- bench and content fetch --------------------------------------------------


def test_run_bench_measures_against_the_budget() -> None:
    bench = api.run_bench(CATALOGUE, encounters=2, repeats=1)
    assert bench.resolutions > 0
    assert bench.budget == 22_000
    assert bench.passed is (bench.rate >= bench.budget)
    assert bench.runner is None


def test_run_bench_measures_the_runner_on_a_build() -> None:
    bench = api.run_bench(
        CATALOGUE, encounters=2, repeats=1, build=api.read_build(Path(FIGHTER))
    )
    assert bench.runner is not None
    assert bench.runner.resolutions > 0
    assert bench.runner.rate > 0
    assert bench.runner.encounters > 0


@pytest.mark.parametrize(("rate", "code"), [(30_000.0, 0), (10_000.0, 1)])
def test_bench_exits_non_zero_on_a_missed_budget(
    monkeypatch: pytest.MonkeyPatch, rate: float, code: int
) -> None:
    def measured(*args: object, **kwargs: object) -> api.Bench:
        return api.Bench(rate, 100, 22_000)

    monkeypatch.setattr(api, "run_bench", measured)
    exit_code, out, _ = invoke("bench", "--no-runner")
    assert exit_code == code
    assert out.endswith("PASS\n" if code == 0 else "MISS\n")


def test_bench_reports_the_runner_beside_the_spike(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[object] = []

    def measured(*args: object, **kwargs: object) -> api.Bench:
        asked.append(args[-1])
        return api.Bench(30_000.0, 100, 22_000, api.RunnerBench(6_000.0, 700.0, 50))

    monkeypatch.setattr(api, "run_bench", measured)
    exit_code, out, _ = invoke("bench", "--build", FIGHTER)
    assert exit_code == 0
    assert out.startswith(
        "runner: 6,000 attack resolutions/sec/core, 700 encounters/sec/core\n"
    )
    assert asked == [api.read_build(Path(FIGHTER))]


def test_content_fetch_refuses_what_is_not_a_commit() -> None:
    code, _, err = invoke("content", "fetch", "main")
    assert code == 1
    assert "not a 40-hex commit SHA" in err
