# pylint: disable=wildcard-import, unused-wildcard-import, protected-access, unused-argument, line-too-long

""" Test the Security featrure """
import logging
from unittest.mock import patch, call, AsyncMock, MagicMock, PropertyMock

# from datetime import timedelta, datetime

from custom_components.versatile_thermostat.base_thermostat import BaseThermostat
from custom_components.versatile_thermostat.feature_presence_manager import (
    FeaturePresenceManager,
)

from .commons import *

logging.getLogger().setLevel(logging.DEBUG)


@pytest.mark.parametrize(
    "absence, state, nb_call, presence_state, changed",
    [
        (False, STATE_ON, 1, STATE_ON, True),
        (True, STATE_OFF, 1, STATE_OFF, True),
        (False, STATE_HOME, 1, STATE_ON, True),
        (True, STATE_NOT_HOME, 1, STATE_OFF, True),
        (False, STATE_UNAVAILABLE, 0, STATE_UNKNOWN, False),
        (False, STATE_UNKNOWN, 0, STATE_UNKNOWN, False),
        (False, "wrong state", 0, STATE_UNKNOWN, False),
    ],
)
async def test_presence_feature_manager_refresh(
    hass: HomeAssistant, absence, state, nb_call, presence_state, changed
):
    """Test the FeaturePresenceManager class direclty"""

    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    type(fake_vtherm).preset_mode = PropertyMock(return_value=VThermPreset.COMFORT)

    # 1. creation
    presence_manager = FeaturePresenceManager(fake_vtherm, hass)

    assert presence_manager is not None
    assert presence_manager.is_configured is False
    assert presence_manager.is_absence_detected is False
    assert presence_manager.presence_state == STATE_UNAVAILABLE
    assert presence_manager.name == "the name"

    assert len(presence_manager._active_listener) == 0

    custom_attributes = {}
    presence_manager.add_custom_attributes(custom_attributes)
    assert custom_attributes["is_presence_configured"] is False
    assert custom_attributes.get("presence_manager") is None

    # 2. post_init
    presence_manager.post_init(
        {
            CONF_PRESENCE_SENSOR: "sensor.the_presence_sensor",
            CONF_USE_PRESENCE_FEATURE: True,
        }
    )

    assert presence_manager.is_configured is True
    assert presence_manager.presence_state == STATE_UNKNOWN
    assert presence_manager.is_absence_detected is False

    custom_attributes = {}
    presence_manager.add_custom_attributes(custom_attributes)
    assert custom_attributes["is_presence_configured"] is True
    assert custom_attributes["presence_manager"]["presence_sensor_entity_id"] == "sensor.the_presence_sensor"
    assert custom_attributes["presence_manager"]["presence_state"] == STATE_UNKNOWN

    # 3. start listening
    await presence_manager.start_listening()
    assert presence_manager.is_configured is True
    assert presence_manager.presence_state == STATE_UNKNOWN
    assert presence_manager.is_absence_detected is False

    assert len(presence_manager._active_listener) == 1

    # 4. test refresh with the parametrized
    # fmt:off
    with patch("homeassistant.core.StateMachine.get", return_value=State("sensor.the_presence_sensor", state)) as mock_get_state:
    # fmt:on
        # Configurer les méthodes mockées
        fake_vtherm.update_states = AsyncMock()
        fake_vtherm.async_control_heating = AsyncMock()

        ret = await presence_manager.refresh_state()
        assert ret == changed
        assert presence_manager.is_configured is True
        assert presence_manager.presence_state == presence_state
        assert presence_manager.is_absence_detected is absence

        assert mock_get_state.call_count == 1

        if nb_call == 1:
            assert fake_vtherm.update_states.call_count == nb_call
            fake_vtherm.update_states.assert_has_calls(
                [
                    call.update_states(True),
                ]
            )

            assert fake_vtherm.async_control_heating.call_count == 0

        fake_vtherm.reset_mock()

    # 5. Check custom_attributes
        custom_attributes = {}
        presence_manager.add_custom_attributes(custom_attributes)
        assert custom_attributes["is_presence_configured"] is True
        assert custom_attributes["presence_manager"]["presence_sensor_entity_id"] == "sensor.the_presence_sensor"
        assert custom_attributes["presence_manager"]["presence_state"] == presence_state

    presence_manager.stop_listening()
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    "initial_state, new_state, expected_presence_state, expected_absence, changed",
    [
        # a first state completes the initialization whoever arrives
        (STATE_UNKNOWN, STATE_ON, STATE_ON, False, True),
        (STATE_UNKNOWN, STATE_HOME, STATE_ON, False, True),
        (STATE_UNKNOWN, STATE_NOT_HOME, STATE_OFF, True, True),
        # absent -> present and present -> absent
        (STATE_OFF, STATE_ON, STATE_ON, False, True),
        (STATE_OFF, STATE_HOME, STATE_ON, False, True),
        (STATE_ON, STATE_NOT_HOME, STATE_OFF, True, True),
        (STATE_HOME, STATE_OFF, STATE_OFF, True, True),
        # a state which does not change the presence detected does not notify nor recompute
        (STATE_ON, STATE_HOME, STATE_ON, False, False),
        (STATE_OFF, STATE_NOT_HOME, STATE_OFF, True, False),
        # unusable states reset the presence to unknown
        (STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN, False, True),
        (STATE_OFF, STATE_UNKNOWN, STATE_UNKNOWN, False, True),
        (STATE_ON, "wrong state", STATE_UNKNOWN, False, True),
    ],
)
async def test_presence_feature_manager_sensor_event(
    hass: HomeAssistant,
    initial_state,
    new_state,
    expected_presence_state,
    expected_absence,
    changed,
):
    """A presence sensor event notifies the VTherm only when the detected presence changes"""

    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    fake_vtherm.update_states = AsyncMock()

    presence_manager = FeaturePresenceManager(fake_vtherm, hass)
    presence_manager.post_init(
        {
            CONF_PRESENCE_SENSOR: "sensor.the_presence_sensor",
            CONF_USE_PRESENCE_FEATURE: True,
        }
    )
    await presence_manager.start_listening()
    presence_manager._presence_state = initial_state
    fake_vtherm.reset_mock()

    ret = await presence_manager._presence_sensor_changed(
        event=Event(
            event_type=EVENT_STATE_CHANGED,
            data={
                "entity_id": "sensor.the_presence_sensor",
                "new_state": State("sensor.the_presence_sensor", new_state),
                "old_state": State("sensor.the_presence_sensor", initial_state),
            },
        )
    )

    assert ret is changed
    assert presence_manager.presence_state == expected_presence_state
    assert presence_manager.is_absence_detected is expected_absence
    if changed:
        fake_vtherm.update_states.assert_called_once_with(True)
    else:
        fake_vtherm.update_states.assert_not_called()

    custom_attributes = {}
    presence_manager.add_custom_attributes(custom_attributes)
    assert custom_attributes["presence_manager"]["presence_state"] == expected_presence_state

    presence_manager.stop_listening()
    await hass.async_block_till_done()
