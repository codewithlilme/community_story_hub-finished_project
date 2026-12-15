from tests.helpers import API, create_story


async def test_approved_tribe_list_endpoint(client):
    resp = await client.get(f"{API}/tribes")
    assert resp.status_code == 200
    names = [t["name"] for t in resp.json()]
    assert "Kikuyu" in names and "Luo" in names and "Maasai" in names
    assert names == sorted(names, key=str.lower)
    assert all(t["id"] for t in resp.json())


async def test_tribe_matching_is_case_insensitive_and_stored_canonically(client, alice):
    resp = await create_story(client, alice, tribe="  kikuyu ")
    assert resp.status_code == 201
    assert resp.json()["tribe"] == "Kikuyu"


async def test_tribe_detail_and_story_listing(client, alice):
    tribe_list = (await client.get(f"{API}/tribes")).json()
    luo = next(tribe for tribe in tribe_list if tribe["name"] == "Luo")
    detail = await client.get(f"{API}/tribes/{luo['id']}")
    assert detail.status_code == 200 and detail.json()["name"] == "Luo"
    await create_story(client, alice, tribe="Luo")
    stories = await client.get(f"{API}/tribes/{luo['id']}/stories")
    assert stories.status_code == 200 and stories.json()["total"] == 1
