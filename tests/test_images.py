import pathlib

from tests.helpers import API, create_story, make_image_bytes


def url(story_id):
    return f"{API}/stories/{story_id}/image"


def png_file(**kw):
    return {"file": ("pic.png", make_image_bytes("PNG", **kw), "image/png")}


async def test_upload_image_to_own_story(client, alice):
    story_id = (await create_story(client, alice)).json()["id"]
    resp = await client.put(url(story_id), files=png_file(), headers=alice["headers"])
    assert resp.status_code == 200
    image_url = resp.json()["image_url"]
    assert image_url.startswith("/media/") and image_url.endswith(".png")

    served = await client.get(image_url)
    assert served.status_code == 200 and served.headers["content-type"] == "image/png"
    # also visible when fetching the story
    assert (await client.get(f"{API}/stories/{story_id}")).json()["image_url"] == image_url


async def test_replace_image_removes_old_file(client, alice):
    story_id = (await create_story(client, alice)).json()["id"]
    first = (await client.put(url(story_id), files=png_file(), headers=alice["headers"])).json()["image_url"]
    jpeg = {"file": ("x.jpg", make_image_bytes("JPEG"), "image/jpeg")}
    second = (await client.put(url(story_id), files=jpeg, headers=alice["headers"])).json()["image_url"]
    assert first != second and second.endswith(".jpg")
    assert (await client.get(first)).status_code == 404
    assert (await client.get(second)).status_code == 200


async def test_remove_image(client, alice):
    story_id = (await create_story(client, alice)).json()["id"]
    image_url = (await client.put(url(story_id), files=png_file(), headers=alice["headers"])).json()["image_url"]
    resp = await client.delete(url(story_id), headers=alice["headers"])
    assert resp.status_code == 200 and resp.json()["image_url"] is None
    assert (await client.get(image_url)).status_code == 404


async def test_other_users_cannot_modify_images(client, alice, bob):
    story_id = (await create_story(client, alice)).json()["id"]
    await client.put(url(story_id), files=png_file(), headers=alice["headers"])
    assert (await client.put(url(story_id), files=png_file(), headers=bob["headers"])).status_code == 403
    assert (await client.delete(url(story_id), headers=bob["headers"])).status_code == 403
    assert (await client.put(url(story_id), files=png_file())).status_code == 401


async def test_upload_to_missing_story_returns_404(client, alice):
    resp = await client.put(url("c" * 24), files=png_file(), headers=alice["headers"])
    assert resp.status_code == 404


async def test_file_extension_alone_is_not_trusted(client, alice):
    story_id = (await create_story(client, alice)).json()["id"]
    fake = {"file": ("evil.png", b"<?php echo 'pwned'; ?>", "image/png")}
    resp = await client.put(url(story_id), files=fake, headers=alice["headers"])
    assert resp.status_code == 415

    # A mismatched declared MIME type is rejected even when the file signature is valid.
    mislabelled = {"file": ("photo.png", make_image_bytes("JPEG"), "image/png")}
    mismatch = await client.put(url(story_id), files=mislabelled, headers=alice["headers"])
    assert mismatch.status_code == 415

    # The filename extension is ignored when MIME and content agree.
    valid = {"file": ("photo.png", make_image_bytes("JPEG"), "image/jpeg")}
    ok = await client.put(url(story_id), files=valid, headers=alice["headers"])
    assert ok.status_code == 200 and ok.json()["image_url"].endswith(".jpg")


async def test_corrupt_image_with_valid_header_rejected(client, alice):
    story_id = (await create_story(client, alice)).json()["id"]
    corrupt = make_image_bytes("PNG", noisy=True)[:60]  # valid signature, truncated body
    resp = await client.put(
        url(story_id), files={"file": ("a.png", corrupt, "image/png")}, headers=alice["headers"]
    )
    assert resp.status_code == 422


async def test_oversized_image_rejected(client, app, alice):
    app.state.settings.max_image_bytes = 1024
    story_id = (await create_story(client, alice)).json()["id"]
    resp = await client.put(
        url(story_id), files=png_file(size=(64, 64), noisy=True), headers=alice["headers"]
    )
    assert resp.status_code == 413


async def test_deleting_story_removes_its_image_file(client, alice):
    story_id = (await create_story(client, alice)).json()["id"]
    image_url = (await client.put(url(story_id), files=png_file(), headers=alice["headers"])).json()["image_url"]
    await client.delete(f"{API}/stories/{story_id}", headers=alice["headers"])
    assert (await client.get(image_url)).status_code == 404
