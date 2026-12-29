"""Home Assistant integration tests for Toque Companion."""

from __future__ import annotations

import asyncio
import base64

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant.components.image import async_get_image
from homeassistant.const import (
    CONF_HOST,
    CONF_PORT,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.toque_companion.const import (
    CONF_CONTROL_MODE,
    CONF_PHONE_ID,
    CONF_ROBOT_ID,
    CONF_SENSOR_ONLY,
    CONF_TOKEN,
    CONTROL_MODE_FULL,
    CONTROL_MODE_READ_ONLY,
    CONTROL_MODE_SAFE,
    DOMAIN,
)
from custom_components.toque_companion.diagnostics import async_get_config_entry_diagnostics
from tests.fake_companion import FakeCompanionServer


async def _wait_for(predicate, timeout: float = 3.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not predicate():
        if asyncio.get_running_loop().time() >= deadline:
            raise AssertionError("Condition not met within timeout")
        await asyncio.sleep(0.05)


async def _setup_entry(
    hass: HomeAssistant,
    fake_robot: FakeCompanionServer,
    *,
    control_mode: str = CONTROL_MODE_SAFE,
    read_only_on_robot: bool = False,
) -> MockConfigEntry:
    token, phone_id = fake_robot.add_paired_client(read_only=read_only_on_robot)
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=fake_robot.robot_id,
        title=fake_robot.robot_name,
        data={
            CONF_HOST: fake_robot.host,
            CONF_PORT: fake_robot.port,
            CONF_TOKEN: token,
            CONF_PHONE_ID: phone_id,
            CONF_ROBOT_ID: fake_robot.robot_id,
            CONF_CONTROL_MODE: control_mode,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_safe_mode_entities_toque_013_fields_and_diagnostics(
    hass: HomeAssistant, fake_robot: FakeCompanionServer
) -> None:
    entry = await _setup_entry(hass, fake_robot, control_mode=CONTROL_MODE_SAFE)

    try:
        # Initial idle sensors and binary sensors
        assert hass.states.get("sensor.monsieur_cuisine_connect_status").state == "idle"
        assert hass.states.get("sensor.monsieur_cuisine_connect_temperature").state == "42"
        assert hass.states.get("sensor.monsieur_cuisine_connect_weight").state == "120"
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_bowl_present").state == STATE_ON
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_lid_open").state == STATE_OFF
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_fault").state == STATE_OFF
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_read_only_on_robot").state == STATE_OFF

        # Safe mode creates only pause, stop, tare (no resume / clear / stop_recipe / skip_preheat)
        assert hass.states.get("button.monsieur_cuisine_connect_tare_scale").state != STATE_UNAVAILABLE
        assert hass.states.get("button.monsieur_cuisine_connect_pause").state == STATE_UNAVAILABLE
        assert hass.states.get("button.monsieur_cuisine_connect_stop").state == STATE_UNAVAILABLE
        assert hass.states.get("button.monsieur_cuisine_connect_resume") is None
        assert hass.states.get("button.monsieur_cuisine_connect_dismiss_ended_job") is None
        assert hass.states.get("button.monsieur_cuisine_connect_stop_guided_recipe") is None
        assert hass.states.get("button.monsieur_cuisine_connect_skip_preheat") is None
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_standby").state == STATE_OFF
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_preheating").state == STATE_OFF
        assert hass.states.get("sensor.monsieur_cuisine_connect_base_link").attributes.get("mode") == "HARDWARE"
        assert hass.states.get("image.monsieur_cuisine_connect_recipe_photo") is not None

        # rpm sensor is disabled by default in the entity registry
        ent_reg = er.async_get(hass)
        rpm_entry = ent_reg.async_get("sensor.monsieur_cuisine_connect_blade_speed")
        assert rpm_entry is not None and rpm_entry.disabled_by is not None

        # Safe mode blocks full-only services cleanly, but allows set_appearance
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                "start_manual_cooking",
                {"seconds": 60, "temp_c": 0, "speed": 1},
                blocking=True,
            )
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                "set_recipe_notes",
                {"recipe_id": "perso-soup", "notes": "hello"},
                blocking=True,
            )
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                "set_recipe_image",
                {
                    "recipe_id": "perso-soup",
                    "image_base64": base64.b64encode(b"img").decode("ascii"),
                    "content_type": "image/jpeg",
                },
                blocking=True,
            )

        await hass.services.async_call(
            DOMAIN,
            "set_appearance",
            {"accent": "#4FC3F7", "theme": "light"},
            blocking=True,
        )
        assert fake_robot.robot_accent == "#4FC3F7"
        assert fake_robot.robot_theme == "light"

        # Press tare button
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.monsieur_cuisine_connect_tare_scale"},
            blocking=True,
        )
        await _wait_for(lambda: hass.states.get("sensor.monsieur_cuisine_connect_weight").state == "0")

        # Enable rpm sensor and verify it reports measured RPM when awake
        ent_reg.async_update_entity(rpm_entry.entity_id, disabled_by=None)
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        fake_robot.machine["speedLevel"] = 3
        fake_robot.machine["rpm"] = 450
        fake_robot.bump_revision()
        await _wait_for(
            lambda: hass.states.get("sensor.monsieur_cuisine_connect_blade_speed").state == "450"
        )
        speed_state = hass.states.get("sensor.monsieur_cuisine_connect_speed_level")
        assert speed_state.state == "3"
        assert speed_state.attributes.get("measured_speed_level") == 3
        assert speed_state.attributes.get("rpm") == 450

        # Test Toque 0.12.0+ suspendedSession fallback + weightValid=false + heating vs heaterOn + standby + recipe_image
        soup_jpeg = b"\xff\xd8\xff\xe0soup-jpeg"
        fake_robot.recipe_images["perso-soup"] = (soup_jpeg, "image/jpeg")
        fake_robot.suspended_session = {
            "recipeId": "perso-soup",
            "title": "Soupe suspendue",
            "servings": 4,
            "stepCount": 3,
            "current": 1,
            "done": [0],
            "running": "",
            "waitingFor": "hand",
            "startedAt": 1795340000000,
            "steps": [{"index": 1, "text": "Mixer 30 secondes"}],
        }
        fake_robot.machine["weightValid"] = False
        fake_robot.machine["heaterOn"] = True
        fake_robot.machine["heating"] = False  # Program that does not heat (SKMC 1200)
        fake_robot.machine["standby"] = True
        fake_robot.bump_revision()

        await _wait_for(
            lambda: hass.states.get("sensor.monsieur_cuisine_connect_current_recipe").state
            == "Soupe suspendue"
        )
        assert hass.states.get("sensor.monsieur_cuisine_connect_step").state == "2/3"
        assert (
            hass.states.get("sensor.monsieur_cuisine_connect_current_recipe").attributes.get("suspended")
            is True
        )
        assert hass.states.get("sensor.monsieur_cuisine_connect_weight").state == STATE_UNKNOWN
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_heater").state == STATE_OFF
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_standby").state == STATE_ON
        assert hass.states.get("sensor.monsieur_cuisine_connect_blade_speed").state == STATE_UNKNOWN
        assert (
            hass.states.get("sensor.monsieur_cuisine_connect_base_link").attributes.get("standby")
            is True
        )

        # recipe_image fetches suspendedSession photo and caches it on repeat calls
        img_entity = "image.monsieur_cuisine_connect_recipe_photo"
        assert hass.states.get(img_entity).attributes["source"] == "suspended_session"
        fake_robot.image_get_calls.clear()
        fetched1 = await async_get_image(hass, img_entity)
        fetched2 = await async_get_image(hass, img_entity)
        assert fetched1.content == soup_jpeg and fetched1.content_type == "image/jpeg"
        assert fetched2.content == soup_jpeg
        assert fake_robot.image_get_calls == ["perso-soup"]

        # Simulate active session overriding suspendedSession, then 404 fallback
        fake_robot.session = {
            "recipeId": "perso-no-photo",
            "title": "Sans photo",
            "stepCount": 1,
            "current": 0,
            "steps": [],
        }
        fake_robot.bump_revision()
        await _wait_for(
            lambda: hass.states.get(img_entity).attributes.get("recipe_id") == "perso-no-photo"
        )
        assert hass.states.get(img_entity).attributes["source"] == "session"
        with pytest.raises(HomeAssistantError):
            await async_get_image(hass, img_entity)
        assert fake_robot.image_get_calls == ["perso-soup", "perso-no-photo"]
        # Subsequent fetch reuses cached 404 without hitting server again
        with pytest.raises(HomeAssistantError):
            await async_get_image(hass, img_entity)
        assert fake_robot.image_get_calls == ["perso-soup", "perso-no-photo"]
        fake_robot.session = None
        fake_robot.suspended_session = None

        # Simulate active cooking job + heating + fermentation + preheating + journal alert
        fake_robot.machine["standby"] = False
        fake_robot.machine["heating"] = True
        fake_robot.job = {
            "kind": "MANUAL",
            "kindLabel": "Cuisson manuelle",
            "label": "Yaourt",
            "state": "RUNNING",
            "counting": True,
            "ferment": True,
            "preheating": True,
            "endReason": "",
            "phaseIndex": 0,
            "phaseCount": 1,
            "elapsedMs": 10000,
            "totalMs": 60000,
            "remainingMs": 50000,
            "speed": 0,
            "tempLevel": 3,
            "tempC": 40,
            "reverse": False,
            "accessory": "BLADE",
            "hotBlendConfirmed": False,
            "startedAt": 1795340074000,
            "waitingStop": False,
            "pause": None,
        }
        fake_robot.can["pause"] = {"allowed": True, "code": "", "reason": ""}
        fake_robot.can["stop"] = {"allowed": True, "code": "", "reason": ""}
        fake_robot.add_journal_entry(
            kind="temp_reached",
            alert="temp_reached",
            text="Température atteinte : 40 °C",
        )

        await _wait_for(lambda: hass.states.get("sensor.monsieur_cuisine_connect_status").state == "running")
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_heater").state == STATE_ON
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_preheating").state == STATE_ON
        assert (
            hass.states.get("sensor.monsieur_cuisine_connect_program").attributes.get("ferment")
            is True
        )
        assert (
            hass.states.get("sensor.monsieur_cuisine_connect_program").attributes.get("preheating")
            is True
        )
        assert hass.states.get("button.monsieur_cuisine_connect_pause").state != STATE_UNAVAILABLE

        await _wait_for(
            lambda: (
                (ev := hass.states.get("event.monsieur_cuisine_connect_cooking")) is not None
                and ev.attributes.get("event_type") == "temp_reached"
            )
        )

        # 504 no_answer raises HomeAssistantError without retrying
        fake_robot.action_calls.clear()
        fake_robot.action_override["stop"] = (504, "no_answer", "Pas de confirmation")
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                "button",
                "press",
                {"entity_id": "button.monsieur_cuisine_connect_stop"},
                blocking=True,
            )
        assert fake_robot.action_calls == ["stop"]
        fake_robot.action_override.clear()

        # Unknown temperature when tempKnown=False
        fake_robot.machine["tempKnown"] = False
        fake_robot.bump_revision()
        await _wait_for(
            lambda: hass.states.get("sensor.monsieur_cuisine_connect_temperature").state == STATE_UNKNOWN
        )

        # Diagnostics strictly redacts token, phone_id, and host
        diag = await async_get_config_entry_diagnostics(hass, entry)
        diag_str = str(diag)
        assert entry.data[CONF_TOKEN] not in diag_str
        assert entry.data[CONF_PHONE_ID] not in diag_str
        assert entry.data[CONF_HOST] not in diag_str
        assert diag["control_mode"] == CONTROL_MODE_SAFE
        assert diag["robot_read_only"] is False
        assert fake_robot.max_concurrent_long_polls <= 1
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_full_mode_buttons_services_and_robot_read_only(
    hass: HomeAssistant, fake_robot: FakeCompanionServer
) -> None:
    entry = await _setup_entry(hass, fake_robot, control_mode=CONTROL_MODE_FULL)
    try:
        # All 7 buttons exist in Full controls mode
        assert hass.states.get("button.monsieur_cuisine_connect_resume") is not None
        assert hass.states.get("button.monsieur_cuisine_connect_dismiss_ended_job") is not None
        assert hass.states.get("button.monsieur_cuisine_connect_stop_guided_recipe") is not None
        assert hass.states.get("button.monsieur_cuisine_connect_skip_preheat") is not None
        assert (
            hass.states.get("button.monsieur_cuisine_connect_skip_preheat").state
            == STATE_UNAVAILABLE
        )

        # Start manual cooking via HA action
        await hass.services.async_call(
            DOMAIN,
            "start_manual_cooking",
            {"seconds": 120, "temp_c": 100, "speed": 2, "reverse": True, "accessory": "blade"},
            blocking=True,
        )
        await _wait_for(lambda: hass.states.get("sensor.monsieur_cuisine_connect_status").state == "running")

        # Skip preheat button becomes available during steaming preheat and clears preheating
        fake_robot.job["preheating"] = True
        fake_robot.job["counting"] = False
        fake_robot.can["skipPreheat"] = {"allowed": True, "code": "", "reason": ""}
        fake_robot.bump_revision()
        await _wait_for(
            lambda: hass.states.get("button.monsieur_cuisine_connect_skip_preheat").state
            != STATE_UNAVAILABLE
        )
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.monsieur_cuisine_connect_skip_preheat"},
            blocking=True,
        )
        await _wait_for(
            lambda: hass.states.get("binary_sensor.monsieur_cuisine_connect_preheating").state
            == STATE_OFF
        )
        assert fake_robot.job["counting"] is True

        # Adjust cooking via HA action
        await hass.services.async_call(
            DOMAIN,
            "adjust_cooking",
            {"speed": 3, "add_seconds": 60},
            blocking=True,
        )
        assert fake_robot.job is not None
        assert fake_robot.job["speed"] == 3
        assert fake_robot.job["totalMs"] == 180_000

        # only_if_idle fails with waiting_conflict while a job is running
        with pytest.raises(HomeAssistantError, match="occup"):
            await hass.services.async_call(
                DOMAIN,
                "send_recipe",
                {"recipe_id": "perso-veloute", "only_if_idle": True},
                blocking=True,
            )

        # Pause -> Resume -> Stop -> Dismiss ended job (clear)
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.monsieur_cuisine_connect_pause"},
            blocking=True,
        )
        await _wait_for(lambda: hass.states.get("button.monsieur_cuisine_connect_resume").state != STATE_UNAVAILABLE)

        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.monsieur_cuisine_connect_resume"},
            blocking=True,
        )
        await _wait_for(lambda: hass.states.get("sensor.monsieur_cuisine_connect_status").state == "running")

        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.monsieur_cuisine_connect_stop"},
            blocking=True,
        )
        await _wait_for(
            lambda: hass.states.get("button.monsieur_cuisine_connect_dismiss_ended_job").state
            != STATE_UNAVAILABLE
        )

        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.monsieur_cuisine_connect_dismiss_ended_job"},
            blocking=True,
        )
        await _wait_for(lambda: fake_robot.job is None)

        # Send recipe (only_if_idle succeeds when idle), update notes and image, verify image refresh
        await hass.services.async_call(
            DOMAIN,
            "send_recipe",
            {"recipe_id": "perso-veloute", "only_if_idle": True},
            blocking=True,
        )
        await _wait_for(
            lambda: hass.states.get("sensor.monsieur_cuisine_connect_waiting_recipe").state
            == "perso-veloute"
        )
        await hass.services.async_call(
            DOMAIN,
            "set_recipe_notes",
            {"recipe_id": "perso-veloute", "notes": "Add cream at the end"},
            blocking=True,
        )
        assert fake_robot.recipe_notes["perso-veloute"] == "Add cream at the end"

        img_entity = "image.monsieur_cuisine_connect_recipe_photo"
        # Initially hasImage=False for waiting recipe -> no HTTP fetch performed
        fake_robot.image_get_calls.clear()
        with pytest.raises(HomeAssistantError):
            await async_get_image(hass, img_entity)
        assert fake_robot.image_get_calls == []

        jpeg_v1 = b"\xff\xd8\xff\xe0veloute-v1"
        png_v2 = b"\x89PNG\r\n\x1a\nveloute-v2"
        await hass.services.async_call(
            DOMAIN,
            "set_recipe_image",
            {
                "recipe_id": "perso-veloute",
                "image_base64": base64.b64encode(jpeg_v1).decode("ascii"),
                "content_type": "image/jpeg",
            },
            blocking=True,
        )
        assert fake_robot.recipe_images["perso-veloute"] == (jpeg_v1, "image/jpeg")
        await hass.async_block_till_done()
        img1 = await async_get_image(hass, img_entity)
        assert img1.content == jpeg_v1 and img1.content_type == "image/jpeg"

        # Uploading a new photo immediately invalidates cached bytes (even without revision bump)
        await hass.services.async_call(
            DOMAIN,
            "set_recipe_image",
            {
                "recipe_id": "perso-veloute",
                "image_base64": base64.b64encode(png_v2).decode("ascii"),
                "content_type": "image/png",
            },
            blocking=True,
        )
        await hass.async_block_till_done()
        img2 = await async_get_image(hass, img_entity)
        assert img2.content == png_v2 and img2.content_type == "image/png"

        await hass.services.async_call(DOMAIN, "remove_waiting_recipe", {}, blocking=True)
        await _wait_for(
            lambda: hass.states.get("sensor.monsieur_cuisine_connect_waiting_recipe").state
            == STATE_UNKNOWN
        )

        await hass.services.async_call(
            DOMAIN, "set_appearance", {"accent": "#4FC3F7", "theme": "light"}, blocking=True
        )
        assert fake_robot.robot_accent == "#4FC3F7"
        assert fake_robot.robot_theme == "light"

        fake_robot.session = {"recipeId": "r1", "title": "Soup", "stepCount": 1, "current": 0, "steps": []}
        fake_robot.can["stopRecipe"] = {"allowed": True, "code": "", "reason": ""}
        fake_robot.bump_revision()
        await _wait_for(
            lambda: hass.states.get("button.monsieur_cuisine_connect_stop_guided_recipe").state
            != STATE_UNAVAILABLE
        )
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.monsieur_cuisine_connect_stop_guided_recipe"},
            blocking=True,
        )
        assert fake_robot.session is None

        # Simulate robot putting HA client into read-only silently (like 0.13.0 stale long-poll):
        # command gets 403 read_only -> coordinator auto-refreshes state -> binary_sensor.read_only=on, buttons unavailable
        fake_robot.phones[entry.data[CONF_PHONE_ID]].read_only = True
        with pytest.raises(HomeAssistantError, match="read-only"):
            await hass.services.async_call(
                "button",
                "press",
                {"entity_id": "button.monsieur_cuisine_connect_tare_scale"},
                blocking=True,
            )
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_read_only_on_robot").state == STATE_ON
        assert hass.states.get("button.monsieur_cuisine_connect_tare_scale").state == STATE_UNAVAILABLE

        # Unlock on robot -> buttons recover automatically
        fake_robot.phones[entry.data[CONF_PHONE_ID]].read_only = False
        fake_robot.bump_revision()
        await _wait_for(
            lambda: hass.states.get("binary_sensor.monsieur_cuisine_connect_read_only_on_robot").state
            == STATE_OFF
        )
        assert hass.states.get("button.monsieur_cuisine_connect_tare_scale").state != STATE_UNAVAILABLE
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_robot_read_only_recognized_at_setup_and_reconfigure_cleanup(
    hass: HomeAssistant, fake_robot: FakeCompanionServer
) -> None:
    # Robot already locked pairing read-only before HA finishes pairing/setup
    entry = await _setup_entry(
        hass, fake_robot, control_mode=CONTROL_MODE_FULL, read_only_on_robot=True
    )
    try:
        ent_reg = er.async_get(hass)
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_read_only_on_robot").state == STATE_ON
        assert hass.states.get("button.monsieur_cuisine_connect_tare_scale").state == STATE_UNAVAILABLE
        assert ent_reg.async_get("button.monsieur_cuisine_connect_resume") is not None
        assert ent_reg.async_get("button.monsieur_cuisine_connect_skip_preheat") is not None

        # Downgrade Full -> Safe removes Full-only buttons while keeping pause/stop/tare
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_CONTROL_MODE: CONTROL_MODE_SAFE}
        )
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

        assert ent_reg.async_get("button.monsieur_cuisine_connect_tare_scale") is not None
        assert ent_reg.async_get("button.monsieur_cuisine_connect_resume") is None
        assert ent_reg.async_get("button.monsieur_cuisine_connect_dismiss_ended_job") is None
        assert ent_reg.async_get("button.monsieur_cuisine_connect_stop_guided_recipe") is None
        assert ent_reg.async_get("button.monsieur_cuisine_connect_skip_preheat") is None

        # Downgrade Safe -> Read-only removes remaining buttons
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_CONTROL_MODE: CONTROL_MODE_READ_ONLY}
        )
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

        assert ent_reg.async_get("button.monsieur_cuisine_connect_pause") is None
        assert ent_reg.async_get("button.monsieur_cuisine_connect_stop") is None
        assert ent_reg.async_get("button.monsieur_cuisine_connect_tare_scale") is None
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_legacy_sensor_only_entry_blocks_commands(
    hass: HomeAssistant, fake_robot: FakeCompanionServer
) -> None:
    token, phone_id = fake_robot.add_paired_client()
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=fake_robot.robot_id,
        title=fake_robot.robot_name,
        data={
            CONF_HOST: fake_robot.host,
            CONF_PORT: fake_robot.port,
            CONF_TOKEN: token,
            CONF_PHONE_ID: phone_id,
            CONF_ROBOT_ID: fake_robot.robot_id,
            CONF_SENSOR_ONLY: True,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    try:
        assert entry.runtime_data.control_mode == CONTROL_MODE_READ_ONLY
        assert hass.states.get("button.monsieur_cuisine_connect_tare_scale") is None
        assert hass.states.get("image.monsieur_cuisine_connect_recipe_photo") is not None
        with pytest.raises(HomeAssistantError):
            await entry.runtime_data.async_machine_action("tare")
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                "set_appearance",
                {"theme": "dark"},
                blocking=True,
            )
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                "set_recipe_notes",
                {"recipe_id": "perso-soup", "notes": "blocked"},
                blocking=True,
            )
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                "set_recipe_image",
                {
                    "recipe_id": "perso-soup",
                    "image_base64": base64.b64encode(b"img").decode("ascii"),
                },
                blocking=True,
            )
        assert fake_robot.action_calls == []
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_toque_013_backwards_compatibility(
    hass: HomeAssistant, fake_robot: FakeCompanionServer
) -> None:
    """Verify clean setup when robot omits Toque 0.14+ fields."""
    fake_robot.app_version = "0.13.0"
    for key in ("speedLevel", "rpm", "mode", "standby"):
        fake_robot.machine.pop(key, None)
    fake_robot.can.pop("skipPreheat", None)

    entry = await _setup_entry(hass, fake_robot, control_mode=CONTROL_MODE_FULL)
    try:
        assert hass.states.get("sensor.monsieur_cuisine_connect_status").state == "idle"
        assert hass.states.get("sensor.monsieur_cuisine_connect_speed_level").state == "0"
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_standby").state == STATE_OFF
        assert hass.states.get("binary_sensor.monsieur_cuisine_connect_preheating").state == STATE_OFF
        assert (
            hass.states.get("button.monsieur_cuisine_connect_skip_preheat").state
            == STATE_UNAVAILABLE
        )
        assert (
            hass.states.get("sensor.monsieur_cuisine_connect_base_link").attributes.get("mode")
            is None
        )
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_disconnect_marks_unavailable_and_reauth_on_revoke(
    hass: HomeAssistant, fake_robot: FakeCompanionServer
) -> None:
    entry = await _setup_entry(hass, fake_robot)
    try:
        fake_robot.phones.clear()
        fake_robot.bump_revision()

        await _wait_for(
            lambda: hass.states.get("sensor.monsieur_cuisine_connect_status").state == STATE_UNAVAILABLE
        )
        flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
        assert any(f["context"].get("source") == "reauth" for f in flows)
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
