from tests.helpers import API, create_story, login, register


def delete_account(client, user, password):
    return client.request(
        "DELETE", f"{API}/users/me", json={"password": password}, headers=user["headers"]
    )


async def test_view_account_details(client, alice):
    resp = await client.get(f"{API}/users/me", headers=alice["headers"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == alice["id"] and body["email"] == "alice@example.com"
    assert "password_hash" not in body


async def test_username_modification(client, alice):
    resp = await client.patch(
        f"{API}/users/me/username", json={"username": "alice_new"}, headers=alice["headers"]
    )
    assert resp.status_code == 200
    assert resp.json()["username"] == "alice_new"
    # persisted
    me = await client.get(f"{API}/users/me", headers=alice["headers"])
    assert me.json()["username"] == "alice_new"


async def test_username_conflict_rejected(client, alice, bob):
    resp = await client.patch(
        f"{API}/users/me/username", json={"username": "BOB"}, headers=alice["headers"]
    )
    assert resp.status_code == 409


async def test_invalid_username_rejected(client, alice):
    resp = await client.patch(
        f"{API}/users/me/username", json={"username": "x"}, headers=alice["headers"]
    )
    assert resp.status_code == 422


async def test_username_change_requires_authentication(client):
    resp = await client.patch(f"{API}/users/me/username", json={"username": "hacker"})
    assert resp.status_code == 401


async def test_account_deletion_with_correct_password(client, alice):
    resp = await delete_account(client, alice, alice["password"])
    assert resp.status_code == 204
    # token is revoked and the account no longer exists
    assert (await client.get(f"{API}/users/me", headers=alice["headers"])).status_code == 401
    assert (await login(client)).status_code == 401


async def test_account_deletion_with_incorrect_password(client, alice):
    resp = await delete_account(client, alice, "Wr0ngPassword!")
    assert resp.status_code == 403
    # account and session survive
    assert (await client.get(f"{API}/users/me", headers=alice["headers"])).status_code == 200
    assert (await login(client)).status_code == 200


async def test_account_deletion_revokes_all_sessions(client, alice):
    second = (await login(client)).json()  # a second active session
    await delete_account(client, alice, alice["password"])
    resp = await client.get(f"{API}/users/me", headers={"Authorization": f"Bearer {second['access_token']}"})
    assert resp.status_code == 401
    refresh = await client.post(f"{API}/auth/refresh", json={"refresh_token": second["refresh_token"]})
    assert refresh.status_code == 401


async def test_account_deletion_removes_stories(client, alice, bob):
    story_id = (await create_story(client, alice)).json()["id"]
    other_id = (await create_story(client, bob, title="Bob's story")).json()["id"]
    await delete_account(client, alice, alice["password"])
    assert (await client.get(f"{API}/stories/{story_id}")).status_code == 404
    assert (await client.get(f"{API}/stories/{other_id}")).status_code == 200  # others untouched


async def test_account_deletion_requires_authentication(client):
    resp = await client.request("DELETE", f"{API}/users/me", json={"password": "x"})
    assert resp.status_code == 401
