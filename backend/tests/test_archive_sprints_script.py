"""``scripts/archive_sprints.sh`` moves completed sprints out of ``tasks/todo.md`` and loses nothing.

Sections it does not archive must stay in todo.md whatever their heading: a queue or a decision list
that vanished would only be noticed when someone looked for it.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "archive_sprints.sh"
SH = shutil.which("sh")
pytestmark = pytest.mark.skipif(SH is None, reason="needs a POSIX shell")

DONE = "".join(f"### Sprint {n}: Thing {n}\n**Status:** COMPLETE\n- [x] did {n}\n\n" for n in (11, 12, 13, 14))
TODO = f"""# Todo

## Hotfixes
- one

## Active Phase
> Plan note.

{DONE}### Prompt queue (added later)
**Status:** IN PROGRESS
- [ ] next prompt

### Sprints 15–19: A combined block
**Status:** COMPLETE
- [x] did 15 to 19

### Sprint 20: Still open
**Status:** IN PROGRESS
> A quoted decision inside a section.
- [ ] open item
"""


def _run(tmp_path: Path, todo: str) -> subprocess.CompletedProcess[str]:
    (tmp_path / "tasks").mkdir(exist_ok=True)
    (tmp_path / "tasks" / "todo.md").write_text(todo, encoding="utf-8", newline="\n")
    return subprocess.run([SH, str(SCRIPT)], cwd=tmp_path, capture_output=True, encoding="utf-8")


@pytest.mark.parametrize("after", ["", "\n## Completed Phases\n- an old era\n"], ids=["last-section", "more-after"])
def test_every_line_ends_up_in_exactly_one_file(tmp_path, after):
    result = _run(tmp_path, TODO + after)
    assert result.returncode == 0, result.stdout + result.stderr

    todo = (tmp_path / "tasks" / "todo.md").read_text(encoding="utf-8")
    archive = (tmp_path / "tasks" / "archive" / "sprints-11-19-details.md").read_text(encoding="utf-8")
    for line in filter(str.strip, (TODO + after).splitlines()):
        if line.startswith("**Status:**"):
            continue
        assert (todo + archive).splitlines().count(line) == 1, line

    assert "### Prompt queue (added later)\n**Status:** IN PROGRESS\n- [ ] next prompt" in todo
    assert "### Sprint 20: Still open\n**Status:** IN PROGRESS\n> A quoted decision" in todo
    assert "### Sprints 15–19: A combined block" in archive
    assert "sprints-11-19-details.md" in todo


def test_below_the_threshold_nothing_changes(tmp_path):
    small = TODO.replace(DONE, "")
    assert _run(tmp_path, small).returncode == 0
    assert (tmp_path / "tasks" / "todo.md").read_text(encoding="utf-8") == small
    assert not (tmp_path / "tasks" / "archive").exists()


def test_an_existing_archive_is_never_overwritten(tmp_path):
    (tmp_path / "tasks" / "archive").mkdir(parents=True)
    kept = tmp_path / "tasks" / "archive" / "sprints-11-19-details.md"
    kept.write_text("older record", encoding="utf-8")
    result = _run(tmp_path, TODO)
    assert result.returncode == 1
    assert kept.read_text(encoding="utf-8") == "older record"
    assert (tmp_path / "tasks" / "todo.md").read_text(encoding="utf-8") == TODO
