"""Single source of truth for "which modules define ORM models".

WHY THIS EXISTS
---------------
``database.init_db()``, ``migrations/alembic/env.py`` and
``tests/test_alembic_models_parity.py`` all need the same list. Hand-maintained
copies drift, and a module missing from ``init_db()`` means its tables are
missing from ``create_all()``: a new region or a fresh staging environment would
boot healthy and 500 the first time such a table is used (an admin action
logged to ``admin_audit_logs``, a failed payment in ``dunning_episodes``).

HOW THE SET IS DERIVED
----------------------
By convention every ORM module in this package is either ``models.py`` or
``*_model.py`` at the backend root. :func:`model_module_names` globs for
exactly that, so the set grows automatically when a module is added.

A glob is weaker than deriving from the system and stronger than a hand list. The remaining gap — a module
that defines models but does not match the naming convention — is closed by
``tests/test_model_registry.py``, which AST-scans the whole backend for classes inheriting ``Base`` and
asserts the glob found every module that has one. The oldest module is usually the one that breaks a
convention, so the convention alone is not enough to rely on.
"""

from __future__ import annotations

import importlib
from pathlib import Path
from types import ModuleType

BACKEND_ROOT = Path(__file__).resolve().parent

# Modules matching the glob that are not ORM model modules. Empty today; kept
# explicit so an exclusion has to be argued for rather than silently added to
# a pattern.
_NOT_MODEL_MODULES: frozenset[str] = frozenset()


def model_module_names() -> list[str]:
    """Return the sorted import names of every ORM model module."""
    names = {"models"}
    for path in BACKEND_ROOT.glob("*_model.py"):
        names.add(path.stem)
    return sorted(names - _NOT_MODEL_MODULES)


def import_all_models() -> list[ModuleType]:
    """Import every ORM model module so ``Base.metadata`` is complete.

    Call this before ``Base.metadata.create_all()`` or before Alembic
    autogenerate. Returns the imported modules so a caller can assert on the
    count if it wants to.
    """
    return [importlib.import_module(name) for name in model_module_names()]
