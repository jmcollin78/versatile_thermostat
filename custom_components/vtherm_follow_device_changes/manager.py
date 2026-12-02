"""The follow policy of one thermostat.

The policy decides, for every change an equipment reports, whether it becomes an
intention of the thermostat. It owns four pieces of runtime state and nothing
else — a pending candidate, the consumed budget, the verdict sink and the result
of the last decision — because everything else is a fact of the thermostat, read
on demand: the effective and requested modes, the intention revision, the
alignment of the equipment, ``last_sent_temperature``, ``last_off_sent_at`` and
``accepts_external_demands``.

The handler is synchronous in its decisions and never awaits the debounce: the
core calls it inside a 10 s budget, so the only latency it introduces is the
timer the debounce schedules. A failure anywhere in the evaluation is logged and
contained: the thermostat always keeps its own behaviour.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Callable

from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.helpers.event import async_call_later
from vtherm_api import (
    ExternalCommandInfo,
    ExternalCommandSource,
    ExternalDemand,
    ExternalDemandStatus,
    InterfacePresetExpirationHold,
    UnderlyingCommandOutcome,
    UnderlyingCommandReport,
    UnderlyingObservation,
    UnderlyingObservationKind,
)
from vtherm_api.log_collector import get_vtherm_logger

from . import config_store, registry
from .const import (
    CONF_AMBIGUITY_STEP_RATIO,
    CONF_BUDGET_RESET_DELAY_SEC,
    CONF_CANDIDATE_DELAY_SEC,
    CONF_MAX_INDUCED_COMMANDS,
    CONF_OFF_SETTLE_DELAY_SEC,
    CONF_RESTART_CANDIDATE_ON_DUPLICATE,
    DATA_MANAGERS,
    DEMAND_ORIGIN,
    DOMAIN,
    ATTR_BUDGET,
    ATTR_DECISION_TRACE,
    MANAGER_NAME,
    VERDICT_AMBIGUOUS,
    VERDICT_APPLIED,
    VERDICT_BUDGET_EXHAUSTED,
    VERDICT_DISABLED,
    VERDICT_DROPPED,
    VERDICT_ECHO,
    VERDICT_IGNORED,
    VERDICT_NOT_ACCEPTING,
    VERDICT_NOT_ALIGNED,
    VERDICT_OUT_OF_BOUNDS,
    VERDICT_REFUSED,
    VERDICT_SETTLING,
)
from .trace import DecisionTrace

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from vtherm_api.interfaces import InterfaceThermostatRuntime

_LOGGER = get_vtherm_logger(__name__)

#: Reasons reported by the budget, so the trace and the logs say the same thing.
BUDGET_REASON_AVAILABLE = "available"
BUDGET_REASON_EXHAUSTED = "attempt_limit_reached"
BUDGET_REASON_REARMED = "external_command_received"

#: Reasons attached to a verdict when the change itself is not a transition.
REASON_NOT_A_TRANSITION = "not_a_transition"
REASON_EQUIPMENT_GONE = "equipment_gone"
REASON_INITIALIZING = "initializing"
REASON_RESTORED = "restored"
REASON_STALE_INTENTION = "intention_changed"
REASON_REPLACED = "replaced"
REASON_POLICY_DISABLED = "policy_disabled"
REASON_APPLY_FAILED = "application_failed"


def _is_finite_number(value: Any) -> bool:
    """Return True for a real, finite number.

    ``bool`` is a subclass of ``int``, so ``True`` would otherwise compare as
    ``1`` and be adopted as a setpoint of one degree. Every numeric test in this
    module goes through this function for that reason.
    """
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)


def _as_float(value: Any) -> float | None:
    """Return ``value`` as a float when it is a finite number, else ``None``."""
    return float(value) if _is_finite_number(value) else None


def _as_mode(value: Any) -> str | None:
    """Return the string form of a delivered HVAC mode, or ``None`` when unusable."""
    if value is None:
        return None
    text = str(value)
    if not text or text in ("unavailable", "unknown", "None"):
        return None
    return text


@dataclass
class PendingCandidate:
    """The debounced setpoint of one equipment.

    Attributes:
        value: The setpoint waiting to be adopted.
        equipment: The climate entity that reported it.
        revision: The intention revision the report was built for. A demand is
            submitted with it as ``expected_revision``, which is what makes the
            core refuse a candidate the user made obsolete during the debounce.
        cancel: Canceller of the scheduled application.
        hold_token: Timed-preset hold taken while the candidate waits, released
            on every outcome.
    """

    value: float
    equipment: str
    revision: int
    cancel: Callable[[], None] | None = None
    hold_token: str | None = None

    def released(self) -> "PendingCandidate":
        """Return the candidate detached from its timer and its hold."""
        self.cancel = None
        token = self.hold_token
        self.hold_token = None
        del token
        return self


@dataclass
class BudgetState:
    """The consumed budget of one thermostat, and why it stopped consuming."""

    consumed: int = 0
    maximum: int = 0
    reason: str = BUDGET_REASON_AVAILABLE
    counted_demands: set[str] = field(default_factory=set)
    restore_at: datetime | None = None
    """When the inactivity reset will give the budget back, if a window is armed.

    Stored as an aware instant rather than as a remaining duration: the budget is
    published as a snapshot, and a duration computed at publish time is already
    wrong when the state is read. ``None`` means no window is armed — the reset is
    disabled, or the budget is untouched — which is a third fact distinct from
    "spent" and from "full", so it is published as an absent value and never as a
    zero that a reader would take for "expired".
    """
    """Demand identifiers already charged for the current budget period.

    The unit of the budget is the demand, not the command it produces: one demand
    consuming one unit however many equipments it reaches. The invariant is
    ``len(counted_demands) <= consumed``, so the set never outgrows the counter
    and dies with it. ``consumed`` may pass ``maximum`` by the demands already in
    flight when the ceiling is reached — the accepted overshoot of the README —
    but no new demand is admitted afterwards.
    """

    @property
    def exhausted(self) -> bool:
        """Whether no further command may be induced."""
        return self.consumed >= self.maximum

    def as_dict(self) -> dict[str, Any]:
        """Return the state as published, with no remainder and no derived value.

        The four facts are what the question "how much of the budget is spent?"
        needs. A remainder is deliberately absent: ``consumed`` may pass
        ``maximum`` by the demands already in flight, so a subtracted remainder
        could be negative and any display of it would be wrong. ``exhausted`` is
        stated here rather than left to the reader because ``maximum == 0`` already
        means a spent budget, a rule the manager owns.

        ``restore_at`` answers the other question — "when does it come back?" — and
        is published as an ISO instant, never as a remaining duration, for the same
        snapshot reason. It is ``None`` while no window is armed rather than a zero
        a reader would take for "expired".
        """
        return {
            "consumed": self.consumed,
            "maximum": self.maximum,
            "exhausted": self.exhausted,
            "reason": self.reason,
            "restore_at": None if self.restore_at is None else self.restore_at.isoformat(),
        }


class FollowManager:
    """The follow policy of one thermostat.

    One instance per eligible thermostat, created by
    :class:`~.factory.FollowManagerFactory` and owned by the core's lifecycle.
    It is also reachable from ``hass.data`` so the follow switch can gate it.
    """

    def __init__(
        self, thermostat: "InterfaceThermostatRuntime", hass: "HomeAssistant"
    ) -> None:
        self._thermostat = thermostat
        self._hass = hass
        self._configured = False
        self._values: dict[str, Any] = {}
        self._pending: PendingCandidate | None = None
        self._budget = BudgetState()
        self._listeners: list[CALLBACK_TYPE] = []
        #: Last verdict and its context, so a test — or the trace of the next
        #: capability — can read what the policy just decided without a trace.
        self._last_decision: dict[str, Any] | None = None
        #: Verdict sink installed by the observability capability. It defaults to
        #: the bounded trace owned by this manager, so the policy always records
        #: what it decided; ``None`` only detaches a caller that explicitly asks.
        self._trace = DecisionTrace(clock=self._close_trace_time)
        self._decision_sink: Callable[..., None] | None = self._trace.append
        #: Whether a state refresh is already scheduled. A burst of verdicts must
        #: not schedule one refresh each: the core's refresh is idempotent, but
        #: asking once per boolean field of a report would still be wasteful.
        self._refresh_scheduled = False
        #: Token of the timer restoring the budget after a period without an
        #: induced command. ``None`` when the reset is disabled or unarmed.
        self._budget_reset_cancel: CALLBACK_TYPE | None = None

    # ------------------------------------------------------------------
    # InterfaceFeatureManager
    # ------------------------------------------------------------------

    @property
    def name(self) -> str:
        """Return the stable name the thermostat resolves the policy under."""
        return MANAGER_NAME

    @property
    def hass(self) -> "HomeAssistant":
        """Return the Home Assistant instance."""
        return self._hass

    @property
    def is_configured(self) -> bool:
        """Return whether the policy may act on its thermostat.

        The core calls the hooks only on a configured manager. The value exists
        whatever the entries are — the defaults are a complete configuration — so
        the flag reports whether the policy is attached, not whether a dedicated
        entry exists. The switch is a separate gate, read on every decision.
        """
        return self._configured

    @property
    def is_detected(self) -> bool:
        """Return False: a policy decides, it does not detect a condition."""
        return False

    def post_init(self, entry_infos: dict[str, Any]) -> None:
        """Attach the policy to its thermostat and read its effective values.

        ``entry_infos`` is the thermostat configuration the core passes to every
        manager. It is ignored on purpose: the plugin's values live in its own
        entries, and reading a thermostat key by mistake would make a setting
        appear to exist twice.
        """
        del entry_infos
        self._configured = True
        self._refresh_values()
        self._hass.data.setdefault(DOMAIN, {}).setdefault(DATA_MANAGERS, {})[
            self._thermostat.unique_id
        ] = self
        _LOGGER.debug(
            "%s - follow device changes attached with %s",
            self._thermostat,
            self._values,
        )

    async def start_listening(self, force: bool = False) -> None:
        """Do nothing: the core drives this policy through its hooks."""
        del force

    def stop_listening(self) -> None:
        """Detach the policy, discarding whatever it was about to decide."""
        # A pending candidate outliving the manager would apply a decision the
        # thermostat can no longer attribute to anything.
        self._take_pending(VERDICT_DROPPED, "thermostat_unloaded")
        # A surviving budget timer would later call into a manager the core has
        # already unloaded.
        self._cancel_budget_reset()
        self._hass.data.get(DOMAIN, {}).get(DATA_MANAGERS, {}).pop(
            self._thermostat.unique_id, None
        )
        self._listeners.clear()
        self._configured = False

    async def refresh_state(self) -> bool:
        """Return False: the policy has no state to refresh on the core's cycle."""
        return False

    def restore_state(self, old_state: Any) -> None:
        """Restore nothing: the budget and the candidate are runtime state.

        Restoring a consumed budget across a restart would silently disable the
        policy after a reboot, and restoring a candidate would apply a decision
        taken before the intention it belonged to was forgotten.
        """
        del old_state

    def add_listener(self, func: CALLBACK_TYPE) -> None:
        """Register a callback, released with the policy."""
        self._listeners.append(func)

    # ------------------------------------------------------------------
    # Gate and configuration
    # ------------------------------------------------------------------

    @property
    def enabled(self) -> bool:
        """Return whether the switch of this thermostat allows the policy to act.

        The switch is read live rather than cached: it restores its own state
        after the manager may already exist. With no switch, the policy stays
        inactive, including after the last applicable configuration is removed.
        """
        entity = self._gate_entity()
        return entity is not None and entity.is_on

    async def async_on_enabled_changed(self, enabled: bool) -> None:
        """Apply a switch transition.

        Turning the policy off is a **runtime** operation: the pending decision
        is discarded and the stored configuration is untouched, so turning it
        back on resumes with exactly the values that were in force. The budget is
        deliberately not restored either — only a new accepted command or the
        inactivity reset restores it. The reset timer keeps running while the
        switch is off for the same reason: it measures the absence of induced
        commands, and a suspended policy induces none, so turning the switch back
        on must not postpone the restoration.
        """
        if not enabled:
            self._take_pending(VERDICT_DROPPED, REASON_POLICY_DISABLED)
            _LOGGER.debug("%s - follow device changes suspended", self._thermostat)
            return

        await self.async_on_configuration_changed()
        _LOGGER.debug("%s - follow device changes resumed", self._thermostat)

    async def async_on_configuration_changed(self) -> None:
        """Re-read the effective values of this thermostat.

        The budget-reset timer is only re-armed when the period itself changed:
        this hook is also reached through ``async_on_enabled_changed(True)``, and
        restarting the window there would let repeated switch-ons postpone the
        restoration indefinitely.

        The maximum is the one value that moves the published budget without any
        decision being taken, so a change to it republishes the attributes —
        observed on the budget itself, so that a change with no effect on it costs
        no state write.
        """
        previous = self._budget_reset_delay()
        previous_maximum = self._budget.maximum
        self._refresh_values()
        if self._budget_reset_delay() != previous:
            self._rearm_budget_reset()
        if self._budget.maximum != previous_maximum:
            self._schedule_state_refresh()

    @property
    def values(self) -> dict[str, Any]:
        """Return the effective values the policy currently runs with."""
        return dict(self._values)

    @property
    def budget(self) -> BudgetState:
        """Return the consumed budget and the reason it stopped consuming."""
        return self._budget

    @property
    def pending(self) -> PendingCandidate | None:
        """Return the candidate waiting for its deadline, if any."""
        return self._pending

    @property
    def last_decision(self) -> dict[str, Any] | None:
        """Return the last verdict and its context."""
        return dict(self._last_decision) if self._last_decision else None

    @property
    def trace(self) -> DecisionTrace:
        """Return the bounded trace of the decisions this policy took."""
        return self._trace

    def set_decision_sink(self, sink: Callable[..., None] | None) -> None:
        """Install (or remove) the object recording the verdicts.

        The policy never builds the trace itself beyond owning it: it reports what
        it decided, and this sink decides how those verdicts are kept and
        published. Passing ``None`` detaches the sink without destroying the trace
        already recorded, so a caller can suspend recording and read the history.
        """
        self._decision_sink = sink

    def add_custom_attributes(self, attributes: dict[str, Any]) -> None:
        """Publish the decision trace and the budget while the switch is on.

        The core calls this from its own state update, for every feature manager
        that declares it. Three rules apply, to both keys alike:

        * the attributes live under :data:`const.ATTR_DECISION_TRACE` and
          :data:`const.ATTR_BUDGET`, keys of this integration — never the core's
          removed tracking block;
        * nothing at all is written while the switch is off, so a disabled policy
          leaves the thermostat's state exactly as the thermostat integration
          publishes it;
        * an empty trace still publishes an empty list, which is a real answer —
          "nothing decided yet" — and not a missing attribute. The budget is
          published the same way, even when it is spent.

        A failure is contained: publishing is cosmetic, and an exception escaping
        would corrupt the core's attribute build.
        """
        try:
            if not self.enabled:
                return
            attributes[ATTR_DECISION_TRACE] = self._trace.as_list()
            attributes[ATTR_BUDGET] = self._budget.as_dict()
        except Exception:  # pylint: disable=broad-except
            _LOGGER.exception(
                "%s - could not publish the follow decision trace and budget",
                self._thermostat,
            )

    def _close_trace_time(self) -> Any:
        """Return the timestamp stamped on a new trace entry.

        The thermostat clock is reused so a decision is timed by the same clock
        the core runs its cycle with. When the thermostat publishes no usable
        clock, the trace falls back to the wall clock rather than refusing the
        entry.
        """
        return self._now()

    def _refresh_values(self) -> None:
        """Read the effective values and resize the budget accordingly."""
        effective = config_store.resolve_effective(
            self._hass, self._thermostat.unique_id
        )
        self._values = dict(effective.values)
        maximum = int(
            self._values.get(CONF_MAX_INDUCED_COMMANDS, 0)
            or 0  # an explicit ``0`` is a legitimate budget, not a missing value
        )
        self._budget.maximum = maximum
        if self._budget.consumed < maximum:
            self._budget.reason = (
                BUDGET_REASON_REARMED
                if self._budget.consumed == 0
                else BUDGET_REASON_AVAILABLE
            )

    # ------------------------------------------------------------------
    # Inactivity reset of the budget
    # ------------------------------------------------------------------

    def _budget_reset_delay(self) -> int:
        """Return the period without an induced command, in seconds."""
        try:
            return max(0, int(self._values.get(CONF_BUDGET_RESET_DELAY_SEC, 0) or 0))
        except (TypeError, ValueError):  # pragma: no cover - the store ships ints
            return 0

    def _cancel_budget_reset(self) -> None:
        """Disarm the inactivity reset, if one is armed."""
        self._budget.restore_at = None
        cancel = self._budget_reset_cancel
        self._budget_reset_cancel = None
        if cancel is None:
            return
        try:
            cancel()
        except Exception:  # pylint: disable=broad-except
            _LOGGER.debug(
                "%s - a cancelled budget-reset timer raised; it was already dead",
                self._thermostat,
            )

    def _rearm_budget_reset(self) -> None:
        """Restart the inactivity window from now, when arming makes sense.

        Nothing is armed while the budget is untouched or the period is zero, so a
        disabled reset leaves the budget exactly as the core manages it.

        The window measures the time since the last command the policy actually
        induced: every counted send restarts it, and an unsent or refused command
        consumes nothing and therefore never arms it.
        """
        self._cancel_budget_reset()
        delay = self._budget_reset_delay()
        if delay <= 0 or self._budget.consumed <= 0:
            return

        @callback
        def _fire(_now: Any) -> None:
            """Clear the record, then give the budget back.

            Marked with ``@callback`` so it runs on the event loop: it touches the
            policy state the loop owns. Without the mark Home Assistant hands a
            plain function to an executor thread.
            """
            self._budget_reset_cancel = None
            self._restore_budget_on_inactivity()

        self._budget_reset_cancel = async_call_later(self._hass, delay, _fire)
        self._budget.restore_at = self._budget_deadline(delay)

    def _budget_deadline(self, delay: int) -> datetime | None:
        """Return when a window of ``delay`` seconds armed now will end.

        The instant is derived from the shared thermostat clock, the same one the
        trace is stamped with, so that the published deadline and the recorded
        decisions agree. A clock that cannot state an offset publishes nothing: a
        naive ISO string would be parsed by every browser as local time, and a
        countdown built from it would be wrong by the installation's offset —
        worse than no countdown at all.
        """
        now = self._now()
        if now is None or now.tzinfo is None:
            return None
        return now + timedelta(seconds=delay)

    def _restore_budget_on_inactivity(self) -> None:
        """Restore the budget — and only the budget — once the period elapsed.

        The reset is deliberately not a rearm: it keeps the pending decision,
        sends no command and records no verdict, because nothing was observed or
        decided — time simply passed.
        """
        self._budget.consumed = 0
        self._budget.counted_demands.clear()
        self._budget.reason = BUDGET_REASON_AVAILABLE
        self._budget.restore_at = None
        _LOGGER.debug(
            "%s - follow budget restored after a period without an induced command",
            self._thermostat,
        )
        # The counters changed without a decision, so nothing else would republish
        # them: without this nudge the dashboard would keep showing the spent
        # budget until the next verdict.
        self._schedule_state_refresh()

    def _gate_entity(self) -> Any:
        """Return the live switch of this thermostat, when it exists."""
        return (
            self._hass.data.get(DOMAIN, {})
            .get(registry.DATA_ENTITIES, {})
            .get(self._thermostat.unique_id)
        )

    # ------------------------------------------------------------------
    # Observation intake
    # ------------------------------------------------------------------

    async def async_on_underlying_observed(
        self, observation: UnderlyingObservation
    ) -> None:
        """Evaluate one change reported by one equipment.

        Everything is contained: an exception here is logged and never reaches
        the thermostat, which must handle its own change whatever the policy
        does. The method decides synchronously; the only latency it introduces is
        the debounce timer it schedules.
        """
        try:
            await self._async_evaluate(observation)
        except Exception:  # pylint: disable=broad-except
            _LOGGER.exception(
                "%s - follow policy failed on %s/%s; the thermostat keeps its own behaviour",
                self._thermostat,
                observation.climate_entity_id,
                observation.kind,
            )

    async def _async_evaluate(self, observation: UnderlyingObservation) -> None:
        """Apply the intake rules, then hand the change to the right evaluator."""
        equipment = observation.climate_entity_id

        # A disappearance or an unavailability invalidates whatever was pending
        # for that equipment: the value it was about to adopt can no longer be
        # confirmed by a live device.
        if observation.kind in (
            UnderlyingObservationKind.REMOVED,
            UnderlyingObservationKind.AVAILABILITY,
        ):
            dropped = self._discard_for(
                equipment,
                VERDICT_IGNORED,
                (
                    REASON_EQUIPMENT_GONE
                    if observation.kind is UnderlyingObservationKind.REMOVED
                    else "unavailable"
                ),
            )
            if not dropped:
                self._record(
                    VERDICT_IGNORED,
                    equipment=equipment,
                    value=observation.new_value,
                    reason=REASON_EQUIPMENT_GONE,
                )
            return

        # Attributes the policy does not follow are ignored rather than refused:
        # a fan mode change is not a setpoint the user asked for.
        if observation.kind not in (
            UnderlyingObservationKind.HVAC_MODE,
            UnderlyingObservationKind.TARGET_TEMPERATURE,
        ):
            return

        if not self._is_transition(observation):
            return

        if not self.enabled:
            self._record(
                VERDICT_DISABLED,
                equipment=equipment,
                value=observation.new_value,
                reason=REASON_POLICY_DISABLED,
            )
            return

        if not self._accepts_demands():
            self._record(
                VERDICT_NOT_ACCEPTING,
                equipment=equipment,
                value=observation.new_value,
                reason="accepts_external_demands",
            )
            return

        if observation.kind is UnderlyingObservationKind.HVAC_MODE:
            # The mode is evaluated before the setpoint of the same report, and a
            # refused mode never prevents the setpoint from being evaluated.
            await self._async_evaluate_mode(observation)
            if self._carries_setpoint_change(observation):
                await self._async_evaluate_setpoint(observation)
            return

        await self._async_evaluate_setpoint(observation)

    def _is_transition(self, observation: UnderlyingObservation) -> bool:
        """Return whether the observation is a delivered change between usable states.

        An initialization, a restored state, an unavailable state and a
        disappearance are not changes. Each one is recognised explicitly rather
        than by a truthiness test, because a setpoint of ``0`` is a legitimate
        value and an empty old value is not.
        """
        if not observation.is_initialized:
            self._record(
                VERDICT_IGNORED,
                equipment=observation.climate_entity_id,
                value=observation.new_value,
                reason=REASON_INITIALIZING,
            )
            return False

        if observation.old_value is None:
            self._record(
                VERDICT_IGNORED,
                equipment=observation.climate_entity_id,
                value=observation.new_value,
                reason=REASON_RESTORED,
            )
            return False

        if _as_mode(observation.new_value) is None and not _is_finite_number(
            observation.new_value
        ):
            self._record(
                VERDICT_IGNORED,
                equipment=observation.climate_entity_id,
                value=observation.new_value,
                reason=REASON_NOT_A_TRANSITION,
            )
            return False

        return True

    def _carries_setpoint_change(self, observation: UnderlyingObservation) -> bool:
        """Return whether a mode report also carries a distinct setpoint."""
        value = _as_float(observation.observed_target_temperature)
        if value is None:
            return False
        reference = _as_float(observation.last_sent_temperature)
        if reference is None:
            return True
        return value != reference

    def _accepts_demands(self) -> bool:
        """Return whether the thermostat currently accepts an external demand.

        While a valve recalibration runs, the thermostat refuses demands and
        withholds observations: the policy is blind for that window and does not
        try to compensate by reading a recalibration flag, which is core-private.
        """
        try:
            return bool(self._thermostat.accepts_external_demands)
        except Exception:  # pylint: disable=broad-except
            return True

    # ------------------------------------------------------------------
    # Setpoint evaluation
    # ------------------------------------------------------------------

    async def _async_evaluate_setpoint(
        self, observation: UnderlyingObservation
    ) -> None:
        """Validate a reported setpoint, then debounce it."""
        equipment = observation.climate_entity_id

        value = _as_float(observation.observed_target_temperature)
        if value is None:
            value = _as_float(observation.new_value)
        if value is None:
            # A non-numeric or non-finite report is refused, and the pending
            # state is left exactly as it was.
            self._record(
                VERDICT_OUT_OF_BOUNDS,
                equipment=equipment,
                value=observation.new_value,
                reason="not_a_finite_number",
            )
            return

        if not self._inside_bounds(value, observation):
            self._record(
                VERDICT_OUT_OF_BOUNDS,
                equipment=equipment,
                value=value,
                reason="outside_thermostat_bounds",
            )
            return

        reference = _as_float(observation.last_sent_temperature)
        if reference is not None:
            difference = abs(value - reference)
            if difference == 0:
                # The value equals what the thermostat last sent or recorded: it
                # is the echo of that command, not a new intention.
                self._discard_for(equipment, VERDICT_ECHO, "echo_of_sent_setpoint")
                return

            step = self._step_for(observation)
            ratio = int(self._values.get(CONF_AMBIGUITY_STEP_RATIO, 0) or 0)
            if step is not None and ratio > 0 and difference <= ratio * step:
                # Within the configured tolerance the report cannot be told apart
                # from a rounding artefact of the device step.
                self._discard_for(equipment, VERDICT_AMBIGUOUS, "within_one_step")
                return

        if self._inside_post_off_window(observation):
            self._discard_for(equipment, VERDICT_SETTLING, "reported_after_off_command")
            return

        if self._budget.exhausted:
            self._record(
                VERDICT_BUDGET_EXHAUSTED,
                equipment=equipment,
                value=value,
                reason=self._budget.reason,
            )
            return

        self._arm_candidate(value, equipment, observation)

    def _inside_bounds(self, value: float, observation: UnderlyingObservation) -> bool:
        """Return whether the value lies inside the bounds the core published.

        The observation carries the thermostat bounds, and a delivered value
        outside them arrives as ``observed_target_temperature = None``: both are
        checked, because a plugin must not rely on the core's filtering alone.
        """
        if (
            observation.observed_target_temperature is None
            and _as_float(observation.new_value) is not None
        ):
            return False
        minimum = _as_float(observation.min_temp)
        maximum = _as_float(observation.max_temp)
        if minimum is not None and value < minimum:
            return False
        if maximum is not None and value > maximum:
            return False
        return True

    def _step_for(self, observation: UnderlyingObservation) -> float | None:
        """Return the step used for the ambiguity comparison.

        The observation already carries the equipment step, or the thermostat's
        one when the equipment publishes none. The thermostat is read as a last
        resort so a core that leaves the field empty still gets a comparison.
        """
        step = _as_float(observation.target_temperature_step)
        if step is not None and step > 0:
            return step
        fallback = _as_float(getattr(self._thermostat, "target_temperature_step", None))
        return fallback if fallback is not None and fallback > 0 else None

    def _inside_post_off_window(self, observation: UnderlyingObservation) -> bool:
        """Return whether an OFF was sent to that equipment within the window.

        The window is the *only* effect of the off state. An off thermostat that
        did not send OFF recently does not block a setpoint, and a configured
        delay of zero disables the window entirely. The comparison is made on the
        timestamps the observation carries, so a setpoint reported before the off
        *state* but after the off *command* is ignored too.
        """
        delay = int(self._values.get(CONF_OFF_SETTLE_DELAY_SEC, 0) or 0)
        if delay <= 0:
            return False

        sent_at = observation.last_off_sent_at
        if not isinstance(sent_at, datetime):
            return False

        now = self._now()
        if now is None:
            return False
        try:
            elapsed = now - sent_at
        except TypeError:  # mixed aware/naive datetimes: no comparable window
            return False
        return elapsed <= timedelta(seconds=delay)

    def _now(self) -> datetime | None:
        """Return the shared runtime clock, or ``None`` when it is unusable."""
        now = getattr(self._thermostat, "now", None)
        return now if isinstance(now, datetime) else None

    # ------------------------------------------------------------------
    # Debounce
    # ------------------------------------------------------------------

    def _arm_candidate(
        self, value: float, equipment: str, observation: UnderlyingObservation
    ) -> None:
        """Schedule the adoption of ``value``, or keep the candidate already armed.

        A repeated identical report does **not** restart the deadline unless the
        configuration asks for it: the device repeats its state while the user
        keeps asking for the same thing, and restarting would let a chatty device
        postpone the decision forever. A different value replaces the candidate
        and restarts the delay.
        """
        current = self._pending
        if current is not None and current.equipment == equipment:
            if current.value == value:
                restart = bool(
                    self._values.get(CONF_RESTART_CANDIDATE_ON_DUPLICATE, False)
                )
                if not restart:
                    return
            else:
                self._take_pending(VERDICT_DROPPED, REASON_REPLACED)

        self._take_pending(None, None)

        delay = max(1, int(self._values.get(CONF_CANDIDATE_DELAY_SEC, 5) or 5))
        candidate = PendingCandidate(
            value=value,
            equipment=equipment,
            revision=int(observation.intention_revision),
        )
        self._pending = candidate

        @callback
        def _fire(_now: Any) -> None:
            """Schedule the adoption of the candidate once the delay elapsed.

            Marked with ``@callback`` because it must run on the event loop: it
            calls :meth:`HomeAssistant.async_create_task`, which is illegal from
            the executor thread Home Assistant uses for a plain function. Without
            the mark it raises ``RuntimeError: ... calls hass.async_create_task
            from a thread other than the event loop``. The callback cannot await
            itself, so the application is scheduled and the hook budget is never
            spent waiting for the debounce.
            """
            self._hass.async_create_task(self._async_apply(candidate))

        candidate.cancel = async_call_later(self._hass, delay, _fire)
        self._hass.async_create_task(self._async_acquire_hold(candidate, delay))
        _LOGGER.debug(
            "%s - candidate %s from %s armed for %s s",
            self._thermostat,
            value,
            equipment,
            delay,
        )

    async def _async_apply(self, candidate: PendingCandidate) -> None:
        """Apply a candidate whose deadline elapsed, if it is still valid."""
        try:
            await self._async_apply_candidate(candidate)
        except Exception:  # pylint: disable=broad-except
            _LOGGER.exception(
                "%s - follow policy failed while applying a candidate; the thermostat keeps its own behaviour",
                self._thermostat,
            )

    async def _async_apply_candidate(self, candidate: PendingCandidate) -> None:
        """Submit the adopted setpoint as a manual gesture of the thermostat."""
        if candidate is not self._pending:
            # Replaced, discarded or already applied: a cancelled timer can still
            # run, and it must not submit a stale value.
            return

        self._pending = None
        candidate.cancel = None
        await self._async_release_hold(candidate)

        current_revision = self._intention_revision()
        if current_revision is not None and current_revision != candidate.revision:
            self._record(
                VERDICT_DROPPED,
                equipment=candidate.equipment,
                value=candidate.value,
                reason=REASON_STALE_INTENTION,
            )
            return

        if not self.enabled:
            self._record(
                VERDICT_DISABLED,
                equipment=candidate.equipment,
                value=candidate.value,
                reason=REASON_POLICY_DISABLED,
            )
            return

        if not self._accepts_demands():
            self._record(
                VERDICT_NOT_ACCEPTING,
                equipment=candidate.equipment,
                value=candidate.value,
                reason="accepts_external_demands",
            )
            return

        if self._budget.exhausted:
            self._record(
                VERDICT_BUDGET_EXHAUSTED,
                equipment=candidate.equipment,
                value=candidate.value,
                reason=self._budget.reason,
            )
            return

        await self._async_submit(
            ExternalDemand(
                origin=DEMAND_ORIGIN,
                target_temperature=candidate.value,
                as_manual_gesture=True,
                # The device already holds this value: recording it as the last
                # sent setpoint is what stops the regulation sending it back.
                echo_of_device_state=True,
                expected_revision=candidate.revision,
                monotonic=None,
            ),
            equipment=candidate.equipment,
            value=candidate.value,
        )

    # ------------------------------------------------------------------
    # HVAC mode evaluation
    # ------------------------------------------------------------------

    async def _async_evaluate_mode(self, observation: UnderlyingObservation) -> None:
        """Adopt an HVAC mode only for a real transition towards an offered mode."""
        equipment = observation.climate_entity_id
        reported = _as_mode(observation.new_value)
        if reported is None:
            return

        effective = _as_mode(getattr(self._thermostat, "vtherm_hvac_mode", None))
        requested = _as_mode(getattr(self._thermostat, "requested_hvac_mode", None))

        # A mode equal to the effective one is an echo, including a mode a
        # protection forced: it must never overwrite a different requested mode.
        if reported == effective or reported == requested:
            self._record(
                VERDICT_ECHO,
                equipment=equipment,
                value=reported,
                reason="mode_already_in_force",
            )
            return

        if not self._is_offered(reported):
            self._record(
                VERDICT_NOT_ALIGNED,
                equipment=equipment,
                value=reported,
                reason="mode_not_offered",
            )
            return

        if not self._others_aligned(equipment, effective):
            self._record(
                VERDICT_NOT_ALIGNED,
                equipment=equipment,
                value=reported,
                reason="equipment_not_aligned",
            )
            return

        if self._budget.exhausted:
            self._record(
                VERDICT_BUDGET_EXHAUSTED,
                equipment=equipment,
                value=reported,
                reason=self._budget.reason,
            )
            return

        # A mode change makes every pending setpoint meaningless: the value the
        # device reported was reported in the previous mode.
        self._take_pending(VERDICT_DROPPED, "mode_adopted")

        await self._async_submit(
            ExternalDemand(
                origin=DEMAND_ORIGIN,
                hvac_mode=reported,
                as_manual_gesture=True,
                echo_of_device_state=False,
                expected_revision=int(observation.intention_revision),
            ),
            equipment=equipment,
            value=reported,
        )

    def _is_offered(self, mode: str) -> bool:
        """Return whether the thermostat offers a mode.

        The modes may be core-specific objects rather than strings, so the
        comparison is made on their string form.
        """
        modes = getattr(self._thermostat, "vtherm_hvac_modes", None)
        if not modes:
            return False
        try:
            return mode in [str(candidate) for candidate in modes]
        except TypeError:  # pragma: no cover - defensive, a non-iterable value
            return False

    def _others_aligned(self, equipment: str, effective: str | None) -> bool:
        """Return whether every other equipment reports the effective mode.

        A thermostat driving one equipment needs no alignment check. When the
        core does not publish the equipment facts, the check is skipped rather
        than guessed: the plugin then behaves as for a single equipment.
        """
        diagnostics = getattr(self._thermostat, "underlying_diagnostics", None)
        if not isinstance(diagnostics, tuple):
            return True
        others = [
            fact
            for fact in diagnostics
            if str(getattr(fact, "entity_id", "")) != equipment
        ]
        if not others:
            return True
        if effective is None:
            return False
        return all(
            _as_mode(getattr(fact, "observed_hvac_mode", None)) == effective
            for fact in others
        )

    # ------------------------------------------------------------------
    # Demand submission
    # ------------------------------------------------------------------

    async def _async_submit(
        self, demand: ExternalDemand, *, equipment: str, value: Any
    ) -> None:
        """Submit a demand and record the verdict the core's answer deserves."""
        request = getattr(self._thermostat, "async_request_external_demand", None)
        if request is None:  # pragma: no cover - the core always provides it
            self._record(
                VERDICT_REFUSED,
                equipment=equipment,
                value=value,
                reason="no_demand_runtime",
            )
            return

        try:
            result = await request(demand)
        except Exception:  # pylint: disable=broad-except
            _LOGGER.exception(
                "%s - the thermostat failed while applying a follow demand",
                self._thermostat,
            )
            self._record(
                VERDICT_REFUSED,
                equipment=equipment,
                value=value,
                reason=REASON_APPLY_FAILED,
            )
            return

        verdict = self._verdict_for(result)
        self._record(verdict, equipment=equipment, value=value, reason=result.reason)
        _LOGGER.debug(
            "%s - follow demand for %s (%s) -> %s/%s",
            self._thermostat,
            value,
            equipment,
            result.status,
            result.reason,
        )

    @staticmethod
    def _verdict_for(result: Any) -> str:
        """Map the core's answer onto the closed verdict vocabulary."""
        status = getattr(result, "status", None)
        if status is ExternalDemandStatus.APPLIED:
            return VERDICT_APPLIED
        if status is ExternalDemandStatus.UNCHANGED:
            return VERDICT_ECHO
        if status is ExternalDemandStatus.STALE:
            return VERDICT_DROPPED
        if status is ExternalDemandStatus.NOT_READY:
            return VERDICT_NOT_ACCEPTING
        return VERDICT_REFUSED

    # ------------------------------------------------------------------
    # Induced command reports
    # ------------------------------------------------------------------

    async def async_on_underlying_command_sent(
        self, report: UnderlyingCommandReport
    ) -> None:
        """Consume one unit of the budget for a demand this policy induced.

        Counting happens after the send, because that is the only moment the
        plugin learns a command really left: a command the core refused, blocked
        or found already in place costs nothing. A command of the thermostat that
        this policy did not induce produces no report with our origin, so it is
        never counted.

        The unit is the demand, not the command: a demand reaching several
        equipments consumes one unit, charged to its first sent command.
        """
        try:
            self._consume_budget(report)
        except Exception:  # pylint: disable=broad-except
            _LOGGER.exception(
                "%s - follow policy failed while counting an induced command",
                self._thermostat,
            )

    def _consume_budget(self, report: UnderlyingCommandReport) -> None:
        """Debit one unit per demand, not per induced command.

        The budget exists to break command loops, and a loop needs a fresh
        admitted demand per step: counting demands already bounds it, while
        counting their fan-out made the ceiling depend on the topology of the
        installation instead of on the risk. Every report describing a command of
        one demand is therefore charged to that demand's single unit, through the
        ``demand_id`` the core echoes in each report.
        """
        if str(getattr(report, "origin", "")) != DEMAND_ORIGIN:
            return
        if report.outcome is not UnderlyingCommandOutcome.SENT:
            return

        key = self._demand_key(report)
        if key in self._budget.counted_demands:
            # A second equipment — or a later report — of an already charged
            # demand: the unit was spent when its first command left.
            _LOGGER.debug(
                "%s - follow budget unchanged for %s: demand %s already charged",
                self._thermostat,
                report.climate_entity_id,
                key,
            )
            return

        self._budget.counted_demands.add(key)
        self._budget.consumed += 1
        self._rearm_budget_reset()

        if self._budget.maximum <= 0 or self._budget.consumed >= self._budget.maximum:
            self._budget.reason = BUDGET_REASON_EXHAUSTED
            # No candidate may be armed that could never be applied: the deferral
            # would hide the exhaustion behind a silent drop later.
            self._take_pending(VERDICT_BUDGET_EXHAUSTED, self._budget.reason)
        else:
            self._budget.reason = BUDGET_REASON_AVAILABLE

        _LOGGER.debug(
            "%s - follow budget %s/%s for %s (demand %s)",
            self._thermostat,
            self._budget.consumed,
            self._budget.maximum,
            report.climate_entity_id,
            key,
        )

    @staticmethod
    def _demand_key(report: UnderlyingCommandReport) -> str:
        """Return the budget key of a report, one key per demand.

        A report without a demand identifier cannot be attributed to a demand this
        policy submitted, so it is charged on its own: counting errs towards loop
        protection, never towards a free command.
        """
        demand_id = getattr(report, "demand_id", None)
        if demand_id is None:
            return f"<unattributed:{report.climate_entity_id}:{id(report)}>"
        return str(demand_id)

    # ------------------------------------------------------------------
    # Intention rearming
    # ------------------------------------------------------------------

    async def async_on_external_command(self, info: ExternalCommandInfo) -> None:
        """Rearm the policy on a gesture made on the thermostat itself.

        An internal operation — a valve recalibration, the resumption of a timed
        preset — is the core acting on its own and must not grant a fresh budget.
        A demand of this plugin is neither: rearming on it would reset the budget
        on every adoption and remove the loop protection entirely.
        """
        try:
            self._rearm_on_command(info)
        except Exception:  # pylint: disable=broad-except
            _LOGGER.exception(
                "%s - follow policy failed while rearming", self._thermostat
            )

    def _rearm_on_command(self, info: ExternalCommandInfo) -> None:
        """Discard pending decisions and restore the budget for a user gesture."""
        if info.source is not ExternalCommandSource.USER:
            return
        if info.origin is not None:
            # A plugin demand, ours or another plugin's: not a gesture on the
            # thermostat. Only a command made with no origin rearms the policy.
            return

        self._take_pending(VERDICT_DROPPED, BUDGET_REASON_REARMED)
        # The gesture restores the budget by itself: a reset timer left armed
        # would fire inside the next period and cut it short.
        self._cancel_budget_reset()
        self._budget.consumed = 0
        self._budget.counted_demands.clear()
        self._budget.reason = BUDGET_REASON_REARMED
        _LOGGER.debug("%s - follow policy rearmed by %s", self._thermostat, info.kind)
        # The trace entry written by ``_take_pending`` already nudged a refresh;
        # this one only matters when there was nothing pending, and is coalesced
        # with it otherwise.
        self._schedule_state_refresh()

    # ------------------------------------------------------------------
    # Pending candidate and hold
    # ------------------------------------------------------------------

    def _intention_revision(self) -> int | None:
        """Return the intention revision of the thermostat, when published."""
        revision = getattr(self._thermostat, "intention_revision", None)
        if isinstance(revision, bool) or not isinstance(revision, int):
            return None
        return revision

    def _take_pending(self, verdict: str | None, reason: str | None) -> bool:
        """Detach the pending candidate, cancelling its timer and its hold."""
        candidate = self._pending
        if candidate is None:
            return False
        self._pending = None
        if candidate.cancel is not None:
            try:
                candidate.cancel()
            except Exception:  # pylint: disable=broad-except
                _LOGGER.debug(
                    "%s - a cancelled candidate timer raised; it was already dead",
                    self._thermostat,
                )
            candidate.cancel = None
        if candidate.hold_token is not None:
            token = candidate.hold_token
            candidate.hold_token = None
            self._hass.async_create_task(self._async_release_hold_token(token))
        if verdict is not None:
            self._record(
                verdict,
                equipment=candidate.equipment,
                value=candidate.value,
                reason=reason or "",
            )
        return True

    def _discard_for(self, equipment: str, verdict: str, reason: str) -> bool:
        """Discard the pending candidate of one equipment, recording the verdict.

        Returns whether something was actually discarded, so a caller can record
        the verdict itself when there was nothing to drop.
        """
        candidate = self._pending
        if candidate is None or candidate.equipment != equipment:
            self._record(
                verdict,
                equipment=equipment,
                value=candidate.value if candidate is not None else None,
                reason=reason,
            )
            return False
        return self._take_pending(verdict, reason)

    async def _async_acquire_hold(
        self, candidate: PendingCandidate, delay: float
    ) -> None:
        """Suspend the timed-preset expiration while the candidate waits.

        The hold is an optimisation against one specific race — an expiration
        landing inside the debounce would replace the intent and make the demand
        look stale. When the thermostat publishes no such contract, or refuses the
        request, the debounce simply proceeds without it.
        """
        try:
            if not isinstance(self._thermostat, InterfacePresetExpirationHold):
                return
        except TypeError:  # pragma: no cover - a non-protocol runtime object
            return

        token: str | None = None
        try:
            token = await self._thermostat.async_hold_preset_expiration(
                DEMAND_ORIGIN, float(delay)
            )
        except Exception:  # pylint: disable=broad-except
            _LOGGER.debug(
                "%s - the timed-preset hold was refused; the debounce proceeds without it",
                self._thermostat,
            )
            return

        # The candidate may have been decided while the hold was being requested:
        # keeping the token then would suspend an expiration nobody waits for.
        if candidate is not self._pending:
            await self._async_release_hold_token(token)
            return
        candidate.hold_token = token

    async def _async_release_hold(self, candidate: PendingCandidate) -> None:
        """Release the hold attached to a candidate being decided."""
        token = candidate.hold_token
        candidate.hold_token = None
        if token is not None:
            await self._async_release_hold_token(token)

    async def _async_release_hold_token(self, token: str | None) -> None:
        """Release one hold token; releasing twice is harmless by contract."""
        if token is None:
            return
        release = getattr(self._thermostat, "async_release_preset_expiration", None)
        if release is None:  # pragma: no cover - the contract is paired
            return
        try:
            await release(token)
        except Exception:  # pylint: disable=broad-except
            _LOGGER.debug(
                "%s - releasing a timed-preset hold failed; it expires by itself",
                self._thermostat,
            )

    # ------------------------------------------------------------------
    # Verdicts
    # ------------------------------------------------------------------

    def _record(
        self,
        verdict: str,
        *,
        equipment: Any = None,
        value: Any = None,
        reason: str = "",
    ) -> None:
        """Report one verdict to the sink, keeping the last one in memory.

        The policy never builds the trace: the observability capability owns the
        shape and the publication. This call is therefore the whole coupling
        between the decision engine and what a user can read.
        """
        decision = {
            "verdict": verdict,
            "equipment": equipment,
            "value": value,
            "reason": reason,
        }
        self._last_decision = decision
        sink = self._decision_sink
        if sink is None:
            return
        try:
            sink(**decision)
        except Exception:  # pylint: disable=broad-except
            _LOGGER.exception(
                "%s - the verdict sink failed; the decision is unaffected",
                self._thermostat,
            )
            return
        self._schedule_state_refresh()

    def _schedule_state_refresh(self) -> None:
        """Ask the thermostat to republish its attributes, at most once per loop.

        The trace and the budget are published through ``add_custom_attributes``,
        which the core calls when *it* writes the thermostat state. Without this
        nudge a change would only become visible on the next cycle of the
        thermostat, which for an idle thermostat can be minutes. The refresh is
        coalesced because a single observation can record several verdicts, and
        each one must not cost a state write.

        Called from the verdict path, and from every path that changes the budget
        without taking a decision — the inactivity reset, the gesture rearm and a
        configuration change that moves the maximum — so a restored budget is
        visible at once instead of on the next decision.

        The refresh is contained: a thermostat without the extension, or one that
        raises, leaves the recorded trace and budget in place — publishing is
        cosmetic, and a failure must never surface in the observation hook.
        """
        if self._refresh_scheduled:
            return
        refresh = getattr(self._thermostat, "async_request_state_refresh", None)
        if refresh is None:
            return

        self._refresh_scheduled = True

        async def _refresh() -> None:
            try:
                await refresh()
            except Exception:  # pylint: disable=broad-except
                _LOGGER.debug(
                    "%s - the thermostat refused a state refresh; "
                    "the trace and the budget stay recorded",
                    self._thermostat,
                )
            finally:
                self._refresh_scheduled = False

        try:
            self._hass.async_create_task(_refresh())
        except Exception:  # pylint: disable=broad-except
            self._refresh_scheduled = False


__all__: list[str] = [
    "BudgetState",
    "FollowManager",
    "PendingCandidate",
]
