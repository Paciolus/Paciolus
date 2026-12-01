"""
Cloudflare R2 storage backend for ExportShare blobs — Sprint 611.

Moves the up-to-50 MB cached-export bytes out of Neon Postgres and into the
``paciolus-exports`` R2 bucket so that shared exports stop bloating the
primary DB + backups (Neon Launch tier cap = 10 GB).

Client is S3-compatible (boto3) pointed at the R2 endpoint.  Returns
``is_configured() == False`` when the four ``R2_EXPORTS_*`` env vars are
absent, in which case callers fall back to the in-row ``export_data``
blob column (dev / test mode).  Production has all four set as of
2026-04-23 per the R2 provisioning recorded in ``ceo-actions.md``.

ZERO-STORAGE NOTE: the objects stored here are rendered export artifacts
(PDF / XLSX / CSV cached outputs), not source financial data.  TTL is
enforced by both the share expiry cleanup job (24-48h) and the R2-side
delete on revoke/expire.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)

_s3_client: Any = None
_bucket_name: str | None = None
_configured: bool | None = None
# Why the client is unavailable: "not_configured" (no R2_EXPORTS_* vars — fine
# in development), or a fault: "boto3_missing", "client_init_failed".
_unavailable_reason: str | None = None


def _get_client() -> Any:
    """Lazy-load the R2 S3 client.

    Returns ``None`` when R2 is not configured so callers can fall back
    to the legacy inline blob path without raising.
    """
    global _s3_client, _bucket_name, _configured, _unavailable_reason

    if _configured is False:
        return None
    if _s3_client is not None:
        return _s3_client

    from config import _load_optional

    bucket = _load_optional("R2_EXPORTS_BUCKET", "")
    endpoint = _load_optional("R2_EXPORTS_ENDPOINT", "")
    access_key = _load_optional("R2_EXPORTS_ACCESS_KEY_ID", "")
    secret_key = _load_optional("R2_EXPORTS_SECRET_ACCESS_KEY", "")

    if not (bucket and endpoint and access_key and secret_key):
        _configured = False
        _unavailable_reason = "not_configured"
        logger.info(
            "R2 export-share storage not configured — falling back to inline blob column",
        )
        return None

    try:
        import boto3
        from botocore.config import Config as BotoConfig
    except ImportError:
        _configured = False
        _unavailable_reason = "boto3_missing"
        # ERROR (not WARNING) so Sentry records it: the vars are set, so this
        # is a broken deploy, not a development setup.
        logger.error("boto3 not installed — R2 export-share storage unavailable")
        return None

    try:
        _s3_client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            # R2 ignores region but boto3 requires one; 'auto' is R2-canonical.
            region_name="auto",
            config=BotoConfig(
                signature_version="s3v4",
                retries={"max_attempts": 3, "mode": "standard"},
            ),
        )
        _bucket_name = bucket
        _configured = True
        logger.info("R2 export-share storage initialized: bucket=%s", bucket)
        return _s3_client
    except Exception as exc:
        _configured = False
        _unavailable_reason = "client_init_failed"
        logger.error(
            "Failed to initialize R2 export-share client: %s",
            type(exc).__name__,
        )
        return None


def unavailable_reason() -> str | None:
    """Why the client is unavailable, or None when it is usable (2026-12-01)."""
    _get_client()
    return _unavailable_reason


def is_configured() -> bool:
    """True when the R2 client can be used for reads/writes."""
    return _get_client() is not None


SHARE_PREFIX = "shares/"


def object_key_for(share_token_hash: str) -> str:
    """Build the bucket object key from the SHA-256 share-token hash.

    The hash is already a high-entropy 64-char hex string, so no extra
    salt is needed. Every shared file lives under ``shares/`` — the prefix a
    bucket lifecycle rule targets as the retention backstop, and the prefix
    the reconciliation pass lists (Sprint 880). Public so the route can write
    the pending row, key included, before the upload.
    """
    return f"{SHARE_PREFIX}{share_token_hash}"


def list_objects(prefix: str = SHARE_PREFIX) -> list[tuple[str, datetime]] | None:
    """List ``(key, last_modified)`` for every object under ``prefix``.

    Sprint 880 (DH-09): used by the reconciliation pass to find stored files no
    share row points at. Returns ``None`` when R2 is not configured or the
    listing failed — never a partial list, which would read as "these are all
    the files" to a caller deciding what to keep.
    """
    client = _get_client()
    if client is None or _bucket_name is None:
        return None
    found: list[tuple[str, datetime]] = []
    try:
        paginator = client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=_bucket_name, Prefix=prefix):
            for obj in page.get("Contents", []) or []:
                found.append((str(obj["Key"]), obj["LastModified"]))
    except Exception as exc:
        logger.warning("R2 export-share list failed: err=%s", type(exc).__name__)
        return None
    return found


def upload(share_token_hash: str, data: bytes, content_type: str) -> str | None:
    """Upload export bytes to R2 and return the object key.

    Returns ``None`` when R2 is not configured; the caller is expected
    to fall back to the inline blob path.  Raises on transport errors
    so the caller can 503 out instead of silently losing data.
    """
    client = _get_client()
    if client is None or _bucket_name is None:
        return None

    key = object_key_for(share_token_hash)
    client.put_object(
        Bucket=_bucket_name,
        Key=key,
        Body=data,
        ContentType=content_type,
    )
    return key


def download(object_key: str) -> bytes | None:
    """Fetch export bytes from R2 by object key.

    Returns ``None`` when R2 is not configured OR the object is missing.
    The route path distinguishes the two by short-circuiting on
    ``is_configured()`` before calling.
    """
    client = _get_client()
    if client is None or _bucket_name is None:
        return None

    try:
        response = client.get_object(Bucket=_bucket_name, Key=object_key)
        return bytes(response["Body"].read())
    except Exception as exc:
        logger.warning(
            "R2 export-share download failed: key=%s err=%s",
            object_key,
            type(exc).__name__,
        )
        return None


def delete(object_key: str) -> bool:
    """Best-effort delete of an R2 object.

    Returns False when R2 is not configured or the DELETE errored. Deleting a
    key that is already gone succeeds (S3 semantics). Sprint 840: the cleanup
    scheduler keeps the DB row on False and retries on its next pass, so the
    row is never dropped while its object may still be in the bucket. A
    bucket lifecycle rule (CEO console) is the backstop.
    """
    client = _get_client()
    if client is None or _bucket_name is None:
        return False

    try:
        client.delete_object(Bucket=_bucket_name, Key=object_key)
        return True
    except Exception as exc:
        logger.warning(
            "R2 export-share delete failed: key=%s err=%s",
            object_key,
            type(exc).__name__,
        )
        return False


def _reset_for_tests() -> None:
    """Reset lazy-init cache; intended for tests that patch env vars."""
    global _s3_client, _bucket_name, _configured, _unavailable_reason
    _s3_client = None
    _bucket_name = None
    _configured = None
