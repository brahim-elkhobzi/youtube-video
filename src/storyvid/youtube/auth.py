from __future__ import annotations

import logging
from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from storyvid.settings import settings

SCOPES = ["https://www.googleapis.com/auth/youtube"]  # full manage - needed for videos.delete, not just upload


def get_credentials() -> Credentials:
    client_secrets_path = settings.resolved_path(settings.youtube_client_secrets_path)
    token_path = settings.resolved_path(settings.youtube_token_path)

    creds: Credentials | None = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            _save_token(creds, token_path)
            return creds
        except RefreshError:
            # Refresh token itself is expired/revoked (e.g. a 7-day cap on OAuth consent
            # screens still in "Testing" publishing status) - fall through to a fresh
            # interactive login instead of crashing.
            pass

    if not client_secrets_path.exists():
        raise RuntimeError(
            f"YouTube OAuth client secrets not found at {client_secrets_path}. "
            f"Download a Desktop-app OAuth Client ID JSON from Google Cloud Console "
            f"and save it there (see README)."
        )

    flow = InstalledAppFlow.from_client_secrets_file(str(client_secrets_path), SCOPES)
    # google_auth_oauthlib logs the "please visit this URL" message via the logging module at
    # INFO level, which is silent by default - surface it so there's always a visible/copyable
    # link even if the automatic browser launch fails or opens somewhere unnoticed.
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    creds = flow.run_local_server(port=0)
    _save_token(creds, token_path)
    return creds


def _save_token(creds: Credentials, token_path: Path) -> None:
    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(creds.to_json(), encoding="utf-8")
