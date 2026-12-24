# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""The public site is a nightly build of main, published only when the CI checks pass.

Merging to main doesn't publish anything; development happens locally (./start-webapp)."""

from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github/workflows"


def workflow(name):
    data = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    return data[True] if True in data else data["on"], data["jobs"]  # YAML 1.1 reads `on` as true


def test_the_site_is_published_each_night_and_on_request_never_on_a_merge():
    triggers, _ = workflow("pages.yml")
    assert set(triggers) == {"schedule", "workflow_dispatch"}
    assert len(triggers["schedule"]) == 1


def test_it_publishes_only_what_passes_the_ci_checks():
    triggers, jobs = workflow("pages.yml")
    assert jobs["checks"]["uses"] == "./.github/workflows/ci.yml"
    assert "workflow_call" in workflow("ci.yml")[0]
    assert set(jobs["deploy"]["needs"]) == {"changed", "checks"}
    assert jobs["deploy"]["if"] == jobs["checks"]["if"] == "needs.changed.outputs.publish == 'true'"


def test_the_published_site_says_which_nightly_it_is():
    _, jobs = workflow("pages.yml")
    assemble = next(s["run"] for s in jobs["deploy"]["steps"] if s.get("name", "").startswith("Assemble"))
    assert '{"channel": "nightly"' in assemble and "_public/build.json" in assemble
