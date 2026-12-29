"""Home Assistant service actions for Toque Companion (Full controls mode)."""

from __future__ import annotations

import base64
import binascii
import re
import unicodedata

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr

from .const import (
    DOMAIN,
    MAX_RECIPE_IMAGE_BYTES,
    MAX_RECIPE_NOTES_CHARS,
    RECIPE_IMAGE_TYPES,
)
from .coordinator import ToqueCompanionCoordinator

SERVICE_START_MANUAL_COOKING = "start_manual_cooking"
SERVICE_ADJUST_COOKING = "adjust_cooking"
SERVICE_SEND_RECIPE = "send_recipe"
SERVICE_REMOVE_WAITING_RECIPE = "remove_waiting_recipe"
SERVICE_SET_APPEARANCE = "set_appearance"
SERVICE_SET_RECIPE_NOTES = "set_recipe_notes"
SERVICE_SET_RECIPE_IMAGE = "set_recipe_image"

ATTR_DEVICE_ID = "device_id"
ATTR_SECONDS = "seconds"
ATTR_TEMP_C = "temp_c"
ATTR_SPEED = "speed"
ATTR_REVERSE = "reverse"
ATTR_ACCESSORY = "accessory"
ATTR_TOTAL_SECONDS = "total_seconds"
ATTR_ADD_SECONDS = "add_seconds"
ATTR_RECIPE_ID = "recipe_id"
ATTR_ONLY_IF_IDLE = "only_if_idle"
ATTR_ACCENT = "accent"
ATTR_THEME = "theme"
ATTR_NOTES = "notes"
ATTR_IMAGE_BASE64 = "image_base64"
ATTR_CONTENT_TYPE = "content_type"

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
        vol.Optional(ATTR_ONLY_IF_IDLE, default=False): cv.boolean,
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

SET_RECIPE_NOTES_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_DEVICE_ID): cv.string,
        vol.Required(ATTR_RECIPE_ID): cv.string,
        vol.Optional(ATTR_NOTES, default=""): cv.string,
    }
)

SET_RECIPE_IMAGE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_DEVICE_ID): cv.string,
        vol.Required(ATTR_RECIPE_ID): cv.string,
        vol.Required(ATTR_IMAGE_BASE64): cv.string,
        vol.Optional(ATTR_CONTENT_TYPE, default="image/jpeg"): vol.In(
            list(RECIPE_IMAGE_TYPES)
        ),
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
        await coordinator.async_send_recipe(
            recipe_id,
            only_if_idle=bool(call.data.get(ATTR_ONLY_IF_IDLE, False)),
        )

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

    async def _handle_set_recipe_notes(call: ServiceCall) -> None:
        recipe_id = str(call.data[ATTR_RECIPE_ID]).strip()
        if not recipe_id:
            raise ServiceValidationError("recipe_id must not be empty")
        raw_notes = str(call.data.get(ATTR_NOTES, ""))
        normalized = raw_notes.replace("\r\n", "\n").replace("\r", "\n").strip()
        if any(
            ch not in ("\n", "\t") and unicodedata.category(ch) == "Cc"
            for ch in normalized
        ):
            raise ServiceValidationError(
                "notes must be plain text without control characters"
            )
        if len(normalized) > MAX_RECIPE_NOTES_CHARS:
            raise ServiceValidationError(
                f"notes must be at most {MAX_RECIPE_NOTES_CHARS} characters"
            )
        coordinator = _resolve_coordinator(hass, call.data.get(ATTR_DEVICE_ID))
        await coordinator.async_set_recipe_notes(recipe_id, normalized)

    async def _handle_set_recipe_image(call: ServiceCall) -> None:
        recipe_id = str(call.data[ATTR_RECIPE_ID]).strip()
        if not recipe_id:
            raise ServiceValidationError("recipe_id must not be empty")
        raw_b64 = "".join(str(call.data[ATTR_IMAGE_BASE64]).split())
        if not raw_b64:
            raise ServiceValidationError("image_base64 must not be empty")
        try:
            image_bytes = base64.b64decode(raw_b64, validate=True)
        except (binascii.Error, ValueError) as err:
            raise ServiceValidationError("image_base64 is not valid base64") from err
        if not image_bytes:
            raise ServiceValidationError("Decoded image must not be empty")
        if len(image_bytes) > MAX_RECIPE_IMAGE_BYTES:
            raise ServiceValidationError(
                f"Image exceeds {MAX_RECIPE_IMAGE_BYTES // (1024 * 1024)} MiB limit"
            )
        content_type = str(call.data.get(ATTR_CONTENT_TYPE, "image/jpeg")).strip().lower()
        coordinator = _resolve_coordinator(hass, call.data.get(ATTR_DEVICE_ID))
        await coordinator.async_set_recipe_image(
            recipe_id, image_bytes, content_type=content_type
        )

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
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_RECIPE_NOTES,
        _handle_set_recipe_notes,
        schema=SET_RECIPE_NOTES_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_RECIPE_IMAGE,
        _handle_set_recipe_image,
        schema=SET_RECIPE_IMAGE_SCHEMA,
    )
