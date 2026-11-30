"""Home Assistant service actions for Toque Companion (Full controls mode)."""

from __future__ import annotations

import re

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr

from .const import DOMAIN
from .coordinator import ToqueCompanionCoordinator

SERVICE_START_MANUAL_COOKING = "start_manual_cooking"
SERVICE_ADJUST_COOKING = "adjust_cooking"
SERVICE_SEND_RECIPE = "send_recipe"
SERVICE_REMOVE_WAITING_RECIPE = "remove_waiting_recipe"
SERVICE_SET_APPEARANCE = "set_appearance"

ATTR_DEVICE_ID = "device_id"
ATTR_SECONDS = "seconds"
ATTR_TEMP_C = "temp_c"
ATTR_SPEED = "speed"
ATTR_REVERSE = "reverse"
ATTR_ACCESSORY = "accessory"
ATTR_TOTAL_SECONDS = "total_seconds"
ATTR_ADD_SECONDS = "add_seconds"
ATTR_RECIPE_ID = "recipe_id"
ATTR_ACCENT = "accent"
ATTR_THEME = "theme"

_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

START_MANUAL_COOKING_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_DEVICE_ID): cv.string,
        vol.Required(ATTR_SECONDS): vol.All(vol.Coerce(int), vol.Range(min=5, max=5940)),
        vol.Optional(ATTR_TEMP_C, default=0): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=300)
        ),
        vol.Optional(ATTR_SPEED, default=1): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=10)
        ),
        vol.Optional(ATTR_REVERSE, default=False): cv.boolean,
        vol.Optional(ATTR_ACCESSORY, default="BLADE"): vol.In(
            ["BLADE", "WHISK", "blade", "whisk"]
        ),
    }
)

ADJUST_COOKING_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_DEVICE_ID): cv.string,
        vol.Optional(ATTR_SPEED): vol.All(vol.Coerce(int), vol.Range(min=0, max=10)),
        vol.Optional(ATTR_TEMP_C): vol.All(vol.Coerce(int), vol.Range(min=0, max=300)),
        vol.Optional(ATTR_TOTAL_SECONDS): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=5940)
        ),
        vol.Optional(ATTR_ADD_SECONDS): vol.All(
            vol.Coerce(int), vol.Range(min=-5940, max=5940)
        ),
        vol.Optional(ATTR_REVERSE): cv.boolean,
    }
)

SEND_RECIPE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_DEVICE_ID): cv.string,
        vol.Required(ATTR_RECIPE_ID): cv.string,
    }
)

REMOVE_WAITING_RECIPE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_DEVICE_ID): cv.string,
    }
)

SET_APPEARANCE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_DEVICE_ID): cv.string,
        vol.Optional(ATTR_ACCENT): cv.string,
        vol.Optional(ATTR_THEME): vol.In(["dark", "light"]),
    }
)


def _resolve_coordinator(
    hass: HomeAssistant, device_id: str | None
) -> ToqueCompanionCoordinator:
    """Resolve target ToqueCompanionCoordinator from device_id or single loaded entry."""
    loaded = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED and entry.runtime_data is not None
    ]
    if not loaded:
        raise ServiceValidationError("No Toque Companion device is loaded")

    if device_id:
        dev_reg = dr.async_get(hass)
        device = dev_reg.async_get(device_id)
        if device is None:
            raise ServiceValidationError(f"Unknown device_id: {device_id}")
        for entry in loaded:
            if entry.entry_id in device.config_entries:
                return entry.runtime_data
        raise ServiceValidationError(
            f"Device {device_id} does not belong to an active Toque Companion entry"
        )

    if len(loaded) > 1:
        raise ServiceValidationError(
            "Multiple Toque Companion robots are configured; specify device_id"
        )
    return loaded[0].runtime_data


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register Toque Companion domain service actions."""
    if hass.services.has_service(DOMAIN, SERVICE_START_MANUAL_COOKING):
        return

    async def _handle_start_manual_cooking(call: ServiceCall) -> None:
        coordinator = _resolve_coordinator(hass, call.data.get(ATTR_DEVICE_ID))
        await coordinator.async_start_manual_cooking(
            seconds=call.data[ATTR_SECONDS],
            temp_c=call.data[ATTR_TEMP_C],
            speed=call.data[ATTR_SPEED],
            reverse=call.data[ATTR_REVERSE],
            accessory=str(call.data[ATTR_ACCESSORY]).upper(),
        )

    async def _handle_adjust_cooking(call: ServiceCall) -> None:
        total_seconds = call.data.get(ATTR_TOTAL_SECONDS)
        add_seconds = call.data.get(ATTR_ADD_SECONDS)
        if total_seconds is not None and add_seconds is not None:
            raise ServiceValidationError(
                "Specify either total_seconds or add_seconds, not both"
            )
        speed = call.data.get(ATTR_SPEED)
        temp_c = call.data.get(ATTR_TEMP_C)
        reverse = call.data.get(ATTR_REVERSE)
        if (
            speed is None
            and temp_c is None
            and total_seconds is None
            and add_seconds is None
            and reverse is None
        ):
            raise ServiceValidationError(
                "Provide at least one setting to adjust (speed, temp_c, total_seconds, add_seconds, or reverse)"
            )
        coordinator = _resolve_coordinator(hass, call.data.get(ATTR_DEVICE_ID))
        await coordinator.async_adjust_cooking(
            speed=speed,
            temp_c=temp_c,
            total_seconds=total_seconds,
            add_seconds=add_seconds,
            reverse=reverse,
        )

    async def _handle_send_recipe(call: ServiceCall) -> None:
        recipe_id = str(call.data[ATTR_RECIPE_ID]).strip()
        if not recipe_id:
            raise ServiceValidationError("recipe_id must not be empty")
        coordinator = _resolve_coordinator(hass, call.data.get(ATTR_DEVICE_ID))
        await coordinator.async_send_recipe(recipe_id)

    async def _handle_remove_waiting_recipe(call: ServiceCall) -> None:
        coordinator = _resolve_coordinator(hass, call.data.get(ATTR_DEVICE_ID))
        await coordinator.async_remove_waiting_recipe()

    async def _handle_set_appearance(call: ServiceCall) -> None:
        accent = call.data.get(ATTR_ACCENT)
        theme = call.data.get(ATTR_THEME)
        if accent is not None:
            accent = accent.strip()
            if not _HEX_COLOR_RE.match(accent):
                raise ServiceValidationError(
                    "accent must be a hex color in #RRGGBB format"
                )
        if not accent and not theme:
            raise ServiceValidationError("Specify accent and/or theme")
        coordinator = _resolve_coordinator(hass, call.data.get(ATTR_DEVICE_ID))
        await coordinator.async_set_appearance(accent=accent, theme=theme)

    hass.services.async_register(
        DOMAIN,
        SERVICE_START_MANUAL_COOKING,
        _handle_start_manual_cooking,
        schema=START_MANUAL_COOKING_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ADJUST_COOKING,
        _handle_adjust_cooking,
        schema=ADJUST_COOKING_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_RECIPE,
        _handle_send_recipe,
        schema=SEND_RECIPE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REMOVE_WAITING_RECIPE,
        _handle_remove_waiting_recipe,
        schema=REMOVE_WAITING_RECIPE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_APPEARANCE,
        _handle_set_appearance,
        schema=SET_APPEARANCE_SCHEMA,
    )
