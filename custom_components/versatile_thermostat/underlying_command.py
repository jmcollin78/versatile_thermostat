"""Service-call outcomes and correlation reports for underlying climate commands."""

from __future__ import annotations

import time
from contextlib import nullcontext
from typing import Any

from homeassistant.const import ATTR_TEMPERATURE
from vtherm_api import UnderlyingCommandKind, UnderlyingCommandOutcome, UnderlyingCommandReport
from vtherm_api.log_collector import get_vtherm_logger

from .operation_context import OperationContext, current_operation_context, operation_scope

_LOGGER = get_vtherm_logger(__name__)


def command_context(under: Any, cause: str | None) -> OperationContext | None:
    """Capture the operation of this task, or an explicitly supplied command cause."""
    return current_operation_context(under._thermostat) or (OperationContext(cause, None) if cause is not None else None)


async def async_call_underlying_service(under: Any, domain: str, service: str, service_data=None, blocking=False, context=None, target=None, return_response=False) -> tuple[Any, UnderlyingCommandOutcome]:
    """Apply the common command gate and return the response and actual service outcome."""
    if under.is_command_blocked(domain, service):
        return None, UnderlyingCommandOutcome.BLOCKED
    try:
        response = await under._hass.services.async_call(domain, service, service_data, blocking, context, target, return_response)
    except Exception as error:
        _LOGGER.error("%s - Error calling service %s.%s: %s. The underlying will not change its state.", under, domain, service, error)
        return None, UnderlyingCommandOutcome.FAILED
    under._last_command_sent_datetime = under._thermostat.now
    return response, UnderlyingCommandOutcome.SENT


async def async_report_climate_command(under: Any, kind: UnderlyingCommandKind, value: str | float, outcome: UnderlyingCommandOutcome, operation: OperationContext | None) -> None:
    """Report an induced attempt; ordinary commands deliberately produce no report."""
    if operation is None:
        return
    report = UnderlyingCommandReport(
        climate_entity_id=under.entity_id,
        kind=kind,
        hvac_mode=str(value) if kind == UnderlyingCommandKind.HVAC_MODE else None,
        target_temperature=value if kind == UnderlyingCommandKind.TARGET_TEMPERATURE else None,
        origin=operation.origin,
        outcome=outcome,
        is_deferred=operation.is_deferred,
        demand_id=operation.demand_id,
        monotonic=time.monotonic(),
    )
    await under._thermostat.external_manager.async_on_underlying_command_sent(report)


async def async_send_climate_command(under: Any, service: str, data: dict, operation: OperationContext | None, blocking: bool = False) -> None:
    """Send and report one mode or temperature command after the normal inhibition gate."""
    with operation_scope(under._thermostat, operation) if operation is not None else nullcontext():
        if blocking:
            await under.hass_services_async_call("climate", service, data, blocking=True)
        else:
            await under.hass_services_async_call("climate", service, data)


async def async_report_service_outcome(under: Any, domain: str, service: str, data: dict | None, outcome: UnderlyingCommandOutcome) -> None:
    """Report a climate service attempt at the common service boundary."""
    if domain != "climate" or service not in ("set_hvac_mode", "set_temperature") or data is None:
        return
    operation = current_operation_context(under._thermostat)
    if service == "set_hvac_mode":
        await async_report_climate_command(under, UnderlyingCommandKind.HVAC_MODE, data["hvac_mode"], outcome, operation)
        return
    # A set_temperature may carry the hvac_mode of a restart: it is reported as a mode command too
    if "hvac_mode" in data:
        await async_report_climate_command(under, UnderlyingCommandKind.HVAC_MODE, data["hvac_mode"], outcome, operation)
    await async_report_climate_command(under, UnderlyingCommandKind.TARGET_TEMPERATURE, data.get(ATTR_TEMPERATURE, data.get("target_temp_high")), outcome, operation)
