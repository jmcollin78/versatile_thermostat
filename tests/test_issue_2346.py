# pylint: disable=protected-access, unused-argument, line-too-long
"""Reproduction of the invalid temperature step of the issue: a thermostat configured
with a temperature step of 0 (or any non-positive value).

Such a step reaches `climate.target_temp_step` and the `number` entities that hold the
preset temperatures. The frontend then computes `Math.round(value / step) * step`, which
is not a number, and refuses to set a temperature any more.

Two protections are checked here: the configuration forms refuse a non-positive step, and
an already stored (legacy) non-positive step falls back to the default step.
"""

import pytest
import voluptuous as vol

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.components.number import DOMAIN as NUMBER_DOMAIN

from pytest_homeassistant.common import MockConfigEntry

from custom_components.versatile_thermostat.base_thermostat import BaseThermostat
from custom_components.versatile_thermostat.commons import sanitize_temperature_step
from custom_components.versatile_thermostat.config_schema import (
    STEP_CENTRAL_MAIN_DATA_SCHEMA,
    STEP_CENTRAL_SPEC_MAIN_DATA_SCHEMA,
)

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import

STEP_SCHEMAS = [
    ("central_main", STEP_CENTRAL_MAIN_DATA_SCHEMA),
    ("central_spec_main", STEP_CENTRAL_SPEC_MAIN_DATA_SCHEMA),
]


def make_step_input(step=None) -> dict:
    """The mandatory fields of both step schemas, with an optional step."""
    user_input = {
        CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
        CONF_TEMP_MIN: 15.0,
        CONF_TEMP_MAX: 30.0,
    }
    if step is not None:
        user_input[CONF_STEP_TEMPERATURE] = step
    return user_input


@pytest.mark.parametrize("schema_name, schema", STEP_SCHEMAS)
@pytest.mark.parametrize("step", [0, 0.0, -1, -0.1, 0.05, "0"])
def test_schema_refuses_non_positive_step(schema_name, schema, step):
    """A step lower than the default step is refused by the configuration forms."""
    with pytest.raises(vol.Invalid):
        schema(make_step_input(step))


@pytest.mark.parametrize("schema_name, schema", STEP_SCHEMAS)
@pytest.mark.parametrize("step", [0.1, 0.5, 1, "0.5"])
def test_schema_accepts_valid_step(schema_name, schema, step):
    """A positive step is accepted and kept as a float."""
    validated = schema(make_step_input(step))
    assert validated[CONF_STEP_TEMPERATURE] == float(step)


@pytest.mark.parametrize("schema_name, schema", STEP_SCHEMAS)
def test_schema_defaults_the_step(schema_name, schema):
    """An omitted step gets the default step."""
    validated = schema(make_step_input())
    assert validated[CONF_STEP_TEMPERATURE] == DEFAULT_STEP_TEMPERATURE


@pytest.mark.parametrize(
    "value, expected",
    [
        (0.5, 0.5),
        ("0.5", 0.5),
        (1, 1.0),
        (0, DEFAULT_STEP_TEMPERATURE),
        (0.0, DEFAULT_STEP_TEMPERATURE),
        (-1, DEFAULT_STEP_TEMPERATURE),
        (None, DEFAULT_STEP_TEMPERATURE),
        ("abc", DEFAULT_STEP_TEMPERATURE),
        (float("nan"), DEFAULT_STEP_TEMPERATURE),
    ],
)
def test_sanitize_temperature_step(value, expected):
    """A non-positive or unusable step is replaced by the default step."""
    assert sanitize_temperature_step(value) == expected


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_config_flow_refuses_non_positive_step(
    hass: HomeAssistant, skip_hass_states_get
):
    """The configuration flow refuses a step of 0 instead of storing it."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] == FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE}
    )
    assert result["type"] == FlowResultType.MENU

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "main"}
    )
    assert result["type"] == FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "TheOverClimateMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_DEVICE_POWER: 1,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
            CONF_USE_CENTRAL_MODE: False,
        },
    )
    assert result["type"] == FlowResultType.FORM

    with pytest.raises(InvalidData) as exc_info:
        await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input=make_step_input(step=0),
        )

    assert CONF_STEP_TEMPERATURE in exc_info.value.schema_errors
    # No entry was created with the refused value
    assert hass.config_entries.async_entries(DOMAIN) == []

    hass.config_entries.flow.async_abort(result["flow_id"])


@pytest.fixture
def legacy_config_entry() -> MockConfigEntry:
    """An over_switch VTherm whose stored configuration holds a step of 0."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="TheOverSwitchMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverSwitchMockName",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH,
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_TPI_COEF_INT: 0.3,
            CONF_TPI_COEF_EXT: 0.01,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.0,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.0,
            CONF_DEVICE_POWER: 200,
        },
    )


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_stored_non_positive_step_falls_back_to_default(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
    fake_underlying_switch: MockSwitch,
    legacy_config_entry: MockConfigEntry,
):
    """A thermostat already stored with a step of 0 uses the default step."""
    entity: BaseThermostat = await create_thermostat(
        hass, legacy_config_entry, "climate.theoverswitchmockname"
    )
    assert entity
    assert entity.target_temperature_step == DEFAULT_STEP_TEMPERATURE

    preset_number = search_entity(
        hass, "number.theoverswitchmockname_preset_eco_temp", NUMBER_DOMAIN
    )
    assert preset_number is not None
    assert preset_number.native_step == DEFAULT_STEP_TEMPERATURE
    assert preset_number.native_step > 0
