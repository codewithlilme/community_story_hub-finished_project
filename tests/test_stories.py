from datetime import datetime, timedelta, timezone

import pytest

from tests.helpers import API, create_story, story_payload


# ---------------- creation ----------------
async def test_successful_story_creation(client, alice):
    resp = await create_story(client, alice, summary="A short summary")
    assert resp.status_code == 201
    body = resp.json()
    assert body["title"] == "How the Mountain Got Its Name"
    assert body["tribe"] == "Kikuyu" and body["tribe_id"]
    assert body["summary"] == "A short summary"
    assert body["author_id"] == alice["id"]  # taken from the session
    assert body["author_username"] == "alice"
    assert body["image_url"] is None


async def test_story_creation_requires_authentication(client):
    resp = await client.post(f"{API}/stories", json=story_payload())
    assert resp.status_code == 401


@pytest.mark.parametrize("missing", ["title", "content", "tribe"])
async def test_missing_required_fields_rejected(client, alice, missing):
    payload = story_payload()
    del payload[missing]
    resp = await client.post(f"{API}/stories", json=payload, headers=alice["headers"])
    assert resp.status_code == 422


@pytest.mark.parametrize("field", ["title", "content", "tribe"])
async def test_blank_required_fields_rejected(client, alice, field):
    resp = await create_story(client, alice, **{field: "   "})
    assert resp.status_code == 422


async def test_invalid_tribe_rejected(client, alice):
    resp = await create_story(client, alice, tribe="Atlantean")
    assert resp.status_code == 422
    assert "approved" in resp.json()["detail"].lower()


async def test_summary_and_image_are_optional(client, alice):
    resp = await create_story(client, alice)  # no summary, no image
    assert resp.status_code == 201
    assert resp.json()["summary"] is None and resp.json()["image_url"] is None
    blank = await create_story(client, alice, summary="   ")
    assert blank.status_code == 201 and blank.json()["summary"] is None


@pytest.mark.parametrize("field,value", [("author_id", "1" * 24), ("created_at", "2000-01-01T00:00:00Z")])
async def test_client_cannot_supply_server_controlled_fields(client, alice, field, value):
    resp = await create_story(client, alice, **{field: value})
    assert resp.status_code == 422


async def test_story_timestamp_is_server_generated_utc(client, alice):
    before = datetime.now(timezone.utc) - timedelta(seconds=5)
    body = (await create_story(client, alice)).json()
    created = datetime.fromisoformat(body["created_at"].replace("Z", "+00:00"))
    assert created.tzinfo is not None
    assert created.utcoffset() == timedelta(0)
    assert before <= created <= datetime.now(timezone.utc) + timedelta(seconds=5)


# ---------------- retrieval ----------------
async def test_view_single_story_publicly(client, alice):
    story_id = (await create_story(client, alice)).json()["id"]
    resp = await client.get(f"{API}/stories/{story_id}")  # no auth header
    assert resp.status_code == 200 and resp.json()["id"] == story_id


async def test_missing_or_malformed_story_id_returns_404(client):
    assert (await client.get(f"{API}/stories/{'a' * 24}")).status_code == 404
    assert (await client.get(f"{API}/stories/not-an-id")).status_code == 404


async def test_list_and_pagination(client, alice):
    for i in range(5):
        await create_story(client, alice, title=f"Story {i}")

    page1 = (await client.get(f"{API}/stories", params={"page": 1, "page_size": 2})).json()
    assert page1["total"] == 5 and page1["pages"] == 3
    assert page1["page"] == 1 and page1["page_size"] == 2
    assert [s["title"] for s in page1["items"]] == ["Story 4", "Story 3"]  # newest first

    page3 = (await client.get(f"{API}/stories", params={"page": 3, "page_size": 2})).json()
    assert [s["title"] for s in page3["items"]] == ["Story 0"]

    beyond = (await client.get(f"{API}/stories", params={"page": 9, "page_size": 2})).json()
    assert beyond["items"] == [] and beyond["total"] == 5


@pytest.mark.parametrize("params", [{"page": 0}, {"page_size": 0}, {"page_size": 101}])
async def test_invalid_pagination_params_rejected(client, params):
    assert (await client.get(f"{API}/stories", params=params)).status_code == 422


async def test_browse_by_tribe(client, alice):
    await create_story(client, alice, title="Kikuyu tale", tribe="Kikuyu")
    await create_story(client, alice, title="Luo tale", tribe="Luo")
    resp = await client.get(f"{API}/stories", params={"tribe": "luo"})
    assert [s["title"] for s in resp.json()["items"]] == ["Luo tale"]
    assert (await client.get(f"{API}/stories", params={"tribe": "Nope"})).status_code == 404


async def test_browse_by_author(client, alice, bob):
    await create_story(client, alice, title="Alice's story")
    await create_story(client, bob, title="Bob's story")
    resp = await client.get(f"{API}/stories", params={"author_id": bob["id"]})
    assert [s["title"] for s in resp.json()["items"]] == ["Bob's story"]
    assert (await client.get(f"{API}/stories", params={"author_id": "zzz"})).status_code == 404


# ---------------- deletion / ownership ----------------
async def test_author_can_delete_own_story(client, alice):
    story_id = (await create_story(client, alice)).json()["id"]
    resp = await client.delete(f"{API}/stories/{story_id}", headers=alice["headers"])
    assert resp.status_code == 204
    assert (await client.get(f"{API}/stories/{story_id}")).status_code == 404


async def test_owner_can_update_story_and_change_to_approved_tribe(client, alice):
    story_id = (await create_story(client, alice)).json()["id"]
    response = await client.patch(
        f"{API}/stories/{story_id}",
        json={"title": "Updated title", "tribe": "Luo"},
        headers=alice["headers"],
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Updated title" and response.json()["tribe"] == "Luo"


async def test_non_owner_cannot_update_story(client, alice, bob):
    story_id = (await create_story(client, alice)).json()["id"]
    response = await client.patch(
        f"{API}/stories/{story_id}", json={"title": "Not allowed"}, headers=bob["headers"]
    )
    assert response.status_code == 403


async def test_non_author_cannot_delete_story(client, alice, bob):
    story_id = (await create_story(client, alice)).json()["id"]
    resp = await client.delete(f"{API}/stories/{story_id}", headers=bob["headers"])
    assert resp.status_code == 403
    assert (await client.get(f"{API}/stories/{story_id}")).status_code == 200  # still there


async def test_unauthenticated_delete_rejected(client, alice):
    story_id = (await create_story(client, alice)).json()["id"]
    assert (await client.delete(f"{API}/stories/{story_id}")).status_code == 401


async def test_delete_missing_story_returns_404(client, alice):
    resp = await client.delete(f"{API}/stories/{'b' * 24}", headers=alice["headers"])
    assert resp.status_code == 404
    resp = await client.delete(f"{API}/stories/bogus", headers=alice["headers"])
    assert resp.status_code == 404
