[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)
[![hacs][hacs_badge]][hacs]
[![BuyMeCoffee][buymecoffeebadge]][buymecoffee]

# Versatile Thermostat

This README file is available in
languages : [English](README.md) | [Français](README-fr.md) | [Deutsch](README-de.md) | [Čeština](README-cs.md) | [Polski](README-pl.md)
<div> <br> </div>
<p align="center">
<img src="https://github.com/jmcollin78/versatile_thermostat/blob/main/images/icon.png" />
</p>

> ![Tip](images/tips.png) **Versatile Thermostat** is a highly configurable virtual thermostat that transforms any heating equipment (radiators, air conditioners, heat pumps, etc.) into an intelligent and adaptive system. It allows you to consolidate and centrally control multiple different heating systems, while automatically optimizing your energy consumption. Thanks to its advanced algorithms (TPI, auto-TPI) and learning capabilities, the thermostat adapts to your home 🏠 and your habits, providing you with optimal comfort and significant reduction in your heating bills 💰.
> This thermostat integration aims to greatly simplify your heating management automations. Since all typical heating events (nobody home?, activity detected in a room?, window open?, power load shedding?) are natively managed by the thermostat, you don't need to deal with complicated scripts and automations to manage your thermostats. 😉

This custom component for Home Assistant is an upgrade and a complete rewrite of the "Awesome thermostat" component (see [Github](https://github.com/dadge/awesome_thermostat)) with added features.

# Screenshots

Versatile Thermostat UI Card (Available on [Github](https://github.com/jmcollin78/versatile-thermostat-ui-card)) :

![Card1](https://github.com/jmcollin78/versatile-thermostat-ui-card/raw/master/assets/1.png) ![Card2](https://github.com/jmcollin78/versatile-thermostat-ui-card/raw/master/assets/7.png)

# What's New?
![New](images/new-icon.png)

## Release 12.0

- **Underlying tracking leaves the core**: the `Follow underlying temp change` switch of `over_climate` thermostats and the tracking logic it drove are removed. The feature is provided by the [vtherm_follow_device_changes](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_follow_device_changes) plugin, which adds a switch to each `over_climate` thermostat with dedicated plugin settings or covered by the plugin's global settings. Global settings provide defaults; they do not have a master switch.
- **Existing automations keep working**: the plugin takes over the entity identifier of the switch previously published by the core, so the automations and scripts that use it need no change.

## Release 11.0

- **Auto TPI rewritten** (see [Auto TPI](documentation/en/feature-autotpi.md)):
  - Kint is learned over temperature-rise windows sized from the rise speed, towards a target speed set by the emitter's **heating time**. Noisy sensors or 0.1 °C steps no longer drive Kint downwards.
  - Kext is learned once the room is stable near the setpoint, as a weighted average. The continuous Kext keeps a fixed smoothing and is used immediately by the regulation.
  - The configuration keeps only the heating time and the continuous Kext. Heating capacity, bootstrap, learning type, advanced parameters, aggressiveness and cooling time are removed.
  - Coefficients learned before may be wrong: a repair asks you to start a new learning session. The `auto_tpi_calibrate_capacity` action is removed.
- **TPI thresholds**: the high and low thresholds act as a hysteresis on temperature only and no longer depend on the temperature slope.
- **Features replaced by plugins**: four core features are replaced by plugins. The configuration forms say so and point to the plugins catalog; the existing configuration keeps working:
  - auto-start/stop, by [vtherm_auto_start_stop](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_auto_start_stop),
  - heating failure detection, by [vtherm_heating_failure_detection](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection),
  - auto-fan, by [vtherm_auto_fan_extended](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_auto_fan_extended),
  - following the underlying temperature changes (`Follow underlying temp change`), by [vtherm_follow_device_changes](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_follow_device_changes).
- **Replaced features removed in early 2027**: these core features will disappear in early 2027. It matters to prepare for it by switching to the plugins now.
- **VTherm Dashboard arrives**: [VTherm Dashboard](https://www.versatile-thermostat.org/en/plugins/#bontiv/vtherm_dashboard) adds a Versatile Thermostat page to the Home Assistant sidebar. It brings the whole-home overview, a detailed view of every thermostat and **all their configuration in one place**, with a preview of the effect of the settings before saving. It also centralises the configuration of every ecosystem plugin. Its goal is to eventually replace the current configuration flow (ConfigFlow).

## Release 10.6

- **Enriched LLM/MCP diagnostic tools** (see [LLM/MCP integration](documentation/en/feature-llm-mcp.md)): the readings exposed to the assistant include the central configuration and, for each _VTherm_, its inheritance groups; diagnostics distinguish central settings, effective values, central mode and boiler. Additional tools cover the diagnosis of a thermostat and the Recorder history in read-only mode.

The release history is available [here](documentation/en/releases.md)

# 🍻 Thanks for the beers 🍻
[!["Buy Me A Coffee"](https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png)](https://www.buymeacoffee.com/jmcollin78)

A big thank you to all my beer sponsors for their donations and encouragements. It means a lot to me and motivates me to keep going! If this integration has saved you money, buy me a beer in return; I would greatly appreciate it!

# Native LLM/MCP integration

VTherm integrates with Home Assistant's native LLM platform. The `llm_mode` YAML setting controls whether specialized tools and their instructions are available to both conversation agents and official MCP clients (default), to MCP clients only, or are disabled. Assistants can list VTherms exposed to Assist, read their state and obtain structured diagnostics based on VTherm's own messages and reasons.

MCP reads include central-configuration presence and each VTherm's inheritance; diagnostics distinguish central settings, effective values, central mode and boiler participation, subject to read permissions.

For explicit control requests, three tools can change the target temperature, preset or HVAC mode through standard `climate.*` services, with user permission and value checks. Diagnostic requests remain read-only; the MCP Server's **Read only** option hides action tools.

Classic TPI coefficients can also be analyzed from 7–14 usable days of Recorder history, with explicit application and additional confirmation for large changes. Analysis supports `over_switch`, `over_valve` and experimental `over_climate_valve` using recorded valve commands as a proxy, not measured heat. For all supported types, estimates are experimental and must be verified before application; they are not validated optimal settings.

Native adaptive TPI can be analyzed exploratorily with explicit assumption warnings, coherence checks and large percentage-change alerts; writes still require classic TPI.

See the [LLM/MCP documentation](documentation/en/feature-llm-mcp.md) for setup, safeguards and examples.

For help diagnosing or explaining a situation, or searching the documentation, try the [VTherm Assistant](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_assistant).

Read-only Recorder history for CSV exports and charts created by the LLM client.

# Glossary

  `VTherm`: Versatile Thermostat as referred to in this document

  `TRV`: Thermostatic Radiator Valve equipped with a valve. The valve opens or closes to allow hot water to pass.

  `AC`: Air Conditioning. An AC device cools instead of heats. Temperatures are reversed: Eco is warmer than Comfort, which is warmer than Boost. The algorithms take this information into account.

  `EMA`: Exponential Moving Average. Used to smooth sensor temperature measurements. It represents a moving average of the room's temperature and is used to calculate the slope of the temperature curve, which would be too unstable on the raw data.

  `slope`: The slope of the temperature curve, measured in ° (C or K)/h. It is positive when the temperature increases and negative when it decreases. This slope is calculated based on the `EMA`.

  `PAC`: Heat pump

  `HA`: Home Assistant

  `underlying`: the device controlled by `VTherm`

# Documentation

The documentation is now divided into several pages for easier reading and searching:
1. [Introduction](documentation/en/presentation.md)
2. [Installation](documentation/en/installation.md)
3. [Quick start](documentation/en/quick-start.md)
4. [Choosing a VTherm type](documentation/en/creation.md)
5. [Basic attributes](documentation/en/base-attributes.md)
6. [Configuring a VTherm on a `switch`](documentation/en/over-switch.md)
7. [Configuring a VTherm on a `climate`](documentation/en/over-climate.md)
8. [Configuring a VTherm on a valve](documentation/en/over-valve.md)
9. [Presets](documentation/en/feature-presets.md)
10. [Window management](documentation/en/feature-window.md)
11. [Presence management](documentation/en/feature-presence.md)
12. [Motion management](documentation/en/feature-motion.md)
13. [Power management](documentation/en/feature-power.md)
14. [Auto start and stop](documentation/en/feature-auto-start-stop.md)
15. [Centralized control of all VTherms](documentation/en/feature-central-mode.md)
16. [Central heating control](documentation/en/feature-central-boiler.md)
17. [Advanced aspects, security mode](documentation/en/feature-advanced.md)
18. [Heating Failure Detection](documentation/en/feature-heating-failure-detection.md)
19. [Self-regulation](documentation/en/self-regulation.md)
20. [Auto TPI learning](documentation/en/feature-autotpi.md)
21. [Algorithms](documentation/en/algorithms.md)
22. [Lock / Unlock](documentation/en/feature-lock.md)
23. [Temperature synchronisation](documentation/en/feature-sync_device_temp.md)
24. [Timed preset](documentation/en/feature-timed-preset.md)
25. [Reference documentation](documentation/en/reference.md)
26. [Tuning examples](documentation/en/tuning-examples.md)
27. [Troubleshooting](documentation/en/troubleshooting.md)
28. [Release notes](documentation/en/releases.md)

# Some results

**Temperature stability around the target configured by preset**:

![image](documentation/en/images/results-1.png)

**On/off cycles calculated by the integration `over_climate`**:

![image](documentation/en/images/results-2.png)

**Regulation with an `over_switch`**:

![image](documentation/en/images/results-4.png)

**Strong regulation in `over_climate`**:

![image](documentation/en/images/results-over-climate-1.png)

**Regulation with direct valve control in `over_climate`**:

![image](documentation/en/images/results-over-climate-2.png)

# Some comments about the integration
|                                             |                                             |                                             |
| ------------------------------------------- | ------------------------------------------- | ------------------------------------------- |
| ![testimonial 1](images/testimonials-1.png) | ![testimonial 2](images/testimonials-2.png) | ![testimonial 3](images/testimonials-3.png) |
| ![testimonial 4](images/testimonials-4.png) | ![testimonial 5](images/testimonials-5.png) | ![testimonial 6](images/testimonials-6.png) |

# ⭐ Star history

[![Star History Chart](https://star-history.dera.page/svg?repos=jmcollin78/versatile_thermostat&type=Date)](https://star-history.dera.page/#jmcollin78/versatile_thermostat&Date)

Enjoy!

# Contributions are welcome!

If you wish to contribute, please read the [contribution guidelines](CONTRIBUTING.md).

***

[versatile_thermostat]: https://github.com/jmcollin78/versatile_thermostat
[buymecoffee]: https://www.buymeacoffee.com/jmcollin78
[buymecoffeebadge]: https://img.shields.io/badge/Buy%20me%20a%20beer-%245-orange?style=for-the-badge&logo=buy-me-a-beer
[commits-shield]: https://img.shields.io/github/commit-activity/y/jmcollin78/versatile_thermostat.svg?style=for-the-badge
[commits]: https://github.com/jmcollin78/versatile_thermostat/commits/master
[hacs]: https://github.com/custom-components/hacs
[hacs_badge]: https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge
[forum-shield]: https://img.shields.io/badge/community-forum-brightgreen.svg?style=for-the-badge
[forum]: https://community.home-assistant.io/
[license-shield]: https://img.shields.io/github/license/jmcollin78/versatile_thermostat.svg?style=for-the-badge
[maintenance-shield]: https://img.shields.io/badge/maintainer-Joakim%20Sørensen%20%40ludeeus-blue.svg?style=for-the-badge
[releases-shield]: https://img.shields.io/github/release/jmcollin78/versatile_thermostat.svg?style=for-the-badge
[releases]: https://github.com/jmcollin78/versatile_thermostat/releases
