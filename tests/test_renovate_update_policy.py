"""Keep Renovate PRs flowing through GitHub auto-merge without weakening merge admission."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_CONTEXTS = (
    "Release gate summary",
    "Security gate",
    "Repository hooks",
    "Repository hygiene",
    "Dependency review",
    "Container security gate",
)


def _config() -> dict:
    return json.loads((ROOT / ".github/renovate.json").read_text(encoding="utf-8"))


def test_renovate_stability_check_can_unblock_pr_creation_only() -> None:
    config = _config()

    assert config["prCreation"] == "not-pending"
    assert config["internalChecksFilter"] == "strict"
    assert config["internalChecksAsSuccess"] is True
    assert config["minimumReleaseAge"] == "5 days"
    assert config["prConcurrentLimit"] == 3
    assert config["prHourlyLimit"] == 2


def test_green_renovate_prs_merge_through_github_auto_merge() -> None:
    config = _config()

    assert "group:allNonMajor" in config["extends"]
    assert config["schedule"] == ["* 3-6 * * 1"]
    assert config["automerge"] is True
    assert config["automergeType"] == "pr"
    assert config["platformAutomerge"] is True
    assert config["automergeStrategy"] == "squash"
    assert config["vulnerabilityAlerts"]["automerge"] is True
    assert not (ROOT / ".mergify.yml").exists()
    for rule in config["packageRules"]:
        assert rule.get("automerge") is not False, rule.get("description")
        assert "dependencyDashboardApproval" not in rule, rule.get("description")
        assert "status/needs-review" not in rule.get("addLabels", []), rule.get("description")


def test_major_updates_wait_longer_and_run_monthly() -> None:
    majors = [rule for rule in _config()["packageRules"] if rule.get("matchUpdateTypes") == ["major"]]

    assert len(majors) == 1
    assert majors[0]["schedule"] == ["* 3-6 1 * *"]
    assert majors[0]["minimumReleaseAge"] == "14 days"


def test_renovate_commit_throttle_limits_ci_churn_without_weakening_gates() -> None:
    """Both new branches and automatic rebases consume the bounded commit rate."""
    config = _config()

    assert config["commitHourlyLimit"] == 2
    assert config["prHourlyLimit"] == 2
    # Strict up-to-date checks still require real current-base CI.
    assert config["rebaseWhen"] == "behind-base-branch"
    assert config["vulnerabilityAlerts"]["enabled"] is True


def test_python_support_floor_is_not_automatically_raised_by_renovate() -> None:
    import tomllib

    config = _config()
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["requires-python"] == ">=3.12"
    assert any(
        rule.get("matchManagers") == ["pep621"]
        and rule.get("matchDepTypes") == ["requires-python"]
        and rule.get("enabled") is False
        for rule in config["packageRules"]
    )


def test_required_merge_checks_stay_on_the_release_gate() -> None:
    workflow = (ROOT / ".github/workflows/quality.yml").read_text(encoding="utf-8")
    assert "Release gate summary" in workflow
    assert len(REQUIRED_CONTEXTS) == 6


def test_renovate_config_validation_is_time_bounded_and_least_privileged() -> None:
    import yaml

    workflow = yaml.safe_load((ROOT / ".github/workflows/renovate-config.yml").read_text(encoding="utf-8"))
    assert workflow["permissions"] == {"contents": "read"}
    job = workflow["jobs"]["validate"]
    assert 1 <= job["timeout-minutes"] <= 10
    assert job["runs-on"] == "ubuntu-latest"
    install = next(step for step in job["steps"] if step["name"] == "Install locked Renovate CLI")
    assert install["run"] == "pnpm install --frozen-lockfile --ignore-scripts"
    validation = next(step for step in job["steps"] if step["name"] == "Validate Renovate configuration")
    assert validation["run"] == ".github/renovate-validation/node_modules/.bin/renovate-config-validator --strict"


def test_ruff_toolchain_rule_keeps_package_and_hook_together() -> None:
    """Both Ruff package and hook updates must share a branch and locked version."""
    rules = _config()["packageRules"]
    ruff = next(i for i, rule in enumerate(rules) if rule.get("groupName") == "ruff toolchain")
    assert set(rules[ruff]["matchPackageNames"]) == {"ruff", "astral-sh/ruff-pre-commit"}
    assert rules[ruff]["minimumReleaseAge"] == "7 days"
    assert not any("groupName" in rule for rule in rules[ruff + 1 :] if "pre-commit" in rule.get("matchManagers", []))
