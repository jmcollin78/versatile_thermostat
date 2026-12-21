# pylint: disable=unused-argument, line-too-long, too-many-lines
""" Test the Versatile Thermostat config flow """

from typing import Any, cast

from homeassistant.data_entry_flow import FlowResultType
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import SOURCE_USER, ConfigEntry

from custom_components.versatile_thermostat.const import DOMAIN
from custom_components.versatile_thermostat.config_flow import (
    VersatileThermostatBaseConfigFlow,
)
from custom_components.versatile_thermostat.config_schema import (
    STEP_CENTRAL_PRESENCE_DATA_SCHEMA,
)

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import
from .const import *  # pylint: disable=wildcard-import, unused-wildcard-import


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_show_form(hass: HomeAssistant, init_vtherm_api) -> None:
    """Test that the form is served with no input"""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == SOURCE_USER


async def test_central_presence_selector_accepts_multiple_entities(
    hass: HomeAssistant, init_vtherm_api
) -> None:
    """The central presence selector offers multi-entity selection."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_USER},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CENTRAL_CONFIG},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={"next_step_id": "features"},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_USE_PRESENCE_FEATURE: True},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={"next_step_id": "presence"},
    )

    presence_selector = result["data_schema"].schema[CONF_PRESENCE_SENSOR]
    assert presence_selector.config["multiple"] is True
    assert CONF_PRESENCE_TEMPLATE in result["data_schema"].schema
    selected_entities = ["person.alex", "person.sam"]
    assert result["data_schema"](
        {CONF_PRESENCE_SENSOR: selected_entities}
    )[CONF_PRESENCE_SENSOR] == selected_entities
    template_only = result["data_schema"](
        {CONF_PRESENCE_TEMPLATE: "{{ true }}"}
    )
    assert template_only[CONF_PRESENCE_TEMPLATE] == "{{ true }}"
    combined = result["data_schema"](
        {
            CONF_PRESENCE_SENSOR: selected_entities,
            CONF_PRESENCE_TEMPLATE: "{{ true }}",
        }
    )
    assert combined[CONF_PRESENCE_SENSOR] == selected_entities
    assert combined[CONF_PRESENCE_TEMPLATE] == "{{ true }}"


async def _open_central_presence_form(hass: HomeAssistant) -> dict[str, Any]:
    """Open the presence form of a central configuration flow."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CENTRAL_CONFIG},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "features"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={CONF_USE_PRESENCE_FEATURE: True}
    )
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "presence"}
    )


async def test_central_presence_requires_a_non_empty_source(
    hass: HomeAssistant, init_vtherm_api
) -> None:
    """Presence cannot be enabled without an entity list or template."""
    result = await _open_central_presence_form(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={}
    )

    assert result["step_id"] == "presence"
    assert result["errors"]["base"] == "configuration_not_complete"


async def test_presence_template_syntax_is_validated(
    hass: HomeAssistant, init_vtherm_api
) -> None:
    """An invalid presence template is returned as a field-level form error."""
    result = await _open_central_presence_form(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_PRESENCE_TEMPLATE: "{{ invalid"},
    )

    assert result["step_id"] == "presence"
    assert result["errors"][CONF_PRESENCE_TEMPLATE] == "presence_template_invalid"


async def test_presence_template_only_source_is_accepted(
    hass: HomeAssistant, init_vtherm_api
) -> None:
    """A template can configure presence without an entity selection."""
    result = await _open_central_presence_form(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_PRESENCE_TEMPLATE: "{{ true }}"},
    )

    assert result["step_id"] == "menu"


async def test_presence_entity_list_and_template_can_be_combined(
    hass: HomeAssistant, init_vtherm_api
) -> None:
    """The presence form accepts both independent sources together."""
    hass.states.async_set("person.alex", STATE_HOME)
    result = await _open_central_presence_form(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_PRESENCE_SENSOR: ["person.alex"],
            CONF_PRESENCE_TEMPLATE: "{{ true }}",
        },
    )

    assert result["step_id"] == "menu"


async def test_legacy_presence_entity_is_prefilled_as_a_list(
    hass: HomeAssistant, init_vtherm_api
) -> None:
    """A legacy single presence entity is suggested to the multi-entity selector."""
    flow = VersatileThermostatBaseConfigFlow(
        {
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH,
            CONF_PRESENCE_SENSOR: "person.alex",
        }
    )
    with patch.object(flow, "async_show_form", return_value={"type": "form"}) as show_form:
        result = await flow.generic_step(
            "presence",
            STEP_CENTRAL_PRESENCE_DATA_SCHEMA,
            None,
            MagicMock(),
        )

    assert result == {"type": "form"}
    schema = show_form.call_args.kwargs["data_schema"]
    presence_marker = next(
        key for key in schema.schema if key == CONF_PRESENCE_SENSOR
    )
    assert presence_marker.description == {
        "suggested_value": ["person.alex"]
    }


@pytest.mark.parametrize(
    "power_unit",
    [POWER_UNIT_WATT, POWER_UNIT_KILO_WATT],
)
async def test_config_flow_main_power_unit_options_and_acceptance(
    hass: HomeAssistant,
    init_central_config,
    skip_hass_states_get,
    power_unit,
) -> None:
    """The main form exposes and accepts each VTherm power unit option."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_USER},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={"next_step_id": "main"},
    )

    form_result = cast(dict[str, Any], result)
    assert form_result["type"] == FlowResultType.FORM
    assert form_result["data_schema"].schema[CONF_POWER_UNIT].config["options"] == CONF_POWER_UNITS
    assert (
        form_result["data_schema"](
            {
                CONF_NAME: "Power unit test",
                CONF_TEMP_SENSOR: "sensor.temperature",
                CONF_CYCLE_MIN: 5,
            }
        )[CONF_POWER_UNIT]
        == POWER_UNIT_WATT
    )

    # The submitted unit is accepted: the flow moves back to the menu, which only
    # offers finalize when the collected configuration is complete.
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Power unit test",
            CONF_TEMP_SENSOR: "sensor.temperature",
            CONF_CYCLE_MIN: 5,
            CONF_DEVICE_POWER: 2.0,
            CONF_POWER_UNIT: power_unit,
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "type"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "type"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_HEATER_KEEP_ALIVE: 0,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_AC_MODE: False,
            CONF_INVERSE_SWITCH: False,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result.get("errors") is None
    assert "finalize" in result["menu_options"]

    # The unit selected in the main form is the one stored in the created entry.
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "finalize"}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_POWER_UNIT] == power_unit
    assert result["data"][CONF_DEVICE_POWER] == 2.0


@pytest.mark.parametrize(
    "power_unit",
    CONF_CENTRAL_POWER_UNITS,
)
async def test_config_flow_central_power_unit_options_and_acceptance(
    hass: HomeAssistant,
    init_vtherm_api,
    skip_hass_states_get,
    power_unit,
) -> None:
    """The central power form exposes and accepts W, kW, and Auto."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_USER},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CENTRAL_CONFIG},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={"next_step_id": "features"},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_USE_POWER_FEATURE: True},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={"next_step_id": "power"},
    )

    form_result = cast(dict[str, Any], result)
    assert form_result["type"] == FlowResultType.FORM
    assert form_result["data_schema"].schema[CONF_POWER_UNIT].config["options"] == CONF_CENTRAL_POWER_UNITS
    assert (
        form_result["data_schema"](
            {
                CONF_POWER_SENSOR: "sensor.power",
                CONF_MAX_POWER_SENSOR: "sensor.max_power",
            }
        )[CONF_POWER_UNIT]
        == POWER_UNIT_AUTO
    )

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_POWER_SENSOR: "sensor.power",
            CONF_MAX_POWER_SENSOR: "sensor.max_power",
            CONF_POWER_UNIT: power_unit,
            CONF_PRESET_POWER: 13,
        },
    )
    assert result.get("type") == FlowResultType.MENU

    hass.config_entries.flow.async_abort(result["flow_id"])


async def _start_over_switch_flow(hass: HomeAssistant, main_config=None):
    """Init a thermostat_over_switch flow and fill the main and type steps.

    Returns the flow id, positioned on the menu after the type step.
    """
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == SOURCE_USER

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH},
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "main"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "main"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input=main_config
        if main_config
        else {
            CONF_NAME: "TheOverSwitchMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5.0,
            CONF_DEVICE_POWER: 1.0,
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "type"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "type"
    assert result.get("errors") == {}

    return await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_HEATER_KEEP_ALIVE: 0,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_AC_MODE: False,
            CONF_INVERSE_SWITCH: False,
        },
    )


async def test_user_config_flow_over_switch_menu_follows_the_configuration(
    hass: HomeAssistant, skip_hass_states_get, init_central_config
):
    """The over-switch menu only offers the steps of the features configured so far"""
    result = await _start_over_switch_flow(hass)
    assert result["type"] == FlowResultType.MENU
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "tpi",
        "presets",
        "window",
        "power",
        "presence",
        "advanced",
        "lock",
        "humidity",
        "finalize",  # every option still uses the central configuration
    ]

    # Enabling every feature adds their steps and leaves the configuration incomplete
    # until each of them has been configured.
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "features"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_USE_MOTION_FEATURE: True,
            CONF_USE_POWER_FEATURE: True,
            CONF_USE_PRESENCE_FEATURE: True,
            CONF_USE_WINDOW_FEATURE: True,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "tpi",
        "presets",
        "window",
        "motion",
        "power",
        "presence",
        "advanced",
        "lock",
        "humidity",
        "configuration_not_complete",  # motion needs a motion sensor
    ]

    hass.config_entries.flow.async_abort(result["flow_id"])


async def test_user_config_flow_over_switch_with_central_config(
    hass: HomeAssistant, skip_hass_states_get, init_central_config
):
    """A complete over-switch flow over the central configuration creates the entry"""
    result = await _start_over_switch_flow(hass)

    for step, user_input in (
        ("tpi", {CONF_USE_TPI_CENTRAL_CONFIG: True}),
        ("presets", {CONF_USE_PRESETS_CENTRAL_CONFIG: True}),
        (
            "features",
            {
                CONF_USE_MOTION_FEATURE: True,
                CONF_USE_POWER_FEATURE: True,
                CONF_USE_PRESENCE_FEATURE: True,
                CONF_USE_WINDOW_FEATURE: True,
            },
        ),
        (
            "window",
            {
                CONF_WINDOW_SENSOR: "binary_sensor.window_sensor",
                CONF_USE_WINDOW_CENTRAL_CONFIG: True,
            },
        ),
        (
            "motion",
            {
                CONF_MOTION_SENSOR: "input_boolean.motion_sensor",
                CONF_USE_MOTION_CENTRAL_CONFIG: True,
            },
        ),
        ("power", {CONF_USE_POWER_CENTRAL_CONFIG: True}),
        ("presence", {CONF_USE_PRESENCE_CENTRAL_CONFIG: True}),
        ("advanced", {CONF_USE_ADVANCED_CENTRAL_CONFIG: True}),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input={"next_step_id": step}
        )
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == step
        assert result.get("errors") == {}

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input=user_input
        )
        assert result["type"] == FlowResultType.MENU
        assert result["step_id"] == "menu"
        assert result.get("errors") is None

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "finalize"}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result.get("errors") is None
    assert result["data"] == (
        MOCK_TH_OVER_SWITCH_USER_CONFIG
        | MOCK_TH_OVER_SWITCH_MAIN_CONFIG
        | MOCK_TH_OVER_SWITCH_TYPE_CONFIG
        | {
            # The main step fills the temperature bounds with the unit defaults
            CONF_TEMP_MIN: 7,
            CONF_TEMP_MAX: 35,
            CONF_STEP_TEMPERATURE: 0.1,
        }
        | {CONF_WINDOW_SENSOR: "binary_sensor.window_sensor"}
        | {CONF_MOTION_SENSOR: "input_boolean.motion_sensor"}
        # | {CONF_PRESENCE_SENSOR: "person.presence_sensor"} now in central config
        | {
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
            CONF_USE_TPI_CENTRAL_CONFIG: True,
            CONF_USE_PRESETS_CENTRAL_CONFIG: True,
            CONF_USE_WINDOW_CENTRAL_CONFIG: True,
            CONF_USE_MOTION_CENTRAL_CONFIG: True,
            CONF_USE_POWER_CENTRAL_CONFIG: True,
            CONF_USE_PRESENCE_CENTRAL_CONFIG: True,
            CONF_USE_ADVANCED_CENTRAL_CONFIG: True,
            CONF_USE_LOCK_CENTRAL_CONFIG: True,
            CONF_USE_CENTRAL_MODE: True,
            CONF_USED_BY_CENTRAL_BOILER: False,
            CONF_USE_WINDOW_FEATURE: True,
            CONF_USE_MOTION_FEATURE: True,
            CONF_USE_POWER_FEATURE: True,
            CONF_USE_PRESENCE_FEATURE: True,
            CONF_USE_CENTRAL_BOILER_FEATURE: False,
        }
    )
    assert result["result"]
    assert result["result"].domain == DOMAIN
    assert result["result"].version == 2
    assert result["result"].title == "TheOverSwitchMockName"
    assert isinstance(result["result"], ConfigEntry)


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_user_config_flow_over_climate(
    hass: HomeAssistant, skip_hass_states_get
):  # pylint: disable=unused-argument
    """Test the config flow with all thermostat_over_climate features and never use central config.
    We don't use any features"""
    # await create_central_config(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == SOURCE_USER

    # 1. Type
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "presets",
        "advanced",
        "lock",
        "humidity",
        "configuration_not_complete",
    ]
    assert result.get("errors") is None

    # 2. Main
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "main"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "main"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "TheOverClimateMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_DEVICE_POWER: 1,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
            CONF_USE_CENTRAL_MODE: False,
            # Keep default values which are False
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "main"
    assert result.get("errors") == {}

    # 3. Main 2
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15.0,
            CONF_TEMP_MAX: 30.0,
            CONF_STEP_TEMPERATURE: 0.1,
            # Keep default values which are False
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None

    # 4. Type
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "type"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "type"
    assert result.get("errors") == {}

    assert "auto_fan_mode" not in result["data_schema"].schema
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_AC_MODE: False,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_STRONG,
            CONF_AUTO_REGULATION_DTEMP: 10,
            CONF_AUTO_REGULATION_PERIOD_MIN: 2,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "presets",
        "advanced",
        "lock",
        "humidity",
        "configuration_not_complete",
        # "finalize",  # because we need Advanced default parameters
    ]
    assert result.get("errors") is None

    # 5. Presets
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "presets"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "presets"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={CONF_USE_PRESETS_CENTRAL_CONFIG: False}
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None

    # 6. Features
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "features"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "features"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_USE_WINDOW_FEATURE: False,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "presets",
        "advanced",
        "lock",
        "humidity",
        "configuration_not_complete",
        # "finalize", finalize is not present waiting for advanced configuration
    ]

    # 7. Advanced
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "advanced"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "advanced"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_USE_ADVANCED_CENTRAL_CONFIG: False},
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "advanced"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.4,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.3,
            CONF_MANUAL_OVERRIDE_DURATION_MIN: 30,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "presets",
        "advanced",
        "lock",
        "humidity",
        "finalize",  # Now finalize is present
    ]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "finalize"}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result.get("errors") is None
    assert result["data"] == MOCK_TH_OVER_CLIMATE_USER_CONFIG | MOCK_TH_OVER_CLIMATE_MAIN_CONFIG | MOCK_TH_OVER_CLIMATE_CENTRAL_MAIN_CONFIG | MOCK_TH_OVER_CLIMATE_TYPE_CONFIG | {
        CONF_SAFETY_DELAY_MIN: 5,
        CONF_SAFETY_MIN_ON_PERCENT: 0.4,
        CONF_SAFETY_DEFAULT_ON_PERCENT: 0.3,
        CONF_REPAIR_INCORRECT_STATE: False,
        CONF_MANUAL_OVERRIDE_DURATION_MIN: 30,
    } | MOCK_DEFAULT_FEATURE_CONFIG | {
        CONF_USE_MAIN_CENTRAL_CONFIG: False,
        CONF_USE_PRESETS_CENTRAL_CONFIG: False,
        CONF_USE_MOTION_FEATURE: False,
        CONF_USE_POWER_FEATURE: False,
        CONF_USE_PRESENCE_FEATURE: False,
        CONF_USE_WINDOW_FEATURE: False,
        CONF_USE_CENTRAL_BOILER_FEATURE: False,
        CONF_USE_TPI_CENTRAL_CONFIG: False,
        CONF_USE_WINDOW_CENTRAL_CONFIG: False,
        CONF_USE_MOTION_CENTRAL_CONFIG: False,
        CONF_USE_POWER_CENTRAL_CONFIG: False,
        CONF_USE_PRESENCE_CENTRAL_CONFIG: False,
        CONF_USE_ADVANCED_CENTRAL_CONFIG: False,
        CONF_USE_LOCK_CENTRAL_CONFIG: False,
        CONF_USED_BY_CENTRAL_BOILER: False,
        CONF_USE_CENTRAL_MODE: False,
        CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_STRONG,
        CONF_AUTO_REGULATION_DTEMP: 10,
        CONF_SYNC_DEVICE_INTERNAL_TEMP: False,
    }
    assert result["result"]
    assert result["result"].domain == DOMAIN
    assert result["result"].version == 2
    assert result["result"].title == "TheOverClimateMockName"
    assert isinstance(result["result"], ConfigEntry)


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
# TODO Disable this test which only works alone
# @pytest.mark.skip
async def test_user_config_flow_over_switch_bug_552_tpi(
    hass: HomeAssistant, skip_hass_states_get
):  # pylint: disable=unused-argument
    """Test the bug 552 - a VTherm over_switch can be configured without TPI parameters
    if 'use central config is checked with no central config"""

    # 1. Thermostat over_switch
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == SOURCE_USER

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH,
        },
    )

    # 2. Menu
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "presets",
        "advanced",
        "lock",
        "humidity",
        "configuration_not_complete",
    ]
    assert result.get("errors") is None

    # 3. Main attributes
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "main"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "main"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "TheOverSwitchMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_DEVICE_POWER: 1,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
            CONF_USE_CENTRAL_MODE: False,
        },
    )

    # 4. Main attributes 2
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "main"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.5,
            # Keep default values which are False
        },
    )

    # 5. Menu
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "presets",
        "advanced",
        "lock",
        "humidity",
        "configuration_not_complete",  # tpi and presets are not configured and there is no central configuration
    ]

    # 6. Type
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "type"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "type"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_HEATER_KEEP_ALIVE: 0,
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_AC_MODE: False,
            CONF_INVERSE_SWITCH: False,
        },
    )

    # 7. Menu
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "tpi",
        "presets",
        "advanced",
        "lock",
        "humidity",
        "configuration_not_complete",  # advanced, tpi and presets are not configured and there is no central configuration
    ]

    # 8. Advanced
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "advanced"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "advanced"
    assert result.get("errors") == {}

    # 8. Advanced 2
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_USE_ADVANCED_CENTRAL_CONFIG: False},
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "advanced"
    assert result.get("errors") == {}

    # 9. Advanced 3
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.4,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.3,
        },
    )

    # 10. Menu
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "tpi",
        "presets",
        "advanced",
        "lock",
        "humidity",
        "configuration_not_complete",  # tpi is not configured and there is no central configuration
    ]

    # 11. TPI
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "tpi"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "tpi"
    assert result.get("errors") == {}

    # 11. TPI 2
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={CONF_USE_TPI_CENTRAL_CONFIG: False}
    )

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "tpi"
    assert result.get("errors") == {}

    # 12. Menu
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input=MOCK_TH_OVER_SWITCH_TPI_CONFIG
    )

    # 11. Presets
    # We do not configure preset so we should have a default: don't use preset central config
    # result = await hass.config_entries.flow.async_configure(
    #     result["flow_id"], user_input={"next_step_id": "presets"}
    # )
    # assert result["type"] == FlowResultType.FORM
    # assert result["step_id"] == "presets"
    # assert result.get("errors") == {}
    #
    # result = await hass.config_entries.flow.async_configure(
    #     result["flow_id"], user_input={CONF_USE_PRESETS_CENTRAL_CONFIG: False}
    # )

    # 12. Menu
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "tpi",
        "presets",
        "advanced",
        "lock",
        "humidity",
        "finalize",  # all is now configured
    ]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "finalize"}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result.get("errors") is None
    assert result["data"] == (
        MOCK_TH_OVER_SWITCH_USER_CONFIG
        | MOCK_TH_OVER_SWITCH_MAIN_CONFIG
        | MOCK_TH_OVER_SWITCH_TYPE_CONFIG
        | MOCK_TH_OVER_SWITCH_TPI_CONFIG
        | {
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.5,
            CONF_MINIMAL_ACTIVATION_DELAY: 10,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.4,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.3,
            CONF_REPAIR_INCORRECT_STATE: False,
            CONF_MANUAL_OVERRIDE_DURATION_MIN: 0,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
            CONF_USE_TPI_CENTRAL_CONFIG: False,
            CONF_USE_PRESETS_CENTRAL_CONFIG: False,
            CONF_USE_WINDOW_CENTRAL_CONFIG: False,
            CONF_USE_MOTION_CENTRAL_CONFIG: False,
            CONF_USE_POWER_CENTRAL_CONFIG: False,
            CONF_USE_PRESENCE_CENTRAL_CONFIG: False,
            CONF_USE_ADVANCED_CENTRAL_CONFIG: False,
            CONF_USE_LOCK_CENTRAL_CONFIG: False,
            CONF_USE_CENTRAL_MODE: False,
            CONF_USED_BY_CENTRAL_BOILER: False,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_USE_CENTRAL_BOILER_FEATURE: False,
        }
    )
    assert result["result"]
    assert result["result"].domain == DOMAIN
    assert result["result"].version == 2
    assert result["result"].title == "TheOverSwitchMockName"
    assert isinstance(result["result"], ConfigEntry)


async def _start_over_climate_valve_flow(hass: HomeAssistant):
    """Fill the type, main and climate-type steps of an over_climate flow with valve regulation.

    Returns the menu result reached after the type step.
    """
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == SOURCE_USER

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE},
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "presets",
        "advanced",
        "lock",
        "humidity",
        "configuration_not_complete",
    ]
    assert result.get("errors") is None

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "main"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "main"
    assert result.get("errors") == {}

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
    assert result["step_id"] == "main"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.1,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "type"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "type"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_UNDERLYING_LIST: ["climate.mock_climate1", "climate.mock_climate2"],
            CONF_AC_MODE: False,
            CONF_SYNC_DEVICE_INTERNAL_TEMP: True,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_AUTO_REGULATION_DTEMP: 0.5,
            CONF_AUTO_REGULATION_PERIOD_MIN: 2,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "tpi",
        "presets",
        "valve_regulation",
        "sync_device_internal_temp",
        "advanced",
        "lock",
        "humidity",
        "configuration_not_complete",
        # "finalize",  # because we need Advanced default parameters
    ]

    return result


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_user_config_flow_over_climate_valve_offers_the_expected_steps(hass: HomeAssistant, skip_hass_states_get):  # pylint: disable=unused-argument
    """Valve regulation adds its own steps and the features form has no auto start/stop"""
    result = await _start_over_climate_valve_flow(hass)

    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "features"})
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "features"
    assert result.get("errors") == {}

    assert result["data_schema"].schema.get("use_window_feature", None) is not None
    assert result["data_schema"].schema.get("use_motion_feature", None) is not None
    assert result["data_schema"].schema.get("use_power_feature", None) is not None
    assert result["data_schema"].schema.get("use_presence_feature", None) is not None
    assert result["data_schema"].schema.get("use_auto_start_stop_feature", None) is None

    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={})
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"

    hass.config_entries.flow.async_abort(result["flow_id"])


@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_user_config_flow_over_climate_valve_without_central_config(hass: HomeAssistant, skip_hass_states_get):  # pylint: disable=unused-argument
    """The complete valve-regulation flow creates the entry once every pair and calibration is configured"""
    result = await _start_over_climate_valve_flow(hass)

    # TPI
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "tpi"})
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "tpi"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={CONF_USE_TPI_CENTRAL_CONFIG: False})
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "tpi"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input=MOCK_TH_OVER_SWITCH_TPI_CONFIG)
    assert result["type"] == FlowResultType.MENU

    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "presets"})
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "presets"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={CONF_USE_PRESETS_CENTRAL_CONFIG: False})
    assert result["type"] == FlowResultType.MENU

    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "features"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_USE_WINDOW_FEATURE: False,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "tpi",
        "presets",
        "valve_regulation",
        "sync_device_internal_temp",
        "advanced",
        "lock",
        "humidity",
        "configuration_not_complete",
        # "finalize", finalize is not present waiting for advanced configuration
    ]

    # Valve regulation: one opening for two underlyings is refused
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "valve_regulation"})
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "valve_regulation"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_OPENING_DEGREE_LIST: ["number.opening_degree1"],
            CONF_CLOSING_DEGREE_LIST: ["number.closing_degree1"],
            CONF_MIN_OPENING_DEGREES: "10, 20",
            CONF_MAX_CLOSING_DEGREE: "30",
            CONF_MAX_OPENING_DEGREES: "90",
            CONF_OPENING_THRESHOLD_DEGREE: "5",
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "valve_regulation"
    assert result.get("errors") == {"base": "valve_regulation_nb_entities_incorrect"}

    # Two openings but a single closing is refused too
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_OPENING_DEGREE_LIST: [
                "number.opening_degree1",
                "number.opening_degree2",
            ],
            CONF_CLOSING_DEGREE_LIST: ["number.closing_degree1"],
            CONF_MIN_OPENING_DEGREES: "10, 20",
            CONF_MAX_CLOSING_DEGREE: "30",
            CONF_MAX_OPENING_DEGREES: "90",
            CONF_OPENING_THRESHOLD_DEGREE: "5",
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "valve_regulation"
    assert result.get("errors") == {"base": "valve_regulation_nb_entities_incorrect"}

    # Two openings and no closing are accepted
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_OPENING_DEGREE_LIST: [
                "number.opening_degree1",
                "number.opening_degree2",
            ],
            CONF_CLOSING_DEGREE_LIST: [],
            CONF_MIN_OPENING_DEGREES: "10, 20",
            CONF_MAX_CLOSING_DEGREE: "30",
            CONF_MAX_OPENING_DEGREES: "90",
            CONF_OPENING_THRESHOLD_DEGREE: "5",
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "tpi",
        "presets",
        "valve_regulation",
        "sync_device_internal_temp",
        "advanced",
        "lock",
        "humidity",
        "configuration_not_complete",
        # "finalize", finalize is not present waiting for advanced configuration
    ]

    # Advanced
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "advanced"})
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "advanced"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={CONF_USE_ADVANCED_CENTRAL_CONFIG: False})
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "advanced"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.4,
            CONF_SAFETY_DEFAULT_ON_PERCENT: 0.3,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "tpi",
        "presets",
        "valve_regulation",
        "sync_device_internal_temp",
        "advanced",
        "lock",
        "humidity",
        "configuration_not_complete",
        # "finalize",  finalize is not present awaiting for sync_device_internal_temp configuration
    ]

    # Synchronize device internal temperature
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "sync_device_internal_temp"})
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "sync_device_internal_temp"
    assert result.get("errors") == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_SYNC_WITH_CALIBRATION: True,
            CONF_SYNC_ENTITY_LIST: ["number.offset_calibration1"],
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "sync_device_internal_temp"
    assert result.get("errors") == {"base": "sync_device_internal_temp_nb_entities_incorrect"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_SYNC_WITH_CALIBRATION: False,
            CONF_SYNC_ENTITY_LIST: [
                "number.offset_calibration1",
            ],
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "sync_device_internal_temp"
    assert result.get("errors") == {"base": "sync_device_internal_temp_nb_entities_incorrect"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_SYNC_WITH_CALIBRATION: True,
            CONF_SYNC_ENTITY_LIST: [
                "number.offset_calibration1",
                "number.offset_calibration2",
            ],
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None
    assert result["menu_options"] == [
        "main",
        "features",
        "type",
        "tpi",
        "presets",
        "valve_regulation",
        "sync_device_internal_temp",
        "advanced",
        "lock",
        "humidity",
        "finalize",  # This time finalize is present
    ]

    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "finalize"})
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result.get("errors") is None
    assert result["data"] == MOCK_TH_OVER_CLIMATE_USER_CONFIG | MOCK_TH_OVER_CLIMATE_MAIN_CONFIG | MOCK_TH_OVER_CLIMATE_CENTRAL_MAIN_CONFIG | MOCK_TH_OVER_CLIMATE_TYPE_CONFIG | {
        CONF_MINIMAL_ACTIVATION_DELAY: 10,
        CONF_MINIMAL_DEACTIVATION_DELAY: 0,
        CONF_TPI_THRESHOLD_LOW: 0.0,
        CONF_TPI_THRESHOLD_HIGH: 0.0,
        CONF_AUTO_TPI_MODE: False,
        CONF_SAFETY_DELAY_MIN: 5,
        CONF_SAFETY_MIN_ON_PERCENT: 0.4,
        CONF_SAFETY_DEFAULT_ON_PERCENT: 0.3,
        CONF_REPAIR_INCORRECT_STATE: False,
        CONF_MANUAL_OVERRIDE_DURATION_MIN: 0,
    } | MOCK_DEFAULT_FEATURE_CONFIG | {
        CONF_USE_MAIN_CENTRAL_CONFIG: False,
        CONF_USE_PRESETS_CENTRAL_CONFIG: False,
        CONF_USE_MOTION_FEATURE: False,
        CONF_USE_POWER_FEATURE: False,
        CONF_USE_PRESENCE_FEATURE: False,
        CONF_USE_WINDOW_FEATURE: False,
        CONF_USE_CENTRAL_BOILER_FEATURE: False,
        CONF_USE_TPI_CENTRAL_CONFIG: False,
        CONF_USE_WINDOW_CENTRAL_CONFIG: False,
        CONF_USE_MOTION_CENTRAL_CONFIG: False,
        CONF_USE_POWER_CENTRAL_CONFIG: False,
        CONF_USE_PRESENCE_CENTRAL_CONFIG: False,
        CONF_USE_ADVANCED_CENTRAL_CONFIG: False,
        CONF_USE_LOCK_CENTRAL_CONFIG: False,
        CONF_USED_BY_CENTRAL_BOILER: False,
        CONF_USE_CENTRAL_MODE: False,
        CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
        CONF_UNDERLYING_LIST: ["climate.mock_climate1", "climate.mock_climate2"],
        CONF_OPENING_DEGREE_LIST: ["number.opening_degree1", "number.opening_degree2"],
        CONF_CLOSING_DEGREE_LIST: [],
        CONF_SYNC_ENTITY_LIST: [
            "number.offset_calibration1",
            "number.offset_calibration2",
        ],
        CONF_SYNC_WITH_CALIBRATION: True,
        CONF_SYNC_DEVICE_INTERNAL_TEMP: True,
        CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
        CONF_TPI_COEF_INT: 0.3,
        CONF_TPI_COEF_EXT: 0.1,
        CONF_MIN_OPENING_DEGREES: "10, 20",
        CONF_MAX_CLOSING_DEGREE: 30,
        CONF_MAX_OPENING_DEGREES: "90",
        CONF_OPENING_THRESHOLD_DEGREE: 5,
    }
    assert result["result"]
    assert result["result"].domain == DOMAIN
    assert result["result"].version == 2
    assert result["result"].title == "TheOverClimateMockName"
    assert isinstance(result["result"], ConfigEntry)


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_user_config_flow_valve_min_max_opening_degrees_error(hass: HomeAssistant, skip_hass_states_get):  # pylint: disable=unused-argument
    """Test the config flow with valve regulation to ensure max_opening_degrees > min_opening_degrees validation"""

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == SOURCE_USER

    # 1. Type
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"

    # 2. Main
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "main"})
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "main"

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
    assert result["step_id"] == "main"

    # 3. Main 2
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.1,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"

    # 4. Type
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "type"})
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "type"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_UNDERLYING_LIST: ["climate.mock_climate1", "climate.mock_climate2"],
            CONF_AC_MODE: False,
            CONF_SYNC_DEVICE_INTERNAL_TEMP: True,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_VALVE,
            CONF_AUTO_REGULATION_DTEMP: 0.5,
            CONF_AUTO_REGULATION_PERIOD_MIN: 2,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"

    # 5. Features
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "features"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_USE_WINDOW_FEATURE: False,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"

    # 6. TPI
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "tpi"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={CONF_USE_TPI_CENTRAL_CONFIG: False})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input=MOCK_TH_OVER_SWITCH_TPI_CONFIG)
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"

    # 7. Presets
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "presets"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={CONF_USE_PRESETS_CENTRAL_CONFIG: False})
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"

    # 8. Valve_regulation - Test case where max_opening_degrees <= min_opening_degrees for first underlying
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input={"next_step_id": "valve_regulation"})
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "valve_regulation"

    # 8.1 Test with max <= min for the first underlying (50 <= 60)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_OPENING_DEGREE_LIST: [
                "number.opening_degree1",
                "number.opening_degree2",
            ],
            CONF_CLOSING_DEGREE_LIST: [],
            CONF_MIN_OPENING_DEGREES: "60, 20",
            CONF_MAX_OPENING_DEGREES: "50, 85",  # 50 <= 60 -> error
            CONF_MAX_CLOSING_DEGREE: 30,
            CONF_OPENING_THRESHOLD_DEGREE: 5,
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "valve_regulation"
    assert result.get("errors") == {CONF_MAX_OPENING_DEGREES: "min_max_opening_degrees_inconsistent"}

    # 8.2 Test with max == min for the second underlying (70 == 70)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_OPENING_DEGREE_LIST: [
                "number.opening_degree1",
                "number.opening_degree2",
            ],
            CONF_CLOSING_DEGREE_LIST: [],
            CONF_MIN_OPENING_DEGREES: "10, 70",
            CONF_MAX_OPENING_DEGREES: "80, 70",  # 70 == 70 -> error
            CONF_MAX_CLOSING_DEGREE: 30,
            CONF_OPENING_THRESHOLD_DEGREE: 5,
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "valve_regulation"
    assert result.get("errors") == {CONF_MAX_OPENING_DEGREES: "min_max_opening_degrees_inconsistent"}

    # 8.3 Test with valid configuration (max > min for all underlyings)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_OPENING_DEGREE_LIST: [
                "number.opening_degree1",
                "number.opening_degree2",
            ],
            CONF_CLOSING_DEGREE_LIST: [],
            CONF_MIN_OPENING_DEGREES: "10, 20",
            CONF_MAX_OPENING_DEGREES: "80, 85",  # All valid: 80 > 10 and 85 > 20
            CONF_MAX_CLOSING_DEGREE: 30,
            CONF_OPENING_THRESHOLD_DEGREE: 5,
        },
    )
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "menu"
    assert result.get("errors") is None


@pytest.mark.parametrize("expected_lingering_tasks", [True])
@pytest.mark.parametrize("expected_lingering_timers", [True])
async def test_central_config_hidden_when_exists(hass: HomeAssistant, init_vtherm_api):
    """When a central configuration already exists, it should not appear as an option
    in the first step of the ConfigFlow. When it is deleted, it should reappear."""

    # 1. First flow: central config option should be available (no central config yet)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == SOURCE_USER

    schema_keys = [str(k) for k in result["data_schema"].schema.keys()]
    assert CONF_THERMOSTAT_TYPE in schema_keys

    # Retrieve options for thermostat_type
    type_selector = result["data_schema"].schema[CONF_THERMOSTAT_TYPE]
    available_options = [opt for opt in type_selector.config["options"]]
    assert CONF_THERMOSTAT_CENTRAL_CONFIG in available_options

    # Cancel this flow
    hass.config_entries.flow.async_abort(result["flow_id"])

    # 2. Create a central configuration
    central_config_entry = await create_central_config(hass, FULL_CENTRAL_CONFIG)
    assert central_config_entry is not None

    # 3. New flow: central config option should now be hidden
    result2 = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == SOURCE_USER

    type_selector2 = result2["data_schema"].schema[CONF_THERMOSTAT_TYPE]
    available_options2 = [opt for opt in type_selector2.config["options"]]
    assert CONF_THERMOSTAT_CENTRAL_CONFIG not in available_options2

    hass.config_entries.flow.async_abort(result2["flow_id"])

    # 4. Delete the central configuration
    api = VersatileThermostatAPI.get_vtherm_api(hass)
    central_entry = None
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.data.get(CONF_THERMOSTAT_TYPE) == CONF_THERMOSTAT_CENTRAL_CONFIG:
            central_entry = entry
            break
    assert central_entry is not None
    await hass.config_entries.async_remove(central_entry.entry_id)

    # Cache must have been reset
    assert api.find_central_configuration() is None

    # 5. New flow: central config option should be available again
    result3 = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result3["type"] == FlowResultType.FORM
    assert result3["step_id"] == SOURCE_USER

    type_selector3 = result3["data_schema"].schema[CONF_THERMOSTAT_TYPE]
    available_options3 = [opt for opt in type_selector3.config["options"]]
    assert CONF_THERMOSTAT_CENTRAL_CONFIG in available_options3

    hass.config_entries.flow.async_abort(result3["flow_id"])


async def test_config_flow_central_boiler_template_validation(hass: HomeAssistant, init_vtherm_api):
    """A template in the central boiler command value is validated by the config flow"""
    from custom_components.versatile_thermostat.config_flow import VersatileThermostatConfigFlow

    flow = VersatileThermostatConfigFlow()
    flow.hass = hass
    flow._infos[CONF_USE_CENTRAL_BOILER_FEATURE] = True

    valid = "climate.x/climate.set_temperature/temperature:{{ state_attr('climate.x', 'current_temperature') | float(20) / 2 + 1 }}"
    await flow.validate_input(
        {
            CONF_CENTRAL_BOILER_ACTIVATION_SRV: valid,
            CONF_CENTRAL_BOILER_DEACTIVATION_SRV: "switch.boiler/switch.turn_off",
        },
        "central_boiler",
    )

    with pytest.raises(ServiceConfigurationError) as err:
        await flow.validate_input(
            {
                CONF_CENTRAL_BOILER_ACTIVATION_SRV: "climate.x/climate.set_temperature/temperature:{{ 1 + }}",
                CONF_CENTRAL_BOILER_DEACTIVATION_SRV: "switch.boiler/switch.turn_off",
            },
            "central_boiler",
        )
    assert str(err.value) == CONF_CENTRAL_BOILER_ACTIVATION_SRV

    with pytest.raises(ServiceConfigurationError) as err:
        await flow.validate_input(
            {
                CONF_CENTRAL_BOILER_ACTIVATION_SRV: "switch.boiler/switch.turn_on",
                CONF_CENTRAL_BOILER_DEACTIVATION_SRV: "climate.x/climate.set_temperature/temperature:{{ (1 }}",
            },
            "central_boiler",
        )
    assert str(err.value) == CONF_CENTRAL_BOILER_DEACTIVATION_SRV

    with pytest.raises(ServiceConfigurationError) as err:
        await flow.validate_input(
            {
                CONF_CENTRAL_BOILER_ACTIVATION_SRV: "climate.x/climate.set_temperature/temperature:{% if true %}18",
                CONF_CENTRAL_BOILER_DEACTIVATION_SRV: "switch.boiler/switch.turn_off",
            },
            "central_boiler",
        )
    assert str(err.value) == CONF_CENTRAL_BOILER_ACTIVATION_SRV


async def test_config_flow_validate_input_unknown_entity_form_error(hass: HomeAssistant, init_vtherm_api):
    """Unknown entity ids produce a form-level unknown_entity error on the offending field."""
    hass.states.async_set("sensor.mock_temp_sensor", "20.0")

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={"next_step_id": "main"},
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "main"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "UnknownEntityTest",
            CONF_TEMP_SENSOR: "sensor.missing_temp_sensor",
            CONF_CYCLE_MIN: 5.0,
            CONF_DEVICE_POWER: 1.0,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "main"
    assert result["errors"] == {CONF_TEMP_SENSOR: "unknown_entity"}

    # Supplying an existing temperature sensor advances to the specific main step
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "UnknownEntityTest",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5.0,
            CONF_DEVICE_POWER: 1.0,
            CONF_USE_MAIN_CENTRAL_CONFIG: False,
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "main"

    hass.config_entries.flow.async_abort(result["flow_id"])


async def test_config_flow_validate_input_vswitch_and_lock_form_errors(
    hass: HomeAssistant, skip_hass_states_get, init_central_config
):
    """Invalid virtual switch commands and lock codes produce form-level errors."""
    result = await _start_over_switch_flow(hass)
    assert result["type"] == FlowResultType.MENU

    # Re-open the type step with an invalid virtual-switch command
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "type"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_VSWITCH_ON_CMD_LIST: ["invalid command"],
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "type"
    assert result["errors"] == {"base": "vswitch_configuration_incorrect"}

    # Fixing the command allows returning to the menu
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_UNDERLYING_LIST: ["switch.mock_switch"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_VSWITCH_ON_CMD_LIST: ["switch.turn_on"],
        },
    )
    assert result["type"] == FlowResultType.MENU

    # Open the lock step and select local lock settings
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "lock"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={CONF_USE_LOCK_CENTRAL_CONFIG: False}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "lock"

    # Non-4-digit lock code produces lock_code_incorrect on the form
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_LOCK_CODE: "12a",
            CONF_LOCK_USERS: True,
            CONF_LOCK_AUTOMATIONS: True,
            CONF_AUTO_RELOCK_SEC: 30,
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "lock"
    assert result["errors"] == {"base": "lock_code_incorrect"}

    hass.config_entries.flow.async_abort(result["flow_id"])

    # A valid 4-digit lock code in a clean flow is accepted and returns to the menu
    result = await _start_over_switch_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "lock"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={CONF_USE_LOCK_CENTRAL_CONFIG: False}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_LOCK_CODE: "1234",
            CONF_LOCK_USERS: True,
            CONF_LOCK_AUTOMATIONS: True,
            CONF_AUTO_RELOCK_SEC: 30,
        },
    )
    assert result["type"] == FlowResultType.MENU

    hass.config_entries.flow.async_abort(result["flow_id"])


async def test_config_flow_validate_input_conflicting_window_detection_form_error(
    hass: HomeAssistant, skip_hass_states_get, init_vtherm_api
):
    """Conflicting window sensor and auto-window thresholds yield a form-level error."""
    from custom_components.versatile_thermostat.config_flow import VersatileThermostatConfigFlow
    from custom_components.versatile_thermostat.config_schema import STEP_CENTRAL_WINDOW_DATA_SCHEMA

    flow = VersatileThermostatConfigFlow()
    flow.hass = hass
    flow._infos[CONF_WINDOW_SENSOR] = "binary_sensor.window_sensor"

    result = await flow.generic_step(
        "window",
        STEP_CENTRAL_WINDOW_DATA_SCHEMA,
        {
            CONF_WINDOW_DELAY: 30,
            CONF_WINDOW_OFF_DELAY: 30,
            CONF_WINDOW_AUTO_OPEN_THRESHOLD: 3.0,
            CONF_WINDOW_AUTO_CLOSE_THRESHOLD: 0.0,
            CONF_WINDOW_AUTO_MAX_DURATION: 30,
            CONF_WINDOW_ACTION: CONF_WINDOW_TURN_OFF,
        },
        flow.async_step_menu,
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "window"
    assert result["errors"] == {CONF_WINDOW_AUTO_OPEN_THRESHOLD: "window_open_detection_method"}


@pytest.mark.parametrize(
    ("underlyings", "on_cmds", "off_cmds", "expected"),
    [
        # Valid switch / input_boolean configurations without or with commands
        (["switch.a"], [], [], True),
        (["input_boolean.a"], [], [], True),
        (["switch.a", "switch.b"], ["turn_on", "turn_on"], [], True),
        (
            ["switch.a"],
            ["climate.set_hvac_mode/hvac_mode:heat"],
            ["climate.set_hvac_mode/hvac_mode:off"],
            True,
        ),
        # Invalid command format
        (["switch.a"], ["turn on"], ["turn_off"], False),
        (["switch.a"], ["/arg:val"], ["turn_off"], False),
        (["switch.a"], ["turn_on"], ["cmd/"], False),
        (["switch.a"], ["turn_on"], ["cmd/arg:"], False),
        # Command-list count mismatches
        (["switch.a", "switch.b"], ["turn_on"], [], False),
        (["switch.a", "switch.b"], ["turn_on", "turn_on", "turn_on"], [], False),
        (["switch.a", "switch.b"], [], ["turn_off"], False),
        # Non-switch underlying requires explicit matching on and off commands
        (["select.heater"], [], [], False),
        (["select.heater"], ["select.select_option/option:comfort"], [], False),
        (["select.heater"], [], ["select.select_option/option:eco"], False),
        (
            ["select.heater"],
            ["select.select_option/option:comfort"],
            ["select.select_option/option:eco"],
            True,
        ),
        (
            ["switch.a", "climate.b"],
            ["turn_on", "set_hvac_mode/hvac_mode:heat"],
            ["turn_off", "set_hvac_mode/hvac_mode:off"],
            True,
        ),
    ],
)
def test_check_vswitch_configuration(underlyings, on_cmds, off_cmds, expected):
    """Validate virtual switch command formats, counts, and non-switch requirements."""
    from custom_components.versatile_thermostat.config_flow import VersatileThermostatConfigFlow

    flow = VersatileThermostatConfigFlow()
    assert (
        flow.check_vswitch_configuration(
            {
                CONF_UNDERLYING_LIST: underlyings,
                CONF_VSWITCH_ON_CMD_LIST: on_cmds,
                CONF_VSWITCH_OFF_CMD_LIST: off_cmds,
            }
        )
        is expected
    )


async def test_config_flow_non_switch_underlying_form_validation(
    hass: HomeAssistant, skip_hass_states_get, init_central_config
):
    """A non-switch underlying on the type step fails without explicit on/off commands and passes once provided."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_SWITCH},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "main"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "NonSwitchUnderlying",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_CYCLE_MIN: 5.0,
            CONF_DEVICE_POWER: 1.0,
            CONF_USE_MAIN_CENTRAL_CONFIG: True,
        },
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "type"}
    )

    # Missing explicit commands for a select underlying is rejected at the form level
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_UNDERLYING_LIST: ["select.heater"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "type"
    assert result["errors"] == {"base": "vswitch_configuration_incorrect"}

    # Providing matching on and off commands advances back to the menu
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_UNDERLYING_LIST: ["select.heater"],
            CONF_PROP_FUNCTION: PROPORTIONAL_FUNCTION_TPI,
            CONF_VSWITCH_ON_CMD_LIST: ["select_option/option:comfort"],
            CONF_VSWITCH_OFF_CMD_LIST: ["select_option/option:eco"],
        },
    )
    assert result["type"] == FlowResultType.MENU

    hass.config_entries.flow.async_abort(result["flow_id"])


async def test_config_flow_finalize_cleans_disabled_features_and_keeps_enabled(
    hass: HomeAssistant, skip_hass_states_get, init_central_config
):
    """Finalize removes fields of disabled features while retaining enabled feature fields."""
    result = await _start_over_switch_flow(hass)

    # Enable all four optional features and populate their configuration fields
    for step, user_input in (
        (
            "features",
            {
                CONF_USE_WINDOW_FEATURE: True,
                CONF_USE_MOTION_FEATURE: True,
                CONF_USE_POWER_FEATURE: True,
                CONF_USE_PRESENCE_FEATURE: True,
            },
        ),
        ("window", {CONF_USE_WINDOW_CENTRAL_CONFIG: False}),
        (
            "window",
            {
                CONF_WINDOW_DELAY: 30,
                CONF_WINDOW_OFF_DELAY: 30,
                CONF_WINDOW_AUTO_OPEN_THRESHOLD: 3.0,
                CONF_WINDOW_AUTO_CLOSE_THRESHOLD: 0.5,
                CONF_WINDOW_AUTO_MAX_DURATION: 20,
                CONF_WINDOW_ACTION: CONF_WINDOW_TURN_OFF,
            },
        ),
        # Note: spec_window transitions directly to the motion form
        (
            "motion",
            {
                CONF_MOTION_SENSOR: "binary_sensor.motion_sensor",
                CONF_USE_MOTION_CENTRAL_CONFIG: True,
            },
        ),
        (
            "power",
            {
                CONF_USE_POWER_CENTRAL_CONFIG: True,
            },
        ),
        (
            "presence",
            {
                CONF_USE_PRESENCE_CENTRAL_CONFIG: False,
            },
        ),
        (
            "presence",
            {
                CONF_PRESENCE_SENSOR: [
                    "person.presence_sensor",
                    "person.other_person",
                ],
            },
        ),
        # Now disable window, power, and presence while keeping motion enabled
        (
            "features",
            {
                CONF_USE_WINDOW_FEATURE: False,
                CONF_USE_MOTION_FEATURE: True,
                CONF_USE_POWER_FEATURE: False,
                CONF_USE_PRESENCE_FEATURE: False,
            },
        ),
    ):
        if result["type"] == FlowResultType.MENU:
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], user_input={"next_step_id": step}
            )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input=user_input
        )

    assert result["type"] == FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "finalize"}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    data = result["data"]

    # Motion stayed enabled: sensor and central flag are retained
    assert data[CONF_USE_MOTION_FEATURE] is True
    assert data[CONF_USE_MOTION_CENTRAL_CONFIG] is True
    assert data[CONF_MOTION_SENSOR] == "binary_sensor.motion_sensor"

    # Disabled features have their central flags reset and fields removed
    assert data[CONF_USE_WINDOW_FEATURE] is False
    assert data[CONF_USE_WINDOW_CENTRAL_CONFIG] is False
    for key in (
        CONF_WINDOW_SENSOR,
        CONF_WINDOW_AUTO_OPEN_THRESHOLD,
        CONF_WINDOW_AUTO_CLOSE_THRESHOLD,
        CONF_WINDOW_AUTO_MAX_DURATION,
    ):
        assert key not in data

    assert data[CONF_USE_POWER_FEATURE] is False
    assert data[CONF_USE_POWER_CENTRAL_CONFIG] is False
    assert CONF_POWER_SENSOR not in data
    assert CONF_MAX_POWER_SENSOR not in data

    assert data[CONF_USE_PRESENCE_FEATURE] is False
    assert data[CONF_USE_PRESENCE_CENTRAL_CONFIG] is False
    assert CONF_PRESENCE_SENSOR not in data

    await hass.config_entries.async_remove(result["result"].entry_id)

    # Second flow: populate motion_sensor and window_sensor, then disable motion
    # while keeping window and presence enabled.
    result = await _start_over_switch_flow(hass)
    for step, user_input in (
        (
            "features",
            {
                CONF_USE_WINDOW_FEATURE: True,
                CONF_USE_MOTION_FEATURE: True,
                CONF_USE_POWER_FEATURE: False,
                CONF_USE_PRESENCE_FEATURE: True,
            },
        ),
        (
            "window",
            {
                CONF_WINDOW_SENSOR: "binary_sensor.window_sensor",
                CONF_USE_WINDOW_CENTRAL_CONFIG: True,
            },
        ),
        (
            "motion",
            {
                CONF_MOTION_SENSOR: "binary_sensor.motion_sensor",
                CONF_USE_MOTION_CENTRAL_CONFIG: True,
            },
        ),
        ("presence", {CONF_USE_PRESENCE_CENTRAL_CONFIG: False}),
        (
            "presence",
            {
                CONF_PRESENCE_SENSOR: [
                    "person.presence_sensor",
                    "person.other_person",
                ]
            },
        ),
        (
            "features",
            {
                CONF_USE_WINDOW_FEATURE: True,
                CONF_USE_MOTION_FEATURE: False,
                CONF_USE_POWER_FEATURE: False,
                CONF_USE_PRESENCE_FEATURE: True,
            },
        ),
    ):
        if result["type"] == FlowResultType.MENU:
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], user_input={"next_step_id": step}
            )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input=user_input
        )

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "finalize"}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    data2 = result["data"]
    assert data2[CONF_USE_MOTION_FEATURE] is False
    assert data2[CONF_USE_MOTION_CENTRAL_CONFIG] is False
    assert CONF_MOTION_SENSOR not in data2
    assert data2[CONF_USE_WINDOW_FEATURE] is True
    assert data2[CONF_WINDOW_SENSOR] == "binary_sensor.window_sensor"
    assert data2[CONF_USE_PRESENCE_FEATURE] is True
    assert data2[CONF_PRESENCE_SENSOR] == [
        "person.presence_sensor",
        "person.other_person",
    ]


async def test_config_flow_finalize_cleans_disabled_motion_and_central_boiler(
    hass: HomeAssistant, skip_hass_states_get, init_vtherm_api
):
    """Finalize removes motion sensor and boiler services when their features are disabled, and retains them when enabled."""
    from custom_components.versatile_thermostat.config_flow import COMES_FROM

    # 1. Central config with boiler configured, then disabled before finalize
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CENTRAL_CONFIG},
    )
    for step, user_input in (
        (
            "main",
            {
                CONF_EXTERNAL_TEMP_SENSOR: "sensor.ext_temp",
                CONF_TEMP_MIN: 7,
                CONF_TEMP_MAX: 35,
                CONF_STEP_TEMPERATURE: 0.1,
            },
        ),
        (
            "features",
            {
                CONF_USE_WINDOW_FEATURE: True,
                CONF_USE_MOTION_FEATURE: True,
                CONF_USE_POWER_FEATURE: True,
                CONF_USE_PRESENCE_FEATURE: False,
                CONF_USE_CENTRAL_BOILER_FEATURE: True,
            },
        ),
        (
            "power",
            {
                CONF_POWER_SENSOR: "sensor.power",
                CONF_MAX_POWER_SENSOR: "sensor.max_power",
                CONF_POWER_UNIT: POWER_UNIT_WATT,
                CONF_PRESET_POWER: 13,
            },
        ),
        (
            "central_boiler",
            {
                CONF_CENTRAL_BOILER_ACTIVATION_SRV: "switch.boiler/switch.turn_on",
                CONF_CENTRAL_BOILER_DEACTIVATION_SRV: "switch.boiler/switch.turn_off",
            },
        ),
        # Disable power and central boiler before finalizing
        (
            "features",
            {
                CONF_USE_WINDOW_FEATURE: False,
                CONF_USE_MOTION_FEATURE: False,
                CONF_USE_POWER_FEATURE: False,
                CONF_USE_PRESENCE_FEATURE: False,
                CONF_USE_CENTRAL_BOILER_FEATURE: False,
            },
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input={"next_step_id": step}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input=user_input
        )

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "finalize"}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    data = result["data"]
    assert data[CONF_USE_POWER_FEATURE] is False
    assert CONF_POWER_SENSOR not in data
    assert CONF_MAX_POWER_SENSOR not in data
    assert data[CONF_USE_CENTRAL_BOILER_FEATURE] is False
    assert CONF_CENTRAL_BOILER_ACTIVATION_SRV not in data
    assert CONF_CENTRAL_BOILER_DEACTIVATION_SRV not in data
    assert COMES_FROM not in data

    await hass.config_entries.async_remove(result["result"].entry_id)

    # 2. Central config with boiler kept enabled retains the configured boiler services
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CENTRAL_CONFIG},
    )
    for step, user_input in (
        (
            "main",
            {
                CONF_EXTERNAL_TEMP_SENSOR: "sensor.ext_temp",
                CONF_TEMP_MIN: 7,
                CONF_TEMP_MAX: 35,
                CONF_STEP_TEMPERATURE: 0.1,
            },
        ),
        (
            "features",
            {
                CONF_USE_WINDOW_FEATURE: False,
                CONF_USE_MOTION_FEATURE: False,
                CONF_USE_POWER_FEATURE: False,
                CONF_USE_PRESENCE_FEATURE: False,
                CONF_USE_CENTRAL_BOILER_FEATURE: True,
            },
        ),
        (
            "central_boiler",
            {
                CONF_CENTRAL_BOILER_ACTIVATION_SRV: "switch.boiler/switch.turn_on",
                CONF_CENTRAL_BOILER_DEACTIVATION_SRV: "switch.boiler/switch.turn_off",
            },
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input={"next_step_id": step}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input=user_input
        )

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "finalize"}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_USE_CENTRAL_BOILER_FEATURE] is True
    assert result["data"][CONF_CENTRAL_BOILER_ACTIVATION_SRV] == "switch.boiler/switch.turn_on"
    assert result["data"][CONF_CENTRAL_BOILER_DEACTIVATION_SRV] == "switch.boiler/switch.turn_off"