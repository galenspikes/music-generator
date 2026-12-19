---
name: test-everything
description: Run every check for this project in parallel (lint, Python tests, both web builds, browser tests) and report the result honestly. Use before opening or updating a PR, or when asked to test, check or verify everything.
argument-hint: "[--no-browser]"
allowed-tools: Bash(venv/bin/python .claude/skills/test-everything/run.py *)
---

# Test everything

From the repository root, with a 10-minute timeout:

```bash
venv/bin/python .claude/skills/test-everything/run.py $ARGUMENTS
```

It runs ruff, the Python tests in three groups and both browser builds at the same time,
then the browser tests. Add `--no-browser` only when nothing the web apps use has changed:
docs, the CLI, `.claude/`. The engine is in the web apps, so `musicgen/` and `library/`
need the full run.

While working on something, run just the tests that cover it. Run this before the PR.

## Reading the result

- **A browser test fails, then passes alone:** the script reruns failures one at a time
  and says so. Report it as that, not as a clean pass. If the change could have caused
  it, investigate. "the first visit shows the welcome, once" is known to do this; it's in
  `.claude/queue.md`.
- **`NOTE: the browser build only bundles files git knows about`:** `git add` the new
  Python files and run it again, or the apps are tested without them.
- **Missing tools:** `venv/bin/pip install -r requirements-dev.txt`; `npm ci` in
  `webapp/frontend`, `webapp/chords-frontend` and `webapp/e2e`; then
  `npx playwright install chromium` in `webapp/e2e`.
- Never loosen or skip a test to make it pass. If the test itself is wrong, say why.

CI also runs the Python tests on 3.11 and 3.12, and the engine bundle under Pyodide in
Node. This doesn't, so check the PR's own checks too.
