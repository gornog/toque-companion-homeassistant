"""Recipe photo image entity for Toque Companion."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import CompanionAuthError, CompanionError
from .coordinator import ToqueCompanionConfigEntry, ToqueCompanionCoordinator
from .entity import ToqueCompanionEntity

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ToqueCompanionConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Toque Companion recipe image entity."""
    async_add_entities([ToqueCompanionRecipeImageEntity(hass, entry.runtime_data)])


class ToqueCompanionRecipeImageEntity(ToqueCompanionEntity, ImageEntity):
    """Displays the photo of the active, suspended, or waiting recipe."""

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: ToqueCompanionCoordinator,
    ) -> None:
        ToqueCompanionEntity.__init__(
            self, coordinator, "recipe_image", needs_base_sample=False
        )
        ImageEntity.__init__(self, hass)
        self._cache_key: tuple[str, int] | None = None
        self._cached_bytes: bytes | None = None
        self._cached_content_type: str = "image/jpeg"
        self._attr_content_type = "image/jpeg"

        recipe_id, _title, _source, can_fetch = self._current_recipe_target()
        self._last_target_sig: tuple[str | None, bool, int] = (
            recipe_id,
            can_fetch,
            coordinator.recipe_image_version,
        )
        self._attr_image_last_updated = (
            dt_util.utcnow() if (recipe_id and can_fetch) else None
        )

    def _current_recipe_target(
        self,
    ) -> tuple[str | None, str | None, str | None, bool]:
        """Return (recipe_id, title, source, can_fetch) in priority order."""
        state = self.coordinator.state
        for field, source in (
            ("session", "session"),
            ("suspendedSession", "suspended_session"),
            ("waiting", "waiting"),
        ):
            obj = state.get(field)
            if isinstance(obj, dict):
                rid = obj.get("recipeId")
                if isinstance(rid, str) and rid.strip():
                    cleaned_rid = rid.strip()
                    title_raw = obj.get("title")
                    title = str(title_raw) if title_raw else None
                    can_fetch = (
                        (
                            obj.get("hasImage") is not False
                            or cleaned_rid in self.coordinator.uploaded_image_recipe_ids
                        )
                        if source == "waiting"
                        else True
                    )
                    return cleaned_rid, title, source, can_fetch
        return None, None, None, False

    @callback
    def _handle_coordinator_update(self) -> None:
        """Invalidate cached photo bytes when recipe target or image version changes."""
        recipe_id, _title, _source, can_fetch = self._current_recipe_target()
        sig = (recipe_id, can_fetch, self.coordinator.recipe_image_version)
        if sig != self._last_target_sig:
            self._last_target_sig = sig
            self._cache_key = None
            self._cached_bytes = None
            self._attr_image_last_updated = (
                dt_util.utcnow() if (recipe_id and can_fetch) else None
            )
        super()._handle_coordinator_update()

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        recipe_id, title, source, _can_fetch = self._current_recipe_target()
        if recipe_id is None:
            return None
        return {
            "recipe_id": recipe_id,
            "recipe_title": title,
            "source": source,
        }

    async def async_image(self) -> bytes | None:
        """Fetch and cache the current recipe photo via GET /api/recipes/{id}/image."""
        recipe_id, _title, _source, can_fetch = self._current_recipe_target()
        if not recipe_id or not can_fetch:
            return None

        key = (recipe_id, self.coordinator.recipe_image_version)
        if self._cache_key == key:
            self._attr_content_type = self._cached_content_type
            return self._cached_bytes

        try:
            result = await self.coordinator.client.get_recipe_image(recipe_id)
        except CompanionAuthError:
            self.coordinator._mark_unavailable("unauthorized")
            self.coordinator.config_entry.async_start_reauth(self.hass)
            return None
        except CompanionError as err:
            # Do not cache transient network/protocol failures so the next fetch retries.
            _LOGGER.debug("Failed to fetch recipe image for %s: %s", recipe_id, err)
            return None

        if result is None:
            self._cache_key = key
            self._cached_bytes = None
            return None

        data, content_type = result
        self._cache_key = key
        self._cached_bytes = data
        self._cached_content_type = content_type
        self._attr_content_type = content_type
        return data
