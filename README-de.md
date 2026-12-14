[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)
[![hacs][hacs_badge]][hacs]
[![BuyMeCoffee][buymecoffeebadge]][buymecoffee]

# Versatile Thermostat

Diese README-Datei ist verfügbar in folgenden
Sprachen: [English](README.md) | [Français](README-fr.md) | [Deutsch](README-de.md) | [Čeština](README-cs.md) | [Polski](README-pl.md)

<p align="center">
<img src="https://github.com/jmcollin78/versatile_thermostat/blob/main/images/icon.png" />
</p>

> ![Tipp](images/tips.png) **Versatile Thermostat** ist ein hochgradig konfigurierbarer virtueller Thermostat, der jedes Heizgerät (Heizkörper, Klimaanlagen, Wärmepumpen usw.) in ein intelligentes und adaptives System umwandelt. Er ermöglicht es, mehrere verschiedene Heizsysteme zu stabilisieren und zentral zu steuern, während gleichzeitig automatisch der Energieverbrauch optimiert wird. Dank fortschrittlicher Algorithmen (TPI, Auto-TPI) und Lernfähigkeiten passt sich der Thermostat an Ihr Haus 🏠 und Ihre Gewohnheiten an und bietet optimalen Komfort sowie eine signifikante Senkung Ihrer Heizrechnungen 💰.
> Diese Thermostat-Integration zielt darauf ab, Ihre Heizungsmanagement-Automatisierungen erheblich zu vereinfachen. Da alle typischen Heizungsereignisse (niemand zu Hause?, Aktivität in einem Raum erkannt?, Fenster offen?, Stromlastabwurf?) nativ vom Thermostat verwaltet werden, müssen Sie sich nicht mit komplizierten Skripten und Automatisierungen beschäftigen, um Ihre Thermostate zu verwalten. 😉

Diese benutzerdefinierte Komponente für Home Assistant ist ein Upgrade und eine komplette Neufassung der Komponente "Awesome thermostat" (siehe [Github](https://github.com/dadge/awesome_thermostat)) mit zusätzlichen Funktionen.

# Screenshots

Versatile Thermostat UI Card (Verfügbar auf [Github](https://github.com/jmcollin78/versatile-thermostat-ui-card)) :

![Card1](https://github.com/jmcollin78/versatile-thermostat-ui-card/raw/master/assets/1.png) ![Card2](https://github.com/jmcollin78/versatile-thermostat-ui-card/raw/master/assets/7.png)

# Was ist neu?
![Neu](images/new-icon.png)

## Release 12.0

- **Die Verfolgung des verknüpften Geräts verlässt den Kern**: Der Schalter `Follow underlying temp change` der `over_climate`-Thermostate und die zugehörige Verfolgungslogik entfallen. Die Funktion übernimmt das Plugin [vtherm_follow_device_changes](https://www.versatile-thermostat.org/de/plugins/#jmcollin78/vtherm_follow_device_changes). Es fügt jedem `over_climate`-Thermostat mit eigenen oder globalen Plugin-Einstellungen einen Schalter hinzu. Die globalen Einstellungen liefern Standardwerte, aber keinen gemeinsamen Schalter.
- **Bestehende Automatisierungen funktionieren weiter**: Das Plugin übernimmt die Entitätskennung des zuvor vom Kern bereitgestellten Schalters, sodass Automatisierungen und Skripte, die ihn verwenden, unverändert bleiben.

## Release 11.0

- **Auto TPI neu geschrieben** (siehe [Auto TPI](documentation/de/feature-autotpi.md)):
  - Kint wird über Aufheizfenster gelernt, die nach der Anstiegsgeschwindigkeit bemessen sind, hin zu einer Zielgeschwindigkeit, die durch die **Aufheizzeit** des Heizkörpers festgelegt wird. Verrauschte Sensoren oder Schritte von 0,1 °C treiben Kint nicht mehr nach unten.
  - Kext wird gelernt, sobald der Raum nahe am Sollwert stabil ist, als gewichteter Mittelwert. Das kontinuierliche Kext behält eine feste Glättung und wird sofort von der Regelung verwendet.
  - Die Konfiguration behält nur die Aufheizzeit und das kontinuierliche Kext. Heizleistung, Bootstrap, Lernart, erweiterte Parameter, Aggressivität und Abkühlzeit entfallen.
  - Früher gelernte Koeffizienten können falsch sein: eine Reparatur fordert eine neue Lernphase an. Die Aktion `auto_tpi_calibrate_capacity` entfällt.
- **TPI-Schwellen**: Die obere und untere Schwelle wirken als Hysterese allein auf die Temperatur und hängen nicht mehr von der Temperatursteigung ab.
- **Funktionen durch Plugins ersetzt**: vier Kernfunktionen werden durch Plugins ersetzt. Die Konfigurationsformulare weisen darauf hin und verweisen auf den Plugin-Katalog; die bestehende Konfiguration funktioniert weiter:
  - Automatisches Starten/Stoppen, durch [vtherm_auto_start_stop](https://www.versatile-thermostat.org/de/plugins/#jmcollin78/vtherm_auto_start_stop),
  - die Erkennung von Heizungsanomalien, durch [vtherm_heating_failure_detection](https://www.versatile-thermostat.org/de/plugins/#jmcollin78/vtherm_heating_failure_detection),
  - Auto-Fan, durch [vtherm_auto_fan_extended](https://www.versatile-thermostat.org/de/plugins/#jmcollin78/vtherm_auto_fan_extended),
  - das Folgen der Temperaturänderungen des zugrunde liegenden Geräts (`Follow underlying temp change`), durch [vtherm_follow_device_changes](https://www.versatile-thermostat.org/de/plugins/#jmcollin78/vtherm_follow_device_changes).
- **Entfernung der ersetzten Funktionen Anfang 2027**: Diese Core-Funktionen verschwinden Anfang 2027. Es ist wichtig, sich darauf vorzubereiten und jetzt auf die Plugins umzusteigen.
- **VTherm Dashboard erscheint**: [VTherm Dashboard](https://www.versatile-thermostat.org/de/plugins/#bontiv/vtherm_dashboard) fügt dem Seitenmenü von Home Assistant eine Seite für Versatile Thermostat hinzu. Sie vereint die Übersicht der gesamten Installation, eine Detailansicht jedes Thermostats und **deren gesamte Konfiguration an einer Stelle**, mit einer Vorschau der Wirkung der Einstellungen vor dem Speichern. Sie zentralisiert außerdem die Konfiguration aller Plugins des Ökosystems. Ihr Ziel ist, den aktuellen Konfigurationsablauf (ConfigFlow) abzulösen.

## Release 10.6

- **Erweiterte LLM/MCP-Diagnosewerkzeuge** (siehe [LLM/MCP-Integration](documentation/de/feature-llm-mcp.md)): Die dem Assistenten bereitgestellten Lesewerte umfassen die zentrale Konfiguration und je _VTherm_ dessen Vererbungsgruppen; die Diagnosen unterscheiden zentrale Einstellungen, effektive Werte, zentralen Modus und Kessel. Weitere Werkzeuge decken die Diagnose eines Thermostats und den Recorder-Verlauf im Nur-Lese-Modus ab.

Der Verlauf der Releases ist [hier](documentation/de/releases.md) verfügbar

# 🍻 Danke für die Biere 🍻
[!["Buy Me A Coffee"](https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png)](https://www.buymeacoffee.com/jmcollin78)

Ein großes Dankeschön an alle meine Biersponsoren für ihre Spenden und Ermutigungen. Das bedeutet mir sehr viel und motiviert mich, weiterzumachen! Wenn Sie durch diese Integration Geld gespart haben, geben Sie mir im Gegenzug ein Bier aus; ich würde mich sehr darüber freuen!

# Native LLM/MCP-Integration

VTher nutzt die native LLM-Plattform von Home Assistant. Die YAML-Einstellung `llm_mode` stellt die speziellen Werkzeuge und Anweisungen für Konversationsagenten und offizielle MCP-Clients (Standard) oder nur für MCP-Clients bereit. Sie kann die Werkzeuge und Anweisungen auch vollständig deaktivieren. Assistenten können die für Assist freigegebenen VTherms auflisten, ihren Zustand lesen und strukturierte Diagnosen anhand der von VTherm gelieferten Meldungen und Gründe abrufen.

MCP-Lesezugriffe zeigen die zentrale Konfiguration und die Vererbung jedes VTherms; Diagnosen unterscheiden zentrale Einstellungen, effektive Werte, zentralen Modus und Heizkesselteilnahme gemäß den Leseberechtigungen.

Auf ausdrücklichen Wunsch können drei Werkzeuge die Solltemperatur, das Preset oder den HVAC-Modus über die standardmäßigen Dienste `climate.*` ändern. Dabei werden Benutzerberechtigungen und Werte geprüft. Diagnoseanfragen bleiben schreibgeschützt; die Option **Read only** des MCP-Servers blendet die Aktionswerkzeuge aus.

Klassische TPI-Koeffizienten lassen sich auch aus 7–14 nutzbaren Tagen Recorder-Verlauf analysieren, mit expliziter Anwendung und zusätzlicher Bestätigung großer Änderungen. Die Analyse unterstützt `over_switch`, `over_valve` und experimentell `over_climate_valve` anhand aufgezeichneter Ventilbefehle als Proxy, nicht als gemessene Wärme. Bei allen unterstützten Typen sind Schätzungen experimentell und vor Anwendung zu überprüfen; sie sind keine validierten optimalen Einstellungen.

Natives adaptives TPI kann explorativ mit Warnungen zu Modellannahmen, Kohärenz und großen prozentualen Änderungen analysiert werden; Schreibzugriffe erfordern klassisches TPI.

Einrichtung, Schutzmechanismen und Beispiele stehen in der [LLM/MCP-Dokumentation](documentation/de/feature-llm-mcp.md).

Für Hilfe bei der Diagnose oder Erklärung einer Situation sowie bei der Suche in der Dokumentation können Sie den [VTherm Assistant](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_assistant) ausprobieren.

Recorder-Verlauf mit Lesezugriff für CSV-Exporte und Diagramme durch den LLM-Client.

# Glossar

  `VTherm`: Versatile Thermostat, wie in diesem Dokument beschrieben

  `TRV`: Thermisches RadiatorVentil (Heizkörperventil), ausgestattet mit einem Ventil. Das Ventil öffnet oder schließt sich, um heißes Wasser durchzulassen.

  `AC`: Klimatisierung (Air Conditioning). Ein AC-Gerät kühlt, statt zu heizen. Die Temperaturen sind umgekehrt: Eco ist wärmer als Comfort, was wiederum wärmer ist als Boost. Die Algorithmen berücksichtigen diese Information.

  `EMA`: Exponentieller gleitender Durchschnitt (Exponential Moving Average). Dient zur Glättung der Temperaturmessungen des Sensors. Er stellt einen gleitenden Durchschnitt der Raumtemperatur dar und wird zur Berechnung der Temperaturkurvensteigung verwendet, die sonst bei den Rohdaten zu instabil wäre.

  `slope`: Die Steigung der Temperaturkurve, gemessen in ° (C oder K)/h. Sie ist positiv, wenn die Temperatur steigt, und negativ, wenn sie sinkt. Diese Steigung wird auf Grundlage der `EMA` brechnet.

  `WP`: Wärmepumpe

  `HA`: Home Assistant

  `underlying`: Das von `VTherm` gesteuerte Gerät

# Dokumentation

Die Dokumentation ist jetzt auf mehrere Seiten aufgeteilt, um das Lesen und Suchen zu erleichtern:
1. [Einleitung](documentation/de/presentation.md)
2. [Installation](documentation/de/installation.md)
3. [Schnellstart](documentation/de/quick-start.md)
4. [Wahl eines VTherm-Typs](documentation/de/creation.md)
5. [Grundlegende Merkmale](documentation/de/base-attributes.md)
6. [Konfiguriere ein VTherm als `switch`](documentation/de/over-switch.md)
7. [Konfiguriere ein VTherm als `climate`](documentation/de/over-climate.md)
8. [Konfiguriere ein VTherm als `valve`](documentation/de/over-valve.md)
9. [Voreinstellungen](documentation/de/feature-presets.md)
10. [Fensterverwaltung](documentation/de/feature-window.md)
11. [Anwesenheitsverwaltung](documentation/de/feature-presence.md)
12. [Bewegungsverwaltung](documentation/de/feature-motion.md)
13. [Energieverwaltung](documentation/de/feature-power.md)
14. [Auto Start und Stop](documentation/de/feature-auto-start-stop.md)
15. [Zentrale Kontrolle aller VTherms](documentation/de/feature-central-mode.md)
16. [Steuerung der Zentralheizung](documentation/de/feature-central-boiler.md)
17. [Weiterführende Aspekte, Sicherheitsmodus](documentation/de/feature-advanced.md)
18. [Erkennung von Heizungsstörungen](documentation/de/feature-heating-failure-detection.md)
19. [Selbstregulierung](documentation/de/self-regulation.md)
20. [Auto-TPI-Lernen](documentation/de/feature-autotpi.md)
21. [Lock / Unlock](documentation/de/feature-lock.md)
22. [Temperatur synchronisieren](documentation/de/feature-sync_device_temp.md)
23. [Zeitsteuerung](documentation/de/feature-timed-preset.md)
24. [Algorithmen](documentation/de/algorithms.md)
25. [Referenzdokumentation](documentation/de/reference.md)
26. [Tuning-Beispiele](documentation/de/tuning-examples.md)
27. [Störungsbeseitigung](documentation/de/troubleshooting.md)
28. [Veröffentlichungshinweise](documentation/de/releases.md)

# Einige Ergebnisse

**Temperaturstabilität um den durch die Voreinstellung konfigurierten Zielwert**:

![image](documentation/en/images/results-1.png)

**Durch die Integration `over_climate` berechnete Ein/Aus-Zyklen**:

![image](documentation/en/images/results-2.png)

**Regelung mit einem `over_switch`**:

![image](documentation/en/images/results-4.png)

**Strenge Regulierung in `over_climate`**:

![image](documentation/en/images/results-over-climate-1.png)

**Regelung mit direkter Ventilsteuerung in `over_climate`**:

![image](documentation/en/images/results-over-climate-2.png)

# Einige Anmerkungen zur Integration
|                                               |                                               |                                               |
| --------------------------------------------- | --------------------------------------------- | --------------------------------------------- |
| ![Kundenmeinung 1](images/testimonials-1.png) | ![Kundenmeinung 2](images/testimonials-2.png) | ![Kundenmeinung 3](images/testimonials-3.png) |
| ![Kundenmeinung 4](images/testimonials-4.png) | ![Kundenmeinung 5](images/testimonials-5.png) | ![Kundenmeinung 6](images/testimonials-6.png) |

# ⭐ Star history

[![Star History Chart](https://star-history.dera.page/svg?repos=jmcollin78/versatile_thermostat&type=Date)](https://star-history.dera.page/#jmcollin78/versatile_thermostat&Date)

Viel Spaß!

# Beiträge sind willkommen!

Wenn Sie einen Beitrag leisten möchten, lesen Sie bitte die [contribution guidelines](CONTRIBUTING-de.md).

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
