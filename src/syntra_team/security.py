"""Bearer-token authentication for protected API operations."""
import hmac

from fastapi import HTTPException, Request, status

from .config import settings


async def require_api_token(request: Request) -> str:
    """Fail closed when no server token is configured."""
    expected = settings.api_token.strip()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API access is disabled until SYNTRA_API_TOKEN is configured.",
        )
    supplied = request.headers.get("authorization", "")
    scheme, _, token = supplied.partition(" ")
    if scheme.lower() != "bearer" or not token or not hmac.compare_digest(token, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid bearer token required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return "shared_bearer_token"
