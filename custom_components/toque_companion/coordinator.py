"""Coordinator managing a single Companion long-poll loop and journal alerts."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import (
    CompanionApiError,
    CompanionAuthError,
    CompanionError,
    CompanionProofError,
    ToqueCompanionClient,
)
from .const import (
    BACKOFF_MAX_S,
    BACKOFF_MIN_S,
    CONTROL_MODE_FULL,
    CONTROL_MODE_READ_ONLY,
    CONTROL_MODES,
    DEFAULT_CONTROL_MODE,
    DOMAIN,
    EVENT_TYPES,
    LONG_POLL_WAIT_S,
    MAX_ALERT_AGE_MS,
    SAFE_ACTIONS,
)

_LOGGER = logging.getLogger(__name__)

type ToqueCompanionConfigEntry = ConfigEntry[ToqueCompanionCoordinator]


class ToqueCompanionCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Receives live state via a single long-poll loop and dispatches commands."""

    config_entry: ToqueCompanionConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ToqueCompanionConfigEntry,
        client: ToqueCompanionClient,
        initial_state: dict[str, Any],
        *,
        control_mode: str = DEFAULT_CONTROL_MODE,
        sensor_only: bool | None = None,
        wait_seconds: int = LONG_POLL_WAIT_S,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
        utc_now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=None,
        )
        self.client = client
        if sensor_only is True:
            resolved_mode = CONTROL_MODE_READ_ONLY
        elif control_mode in CONTROL_MODES:
            resolved_mode = control_mode
        else:
            resolved_mode = DEFAULT_CONTROL_MODE
        self.control_mode: str = resolved_mode
        self._wait_seconds = wait_seconds
        self._sleep = sleep
        self._clock = clock
        self._utc_now = utc_now

        self.state: dict[str, Any] = initial_state
        self.data = initial_state
        self.robot_available: bool = True
        self.last_error: str | None = None
        self.state_received_monotonic: float = self._clock()
        self.estimated_end_utc: datetime | None = None

        self._follow_task: asyncio.Task[None] | None = None
        self._event_listeners: list[Callable[[str, dict[str, Any]], None]] = []

        # Journal alert tracking (no historical replay on startup)
        self._last_journal_seq: int = self._extract_journal_seq(initial_state)
        self._last_alert_wall_ms: int = int(initial_state.get("serverTime") or 0)
        # Bumped when a recipe photo is uploaded via HA (Toque does not bump revision)
        self.recipe_image_version: int = 0
        self.uploaded_image_recipe_ids: set[str] = set()

        self._update_estimated_end(initial_state)

    @property
    def sensor_only(self) -> bool:
        """True when configured in read-only mode (no button entities / commands)."""
        return self.control_mode == CONTROL_MODE_READ_ONLY

    @property
    def robot_read_only(self) -> bool:
        """True when the robot itself has locked this pairing to read-only."""
        me = self.state.get("me")
        return bool(isinstance(me, dict) and me.get("readOnly"))

    @property
    def standby(self) -> bool:
        """True when the robot reports its base is in deep sleep."""
        machine = self.state.get("machine")
        return bool(isinstance(machine, dict) and machine.get("standby"))

    # ------------------------------------------------------------------ lifecycle

    def async_start(self) -> None:
        """Start the single long-poll background task (idempotent)."""
        if self._follow_task is not None and not self._follow_task.done():
            return
        self._follow_task = self.hass.async_create_background_task(
            self._follow_loop(),
            name=f"{DOMAIN}_{self.config_entry.entry_id}_follow",
        )

    async def async_stop(self) -> None:
        """Cancel and await the long-poll background task."""
        task = self._follow_task
        self._follow_task = None
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    # ------------------------------------------------------------------ event bus

    def async_add_event_listener(
        self, listener: Callable[[str, dict[str, Any]], None]
    ) -> Callable[[], None]:
        """Register a listener for journal alert events."""
        self._event_listeners.append(listener)

        @callback
        def _remove() -> None:
            if listener in self._event_listeners:
                self._event_listeners.remove(listener)

        return _remove

    def _emit_alert(self, alert_type: str, data: dict[str, Any]) -> None:
        for listener in list(self._event_listeners):
            listener(alert_type, data)

    # ------------------------------------------------------------------ long-poll loop

    async def _follow_loop(self) -> None:
        """Follow state changes via GET /api/state?since=<rev>&wait=<S>&replace=1."""
        since: int | None = self._extract_revision(self.state)
        delay = BACKOFF_MIN_S

        while True:
            try:
                state = await self.client.get_state(
                    since=since,
                    wait=self._wait_seconds,
                    replace=True,
                )
            except asyncio.CancelledError:
                return
            except CompanionAuthError:
                _LOGGER.warning(
                    "Toque Companion rejected the bearer token for %s:%s; starting reauthentication",
                    self.client.host,
                    self.client.port,
                )
                self._mark_unavailable("unauthorized")
                self.config_entry.async_start_reauth(self.hass)
                return
            except CompanionProofError as err:
                since = None
                self.client.invalidate_proof()
                if self.robot_available or self.last_error != "proof_failed":
                    _LOGGER.warning(
                        "Toque Companion proof failed at %s:%s (%s). "
                        "Bearer token was NOT sent. Either the robot IP changed or this "
                        "client was removed on the robot.",
                        self.client.host,
                        self.client.port,
                        err,
                    )
                self._mark_unavailable("proof_failed")
                await self._sleep(delay)
                delay = min(delay * 2, BACKOFF_MAX_S)
                continue
            except CompanionError as err:
                since = None
                self.client.invalidate_proof()
                if self.robot_available:
                    _LOGGER.debug(
                        "Toque Companion unreachable at %s:%s: %s",
                        self.client.host,
                        self.client.port,
                        err,
                    )
                self._mark_unavailable(type(err).__name__)
                await self._sleep(delay)
                delay = min(delay * 2, BACKOFF_MAX_S)
                continue
            except Exception as err:  # noqa: BLE001 - guard background loop
                since = None
                self.client.invalidate_proof()
                _LOGGER.exception("Unexpected error in Toque Companion follow loop: %s", err)
                self._mark_unavailable(type(err).__name__)
                await self._sleep(delay)
                delay = min(delay * 2, BACKOFF_MAX_S)
                continue

            delay = BACKOFF_MIN_S
            was_unavailable = not self.robot_available
            new_rev = self._extract_revision(state)
            changed = was_unavailable or since is None or new_rev != since
            since = new_rev

            self._apply_state(state)
            if changed:
                self.async_set_updated_data(state)

            await self._sync_journal(state)

    def _apply_state(self, state: dict[str, Any]) -> None:
        self.state = state
        self.robot_available = True
        self.last_error = None
        self.state_received_monotonic = self._clock()
        self._update_estimated_end(state)

    def _mark_unavailable(self, reason: str) -> None:
        changed = self.robot_available or self.last_error != reason
        self.robot_available = False
        self.last_error = reason
        self.estimated_end_utc = None
        if changed:
            self.async_update_listeners()

    def _update_estimated_end(self, state: dict[str, Any]) -> None:
        """Compute stable estimated end timestamp while job.counting is True."""
        job = state.get("job")
        if not isinstance(job, dict) or not job.get("counting"):
            self.estimated_end_utc = None
            return
        remaining_ms = job.get("remainingMs")
        if not isinstance(remaining_ms, (int, float)) or remaining_ms <= 0:
            self.estimated_end_utc = None
            return
        candidate = (self._utc_now() + timedelta(milliseconds=int(remaining_ms))).replace(
            microsecond=0
        )
        # Avoid recorder jitter when temperature ticks arrive during normal countdown
        if (
            self.estimated_end_utc is None
            or abs((candidate - self.estimated_end_utc).total_seconds()) >= 2.0
        ):
            self.estimated_end_utc = candidate

    async def _sync_journal(self, state: dict[str, Any]) -> None:
        """Fetch new journal entries when journalSeq advances or resets."""
        seq = self._extract_journal_seq(state)
        if seq == self._last_journal_seq:
            return

        server_time = int(state.get("serverTime") or 0)
        restarted = seq < self._last_journal_seq
        after = 0 if restarted else self._last_journal_seq

        if seq == 0:
            self._last_journal_seq = 0
            return

        try:
            page = await self.client.get_journal(after=after, limit=100)
        except CompanionError as err:
            _LOGGER.debug("Failed to fetch Companion journal: %s", err)
            return

        entries = page.get("entries")
        if not isinstance(entries, list):
            self._last_journal_seq = seq
            return

        highest_seq = 0 if restarted else self._last_journal_seq
        # Entries arrive newest-first; emit in chronological order
        for entry in reversed(entries):
            if not isinstance(entry, dict):
                continue
            entry_seq = int(entry.get("seq") or 0)
            if entry_seq > highest_seq:
                highest_seq = entry_seq

            alert = entry.get("alert")
            if not isinstance(alert, str) or alert not in EVENT_TYPES:
                continue

            entry_at = int(entry.get("at") or 0)
            # Skip stale alerts (> 2 minutes old) or pre-restart alerts
            if server_time > 0 and entry_at > 0 and (server_time - entry_at) > MAX_ALERT_AGE_MS:
                continue
            if restarted and entry_at > 0 and entry_at <= self._last_alert_wall_ms:
                continue

            if entry_at > self._last_alert_wall_ms:
                self._last_alert_wall_ms = entry_at

            origin = entry.get("origin") if isinstance(entry.get("origin"), dict) else {}
            self._emit_alert(
                alert,
                {
                    "seq": entry_seq,
                    "kind": str(entry.get("kind") or ""),
                    "text": str(entry.get("text") or ""),
                    "detail": str(entry.get("detail") or ""),
                    "step_index": entry.get("stepIndex", -1),
                    "origin_kind": str(origin.get("kind") or ""),
                    "origin_name": str(origin.get("name") or ""),
                },
            )

        self._last_journal_seq = max(highest_seq, seq)

    # ------------------------------------------------------------------ actions & refresh

    async def async_refresh_state(self) -> dict[str, Any] | None:
        """Fetch immediate state (bypassing long-poll since) to resync flags such as readOnly."""
        try:
            state = await self.client.get_state()
        except CompanionError as err:
            _LOGGER.debug("Failed to refresh Toque state: %s", err)
            return None
        self._apply_state(state)
        self.async_set_updated_data(state)
        return state

    async def _execute_command(
        self,
        action_name: str,
        *,
        require_full: bool,
        call: Callable[[], Awaitable[dict[str, Any]]],
    ) -> None:
        """Validate tier & robot read-only policy and execute a Companion command."""
        if self.control_mode == CONTROL_MODE_READ_ONLY:
            raise HomeAssistantError(
                "Integration is configured in read-only mode; machine commands are disabled"
            )
        if require_full and self.control_mode != CONTROL_MODE_FULL:
            raise HomeAssistantError(
                f"Action '{action_name}' requires Full controls mode (enable via Reconfigure)"
            )
        if not self.robot_available:
            raise HomeAssistantError("Toque robot is unavailable")
        if self.robot_read_only:
            raise HomeAssistantError(
                "Robot has restricted this Home Assistant pairing to read-only; "
                "re-enable controls on the robot screen"
            )

        try:
            await call()
        except CompanionAuthError as err:
            self._mark_unavailable("unauthorized")
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError("Robot rejected pairing token") from err
        except CompanionProofError as err:
            self._mark_unavailable("proof_failed")
            raise HomeAssistantError(
                "Robot identity proof failed; command was not sent"
            ) from err
        except CompanionApiError as err:
            if err.is_read_only:
                await self.async_refresh_state()
                raise HomeAssistantError(
                    "Robot refused command because this pairing is read-only; "
                    "re-enable controls on the robot screen"
                ) from err
            if err.is_timeout_or_no_answer:
                raise HomeAssistantError(
                    f"Robot did not confirm '{action_name}' ({err.code}); not retrying automatically"
                ) from err
            detail = err.message or err.code
            raise HomeAssistantError(f"Robot refused '{action_name}': {detail}") from err
        except CompanionError as err:
            raise HomeAssistantError(
                f"Failed to send '{action_name}' to robot: {err}"
            ) from err

    async def async_machine_action(self, action: str) -> None:
        """Send an allowed button command (`pause`/`stop`/`tare` in safe; +`resume`/`clear`/`stop_recipe` in full).

        Never retries automatically: a 504 timeout/no_answer may mean the
        command was already applied by the robot.
        """
        if action in SAFE_ACTIONS:
            await self._execute_command(
                action,
                require_full=False,
                call=lambda: self.client.machine_action(action),
            )
            return
        if action in ("resume", "clear"):
            await self._execute_command(
                action,
                require_full=True,
                call=lambda: self.client.machine_action(action),
            )
            return
        if action == "stop_recipe":
            await self._execute_command(
                action,
                require_full=True,
                call=self.client.stop_recipe,
            )
            return
        if action == "skip_preheat":
            await self._execute_command(
                action,
                require_full=True,
                call=self.client.skip_preheat,
            )
            return
        raise HomeAssistantError(f"Action not permitted: {action}")

    async def async_start_manual_cooking(
        self,
        *,
        seconds: int,
        temp_c: int,
        speed: int,
        reverse: bool = False,
        accessory: str = "BLADE",
    ) -> None:
        """Start a manual cooking job (Full controls mode only)."""
        await self._execute_command(
            "start_manual_cooking",
            require_full=True,
            call=lambda: self.client.start_manual_cooking(
                seconds=seconds,
                temp_c=temp_c,
                speed=speed,
                reverse=reverse,
                accessory=accessory,
            ),
        )

    async def async_adjust_cooking(
        self,
        *,
        speed: int | None = None,
        temp_c: int | None = None,
        total_seconds: int | None = None,
        add_seconds: int | None = None,
        reverse: bool | None = None,
    ) -> None:
        """Adjust a running or paused manual job (Full controls mode only)."""
        await self._execute_command(
            "adjust_cooking",
            require_full=True,
            call=lambda: self.client.adjust_cooking(
                speed=speed,
                temp_c=temp_c,
                total_seconds=total_seconds,
                add_seconds=add_seconds,
                reverse=reverse,
            ),
        )

    async def async_send_recipe(
        self, recipe_id: str, *, only_if_idle: bool = False
    ) -> None:
        """Send a recipe to wait on the robot home screen (Full controls mode only)."""
        await self._execute_command(
            "send_recipe",
            require_full=True,
            call=lambda: self.client.send_recipe(
                recipe_id, only_if_idle=only_if_idle
            ),
        )

    async def async_remove_waiting_recipe(self) -> None:
        """Remove the waiting recipe from the robot home screen (Full controls mode only)."""
        await self._execute_command(
            "remove_waiting_recipe",
            require_full=True,
            call=self.client.remove_waiting_recipe,
        )

    async def async_set_recipe_notes(self, recipe_id: str, notes: str) -> None:
        """Replace or clear notes on an own recipe (Full controls mode only)."""
        await self._execute_command(
            "set_recipe_notes",
            require_full=True,
            call=lambda: self.client.set_recipe_notes(recipe_id, notes),
        )

    async def async_set_recipe_image(
        self,
        recipe_id: str,
        image_bytes: bytes,
        content_type: str = "image/jpeg",
    ) -> None:
        """Upload a photo for an own recipe and invalidate image cache (Full controls mode)."""
        await self._execute_command(
            "set_recipe_image",
            require_full=True,
            call=lambda: self.client.set_recipe_image(
                recipe_id, image_bytes, content_type
            ),
        )
        # Toque does not bump state.revision on photo uploads
        self.uploaded_image_recipe_ids.add(recipe_id.strip())
        self.recipe_image_version += 1
        self.async_update_listeners()

    async def async_fetch_recipe_image(
        self, recipe_id: str
    ) -> tuple[bytes, str] | None:
        """Fetch recipe image bytes, triggering reauth on 401 and returning None on errors."""
        try:
            return await self.client.get_recipe_image(recipe_id)
        except CompanionAuthError:
            self._mark_unavailable("unauthorized")
            self.config_entry.async_start_reauth(self.hass)
            return None
        except CompanionError as err:
            _LOGGER.debug(
                "Failed to fetch recipe image for %s: %s", recipe_id, err
            )
            return None

    async def async_set_appearance(
        self, *, accent: str | None = None, theme: str | None = None
    ) -> None:
        """Change robot accent color and/or theme (Safe or Full controls mode)."""
        await self._execute_command(
            "set_appearance",
            require_full=False,
            call=lambda: self.client.set_appearance(accent=accent, theme=theme),
        )

    # ------------------------------------------------------------------ helpers

    @property
    def base_data_valid(self) -> bool:
        """True when robot is reachable and base has a valid sample."""
        if not self.robot_available:
            return False
        machine = self.state.get("machine")
        if not isinstance(machine, dict):
            return False
        if machine.get("link") in ("OFFLINE", "LOST"):
            return False
        return bool(machine.get("hasSample"))

    @staticmethod
    def _extract_revision(state: dict[str, Any]) -> int | None:
        rev = state.get("revision")
        return int(rev) if isinstance(rev, int) else None

    @staticmethod
    def _extract_journal_seq(state: dict[str, Any]) -> int:
        seq = state.get("journalSeq")
        return int(seq) if isinstance(seq, int) else 0
