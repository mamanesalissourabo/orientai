"""Authentification : inscription, connexion, rotation des sessions, rôles."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from orientai.api.dependencies import AdminDep
from orientai.core.config import Settings
from orientai.core.security import hash_password, verify_password

REFRESH_COOKIE = "orientai_refresh"
ACCOUNT = {"email": "Awa.Issa@Example.com", "password": "motdepasse-solide", "full_name": "Awa"}


async def _register(client: AsyncClient, **overrides: str) -> dict:  # type: ignore[type-arg]
    response = await client.post("/api/v1/auth/register", json=ACCOUNT | overrides)
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


async def _login(client: AsyncClient, password: str = ACCOUNT["password"]):  # type: ignore[no-untyped-def]
    return await client.post(
        "/api/v1/auth/login", json={"email": ACCOUNT["email"], "password": password}
    )


def _use_refresh_cookie(client: AsyncClient, value: str) -> None:
    client.cookies.clear()
    client.cookies.set(REFRESH_COOKIE, value, path="/api/v1/auth")


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_password_hashing() -> None:
    hashed = hash_password("secret-123")
    assert hashed.startswith("$argon2id$")
    assert verify_password("secret-123", hashed)
    assert not verify_password("autre", hashed)
    assert not verify_password("secret-123", None)
    assert not verify_password("secret-123", "pas-un-hash")


async def test_register_normalizes_email_and_defaults_to_bachelier(client: AsyncClient) -> None:
    user = await _register(client)
    assert user["email"] == "awa.issa@example.com"
    assert user["roles"] == ["bachelier"]
    assert "password" not in user and "password_hash" not in user


async def test_register_duplicate_email_conflicts(client: AsyncClient) -> None:
    await _register(client)
    response = await client.post(
        "/api/v1/auth/register", json=ACCOUNT | {"email": "awa.issa@example.com"}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


@pytest.mark.parametrize(
    "overrides",
    [{"password": "court"}, {"email": "pas-un-email"}, {"role": "admin"}],
)
async def test_register_rejects_invalid_input(client: AsyncClient, overrides: dict) -> None:  # type: ignore[type-arg]
    response = await client.post("/api/v1/auth/register", json=ACCOUNT | overrides)
    assert response.status_code == 422


async def test_login_returns_access_token_and_httponly_cookie(client: AsyncClient) -> None:
    await _register(client)
    response = await _login(client)
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    cookie = response.headers["set-cookie"]
    assert REFRESH_COOKIE in cookie and "HttpOnly" in cookie and "Path=/api/v1/auth" in cookie
    assert response.headers["cache-control"] == "no-store"

    me = await client.get("/api/v1/users/me", headers=_bearer(response.json()["access_token"]))
    assert me.status_code == 200
    assert me.json()["full_name"] == "Awa"


async def test_login_errors_do_not_reveal_whether_account_exists(client: AsyncClient) -> None:
    await _register(client)
    wrong_password = await _login(client, password="mauvais-mot-de-passe")
    unknown = await client.post(
        "/api/v1/auth/login", json={"email": "inconnu@example.com", "password": "x" * 10}
    )
    assert wrong_password.status_code == unknown.status_code == 401
    assert wrong_password.json() == unknown.json()


async def test_me_requires_valid_token(client: AsyncClient, settings: Settings) -> None:
    assert (await client.get("/api/v1/users/me")).status_code == 401
    assert (await client.get("/api/v1/users/me", headers=_bearer("abc"))).status_code == 401
    expired = jwt.encode(
        {
            "sub": "00000000-0000-0000-0000-000000000000",
            "type": "access",
            "exp": datetime.now(UTC) - timedelta(minutes=1),
        },
        settings.secret_key.get_secret_value(),
        settings.jwt_algorithm,
    )
    response = await client.get("/api/v1/users/me", headers=_bearer(expired))
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Session expirée"


async def test_refresh_rotates_token_and_detects_reuse(client: AsyncClient) -> None:
    await _register(client)
    await _login(client)
    first = client.cookies[REFRESH_COOKIE]

    rotated = await client.post("/api/v1/auth/refresh")
    assert rotated.status_code == 200
    second = client.cookies[REFRESH_COOKIE]
    assert second != first

    # Rejouer l'ancien jeton (volé) ferme toutes les sessions, y compris la plus récente.
    _use_refresh_cookie(client, first)
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401
    _use_refresh_cookie(client, second)
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401


async def test_logout_revokes_session(client: AsyncClient) -> None:
    await _register(client)
    await _login(client)
    token = client.cookies[REFRESH_COOKIE]
    assert (await client.post("/api/v1/auth/logout")).status_code == 204
    _use_refresh_cookie(client, token)
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401


async def test_refresh_without_cookie(client: AsyncClient) -> None:
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401


async def test_admin_route_forbidden_for_bachelier(app: FastAPI, client: AsyncClient) -> None:
    @app.get("/api/v1/admin-only")
    async def admin_only(user: AdminDep) -> dict[str, str]:
        return {"email": user.email}

    await _register(client)
    token = (await _login(client)).json()["access_token"]
    response = await client.get("/api/v1/admin-only", headers=_bearer(token))
    assert response.status_code == 403


def test_production_refuses_default_secret() -> None:
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(_env_file=None, app_env="production")
    Settings(_env_file=None, app_env="production", secret_key="x" * 40)
