"""Sprint 1052 (pre-launch order 28, item 26D): dependency-audit exceptions are complete and not expired.

dependency-compliance.yml ignored CVE-2026-3219 (pip, GHSA-58qw-9mgm-455v) with a review date of
2026-05-22. pip 26.1 fixed it; the exception stayed seven months past its date because nothing checked.
The exception is gone, the audit environment upgrades to a patched pip, and
``scripts/check_audit_exceptions.py`` fails on any ``--ignore-vuln`` without an advisory identifier,
a reason, an owner or an unexpired review date. Fixture dates are relative to today.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "check_audit_exceptions.py"
WORKFLOWS = REPO_ROOT / ".github" / "workflows"


def _load():
    spec = importlib.util.spec_from_file_location("check_audit_exceptions", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = _load()
TODAY = dt.datetime.now(dt.timezone.utc).date()
FUTURE = TODAY + dt.timedelta(days=30)
PAST = TODAY - dt.timedelta(days=1)

REASON = "Not reachable here: nothing in the app calls the affected function, and uploads never decode that format."


def _workflow(comment: str, flags: str = "--ignore-vuln CVE-2026-0001") -> str:
    body = "\n".join(f"        # {line}" for line in comment.splitlines())
    return f"""jobs:
  audit:
    steps:
      - name: Install
        run: pip install pip-audit
      - name: CVE audit
{body}
        run: bash scripts/pip_audit_gate.sh --mode blocking -- {flags}
"""


def _problems(text: str) -> list[str]:
    return checker.check_text(text, "wf.yml", TODAY)


def test_a_complete_unexpired_exception_passes():
    assert _problems(_workflow(f"CVE-2026-0001 (somepkg <=1.0): {REASON} Owner: ops. Revisit: {FUTURE}.")) == []


def test_an_entry_spread_over_several_comment_lines_passes():
    text = _workflow(f"CVE-2026-0001 / GHSA-rr9w-vmjp-9cg9 (somepkg):\n{REASON}\nOwner: ops. Revisit: {FUTURE}.")
    assert _problems(text) == []


def test_an_expired_review_date_fails():
    problems = _problems(_workflow(f"CVE-2026-0001: {REASON} Owner: ops. Revisit: {PAST}."))
    assert len(problems) == 1 and "has passed" in problems[0]


def test_a_review_date_of_today_still_passes():
    assert _problems(_workflow(f"CVE-2026-0001: {REASON} Owner: ops. Revisit: {TODAY}.")) == []


def test_a_missing_owner_fails():
    problems = _problems(_workflow(f"CVE-2026-0001: {REASON} Revisit: {FUTURE}."))
    assert any("Owner" in p for p in problems)


def test_a_missing_review_date_fails():
    problems = _problems(_workflow(f"CVE-2026-0001: {REASON} Owner: ops."))
    assert any("Revisit" in p for p in problems)


def test_a_missing_reason_fails():
    problems = _problems(_workflow(f"CVE-2026-0001. Owner: ops. Revisit: {FUTURE}."))
    assert any("no reason" in p for p in problems)


def test_an_exception_no_comment_names_fails():
    problems = _problems(_workflow(f"CVE-2026-9999: {REASON} Owner: ops. Revisit: {FUTURE}."))
    assert any("no comment in this step names" in p for p in problems)


def test_an_identifier_that_is_not_an_advisory_fails():
    text = _workflow(f"pip-thing: {REASON} Owner: ops. Revisit: {FUTURE}.", flags="--ignore-vuln pip-thing")
    assert any("not a CVE, GHSA or PYSEC" in p for p in _problems(text))


def test_an_entry_in_another_step_does_not_count():
    text = f"""jobs:
  audit:
    steps:
      - name: Install
        # CVE-2026-0001: {REASON} Owner: ops. Revisit: {FUTURE}.
        run: pip install pip-audit
      - name: CVE audit
        run: bash scripts/pip_audit_gate.sh -- --ignore-vuln CVE-2026-0001
"""
    assert any("no comment in this step names" in p for p in _problems(text))


def test_each_of_several_exceptions_is_checked():
    text = _workflow(
        f"CVE-2026-0001: {REASON} Owner: ops. Revisit: {FUTURE}.\nCVE-2026-0002: {REASON} Owner: ops. Revisit: {PAST}.",
        flags="--ignore-vuln CVE-2026-0001 --ignore-vuln CVE-2026-0002",
    )
    problems = _problems(text)
    assert len(problems) == 1 and "CVE-2026-0002" in problems[0]


def test_the_command_line_exits_1_on_a_problem_and_0_when_clean(tmp_path):
    (tmp_path / "bad.yml").write_text(
        _workflow(f"CVE-2026-0001: {REASON} Owner: ops. Revisit: {PAST}."), encoding="utf-8"
    )
    bad = subprocess.run([sys.executable, str(SCRIPT), "--workflows", str(tmp_path)], capture_output=True, text=True)
    assert bad.returncode == 1 and "has passed" in bad.stdout
    (tmp_path / "bad.yml").write_text(
        _workflow(f"CVE-2026-0001: {REASON} Owner: ops. Revisit: {FUTURE}."), encoding="utf-8"
    )
    good = subprocess.run([sys.executable, str(SCRIPT), "--workflows", str(tmp_path)], capture_output=True, text=True)
    assert good.returncode == 0, good.stdout


def test_the_expired_pip_exception_is_gone():
    for path in WORKFLOWS.glob("*.yml"):
        runs = [line for line in path.read_text(encoding="utf-8").splitlines() if not line.strip().startswith("#")]
        assert not any("CVE-2026-3219" in line for line in runs), f"{path.name} still ignores CVE-2026-3219"


def test_the_audit_environment_uses_a_patched_pip():
    text = (WORKFLOWS / "dependency-compliance.yml").read_text(encoding="utf-8")
    assert 'pip install --upgrade "pip>=26.1"' in text


def test_the_dependency_compliance_workflow_runs_the_check():
    text = (WORKFLOWS / "dependency-compliance.yml").read_text(encoding="utf-8")
    assert "python scripts/check_audit_exceptions.py" in text
