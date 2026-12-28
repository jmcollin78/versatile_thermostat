""" Implements the Timed Preset Feature Manager """

# pylint: disable=line-too-long

import math
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from functools import partial
from typing import Any

from homeassistant.core import (
    HomeAssistant,
    callback,
)
from homeassistant.helpers.event import async_track_point_in_time

from vtherm_api.log_collector import get_vtherm_logger
from .const import *  # pylint: disable=wildcard-import, unused-wildcard-import
from .commons_type import ConfigData

from .commons import write_event_log

from .base_manager import BaseFeatureManager
from .vtherm_preset import VThermPreset


_LOGGER = get_vtherm_logger(__name__)

MAX_PRESET_EXPIRATION_HOLD_SEC = 30.0


class FeatureTimedPresetManager(BaseFeatureManager):
    """The implementation of the TimedPreset feature.

    This feature allows forcing a preset for a given duration.

    The forced preset is an effective preset only: the desired preset
    (requested_state.preset) is never changed by this manager, so the preset in force
    when the timed preset ends is the one the thermostat applies. A preset selected
    during the timer therefore survives its end, and a manual override reverts to the
    desired preset it displaced.
    """

    unrecorded_attributes = frozenset(
        {
            "timed_preset_manager",
        }
    )

    def __init__(self, vtherm: Any, hass: HomeAssistant):
        """Init of a featureManager"""
        super().__init__(vtherm, hass)

        self._is_timed_preset_active: bool = False
        self._timed_preset: VThermPreset | None = None
        # The desired preset displaced by a temporary manual change, restored when the
        # manual override ends. It is only set for a manual-override lineage: its
        # presence is what tells an override apart from a plain timed preset.
        self._manual_override_revert_preset: VThermPreset | None = None
        self._timed_preset_end_time: datetime | None = None
        self._cancel_timer: Any | None = None
        self._expiration_paused: bool = False
        # Generic expiration holds: token -> (origin, cancel callback of the hold limit timer)
        self._expiration_holds: dict[str, tuple[str, Any]] = {}
        self._manual_override_duration_min: int = 0
        # Manual override: a timed preset of NONE started by a manual temperature change
        self._is_manual_override: bool = False
        # The regular timed preset interrupted by the manual override, to resume it at the end
        self._resume_preset: VThermPreset | None = None
        self._resume_end_time: datetime | None = None
        # Awaited before an expiration ends the timed preset
        self._expiration_notifier: Callable[[], Awaitable[None]] | None = None

    def set_expiration_notifier(self, notifier: Callable[[], Awaitable[None]] | None) -> None:
        """Set the coroutine function awaited before an expiration ends the timed preset."""
        self._expiration_notifier = notifier

    @overrides
    def post_init(self, entry_infos: ConfigData):
        """Reinit of the manager"""
        # The timed preset feature is always available, no configuration needed
        # The manual override duration comes from the advanced configuration (0 = disabled)
        self._manual_override_duration_min = int(entry_infos.get(CONF_MANUAL_OVERRIDE_DURATION_MIN) or 0)

    @overrides
    async def start_listening(self):
        """Start listening - nothing to listen to for this feature"""
        pass

    @overrides
    def stop_listening(self):
        """Stop listening and remove the eventual timer still running"""
        self._cancel_timed_preset_timer()
        self._clear_expiration_holds()
        super().stop_listening()

    @callback
    def restore_state(self, old_state: Any):
        """Implement the restoration hook to re-populate timed presets after restart."""

        # 1. Retrieve the persistence dictionary from attributes
        # Matches the key used in add_custom_attributes
        manager_attr = old_state.attributes.get("timed_preset_manager")
        if not manager_attr or not manager_attr.get("is_active"):
            return

        end_time_str = manager_attr.get("end_time")
        preset_str = manager_attr.get("preset")
        legacy_original_preset_str = manager_attr.get("original_preset")

        if not end_time_str or not preset_str:
            return

        try:
            # 2. Parse everything into locals first: a corrupt value must leave the manager untouched
            end_time = datetime.fromisoformat(end_time_str)
            now = self._vtherm.now
            timed_preset = VThermPreset(preset_str)
            is_manual_override = bool(manager_attr.get("is_manual_override", False))
            # The original_preset attribute only describes the desired preset displaced by
            # a manual change. For a plain timed preset it was a pre-timer snapshot that no
            # longer drives anything, so it is ignored and the desired preset restored from
            # requested_state is authoritative.
            manual_override_revert_preset = VThermPreset(legacy_original_preset_str) if is_manual_override and legacy_original_preset_str else None
            resume_preset_str = manager_attr.get("resume_preset")
            resume_end_time_str = manager_attr.get("resume_end_time")
            resume_preset = VThermPreset(resume_preset_str) if resume_preset_str else None
            resume_end_time = datetime.fromisoformat(resume_end_time_str) if resume_end_time_str else None

            # 3. Re-populate internal manager variables
            self._is_timed_preset_active = True
            self._timed_preset = timed_preset
            self._manual_override_revert_preset = manual_override_revert_preset
            self._timed_preset_end_time = end_time
            self._is_manual_override = is_manual_override
            self._resume_preset = resume_preset
            self._resume_end_time = resume_end_time

            # 4. Reschedule the expiration task if time remains
            if end_time > now:
                # The desired preset is not overwritten: the effective preset is derived by
                # StateManager, which keeps the timed preset in force until its end.
                _LOGGER.info("%s - Resuming timed preset %s. Reverting at %s", self, preset_str, end_time)
                self._cancel_timer = async_track_point_in_time(
                    self._hass,
                    self._async_timed_preset_expired,
                    self._timed_preset_end_time,
                )
            else:
                _LOGGER.info("%s - Timed preset expired during downtime. Cleanup will follow.", self)
                # The existing safety check in refresh_state() will handle the cleanup
                # and revert to requested_state during the startup cycle.
        except (ValueError, TypeError) as err:
            _LOGGER.error("%s - Failed to restore timed preset state: %s", self, err)

    @overrides
    async def refresh_state(self) -> bool:
        """Check if the timed preset is still active.
        Return True if timed preset is active"""

        if not self._is_timed_preset_active:
            return False

        if self._is_expiration_held:
            return True

        # Check if the timer has expired (safety check in case timer callback failed)
        if self._timed_preset_end_time and self._vtherm.now >= self._timed_preset_end_time:
            _LOGGER.debug("%s - timed preset has expired (safety check)", self)
            await self._end_timed_preset()
            return False

        return self._is_timed_preset_active

    async def set_timed_preset(self, preset: VThermPreset, duration_minutes: float) -> bool:
        """Set a preset for a given duration in minutes.

        Args:
            preset: The preset to apply temporarily
            duration_minutes: The duration in minutes

        Returns:
            True if the timed preset was set successfully, False otherwise
        """
        if duration_minutes <= 0:
            _LOGGER.warning("%s - duration must be positive, got %s", self, duration_minutes)
            return False

        if preset not in self._vtherm.vtherm_preset_modes and preset not in [VThermPreset.NONE]:
            _LOGGER.warning("%s - preset %s is not available for this thermostat", self, preset)
            return False

        # Cancel any existing timer
        self._cancel_timed_preset_timer()

        # A regular timed preset is only an effective override; the desired preset
        # remains in requested_state and is applied when this timer ends.
        # A timed preset set during a manual override replaces it: the displaced desired
        # preset is dropped, so the end of this timed preset applies the desired preset.
        self._is_manual_override = False
        self._manual_override_revert_preset = None
        self._resume_preset = None
        self._resume_end_time = None

        await self._activate_timed_preset(preset, self._vtherm.now + timedelta(minutes=duration_minutes), duration_minutes)
        return True

    def can_start_manual_override(self, previous_preset: VThermPreset | None) -> bool:
        """Return True if a manual change from previous_preset would start a manual override.

        Args:
            previous_preset: The requested preset before the manual change
        """
        if self._manual_override_duration_min <= 0:
            return False
        return self._is_timed_preset_active or (previous_preset is not None and previous_preset != VThermPreset.NONE)

    async def start_manual_override(self, previous_preset: VThermPreset | None, command_cause: str | None = None) -> bool:
        """Start a manual override after a manual temperature change.

        The manual override is a timed preset of NONE which reverts to the previous preset
        (or resumes the interrupted timed preset) when the configured duration expires.

        Args:
            previous_preset: The requested preset before the manual change
            command_cause: The cause given to the VTherm state update (e.g. an underlying setpoint change)

        Returns:
            True if the manual override was started, False if it is disabled or there is nothing to revert to
        """
        if not self.can_start_manual_override(previous_preset):
            return False

        duration_minutes = self._manual_override_duration_min
        self._cancel_timed_preset_timer()

        if not self._is_timed_preset_active:
            self._manual_override_revert_preset = previous_preset
        elif not self._is_manual_override:
            # A regular timed preset is interrupted: remember it to resume it later
            self._resume_preset = self._timed_preset
            self._resume_end_time = self._timed_preset_end_time
        # else a manual override is already active: keep the displaced preset and the resume record

        self._is_manual_override = True
        await self._activate_timed_preset(VThermPreset.NONE, self._vtherm.now + timedelta(minutes=duration_minutes), duration_minutes, command_cause)
        return True

    async def _activate_timed_preset(self, preset: VThermPreset, end_time: datetime, duration_minutes: float, command_cause: str | None = None):
        """Activate the timed preset until end_time, schedule its end and update the VTherm.

        The desired preset is not written: the effective preset is derived by StateManager
        from the active timed preset, and the desired preset stays owned by the user or
        the caller. Writing it here would overwrite a preset selected during the timer.
        """
        self._timed_preset = preset
        self._timed_preset_end_time = end_time
        self._is_timed_preset_active = True
        # A new timer is scheduled below: an expiration paused by a pending underlying setpoint no longer applies
        self._expiration_paused = False

        # Schedule the end of timed preset
        self._cancel_timer = async_track_point_in_time(
            self._hass,
            self._async_timed_preset_expired,
            self._timed_preset_end_time,
        )

        write_event_log(
            _LOGGER,
            self._vtherm,
            f"{'Manual override' if self._is_manual_override else 'Timed preset'} started: {preset} for {duration_minutes} minutes until {self._timed_preset_end_time}",
        )

        # Send an event
        self._vtherm.send_event(
            event_type=EventType.TIMED_PRESET_EVENT,
            data={
                "type": "start",
                "name": self.name,
                "preset": str(preset),
                "duration_minutes": duration_minutes,
                "end_time": self._timed_preset_end_time.isoformat(),
                "original_preset": str(self._reported_original_preset),
                "manual_override": self._is_manual_override,
            },
        )

        # Force update of the thermostat state
        self._vtherm.requested_state.force_changed()
        await self._vtherm.update_states(force=True, _command_cause=command_cause)

        self._vtherm.update_custom_attributes()

    async def cancel_timed_preset(self) -> bool:
        """Cancel the current timed preset if active.

        Returns:
            True if a timed preset was cancelled, False if none was active
        """
        if not self._is_timed_preset_active:
            return False

        await self._end_timed_preset(cancelled=True)
        return True

    @callback
    async def _async_timed_preset_expired(self, expiration: datetime):
        """Called when the timed preset timer expires."""
        if self._is_expiration_held or expiration != self._timed_preset_end_time:
            return
        _LOGGER.debug("%s - timed preset timer expired", self)
        await self._end_timed_preset()

    async def async_hold_preset_expiration(self, origin: str, max_hold_sec: float) -> str:
        """Suspend the processing of the timed-preset expiration and return an opaque token.

        The expiration date is unchanged. The hold is released at the latest after
        MAX_PRESET_EXPIRATION_HOLD_SEC seconds.

        Args:
            origin: A non-empty identifier of the holder, for logging
            max_hold_sec: The requested hold duration in seconds, finite and positive

        Raises:
            ValueError: If origin or max_hold_sec is invalid
        """
        if not isinstance(origin, str) or not origin.strip():
            raise ValueError(f"origin must be a non-empty string, got {origin!r}")
        if isinstance(max_hold_sec, bool) or not isinstance(max_hold_sec, (int, float)) or not math.isfinite(max_hold_sec) or max_hold_sec <= 0:
            raise ValueError(f"max_hold_sec must be a finite positive number, got {max_hold_sec!r}")

        hold_sec = min(float(max_hold_sec), MAX_PRESET_EXPIRATION_HOLD_SEC)
        token = uuid.uuid4().hex
        cancel_limit = async_track_point_in_time(
            self._hass,
            partial(self._async_expiration_hold_limit_reached, token),
            self._vtherm.now + timedelta(seconds=hold_sec),
        )
        self._expiration_holds[token] = (origin, cancel_limit)
        _LOGGER.debug("%s - timed preset expiration held by %s for %.1f s", self, origin, hold_sec)
        return token

    async def async_release_preset_expiration(self, token: str) -> None:
        """Release one expiration hold. Unknown or already released tokens are ignored.

        When the last hold is released, an elapsed expiration is applied at once
        and a future one is scheduled again.

        Args:
            token: The token returned by async_hold_preset_expiration
        """
        hold = self._expiration_holds.pop(token, None)
        if hold is None:
            return
        origin, cancel_limit = hold
        cancel_limit()
        _LOGGER.debug("%s - timed preset expiration released by %s", self, origin)
        if self._is_expiration_held or not self._is_timed_preset_active or self._timed_preset_end_time is None:
            return

        self._cancel_timed_preset_timer()
        if self._timed_preset_end_time <= self._vtherm.now:
            await self._end_timed_preset()
        else:
            self._schedule_expiration_timer()

    @callback
    def release_expiration_holds_on_intention_change(self):
        """Release every generic expiration hold because the thermostat intention changed.

        Never ends the timed preset synchronously: a pending expiration is
        scheduled on the event loop. The legacy pause is not affected.
        """
        if not self._expiration_holds:
            return
        self._clear_expiration_holds()
        if self._expiration_paused or not self._is_timed_preset_active or self._timed_preset_end_time is None:
            return
        self._cancel_timed_preset_timer()
        self._schedule_expiration_timer()

    async def _async_expiration_hold_limit_reached(self, token: str, _now: datetime):
        """Release a hold that reached the core limit."""
        hold = self._expiration_holds.get(token)
        if hold is None:
            return
        _LOGGER.info("%s - timed preset expiration hold by %s reached its limit", self, hold[0])
        await self.async_release_preset_expiration(token)

    def _clear_expiration_holds(self):
        """Drop every generic hold and cancel its limit timer."""
        holds = self._expiration_holds
        self._expiration_holds = {}
        for _, cancel_limit in holds.values():
            cancel_limit()

    def _schedule_expiration_timer(self):
        """Schedule the expiration of the current timed preset. A past end time fires on the next loop iteration."""
        self._cancel_timer = async_track_point_in_time(
            self._hass,
            self._async_timed_preset_expired,
            self._timed_preset_end_time,
        )

    @property
    def _is_expiration_held(self) -> bool:
        """Return True if the legacy pause or a generic hold suspends the expiration."""
        return self._expiration_paused or bool(self._expiration_holds)

    def pause_expiration(self):
        """Pause expiration while a valid underlying setpoint candidate is debounced."""
        if not self._is_timed_preset_active or self._expiration_paused:
            return
        self._cancel_timed_preset_timer()
        self._expiration_paused = True

    def resume_expiration(self):
        """Resume a paused timed preset if its underlying candidate was not adopted."""
        if not self._expiration_paused:
            return
        self._expiration_paused = False
        if not self._is_timed_preset_active or self._timed_preset_end_time is None:
            return
        if self._timed_preset_end_time > self._vtherm.now:
            self._cancel_timer = async_track_point_in_time(
                self._hass,
                self._async_timed_preset_expired,
                self._timed_preset_end_time,
            )
        else:
            self._hass.async_create_task(self._async_timed_preset_expired(self._timed_preset_end_time))

    async def _end_timed_preset(self, cancelled: bool = False):
        """End the timed preset and apply the desired preset in force.
        At the end of a manual override, the interrupted timed preset is resumed if it is not over."""
        if not self._is_timed_preset_active:
            return

        if not cancelled and self._expiration_notifier is not None:
            end_time = self._timed_preset_end_time
            await self._expiration_notifier()
            # The awaited hook may have replaced, ended or held the timed preset
            if not self._is_timed_preset_active or self._timed_preset_end_time != end_time or self._expiration_paused:
                return
            self._clear_expiration_holds()

        old_preset = self._timed_preset
        was_manual_override = self._is_manual_override
        override_revert_preset = self._manual_override_revert_preset
        resume_preset = self._resume_preset
        resume_end_time = self._resume_end_time

        # Cancel the timer if still active
        self._cancel_timed_preset_timer()

        # An explicit cancel never resumes: it goes back to the desired preset
        resume = was_manual_override and not cancelled and resume_preset is not None and resume_end_time is not None and resume_end_time > self._vtherm.now

        # Only a manual-override lineage writes a preset back: it restores the desired
        # preset the temporary manual change displaced. A plain timed preset writes
        # nothing, so calculate_current_preset falls back to the desired preset in force.
        if not resume and override_revert_preset is not None:
            self._vtherm.requested_state.set_preset(override_revert_preset)

        # Reset state
        self._reset_state()

        write_event_log(
            _LOGGER,
            self._vtherm,
            f"{'Manual override' if was_manual_override else 'Timed preset'} ended: {old_preset} {'(cancelled)' if cancelled else '(expired)'}",
        )

        # Send an event
        self._vtherm.send_event(
            event_type=EventType.TIMED_PRESET_EVENT,
            data={
                "type": "end",
                "name": self.name,
                "preset": str(old_preset),
                "cause": "cancelled" if cancelled else "expired",
                "restored_preset": str(resume_preset if resume else self._vtherm.requested_state.preset),
                "manual_override": was_manual_override,
            },
        )

        if resume:
            # Resume the interrupted timed preset until its own end time, keeping the
            # desired preset its lineage displaced so it is applied when it ends
            self._manual_override_revert_preset = override_revert_preset
            remaining_minutes = (resume_end_time - self._vtherm.now).total_seconds() / 60
            await self._activate_timed_preset(resume_preset, resume_end_time, remaining_minutes)
            return

        # Force update of the thermostat state to apply the desired preset
        self._vtherm.requested_state.force_changed()
        await self._vtherm.update_states(force=True)

        self._vtherm.update_custom_attributes()

    def cancel_manual_override_without_revert(self, selected_preset: VThermPreset | None = None):
        """Drop the manual override without restoring the original preset.
        Used when the user selects a preset during the manual override: the selected preset applies.
        The end event has the cause "preset_selected" and its restored_preset is the selected preset
        (None when not given). The HA attributes and state are refreshed at once, so that a
        cancelled override is never shown (nor restored after a restart) when the state does not change.

        Args:
            selected_preset: The preset selected by the user, reported in the end event
        """
        if not self._is_timed_preset_active or not self._is_manual_override:
            return

        old_preset = self._timed_preset
        self._cancel_timed_preset_timer()
        self._reset_state()
        # The selected preset can be the displaced one: the desired preset then does not change
        self._vtherm.requested_state.force_changed()

        write_event_log(_LOGGER, self._vtherm, f"Manual override ended: {old_preset} (cancelled by a preset change)")

        self._vtherm.send_event(
            event_type=EventType.TIMED_PRESET_EVENT,
            data={
                "type": "end",
                "name": self.name,
                "preset": str(old_preset),
                "cause": "preset_selected",
                "restored_preset": str(selected_preset) if selected_preset is not None else None,
                "manual_override": True,
            },
        )

        self._vtherm.update_custom_attributes()
        self._vtherm.async_write_ha_state()

    def cancel_without_revert(self, cause: str = "underlying_setpoint"):
        """Cancel a timed preset without restoring its previous preset.

        Args:
            cause: The cause reported in the end event
        """
        if not self._is_timed_preset_active:
            return

        old_preset = self._timed_preset
        was_manual_override = self._is_manual_override
        self._cancel_timed_preset_timer()
        self._reset_state()
        write_event_log(_LOGGER, self._vtherm, f"Timed preset ended: {old_preset} (cancelled without revert: {cause})")
        self._vtherm.send_event(
            event_type=EventType.TIMED_PRESET_EVENT,
            data={
                "type": "end",
                "name": self.name,
                "preset": str(old_preset),
                "cause": cause,
                "restored_preset": str(VThermPreset.NONE),
                "manual_override": was_manual_override,
            },
        )

    def _reset_state(self):
        """Reset the timed preset and manual override state"""
        self._is_timed_preset_active = False
        self._timed_preset = None
        self._manual_override_revert_preset = None
        self._timed_preset_end_time = None
        self._is_manual_override = False
        self._resume_preset = None
        self._resume_end_time = None
        self._expiration_paused = False

    def _cancel_timed_preset_timer(self):
        """Cancel the timed preset timer if active."""
        if self._cancel_timer:
            self._cancel_timer()
            self._cancel_timer = None

    def capture_runtime_state(self) -> tuple:
        """Return the timed preset and manual override state, to restore it after a failed change."""
        return (
            self._is_timed_preset_active,
            self._timed_preset,
            self._manual_override_revert_preset,
            self._timed_preset_end_time,
            self._is_manual_override,
            self._resume_preset,
            self._resume_end_time,
            self._expiration_paused,
        )

    def restore_runtime_state(self, state: tuple):
        """Restore a state returned by capture_runtime_state, with its expiration timer."""
        self._cancel_timed_preset_timer()
        (
            self._is_timed_preset_active,
            self._timed_preset,
            self._manual_override_revert_preset,
            self._timed_preset_end_time,
            self._is_manual_override,
            self._resume_preset,
            self._resume_end_time,
            self._expiration_paused,
        ) = state
        if self._is_timed_preset_active and not self._expiration_paused and self._timed_preset_end_time is not None:
            self._schedule_expiration_timer()

    def add_custom_attributes(self, extra_state_attributes: dict[str, Any]):
        """Add some custom attributes"""
        extra_state_attributes.update(
            {
                "timed_preset_manager": {
                    "is_active": self._is_timed_preset_active,
                    "preset": str(self._timed_preset) if self._timed_preset else None,
                    "original_preset": str(self._reported_original_preset) if self._reported_original_preset else None,
                    "end_time": self._timed_preset_end_time.isoformat() if self._timed_preset_end_time else None,
                    "remaining_time_min": self.remaining_time_min,
                    "is_manual_override": self._is_manual_override,
                    "resume_preset": str(self._resume_preset) if self._resume_preset else None,
                    "resume_end_time": self._resume_end_time.isoformat() if self._resume_end_time else None,
                }
            }
        )

    @property
    def _reported_original_preset(self) -> VThermPreset | None:
        """Return the preset the thermostat applies when the timed preset ends.

        It is a live prediction in the start event and a fact in the attributes: the
        displaced desired preset of a manual-override lineage, else the current desired
        preset, which a selection during the timer updates.
        """
        if self._manual_override_revert_preset is not None:
            return self._manual_override_revert_preset
        return self._vtherm.requested_state.preset

    @property
    def remaining_time_min(self) -> int:
        """Return the remaining time in minutes, or 0 if not active or expired."""
        if not self._is_timed_preset_active or not self._timed_preset_end_time:
            return 0

        remaining = self._timed_preset_end_time - self._vtherm.now
        remaining_minutes = remaining.total_seconds() / 60
        return max(0, round(remaining_minutes))

    @property
    def manual_override_duration_min(self) -> int:
        """Return the manual override duration in minutes (0 = disabled)."""
        return self._manual_override_duration_min

    @property
    def is_manual_override(self) -> bool:
        """Return True if the active timed preset is a manual override."""
        return self._is_timed_preset_active and self._is_manual_override

    @property
    def is_timed_preset_active(self) -> bool:
        """Return True if a timed preset is currently active."""
        return self._is_timed_preset_active

    @property
    def timed_preset(self) -> VThermPreset | None:
        """Return the current timed preset, or None if not active."""
        return self._timed_preset if self._is_timed_preset_active else None

    @property
    def timed_preset_end_time(self) -> datetime | None:
        """Return the end time of the timed preset, or None if not active."""
        return self._timed_preset_end_time if self._is_timed_preset_active else None

    @overrides
    @property
    def is_configured(self) -> bool:
        """Return True - timed preset feature is always available."""
        return True

    @property
    def is_detected(self) -> bool:
        """Return the overall state of the feature manager based on timed preset states"""
        return self.is_timed_preset_active

    def __str__(self):
        return f"TimedPresetManager-{self.name}"
