""" Some usefull commons class """

# pylint: disable=line-too-long

import logging
import math
from collections.abc import Mapping
from typing import Any
from vtherm_api.log_collector import get_vtherm_logger

from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.template import is_template_string

try:
    from homeassistant.helpers.typing import Undefined
except ImportError:  # Home Assistant before 2026.12 only has the deprecated alias
    from homeassistant.helpers.typing import UNDEFINED as Undefined

from .const import ServiceConfigurationError, DOMAIN, DEFAULT_STEP_TEMPERATURE

_LOGGER = get_vtherm_logger(__name__)


def is_finite_number(value: Any) -> bool:
    """True for a finite int or float (a bool is not a number here)"""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def read_device_model(device_info: Any) -> Any:
    """Return the model declared by a device info, whatever shape it has.

    ``Entity.device_info`` is a ``DeviceInfo`` for most integrations but is
    still a plain mapping for some of them, and a ``ChildDeviceInfo``, which
    has no model field at all, for a sub device. Reading the model as an
    attribute only works for the first shape, so the shapes are told apart
    here once instead of at each call site. ``Any`` because a plain mapping
    holds whatever its integration put in it.
    """
    if device_info is None:
        return None
    model = device_info.get("model") if isinstance(device_info, Mapping) else getattr(device_info, "model", None)
    return None if model is Undefined else model


def sanitize_temperature_step(value: Any) -> float:
    """Return a usable temperature step.

    A step that is not a strictly positive number cannot be used by the
    temperature entities (a zero step makes the frontend compute NaN values)
    so stored configurations holding one fall back to the default step.
    A value stored as a numeric string is accepted, like the configuration
    forms do when they coerce the user input.
    """
    try:
        step = float(value)
    except (TypeError, ValueError):
        return DEFAULT_STEP_TEMPERATURE
    return step if math.isfinite(step) and step > 0 else DEFAULT_STEP_TEMPERATURE


def round_to_nearest(n: float, x: float) -> float:
    """Round a number to the nearest x (which should be decimal but not null)
    Example:
        nombre1 = 3.2
        nombre2 = 4.7
        x = 0.3

        nombre_arrondi1 = round_to_nearest(nombre1, x)
        nombre_arrondi2 = round_to_nearest(nombre2, x)

        print(nombre_arrondi1)  # Output: 3.3
        print(nombre_arrondi2)  # Output: 4.6
    """
    assert x > 0
    return round(n * (1 / x)) / (1 / x)


def check_and_extract_service_configuration(service_config) -> dict:
    """Raise a ServiceConfigurationError. In return you have a dict formatted like follows.
    Example if you call with 'climate.central_boiler/climate.set_temperature/temperature:10':
    {
        "service_domain": "climate",
        "service_name": "set_temperature",
        "entity_id": "climate.central_boiler",
        "entity_domain": "climate",
        "entity_name": "central_boiler",
        "data": {
            "temperature": "10"
        },
        "attribute_name": "temperature",
        "attribute_value: "10"
    }

    For this example 'switch.central_boiler/switch.turn_off' you will have this:
    {
        "service_domain": "switch",
        "service_name": "turn_off",
        "entity_id": "switch.central_boiler",
        "entity_domain": "switch",
        "entity_name": "central_boiler",
        "data": { },
    }

    The value may be a Home Assistant template (it contains '{{', '{%' or '{#'). It is then kept as is, may contain '/' and ':' and is rendered by the caller
    each time the service is called. Example 'climate.hc1/climate.set_temperature/temperature:{{ states("sensor.t") | float(20) + 1 }}'
    gives an additional "is_template": True key (absent for legacy configurations) and the template string in "attribute_value" and "data".

    All values are striped (white space are removed) and are string
    """

    ret = {}

    if service_config is None:
        return ret

    # Only a templated configuration may contain '/' or ':' in its value. Others are parsed exactly as before.
    has_template = is_template_string(service_config)
    parties = service_config.split("/", 2) if has_template else service_config.split("/")
    if len(parties) < 2:
        raise ServiceConfigurationError(
            f"Incorrect service configuration. Service {service_config} should be formatted with: 'entity_name/service_name[/data]'. See README for more information."
        )
    entity_id = parties[0]
    service_name = parties[1]

    service_infos = service_name.split(".")
    if len(service_infos) != 2:
        raise ServiceConfigurationError(
            f"Incorrect service configuration. The service {service_config} should be formatted like: 'domain.service_name' (ex: 'switch.turn_on'). See README for more information."
        )

    ret.update(
        {
            "service_domain": service_infos[0].strip(),
            "service_name": service_infos[1].strip(),
        }
    )

    entity_infos = entity_id.split(".")
    if len(entity_infos) != 2:
        raise ServiceConfigurationError(
            f"Incorrect service configuration. The entity_id {entity_id} should be formatted like: 'domain.entity_name' (ex: 'switch.central_boiler_switch'). See README for more information."
        )

    ret.update(
        {
            "entity_domain": entity_infos[0].strip(),
            "entity_name": entity_infos[1].strip(),
            "entity_id": entity_id.strip(),
        }
    )

    if len(parties) == 3:
        data = parties[2]
        if len(data) > 0:
            data_infos = None
            data_infos = data.split(":", 1) if has_template else data.split(":")
            if (
                len(data_infos) != 2
                or len(data_infos[0]) <= 0
                or len(data_infos[1]) <= 0
            ):
                raise ServiceConfigurationError(
                    f"Incorrect service configuration. The data {data} should be formatted like: 'attribute:value' (ex: 'value:25'). See README for more information."
                )

            ret.update(
                {
                    "attribute_name": data_infos[0].strip(),
                    "attribute_value": data_infos[1].strip(),
                    "data": {data_infos[0].strip(): data_infos[1].strip()},
                }
            )
            if is_template_string(data_infos[1]):
                # key only added for templates so that legacy configurations give exactly the same dict as before
                ret["is_template"] = True
        else:
            raise ServiceConfigurationError(
                f"Incorrect service configuration. The data {data} should be formatted like: 'attribute:value' (ex: 'value:25'). See README for more information."
            )
    else:
        ret.update({"data": {}})

    _LOGGER.debug(
        "check_and_extract_service_configuration(%s) gives '%s'", service_config, ret
    )
    return ret


def write_event_log(logger: logging.Logger, vtherm: "BaseThermostat", message: str):
    """Write an event log entry for the thermostat."""
    logger.info("%s - ---------------------> NEW EVENT: %s --------------------------------------------------------------", vtherm, message)


async def cleanup_orphan_entity(
    hass: HomeAssistant,
    entry: ConfigEntry,
    domain: str,
    device_name: str,
    unique_id_suffix: str,
) -> None:
    """Remove an orphan entity from entity registry if it exists but is no longer needed.

    This generic function can be used for any entity type that needs to be
    conditionally created/removed based on configuration changes.

    Args:
        hass: The Home Assistant instance.
        entry: The config entry for the thermostat.
        domain: The entity domain (e.g., "sensor", "binary_sensor", "switch").
        device_name: The device name used to build the unique_id.
        unique_id_suffix: The suffix appended to the device name (e.g., "auto_tpi_learning").
    """
    registry = er.async_get(hass)
    # Build the expected unique_id for the entity
    expected_unique_id = f"{device_name}_{unique_id_suffix}"

    # Find entity by unique_id within this config entry
    entity_id = registry.async_get_entity_id(
        domain, DOMAIN, expected_unique_id
    )

    if entity_id:
        entity_entry = registry.async_get(entity_id)
        if entity_entry and entity_entry.config_entry_id == entry.entry_id:
            _LOGGER.debug(
                "Removing orphan %s entity %s from registry (feature disabled)",
                domain,
                entity_id
            )
            registry.async_remove(entity_id)
