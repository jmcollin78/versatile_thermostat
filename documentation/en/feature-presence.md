# Presence / Absence Management

- [Presence / Absence Management](#presence--absence-management)
  - [Configure Presence (or Absence)](#configure-presence-or-absence)

## Configure Presence (or Absence)

If this feature is selected, it allows you to dynamically adjust the preset temperatures of the thermostat when presence (or absence) is detected. To do this, you need to configure the temperature to be used for each preset when presence is disabled. When all selected entities report absence, these temperatures are applied. When any selected entity reports presence, the "normal" temperature configured for the preset is used. Unknown, unavailable, or missing states do not count as confirmed absence. See [preset management](feature-presets.md).

To configure presence, fill out this form:

![image](images/config-presence.png)

For this, configure one or more **occupancy entities**. A state of `on` or `home` means present; `off` or `not_home` means absent. If you select several entities, any one reporting presence is enough for the home to count as occupied.

Temperatures are configured in the entities of the device corresponding to your _VTherm_ (Settings/Integration/Versatile Thermostat/the vtherm).

Select individual `person` entities directly to combine household members; a template is not needed for this. Home Assistant `group` and `zone` entities cannot be selected directly. To use an aggregate such as `zone.home`, expose it as a binary sensor template, as described in [Using a Group of People as a Presence Sensor](troubleshooting.md#using-a-people-group-as-a-presence-sensor).

> ![Tip](images/tips.png) _*Notes*_
>
> 1. The temperature change is immediate and is reflected on the front panel. The calculation will consider the new target temperature at the next cycle calculation.
> 2. You can select several individual `person` entities. The thermostat is absent only when every selected entity reports `not_home` or `off`. If none reports presence and at least one state is unknown or unavailable, the thermostat does not apply away temperatures.
> 3. To add a manual or automation-controlled presence override, select an `input_boolean` alongside the person entities. When it is `on`, the aggregate reports presence. For example, an automation can turn it on when you leave work to pre-heat your home.