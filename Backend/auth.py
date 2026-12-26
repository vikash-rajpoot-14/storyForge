import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from config import COGNITO_CLIENT_ID, COGNITO_ISSUER

# Cognito signs tokens with a private key and publishes the matching public keys here.
# The client downloads them when first needed and caches them.
jwks = jwt.PyJWKClient(f"{COGNITO_ISSUER}/.well-known/jwks.json")

# Reads the "Authorization: Bearer <token>" header.
bearer = HTTPBearer(auto_error=False)


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Please sign in",
        headers={"WWW-Authenticate": "Bearer"},
    )


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> str:
    """Check the access token and return the user's Cognito ID (sub)."""
    if credentials is None:
        raise unauthorized()

    token = credentials.credentials
    try:
        key = jwks.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            issuer=COGNITO_ISSUER,
            options={"require": ["exp", "iss", "sub"]},
        )
    except jwt.PyJWKClientConnectionError:
        # Our problem, not a bad token: we couldn't download Cognito's keys.
        raise HTTPException(status_code=503, detail="Can't check logins right now")
    except jwt.PyJWTError:
        raise unauthorized()

    # Cognito access tokens have no "aud", so check these two claims ourselves.
    if claims.get("token_use") != "access" or claims.get("client_id") != COGNITO_CLIENT_ID:
        raise unauthorized()

    return claims["sub"]
