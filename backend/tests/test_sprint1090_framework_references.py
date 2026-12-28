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


@pytest.mark.parametrize("framework", list(ResolvedFramework))
def test_every_framework_reference_is_registered_with_its_title(framework):
    found = 0
    for tool in _load_yaml(framework)["tools"]:
        for ref in get_tool_content(tool, framework).references:
            found += 1
            assert ref.topic.startswith(standards_registry.get(ref.code).title)
    assert found > 20


def test_registry_codes_are_unique():
    codes = standards_registry.all_codes()
    assert len(codes) == len(set(codes))
