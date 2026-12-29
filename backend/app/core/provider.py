"""Supabase Auth REST adapter. All privileged keys and tokens stay on the server."""
import httpx
from fastapi import HTTPException
from app.core.config import settings

class ProviderError(HTTPException):
    """Rejected provider call. Upstream status/code stay server-side for callers to interpret."""
    def __init__(self, status_code, detail, provider_status=None, provider_code=None):
        super().__init__(status_code, detail)
        self.provider_status = provider_status
        self.provider_code = provider_code

def _error_code(response):
    try:
        body = response.json()
    except ValueError:
        return None
    return body.get("error_code") if isinstance(body, dict) else None

def auth_request(method, path, data=None, token=None, admin=False):
    key = settings.SUPABASE_SERVICE_ROLE_KEY if admin else settings.SUPABASE_PUBLISHABLE_KEY
    if not settings.SUPABASE_URL or not key:
        raise HTTPException(503, "Authentication provider is not configured. Contact your administrator.")
    headers = {"apikey": key}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    elif admin and not key.startswith("sb_secret_"):
        # Legacy service_role keys are JWTs. Newer secret keys are accepted only in the apikey header.
        headers["Authorization"] = f"Bearer {key}"
    try:
        response = httpx.request(method, settings.SUPABASE_URL.rstrip("/") + "/auth/v1" + path,
                                headers=headers, json=data, timeout=15)
    except httpx.HTTPError:
        raise HTTPException(503, "Authentication service is temporarily unavailable. Please try again.")
    if response.is_error:
        if response.status_code == 429:
            raise HTTPException(429, "Too many attempts. Please try again later.")
        if response.status_code >= 500:
            raise HTTPException(503, "Authentication service is temporarily unavailable.")
        raise ProviderError(401 if not admin else 400, "Unable to authenticate or complete this account operation.",
                            response.status_code, _error_code(response))
    return response.json() if response.content else {}
