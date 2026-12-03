# Some Essential Add-Ons

Many add-ons for _VTherm_ (dashboard cards, schedulers, algorithms, device helpers...) are listed in the [plugins catalog](https://www.versatile-thermostat.org/en/plugins/) of the website, with their certification level. This page gives some examples of use.

- [Some Essential Add-Ons](#some-essential-add-ons)
  - [VTherm Dashboard (virtually mandatory)](#vtherm-dashboard-virtually-mandatory)
  - [Holm Climate Card (recommended)](#holm-climate-card-recommended)
  - [the Versatile Thermostat UI Card](#the-versatile-thermostat-ui-card)
  - [A Graphical Scheduler (recommended)](#a-graphical-scheduler-recommended)
  - [Regulation curves with Plotly to Fine-Tune Your Thermostat](#regulation-curves-with-plotly-to-fine-tune-your-thermostat)
  - [Event notification with the AppDaemon NOTIFIER](#event-notification-with-the-appdaemon-notifier)
  - [Indoor "Feels Like" Temperature and the "Damp Cold" Effect (thanks to @nicola-spreafico)](#indoor-feels-like-temperature-and-the-damp-cold-effect-thanks-to-nicola-spreafico)
  - [A complementary integration to anticipate setpoint changes (thanks to @RastaChaum)](#a-complementary-integration-to-anticipate-setpoint-changes-thanks-to-rastachaum)

## VTherm Dashboard (virtually mandatory)

[VTherm Dashboard](https://www.versatile-thermostat.org/en/plugins/#bontiv/vtherm_dashboard) adds a Versatile Thermostat page to the Home Assistant sidebar. It brings together in one place what is otherwise scattered across entities, their attributes and the configuration screens.

What it brings:

- **A whole-home overview**: central mode, the number of thermostats heating, idle, off or unavailable, the alerts, the central boiler and the power it is asked for.
- **All the thermostats at a glance**: listed by floor, by room or by name. Each thermostat opens on a detailed view: temperature and setpoint, mode and action, alerts, heating share and cycle, valve, preset, safety, lock, underlying equipment, energy...
- **The whole configuration, with a preview of its effect**: each section of the _VTherm_ configuration has its own page. Changes stay in a draft until you save them, and a section that uses the central configuration shows its values with a link to change them. A panel shows what _VTherm_ would do with these settings (heating share now, or a replay of the last 24 hours or 7 days) before anything is saved.
- **Centralised configuration for every plugin**: VTherm Dashboard lets you configure the thermostats and the plugins of the _VTherm_ ecosystem in the same place, instead of going through each separate configuration screen.

VTherm Dashboard is **virtually mandatory**: the idea is that it will replace the current configuration flow (ConfigFlow). Configuration is done in the dashboard, with that preview of the effect of the settings, rather than through the successive Home Assistant wizards.

## Holm Climate Card (recommended)

The [Holm Climate Card](https://www.versatile-thermostat.org/en/plugins/#kaaribou/climate-card-holm) is a dashboard card compatible with _VTherm_.

The [SmartPI integration](https://www.versatile-thermostat.org/en/plugins/#kipk/vtherm_smartpi) is also listed in the plugins catalog.

## the Versatile Thermostat UI Card
A dedicated card for the Versatile Thermostat has been developed (based on Better Thermostat). It is available here: [Versatile Thermostat UI Card](https://github.com/jmcollin78/versatile-thermostat-ui-card) and offers a modern view of all the VTherm statuses:

![image](https://github.com/jmcollin78/versatile-thermostat-ui-card/blob/master/assets/1.png?raw=true)

Other dashboard cards compatible with _VTherm_, such as Equinox, are listed in the [plugins catalog](https://www.versatile-thermostat.org/en/plugins/?family=interface).

A card compatible with _VTherm_, such as this one, is required to use the sleep mode (`Zzz`): the default Home Assistant thermostat (climate) card lists `sleep` in `hvac_modes` but cannot select it.

## A Graphical Scheduler (recommended)

To program your _VTherm_ over the week, the recommended add-on is the [graphical scheduler](https://www.versatile-thermostat.org/en/plugins/#armellarcier/ha-chauffage) (an independent project). It lets you create several weekly schedules (Normal, Remote work, Holidays...) with a visual Lovelace card where you drag the time slots. A setpoint changed by hand becomes temporary, then the thermostat goes back to its schedule.

## Regulation curves with Plotly to Fine-Tune Your Thermostat
You can obtain curves like the ones shown in the example at the end of this section using a Plotly graph configuration by leveraging the thermostat's custom attributes described [here](reference.md#custom-attributes):

Replace the values between `[[ ]]` with your own.
<details>

```yaml
- type: custom:plotly-graph
  entities:
    - entity: '[[climate]]'
      attribute: temperature
      yaxis: y1
      name: Wanted
    - entity: '[[climate]]'
      attribute: current_temperature
      yaxis: y1
      name: T°
    - entity: '[[ema_temperature]]'
      yaxis: y1
      name: Ema
    - entity: '[[power_percent]]'
      yaxis: y2
      name: Power percent
      fill: tozeroy
      fillcolor: rgba(200, 10, 10, 0.3)
      line:
        color: rgba(200, 10, 10, 0.9)
    - entity: '[[slope]]'
      name: Slope
      fill: tozeroy
      yaxis: y9
      fillcolor: rgba(100, 100, 100, 0.3)
      line:
        color: rgba(100, 100, 100, 0.9)
  hours_to_show: 4
  refresh_interval: 10
  height: 800
  config:
    scrollZoom: true
  layout:
    margin:
      r: 50
    legend:
      x: 0
      'y': 1.2
      groupclick: togglegroup
      title:
        side: top right
    yaxis:
      visible: true
      position: 0
    yaxis2:
      visible: true
      position: 0
      fixedrange: true
      range:
        - 0
        - 1
    yaxis9:
      visible: true
      fixedrange: false
      range:
        - -2
        - 2
      position: 1
    xaxis:
      rangeselector:
        'y': 1.1
        x: 0.7
        buttons:
          - count: 1
            step: hour
          - count: 12
            step: hour
          - count: 1
            step: day
          - count: 7
            step: day
```
</details>

Example of curves obtained with Plotly:

![image](images/plotly-curves.png)

To explore the history of any entity and its attributes without configuring a card, you can also use [HA Entity Explorer](https://www.versatile-thermostat.org/en/plugins/#KipK/ha_entity_explorer).

The [log analyzer](https://www.versatile-thermostat.org/en/debugger/) of the website also plots the temperatures, modes and presets of a _VTherm_ from a log file, without any configuration in Home Assistant (see [log collector](feature-logs-collector.md)).

## Event notification with the AppDaemon NOTIFIER
This automation leverages the excellent AppDaemon app named NOTIFIER, developed by Horizon Domotique, demonstrated [here](https://www.youtube.com/watch?v=chJylIK0ASo&ab_channel=HorizonDomotique), and the code is available [here](https://github.com/jlpouffier/home-assistant-config/blob/master/appdaemon/apps/notifier.py). It allows users to be notified of security-related events occurring on any Versatile Thermostat.

This is a great example of using the notifications described here: [events](reference.md#events).
<details>

```yaml
alias: Heating Security Monitoring
description: Sends a notification when a thermostat enters safety or power mode
trigger:
  - platform: event
    event_type: versatile_thermostat_safety_event
    id: versatile_thermostat_safety_event
  - platform: event
    event_type: versatile_thermostat_power_event
    id: versatile_thermostat_power_event
  - platform: event
    event_type: versatile_thermostat_temperature_event
    id: versatile_thermostat_temperature_event
condition: []
action:
  - choose:
      - conditions:
          - condition: trigger
            id: versatile_thermostat_safety_event
        sequence:
          - event: NOTIFIER
            event_data:
              action: send_to_jmc
              title: >-
                Radiator {{ trigger.event.data.name }} - {{
                trigger.event.data.type }} Safety
              message: >-
                Radiator {{ trigger.event.data.name }} switched to {{
                trigger.event.data.type }} safety because the thermometer no
                longer responds.\n{{ trigger.event.data }}
              callback:
                - title: Stop heating
                  event: stopper_chauffage
              image_url: /media/local/alerte-securite.jpg
              click_url: /lovelace-chauffage/4
              icon: mdi:radiator-off
              tag: radiateur_security_alerte
              persistent: true
      - conditions:
          - condition: trigger
            id: versatile_thermostat_power_event
        sequence:
          - event: NOTIFIER
            event_data:
              action: send_to_jmc
              title: >-
                Radiator {{ trigger.event.data.name }} - {{
                trigger.event.data.type }} Load shedding
              message: >-
                Radiator {{ trigger.event.data.name }} switched to {{
                trigger.event.data.type }} load shedding because the maximum
                power was exceeded.\n{{ trigger.event.data }}
              callback:
                - title: Stop heating
                  event: stopper_chauffage
              image_url: /media/local/alerte-delestage.jpg
              click_url: /lovelace-chauffage/4
              icon: mdi:radiator-off
              tag: radiateur_power_alerte
              persistent: true
      - conditions:
          - condition: trigger
            id: versatile_thermostat_temperature_event
        sequence:
          - event: NOTIFIER
            event_data:
              action: send_to_jmc
              title: >-
                Radiator {{ trigger.event.data.name }} thermometer is not
                responding
              message: >-
                Radiator {{ trigger.event.data.name }} thermometer has not
                responded for a long time.\n{{ trigger.event.data }}
              image_url: /media/local/thermometre-alerte.jpg
              click_url: /lovelace-chauffage/4
              icon: mdi:radiator-disabled
              tag: radiateur_thermometre_alerte
              persistent: true
mode: queued
max: 30
```
</details>

## Indoor "Feels Like" Temperature and the "Damp Cold" Effect (thanks to @nicola-spreafico)
An brillant post to add a feature name "Feels like" or "Damp Cold". You can force the target temperature to a higher value depending on weather conditions like humidity or wind.
The post is [here](https://github.com/jmcollin78/versatile_thermostat/discussions/1211)

## A complementary integration to anticipate setpoint changes (thanks to @RastaChaum)
This integration (in beta as of 11/23/2025) proposes to anticipate the setpoint changes of your Scheduler so that the target temperature is reached at the time of the Scheduler change. It learns the behavior of your VTherm (temperature rise time, speed and temperature rise time) and applies a predictive algorithm to anticipate the Scheduler change.
The approach is very interesting and offers a good complement to _VTherm_.

It is available [here](https://github.com/RastaChaum/Intelligent-Heating-Pilot)