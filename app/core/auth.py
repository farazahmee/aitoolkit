"""Shared X-API-Key auth, scoped per module.

Each module (quiz, poster, email-template) has its own key list, so keys can be
issued/rotated/revoked independently per project. A module with no keys configured
runs with auth disabled (local/dev convenience) - set the relevant *_API_KEYS env
var in staging/production to enforce it.
"""

from typing import Callable, List

from fastapi import Header, HTTPException, status

from app.core.config import get_settings


def _require_api_key_factory(allowed_keys_getter: Callable[[], List[str]]) -> Callable:
    async def _dependency(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
        allowed = allowed_keys_getter()
        if not allowed:
            return
        if not x_api_key or x_api_key not in allowed:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or invalid API key. Provide a valid X-API-Key header.",
            )

    return _dependency


require_quiz_api_key = _require_api_key_factory(lambda: get_settings().quiz_allowed_api_keys)
require_poster_api_key = _require_api_key_factory(lambda: get_settings().poster_allowed_api_keys)
require_email_api_key = _require_api_key_factory(lambda: get_settings().email_allowed_api_keys)
