"""Pure protocol tests for ToqueCompanionClient (no Home Assistant dependency)."""

from __future__ import annotations

import asyncio

import aiohttp
import pytest

from custom_components.toque_companion.api import (
    CompanionApiError,
    CompanionAuthError,
    CompanionConnectionError,
    CompanionProofError,
    CompanionUnsupportedProtocolError,
    ToqueCompanionClient,
    normalize_host,
    parse_pairing_qr,
)
from tests.fake_companion import FakeCompanionServer


@pytest.fixture
async def server(socket_enabled):
    srv = FakeCompanionServer()
    await srv.start()
    try:
        yield srv
    finally:
        await srv.stop()


@pytest.fixture
async def session():
    async with aiohttp.ClientSession() as s:
        yield s


def test_parse_pairing_qr_valid_and_invalid() -> None:
    qr = "toque://pair?v=1&h=192.168.3.140&p=8088&s=0123456789abcdef0123456789abcdef&r=a1b2c3d4e5f6&n=Mon%20Robot"
    parsed = parse_pairing_qr(qr)
    assert parsed is not None
    assert parsed.host == "192.168.3.140"
    assert parsed.port == 8088
    assert parsed.secret == "0123456789abcdef0123456789abcdef"
    assert parsed.robot_id == "a1b2c3d4e5f6"
    assert parsed.name == "Mon Robot"

    assert parse_pairing_qr("https://example.com") is None
    assert parse_pairing_qr("toque://pair?v=1&h=not-an-ip&p=8088&s=0123456789abcdef0123456789abcdef&r=a1b2c3d4e5f6") is None
    assert parse_pairing_qr("toque://pair?v=1&h=192.168.1.1&p=8088&s=short&r=a1b2c3d4e5f6") is None


def test_normalize_host_rejects_dns() -> None:
    assert normalize_host("192.168.3.140") == "192.168.3.140"
    assert normalize_host("localhost") == "127.0.0.1"
    with pytest.raises(ValueError):
        normalize_host("robot.local")


async def test_pair_with_code_prove_and_state(
    server: FakeCompanionServer, session: aiohttp.ClientSession
) -> None:
    code, _ = server.open_pairing("123456")
    client = ToqueCompanionClient(session, server.host, server.port)

    hello = await client.hello()
    assert hello["service"] == "toque-companion"
    assert hello["pairing"] is True

    reply = await client.pair_with_code(code)
    assert len(reply["token"]) == 64
    assert client.phone_id == reply["phone"]["id"]
    assert client.robot_id == server.robot_id
    assert not client.is_proven

    # First authenticated call must prove robot first, then send bearer token
    state = await client.get_state()
    assert client.is_proven
    assert state["revision"] == 1
    assert state["robot"]["id"] == server.robot_id


async def test_pair_with_qr_and_mismatch(
    server: FakeCompanionServer, session: aiohttp.ClientSession
) -> None:
    server.open_pairing()
    payload = parse_pairing_qr(server.qr_text())
    assert payload is not None

    client = ToqueCompanionClient(session, payload.host, payload.port)
    reply = await client.pair_with_secret(payload.secret, expected_robot_id=payload.robot_id)
    assert reply["phone"]["method"] == "qr"

    # Mismatched robot_id must reject and clear credentials
    server.open_pairing()
    payload2 = parse_pairing_qr(server.qr_text())
    assert payload2 is not None
    client2 = ToqueCompanionClient(session, payload2.host, payload2.port)
    with pytest.raises(CompanionProofError):
        await client2.pair_with_secret(payload2.secret, expected_robot_id="ffffffffffff")
    assert client2.token is None


async def test_pairing_error_cases(
    server: FakeCompanionServer, session: aiohttp.ClientSession
) -> None:
    client = ToqueCompanionClient(session, server.host, server.port)

    # Closed pairing
    with pytest.raises(CompanionApiError) as err:
        await client.pair_with_code("111111")
    assert err.value.code == "pairing_closed"

    # Expired code
    server.open_pairing("222222")
    server.pairing_expired = True
    with pytest.raises(CompanionApiError) as err:
        await client.pair_with_code("222222")
    assert err.value.code == "code_expired"

    # 5 wrong attempts lock the code
    server.open_pairing("333333")
    for attempt in range(4):
        with pytest.raises(CompanionApiError) as err:
            await client.pair_with_code("000000")
        assert err.value.code == "wrong_code", f"attempt {attempt}"
    with pytest.raises(CompanionApiError) as err:
        await client.pair_with_code("000000")
    assert err.value.code == "code_dead"


async def test_false_proof_never_sends_bearer_token(
    server: FakeCompanionServer, session: aiohttp.ClientSession
) -> None:
    token, phone_id = server.add_paired_client()
    server.corrupt_proof = True
    client = ToqueCompanionClient(
        session, server.host, server.port, token=token, phone_id=phone_id, robot_id=server.robot_id
    )

    with pytest.raises(CompanionProofError):
        await client.get_state()

    # Critical security guarantee: Authorization header was NEVER sent on any request
    assert server.seen_auth_headers == []
    assert not client.is_proven


async def test_long_poll_wakes_on_revision_change_and_handles_reset(
    server: FakeCompanionServer, session: aiohttp.ClientSession
) -> None:
    token, phone_id = server.add_paired_client()
    client = ToqueCompanionClient(
        session, server.host, server.port, token=token, phone_id=phone_id, robot_id=server.robot_id
    )
    state1 = await client.get_state()
    assert state1["revision"] == 1

    async def _bump_soon() -> None:
        await asyncio.sleep(0.15)
        server.machine["weightG"] = 350
        server.bump_revision()

    bumper = asyncio.create_task(_bump_soon())
    state2 = await client.get_state(since=1, wait=5, replace=True)
    await bumper
    assert state2["revision"] == 2
    assert state2["machine"]["weightG"] == 350

    # Simulate robot restart where revision resets back to 1 (< since=2): must return immediately
    server.bump_revision(new_revision=1)
    state3 = await client.get_state(since=2, wait=5, replace=True)
    assert state3["revision"] == 1


async def test_actions_refusal_timeout_and_disallowed(
    server: FakeCompanionServer, session: aiohttp.ClientSession
) -> None:
    token, phone_id = server.add_paired_client()
    client = ToqueCompanionClient(
        session, server.host, server.port, token=token, phone_id=phone_id, robot_id=server.robot_id
    )

    # Disallowed/parameterized actions are blocked by machine_action before touching HTTP
    for forbidden in ("start", "adjust", "turbo"):
        with pytest.raises(ValueError):
            await client.machine_action(forbidden)
    assert server.action_calls == []

    # Allowed tare succeeds
    res = await client.tare()
    assert res["ok"] is True
    assert server.machine["weightG"] == 0

    # Refused pause (409) does not retry
    with pytest.raises(CompanionApiError) as err:
        await client.pause()
    assert err.value.status == 409
    assert err.value.code == "nothing_running"

    # 504 no_answer raises without retrying
    server.action_calls.clear()
    server.action_override["stop"] = (504, "no_answer", "Pas de confirmation")
    with pytest.raises(CompanionApiError) as err:
        await client.stop()
    assert err.value.is_timeout_or_no_answer
    assert server.action_calls == ["stop"]


async def test_extended_controls_rename_and_robot_read_only(
    server: FakeCompanionServer, session: aiohttp.ClientSession
) -> None:
    token, phone_id = server.add_paired_client()
    client = ToqueCompanionClient(
        session, server.host, server.port, token=token, phone_id=phone_id, robot_id=server.robot_id
    )

    # Rename client on Toque 0.12.0+
    renamed = await client.rename_me("Home Assistant")
    assert renamed["name"] == "Home Assistant"
    assert renamed["label"] == "Home Assistant"

    # Start manual cooking, pause, resume, adjust, stop, clear
    await client.start_manual_cooking(seconds=120, temp_c=60, speed=2, reverse=False, accessory="whisk")
    assert server.job is not None and server.job["accessory"] == "WHISK"
    await client.pause()
    assert server.job["state"] == "PAUSED"
    await client.resume()
    assert server.job["state"] == "RUNNING"
    await client.adjust_cooking(speed=3, add_seconds=60)
    assert server.job["speed"] == 3 and server.job["totalMs"] == 180_000
    await client.stop()
    await client.clear_finished()
    assert server.job is None

    # Waiting recipe & appearance & stop_recipe
    await client.send_recipe("perso-soupe")
    assert server.waiting is not None and server.waiting["recipeId"] == "perso-soupe"
    await client.remove_waiting_recipe()
    assert server.waiting is None
    await client.set_appearance(accent="#4FC3F7", theme="light")
    assert server.robot_accent == "#4FC3F7" and server.robot_theme == "light"
    server.session = {"recipeId": "r1", "title": "Soup", "stepCount": 1, "current": 0, "steps": []}
    server.can["stopRecipe"] = {"allowed": True, "code": "", "reason": ""}
    await client.stop_recipe()
    assert server.session is None

    # Robot-side read-only: GET + rename_me + forget still work; commands return 403 read_only
    server.phones[phone_id].read_only = True
    state = await client.get_state()
    assert state["me"]["readOnly"] is True
    assert (await client.rename_me("HA ReadOnly"))["readOnly"] is True

    with pytest.raises(CompanionApiError) as err:
        await client.tare()
    assert err.value.is_read_only

    with pytest.raises(CompanionApiError) as err:
        await client.send_recipe("perso-soupe")
    assert err.value.is_read_only

    await client.forget()
    assert phone_id not in server.phones


async def test_revoked_and_forget(
    server: FakeCompanionServer, session: aiohttp.ClientSession
) -> None:
    token, phone_id = server.add_paired_client()
    client = ToqueCompanionClient(
        session, server.host, server.port, token=token, phone_id=phone_id, robot_id=server.robot_id
    )
    await client.get_state()
    assert client.is_proven

    # Remove phone on robot while client still has cached proof -> 401 unauthorized
    server.phones.pop(phone_id)
    with pytest.raises(CompanionAuthError) as err:
        await client.get_state()
    assert err.value.unauthorized
    assert not client.is_proven

    # Re-add and verify forget() removes phone cleanly
    token2, phone_id2 = server.add_paired_client()
    client2 = ToqueCompanionClient(
        session, server.host, server.port, token=token2, phone_id=phone_id2, robot_id=server.robot_id
    )
    await client2.forget()
    assert phone_id2 not in server.phones
    assert client2.token is None


async def test_unsupported_service(
    server: FakeCompanionServer, session: aiohttp.ClientSession
) -> None:
    server.service = "something-else"
    client = ToqueCompanionClient(session, server.host, server.port)
    with pytest.raises(CompanionUnsupportedProtocolError):
        await client.hello()


async def test_skip_preheat_and_if_idle_waiting(
    server: FakeCompanionServer, session: aiohttp.ClientSession
) -> None:
    token, phone_id = server.add_paired_client()
    client = ToqueCompanionClient(
        session, server.host, server.port, token=token, phone_id=phone_id, robot_id=server.robot_id
    )

    # Refused when not preheating
    with pytest.raises(CompanionApiError) as err:
        await client.skip_preheat()
    assert err.value.status == 409
    assert err.value.code == "no_preheat"

    # Succeeds while preheating
    server.job = {
        "kind": "STEAM",
        "kindLabel": "Vapeur",
        "label": "Cuisson vapeur",
        "state": "RUNNING",
        "counting": False,
        "preheating": True,
        "endReason": "",
        "phaseIndex": 0,
        "phaseCount": 1,
        "elapsedMs": 0,
        "totalMs": 900_000,
        "remainingMs": 900_000,
        "speed": 0,
        "tempLevel": 5,
        "tempC": 120,
        "reverse": False,
        "accessory": "BLADE",
        "hotBlendConfirmed": False,
        "startedAt": server.server_time_ms,
        "waitingStop": False,
        "pause": None,
    }
    server.can["skipPreheat"] = {"allowed": True, "code": "", "reason": ""}
    res = await client.skip_preheat()
    assert res["ok"] is True
    assert server.job["preheating"] is False
    assert server.job["counting"] is True

    # 504 no_answer does not retry skip-preheat
    server.action_calls.clear()
    server.action_override["skip-preheat"] = (504, "no_answer", "Pas de confirmation")
    with pytest.raises(CompanionApiError) as err:
        await client.skip_preheat()
    assert err.value.is_timeout_or_no_answer
    assert server.action_calls == ["skip-preheat"]
    server.action_override.clear()

    # send_recipe(only_if_idle=True): 409 when busy, succeeds when idle, 404 on older robot
    with pytest.raises(CompanionApiError) as err:
        await client.send_recipe("perso-soup", only_if_idle=True)
    assert err.value.status == 409
    assert err.value.code == "waiting_conflict"

    server.job = None
    assert (await client.send_recipe("perso-soup", only_if_idle=True))["ok"] is True
    assert server.waiting is not None and server.waiting["recipeId"] == "perso-soup"

    with pytest.raises(CompanionApiError) as err:
        await client.send_recipe("perso-other", only_if_idle=True)
    assert err.value.status == 409
    assert err.value.code == "waiting_conflict"
    assert server.waiting["recipeId"] == "perso-soup"

    server.waiting = None
    server.supports_if_idle = False
    with pytest.raises(CompanionApiError) as err:
        await client.send_recipe("perso-soup", only_if_idle=True)
    assert err.value.status == 404


async def test_recipe_image_and_notes_routes(
    server: FakeCompanionServer, session: aiohttp.ClientSession
) -> None:
    token, phone_id = server.add_paired_client()
    client = ToqueCompanionClient(
        session, server.host, server.port, token=token, phone_id=phone_id, robot_id=server.robot_id
    )

    # 404 -> None
    assert await client.get_recipe_image("perso-missing") is None

    # Local validation errors never hit the server
    with pytest.raises(ValueError):
        await client.set_recipe_notes("perso-a", "bad\x00note")
    with pytest.raises(ValueError):
        await client.set_recipe_notes("perso-a", "x" * 2001)
    with pytest.raises(ValueError):
        await client.set_recipe_image("perso-a", b"abc", "image/gif")
    with pytest.raises(ValueError):
        await client.set_recipe_image("perso-a", b"", "image/jpeg")
    with pytest.raises(ValueError):
        await client.set_recipe_image("perso-a", b"x" * (4 * 1024 * 1024 + 1), "image/jpeg")

    # Save & clear notes on own recipe; 409 on non-user recipe
    assert (await client.set_recipe_notes("perso-soup", " Line 1\r\nLine 2\t! "))["ok"] is True
    assert server.recipe_notes["perso-soup"] == "Line 1\nLine 2\t!"
    assert (await client.set_recipe_notes("perso-soup", ""))["ok"] is True
    assert server.recipe_notes["perso-soup"] == ""
    with pytest.raises(CompanionApiError) as err:
        await client.set_recipe_notes("lidl-123", "Hello")
    assert err.value.status == 409
    assert err.value.code == "not_user"

    # Upload JPEG & PNG images and fetch them back
    jpeg_bytes = b"\xff\xd8\xff\xe0fakejpeg"
    png_bytes = b"\x89PNG\r\n\x1a\nfakepng"
    assert (await client.set_recipe_image("perso-soup", jpeg_bytes, "image/jpeg"))["ok"] is True
    assert await client.get_recipe_image("perso-soup") == (jpeg_bytes, "image/jpeg")
    assert (await client.set_recipe_image("perso-soup", png_bytes, "image/png"))["ok"] is True
    assert await client.get_recipe_image("perso-soup") == (png_bytes, "image/png")

    # Non-user recipe refused on upload
    with pytest.raises(CompanionApiError) as err:
        await client.set_recipe_image("lidl-123", jpeg_bytes, "image/jpeg")
    assert err.value.status == 409
    assert err.value.code == "not_user"

    # URL-encoded recipe ID on GET
    server.recipe_images["perso-a b"] = (jpeg_bytes, "image/jpeg")
    assert await client.get_recipe_image("perso-a b") == (jpeg_bytes, "image/jpeg")

    # Robot-side read-only allows GET image, rejects POST image/notes
    server.phones[phone_id].read_only = True
    assert await client.get_recipe_image("perso-soup") == (png_bytes, "image/png")
    with pytest.raises(CompanionApiError) as err:
        await client.set_recipe_notes("perso-soup", "nope")
    assert err.value.is_read_only
    with pytest.raises(CompanionApiError) as err:
        await client.set_recipe_image("perso-soup", jpeg_bytes, "image/jpeg")
    assert err.value.is_read_only
    server.phones[phone_id].read_only = False

    # 401 unauthorized raises CompanionAuthError and invalidates proof
    server.phones.pop(phone_id)
    with pytest.raises(CompanionAuthError):
        await client.get_recipe_image("perso-soup")
    assert not client.is_proven

    # False proof never sends Authorization header on GET image
    token2, phone_id2 = server.add_paired_client()
    server.seen_auth_headers.clear()
    server.corrupt_proof = True
    client2 = ToqueCompanionClient(
        session, server.host, server.port, token=token2, phone_id=phone_id2, robot_id=server.robot_id
    )
    with pytest.raises(CompanionProofError):
        await client2.get_recipe_image("perso-soup")
    assert server.seen_auth_headers == []


async def test_recipe_image_streamed_chunks_and_size_limit(
    server: FakeCompanionServer, session: aiohttp.ClientSession
) -> None:
    token, phone_id = server.add_paired_client()
    client = ToqueCompanionClient(
        session, server.host, server.port, token=token, phone_id=phone_id, robot_id=server.robot_id
    )

    chunks = [b"\xff\xd8\xff\xe0part1-", b"part2-" * 1000, b"part3-end"]
    server.streamed_recipe_images["perso-streamed"] = (chunks, "image/jpeg")
    assert await client.get_recipe_image("perso-streamed") == (
        b"".join(chunks),
        "image/jpeg",
    )

    # Streamed oversized response (5 MiB across 5 chunks, no Content-Length) must fail
    one_mib = b"x" * (1024 * 1024)
    server.streamed_recipe_images["perso-too-big"] = ([one_mib] * 5, "image/jpeg")
    with pytest.raises(CompanionConnectionError, match="exceeds 4 MiB limit"):
        await client.get_recipe_image("perso-too-big")

    # Known Content-Length over 4 MiB must also fail immediately
    server.recipe_images["perso-cl-too-big"] = (b"x" * (4 * 1024 * 1024 + 1), "image/jpeg")
    with pytest.raises(CompanionConnectionError, match="exceeds 4 MiB limit"):
        await client.get_recipe_image("perso-cl-too-big")
