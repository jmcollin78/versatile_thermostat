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
    assert custom_attributes["presence_manager"]["presence_sensor_entity_ids"] == [
        "sensor.the_presence_sensor"
    ]
    assert custom_attributes["presence_manager"]["presence_state"] == STATE_UNKNOWN

    # 3. start listening
    await presence_manager.start_listening()
    assert presence_manager.is_configured is True
    assert presence_manager.presence_state == STATE_UNKNOWN
    assert presence_manager.is_absence_detected is False

    assert len(presence_manager._active_listener) == 2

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

    with patch(
        "homeassistant.core.StateMachine.get",
        return_value=State("sensor.the_presence_sensor", new_state),
    ):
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


@pytest.mark.parametrize(
    "states, expected_state",
    [
        ((STATE_HOME, STATE_NOT_HOME), STATE_ON),
        ((STATE_NOT_HOME, STATE_ON), STATE_ON),
        ((STATE_UNAVAILABLE, STATE_HOME), STATE_ON),
        ((STATE_OFF, STATE_NOT_HOME), STATE_OFF),
        ((STATE_NOT_HOME, STATE_UNAVAILABLE), STATE_UNKNOWN),
        ((STATE_OFF, None), STATE_UNKNOWN),
    ],
)
async def test_presence_manager_aggregates_entities(
    hass: HomeAssistant, states, expected_state
):
    """Aggregate presence is present if any entity is present, absent only if all are."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    fake_vtherm.update_states = AsyncMock()

    entity_ids = ["person.alex", "person.sam"]
    presence_manager = FeaturePresenceManager(fake_vtherm, hass)
    presence_manager.post_init(
        {
            CONF_PRESENCE_SENSOR: entity_ids,
            CONF_USE_PRESENCE_FEATURE: True,
        }
    )

    for entity_id, state in zip(entity_ids, states):
        if state is not None:
            hass.states.async_set(entity_id, state)

    changed = await presence_manager.refresh_state()

    assert presence_manager.presence_state == expected_state
    assert presence_manager.is_absence_detected is (
        expected_state == STATE_OFF
    )
    assert changed is (expected_state != STATE_UNKNOWN)
    if expected_state == STATE_UNKNOWN:
        fake_vtherm.update_states.assert_not_called()
    else:
        fake_vtherm.update_states.assert_called_once_with(True)

    custom_attributes = {}
    presence_manager.add_custom_attributes(custom_attributes)
    assert custom_attributes["presence_manager"]["presence_sensor_entity_ids"] == entity_ids
    assert "presence_sensor_entity_id" not in custom_attributes["presence_manager"]


async def test_presence_manager_empty_selection_is_unconfigured(hass: HomeAssistant):
    """An empty multi-entity selection does not enable presence detection."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")

    presence_manager = FeaturePresenceManager(fake_vtherm, hass)
    presence_manager.post_init(
        {
            CONF_PRESENCE_SENSOR: [],
            CONF_USE_PRESENCE_FEATURE: True,
        }
    )

    assert presence_manager.is_configured is False
    assert presence_manager.presence_state == STATE_UNAVAILABLE
    assert await presence_manager.refresh_state() is False


async def test_presence_manager_one_present_prevents_absence_on_other_entity_change(
    hass: HomeAssistant,
):
    """One person's departure does not mark the thermostat absent if another is home."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    fake_vtherm.update_states = AsyncMock()
    entity_ids = ["person.alex", "person.sam"]
    for entity_id, state in zip(entity_ids, (STATE_HOME, STATE_HOME)):
        hass.states.async_set(entity_id, state)

    presence_manager = FeaturePresenceManager(fake_vtherm, hass)
    presence_manager.post_init(
        {
            CONF_PRESENCE_SENSOR: entity_ids,
            CONF_USE_PRESENCE_FEATURE: True,
        }
    )
    assert await presence_manager.refresh_state() is True
    assert presence_manager.presence_state == STATE_ON
    fake_vtherm.update_states.reset_mock()

    hass.states.async_set("person.alex", STATE_NOT_HOME)
    changed = await presence_manager._presence_sensor_changed(
        Event(
            event_type=EVENT_STATE_CHANGED,
            data={
                "entity_id": "person.alex",
                "new_state": State("person.alex", STATE_NOT_HOME),
                "old_state": State("person.alex", STATE_HOME),
            },
        )
    )

    assert changed is False
    assert presence_manager.presence_state == STATE_ON
    fake_vtherm.update_states.assert_not_called()


async def test_presence_manager_removed_entity_makes_aggregate_unknown(
    hass: HomeAssistant,
):
    """A missing selected entity prevents the manager from claiming full absence."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    fake_vtherm.update_states = AsyncMock()
    entity_ids = ["person.alex", "person.sam"]
    for entity_id in entity_ids:
        hass.states.async_set(entity_id, STATE_NOT_HOME)

    presence_manager = FeaturePresenceManager(fake_vtherm, hass)
    presence_manager.post_init(
        {
            CONF_PRESENCE_SENSOR: entity_ids,
            CONF_USE_PRESENCE_FEATURE: True,
        }
    )
    await presence_manager.refresh_state()
    fake_vtherm.update_states.reset_mock()
    hass.states.async_remove("person.sam")

    changed = await presence_manager._presence_sensor_changed(
        Event(
            event_type=EVENT_STATE_CHANGED,
            data={
                "entity_id": "person.sam",
                "new_state": None,
                "old_state": State("person.sam", STATE_NOT_HOME),
            },
        )
    )

    assert changed is True
    assert presence_manager.presence_state == STATE_UNKNOWN
    fake_vtherm.update_states.assert_called_once_with(True)


async def test_presence_manager_persists_renamed_central_entity_id(
    hass: HomeAssistant,
):
    """A central presence entity rename is stored as a list and reloads its entry."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="central")
    central_entry = MagicMock()
    central_entry.entry_id = "central-entry"
    central_entry.data = {
        CONF_PRESENCE_SENSOR: ["person.alex", "person.sam"],
    }
    type(fake_vtherm).config_entry = PropertyMock(return_value=central_entry)
    type(fake_vtherm).entry_infos = PropertyMock(return_value={})

    presence_manager = FeaturePresenceManager(fake_vtherm, hass)
    presence_manager.post_init(
        {
            CONF_PRESENCE_SENSOR: central_entry.data[CONF_PRESENCE_SENSOR],
            CONF_USE_PRESENCE_FEATURE: True,
        }
    )

    with patch.object(hass.config_entries, "async_update_entry") as update_entry:
        presence_manager._update_renamed_entity("person.alex", "person.alex_new")

    update_entry.assert_called_once()
    updated_data = update_entry.call_args.kwargs["data"]
    assert updated_data[CONF_PRESENCE_SENSOR] == [
        "person.alex_new",
        "person.sam",
    ]


async def test_presence_manager_inherited_rename_is_persisted_by_central_entry(
    hass: HomeAssistant,
):
    """A thermostat inheriting central presence updates its central config entry."""
    local_vtherm = MagicMock(spec=BaseThermostat)
    local_entry = MagicMock()
    local_entry.entry_id = "local-entry"
    local_entry.data = {}
    central_entry = MagicMock()
    central_entry.entry_id = "central-entry"
    central_entry.data = {
        CONF_PRESENCE_SENSOR: ["person.alex", "person.sam"],
    }
    type(local_vtherm).name = PropertyMock(return_value="local")
    type(local_vtherm).config_entry = PropertyMock(return_value=local_entry)
    type(local_vtherm).entry_infos = PropertyMock(
        return_value={CONF_USE_PRESENCE_CENTRAL_CONFIG: True}
    )

    from custom_components.versatile_thermostat.vtherm_central_api import (
        VersatileThermostatAPI,
    )

    def update_entry(entry, data):
        entry.data = data

    with (
        patch.object(
            VersatileThermostatAPI,
            "get_vtherm_api",
            return_value=MagicMock(
                find_central_configuration=MagicMock(return_value=central_entry)
            ),
        ),
        patch.object(
            hass.config_entries,
            "async_update_entry",
            side_effect=update_entry,
        ) as update_entry_mock,
    ):
        presence_manager = FeaturePresenceManager(local_vtherm, hass)
        presence_manager.post_init(
            {
                CONF_PRESENCE_SENSOR: central_entry.data[CONF_PRESENCE_SENSOR],
                CONF_USE_PRESENCE_FEATURE: True,
            }
        )
        presence_manager._update_renamed_entity("person.alex", "person.alex_new")
        presence_manager._update_renamed_entity("person.alex", "person.alex_new")

    update_entry_mock.assert_called_once_with(
        central_entry,
        data={
            CONF_PRESENCE_SENSOR: [
                "person.alex_new",
                "person.sam",
            ],
        },
    )


async def test_presence_manager_entity_registry_rename_schedules_update(
    hass: HomeAssistant,
):
    """A selected entity ID rename is handed to the persisted-config updater."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    presence_manager = FeaturePresenceManager(fake_vtherm, hass)
    presence_manager.post_init(
        {
            CONF_PRESENCE_SENSOR: ["person.alex", "person.sam"],
            CONF_USE_PRESENCE_FEATURE: True,
        }
    )

    with patch.object(
        presence_manager,
        "_update_renamed_entity",
        new_callable=MagicMock,
    ) as update_renamed_entity:
        presence_manager._presence_entity_registry_updated(
            Event(
                event_type="entity_registry_updated",
                data={
                    "action": "update",
                    "entity_id": "person.alex_new",
                    "old_entity_id": "person.alex",
                },
            )
        )

    update_renamed_entity.assert_called_once_with("person.alex", "person.alex_new")


@pytest.mark.parametrize(
    "result, expected_state",
    [
        (True, STATE_ON),
        (False, STATE_OFF),
        ("true", STATE_ON),
        ("false", STATE_OFF),
        (STATE_ON, STATE_ON),
        (STATE_HOME, STATE_ON),
        (STATE_OFF, STATE_OFF),
        (STATE_NOT_HOME, STATE_OFF),
        ("unknown", STATE_UNKNOWN),
        ("unavailable", STATE_UNKNOWN),
        ("yes", STATE_UNKNOWN),
        (1, STATE_UNKNOWN),
        (None, STATE_UNKNOWN),
    ],
)
def test_presence_template_result_mapping(result, expected_state):
    """Only boolean and supported presence state outputs are definitive."""
    assert (
        FeaturePresenceManager._template_result_to_state(result) == expected_state
    )


@pytest.mark.parametrize(
    "entity_list_state, template_state, expected_state",
    [
        (STATE_ON, STATE_ON, STATE_ON),
        (STATE_ON, STATE_OFF, STATE_ON),
        (STATE_ON, STATE_UNKNOWN, STATE_ON),
        (STATE_OFF, STATE_ON, STATE_ON),
        (STATE_OFF, STATE_OFF, STATE_OFF),
        (STATE_OFF, STATE_UNKNOWN, STATE_UNKNOWN),
        (STATE_UNKNOWN, STATE_ON, STATE_ON),
        (STATE_UNKNOWN, STATE_OFF, STATE_UNKNOWN),
        (STATE_UNKNOWN, STATE_UNKNOWN, STATE_UNKNOWN),
        (None, STATE_ON, STATE_ON),
        (None, STATE_OFF, STATE_OFF),
        (STATE_OFF, None, STATE_OFF),
        (None, None, STATE_UNKNOWN),
    ],
)
def test_presence_sources_use_three_state_or(
    entity_list_state, template_state, expected_state
):
    """The configured source states combine with Home/Away/Unknown OR semantics."""
    assert (
        FeaturePresenceManager._combine_presence_states(
            entity_list_state, template_state
        )
        == expected_state
    )


async def test_presence_entity_list_and_template_combine_at_runtime(
    hass: HomeAssistant,
):
    """Entity changes and tracked template results combine in the manager."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    fake_vtherm.update_states = AsyncMock()
    hass.states.async_set("person.alex", STATE_NOT_HOME)
    hass.states.async_set("person.sam", STATE_UNKNOWN)
    hass.states.async_set("binary_sensor.presence_template_source", STATE_ON)

    presence_manager = FeaturePresenceManager(fake_vtherm, hass)
    presence_manager.post_init(
        {
            CONF_PRESENCE_SENSOR: ["person.alex", "person.sam"],
            CONF_PRESENCE_TEMPLATE: (
                "{{ is_state('binary_sensor.presence_template_source', 'on') }}"
            ),
            CONF_USE_PRESENCE_FEATURE: True,
        }
    )

    await presence_manager.start_listening()
    await presence_manager.refresh_state()
    assert presence_manager.presence_state == STATE_ON
    assert presence_manager.is_detected is True

    hass.states.async_set("binary_sensor.presence_template_source", STATE_OFF)
    await hass.async_block_till_done()
    assert presence_manager.presence_state == STATE_UNKNOWN
    assert presence_manager.is_absence_detected is False

    hass.states.async_set("person.sam", STATE_NOT_HOME)
    await hass.async_block_till_done()
    assert presence_manager.presence_state == STATE_OFF
    assert presence_manager.is_absence_detected is True

    hass.states.async_set("person.alex", STATE_HOME)
    await hass.async_block_till_done()
    assert presence_manager.presence_state == STATE_ON
    assert presence_manager.is_detected is True

    presence_manager.stop_listening()
    await hass.async_block_till_done()


async def test_presence_template_tracks_dependencies_and_stops_listening(
    hass: HomeAssistant,
):
    """Template dependencies update presence, and manager cleanup removes tracking."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    fake_vtherm.update_states = AsyncMock()
    hass.states.async_set("binary_sensor.presence_template_source", STATE_ON)

    presence_manager = FeaturePresenceManager(fake_vtherm, hass)
    presence_manager.post_init(
        {
            CONF_PRESENCE_TEMPLATE: (
                "{{ is_state('binary_sensor.presence_template_source', 'on') }}"
            ),
            CONF_USE_PRESENCE_FEATURE: True,
        }
    )

    await presence_manager.start_listening()
    assert len(presence_manager._active_listener) == 1
    await presence_manager.refresh_state()
    assert presence_manager.presence_state == STATE_ON
    fake_vtherm.update_states.reset_mock()

    hass.states.async_set("binary_sensor.presence_template_source", STATE_OFF)
    await hass.async_block_till_done()
    assert presence_manager.presence_state == STATE_OFF
    fake_vtherm.update_states.assert_called_once_with(True)

    presence_manager.stop_listening()
    assert presence_manager._active_listener == []
    fake_vtherm.update_states.reset_mock()
    hass.states.async_set("binary_sensor.presence_template_source", STATE_ON)
    await hass.async_block_till_done()

    assert presence_manager.presence_state == STATE_OFF
    fake_vtherm.update_states.assert_not_called()


async def test_presence_template_render_error_is_unknown(hass: HomeAssistant, caplog):
    """A runtime template failure is logged and cannot confirm absence."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    presence_manager = FeaturePresenceManager(fake_vtherm, hass)
    presence_manager.post_init(
        {
            CONF_PRESENCE_TEMPLATE: "{{ 1 / 0 }}",
            CONF_USE_PRESENCE_FEATURE: True,
        }
    )

    assert presence_manager._render_presence_template() == STATE_UNKNOWN
    assert "Presence template could not be rendered" in caplog.text


async def test_presence_is_detected_only_when_home_is_confirmed(hass: HomeAssistant):
    """Unknown and unconfigured presence do not produce a positive detection flag."""
    fake_vtherm = MagicMock(spec=BaseThermostat)
    type(fake_vtherm).name = PropertyMock(return_value="the name")
    fake_vtherm.update_states = AsyncMock()
    presence_manager = FeaturePresenceManager(fake_vtherm, hass)

    assert presence_manager.is_detected is False
    presence_manager.post_init(
        {
            CONF_PRESENCE_TEMPLATE: "{{ states('binary_sensor.missing') }}",
            CONF_USE_PRESENCE_FEATURE: True,
        }
    )
    assert presence_manager.is_detected is False

    await presence_manager.update_presence(STATE_ON)
    assert presence_manager.is_detected is True
    await presence_manager.update_presence(STATE_UNKNOWN)
    assert presence_manager.is_detected is False
    await presence_manager.update_presence(STATE_OFF)
    assert presence_manager.is_detected is False
