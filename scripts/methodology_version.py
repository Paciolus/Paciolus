#!/usr/bin/env python3
"""Show, check or record each tool's methodology version (Sprint 1088).

A methodology version is ``<prefix>-r<revision>-<digest>`` (backend/shared/methodology_record.py).
The digest follows the defaults, fixed rules and battery by itself. The revision counts changes in
what the tests do, which only a person can tell from a refactor. When the source of a test's logic
changes, the guard test fails until one of these is run and the file committed:

    python scripts/methodology_version.py                                        # show
    python scripts/methodology_version.py --check                                # exit 1 if unrecorded
    python scripts/methodology_version.py --record TOOL --logic-changed          # revision + 1
    python scripts/methodology_version.py --record TOOL --no-logic-change        # revision stays

Use ``--no-logic-change`` only when every file would still get the same flags, severities and score.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))

from shared import methodology_record as mr
from shared.methodology_specs import SPECS


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--record", choices=sorted(SPECS), metavar="TOOL")
    decision = parser.add_mutually_exclusive_group()
    decision.add_argument("--logic-changed", action="store_true")
    decision.add_argument("--no-logic-change", action="store_true")
    args = parser.parse_args()

    path = mr._REVISIONS_PATH
    data = json.loads(path.read_text(encoding="utf-8"))
    if args.record:
        if not (args.logic_changed or args.no_logic_change):
            parser.error("--record needs --logic-changed or --no-logic-change")
        entry = data.setdefault(args.record, {"revision": 0 if args.logic_changed else 1, "logic_digest": ""})
        if args.logic_changed:
            entry["revision"] += 1
        entry["logic_digest"] = mr.logic_digest(SPECS[args.record])
        path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        mr._revisions.cache_clear()

    stale = 0
    for tool, spec in sorted(SPECS.items()):
        if tool not in data:
            stale += 1
            print(f"{tool}: not recorded")
            continue
        current = data[tool]["logic_digest"] == mr.logic_digest(spec)
        stale += not current
        print(f"{tool}: {mr.methodology_version(spec)}" + ("" if current else "  (logic source changed, not recorded)"))
    return 1 if args.check and stale else 0


if __name__ == "__main__":
    sys.exit(main())
