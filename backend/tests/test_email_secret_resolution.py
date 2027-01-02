"""
Email settings resolve through the secrets chain.

config.py validates the email API key (RESEND_API_KEY) with ``secrets_manager.get_secret`` (environment →
Docker secrets → cloud provider), so email_service must read it the same way. With ``os.getenv`` a key
supplied only as a Docker secret would pass the production startup check and then send no email.
"""

import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def test_resend_key_supplied_only_as_a_docker_secret_reaches_email_service(monkeypatch, tmp_path):
    import email_service
    import secrets_manager

    (tmp_path / "resend_api_key").write_text("re_from-docker-secret\n")
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.setattr(secrets_manager.SecretsManager, "DOCKER_SECRETS_PATH", tmp_path)
    monkeypatch.setattr(secrets_manager.get_secrets_manager(), "_cache", {})

    try:
        reloaded = importlib.reload(email_service)
        assert reloaded.RESEND_API_KEY == "re_from-docker-secret"
    finally:
        monkeypatch.undo()
        secrets_manager.get_secrets_manager()._cache.clear()
        importlib.reload(email_service)
