"""Sprint 1090 (pre-launch order 22): the Authoritative References tables cite only registered standards.

The tables' text lives in shared/authoritative_language/*.yml and is chosen at export by reporting
framework, so it is not part of a run's methodology record. Each citation must be in
standards_registry.py with the same title.
"""

from __future__ import annotations

import pytest

import standards_registry
from shared.framework_resolution import ResolvedFramework
from shared.scope_methodology import _load_yaml, get_tool_content

# Registered before these tables were, under a fuller title. Which wording is right is the owner's
# call (order 22 report, citation conflicts); a new difference fails.
KNOWN_TITLE_DIFFERENCES = {
    ("ISA 315", "Identifying and Assessing Risks of Material Misstatement"),
    ("ISA 330", "Auditor's Responses to Assessed Risks"),
    ("ISA 500", "Audit Evidence — Data Reliability"),
    ("AU-C 330", "Performing Audit Procedures in Response to Assessed Risks"),
}


def _code(body: str, reference: str) -> str:
    if body == "GASB":
        return f"GASB {reference}"
    return reference.replace("AU-C Section ", "AU-C ").replace("AU-C § ", "AU-C ")


@pytest.mark.parametrize("framework", list(ResolvedFramework))
def test_every_framework_reference_is_registered_with_its_title(framework):
    found = 0
    differences = set()
    for tool in _load_yaml(framework)["tools"]:
        for ref in get_tool_content(tool, framework).references:
            found += 1
            standard = standards_registry.get(_code(ref.body, ref.reference))
            if standard.title != ref.topic:
                differences.add((standard.code, ref.topic))
    assert found > 20
    assert differences <= KNOWN_TITLE_DIFFERENCES


def test_registry_codes_are_unique():
    codes = standards_registry.all_codes()
    assert len(codes) == len(set(codes))
