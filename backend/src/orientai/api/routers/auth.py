"""Authentification : inscription, connexion, rafraîchissement, déconnexion.

Le jeton d'accès est renvoyé dans le corps (gardé en mémoire par le front) ; le jeton
de rafraîchissement ne circule que dans un cookie httpOnly limité à /api/v1/auth,
inaccessible au JavaScript (protection contre le vol par XSS).
"""

from fastapi import APIRouter, Request, Response, status

from orientai.api.dependencies import AuthServiceDep, SettingsDep
from orientai.core.config import Settings
from orientai.domain.users import IssuedTokens
from orientai.domain.users.schemas import LoginRequest, RegisterRequest, TokenResponse, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE_PATH = "/api/v1/auth"


def _set_refresh_cookie(response: Response, tokens: IssuedTokens, settings: Settings) -> None:
    response.set_cookie(
        settings.refresh_cookie_name,
        tokens.refresh_token,
        expires=tokens.refresh_expires_at,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="strict",
    )


def _token_response(response: Response, tokens: IssuedTokens, settings: Settings) -> TokenResponse:
    _set_refresh_cookie(response, tokens, settings)
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(access_token=tokens.access_token, expires_in=tokens.expires_in)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(data: RegisterRequest, auth: AuthServiceDep) -> UserRead:
    return UserRead.model_validate(await auth.register(data))


@router.post("/login")
async def login(
    data: LoginRequest, response: Response, auth: AuthServiceDep, settings: SettingsDep
) -> TokenResponse:
    return _token_response(response, await auth.login(data), settings)


@router.post("/refresh")
async def refresh(
    request: Request, response: Response, auth: AuthServiceDep, settings: SettingsDep
) -> TokenResponse:
    tokens = await auth.refresh(request.cookies.get(settings.refresh_cookie_name))
    return _token_response(response, tokens, settings)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request, response: Response, auth: AuthServiceDep, settings: SettingsDep
) -> None:
    await auth.logout(request.cookies.get(settings.refresh_cookie_name))
    response.delete_cookie(settings.refresh_cookie_name, path=COOKIE_PATH)
