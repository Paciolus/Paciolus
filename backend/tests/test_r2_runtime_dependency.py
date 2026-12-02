"""2026-12-01: export-share storage needs boto3 at runtime.

boto3 was only in scripts/requirements-backup.txt, so the production image
logged "boto3 not installed" on every boot and sharing never reached R2 though
the R2_EXPORTS_* vars were set. Pins it in the backend runtime requirements and
checks the failure is reported as a fault, not as "not configured".
"""

import builtins
import logging
from pathlib import Path

from shared import export_share_storage

REQUIREMENTS = Path(__file__).resolve().parents[1] / "requirements.txt"
VARS = {
    "R2_EXPORTS_BUCKET": "b",
    "R2_EXPORTS_ENDPOINT": "https://r2.example",
    "R2_EXPORTS_ACCESS_KEY_ID": "k",
    "R2_EXPORTS_SECRET_ACCESS_KEY": "s",
}


def test_boto3_is_a_backend_runtime_requirement():
    lines = [ln.split("#")[0].strip().lower() for ln in REQUIREMENTS.read_text(encoding="utf-8").splitlines()]
    assert any(ln.startswith("boto3") for ln in lines)


def _reset(monkeypatch):
    monkeypatch.setattr(export_share_storage, "_s3_client", None)
    monkeypatch.setattr(export_share_storage, "_bucket_name", None)
    monkeypatch.setattr(export_share_storage, "_configured", None)
    monkeypatch.setattr(export_share_storage, "_unavailable_reason", None)


def test_missing_boto3_with_vars_set_is_a_logged_fault(monkeypatch, caplog):
    _reset(monkeypatch)
    import config

    monkeypatch.setattr(config, "_load_optional", lambda name, default="": VARS.get(name, default))
    real_import = builtins.__import__

    def no_boto3(name, *args, **kwargs):
        if name == "boto3" or name.startswith("botocore"):
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_boto3)
    with caplog.at_level(logging.WARNING, logger="shared.export_share_storage"):
        assert export_share_storage.unavailable_reason() == "boto3_missing"
    assert any(r.levelno == logging.ERROR for r in caplog.records)


def test_no_vars_is_not_configured(monkeypatch):
    _reset(monkeypatch)
    import config

    monkeypatch.setattr(config, "_load_optional", lambda name, default="": default)
    assert export_share_storage.unavailable_reason() == "not_configured"
