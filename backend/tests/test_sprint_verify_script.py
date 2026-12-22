"""`scripts/sprint_verify.sh` (npm run sprint:verify) — pre-launch prompt 19, item 19D.

The old script ran ``git log "origin/${BRANCH}..HEAD"`` with errors discarded and
printed "All commits pushed - sprint is live" whenever the output was empty. The
output is also empty on a detached HEAD, without an upstream branch, and when Git
fails, and it was compared against a local remote-tracking reference that may be
stale. It checked nothing about deployment.

These tests run the real script with bash against throwaway repositories: a bare
"origin" and a clone. Each failure case must exit non-zero with a clear message;
only a remote branch that contains HEAD passes, and even then the script says
deployment was not checked.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from tests.helpers.shell_support import NEEDS_BASH, bash_support_path, usable_bash

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "sprint_verify.sh"
BASH = usable_bash()

SUCCESS_LINE = "The remote branch contains the reviewed commit. Deployment status has not been checked."
OLD_CLAIM = "sprint is live"

pytestmark = pytest.mark.skipif(not BASH, reason=NEEDS_BASH)


def _env(tmp_path: Path) -> dict[str, str]:
    """Isolated Git identity and config, so the host's settings and hooks play no part."""
    global_config = tmp_path / "gitconfig"
    global_config.write_text("[init]\n\tdefaultBranch = main\n[core]\n\tautocrlf = false\n", encoding="utf-8")
    env = dict(os.environ)
    env.update(
        {
            "GIT_CONFIG_GLOBAL": str(global_config),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Sprint Verify Test",
            "GIT_AUTHOR_EMAIL": "sprint-verify@example.invalid",
            "GIT_COMMITTER_NAME": "Sprint Verify Test",
            "GIT_COMMITTER_EMAIL": "sprint-verify@example.invalid",
            "GIT_TERMINAL_PROMPT": "0",
        }
    )
    env["PATH"] = os.pathsep.join([*bash_support_path(), env.get("PATH", "")])
    return env


def _git(cwd: Path, env: dict[str, str], *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=str(cwd), env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, f"git {' '.join(args)} failed: {result.stderr}"
    return result.stdout.strip()


def _commit(repo: Path, env: dict[str, str], name: str) -> str:
    (repo / name).write_text(name, encoding="utf-8")
    _git(repo, env, "add", name)
    _git(repo, env, "commit", "-q", "--no-verify", "-m", f"add {name}")
    return _git(repo, env, "rev-parse", "HEAD")


@pytest.fixture
def repos(tmp_path: Path):
    """A bare origin and a clone on `main` whose one commit is pushed and tracked."""
    env = _env(tmp_path)
    origin = tmp_path / "origin.git"
    work = tmp_path / "work"
    _git(tmp_path, env, "init", "-q", "--bare", str(origin))
    _git(tmp_path, env, "init", "-q", str(work))
    _git(work, env, "checkout", "-q", "-b", "main")
    _commit(work, env, "first.txt")
    _git(work, env, "remote", "add", "origin", str(origin))
    _git(work, env, "push", "-q", "-u", "origin", "main")
    return work, origin, env


def _verify(cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run([BASH, str(SCRIPT)], cwd=str(cwd), env=env, capture_output=True, text=True, timeout=120)


def _output(result: subprocess.CompletedProcess[str]) -> str:
    return result.stdout + result.stderr


def test_success_when_the_remote_branch_contains_head(repos):
    work, _, env = repos
    result = _verify(work, env)
    assert result.returncode == 0, _output(result)
    assert SUCCESS_LINE in result.stdout
    assert OLD_CLAIM not in _output(result)


def test_success_when_the_remote_is_ahead_of_head(repos):
    """HEAD already on the remote branch counts, even if others pushed after it."""
    work, origin, env = repos
    other = work.parent / "other"
    _git(work.parent, env, "clone", "-q", str(origin), str(other))
    _commit(other, env, "theirs.txt")
    _git(other, env, "push", "-q", "origin", "main")
    result = _verify(work, env)
    assert result.returncode == 0, _output(result)
    assert SUCCESS_LINE in result.stdout


def test_fails_on_unpushed_commits(repos):
    work, _, env = repos
    _commit(work, env, "local-only.txt")
    result = _verify(work, env)
    assert result.returncode == 1, _output(result)
    assert "Unpushed commits" in result.stderr
    assert "add local-only.txt" in result.stderr
    assert SUCCESS_LINE not in result.stdout


def test_fetches_instead_of_trusting_a_stale_tracking_ref(repos):
    """origin/main still points at HEAD locally, but the remote branch was rewritten without it."""
    work, origin, env = repos
    head = _git(work, env, "rev-parse", "HEAD")
    other = work.parent / "other"
    _git(work.parent, env, "clone", "-q", str(origin), str(other))
    _git(other, env, "checkout", "-q", "--orphan", "rewritten")
    _commit(other, env, "rewritten.txt")
    _git(other, env, "push", "-q", "--force", "origin", "rewritten:main")
    assert _git(work, env, "rev-parse", "origin/main") == head  # the local view is stale
    result = _verify(work, env)
    assert result.returncode == 1, _output(result)
    assert SUCCESS_LINE not in result.stdout


def test_fails_on_a_detached_head(repos):
    work, _, env = repos
    _git(work, env, "checkout", "-q", "--detach", "HEAD")
    result = _verify(work, env)
    assert result.returncode == 1, _output(result)
    assert "detached" in result.stderr
    assert SUCCESS_LINE not in result.stdout


def test_fails_without_an_upstream(repos):
    work, _, env = repos
    _git(work, env, "checkout", "-q", "-b", "never-pushed")
    result = _verify(work, env)
    assert result.returncode == 1, _output(result)
    assert "no upstream" in result.stderr
    assert SUCCESS_LINE not in result.stdout


def test_fails_when_the_remote_branch_was_deleted(repos):
    work, _, env = repos
    _git(work, env, "checkout", "-q", "-b", "feature")
    _git(work, env, "push", "-q", "-u", "origin", "feature")
    _git(work, env, "push", "-q", "origin", "--delete", "feature")
    _git(work, env, "branch", "--set-upstream-to=origin/main")  # leave config pointing nowhere useful
    _git(work, env, "config", "branch.feature.merge", "refs/heads/feature")
    result = _verify(work, env)
    assert result.returncode == 1, _output(result)
    assert "fetch" in result.stderr
    assert SUCCESS_LINE not in result.stdout


def test_fails_when_git_fetch_fails(repos):
    work, _, env = repos
    _git(work, env, "remote", "set-url", "origin", str(work.parent / "no-such-remote.git"))
    result = _verify(work, env)
    assert result.returncode == 1, _output(result)
    assert "fetch" in result.stderr
    assert "remote state is unknown" in result.stderr
    assert SUCCESS_LINE not in result.stdout


def test_fails_outside_a_git_repository(tmp_path):
    env = _env(tmp_path)
    plain = tmp_path / "plain"
    plain.mkdir()
    env["GIT_CEILING_DIRECTORIES"] = str(tmp_path)
    result = _verify(plain, env)
    assert result.returncode == 1, _output(result)
    assert "not inside a Git repository" in result.stderr
    assert SUCCESS_LINE not in result.stdout


def test_npm_script_runs_this_file():
    package = (REPO_ROOT / "frontend" / "package.json").read_text(encoding="utf-8")
    assert '"sprint:verify": "sh ../scripts/sprint_verify.sh"' in package
