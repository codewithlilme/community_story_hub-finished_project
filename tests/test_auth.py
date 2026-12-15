import re
from datetime import datetime, timedelta, timezone

import jwt
import bcrypt
import pytest

from tests.helpers import API, PASSWORD, login, register


async def test_successful_registration(client):
    resp = await register(client)
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "alice@example.com"
    assert body["username"] == "alice"
    assert body["is_email_verified"] is False
    assert "password" not in body and "password_hash" not in body


async def test_password_is_hashed_in_database(client, app):
    await register(client)
    doc = await app.state.db["users"].find_one({"email": "alice@example.com"})
    assert doc["password_hash"] != PASSWORD
    assert doc["password_hash"].startswith("$argon2id$")


async def test_legacy_bcrypt_hash_is_upgraded_after_login(client, app):
    await register(client)
    legacy = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt(rounds=4)).decode()
    await app.state.db["users"].update_one(
        {"email": "alice@example.com"}, {"$set": {"password_hash": legacy}}
    )
    response = await login(client)
    assert response.status_code == 200
    upgraded = await app.state.db["users"].find_one({"email": "alice@example.com"})
    assert upgraded["password_hash"].startswith("$argon2id$")


async def test_duplicate_email_rejected_case_insensitively(client):
    await register(client)
    resp = await register(client, email="ALICE@Example.com", username="someone_else")
    assert resp.status_code == 409
    assert "account already exists" in resp.json()["detail"].lower()


async def test_duplicate_username_rejected_case_insensitively(client):
    await register(client)
    resp = await register(client, email="other@example.com", username="ALICE")
    assert resp.status_code == 409
    assert "username" in resp.json()["detail"].lower()


@pytest.mark.parametrize(
    "overrides",
    [
        {"email": "not-an-email"},
        {"username": "ab"},
        {"username": "bad name!"},
        {"username": "admin"},
        {"password": "short1A"},
        {"password": "alllowercase123"},
    ],
)
async def test_registration_input_validation(client, overrides):
    data = {"email": "alice@example.com", "username": "alice", "password": PASSWORD, **overrides}
    resp = await client.post(f"{API}/auth/register", json=data)
    assert resp.status_code == 422


async def test_successful_login(client):
    await register(client)
    resp = await login(client)
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer" and body["access_token"] and body["refresh_token"]


async def test_username_login(client):
    await register(client)
    response = await client.post(f"{API}/auth/login", json={"username": "ALICE", "password": PASSWORD})
    assert response.status_code == 200 and response.json()["access_token"]


async def test_refresh_rotation_rejects_replay_and_revokes_old_access(client):
    await register(client)
    original = (await login(client)).json()
    refreshed = await client.post(f"{API}/auth/refresh", json={"refresh_token": original["refresh_token"]})
    assert refreshed.status_code == 200
    rotated = refreshed.json()
    assert rotated["refresh_token"] != original["refresh_token"]
    replay = await client.post(f"{API}/auth/refresh", json={"refresh_token": original["refresh_token"]})
    assert replay.status_code == 401
    old_auth = {"Authorization": f"Bearer {original['access_token']}"}
    new_auth = {"Authorization": f"Bearer {rotated['access_token']}"}
    assert (await client.get(f"{API}/users/me", headers=old_auth)).status_code == 401
    assert (await client.get(f"{API}/users/me", headers=new_auth)).status_code == 200


async def test_login_is_case_insensitive_on_email(client):
    await register(client)
    assert (await login(client, email="ALICE@EXAMPLE.COM")).status_code == 200


@pytest.mark.parametrize(
    "email,password",
    [("alice@example.com", "Wr0ngPassword!"), ("nobody@example.com", PASSWORD)],
)
async def test_invalid_credentials(client, email, password):
    await register(client)
    resp = await login(client, email=email, password=password)
    assert resp.status_code == 401
    # Same message for unknown email and wrong password (no account enumeration)
    assert resp.json()["detail"] == "Invalid email or password."


async def test_logout_revokes_token(client, alice):
    assert (await client.get(f"{API}/users/me", headers=alice["headers"])).status_code == 200
    resp = await client.post(f"{API}/auth/logout", headers=alice["headers"])
    assert resp.status_code == 200
    assert (await client.get(f"{API}/users/me", headers=alice["headers"])).status_code == 401
    refresh = await client.post(f"{API}/auth/refresh", json={"refresh_token": alice["refresh_token"]})
    assert refresh.status_code == 401


async def test_protected_endpoint_requires_token(client):
    assert (await client.get(f"{API}/users/me")).status_code == 401
    bad = {"Authorization": "Bearer not.a.token"}
    assert (await client.get(f"{API}/users/me", headers=bad)).status_code == 401


async def test_expired_access_token_rejected(client, app):
    expired = jwt.encode(
        {
            "sub": "0123456789abcdef01234567",
            "jti": "expired-access",
            "sid": "expired-session",
            "type": "access",
            "iat": datetime.now(timezone.utc) - timedelta(hours=2),
            "exp": datetime.now(timezone.utc) - timedelta(hours=1),
        },
        app.state.settings.secret_key,
        algorithm=app.state.settings.jwt_algorithm,
    )
    response = await client.get(f"{API}/users/me", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401


async def test_email_verification_flow(client, app):
    await register(client)
    outbox = app.state.email_sender.outbox
    assert len(outbox) == 1 and outbox[0]["to"] == "alice@example.com"
    token = re.search(r"token=([A-Za-z0-9_\-.]+)", outbox[0]["body"]).group(1)

    resp = await client.post(f"{API}/auth/verify-email", json={"token": token})
    assert resp.status_code == 200
    assert (await client.post(f"{API}/auth/verify-email", json={"token": token})).status_code == 400

    tok = (await login(client)).json()["access_token"]
    me = await client.get(f"{API}/users/me", headers={"Authorization": f"Bearer {tok}"})
    assert me.json()["is_email_verified"] is True


async def test_invalid_verification_token_rejected(client):
    resp = await client.post(f"{API}/auth/verify-email", json={"token": "garbage"})
    assert resp.status_code == 400


async def test_login_blocked_until_verified_when_required(client, app):
    app.state.settings.require_email_verification = True
    await register(client)
    assert (await login(client)).status_code == 403
