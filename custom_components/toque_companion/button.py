"""Control buttons for Toque Companion.

Safe mode creates pause, stop, and tare only.
Full controls mode adds resume, clear (dismiss ended job), and stop_recipe.
Availability strictly tracks robot read-only status and `state.can.<key>.allowed`.
"""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONTROL_MODE_FULL
from .coordinator import ToqueCompanionConfigEntry, ToqueCompanionCoordinator
from .entity import ToqueCompanionEntity, dig

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class ToqueCompanionButtonDescription(ButtonEntityDescription):
    """Button description mapping to an allowed Companion action."""

    action: str
    can_key: str


SAFE_BUTTONS: tuple[ToqueCompanionButtonDescription, ...] = (
    ToqueCompanionButtonDescription(
        key="pause",
        action="pause",
        can_key="pause",
        icon="mdi:pause-circle-outline",
    ),
    ToqueCompanionButtonDescription(
        key="stop",
        action="stop",
        can_key="stop",
        icon="mdi:stop-circle-outline",
    ),
    ToqueCompanionButtonDescription(
        key="tare",
        action="tare",
        can_key="tare",
        icon="mdi:scale-balance",
    ),
)

FULL_BUTTONS: tuple[ToqueCompanionButtonDescription, ...] = (
    ToqueCompanionButtonDescription(
        key="resume",
        action="resume",
        can_key="resume",
        icon="mdi:play-circle-outline",
    ),
    ToqueCompanionButtonDescription(
        key="clear",
        action="clear",
        can_key="clear",
        icon="mdi:check-circle-outline",
    ),
    ToqueCompanionButtonDescription(
        key="stop_recipe",
        action="stop_recipe",
        can_key="stopRecipe",
        icon="mdi:book-cancel-outline",
    ),
    ToqueCompanionButtonDescription(
        key="skip_preheat",
        action="skip_preheat",
        can_key="skipPreheat",
        icon="mdi:fast-forward-outline",
    ),
)

BUTTONS: tuple[ToqueCompanionButtonDescription, ...] = SAFE_BUTTONS


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ToqueCompanionConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up control buttons according to configured control mode."""
    coordinator = entry.runtime_data
    descriptions = (
        SAFE_BUTTONS + FULL_BUTTONS
        if coordinator.control_mode == CONTROL_MODE_FULL
        else SAFE_BUTTONS
    )
    async_add_entities(
        ToqueCompanionButton(coordinator, desc) for desc in descriptions
    )


class ToqueCompanionButton(ToqueCompanionEntity, ButtonEntity):
    """Control button whose availability follows robot read-only state and `state.can.<key>.allowed`."""

    entity_description: ToqueCompanionButtonDescription

    def __init__(
        self,
        coordinator: ToqueCompanionCoordinator,
        description: ToqueCompanionButtonDescription,
    ) -> None:
        super().__init__(coordinator, description.key, needs_base_sample=False)
        self.entity_description = description

    @property
    def available(self) -> bool:
        if not super().available or self.coordinator.robot_read_only:
            return False
        return bool(
            dig(
                self.coordinator.state,
                "can",
                self.entity_description.can_key,
                "allowed",
            )
        )

    async def async_press(self) -> None:
        await self.coordinator.async_machine_action(self.entity_description.action)
