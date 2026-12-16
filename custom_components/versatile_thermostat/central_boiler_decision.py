"""Decision of the central boiler, by a decider plugin registered through vtherm_api or by the thresholds.

At every decision of the central boiler, the core asks the decider registered with
``VThermAPI.register_central_boiler_decider`` and applies its answer: True to heat, False not
to heat. Without a decider, or when it answers None, raises or returns something other than a
bool, the two thresholds decide, as they do without any plugin. While the central configuration
is unloaded, a registered decider is not asked and the boiler keeps the state the core last
applied: a reload of the central configuration, or turning its boiler off, does not switch it.

A decision requested by the plugin runs after the current one, never inside the request: a
non-blocking service call starts its handler at once, so a plugin that follows the boiler entity
could otherwise run a decision inside the command of another one, before that one has recorded
the new state of the boiler. A request made by the decider from inside its own answer is refused:
the decision it would queue would ask the decider again, endlessly.
"""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING

from vtherm_api import CentralBoilerDecisionRequest, VThermAPI
from vtherm_api.log_collector import get_vtherm_logger

if TYPE_CHECKING:
    from .feature_central_boiler_manager import FeatureCentralBoilerManager

_LOGGER = get_vtherm_logger(__name__)


def _class_name(decider: object) -> str:
    """Full name of the class of a decider, to name it in the logs."""
    return f"{type(decider).__module__}.{type(decider).__qualname__}"


class CentralBoilerDecision:
    """The central boiler as the vtherm_api facade reaches it (``InterfaceCentralBoilerRuntime``),
    and the decision of its state by the registered decider or the thresholds."""

    def __init__(self, manager: FeatureCentralBoilerManager, vtherm_api: VThermAPI) -> None:
        self._manager = manager
        self._vtherm_api = vtherm_api
        # True while the central configuration that holds the boiler commands is set up
        self._central_configuration_loaded = False
        # Name of the decider whose answer the last decision applied; None when the thresholds decided
        self._decided_by: str | None = None
        # True while the decider is answering
        self._decider_answering = False

    def central_configuration_changed(self, loaded: bool) -> None:
        """The central configuration that holds the boiler commands is set up (True) or unloaded (False).

        While it is unloaded, the decider is not asked and no decision is requested: its answers would
        command a boiler configuration that no longer exists. With a decider registered, the boiler keeps
        the state the core last applied instead of switching to the thresholds; without one, the
        thresholds behave as always.
        """
        self._central_configuration_loaded = loaded

    @property
    def is_configured(self) -> bool:
        """True if the central configuration is set up and the central boiler has an activation or a deactivation command."""
        return self._central_configuration_loaded and self._manager.is_configured

    def request_decision(self) -> None:
        """Decide the state of the central boiler again, after the caller returns to the event loop.

        Never decides inside the call. While the central boiler is not ready, nothing is decided:
        the decision taken when it becomes ready asks the decider. Raises RuntimeError when called
        while the decider answers: the decision then falls back to the thresholds, as for any error
        of the decider, and no chain of decisions starts. The vtherm_api facade has checked the
        event loop thread before calling it.
        """
        if self._decider_answering:
            raise RuntimeError("A central boiler decision cannot be requested while the decider answers")
        self._manager.hass.async_create_task(self._async_decide_if_ready(), "central boiler decision", eager_start=False)

    async def _async_decide_if_ready(self) -> None:
        if self._central_configuration_loaded and self._manager.is_ready:
            await self._manager.calculate_central_boiler_state(None)

    def decide(self) -> bool | None:
        """Return True if the central boiler must heat: the on / off answer of the registered decider,
        else the threshold rule (number of active VTherms or their total power). While the central
        configuration is unloaded with a decider registered, return the state the core last applied,
        None while unknown: nothing is switched and a pending activation is cancelled."""
        manager = self._manager
        threshold_decision = manager.is_nb_active_active_for_boiler_exceeded or manager.is_total_power_active_for_boiler_exceeded
        self._decided_by = None
        decider = self._vtherm_api.get_central_boiler_decider()
        if decider is None:
            return threshold_decision
        if not self._central_configuration_loaded:
            # The thresholds do not take the decider's place during an unload: the boiler would be switched,
            # and left so when the central configuration comes back without its boiler
            _LOGGER.debug("%s - the central configuration is not loaded: the decider is not asked and the boiler keeps its state", manager)
            return manager.is_on

        request = CentralBoilerDecisionRequest(threshold_decision=threshold_decision, is_on=manager.is_on)
        self._decider_answering = True
        try:
            answer = decider.decide_central_boiler(request)
        except Exception as exc:  # pylint: disable=broad-except  # a failing plugin never breaks the boiler decision
            _LOGGER.error("%s - the central boiler decider %s raised %r. The thresholds decide", manager, _class_name(decider), exc)
            return threshold_decision
        finally:
            self._decider_answering = False
        if answer is None:
            _LOGGER.debug("%s - the central boiler decider %s leaves the decision to the thresholds", manager, _class_name(decider))
            return threshold_decision
        if not isinstance(answer, bool):
            if inspect.iscoroutine(answer):
                answer.close()  # a coroutine is never awaited: close it so that it does not warn when collected
            _LOGGER.warning("%s - the central boiler decider %s returned %r, which is not a bool. The thresholds decide", manager, _class_name(decider), answer)
            return threshold_decision
        if self._vtherm_api.get_central_boiler_decider() is not decider:
            _LOGGER.warning("%s - the central boiler decider %s removed its registration while answering. The thresholds decide", manager, _class_name(decider))
            return threshold_decision

        _LOGGER.debug("%s - the central boiler decider %s answers %s (thresholds: %s)", manager, _class_name(decider), answer, threshold_decision)
        self._decided_by = _class_name(decider)
        return answer

    @property
    def log_suffix(self) -> str:
        """End of the event log line of the last decision: the decider, when its answer was applied.
        Read right after decide(), before anything is awaited: the next decision replaces it."""
        return f" - decided by {self._decided_by}" if self._decided_by else ""
