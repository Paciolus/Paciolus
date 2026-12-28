"""Sprint 1051 (pre-launch order 28, item 26C): scripts/init.sh stops on a failed install and checks versions.

The script ran ``set -e`` without ``pipefail`` and piped each install into ``tail -1``, so a failed
``pip install`` passed as tail's success and the script printed "Backend dependencies installed".
It also printed the detected Python and Node versions without comparing them to the documented
minimums (README.md: Python 3.12+, Node.js 22+).

Each test copies the script into a temporary tree that has the files it checks for, and puts stub
``python3`` / ``node`` / ``npm`` / ``curl`` commands first on PATH. Nothing real is installed or started.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "init.sh"


def _find_bash() -> str | None:
    # On Windows, System32\bash.exe is the WSL launcher, which can't see this tree's paths; prefer Git Bash.
    for candidate in (r"C:\Program Files\Git\bin\bash.exe", shutil.which("bash")):
        if candidate and Path(candidate).exists() and "system32" not in candidate.lower():
            return candidate
    return None


_BASH = _find_bash()
pytestmark = pytest.mark.skipif(_BASH is None, reason="bash not available")


def _stub(bin_dir: Path, name: str, body: str) -> None:
    path = bin_dir / name
    path.write_text("#!/usr/bin/env bash\n" + body + "\n", encoding="utf-8", newline="\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _run(tmp_path: Path, *, py_version: str, py_ok: bool, node_major: int, pip_fails: bool, args=()):
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "backend").mkdir()
    (root / "frontend" / "node_modules").mkdir(parents=True)
    script_text = _SCRIPT.read_text(encoding="utf-8").replace("\r\n", "\n")
    (root / "scripts" / "init.sh").write_text(script_text, encoding="utf-8", newline="\n")
    (root / "backend" / "requirements.txt").write_text("fastapi\n", encoding="utf-8")
    (root / "backend" / ".env").write_text("", encoding="utf-8")
    (root / "frontend" / "package.json").write_text("{}", encoding="utf-8")
    (root / "frontend" / ".env.local").write_text("", encoding="utf-8")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    pip_exit = 1 if pip_fails else 0
    _stub(
        bin_dir,
        "python3",
        f"""case "$1" in
  --version) echo "Python {py_version}" ;;
  -c) exit {0 if py_ok else 1} ;;
  -m) if [[ "$2" == pip ]]; then echo "ERROR: No matching distribution found"; exit {pip_exit}; fi; exit 0 ;;
esac""",
    )
    _stub(
        bin_dir,
        "node",
        f"""case "$1" in
  --version) echo "v{node_major}.1.0" ;;
  -p) echo "{node_major}" ;;
esac""",
    )
    _stub(bin_dir, "npm", 'if [[ "$1" == --version ]]; then echo 10.0.0; fi; exit 0')
    _stub(bin_dir, "curl", "exit 0")
    # If a run gets as far as starting services, the stubs exit at once and stubbed curl ends the readiness loop.

    env = dict(os.environ)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    if os.name == "nt":
        # Git Bash takes a POSIX-style PATH prefix.
        drive, rest = os.path.splitdrive(str(bin_dir))
        env["PATH"] = "/" + drive.rstrip(":").lower() + rest.replace("\\", "/") + ":" + "/usr/bin:/bin"
    return subprocess.run(
        [_BASH, str(root / "scripts" / "init.sh"), *args],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )


def test_failed_pip_install_stops_the_script(tmp_path):
    result = _run(tmp_path, py_version="3.12.4", py_ok=True, node_major=22, pip_fails=True)
    assert result.returncode != 0, result.stdout
    assert "Backend dependencies installed" not in result.stdout
    assert "Starting backend" not in result.stdout


def test_python_below_minimum_fails_the_check(tmp_path):
    result = _run(tmp_path, py_version="3.10.12", py_ok=False, node_major=22, pip_fails=False, args=["--check-only"])
    assert result.returncode == 1, result.stdout
    assert "Python 3.10.12 is below the minimum" in result.stdout


def test_node_below_minimum_fails_the_check(tmp_path):
    result = _run(tmp_path, py_version="3.12.4", py_ok=True, node_major=20, pip_fails=False, args=["--check-only"])
    assert result.returncode == 1, result.stdout
    assert "Node.js v20.1.0 is below the minimum" in result.stdout


def test_supported_versions_pass_the_check(tmp_path):
    result = _run(tmp_path, py_version="3.12.4", py_ok=True, node_major=22, pip_fails=False, args=["--check-only"])
    assert result.returncode == 0, result.stdout + result.stderr
    assert "[PASS]" in result.stdout and "Python 3.12.4" in result.stdout and "Node.js v22.1.0" in result.stdout
