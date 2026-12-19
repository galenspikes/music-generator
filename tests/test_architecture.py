"""The dependency rules of docs/explanation/architecture.md, enforced.

- The import graph of the repo's own modules has no cycles (function-level
  imports included, so a cycle can't hide inside a function body).
- The engine (the ``musicgen`` package) imports only itself.
- Front ends sit on top: nothing imports the CLI or the audio wrapper, and
  only the web backend imports the API seam.
- The web layer (``musicgen.web`` and the backend) sits above the engine:
  the engine never imports it.
- The developer tools (``tools/``) are imported by nothing but each other, and
  the shelved experiments (``beta/``) by nothing but themselves.
- A function-level import of a repo module needs a reason, listed below.
- The browser bundle ships every module the backend needs, and nothing else
  of the repo's code: not the CLI, not the tools.
"""

import ast
import importlib.util
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BACKEND = REPO / "webapp" / "backend"
BROWSER_ENGINE = REPO / "webapp" / "shared" / "browser-engine"

# module -> the only modules allowed to import it
FRONT_ENDS = {
    "music_generator": set(),                   # the CLI is the top of the graph
    "render": set(),                            # the audio wrapper around the CLI
    "musicgen.web.generator_api": {"app", "inproc"},  # the API seam
    "app": {"inproc"},                          # the FastAPI app, driven in-process
    "inproc": set(),
}

# (importer, imported): why the import is inside a function
DEFERRED_IMPORTS = {
    ("app", "musicgen.synth"): "numpy loads on the first /api/audio call, not at startup",
}


def _modules() -> dict[str, Path]:
    """Every repo module, by the name it is imported as."""
    found = {p.stem: p for p in sorted(REPO.glob("*.py"))}
    for package in ("musicgen", "tools", "library", "beta"):
        for path in sorted((REPO / package).rglob("*.py")):
            parts = path.relative_to(REPO).with_suffix("").parts
            if "tests" in parts:  # a beta brings its own
                continue
            name = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
            found[name] = path
    for folder in (BACKEND, BROWSER_ENGINE):   # put on sys.path, imported by stem
        found.update({p.stem: p for p in sorted(folder.glob("*.py"))})
    return found


def _resolve(name: str, modules: dict) -> str | None:
    """The repo module an import of ``name`` loads, if any."""
    while name and name not in modules:
        name = name.rpartition(".")[0]
    return name or None


def _imports() -> tuple[dict[str, set[str]], set[tuple[str, str]]]:
    """(module -> repo modules it imports, {(importer, imported)} done inside
    a function)."""
    modules = _modules()
    graph: dict[str, set[str]] = defaultdict(set)
    deferred: set[tuple[str, str]] = set()
    for name, path in modules.items():
        tree = ast.parse(path.read_text())
        top_level = {id(node) for node in tree.body}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                targets = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                # `from pkg import module` imports the module; `from module import name` the module
                targets = [f"{node.module}.{a.name}" for a in node.names]
            else:
                continue
            for target in filter(None, (_resolve(t, modules) for t in targets)):
                if target != name:
                    graph[name].add(target)
                    if id(node) not in top_level and not _type_checking_only(tree, node):
                        deferred.add((name, target))
    return graph, deferred


def _type_checking_only(tree: ast.Module, node: ast.AST) -> bool:
    return any(isinstance(n, ast.If) and getattr(n.test, "id", "") == "TYPE_CHECKING"
               and node in ast.walk(n) for n in tree.body)


def _edges():
    graph, _ = _imports()
    return [(importer, target) for importer, targets in sorted(graph.items())
            for target in sorted(targets)]


def _in(module: str, package: str) -> bool:
    return module == package or module.startswith(package + ".")


def test_import_graph_has_no_cycles():
    graph, _ = _imports()
    state: dict[str, int] = {}  # 1 = on the current path, 2 = done
    cycles = []

    def visit(node, path):
        state[node] = 1
        for dep in sorted(graph[node]):
            if state.get(dep) == 1:
                cycles.append(" -> ".join(path[path.index(dep):] + [dep]))
            elif dep not in state:
                visit(dep, path + [dep])
        state[node] = 2

    for module in sorted(_modules()):
        if module not in state:
            visit(module, [module])
    assert not cycles, "import cycles:\n" + "\n".join(cycles)


def test_the_engine_imports_only_itself():
    bad = [f"{a} imports {b}" for a, b in _edges()
           if _in(a, "musicgen") and not _in(b, "musicgen")]
    assert not bad, "\n".join(bad)


def test_front_ends_are_only_imported_from_above():
    bad = [f"{a} imports {b}" for a, b in _edges()
           if b in FRONT_ENDS and a not in FRONT_ENDS[b]]
    assert not bad, "\n".join(bad)


def test_engine_does_not_import_the_web_layer():
    web = {"app", "inproc"}
    bad = [f"{a} imports {b}" for a, b in _edges()
           if (_in(b, "musicgen.web") or b in web)
           and not (_in(a, "musicgen.web") or _in(a, "beta") or a in web)]
    assert not bad, "\n".join(bad)


def test_tools_and_betas_are_imported_only_by_themselves():
    bad = [f"{a} imports {b}" for package in ("tools", "beta") for a, b in _edges()
           if _in(b, package) and not _in(a, package)]
    assert not bad, "\n".join(bad)


def test_function_level_imports_are_deliberate():
    _, deferred = _imports()
    unexplained = sorted(deferred - DEFERRED_IMPORTS.keys())
    assert not unexplained, (
        "imports inside a function (add a reason to DEFERRED_IMPORTS, or move "
        f"them to the top): {unexplained}")
    stale = sorted(DEFERRED_IMPORTS.keys() - deferred)
    assert not stale, f"DEFERRED_IMPORTS lists imports that are gone: {stale}"


# --- the browser bundle -------------------------------------------------------------

def _bundled_modules() -> set[str]:
    spec = importlib.util.spec_from_file_location("build_engine",
                                                  BROWSER_ENGINE / "build_engine.py")
    build_engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build_engine)
    shipped = {REPO / f for f in build_engine.engine_files() if f.endswith(".py")}
    return {name for name, path in _modules().items() if path in shipped}


def test_the_bundle_ships_everything_the_backend_imports():
    graph, _ = _imports()
    needed, todo = set(), ["app", "inproc"]
    while todo:
        module = todo.pop()
        if module not in needed:
            needed.add(module)
            todo.extend(graph[module])
    missing = sorted(needed - _bundled_modules())
    assert not missing, f"the backend needs modules engine.zip leaves out: {missing}"


def test_the_bundle_ships_no_front_ends_or_tools():
    bundled = _bundled_modules()
    extra = sorted(m for m in bundled
                   if not (_in(m, "musicgen") or _in(m, "library") or m in ("app", "inproc")))
    assert not extra, f"engine.zip ships code the browser never runs: {extra}"
