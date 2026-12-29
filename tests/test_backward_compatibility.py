# pylint: disable=wildcard-import, unused-wildcard-import, unused-argument

"""Tests for public state attributes that must remain backward compatible."""

from unittest.mock import PropertyMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.components.climate import HVACAction

from .commons import *


async def test_activity_attributes_keep_their_public_shape(
    hass: HomeAssistant,
    skip_hass_states_is_state,
    skip_turn_on_off_heater,
    skip_send_event,
):
    """Observed activity keeps its established boolean and entity-list attributes."""
    await create_and_register_mock_climate(
        hass,
        "mock_climate",
        "MockClimateName",
        {},
        hvac_mode=VThermHvacMode_HEAT,
        hvac_action=HVACAction.HEATING,
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TheOverClimateMockName",
        unique_id="uniqueId",
        data=PARTIAL_CLIMATE_NOT_REGULATED_CONFIG,
    )
    entity = await create_thermostat(hass, entry, "climate.theoverclimatemockname")
    underlying = entity.underlying_entity(0)
    entity.current_state.set_hvac_mode(VThermHvacMode_OFF)
    with (
        patch.object(
            type(underlying),
            "is_device_active",
            new_callable=PropertyMock,
            return_value=True,
        ),
        patch.object(
            type(underlying),
            "hvac_action",
            new_callable=PropertyMock,
            return_value=HVACAction.HEATING,
        ),
    ):
        entity.update_custom_attributes()

        specific_states = entity.extra_state_attributes["specific_states"]
        assert specific_states["is_device_active"] is True
        assert specific_states["device_actives"] == ["climate.mock_climate"]
        assert specific_states["nb_device_actives"] == 1
        assert specific_states["devices_calling_for_boiler"] == []
        assert specific_states["is_calling_for_boiler"] is False
