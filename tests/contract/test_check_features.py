"""The feature linter, the packet allowlist and the no-op detector behind
`dndsim check` (ROADMAP `w3b`; DESIGN.md § Failing loudly — layered).

The throwaway classes at the top stand in for authored content: the linter is
handed them, and never finds them itself.
"""

import subprocess
from pathlib import Path
from typing import Any, ClassVar, Final

import pytest

from dndsim.conditions.registry import CONDITIONS
from dndsim.creatures.effects import Effect
from dndsim.features.base import Feature
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import DamageRollContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, SaveRepeat
from dndsim.tools.check_features import (
    MAX_CODE_LINES,
    PacketError,
    authored_sources,
    check,
    code_lines,
    declared_gaps,
    lint_declarations,
    lint_source,
    lint_tree,
    missing_goldens,
    outside_allowlist,
    packet_allowlist,
)
from dndsim.tools.noop_report import GoldenSuiteError, silent_handlers

ROOT: Final = Path(__file__).resolve().parents[2]
CONTENT: Final = "src/dndsim/features/classes/rogue/x.py"
MACHINERY: Final = (
    "src/dndsim/features/base.py",
    "src/dndsim/features/params.py",
    "src/dndsim/features/perturbation.py",
    "src/dndsim/engine/x.py",
    "tests/contract/test_x.py",
)


def lines(source: str, path: str = CONTENT) -> list[int | None]:
    """The line of each finding in `source`, in order."""
    return [finding.line for finding in lint_source(path, source)]


# --- phases -------------------------------------------------------------------


@pytest.mark.parametrize("phase", ["LATE", "FINAL"])
@pytest.mark.parametrize(
    ("comment", "found"),
    [("", 1), ("    # PHASE:\n", 1), ("    # late\n", 1), ("    # PHASE: why\n", 0)],
    ids=["none", "no-reason", "another-comment", "justified"],
)
@pytest.mark.parametrize("path", [CONTENT, "src/dndsim/conditions/x.py"])
def test_a_late_phase_needs_a_reason(
    path: str, comment: str, found: int, phase: str
) -> None:
    source = (
        "class X:\n"
        f"{comment}"
        f'    @hook("on_hit", phase=Phase.{phase})\n'
        "    def rider(self, ctx):\n"
        "        return R.APPLIED\n"
    )
    assert len(lint_source(path, source)) == found


@pytest.mark.parametrize("phase", ["EARLY", "NORMAL"])
def test_an_ordinary_phase_needs_none(phase: str) -> None:
    source = f'@hook("on_hit", phase=Phase.{phase})\ndef f(self, ctx):\n    pass\n'
    assert lines(source) == []


def test_a_reason_belongs_to_the_handler_it_is_beside() -> None:
    source = (
        "class X:\n"
        "    # PHASE: halves what the others added\n"
        '    @hook("on_hit", phase=Phase.LATE)\n'
        "    def one(self, ctx):\n"
        "        return R.APPLIED\n"
        "\n"
        '    @hook("on_hit", phase=Phase.LATE)\n'
        "    def two(self, ctx):\n"
        '        """Says # PHASE: why in a string."""\n'
        "        return R.APPLIED\n"
    )
    (finding,) = lint_source(CONTENT, source)
    assert finding.line == 7
    assert "two" in finding.message


@pytest.mark.parametrize(
    "decorator",
    [
        '@hook("on_hit", phase=Phase.LATE)  # PHASE: why\n',
        '@hook(\n    "on_hit",\n    # PHASE: why\n    phase=Phase.LATE,\n)\n',
        '# PHASE: why, over\n# two lines\n@hook("on_hit", phase=Phase.LATE)\n',
    ],
    ids=["same-line", "inside", "above-in-two-lines"],
)
def test_where_a_reason_may_stand(decorator: str) -> None:
    assert lines(f"{decorator}def f(self, ctx):\n    pass\n") == []


def test_a_phase_under_another_name_is_no_way_round() -> None:
    source = (
        "last = Phase.FINAL\n\n\n"
        '@hook("on_hit", phase=last)\ndef f(self, ctx):\n    pass\n'
    )
    assert lines(source) == [4]


# --- private access -----------------------------------------------------------


@pytest.mark.parametrize(
    "expression",
    [
        "ctx._veto",
        "self.creature._dead",
        "other._x",
        "ctx.damage._parts[0]",
        "type(ctx)._locked",
    ],
)
def test_private_access_is_found(expression: str) -> None:
    source = f"class X:\n    def f(self, ctx, other):\n        return {expression}\n"
    assert lines(source) == [3]


def test_a_private_write_and_a_private_import_are_found() -> None:
    assert lines("def f(ctx):\n    ctx._veto = True\n") == [2]
    assert lines("from dndsim.hooks.contexts import _Locked\n") == [1]


@pytest.mark.parametrize("expression", ["self._x", "cls._x", "super()._x", "ctx.x"])
def test_ones_own_private_names_are_not(expression: str) -> None:
    source = f"class X:\n    def f(self, ctx, cls):\n        return {expression}\n"
    assert lines(source) == []


# --- import random ------------------------------------------------------------


@pytest.mark.parametrize(
    "statement",
    [
        "import random",
        "import random as r",
        "import os, random",
        "from random import Random",
        "def f():\n    import random",
    ],
)
@pytest.mark.parametrize(
    "path", [CONTENT, "src/dndsim/engine/x.py", "tests/golden/test_x.py"]
)
def test_random_is_core_rngs_alone(path: str, statement: str) -> None:
    assert len(lint_source(path, statement + "\n")) == 1
    assert lint_source("src/dndsim/core/rng.py", statement + "\n") == []


@pytest.mark.parametrize(
    "statement",
    ["import randomness", "from dndsim.core.rng import Rng", "x = 'import random'"],
)
def test_what_only_looks_like_random_is_not_found(statement: str) -> None:
    assert lines(statement + "\n") == []


# --- defensive code and type switches -----------------------------------------


@pytest.mark.parametrize(
    "body",
    [
        "try:\n        f()\n    except KeyError:\n        pass",
        "try:\n        f()\n    finally:\n        g()",
        "try:\n        f()\n    except* KeyError:\n        pass",
        "return hasattr(ctx, 'weapon')",
        "return getattr(ctx, 'weapon', None)",
    ],
    ids=["except", "finally", "except-star", "hasattr", "getattr"],
)
def test_defensive_code_is_found_in_content_alone(body: str) -> None:
    source = f"def f(ctx):\n    {body}\n"
    assert lines(source) == [2]
    assert lines(source, "src/dndsim/spells/x.py") == [2]
    for path in MACHINERY:
        assert lint_source(path, source) == []


ISINSTANCE_CHAIN: Final = (
    "def f(x):\n"
    "    if isinstance(x, A):\n"
    "        return 1\n"
    "    elif isinstance(x, B):\n"
    "        return 2\n"
    "    return 3\n"
)


def test_a_chain_of_isinstance_is_found() -> None:
    assert len(lines(ISINSTANCE_CHAIN)) == 1
    either = "def f(x):\n    return isinstance(x, A) or isinstance(x, B)\n"
    assert len(lines(either)) == 1


def test_one_narrowing_isinstance_of_a_value_is_not() -> None:
    source = (
        "def f(x, y):\n"
        "    if not isinstance(x, A):\n"
        "        return 0\n"
        "    return x.n if isinstance(y, B) else 1\n"
        "def g(x):\n"
        "    return isinstance(x, B)\n"
    )
    assert lines(source) == []


@pytest.mark.parametrize(
    "cases",
    [
        "case A():\n            pass\n        case B():",
        "case A() as a:\n            pass\n        case B() as b:",
        "case A() | B():",
    ],
    ids=["bare", "named", "either"],
)
def test_a_match_on_two_types_is_found(cases: str) -> None:
    source = f"def f(x):\n    match x:\n        {cases}\n            pass\n"
    assert len(lines(source)) == 1


# --- code lines ---------------------------------------------------------------

COUNTED: Final = '''"""A docstring — over
two lines."""

import os
from a import (
    b,
    c,
)

# A comment.
LIMIT = 3  # code, with a comment


class Sneaky(Feature):
    """A docstring."""

    ID = "test.sneaky"
    SOURCE_REF = (
        "XPHB 129",
        "Once per turn, you can deal an extra 1d6 damage — “sneaky” — to one "
        "creature you’ve hit. “It’s é”.",
    )

    def f(self, ctx):
        """Another."""
        from a import d

        return d(
            ctx,
        )
'''


def test_code_lines_counts_code_alone() -> None:
    # LIMIT; class; ID; SOURCE_REF = (, the citation, ); def; and the three
    # lines of the return: 10.
    assert code_lines(COUNTED) == 10


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("", 0),
        ("# only\n\n", 0),
        ("x = 1\n", 1),
        ('x = """a\nb\nc"""\n', 3),
        ('SOURCE_REF = ("XPHB 1", "You — “may”.")\n', 1),
        ('X = (\n    "XPHB 1",\n    "Text — “quoted”.",\n)\n', 4),
        (
            "SOURCE_REF: ClassVar[tuple[str, str]] = (\n"
            '    "XPHB 1",\n    "One “é” "\n    "two.",\n)\n',
            3,
        ),
        # The quote's last line, non-ASCII, ends where the code after it starts.
        ('SOURCE_REF = ("XPHB 1", "“é”\\\n’’’’’’’’"); x = 1\n', 2),
    ],
    ids=["empty", "comment", "one", "string", "inline", "not-a-ref", "typed", "after"],
)
def test_code_lines_exactly(source: str, expected: int) -> None:
    assert code_lines(source) == expected


def test_an_expectation_and_its_functions_are_no_code_lines() -> None:
    source = """class Sneaky(Feature):
    ID = "test.sneaky"
    EXPECTATION = {
        "dealt": lambda at: 3.5 * _hit(at),
    }


def _hit(at):
    return 1 - _miss(at)


def _miss(at):
    return at.target_ac / 20


def _other(at):
    return _hit(at)
"""
    # class; ID; `_other` and its return, which the expectation does not call: 4.
    assert code_lines(source) == 4


def test_the_line_cap_is_sixty_and_for_content_alone() -> None:
    assert MAX_CODE_LINES == 60
    sixty = "# comment\nimport os\n" + "x = 1\n" * 60
    assert lines(sixty) == []
    (finding,) = lint_source(CONTENT, sixty + "y = 2\n")
    assert "61" in finding.message
    for path in MACHINERY:
        assert lint_source(path, sixty + "y = 2\n") == []


# --- expectations -------------------------------------------------------------


@pytest.mark.parametrize(
    "source",
    [
        "from dndsim.core.dice import Dice\nexpectation = Dice(3, 6).mean\n",
        "import dndsim.core.dice\nexpectation = dndsim.core.dice.Dice(3, 6).mean\n",
        "import dndsim.engine.damage as damage\nexpectation = damage.mean(3)\n",
        "from dndsim import engine\ndef expectation(ac):\n    return engine.f(ac)\n",
        "def expectation(ac):\n    from dndsim.engine import f\n    return f(ac)\n",
        "def expectation(ac):\n    import dndsim.engine\n    return 1.0\n",
        (
            "from dndsim.engine import f\n"
            "def helper(ac):\n    return f(ac)\n"
            "def expectation(ac):\n    return helper(ac)\n"
        ),
        (
            "from dndsim.engine import f\n"
            "def inner(ac):\n    return f(ac)\n"
            "def outer(ac):\n    return inner(ac)\n"
            "class X:\n"
            "    @staticmethod\n"
            "    def expectation(ac):\n        return outer(ac)\n"
        ),
        "from dndsim.engine import f\nMEAN = f(3)\nclass X:\n    expectation = MEAN\n",
        (
            "from dndsim.engine import f\n"
            "class X:\n"
            "    def helper(self):\n        return f(3)\n"
            "    def expectation(self):\n        return self.helper()\n"
        ),
        (
            "class X(Feature):\n"
            "    def expectation(self):\n        return self.table_int('Rages')\n"
        ),
        "from dndsim.engine import f\nA, B = f(3), 2\nexpectation = A\n",
        "X = import_module('dndsim.engine')\nexpectation = X.f(3)\n",
    ],
    ids=[
        "value",
        "dotted",
        "alias",
        "function",
        "local-import",
        "local-import-unused",
        "helper",
        "helpers-helper",
        "constant",
        "method",
        "inherited",
        "unpacked",
        "by-name",
    ],
)
def test_an_expectation_that_reaches_the_engine_is_found(source: str) -> None:
    assert len(lines(source)) == 1


@pytest.mark.parametrize(
    "source",
    [
        "expectation = 10.5\n",
        "import math\ndef expectation(ac, bonus):\n    return math.floor(ac - bonus)\n",
        "HIT = 0.65\ndef expectation(level):\n    return HIT * 3.5 * level\n",
        (
            "from dndsim.engine import f\n"
            "class X:\n"
            "    def rider(self, ctx):\n        return f(ctx)\n"
            "    @staticmethod\n"
            "    def expectation(ac):\n        return (21 + 5 - ac) / 20 * 10.5\n"
        ),
        # An input that shares its name with a handler is still an input.
        (
            "from dndsim.engine import f\n"
            "class X:\n"
            "    def rage_damage(self, ctx):\n        return f(ctx)\n"
            "    @staticmethod\n"
            "    def expectation(rage_damage):\n        return 7 + rage_damage\n"
        ),
    ],
    ids=["literal", "closed-form", "constant", "beside-the-feature", "input"],
)
def test_an_expectation_of_literals_and_inputs_passes(source: str) -> None:
    assert lines(source) == []


# --- declarations -------------------------------------------------------------

SAVE: Final = Save(Ability.CONSTITUTION, 13)
AT_END: Final = (
    "The target must succeed on a Constitution saving throw or have the Poisoned "
    "condition. The target repeats the save at the end of each of its turns, "
    "ending the effect on itself on a success."
)
FRIGHTENED: Final = (
    "The target must make a Wisdom saving throw or have the Frightened "
    "condition. At the end of each of the Frightened creature's turns, the "
    "creature repeats the save, ending the effect on itself on a success."
)
AT_START: Final = AT_END.replace("at the end of", "at the start of")
ONCE: Final = (
    "The target must succeed on a Constitution saving throw or have the Stunned "
    "condition until the start of your next turn."
)

_made = 0


def feature(
    quote: str, profile: Perturbation | None = None, citation: str = "XPHB 1"
) -> type[Feature]:
    """A throwaway feature with an id of its own."""
    global _made
    _made += 1
    body: dict[str, Any] = {
        "__slots__": (),
        "__module__": __name__,
        "ID": f"test.check.made{_made}",
        "SOURCE_REF": (citation, quote),
        "DEBUFF_PROFILE": profile,
    }
    return type("Made", (Feature,), body)


def faults(quote: str, **profile: Any) -> int:
    debuff = Perturbation(advantage_against=True, targets="target", **profile)
    return len(lint_declarations([feature(quote, debuff)]))


@pytest.mark.parametrize(
    ("citation", "quote", "found"),
    [
        ("XPHB 51", "You have Resistance to Slashing damage.", 0),
        ("XPHB 51", "Once per turn, you can deal an extra 1d6 damage (“sneaky”).", 0),
        ("XPHB 51", "Rage", 1),
        ("XPHB 51", "Rage Damage", 1),
        ("XPHB 51", "Rage.", 1),
        ("XPHB 51", "See the book", 1),
        ("XPHB 51", "...", 1),
        ("Rage", "You have Resistance to Slashing damage.", 1),
        ("XPHB <page>", "You have Resistance to Slashing damage.", 1),
    ],
)
def test_a_citation_quotes_a_rules_sentence(
    citation: str, quote: str, found: int
) -> None:
    assert len(lint_declarations([feature(quote, citation=citation)])) == found


def test_an_effect_that_handles_something_cites_its_rule_too() -> None:
    class Uncited(Effect):
        ID = "test.check.uncited"

        @hook("on_damage_roll")
        def more(self, ctx: DamageRollContext) -> R:
            return R.SKIPPED

    (finding,) = lint_declarations([Uncited])
    assert "Uncited" in finding.message


@pytest.mark.parametrize(
    "quote",
    [
        ONCE,
        "The target must succeed on a Constitution saving throw, or it can't act.",
        "The target makes a Wisdom saving throw. On a failed save, it is Prone.",
        "Each enemy must succeed on a DC 15 Wisdom saving throw or be Frightened.",
        "The target must succeed on a Strength or Dexterity saving throw or fall.",
        "The creature must make\na Constitution  saving throw (DC 8 plus your "
        "Strength modifier).",
    ],
)
def test_a_save_the_target_makes_needs_save(quote: str) -> None:
    assert faults(quote) == 1
    assert faults(quote, save=SAVE) == 0


@pytest.mark.parametrize(
    "quote",
    [
        "Attack rolls against the target have Advantage until your next turn.",
        "You have Advantage on Strength saving throws while this lasts.",
        "You have Advantage on Strength checks and Strength saving throws.",
        "The target has Disadvantage on Constitution saving throws it makes.",
        "When you make a Dexterity saving throw, attacks against one enemy "
        "you can see have Advantage.",
    ],
    ids=["none", "advantage", "rage", "disadvantage", "the-owners-own"],
)
def test_a_save_the_target_does_not_make_needs_none(quote: str) -> None:
    assert faults(quote) == 0


@pytest.mark.parametrize(
    ("quote", "agrees"),
    [
        (AT_END, SaveRepeat.TURN_END),
        (FRIGHTENED, SaveRepeat.TURN_END),
        (AT_START, SaveRepeat.TURN_START),
        (ONCE, None),
    ],
    ids=["end", "end-first", "start", "never"],
)
def test_repeat_is_the_end_of_the_turn_the_text_names(
    quote: str, agrees: SaveRepeat | None
) -> None:
    for repeat in (SaveRepeat.TURN_END, SaveRepeat.TURN_START, None):
        assert faults(quote, save=SAVE, repeat=repeat) == (repeat is not agrees)


def test_a_duration_in_another_sentence_names_no_repeat() -> None:
    quote = f"{AT_END} The poison ends at the start of your next turn."
    assert faults(quote, save=SAVE, repeat=SaveRepeat.TURN_END) == 0
    assert faults(quote, save=SAVE, repeat=SaveRepeat.TURN_START) == 1


def test_the_text_may_be_on_the_effect_beside_the_feature() -> None:
    class Venom(Effect):
        ID = "test.check.venom"
        SOURCE_REF: ClassVar[tuple[str, str]] = ("XPHB 1", AT_END)

    without = Perturbation(advantage_against=True, targets="target")
    owner = feature("You poison your blade as a Bonus Action.", without)
    assert lint_declarations([owner]) == []
    # No save=, and no repeat=.
    assert len(lint_declarations([owner, Venom])) == 2


# --- goldens and declared gaps ------------------------------------------------


class Whole(Feature):
    __slots__ = ()

    ID = "test.check.whole"
    SOURCE_REF = ("XPHB 1", "You deal one more damage.")

    @hook("on_damage_roll")
    def more(self, ctx: DamageRollContext) -> R:
        return R.SKIPPED


class Partial(Whole):
    __slots__ = ()

    ID = "test.check.partial"
    NEEDS_HOOK = ("on_x: the rest of it",)
    APPROXIMATED: ClassVar[tuple[str, ...]] = ("rounds down",)


class Heir(Partial):
    __slots__ = ()

    ID = "test.check.heir"
    APPROXIMATED = ("rounds down", "forgets the ally")


class Blocked(Feature):
    __slots__ = ()

    ID = "test.check.blocked"
    SOURCE_REF = ("XPHB 1", "You know every language.")
    NEEDS_HOOK = ("on_y: all of it",)


class Empty(Feature):
    __slots__ = ()

    ID = "test.check.empty"
    SOURCE_REF = ("XPHB 1", "You know every language.")


def test_a_feature_no_golden_imports_is_missing_one(tmp_path: Path) -> None:
    golden = tmp_path / "tests" / "golden"
    golden.mkdir(parents=True)
    sources: list[type[HookSource]] = [Whole, Partial, Blocked, Empty, Raging]

    def missing() -> list[str]:
        found = missing_goldens(tmp_path, sources)
        return [finding.message.split()[0] for finding in found]

    # `Blocked` does nothing and says why; `Raging` is no feature.
    assert missing() == ["Whole", "Partial", "Empty"]
    (golden / "test_x.py").write_text(f"from {__name__} import Whole as W, Empty\n")
    assert missing() == ["Partial"]
    (golden / "test_x.py").write_text("from another.module import Whole\n")
    assert missing() == ["Whole", "Partial", "Empty"]


def test_declared_gaps_name_who_declares_each() -> None:
    conditions = declared_gaps([])
    # A condition that inherits an entry does not list it again.
    declared = {
        entry
        for condition in CONDITIONS.values()
        for marker in ("NEEDS_HOOK", "APPROXIMATED")
        for entry in getattr(condition, marker, ())
    }
    assert {gap.split(": ", 1)[1] for gap in conditions} == declared
    assert len(conditions) == len(declared)
    assert declared_gaps([Whole, Partial, Heir]) == (
        "test.check.partial NEEDS_HOOK: on_x: the rest of it",
        "test.check.partial APPROXIMATED: rounds down",
        "test.check.heir APPROXIMATED: forgets the ally",
        *conditions,
    )


def test_authored_sources_are_the_content_and_nothing_else() -> None:
    sources = authored_sources()
    assert {Rage, Raging} <= set(sources)
    assert not {Whole, Feature, Effect} & set(sources)
    assert all("dndsim.features." in source.__module__ for source in sources)


# --- a packet's allowlist -----------------------------------------------------

REJECTS: Final = " — `dndsim check` rejects anything else"


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        (f" src/a.py{REJECTS}", ("src/a.py",)),
        (f" `src/a.py`, `src/b/`{REJECTS}", ("src/a.py", "src/b/")),
        (f" src/a.py,\nsrc/b.py{REJECTS}", ("src/a.py", "src/b.py")),
        (f"\n- `src/a.py`\n- tests/test_*.py\n{REJECTS}", None),
        (f"\n- `src/a.py`\n- src/b/{REJECTS}", ("src/a.py", "src/b/")),
        ("\n* `src/a.py`\n* src/b/", ("src/a.py", "src/b/")),
        (" src/a.py", ("src/a.py",)),
    ],
    ids=["one", "commas", "wrapped", "dash-line", "bullets", "stars", "bare"],
)
def test_the_allowlist_is_read_off_the_packets_line(
    written: str, expected: tuple[str, ...] | None
) -> None:
    packet = (
        "## Task w4a: X\n### Scope\nSource data: data/class/class-rogue.json\n"
        f"Files you may write:{written}\n\n### Out of scope\nAnything in engine/\n"
    )
    wanted = ("src/a.py", "tests/test_*.py") if expected is None else expected
    assert packet_allowlist(packet) == wanted


@pytest.mark.parametrize(
    "packet",
    [
        "",
        "### Scope\nImplement exactly: x\n",
        "Files you may write:\n\n### Out of scope\n",
        f"Files you may write:{REJECTS}\n",
        "Files you may write: <explicit allowlist, paths from the root> — no\n",
        "Files you may write: /home/user/src/a.py\n",
        "Files you may write: src/../pyproject.toml\n",
        "Files you may write: src/**\n",
        "Files you may write: .\n",
    ],
)
def test_a_packet_with_no_readable_allowlist_is_refused(packet: str) -> None:
    with pytest.raises(PacketError):
        packet_allowlist(packet)


def test_the_roadmaps_own_template_is_refused_until_filled_in() -> None:
    roadmap = (ROOT / "ROADMAP.md").read_text(encoding="utf-8")
    template = roadmap.split("## Task packet template", 1)[1]
    with pytest.raises(PacketError):
        packet_allowlist(template)


@pytest.mark.parametrize(
    ("allowed", "path", "permitted"),
    [
        ("src/a.py", "src/a.py", True),
        ("src/a.py", "src/a.pyi", False),
        ("src/a.py", "other/src/a.py", False),
        ("src/b/", "src/b/c.py", True),
        ("src/b/", "src/b/c/d.py", True),
        ("src/b/", "src/bc/d.py", False),
        ("src/b/", "src/b", False),
        ("src/b", "src/b/c.py", False),
        ("tests/golden/test_*.py", "tests/golden/test_x.py", True),
        ("tests/golden/test_*.py", "tests/golden/test_x/y.py", False),
        ("tests/*/test_x.py", "tests/golden/test_x.py", True),
        ("tests/*/test_x.py", "tests/a/b/test_x.py", False),
        ("tests/*/", "tests/golden/a/b.py", True),
        ("*", "src/a.py", False),
    ],
)
def test_what_a_path_allows(allowed: str, path: str, permitted: bool) -> None:
    found = outside_allowlist([path], [allowed])
    assert [finding.path for finding in found] == ([] if permitted else [path])


@pytest.mark.parametrize("package", ["hooks", "engine", "core"])
def test_the_frozen_packages_are_refused_whatever_is_allowed(package: str) -> None:
    path = f"src/dndsim/{package}/x.py"
    for allowed in (path, f"src/dndsim/{package}/", "src/"):
        (finding,) = outside_allowlist([path], [allowed])
        assert "frozen" in finding.message


# --- `check()` over a branch --------------------------------------------------


def git(root: Path, *arguments: str) -> None:
    subprocess.run(
        [
            "git",
            *("-c", "user.name=t", "-c", "user.email=t@example.com"),
            *("-c", "commit.gpgsign=false"),
            *arguments,
        ],
        cwd=root,
        check=True,
        capture_output=True,
    )


def write(root: Path, *paths: str, text: str = "x = 1\n") -> None:
    for path in paths:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)


@pytest.fixture
def branch(tmp_path: Path) -> Path:
    """A repository whose `batch` has just left `main`."""
    git(tmp_path, "init", "-q", "-b", "main")
    write(tmp_path, "docs/kept.md", "docs/moved.md", "docs/gone.md", "docs/ed.md")
    write(tmp_path, "src/dndsim/core/rolled.py", "tests/golden/x.py")
    write(tmp_path, ".gitignore", text="*.log\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "base")
    git(tmp_path, "checkout", "-qb", "batch")
    return tmp_path


def refused(root: Path, *, allow: str = "ok/") -> set[str]:
    """The paths `check()` says the batch may not write."""
    packet = root / "packet.log"
    packet.write_text(f"Files you may write: {allow}\n")
    report = check(root, packet=packet, base="main")
    return {
        finding.path
        for finding in report.findings
        if "allowlist" in finding.message or "frozen" in finding.message
    }


def test_every_kind_of_change_is_held_to_the_allowlist(branch: Path) -> None:
    write(branch, "ok/committed.py", "stray/committed.py")
    git(branch, "mv", "docs/moved.md", "ok/moved.md")
    git(branch, "add", ".")
    git(branch, "commit", "-qm", "work")
    # What `main` gains afterwards is not the batch's.
    git(branch, "checkout", "-q", "main")
    write(branch, "docs/mains.md")
    git(branch, "add", ".")
    git(branch, "commit", "-qm", "later")
    git(branch, "checkout", "-q", "batch")
    write(branch, "docs/ed.md", text="y = 2\n")
    write(branch, "stray/staged é.py")
    git(branch, "add", "stray")
    write(branch, "stray/deep/untracked.py", "ignored.log", "ok/untracked.py")
    (branch / "docs/gone.md").unlink()
    assert refused(branch) == {
        "stray/committed.py",
        "docs/moved.md",
        "docs/ed.md",
        "stray/staged é.py",
        "stray/deep/untracked.py",
        "docs/gone.md",
    }


def test_a_committed_change_undone_only_in_the_working_tree_is_still_one(
    branch: Path,
) -> None:
    before = (branch / "src/dndsim/core/rolled.py").read_text()
    write(branch, "src/dndsim/core/rolled.py", text="x = 6\n")
    git(branch, "commit", "-qam", "touch the core")
    write(branch, "src/dndsim/core/rolled.py", text=before)
    assert refused(branch, allow="src/") == {"src/dndsim/core/rolled.py"}


def test_a_packet_and_a_base_come_together(tmp_path: Path) -> None:
    packet = tmp_path / "packet.md"
    packet.write_text("Files you may write: src/a.py\n")
    with pytest.raises(PacketError):
        check(ROOT, packet=packet)
    with pytest.raises(PacketError):
        check(ROOT, base="main")


def test_a_base_git_does_not_know_is_refused(branch: Path) -> None:
    packet = branch / "packet.md"
    packet.write_text("Files you may write: src/a.py\n")
    with pytest.raises(PacketError):
        check(branch, packet=packet, base="no-such-branch")


def test_a_packet_that_cannot_be_read_is_refused(branch: Path) -> None:
    with pytest.raises(PacketError):
        check(branch, packet=branch / "no-such-packet.md", base="main")


# --- the no-op detector -------------------------------------------------------

GOLDEN: Final = """
from types import MappingProxyType

from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import StatBlock
from dndsim.engine.saves import saving_throw
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.rules.enums import Ability


def test_saves():
    creature = Creature(
        name="X",
        stats=StatBlock(
            abilities=MappingProxyType(dict.fromkeys(Ability, 10)), max_hp=10
        ),
        position=Cell(0, 0),
    )
    creature.effects.apply(Raging(creature, duration=Duration.rounds(1), bonus=2))
    faces = ScriptedRng([5, 6])
    saving_throw(creature, ability=Ability.{ability}, dc=10, rng=faces)
    assert {passes}
"""


def golden_suite(root: Path, *, ability: str, passes: bool = True) -> Path:
    write(
        root,
        "tests/golden/test_x.py",
        text=GOLDEN.format(ability=ability, passes=passes),
    )
    return root


def silent(root: Path) -> set[str]:
    return {name for _, name in silent_handlers(root, [Raging])}


def test_a_handler_no_golden_saw_apply_is_silent(tmp_path: Path) -> None:
    every = {handler.name for handler in Raging.HANDLERS}
    applied = silent(golden_suite(tmp_path / "a", ability="STRENGTH"))
    assert applied == every - {"strength_saves"}
    # Asked, but its condition did not hold.
    assert silent(golden_suite(tmp_path / "b", ability="WISDOM")) == every


def test_a_failing_golden_suite_says_nothing_of_who_is_silent(tmp_path: Path) -> None:
    golden_suite(tmp_path, ability="STRENGTH", passes=False)
    with pytest.raises(GoldenSuiteError):
        silent_handlers(tmp_path, [Raging])


# --- this repository ----------------------------------------------------------


def test_lint_tree_reads_src_and_tests(tmp_path: Path) -> None:
    write(tmp_path, "src/dndsim/engine/x.py", "tests/y.py", text="import random\n")
    write(tmp_path, "docs/z.py", text="import random\n")
    assert [finding.path for finding in lint_tree(tmp_path)] == [
        "src/dndsim/engine/x.py",
        "tests/y.py",
    ]


def test_the_repository_passes_its_own_check() -> None:
    findings = check(ROOT).findings
    assert not findings, "\n".join(str(finding) for finding in findings)
