"""Phase 2: Optional API key auth. Does not change existing behavior when disabled."""
from typing import Optional

from fastapi import Request, HTTPException, status


def get_optional_user_id(request: Request) -> Optional[str]:
    """
    Return user identity when API keys are configured and a valid key is provided.
    Checks X-API-Key header or Authorization: Bearer <key>.
    When api_keys is not set, returns None (auth disabled).
    """
    from app.config import settings
    keys_str = getattr(settings, "api_keys", None)
    if not keys_str or not keys_str.strip():
        return None
    allowed = [k.strip() for k in keys_str.split(",") if k.strip()]
    if not allowed:
        return None
    api_key = request.headers.get("X-API-Key") or ""
    if not api_key and request.headers.get("Authorization", "").startswith("Bearer "):
        api_key = request.headers.get("Authorization", "").replace("Bearer ", "", 1).strip()
    if not api_key:
        return None
    if api_key not in allowed:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
    request.state.user_id = api_key
    return api_key


def require_optional_auth(request: Request) -> Optional[str]:
    """Use as dependency when auth is optional: sets request.state.user_id if valid key, else None."""
    return get_optional_user_id(request)
