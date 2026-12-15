import io
import os

from PIL import Image

API = "/api/v1"
PASSWORD = "Str0ngPassw0rd!"


async def register(client, email="alice@example.com", username="alice", password=PASSWORD):
    return await client.post(
        f"{API}/auth/register", json={"email": email, "username": username, "password": password}
    )


async def login(client, email="alice@example.com", password=PASSWORD):
    return await client.post(f"{API}/auth/login", json={"email": email, "password": password})


async def create_user(client, email: str, username: str, password: str = PASSWORD) -> dict:
    """Register + log in. Returns id, credentials and ready-to-use auth headers."""
    reg = await register(client, email, username, password)
    assert reg.status_code == 201, reg.text
    tok = await login(client, email, password)
    assert tok.status_code == 200, tok.text
    return {
        "id": reg.json()["id"],
        "email": email,
        "username": username,
        "password": password,
        "refresh_token": tok.json()["refresh_token"],
        "headers": {"Authorization": f"Bearer {tok.json()['access_token']}"},
    }


def story_payload(**overrides) -> dict:
    payload = {
        "title": "How the Mountain Got Its Name",
        "content": "Long ago, the elders gathered at the foot of the mountain...",
        "tribe": "Kikuyu",
    }
    payload.update(overrides)
    return payload


async def create_story(client, user: dict, **overrides):
    return await client.post(f"{API}/stories", json=story_payload(**overrides), headers=user["headers"])


def make_image_bytes(fmt: str = "PNG", size=(32, 32), noisy: bool = False) -> bytes:
    img = (
        Image.frombytes("RGB", size, os.urandom(size[0] * size[1] * 3))
        if noisy
        else Image.new("RGB", size, (180, 90, 30))
    )
    buf = io.BytesIO()
    img.save(buf, fmt)
    return buf.getvalue()
