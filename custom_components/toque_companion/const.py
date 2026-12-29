"""Constants for the Toque Companion integration."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

DOMAIN = "toque_companion"

CONF_TOKEN = "token"
CONF_PHONE_ID = "phone_id"
CONF_ROBOT_ID = "robot_id"
CONF_PAIRING_CODE = "pairing_code"
CONF_QR_TEXT = "qr_text"
CONF_SENSOR_ONLY = "sensor_only"
CONF_CONTROL_MODE = "control_mode"

CONTROL_MODE_READ_ONLY = "read_only"
CONTROL_MODE_SAFE = "safe"
CONTROL_MODE_FULL = "full"
CONTROL_MODES: tuple[str, ...] = (
    CONTROL_MODE_READ_ONLY,
    CONTROL_MODE_SAFE,
    CONTROL_MODE_FULL,
)
DEFAULT_CONTROL_MODE = CONTROL_MODE_SAFE
DEFAULT_CLIENT_NAME = "Home Assistant"

DEFAULT_PORT = 8088
SUPPORTED_PROTOCOL = 1
SERVICE_NAME = "toque-companion"

# Long-poll and reconnection timings (aligned with StateFollower.kt)
LONG_POLL_WAIT_S = 20
HTTP_CONNECT_TIMEOUT_S = 5.0
HTTP_READ_TIMEOUT_S = 10.0
COMMAND_TIMEOUT_S = 12.0  # Robot host call timeout is 5 s; allow margin without retrying
BACKOFF_MIN_S = 1.0
BACKOFF_MAX_S = 30.0

# Journal alert freshness (COMPANION.md section 5: ignore alerts older than 2 min)
MAX_ALERT_AGE_MS = 120_000

# Event types emitted by the cooking EventEntity (matching Companion journal `alert` values)
EVENT_TYPES: list[str] = [
    "waiting",
    "step_end",
    "job_end",
    "pause",
    "fault",
    "temp_reached",
]

# Allowed machine control actions by tier
SAFE_ACTIONS: frozenset[str] = frozenset({"pause", "stop", "tare"})
ALLOWED_ACTIONS: frozenset[str] = SAFE_ACTIONS
FULL_BUTTON_KEYS: frozenset[str] = frozenset(
    {"resume", "clear", "stop_recipe", "skip_preheat"}
)
SIMPLE_MACHINE_ACTIONS: frozenset[str] = frozenset(
    {"pause", "stop", "tare", "resume", "clear", "skip-preheat"}
)

# Recipe photo and notes limits (Toque 0.16.0+ POST /api/recipes/{id}/image|notes)
MAX_RECIPE_IMAGE_BYTES = 4 * 1024 * 1024
MAX_RECIPE_NOTES_CHARS = 2000
RECIPE_IMAGE_TYPES: tuple[str, ...] = ("image/jpeg", "image/png", "image/webp")
PHOTO_UPLOAD_TIMEOUT_S = 20.0

# Derived robot status enum values
ROBOT_STATUSES: list[str] = [
    "idle",
    "starting",
    "running",
    "paused",
    "stopping",
    "finished",
    "aborted",
    "fault",
]

LINK_STATES: list[str] = [
    "offline",
    "arming",
    "ready",
    "lost",
]


def resolve_control_mode(data: Mapping[str, Any]) -> str:
    """Resolve control mode from config entry data, migrating legacy sensor_only."""
    mode = data.get(CONF_CONTROL_MODE)
    if isinstance(mode, str) and mode in CONTROL_MODES:
        return mode
    if data.get(CONF_SENSOR_ONLY):
        return CONTROL_MODE_READ_ONLY
    return DEFAULT_CONTROL_MODE
