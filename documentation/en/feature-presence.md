# Presence / Absence Management

- [Presence / Absence Management](#presence--absence-management)
  - [Configure Presence (or Absence)](#configure-presence-or-absence)

## Configure Presence (or Absence)

If this feature is selected, it allows you to dynamically adjust the preset temperatures of the thermostat when presence (or absence) is detected. To do this, you need to configure the temperature to be used for each preset when presence is disabled. When all selected entities report absence, these temperatures are applied. When any selected entity reports presence, the "normal" temperature configured for the preset is used. Unknown, unavailable, or missing states do not count as confirmed absence. See [preset management](feature-presets.md).

To configure presence, fill out this form:

![image](images/config-presence.png)

Configure one or more **occupancy entities**, a presence template, or both. For entities, `person` states `home`/`not_home` and `binary_sensor` or `input_boolean` states `on`/`off` map to Home/Away. If you select several entities, any one reporting Home is enough for the list to count as Home; the list is Away only when every entity reports Away.

Temperatures are configured in the entities of the device corresponding to your _VTherm_ (Settings/Integration/Versatile Thermostat/the vtherm).

The `presence_template` field accepts a complete Jinja condition. Boolean `true` or text `true`, `on`, or `home` means Home; boolean `false` or text `false`, `off`, or `not_home` means Away. Text matching ignores case and surrounding whitespace. Other results and rendering errors mean Unknown. For example, a template can use `zone.home` directly:

```jinja
{% set occupants = states('zone.home') %}
{% if occupants in ['unknown', 'unavailable'] %}
  unknown
{% else %}
  {{ occupants | int(0) > 0 }}
{% endif %}
```

When both the entity list and template are configured, they are combined with OR: Home from either source means Home, and Away requires both sources to report Away. A template does not filter or restrict the entity list; leave the list empty when the template must express a complete condition such as an occupancy sensor AND one of several people being home. Template references are not updated automatically when an entity ID is renamed.

Home Assistant `group` and `zone` entities cannot be selected in the entity list. To use an aggregate there, expose it as a binary sensor template, as described in [Using a Group of People as a Presence Sensor](troubleshooting.md#using-a-people-group-as-a-presence-sensor).

> ![Tip](images/tips.png) _*Notes*_
>
> 1. The temperature change is immediate and is reflected on the front panel. The calculation will consider the new target temperature at the next cycle calculation.
> 2. Unknown, unavailable, missing, or unsupported entity states do not confirm Away. If the entity list has no Home result and at least one entity is uncertain, it is Unknown and away temperatures are not applied.
> 3. To add a manual or automation-controlled presence override, select an `input_boolean` alongside the person entities. When it is `on`, the aggregate reports presence. For example, an automation can turn it on when you leave work to pre-heat your home.
> 4. A template result of `false`, `off`, or `not_home` is confirmed Away. If an input entity's unknown or unavailable state must remain uncertain, the template must explicitly return `unknown` for that case.