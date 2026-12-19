#!/usr/bin/env python3
# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""Every check CI runs, in parallel: ruff, the Python tests, both browser
builds, then the browser tests. From anywhere in the repository:

    venv/bin/python .claude/skills/test-everything/run.py [--no-browser]

Exits 0 if everything passed. Logs go to a temporary folder it names.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
E2E = REPO / "webapp" / "e2e"
APPS = ("frontend", "chords-frontend")
PYTEST_GROUPS = 3


def run(name: str, cmd: list[str], cwd: Path, logs: Path) -> tuple[str, bool, Path]:
    log = logs / f"{name}.log"
    start = time.monotonic()
    with log.open("w") as out:
        code = subprocess.run(cmd, cwd=cwd, stdout=out, stderr=subprocess.STDOUT).returncode
    print(f"  {'ok  ' if code == 0 else 'FAIL'} {name} ({time.monotonic() - start:.0f}s)", flush=True)
    return name, code == 0, log


def pytest_groups() -> list[list[str]]:
    """The test files in groups that take about as long as each other."""
    files = sorted((REPO / "tests").rglob("test_*.py"), key=lambda p: -p.stat().st_size)
    return [[str(f) for f in files[i::PYTEST_GROUPS]] for i in range(PYTEST_GROUPS)]


def warn_untracked_engine_files() -> None:
    out = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard", "musicgen", "library", "songs",
         "webapp/backend"], cwd=REPO, capture_output=True, text=True, check=True).stdout.split()
    if out:
        print("NOTE: the browser build only bundles files git knows about. Not in it:\n  "
              + "\n  ".join(out) + "\n  `git add` them if the app needs them.")


def browser_tests(logs: Path) -> bool:
    if not (E2E / "node_modules").is_dir():
        print("  FAIL browser tests: run `npm ci && npx playwright install chromium` in webapp/e2e")
        return False
    workers = max(1, min(4, (os.cpu_count() or 2) // 2))
    _, ok, log = run("browser-tests", ["npx", "playwright", "test", "--fully-parallel",
                                       f"--workers={workers}"], E2E, logs)
    if ok:
        return True
    failed = sorted(set(re.findall(r"✘.*› (.+?) \(", log.read_text())))
    print(f"  failed with {workers} at once; running those one at a time:")
    for title in failed:
        print(f"    - {title}")
    _, ok, _ = run("browser-tests-alone",
                   ["npx", "playwright", "test", "--last-failed", "--workers=1"], E2E, logs)
    if ok:
        print("  They pass alone, so they depend on timing. Say so when you report this:"
              " it isn't a clean pass.")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-browser", action="store_true",
                    help="skip the web builds and browser tests (docs or CLI-only changes)")
    args = ap.parse_args()
    logs = Path(tempfile.mkdtemp(prefix="test-everything-"))
    python = sys.executable

    jobs = [("ruff", [python, "-m", "ruff", "check", "."], REPO)]
    jobs += [(f"pytest-{i + 1}", [python, "-m", "pytest", *group], REPO)
             for i, group in enumerate(pytest_groups())]
    if not args.no_browser:
        warn_untracked_engine_files()
        jobs += [(f"build-{app}", ["npm", "run", "build:browser"], REPO / "webapp" / app)
                 for app in APPS]
    print("Checks and builds:", flush=True)
    with ThreadPoolExecutor(len(jobs)) as pool:
        results = list(pool.map(lambda job: run(*job, logs), jobs))
    ok = all(passed for _, passed, _ in results)
    for name, passed, log in results:
        if not passed:
            print(f"\n--- {name} (end of {log})\n" + "\n".join(log.read_text().splitlines()[-40:]))

    if not args.no_browser:
        if all(passed for name, passed, _ in results if name.startswith("build-")):
            print("Browser tests (about two minutes):", flush=True)
            ok = browser_tests(logs) and ok
        else:
            print("Browser tests: not run, a build failed.")
    print(f"\n{'Everything passed.' if ok else 'Something failed.'} Logs: {logs}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
