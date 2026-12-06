"""The dependency rules of docs/explanation/architecture.md, enforced.

- The import graph of the repo's own modules has no cycles (function-level
  imports included, so a cycle can't hide inside a function body).
- Front ends sit on top: nothing imports the CLI, and only the web backend
  imports the API seam.
- The web layer (the API seam and its neighbours) sits above the engine: the
  engine never imports it.
- A function-level import of a repo module needs a reason, listed below.
"""

import ast
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SOURCE_DIRS = [REPO, REPO / "library", REPO / "webapp" / "backend",
               REPO / "webapp" / "shared" / "browser-engine"]

# module -> the only modules allowed to import it
FRONT_ENDS = {
    "music_generator": set(),            # the CLI is the top of the graph
    "generator_api": {"app", "inproc"},  # the API seam, used by the web backend
    "app": {"inproc"},                   # the FastAPI app, driven in-process
    "inproc": set(),
}

# The web-facing layer: these modules serve the web backend, and only
# modules of this layer import them.
WEB_LAYER = {"app", "inproc", "generator_api", "generation_errors", "param_schema",
             "results", "storage", "token_inspect"}

# (importer, imported): why the import is inside a function
DEFERRED_IMPORTS = {
    ("app", "synth"): "numpy loads on the first /api/audio call, not at startup",
    ("chord_reference", "chord_recipes"): "library/ joins sys.path in main()",
}


def _modules() -> dict[str, Path]:
    return {p.stem: p for d in SOURCE_DIRS for p in sorted(d.glob("*.py"))}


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
                targets = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                targets = [node.module.split(".")[0]]
            else:
                continue
            for target in targets:
                if target in modules and target != name:
                    graph[name].add(target)
                    if id(node) not in top_level and not _type_checking_only(tree, node):
                        deferred.add((name, target))
    return graph, deferred


def _type_checking_only(tree: ast.Module, node: ast.AST) -> bool:
    return any(isinstance(n, ast.If) and getattr(n.test, "id", "") == "TYPE_CHECKING"
               and node in ast.walk(n) for n in tree.body)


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


def test_front_ends_are_only_imported_from_above():
    graph, _ = _imports()
    bad = [f"{importer} imports {target}"
           for importer, targets in sorted(graph.items())
           for target in sorted(targets)
           if target in FRONT_ENDS and importer not in FRONT_ENDS[target]]
    assert not bad, "\n".join(bad)


def test_engine_does_not_import_the_web_layer():
    graph, _ = _imports()
    bad = [f"{importer} imports {target}"
           for importer, targets in sorted(graph.items())
           for target in sorted(targets)
           if target in WEB_LAYER and importer not in WEB_LAYER]
    assert not bad, "\n".join(bad)


def test_function_level_imports_are_deliberate():
    _, deferred = _imports()
    unexplained = sorted(deferred - DEFERRED_IMPORTS.keys())
    assert not unexplained, (
        "imports inside a function (add a reason to DEFERRED_IMPORTS, or move "
        f"them to the top): {unexplained}")
    stale = sorted(DEFERRED_IMPORTS.keys() - deferred)
    assert not stale, f"DEFERRED_IMPORTS lists imports that are gone: {stale}"
