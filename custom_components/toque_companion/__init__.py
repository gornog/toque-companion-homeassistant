"""Home Assistant integration for the official Toque Companion v1 API."""

from __future__ import annotations

import logging

from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import (
    CompanionAuthError,
    CompanionError,
    CompanionProofError,
    ToqueCompanionClient,
)
from .const import (
    CONF_PHONE_ID,
    CONF_ROBOT_ID,
    CONF_TOKEN,
    CONTROL_MODE_READ_ONLY,
    CONTROL_MODE_SAFE,
    DOMAIN,
    FULL_BUTTON_KEYS,
    resolve_control_mode,
)
from .coordinator import ToqueCompanionConfigEntry, ToqueCompanionCoordinator
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

SENSOR_ONLY_PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.EVENT,
    Platform.IMAGE,
]

FULL_PLATFORMS: list[Platform] = [
    *SENSOR_ONLY_PLATFORMS,
    Platform.BUTTON,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def _platforms_for_mode(control_mode: str) -> list[Platform]:
    if control_mode == CONTROL_MODE_READ_ONLY:
        return SENSOR_ONLY_PLATFORMS
    return FULL_PLATFORMS


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register Toque Companion service actions."""
    await async_setup_services(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: ToqueCompanionConfigEntry
) -> bool:
    """Set up Toque Companion from a config entry."""
    await async_setup_services(hass)
    control_mode = resolve_control_mode(entry.data)
    client = ToqueCompanionClient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        token=entry.data[CONF_TOKEN],
        phone_id=entry.data[CONF_PHONE_ID],
        robot_id=entry.data[CONF_ROBOT_ID],
    )

    try:
        initial_state = await client.get_state()
    except CompanionAuthError as err:
        raise ConfigEntryAuthFailed("Robot rejected pairing token") from err
    except CompanionProofError as err:
        raise ConfigEntryNotReady(
            f"Robot identity proof failed at {entry.data[CONF_HOST]}:{entry.data[CONF_PORT]}; "
            "the robot IP may have changed or this client may have been removed on the robot"
        ) from err
    except CompanionError as err:
        raise ConfigEntryNotReady(
            f"Cannot reach Toque Companion at {entry.data[CONF_HOST]}:{entry.data[CONF_PORT]}: {err}"
        ) from err

    if control_mode == CONTROL_MODE_READ_ONLY:
        # Remove all button entities when running in read-only mode
        ent_reg = er.async_get(hass)
        for reg_entry in list(er.async_entries_for_config_entry(ent_reg, entry.entry_id)):
            if reg_entry.domain == Platform.BUTTON:
                ent_reg.async_remove(reg_entry.entity_id)
    elif control_mode == CONTROL_MODE_SAFE:
        # Remove full-mode button entities when downgraded to safe controls mode
        ent_reg = er.async_get(hass)
        full_suffixes = tuple(f"_{key}" for key in FULL_BUTTON_KEYS)
        for reg_entry in list(er.async_entries_for_config_entry(ent_reg, entry.entry_id)):
            if reg_entry.domain == Platform.BUTTON and reg_entry.unique_id.endswith(
                full_suffixes
            ):
                ent_reg.async_remove(reg_entry.entity_id)

    coordinator = ToqueCompanionCoordinator(
        hass, entry, client, initial_state, control_mode=control_mode
    )
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(
        entry, _platforms_for_mode(control_mode)
    )
    coordinator.async_start()
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: ToqueCompanionConfigEntry
) -> bool:
    """Unload a config entry and cancel the long-poll task cleanly."""
    coordinator = getattr(entry, "runtime_data", None)
    if coordinator is None:
        return True
    await coordinator.async_stop()
    platforms = (
        SENSOR_ONLY_PLATFORMS
        if coordinator.control_mode == CONTROL_MODE_READ_ONLY
        else FULL_PLATFORMS
    )
    return await hass.config_entries.async_unload_platforms(entry, platforms)


async def async_remove_entry(
    hass: HomeAssistant, entry: ToqueCompanionConfigEntry
) -> None:
    """Best-effort unpair (DELETE /api/phones/me) to free one of the robot's 8 client slots."""
    try:
        client = ToqueCompanionClient(
            async_get_clientsession(hass),
            entry.data[CONF_HOST],
            entry.data[CONF_PORT],
            token=entry.data[CONF_TOKEN],
            phone_id=entry.data[CONF_PHONE_ID],
            robot_id=entry.data[CONF_ROBOT_ID],
            connect_timeout=3.0,
            read_timeout=5.0,
        )
        await client.forget()
    except Exception as err:  # noqa: BLE001 - best-effort cleanup on entry deletion
        _LOGGER.debug(
            "Best-effort unpair skipped/failed during entry removal: %s",
            type(err).__name__,
        )
