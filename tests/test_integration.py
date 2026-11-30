"""Home Assistant integration tests for Toque Companion."""

from __future__ import annotations

import asyncio

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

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

        # Safe mode creates only pause, stop, tare (no resume / clear / stop_recipe)
        assert hass.states.get("button.monsieur_cuisine_connect_tare_scale").state != STATE_UNAVAILABLE
        assert hass.states.get("button.monsieur_cuisine_connect_pause").state == STATE_UNAVAILABLE
        assert hass.states.get("button.monsieur_cuisine_connect_stop").state == STATE_UNAVAILABLE
        assert hass.states.get("button.monsieur_cuisine_connect_resume") is None
        assert hass.states.get("button.monsieur_cuisine_connect_dismiss_ended_job") is None
        assert hass.states.get("button.monsieur_cuisine_connect_stop_guided_recipe") is None

        # Safe mode blocks full-only services cleanly, but allows set_appearance
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                "start_manual_cooking",
                {"seconds": 60, "temp_c": 0, "speed": 1},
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

        # Test Toque 0.12.0+ suspendedSession fallback + weightValid=false + heating vs heaterOn + job.ferment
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
        assert (
            hass.states.get("sensor.monsieur_cuisine_connect_base_link").attributes.get("standby")
            is True
        )

        # Simulate active cooking job + heating + fermentation + journal alert
        fake_robot.machine["heating"] = True
        fake_robot.job = {
            "kind": "MANUAL",
            "kindLabel": "Cuisson manuelle",
            "label": "Yaourt",
            "state": "RUNNING",
            "counting": True,
            "ferment": True,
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
        assert (
            hass.states.get("sensor.monsieur_cuisine_connect_program").attributes.get("ferment")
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
        # All 6 buttons exist in Full controls mode
        assert hass.states.get("button.monsieur_cuisine_connect_resume") is not None
        assert hass.states.get("button.monsieur_cuisine_connect_dismiss_ended_job") is not None
        assert hass.states.get("button.monsieur_cuisine_connect_stop_guided_recipe") is not None

        # Start manual cooking via HA action
        await hass.services.async_call(
            DOMAIN,
            "start_manual_cooking",
            {"seconds": 120, "temp_c": 100, "speed": 2, "reverse": True, "accessory": "blade"},
            blocking=True,
        )
        await _wait_for(lambda: hass.states.get("sensor.monsieur_cuisine_connect_status").state == "running")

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

        # Send & remove waiting recipe + set appearance + stop guided recipe
        await hass.services.async_call(
            DOMAIN, "send_recipe", {"recipe_id": "perso-veloute"}, blocking=True
        )
        await _wait_for(
            lambda: hass.states.get("sensor.monsieur_cuisine_connect_waiting_recipe").state
            == "perso-veloute"
        )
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
        with pytest.raises(HomeAssistantError):
            await entry.runtime_data.async_machine_action("tare")
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                "set_appearance",
                {"theme": "dark"},
                blocking=True,
            )
        assert fake_robot.action_calls == []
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
