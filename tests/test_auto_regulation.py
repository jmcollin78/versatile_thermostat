# pylint: disable=wildcard-import, unused-wildcard-import, protected-access, unused-argument, line-too-long

""" Test the normal start of a Thermostat """
from unittest.mock import patch, call, ANY, PropertyMock
from datetime import datetime, timedelta

from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.components.climate import HVACAction
from homeassistant.config_entries import ConfigEntryState

from homeassistant.helpers.entity_component import EntityComponent
from homeassistant.components.climate import ClimateEntity, DOMAIN as CLIMATE_DOMAIN

from pytest_homeassistant.common import MockConfigEntry

# from custom_components.versatile_thermostat.base_thermostat import BaseThermostat
from custom_components.versatile_thermostat.thermostat_climate import (
    ThermostatOverClimate,
)
from custom_components.versatile_thermostat.underlyings import UnderlyingClimate

from .commons import *  # pylint: disable=wildcard-import, unused-wildcard-import


async def test_over_climate_regulation(hass: HomeAssistant, skip_hass_states_is_state, skip_send_event, fake_underlying_climate):
    """Test the regulation of an over climate thermostat"""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        # This is include a medium regulation
        data=PARTIAL_CLIMATE_CONFIG,
    )

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # Creates the regulated VTherm over climate
    # change temperature so that the heating will start
    event_timestamp = now - timedelta(minutes=10)

    with patch(
        "custom_components.versatile_thermostat.const.NowClass.get_now",
        return_value=event_timestamp,
    ):
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")

        assert entity
        assert isinstance(entity, ThermostatOverClimate)

        assert entity.name == "TheOverClimateMockName"
        assert entity.is_over_climate is True
        assert entity.is_regulated is True
        assert entity.auto_regulation_use_device_temp is False
        assert entity.vtherm_hvac_mode is VThermHvacMode_OFF
        assert entity.hvac_action is HVACAction.OFF
        assert entity.target_temperature == entity.min_temp
        assert entity.preset_modes == [
            VThermPreset.NONE,
            VThermPreset.FROST,
            VThermPreset.ECO,
            VThermPreset.COMFORT,
            VThermPreset.BOOST,
        ]
        assert entity.preset_mode is VThermPreset.NONE

        await wait_for_local_condition(lambda: entity.is_ready is True)

        # Activate the heating by changing VThermHvacMode and temperature
        # Select a hvacmode, presence and preset
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        assert entity.vtherm_hvac_mode is VThermHvacMode_HEAT
        await wait_for_local_condition(
            lambda: entity.hvac_action is HVACAction.IDLE, hass=hass
        )
        assert entity.hvac_action == HVACAction.IDLE

        assert entity.regulated_target_temp == entity.min_temp

        await send_temperature_change_event(entity, 15, event_timestamp)
        await send_ext_temperature_change_event(entity, 10, event_timestamp)

        # set manual target temp (at now - 7) -> the regulation should occurs
        event_timestamp = now - timedelta(minutes=7)
        with patch(
            "custom_components.versatile_thermostat.const.NowClass.get_now",
            return_value=event_timestamp,
        ):
            await entity.async_set_temperature(temperature=18)

            fake_underlying_climate.set_hvac_action(
                HVACAction.HEATING
            )  # simulate under heating
            await hass.async_block_till_done()

            entity.calculate_hvac_action()
            assert entity.hvac_action == HVACAction.HEATING
            assert entity.preset_mode == VThermPreset.NONE  # Manual mode

            # the regulated temperature should be greater
            assert entity.regulated_target_temp > entity.target_temperature
            # In medium we could go up to +3 degre
            # normally the calcul gives 18 + 2.2 but we round the result to the nearest 0.5 which is 2.0
            assert entity.regulated_target_temp == 18 + 1.5
            assert entity.hvac_action == HVACAction.HEATING

        # change temperature so that the regulated temperature should slow down
        event_timestamp = now - timedelta(minutes=5)
        with patch(
            "custom_components.versatile_thermostat.const.NowClass.get_now",
            return_value=event_timestamp,
        ):
            await send_temperature_change_event(entity, 23, event_timestamp)
            await send_ext_temperature_change_event(entity, 19, event_timestamp)
            await hass.async_block_till_done()

            # the regulated temperature should be under
            assert entity.regulated_target_temp < entity.target_temperature
            assert entity.regulated_target_temp == 18 - 2.0

    entity.remove_thermostat()


async def test_over_climate_regulation_ac_mode(hass: HomeAssistant, skip_send_event, fake_temp_sensor, fake_ext_temp_sensor, fake_underlying_climate):
    """Test the regulation of an over climate thermostat"""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        # This is include a medium regulation
        data=PARTIAL_CLIMATE_AC_CONFIG,
    )

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    # change temperature so that the heating will start
    now = now + timedelta(minutes=10)

    entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")

    assert entity
    assert isinstance(entity, ThermostatOverClimate)

    assert entity.name == "TheOverClimateMockName"
    assert entity.is_over_climate is True
    assert entity.is_regulated is True

    await wait_for_local_condition(lambda: entity.is_ready is True)

    assert entity.hvac_action is HVACAction.OFF
    assert entity.vtherm_hvac_mode is VThermHvacMode_OFF
    assert entity.target_temperature == entity.max_temp
    assert entity.preset_modes == [
        VThermPreset.NONE,
        VThermPreset.FROST,
        VThermPreset.ECO,
        VThermPreset.COMFORT,
        VThermPreset.BOOST,
    ]
    assert entity.preset_mode is VThermPreset.NONE
    assert entity.vtherm_hvac_modes == [
        VThermHvacMode_OFF,
        VThermHvacMode_COOL,
        VThermHvacMode_HEAT,
    ]

    # Activate the heating by changing VThermHvacMode and temperature
    # Select a hvacmode, presence and preset
    await entity.async_set_hvac_mode(VThermHvacMode_COOL)
    assert entity.vtherm_hvac_mode is VThermHvacMode_COOL
    await wait_for_local_condition(
        lambda: entity.hvac_action is HVACAction.IDLE, hass=hass
    )
    assert entity.hvac_action == HVACAction.IDLE

    # change temperature so that the heating will start
    entity._set_now(now)
    fake_temp_sensor.set_native_value(30)
    fake_ext_temp_sensor.set_native_value(35)
    fake_underlying_climate.set_current_temperature(30)
    await hass.async_block_till_done()

    # set manual target temp
    now = now + timedelta(minutes=7)
    entity._set_now(now)

    await entity.async_set_temperature(temperature=25)

    await wait_for_local_condition(lambda: entity.hvac_action == HVACAction.COOLING)
    assert entity.preset_mode == VThermPreset.NONE  # Manual mode

    # the regulated temperature should be lower
    assert entity.regulated_target_temp < entity.target_temperature
    assert entity.regulated_target_temp == 25 - 2.5  # In medium we could go up to -3 degre
    assert entity.hvac_action == HVACAction.COOLING

    # change temperature so that the regulated temperature should slow down
    now = now + timedelta(minutes=3)
    entity._set_now(now)
    fake_temp_sensor.set_native_value(26)
    fake_ext_temp_sensor.set_native_value(35)
    fake_underlying_climate.set_current_temperature(26)
    await hass.async_block_till_done()
    await asyncio.sleep(0.1)

    # the regulated temperature should be under
    assert entity.regulated_target_temp < entity.target_temperature
    assert entity.regulated_target_temp == 25 - 1  # +2.3 without round_to_nearest

    # change temperature so that the regulated temperature should slow down
    now = now + timedelta(minutes=3)
    entity._set_now(now)
    fake_temp_sensor.set_native_value(18)
    fake_ext_temp_sensor.set_native_value(25)
    fake_underlying_climate.set_current_temperature(18)
    await hass.async_block_till_done()
    await asyncio.sleep(0.1)

    # the regulated temperature should be greater
    assert entity.regulated_target_temp > entity.target_temperature
    assert entity.regulated_target_temp == 25 + 3

    entity.remove_thermostat()


async def test_over_climate_ac_preset_temperatures_publish_cool_target(
    hass: HomeAssistant,
    skip_send_event,
    fake_temp_sensor,
    fake_ext_temp_sensor,
    fake_underlying_climate,
):
    """Test that preset temperatures publish the COOL target used by the UI card."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_AC_CONFIG,
    )

    entity = await create_thermostat(
        hass,
        entry,
        "climate.theoverclimatemockname",
        temps={**default_temperatures_ac, "eco": 19.0, "eco_ac": 25.0},
    )

    await wait_for_local_condition(lambda: entity.is_ready is True)
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    await entity.async_set_preset_mode(VThermPreset.ECO)
    assert entity.target_temperature == 19.0

    await entity.async_set_hvac_mode(VThermHvacMode_COOL)
    assert entity.vtherm_hvac_mode is VThermHvacMode_COOL
    assert entity.target_temperature == 25.0
    assert entity.find_preset_temp(VThermPreset.ECO) == 25.0

    preset_temperatures = entity.extra_state_attributes["preset_temperatures"]
    card_eco_temperature = preset_temperatures.get("eco_cool_temp", preset_temperatures["eco_temp"])
    assert card_eco_temperature == 25.0, "The UI card resolves the ECO COOL temperature to " f"{card_eco_temperature} because eco_cool_temp is not published"

    entity.remove_thermostat()


async def test_over_climate_regulation_limitations(
    hass: HomeAssistant, skip_hass_states_is_state, skip_send_event
):
    """Test the limitations of the regulation of an over climate thermostat:
    1. test the period_min parameter: do not send regulation event too frequently
    2. test the dtemp parameter: do not send regulation event if offset temp is lower than dtemp
    """

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        # This is include a medium regulation, dtemp=0.5, period_min=2
        data=PARTIAL_CLIMATE_CONFIG,
    )

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    fake_underlying_climate = await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {})

    # Creates the regulated VTherm over climate at t-20
    # change temperature so that the heating will start
    event_timestamp = now - timedelta(minutes=20)

    sent_temperatures: list[float] = []
    original_set_temperature = UnderlyingClimate.set_temperature

    async def spy_set_temperature(self, temperature, *args, **kwargs):
        sent_temperatures.append(temperature)
        return await original_set_temperature(self, temperature, *args, **kwargs)

    with patch.object(UnderlyingClimate, "set_temperature", spy_set_temperature), patch(
        "custom_components.versatile_thermostat.const.NowClass.get_now",
        return_value=event_timestamp,
    ):
        entry.add_to_hass(hass)
        await hass.config_entries.async_setup(entry.entry_id)
        assert entry.state is ConfigEntryState.LOADED

        def find_my_entity(entity_id) -> ClimateEntity:
            """Find my new entity"""
            component: EntityComponent[ClimateEntity] = hass.data[CLIMATE_DOMAIN]
            for entity in list(component.entities):
                if entity.entity_id == entity_id:
                    return entity

        entity: ThermostatOverClimate = find_my_entity("climate.theoverclimatemockname")

        assert entity
        assert isinstance(entity, ThermostatOverClimate)

        assert entity.name == "TheOverClimateMockName"
        assert entity.is_over_climate is True
        assert entity.is_regulated is True

        entity._set_now(event_timestamp)
        # Will initialize the _last_regulation_change
        # Activate the heating by changing VThermHvacMode and temperature
        # Select a hvacmode, presence and preset
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        assert entity.vtherm_hvac_mode is VThermHvacMode_HEAT
        await entity.async_set_temperature(temperature=17)

        # it is cold today
        await send_temperature_change_event(entity, 15, event_timestamp)
        await send_ext_temperature_change_event(entity, 10, event_timestamp)

        # 1. set manual target temp (at now - 19) -> the regulation should be ignored because too early
        event_timestamp = now - timedelta(minutes=19)
        entity._set_now(event_timestamp)
        await entity.async_set_temperature(temperature=18)
        await hass.async_block_till_done()
        # A timer is not started (change target temperature forces the change)
        assert entity.is_recalculate_scheduled is False

        fake_underlying_climate.set_hvac_action(
            HVACAction.HEATING
        )  # simulate under heating
        await hass.async_block_till_done()
        entity.calculate_hvac_action()
        assert entity.hvac_action == HVACAction.HEATING

        # the regulated temperature will not change because when we set temp manually it is forced
        assert entity.regulated_target_temp == 19.5

        # 2. set manual target temp (at now - 18) -> the regulation should be taken into account
        event_timestamp = now - timedelta(minutes=18)
        entity._set_now(event_timestamp)

        # Set_target_temperature force the update
        await entity.async_set_temperature(temperature=17)
        assert entity.regulated_target_temp > entity.target_temperature
        assert entity.regulated_target_temp == 17 + 1.0  # In strong we could go up to +3 degre. 0.7 without round_to_nearest
        # A timer is stopped
        assert entity.is_recalculate_scheduled is False
        old_regulated_temp = entity.regulated_target_temp

        # 3. change temperature so that dtemp < 0.5 and time is > period_min (+ 3min)
        event_timestamp = now - timedelta(minutes=15)
        entity._set_now(event_timestamp)
        await send_temperature_change_event(entity, 16, event_timestamp)
        await send_ext_temperature_change_event(entity, 10, event_timestamp)

        # the regulated temperature should be under
        assert entity.regulated_target_temp <= old_regulated_temp
        # ... and above the dtemp threshold, so the underlying is commanded
        assert sent_temperatures[-1] == 17.5

        # 4. change temperature so that dtemp > 0.5 and time is > period_min (+ 3min)
        event_timestamp = now - timedelta(minutes=12)
        entity._set_now(event_timestamp)
        await send_temperature_change_event(entity, 15, event_timestamp)
        await send_ext_temperature_change_event(entity, 12, event_timestamp)

        # the regulated should have been done
        assert entity.regulated_target_temp != old_regulated_temp
        assert entity.regulated_target_temp >= entity.target_temperature
        assert entity.regulated_target_temp == 17 + 1.5
        assert sent_temperatures[-1] == 18.5

        underlying = entity.underlying_entity(0)
        assert underlying.last_sent_temperature == 18.5

        # 5. a regulation which lands on the temperature already sent is not sent again
        sent_count = len(sent_temperatures)
        event_timestamp = now - timedelta(minutes=9)
        entity._set_now(event_timestamp)
        await send_temperature_change_event(entity, 15.4, event_timestamp)
        await send_ext_temperature_change_event(entity, 12, event_timestamp)
        await hass.async_block_till_done()

        assert entity.regulated_target_temp == 18.5
        assert len(sent_temperatures) == sent_count
        assert underlying.last_sent_temperature == 18.5

        # 6. a regulation below the dtemp threshold does not justify a new command:
        # the device keeps the last temperature it received.
        underlying.mark_temperature_as_sent(18.7)
        sent_count = len(sent_temperatures)
        event_timestamp = now - timedelta(minutes=7)
        entity._set_now(event_timestamp)
        await send_temperature_change_event(entity, 15.4, event_timestamp)
        await send_ext_temperature_change_event(entity, 12, event_timestamp)
        await hass.async_block_till_done()

        assert len(sent_temperatures) == sent_count
        assert underlying.last_sent_temperature == 18.7

    entity.remove_thermostat()


# Disable this test which is not working when run in // of others.
# I couldn't find out why
# @pytest.mark.skip
async def test_over_climate_regulation_use_device_temp(hass: HomeAssistant, skip_send_event):
    """Test the regulation of an over climate thermostat"""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        # This is include a medium regulation
        data=PARTIAL_CLIMATE_CONFIG_USE_DEVICE_TEMP | {CONF_AUTO_REGULATION_DTEMP: 0.5},
    )

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    fake_underlying_climate = await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {})

    assert fake_underlying_climate.native_current_temperature == 15

    # Creates the regulated VTherm over climate
    # change temperature so that the heating will start
    event_timestamp = now - timedelta(minutes=10)

    entity: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    assert entity
    assert isinstance(entity, ThermostatOverClimate)

    assert entity.name == "TheOverClimateMockName"
    assert entity.is_over_climate is True
    assert entity.is_regulated is True
    assert entity.auto_regulation_use_device_temp is True
    entity._set_now(event_timestamp)

    # 1.  Activate the heating by changing VThermHvacMode and temperature
    # Select a hvacmode, presence and preset
    await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
    assert entity.vtherm_hvac_mode is VThermHvacMode_HEAT
    assert entity.regulated_target_temp == entity.min_temp

    await send_temperature_change_event(entity, 18, event_timestamp)
    await send_ext_temperature_change_event(entity, 10, event_timestamp)

    # 2. set manual target temp (at now - 7) -> no regulation should occurs
    # room temp is 18
    # target is 16
    # internal heater temp is 15
    fake_underlying_climate.set_current_temperature(15)
    event_timestamp = now - timedelta(minutes=7)
    entity._set_now(event_timestamp)

    await entity.async_set_temperature(temperature=16)

    await wait_for_local_condition(lambda: fake_underlying_climate.native_target_temperature == 12)  # 15 (regulated) - 3 (device offset 18-15)
    assert fake_underlying_climate.hvac_action == HVACAction.IDLE  # current is 15 and target is 12

    # entity.calculate_hvac_action()
    assert entity.hvac_action == HVACAction.IDLE
    assert entity.preset_mode == VThermPreset.NONE  # Manual mode

    # the regulated temperature should be higher
    assert entity.regulated_target_temp < entity.target_temperature
    # The calcul is the following: 16 + (16 - 18) x 0.4 (strong) + 0 x ki - 1 (device offset)
    assert entity.regulated_target_temp == 15  # round(16 + (16 - 18) * 0.4 + 0 * 0.08)

    # 3. change temperature so that the regulated temperature should slow down
    # HVACMODE.HEAT
    # room temp is 15
    # target is 18
    # internal heater temp is 20
    fake_underlying_climate.set_current_temperature(20.1)
    await entity.async_set_temperature(temperature=18)
    await send_ext_temperature_change_event(entity, 9, event_timestamp)

    event_timestamp = now - timedelta(minutes=5)
    entity._set_now(event_timestamp)
    with patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
        await send_temperature_change_event(entity, 15, event_timestamp)

        # the regulated temperature should be under (device offset is -2)
        assert entity.regulated_target_temp > entity.target_temperature
        assert entity.regulated_target_temp == 19.5  # round(18 + 1.4, 0.5)

        mock_service_call.assert_has_calls(
            [
                call.service_call(
                    "climate",
                    "set_temperature",
                    {
                        "entity_id": "climate.mock_climate",
                        "temperature": 24.5,  # round(19.5 + 5, 0.5)
                    },
                    ANY,
                    ANY,
                    ANY,
                    ANY,
                ),
            ]
        )

    # 4. In cool mode
    # room temp is 25
    # target is 23
    # internal heater temp is 27
    await entity.async_set_hvac_mode(VThermHvacMode_COOL)
    await entity.async_set_temperature(temperature=23)
    fake_underlying_climate.set_current_temperature(26.9)
    await send_ext_temperature_change_event(entity, 30, event_timestamp)

    event_timestamp = now - timedelta(minutes=3)
    entity._set_now(event_timestamp)
    with patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call:
        await send_temperature_change_event(entity, 25, event_timestamp)

        # the regulated temperature should be upper (device offset is +1.9)
        assert entity.regulated_target_temp < entity.target_temperature
        assert entity.regulated_target_temp == 22

        mock_service_call.assert_has_calls(
            [
                call.service_call(
                    "climate",
                    "set_temperature",
                    {
                        "entity_id": "climate.mock_climate",
                        "temperature": 24,  # round(22 + 1.9° of offset)
                    },
                    ANY,
                    ANY,
                    ANY,
                    ANY,
                ),
            ]
        )

    entity.remove_thermostat()


async def test_over_climate_regulation_dtemp_null(
    hass: HomeAssistant, skip_hass_states_is_state, skip_send_event
):
    """Test the regulation of an over climate thermostat with no Dtemp limitation"""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        # This is include a medium regulation
        data=PARTIAL_CLIMATE_AC_CONFIG | {CONF_AUTO_REGULATION_DTEMP: 0, CONF_STEP_TEMPERATURE: 0.1},
    )

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)
    fake_underlying_climate = await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {})

    # Creates the regulated VTherm over climate
    # change temperature so that the heating will start
    event_timestamp = now - timedelta(minutes=20)

    with patch(
        "custom_components.versatile_thermostat.const.NowClass.get_now",
        return_value=event_timestamp,
    ):
        entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")

        assert entity
        assert isinstance(entity, ThermostatOverClimate)

        assert entity.name == "TheOverClimateMockName"
        assert entity.is_over_climate is True
        assert entity.is_regulated is True

        # Activate the heating by changing VThermHvacMode and temperature
        # Select a hvacmode, presence and preset
        await entity.async_set_hvac_mode(VThermHvacMode_HEAT)
        assert entity.vtherm_hvac_mode is VThermHvacMode_HEAT
        await wait_for_local_condition(
            lambda: entity.hvac_action is HVACAction.HEATING, hass=hass
        )
        assert entity.hvac_action == HVACAction.HEATING

        # change temperature so that the heating will start
        await send_temperature_change_event(entity, 15, event_timestamp)
        await send_ext_temperature_change_event(entity, 10, event_timestamp)

        # set manual target temp
        event_timestamp = now - timedelta(minutes=17)
        with patch(
            "custom_components.versatile_thermostat.const.NowClass.get_now",
            return_value=event_timestamp,
        ):
            await entity.async_set_temperature(temperature=20)

            fake_underlying_climate.set_hvac_action(
                HVACAction.HEATING
            )  # simulate under cooling
            await hass.async_block_till_done()
            entity.calculate_hvac_action()
            assert entity.hvac_action == HVACAction.HEATING
            assert entity.preset_mode == VThermPreset.NONE  # Manual mode

            # the regulated temperature should be lower
            assert entity.regulated_target_temp > entity.target_temperature
            assert entity.regulated_target_temp == 20 + 2.4  # In Strong we could go up to +5 degre
            assert entity.hvac_action == HVACAction.HEATING

        # change temperature so that the regulated temperature should slow down
        event_timestamp = now - timedelta(minutes=15)
        with patch(
            "custom_components.versatile_thermostat.const.NowClass.get_now",
            return_value=event_timestamp,
        ):
            await send_temperature_change_event(entity, 19, event_timestamp)
            await send_ext_temperature_change_event(entity, 10, event_timestamp)

            # the regulated temperature should be greater
            assert entity.regulated_target_temp > entity.target_temperature
            assert entity.regulated_target_temp == 20 + 1.0

            # change temperature so that the regulated temperature should slow down
        event_timestamp = now - timedelta(minutes=13)
        with patch(
            "custom_components.versatile_thermostat.const.NowClass.get_now",
            return_value=event_timestamp,
        ):
            await send_temperature_change_event(entity, 20, event_timestamp)
            await send_ext_temperature_change_event(entity, 10, event_timestamp)

            # the regulated temperature should be greater
            assert entity.regulated_target_temp > entity.target_temperature
            assert entity.regulated_target_temp == 20 + 0.6

        old_regulated_temp = entity.regulated_target_temp
        # Test if a small temperature change is taken into account : change temperature so that dtemp < 0.5 and time is > period_min (+ 3min)
        event_timestamp = now - timedelta(minutes=10)
        with patch(
            "custom_components.versatile_thermostat.const.NowClass.get_now",
            return_value=event_timestamp,
        ):
            await send_temperature_change_event(entity, 19.6, event_timestamp)
            await send_ext_temperature_change_event(entity, 10, event_timestamp)

            # the regulated temperature should be greater. This does not work if dtemp is not null
            assert entity.regulated_target_temp > old_regulated_temp

    entity.remove_thermostat()


async def test_over_climate_regulation_calculation_scheduled(hass: HomeAssistant, skip_send_event):
    """Test the scheduled calculation of regulation for an over climate thermostat
    We should delay the calculation, if room temp changes too frequently
    """

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        # This is include a medium regulation, dtemp=0.5, period_min=2
        data=PARTIAL_CLIMATE_CONFIG,
    )

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    fake_underlying_climate = await create_and_register_mock_climate(hass, "mock_climate", "MockClimateName", {})

    # Creates the regulated VTherm over climate
    # change temperature so that the heating will start

    vtherm: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    assert vtherm
    assert isinstance(vtherm, ThermostatOverClimate)

    assert vtherm.name == "TheOverClimateMockName"
    assert vtherm.is_over_climate is True
    assert vtherm.is_regulated is True
    assert vtherm.is_recalculate_scheduled is False

    # Will initialize the _last_regulation_change
    # Activate the heating by changing VThermHvacMode and temperature
    # Select a hvacmode, presence and preset
    vtherm._set_now(now)
    await vtherm.async_set_hvac_mode(VThermHvacMode_HEAT)
    assert vtherm.vtherm_hvac_mode is VThermHvacMode_HEAT
    await vtherm.async_set_temperature(temperature=17)
    await hass.async_block_till_done()
    assert vtherm.is_recalculate_scheduled is False

    # Change the temperature too fast
    now += timedelta(seconds=30)
    vtherm._set_now(now)
    await send_temperature_change_event(vtherm, 15, now)
    await hass.async_block_till_done()
    assert vtherm.is_recalculate_scheduled is True

    # 1. set manual target temp -> the regulation should be send because it is forced
    now += timedelta(seconds=60)
    vtherm._set_now(now)
    await vtherm.async_set_temperature(temperature=18)
    await hass.async_block_till_done()
    # A timer is not started (change target temperature forces the change)
    assert vtherm.is_recalculate_scheduled is False

    # 2. set the outdoor temperature
    now += timedelta(seconds=60)
    vtherm._set_now(now)
    await send_ext_temperature_change_event(vtherm, 0, now)
    await hass.async_block_till_done()
    assert vtherm.is_recalculate_scheduled is True

    # 3 force hvac_mode
    now += timedelta(minutes=2)
    vtherm._set_now(now)
    await vtherm.async_set_hvac_mode(VThermHvacMode_COOL)
    await hass.async_block_till_done()
    assert vtherm.is_recalculate_scheduled is False

    # 2. set the outdoor temperature
    now += timedelta(seconds=60)
    vtherm._set_now(now)
    await send_ext_temperature_change_event(vtherm, 10, now)
    await hass.async_block_till_done()
    assert vtherm.is_recalculate_scheduled is True

    vtherm.remove_thermostat()


async def test_over_climate_set_regulation_mode_none_replaces_algo(
    hass: HomeAssistant, skip_hass_states_is_state, skip_send_event, fake_underlying_climate
):
    """Test that switching the auto regulation mode to None at runtime replaces the
    active regulation algo with the do-nothing one. Before the fix the previous algo
    stayed in place and kept sending regulated setpoints to the underlyings, while
    is_regulated was already reporting False"""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        # This is include a medium regulation
        data=PARTIAL_CLIMATE_CONFIG,
    )

    entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    assert entity
    assert isinstance(entity, ThermostatOverClimate)
    assert entity.is_regulated is True

    # The medium algo regulates: with a room temp below the target it adds an offset
    entity._regulation_algo.set_target_temp(20)
    assert entity._regulation_algo.calculate_regulated_temperature(17, 10, 1.0) != 20

    await entity.service_set_auto_regulation_mode("None")
    assert entity.is_regulated is False

    # The do-nothing algo must now be in place: it always returns the target
    entity._regulation_algo.set_target_temp(20)
    assert entity._regulation_algo.calculate_regulated_temperature(17, 10, 1.0) == 20

    entity.remove_thermostat()


@pytest.mark.parametrize("hvac_mode", [VThermHvacMode_HEAT, VThermHvacMode_COOL, VThermHvacMode_AUTO])
@pytest.mark.parametrize("use_device_temp", [False, True])
async def test_over_climate_device_steps(hass: HomeAssistant, skip_hass_states_is_state, skip_send_event, hvac_mode, use_device_temp):
    """Normalize each device's setpoint before filtering repeated commands (#2260)."""
    for unique_id, step in [("mock_climate", 0.5), ("other_climate", 1.0)]:
        await create_and_register_mock_climate(
            hass,
            unique_id,
            unique_id,
            hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_HEAT, VThermHvacMode_COOL, VThermHvacMode_AUTO],
            step=step,
        )

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_CONFIG | {
            CONF_UNDERLYING_LIST: ["climate.mock_climate", "climate.other_climate"],
            CONF_AC_MODE: True,
            CONF_AUTO_REGULATION_DTEMP: 0.1,
            CONF_AUTO_REGULATION_PERIOD_MIN: 0,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: use_device_temp,
        },
    )
    entity: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    await wait_for_local_condition(lambda: entity.is_ready is True)

    def published_setpoints() -> dict[str, float | None]:
        attributes = hass.states.get(entity.entity_id).attributes["vtherm_over_climate"]
        devices = attributes["underlying_temperature_tracking"]["underlyings"]
        return {key: value["last_sent_temperature"] for key, value in devices.items()}

    assert published_setpoints() == {"climate.mock_climate": None, "climate.other_climate": None}

    with (
        patch.object(ThermostatOverClimate, "current_temperature", new_callable=PropertyMock, return_value=20.0),
        patch.object(UnderlyingClimate, "underlying_current_temperature", new_callable=PropertyMock, return_value=20.6),
        patch.object(entity._regulation_algo, "calculate_regulated_temperature", return_value=20.8),
        patch.object(UnderlyingClimate, "hass_services_async_call") as mock_service_call,
    ):
        await entity.async_set_hvac_mode(hvac_mode)
        await entity.async_set_temperature(temperature=20.8)
        await hass.async_block_till_done()

        expected_first = 21.5 if use_device_temp and hvac_mode != VThermHvacMode_AUTO else 21.0
        assert published_setpoints() == {"climate.mock_climate": expected_first, "climate.other_climate": 21.0}

        first, second = entity._underlyings
        first._last_sent_temperature = None
        second._last_sent_temperature = None
        mock_service_call.reset_mock()

        with (
            patch.object(first, "set_temperature", wraps=first.set_temperature) as first_send,
            patch.object(second, "set_temperature", wraps=second.set_temperature) as second_send,
        ):
            await entity._send_regulated_temperature(force=True)
            first_send.assert_awaited_once_with(expected_first, entity.max_temp, entity.min_temp, command_cause=None)
            second_send.assert_awaited_once_with(21.0, entity.max_temp, entity.min_temp, command_cause=None)
            assert first.last_sent_temperature == expected_first
            assert second.last_sent_temperature == 21.0
            assert mock_service_call.await_count == 2

            await entity._send_regulated_temperature()
            assert first_send.await_count == 1
            assert second_send.await_count == 1
            assert mock_service_call.await_count == 2

    entity.remove_thermostat()


async def test_over_climate_no_regulation_outside_heat_cool(
    hass: HomeAssistant, skip_hass_states_is_state, skip_send_event, fake_temp_sensor, fake_ext_temp_sensor
):
    """Test that auto-regulation is disabled when the over_climate is not in heat nor cool.

    When the VTherm runs in an active mode other than heat/cool (e.g. auto), the underlying must
    receive the original (non regulated) target temperature."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data={
            CONF_NAME: "TheOverClimateMockName",
            CONF_TEMP_SENSOR: "sensor.mock_temp_sensor",
            CONF_THERMOSTAT_TYPE: CONF_THERMOSTAT_CLIMATE,
            CONF_EXTERNAL_TEMP_SENSOR: "sensor.mock_ext_temp_sensor",
            CONF_CYCLE_MIN: 5,
            CONF_TEMP_MIN: 15,
            CONF_TEMP_MAX: 30,
            CONF_STEP_TEMPERATURE: 0.1,
            CONF_USE_WINDOW_FEATURE: False,
            CONF_USE_MOTION_FEATURE: False,
            CONF_USE_POWER_FEATURE: False,
            CONF_USE_PRESENCE_FEATURE: False,
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_AC_MODE: True,
            CONF_AUTO_REGULATION_MODE: CONF_AUTO_REGULATION_MEDIUM,
            CONF_AUTO_REGULATION_DTEMP: 0.5,
            CONF_AUTO_REGULATION_PERIOD_MIN: 2,
            CONF_AUTO_REGULATION_USE_DEVICE_TEMP: False,
            CONF_MINIMAL_ACTIVATION_DELAY: 30,
            CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            CONF_SAFETY_DELAY_MIN: 5,
            CONF_SAFETY_MIN_ON_PERCENT: 0.3,
        },
    )

    # The underlying must support AUTO so the VTherm can be set to auto mode
    await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_COOL, VThermHvacMode_HEAT, VThermHvacMode_AUTO],
    )

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    entity: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname")

    assert entity
    assert isinstance(entity, ThermostatOverClimate)
    assert entity.is_over_climate is True
    assert entity.is_regulated is True

    await wait_for_local_condition(lambda: entity.is_ready is True)

    # 1. Set the VTherm in COOL mode with a manual target of 25°C and a hot room so
    # that the regulation is active and lowers the regulated temperature.
    now = now + timedelta(minutes=5)
    entity._set_now(now)
    fake_temp_sensor.set_native_value(30)
    fake_ext_temp_sensor.set_native_value(35)
    await entity.async_set_hvac_mode(VThermHvacMode_COOL)
    await entity.async_set_temperature(temperature=25)
    await hass.async_block_till_done()

    assert entity.vtherm_hvac_mode is VThermHvacMode_COOL
    assert entity.target_temperature == 25

    # Force a regulation calculation: the regulated temperature must differ from target
    now = now + timedelta(minutes=3)
    entity._set_now(now)
    await entity._send_regulated_temperature(force=True)
    assert entity.regulated_target_temp != entity.target_temperature

    under = entity._underlyings[0]
    # In cool mode the last sent temperature is the regulated value (different from target)
    assert under.last_sent_temperature != entity.target_temperature

    # Patch the service call so the real set_temperature runs and updates
    # last_sent_temperature, allowing the de-duplication logic to be exercised.
    with patch("custom_components.versatile_thermostat.underlyings.UnderlyingClimate.hass_services_async_call") as mock_service_call:
        # 2. Switch to AUTO mode: auto-regulation must be disabled and the raw target
        # temperature must be sent to the underlying.
        now = now + timedelta(minutes=3)
        entity._set_now(now)
        await entity.async_set_hvac_mode(VThermHvacMode_AUTO)
        await hass.async_block_till_done()

        assert entity.vtherm_hvac_mode is VThermHvacMode_AUTO

        # The regulated target temperature must be forced to the raw target temperature
        assert entity.regulated_target_temp == entity.target_temperature

        # The underlying must have received the raw target temperature (no regulation offset)
        assert under.last_sent_temperature == entity.target_temperature

        # 3. A new regulation cycle with an unchanged target must NOT resend the
        # setpoint to avoid resending the same command on each cycle.
        calls_after_switch = mock_service_call.call_count
        now = now + timedelta(minutes=3)
        entity._set_now(now)
        await entity._send_regulated_temperature(force=True)
        await hass.async_block_till_done()
        assert mock_service_call.call_count == calls_after_switch

    entity.remove_thermostat()


@pytest.mark.parametrize("inactive_temp_mode", [VThermHvacMode_FAN_ONLY, VThermHvacMode_DRY])
async def test_over_climate_no_set_temperature_in_fan_only_or_dry(
    hass: HomeAssistant, skip_hass_states_is_state, skip_send_event, fake_temp_sensor, fake_ext_temp_sensor, inactive_temp_mode
):
    """Test that set_temperature is never sent in fan_only or dry mode."""
    await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_modes=[VThermHvacMode_OFF, VThermHvacMode_COOL, VThermHvacMode_HEAT, VThermHvacMode_FAN_ONLY, VThermHvacMode_DRY],
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_CONFIG | {
            CONF_UNDERLYING_LIST: ["climate.mock_climate"],
            CONF_AC_MODE: True,
            CONF_AUTO_REGULATION_DTEMP: 0.5,
            CONF_AUTO_REGULATION_PERIOD_MIN: 0,
        },
    )

    tz = get_tz(hass)  # pylint: disable=invalid-name
    now: datetime = datetime.now(tz=tz)

    entity: ThermostatOverClimate = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    await wait_for_local_condition(lambda: entity.is_ready is True)

    fake_temp_sensor.set_native_value(26)
    fake_ext_temp_sensor.set_native_value(30)
    await entity.async_set_hvac_mode(VThermHvacMode_COOL)
    await entity.async_set_temperature(temperature=24)
    await hass.async_block_till_done()

    under = entity._underlyings[0]

    with patch.object(under, "hass_services_async_call") as mock_service_call:
        now = now + timedelta(minutes=2)
        entity._set_now(now)
        await entity.async_set_hvac_mode(inactive_temp_mode)
        await hass.async_block_till_done()

        assert entity.vtherm_hvac_mode is inactive_temp_mode
        assert mock_service_call.call_args_list == [
            call(CLIMATE_DOMAIN, "set_hvac_mode", {ATTR_ENTITY_ID: "climate.mock_climate", "hvac_mode": str(inactive_temp_mode)})
        ]

        mock_service_call.reset_mock()

        # Changing the target temperature or forcing a cycle while in fan_only/dry must not send set_temperature
        await entity.async_set_temperature(temperature=22)
        await entity._send_regulated_temperature(force=True)
        await hass.async_block_till_done()
        mock_service_call.assert_not_called()

        # Direct call to UnderlyingClimate.set_temperature while in fan_only/dry must also be blocked
        result = await under.set_temperature(22, entity.max_temp, entity.min_temp)
        assert result is False
        mock_service_call.assert_not_called()

        # Switching back to COOL sends no separate set_hvac_mode: the mode travels with the set_temperature that resumes
        now = now + timedelta(minutes=2)
        entity._set_now(now)
        await entity.async_set_hvac_mode(VThermHvacMode_COOL)
        await hass.async_block_till_done()

        services_called = [c.args[1] for c in mock_service_call.call_args_list]
        assert "set_hvac_mode" not in services_called
        set_temperature_data = [c.args[2] for c in mock_service_call.call_args_list if c.args[1] == "set_temperature"]
        assert [data.get("hvac_mode") for data in set_temperature_data] == [str(VThermHvacMode_COOL)]

    entity.remove_thermostat()
