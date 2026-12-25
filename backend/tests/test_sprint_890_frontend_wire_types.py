"""Sprint 890 (CEO brief 15C, review ST-10): frontend wire types match the published response schemas.

The frontend's response types are written by hand. This cross-language check walks each tool's
top-level TypeScript response interface alongside the OpenAPI schema the backend publishes
(``scripts/openapi-snapshot.json``), following nested interfaces through the schema's ``$ref``s,
and fails when a field exists on one side only. It covers the five promoted JSON tools and the
trial balance account entries whose amount type was wrong.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TYPES = REPO / "frontend" / "src" / "types"
SNAPSHOT = json.loads((REPO / "scripts" / "openapi-snapshot.json").read_text(encoding="utf-8"))
SCHEMAS = SNAPSHOT["components"]["schemas"]

_IFACE = re.compile(r"export interface (\w+)(?: extends [\w, ]+)? \{(.*?)\n\}", re.S)
_PROP = re.compile(r"^\s{2}(\w+)(\??):\s*([^\n;]+)", re.M)


def _interfaces(ts_file: str) -> dict[str, dict[str, str]]:
    text = (TYPES / ts_file).read_text(encoding="utf-8")
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    return {name: {m.group(1): m.group(3).strip() for m in _PROP.finditer(body)} for name, body in _IFACE.findall(text)}


def _ref_name(prop: dict) -> str | None:
    """The component a property points at, through arrays, nullables and dict values."""
    for candidate in (prop, prop.get("items", {}), prop.get("additionalProperties") or {}):
        if isinstance(candidate, dict) and "$ref" in candidate:
            return candidate["$ref"].rsplit("/", 1)[-1]
    for branch in prop.get("anyOf", []):
        name = _ref_name(branch)
        if name:
            return name
    return None


def _schema(name: str) -> dict:
    for key in (name, f"{name}-Output"):
        if key in SCHEMAS:
            return SCHEMAS[key]
    raise KeyError(name)


def _walk(ts: dict[str, dict[str, str]], iface: str, schema_name: str, path: str, seen: set, problems: list) -> None:
    if (iface, schema_name) in seen:
        return
    seen.add((iface, schema_name))
    ts_props = ts[iface]
    schema_props = _schema(schema_name).get("properties", {})
    for missing in sorted(set(schema_props) - set(ts_props)):
        problems.append(f"{path}.{missing}: sent by the backend, not declared in {iface}")
    for extra in sorted(set(ts_props) - set(schema_props)):
        problems.append(f"{path}.{extra}: declared in {iface}, not in the backend schema {schema_name}")
    for prop, ts_type in ts_props.items():
        if prop not in schema_props:
            continue
        inner = re.sub(r"\[\]|\| null|\| undefined|Record<string,\s*|>", " ", ts_type).split()
        nested = next((t for t in inner if t in ts), None)
        ref = _ref_name(schema_props[prop])
        if not (nested and ref):
            continue
        if ts_type.startswith("Record<"):
            # A TS record of X against an object schema with named members, each an X.
            for member, member_schema in _schema(ref).get("properties", {}).items():
                member_ref = _ref_name(member_schema)
                if member_ref:
                    _walk(ts, nested, member_ref, f"{path}.{prop}.{member}", seen, problems)
            continue
        _walk(ts, nested, ref, f"{path}.{prop}", seen, problems)


CASES = [
    ("form1099.ts", "Form1099Response", "Form1099Response"),
    ("bookToTax.ts", "BookToTaxResponse", "BookToTaxResponse"),
    ("cashFlowProjector.ts", "CashFlowForecastResponse", "CashFlowForecastResponse"),
    ("intercompany.ts", "IntercompanyEliminationResponse", "IntercompanyEliminationResponse"),
    ("w2Reconciliation.ts", "W2ReconciliationResponse", "W2ReconciliationResponse"),
    # Sprint 1039 (pre-launch order 36B): the export-share list rows.
    ("exportSharing.ts", "ExportShareInfo", "ExportShareResponse"),
    # Sprint 1080 (pre-launch order 38A): the Team Dashboard's two live endpoints.
    ("adminDashboard.ts", "AdminOverview", "AdminOverviewResponse"),
    ("adminDashboard.ts", "MemberUsage", "UsageByMemberResponse"),
]


@pytest.mark.parametrize(("ts_file", "iface", "schema"), CASES, ids=[c[1] for c in CASES])
def test_promoted_tool_types_match_the_schema(ts_file, iface, schema):
    ts = _interfaces(ts_file)
    problems: list[str] = []
    _walk(ts, iface, schema, iface, set(), problems)
    assert not problems, "\n".join(problems)


def test_trial_balance_account_amounts_are_numbers_on_both_sides():
    account = _schema("TrialBalanceAccountResponse")["properties"]
    for key in ("debit", "credit"):
        assert account[key].get("type") == "number", (key, account[key])
    text = (TYPES / "diagnostic.ts").read_text(encoding="utf-8")
    assert re.search(r"all_accounts\?:\s*Array<\{[^}]*debit:\s*number", text, re.S) or re.search(
        r"debit:\s*number", text
    ), "frontend/src/types/diagnostic.ts should declare account debit/credit as numbers"


# ---------------------------------------------------------------------------
# Sprint 1080 (pre-launch order 38A): the Team Dashboard hook's requests
# ---------------------------------------------------------------------------

DASHBOARD_HOOK = REPO / "frontend" / "src" / "hooks" / "useAdminDashboard.ts"

# Known mismatches that stay. An entry must describe the mismatch exactly: when the feature comes
# back and the names are fixed, the tests below fail until the entry is removed.
_PARKED = "parked, not offered at launch: owner decision 2026-12-23, order 32"
PARKED_QUERY_PARAMS = {
    ("fetchTeamActivity", "/admin/team-activity"): ({"tool", "member"}, _PARKED),
}
PARKED_TYPE_FIELDS = {
    # The route answers 501 while parked, so its row schema is not in the published snapshot; the
    # kept Pydantic model is compared instead.
    # interface: (declared but not sent, sent but not declared, reason)
    "TeamActivity": (
        {"member_email", "timestamp", "record_count"},
        {"organization_id", "user_id", "action_type", "created_at", "user_name"},
        _PARKED,
    ),
}


def _hook_requests(text: str) -> list[tuple[str, str, set[str]]]:
    """(function, /admin path, query parameter names) for each request the hook makes."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"(?m)(?<!:)//[^\n]*", "", text)
    parts = re.split(r"const (\w+) = useCallback\(", text)
    requests = []
    for name, body in zip(parts[1::2], parts[2::2]):
        params = set(re.findall(r"\.(?:append|set)\(\s*['\"](\w+)['\"]", body))
        for path, query in re.findall(r"['\"`](/admin/[\w/-]+)(?:\?([^'\"`]*))?", body):
            requests.append((name, path, params | set(re.findall(r"(\w+)=", query))))
    return requests


def test_dashboard_hook_requests_match_the_api():
    text = DASHBOARD_HOOK.read_text(encoding="utf-8")
    requests = _hook_requests(text)
    # Nothing the hook asks for may escape the parser.
    assert len(requests) == len(re.findall(r"['\"`]/admin/", text)) > 0
    problems = []
    parked_seen = set()
    for function, path, sent in requests:
        operation = SNAPSHOT["paths"].get(path, {}).get("get")
        if operation is None:
            problems.append(f"{function}: GET {path} is not in the API")
            continue
        accepted = {p["name"] for p in operation.get("parameters", []) if p["in"] == "query"}
        unknown = sent - accepted
        if (function, path) in PARKED_QUERY_PARAMS:
            parked_seen.add((function, path))
            expected, reason = PARKED_QUERY_PARAMS[(function, path)]
            if unknown != expected:
                problems.append(
                    f"{function}: the allowlist ({reason}) expects {sorted(expected)} to be ignored by {path}, "
                    f"found {sorted(unknown)}: update or remove the entry"
                )
            continue
        for name in sorted(unknown):
            problems.append(f"{function}: {path} ignores the query parameter {name!r} (accepts {sorted(accepted)})")
    for function, path in sorted(set(PARKED_QUERY_PARAMS) - parked_seen):
        problems.append(f"{function}: {path} is allowlisted but the hook no longer requests it: remove the entry")
    assert not problems, "\n".join(problems)


def test_the_parked_team_activity_type_is_still_the_known_mismatch():
    from shared.organization_schemas import TeamActivityEntryResponse

    declared = set(_interfaces("adminDashboard.ts")["TeamActivity"])
    sent = set(TeamActivityEntryResponse.model_json_schema()["properties"])
    not_sent, not_declared, reason = PARKED_TYPE_FIELDS["TeamActivity"]
    assert (declared - sent, sent - declared) == (not_sent, not_declared), (
        f"TeamActivity changed; its allowlist entry ({reason}) must be updated, or removed once the type matches"
    )
