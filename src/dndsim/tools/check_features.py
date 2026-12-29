"""The feature linter: the rules authored content is held to that a program
can check (DESIGN.md § Failing loudly — layered; `docs/decisions.md` § w3b).

`check()` runs every rule and the no-op detector over a checkout, and with a
task packet holds a batch's diff to the packet's allowlist.
"""

import ast
import io
import re
import subprocess
import tokenize
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, Final, NamedTuple, TypeAlias

from dndsim.conditions.registry import CONDITIONS
from dndsim.core.errors import DndSimError
from dndsim.features.base import Feature, import_features
from dndsim.hooks.registry import Phase
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import SaveRepeat
from dndsim.tools.noop_report import GoldenSuiteError, silent_handlers

__all__ = [
    "MAX_CODE_LINES",
    "CheckReport",
    "Finding",
    "PacketError",
    "authored_sources",
    "check",
    "code_lines",
    "declared_gaps",
    "lint_declarations",
    "lint_source",
    "lint_tree",
    "missing_goldens",
    "outside_allowlist",
    "packet_allowlist",
]

MAX_CODE_LINES: Final = 60

_CONTENT: Final = ("src/dndsim/features/", "src/dndsim/spells/")
_MACHINERY: Final = frozenset(
    f"src/dndsim/features/{name}.py"
    for name in ("base", "params", "perturbation", "TEMPLATE")
)
"""What sits among the content and is not content."""

_RNG: Final = "src/dndsim/core/rng.py"

_FROZEN: Final = (
    "src/dndsim/hooks/",
    "src/dndsim/engine/",
    "src/dndsim/core/",
    "pyproject.toml",
    "uv.lock",
)
"""What no batch writes, whatever its packet allows."""


class PacketError(DndSimError, ValueError):
    """A packet with no allowlist that can be read, or a base git cannot
    compare with."""


class Finding(NamedTuple):
    """One broken rule: the file, the line where there is one, and what is
    wrong."""

    path: str
    line: int | None
    message: str

    def __str__(self) -> str:
        where = self.path if self.line is None else f"{self.path}:{self.line}"
        return f"{where}: {self.message}"


class CheckReport(NamedTuple):
    """What `check()` found, and the clauses content declares it cannot
    express, which are no findings."""

    findings: tuple[Finding, ...]
    gaps: tuple[str, ...]


def check(
    root: Path, *, packet: Path | None = None, base: str | None = None
) -> CheckReport:
    """Every rule over the checkout at `root`, which must be the one `dndsim`
    is imported from. With `packet`, a task packet, also what is changed since
    `root`'s branch left `base`, committed or not, against its allowlist.

    Raises `PacketError` for one of `packet` and `base` without the other, and
    for either that cannot be read."""
    if (packet is None) is not (base is None):
        raise PacketError("a packet is checked against a base: give both, or neither")
    findings: list[Finding] = []
    if packet is not None and base is not None:
        allowed = packet_allowlist(_read(packet))
        findings += outside_allowlist(_changed(root, base), allowed)
    findings += lint_tree(root)
    sources = authored_sources()
    findings += lint_declarations(sources)
    findings += missing_goldens(root, sources)
    try:
        silent = silent_handlers(root, sources)
    except GoldenSuiteError as error:
        findings.append(Finding("tests/golden", None, str(error)))
    else:
        findings += [
            Finding(
                _path_of(source),
                None,
                f"no golden ever saw {source.__qualname__}.{name}() return "
                "R.APPLIED: its condition may be one that never holds",
            )
            for source, name in silent
        ]
    return CheckReport(tuple(findings), declared_gaps(sources))


def _is_content(path: str) -> bool:
    return path.startswith(_CONTENT) and path not in _MACHINERY


# --- the rules a file's text answers --------------------------------------------


def lint_tree(root: Path) -> list[Finding]:
    """`lint_source()` over every Python file under `src/` and `tests/`."""
    return [
        finding
        for top in ("src", "tests")
        for path in sorted((root / top).rglob("*.py"))
        for finding in lint_source(
            path.relative_to(root).as_posix(), path.read_text(encoding="utf-8")
        )
    ]


def lint_source(path: str, source: str) -> list[Finding]:
    """What the text `source` of the file at `path`, relative to the
    repository, breaks. Most rules hold for authored content alone."""
    tree = ast.parse(source)
    found: list[tuple[int, str]] = []
    if path != _RNG:
        found += _stray_random(tree)
    if path.startswith("src/"):
        found += _unjustified_phases(tree, source)
    if _is_content(path):
        found += _private_access(tree)
        found += _defensive_code(tree)
        found += _type_switches(tree)
        found += _engine_expectations(tree)
        lines = code_lines(source)
        if lines > MAX_CODE_LINES:
            found.append(
                (
                    1,
                    f"{lines} lines of code, over the {MAX_CODE_LINES} a feature "
                    "file may have; move its state or its Command to a module of "
                    "its own, or take it back to the architect",
                )
            )
    return [Finding(path, line, message) for line, message in sorted(found)]


_Found: TypeAlias = Iterator[tuple[int, str]]
_Function: TypeAlias = ast.FunctionDef | ast.AsyncFunctionDef


def _stray_random(tree: ast.Module) -> _Found:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            modules = [node.module or ""]
        else:
            continue
        if any(module.split(".")[0] == "random" for module in modules):
            yield node.lineno, f"imports random; only {_RNG} may, for determinism"


_PHASE_COMMENT: Final = re.compile(r"#\s*PHASE:\s*\S")


def _unjustified_phases(tree: ast.Module, source: str) -> _Found:
    comments = {
        token.start[0]: token.string
        for token in tokenize.generate_tokens(io.StringIO(source).readline)
        if token.type == tokenize.COMMENT
    }
    written = source.splitlines()
    for node in ast.walk(tree):
        if not isinstance(node, _Function):
            continue
        for decorator in node.decorator_list:
            phase = _hook_phase(decorator)
            if phase is None:
                continue
            name = phase.attr if isinstance(phase, ast.Attribute) else ""
            if name not in Phase.__members__:
                yield phase.lineno, "write a handler's phase out, as phase=Phase.EARLY"
                continue
            if not Phase[name].requires_justification:
                continue
            first = min(each.lineno for each in node.decorator_list)
            while first > 1 and written[first - 2].lstrip().startswith("#"):
                first -= 1
            nearby = range(first, node.body[0].lineno)
            if not any(_PHASE_COMMENT.search(comments.get(n, "")) for n in nearby):
                yield (
                    decorator.lineno,
                    f"{node.name}() is in phase {name} with no `# PHASE: <why>` "
                    "comment beside it",
                )


def _hook_phase(decorator: ast.expr) -> ast.expr | None:
    """The `phase=` of an `@hook(...)`, if `decorator` is one that has it."""
    if isinstance(decorator, ast.Call) and _called(decorator) == "hook":
        return next((k.value for k in decorator.keywords if k.arg == "phase"), None)
    return None


def _called(call: ast.Call) -> str:
    """The last name of what `call` calls."""
    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    return func.attr if isinstance(func, ast.Attribute) else ""


def _private_access(tree: ast.Module) -> _Found:
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            of = node.value
            own = (isinstance(of, ast.Name) and of.id in ("self", "cls")) or (
                isinstance(of, ast.Call) and _called(of) == "super"
            )
            if not own:
                yield node.lineno, f"reads the private {ast.unparse(node)}"
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name.startswith("_"):
                    yield node.lineno, f"imports the private {alias.name}"


_PROBES: Final = frozenset({"hasattr", "getattr", "setattr", "delattr"})


def _defensive_code(tree: ast.Module) -> _Found:
    for node in ast.walk(tree):
        if isinstance(node, ast.Try | ast.TryStar):
            yield node.lineno, "catches errors; a feature lets them stop the run"
        elif isinstance(node, ast.Name) and node.id in _PROBES:
            yield node.lineno, f"uses {node.id}(), which goes round the typed contract"


def _type_switches(tree: ast.Module) -> _Found:
    for function in ast.walk(tree):
        if not isinstance(function, _Function):
            continue
        asked: Counter[str] = Counter()
        for node in ast.walk(function):
            if isinstance(node, ast.Call) and _called(node) == "isinstance":
                asked[ast.unparse(node.args[0])] += 1
            elif isinstance(node, ast.Match):
                asked[ast.unparse(node.subject)] += sum(
                    _asks_a_type(case.pattern) for case in node.cases
                )
        for subject, times in asked.items():
            if times > 1:
                yield (
                    function.lineno,
                    f"{function.name}() branches on what type {subject} is; one "
                    "isinstance() may narrow a type, not choose between several",
                )


def _asks_a_type(pattern: ast.pattern | None) -> int:
    """How many classes `pattern` asks its whole subject for."""
    if isinstance(pattern, ast.MatchOr):
        return sum(_asks_a_type(each) for each in pattern.patterns)
    if isinstance(pattern, ast.MatchAs):
        return _asks_a_type(pattern.pattern)
    return isinstance(pattern, ast.MatchClass)


# --- an expectation computed from the engine ------------------------------------


class _Definition(NamedTuple):
    """What a name is computed by, and the names that are its own inside it."""

    line: int
    parts: Sequence[ast.expr | ast.stmt]
    own: frozenset[str]
    method: bool = False


def _engine_expectations(tree: ast.Module) -> _Found:
    """Each `expectation` that reaches `dndsim`, through the names it uses and
    what those are defined as in this file."""
    engine: set[str] = set()
    for node in ast.walk(tree):
        engine |= _engine_names(node)
    around = _definitions(tree)
    for scope in ast.walk(tree):
        if not isinstance(scope, ast.Module | ast.ClassDef):
            continue
        beside = {} if scope is tree else _definitions(scope)
        for name, definition in _definitions(scope).items():
            if name.lower() == "expectation" and _reaches_engine(
                definition, beside, around, engine
            ):
                yield (
                    definition.line,
                    f"{name} is computed from dndsim, so it agrees with the "
                    "feature by construction; write a literal or a closed form",
                )


def _engine_names(node: ast.AST) -> set[str]:
    """The names an import of anything of `dndsim`'s binds."""
    if isinstance(node, ast.Import):
        names = [a for a in node.names if a.name.split(".")[0] == "dndsim"]
    elif isinstance(node, ast.ImportFrom) and (
        node.level or (node.module or "").split(".")[0] == "dndsim"
    ):
        names = node.names
    else:
        return set()
    return {alias.asname or alias.name.split(".")[0] for alias in names}


def _definitions(scope: ast.Module | ast.ClassDef) -> dict[str, _Definition]:
    """Every name assigned or defined directly in `scope`; an annotation
    computes nothing."""
    found: dict[str, _Definition] = {}
    for node in scope.body:
        parts: list[ast.expr | ast.stmt]
        if isinstance(node, _Function):
            defaults = [d for d in node.args.kw_defaults if d is not None]
            names, parts = [node.name], [*node.body, *node.args.defaults, *defaults]
        elif isinstance(node, ast.ClassDef):
            names, parts = [node.name], [*node.body]
        elif isinstance(node, ast.Assign | ast.AnnAssign) and node.value is not None:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names, parts = [n for t in targets for n in _stored(t)], [node.value]
        else:
            continue
        own = {arg.arg for arg in ast.walk(node) if isinstance(arg, ast.arg)}
        if isinstance(node, _Function):
            own.update(_stored(node))
        for name in names:
            found[name] = _Definition(
                node.lineno, parts, frozenset(own), isinstance(node, _Function)
            )
    return found


def _stored(tree: ast.AST) -> list[str]:
    return [
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    ]


def _reaches_engine(
    start: _Definition,
    beside: Mapping[str, _Definition],
    around: Mapping[str, _Definition],
    engine: set[str],
) -> bool:
    """Whether `start`, defined among `beside` in a class and `around` in the
    module, is computed by anything of `dndsim`'s."""
    waiting, seen = [start], [start]
    while waiting:
        definition = waiting.pop()
        for node in (n for part in definition.parts for n in ast.walk(part)):
            follow: _Definition | None = None
            if _engine_names(node) or _names_engine(node):
                return True
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                if node.value.id in ("self", "cls"):
                    # What the class does not define here it inherits or is given.
                    if node.attr not in beside:
                        return True
                    follow = beside[node.attr]
            elif isinstance(node, ast.Name) and node.id not in definition.own:
                # A method's body does not see its class's names bare.
                if not definition.method and node.id in beside:
                    follow = beside[node.id]
                elif node.id in engine:
                    return True
                else:
                    follow = around.get(node.id)
            if follow is not None and follow not in seen:
                seen.append(follow)
                waiting.append(follow)
    return False


def _names_engine(node: ast.AST) -> bool:
    """Whether `node` is a module of `dndsim`'s as text, for `import_module()`."""
    return (
        isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and re.fullmatch(r"dndsim(\.\w+)*", node.value) is not None
    )


# --- counting code --------------------------------------------------------------

_LAYOUT: Final = frozenset(
    {
        tokenize.COMMENT,
        tokenize.NL,
        tokenize.NEWLINE,
        tokenize.INDENT,
        tokenize.DEDENT,
        tokenize.ENDMARKER,
    }
)
_Place: TypeAlias = tuple[int, int]


def code_lines(source: str) -> int:
    """The lines of `source` that hold code: not blank, a comment, an import, a
    docstring, a `SOURCE_REF`'s quote, or an `EXPECTATION` and the module's
    functions it is worked out with (`docs/decisions.md` § w3d, § The M2 / W3
    milestone review)."""
    written = source.splitlines()

    def place(line: int, offset: int) -> _Place:
        # `ast` counts bytes and `tokenize` characters.
        before = written[line - 1].encode()[:offset]
        return line, len(before.decode())

    spans = [
        (
            place(node.lineno, node.col_offset),
            place(node.end_lineno or node.lineno, node.end_col_offset or 0),
        )
        for node in _uncounted(ast.parse(source))
    ]
    held: set[int] = set()
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        # The comma after a quote is alone on what is left of its last line.
        if token.type in _LAYOUT or token.string == ",":
            continue
        if not any(start <= token.start < end for start, end in spans):
            held.update(range(token.start[0], token.end[0] + 1))
    return len(held)


def _uncounted(tree: ast.Module) -> Iterator[ast.expr | ast.stmt]:
    yield from _expectations(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import | ast.ImportFrom):
            yield node
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            if isinstance(node.value.value, str):
                yield node
        elif isinstance(node, ast.Assign | ast.AnnAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            value = node.value
            if (
                any(isinstance(t, ast.Name) and t.id == "SOURCE_REF" for t in targets)
                and isinstance(value, ast.Tuple)
                and len(value.elts) == 2
            ):
                yield value.elts[1]


def _expectations(tree: ast.Module) -> Iterator[ast.stmt]:
    """Every class's `EXPECTATION`, and each function of the module it names,
    directly or through another."""
    functions = {node.name: node for node in tree.body if isinstance(node, _Function)}
    waiting: list[ast.stmt] = [
        node
        for scope in tree.body
        if isinstance(scope, ast.ClassDef)
        for node in scope.body
        if isinstance(node, ast.Assign | ast.AnnAssign)
        and "EXPECTATION" in _stored(node)
    ]
    while waiting:
        found = waiting.pop()
        yield found
        for node in ast.walk(found):
            if isinstance(node, ast.Name) and node.id in functions:
                waiting.append(functions.pop(node.id))


# --- the rules a declaration answers ---------------------------------------------


def authored_sources() -> tuple[type[HookSource], ...]:
    """Every feature, effect and other `HookSource` the content packages
    define, in order of their modules and names."""
    import_features()
    found: set[type[HookSource]] = set()
    waiting: list[type[HookSource]] = [HookSource]
    while waiting:
        for source in waiting.pop().__subclasses__():
            if source not in found:
                found.add(source)
                waiting.append(source)
    return tuple(
        sorted(
            (source for source in found if _is_content(_path_of(source))),
            key=lambda source: (source.__module__, source.__qualname__),
        )
    )


def _path_of(source: type) -> str:
    return f"src/{source.__module__.replace('.', '/')}.py"


def lint_declarations(sources: Sequence[type[HookSource]]) -> list[Finding]:
    """What the declarations of `sources` break: a `SOURCE_REF` that quotes no
    sentence, and a `DEBUFF_PROFILE` that disagrees with the quotes of its
    module about a saving throw."""
    found: list[Finding] = []
    for source in sources:
        messages = [_unquoted(source)]
        if issubclass(source, Feature) and source.DEBUFF_PROFILE is not None:
            beside = [
                other
                for other in sources
                if other is source
                or (
                    other.__module__ == source.__module__
                    and not issubclass(other, Feature)
                )
            ]
            text = " ".join(_quote(other) for other in beside)
            messages += _profile_faults(source.DEBUFF_PROFILE, text)
        found += [
            Finding(_path_of(source), None, f"{source.__qualname__}{message}")
            for message in messages
            if message is not None
        ]
    return found


_CITATION: Final = re.compile(r"XPHB \d+(?:(?:, |[-–])\d+)*")
_SENTENCE: Final = re.compile(r"(?s)\w.*[.!?…][\"'”’)]*")


def _unquoted(source: type[HookSource]) -> str | None:
    handles = any(h.fn.__module__ == source.__module__ for h in source.HANDLERS)
    if not (handles or issubclass(source, Feature)):
        return None
    ref: Any = getattr(source, "SOURCE_REF", None)
    match ref:
        case (str(citation), str(quote)):
            if _CITATION.fullmatch(citation) is None:
                return f".SOURCE_REF cites {citation!r}; write it as 'XPHB 51'"
            quote = quote.strip()
            if _SENTENCE.fullmatch(quote) is None or len(quote.split()) < 4:
                return f".SOURCE_REF quotes no whole rules sentence: {quote!r}"
            return None
        case _:
            return ".SOURCE_REF is no (citation, quoted rules sentence)"


def _quote(source: type[HookSource]) -> str:
    ref: Any = getattr(source, "SOURCE_REF", ("", ""))
    return " ".join(str(ref[1]).split())


_ABILITY: Final = "(?:Strength|Dexterity|Constitution|Intelligence|Wisdom|Charisma)"
_ASKS_A_SAVE: Final = re.compile(
    # A save the owner makes keeps nothing off an enemy.
    r"(?<!\byou )(?<!\byou must )(?<!\byou can )"
    rf"\b(?:makes?|succeeds? on) (?:an?|the) (?:DC \d+ )?{_ABILITY}"
    rf"(?:,? (?:or )?(?:an? )?{_ABILITY})* (?:saving throw|save)\b"
    r"|\bfailed (?:save|saving throw)\b"
)
_REPEATS: Final = re.compile(r"\brepeats? (?:the|its|that) (?:save|saving throw)\b")
_TURN_END: Final = re.compile(r"\b(start|end) of (?:each of )?[^.,;]*?\bturns?\b")


def _profile_faults(profile: Any, text: str) -> Iterator[str]:
    if profile.save is None and _ASKS_A_SAVE.search(text):
        yield ".DEBUFF_PROFILE has no save=, and the quoted text has a saving throw"
    named = {
        SaveRepeat.TURN_START if found[1] == "start" else SaveRepeat.TURN_END
        for sentence in re.split(r"(?<=[.;]) ", text)
        if _REPEATS.search(sentence)
        for found in _TURN_END.finditer(sentence)
    }
    if profile.repeat not in (tuple(named) or (None,)):
        quoted = " or ".join(sorted(str(each) for each in named)) or "no repeated save"
        yield f".DEBUFF_PROFILE has repeat={profile.repeat}; the text has {quoted}"


def declared_gaps(sources: Iterable[type[HookSource]]) -> tuple[str, ...]:
    """Each `NEEDS_HOOK` and `APPROXIMATED` entry of `sources` and of the
    conditions, with who declares it; one inherited is its base's."""
    return tuple(
        f"{source.ID} {marker}: {entry}"
        for source in (*sources, *CONDITIONS.values())
        for marker in ("NEEDS_HOOK", "APPROXIMATED")
        for entry in getattr(source, marker, ())
        if not any(entry in getattr(base, marker, ()) for base in source.__bases__)
    )


# --- goldens --------------------------------------------------------------------


def missing_goldens(root: Path, sources: Iterable[type[HookSource]]) -> list[Finding]:
    """Each feature of `sources` no golden imports. One that does nothing, and
    says in `NEEDS_HOOK` why, has nothing to test."""
    tested: set[tuple[str | None, str]] = set()
    for path in sorted((root / "tests" / "golden").glob("test_*.py")):
        tested |= {
            (node.module, alias.name)
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
            if isinstance(node, ast.ImportFrom)
            for alias in node.names
        }
    return [
        Finding(
            _path_of(source), None, f"{source.__qualname__} has no test in tests/golden"
        )
        for source in sources
        if issubclass(source, Feature)
        and (source.__module__, source.__name__) not in tested
        and not (
            source.NEEDS_HOOK
            and not (source.HANDLERS or source.COMMANDS or source.RIDES)
        )
    ]


# --- a batch's files --------------------------------------------------------------

_FILES: Final = re.compile(
    r"^Files you may write:(?P<files>.*?)(?=^\s*$|^#|\s—\s|\Z)", re.M | re.S
)


def packet_allowlist(packet: str) -> tuple[str, ...]:
    """The paths after `Files you may write:` in the text of a task packet
    (ROADMAP.md § Task packet template), up to a dash, a blank line or a
    heading. A path ending in `/` is everything under it, and `*` stands for
    any part of one name. Raises `PacketError` when there are none, or for one
    that is not relative to the repository."""
    match = _FILES.search(packet)
    words = [] if match is None else re.split(r"[\s,]+", match["files"])
    paths = tuple(
        p for p in (word.strip("`") for word in words) if p not in ("", "-", "*")
    )
    if not paths:
        raise PacketError(
            "the packet names no files: it has no `Files you may write:` line "
            "with paths on it"
        )
    for path in paths:
        if path.startswith(("/", "<")) or {"..", ".", "**"} & set(path.split("/")):
            raise PacketError(
                f"the packet allows {path!r}, which is not a path from the "
                "repository's root; name a directory as `path/` for all of it"
            )
    return paths


def outside_allowlist(changed: Iterable[str], allowed: Sequence[str]) -> list[Finding]:
    """Which of the paths `changed` a batch allowed `allowed` may not write."""
    found: list[Finding] = []
    for path in changed:
        if path.startswith(_FROZEN):
            found.append(Finding(path, None, "is frozen: no batch may change it"))
        elif not any(_allows(pattern, path) for pattern in allowed):
            found.append(Finding(path, None, "is outside the packet's allowlist"))
    return found


def _allows(pattern: str, path: str) -> bool:
    wanted, given = pattern.split("/"), path.split("/")
    if pattern.endswith("/"):
        wanted.pop()
        given = given[: len(wanted)] if len(given) > len(wanted) else []
    return len(wanted) == len(given) and all(
        fnmatchcase(name, part) for part, name in zip(wanted, given, strict=True)
    )


def _changed(root: Path, base: str) -> list[str]:
    """Every path that differs from where `HEAD` left `base`, untracked files
    included and both names of a moved one."""
    left = _git(root, "merge-base", "--end-of-options", base, "HEAD").strip()
    # Committed, staged and in the work tree: any one can undo another.
    diff = ("diff", "--name-only", "--no-renames", "-z")
    tracked = "".join(
        _git(root, *diff, *against)
        for against in ((left, "HEAD"), ("--cached", left), (left,))
    )
    untracked = _git(root, "ls-files", "--others", "--exclude-standard", "-z")
    return sorted({path for path in (tracked + untracked).split("\0") if path})


def _read(packet: Path) -> str:
    try:
        return packet.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise PacketError(f"the packet {packet} cannot be read: {error}") from None


def _git(root: Path, *arguments: str) -> str:
    run = subprocess.run(["git", *arguments], cwd=root, capture_output=True, text=True)
    if run.returncode:
        raise PacketError(f"git {arguments[0]} failed: {run.stderr.strip()}")
    return run.stdout
