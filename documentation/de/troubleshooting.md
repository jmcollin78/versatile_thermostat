
# Störungsbeseitigung

Für Hilfe bei der Diagnose oder Erklärung einer Situation sowie bei der Suche in der Dokumentation können Sie den [VTherm Assistant](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_assistant) ausprobieren.

- [Störungsbeseitigung](#störungsbeseitigung)
  - [Verwendung eines Heatzy](#verwendung-eines-heatzy)
  - [Verwendung eines Heizkörpers mit Steuerleitung (Nodon SIN-4-FP-21)](#verwendung-eines-heizkörpers-mit-steuerleitung-nodon-sin-4-fp-21)
  - [Verwendung eines Netatmo-Systems](#verwendung-eines-netatmo-systems)
  - [Der Heizkessel funktioniert nicht](#der-heizkessel-funktioniert-nicht)
  - [Nur der erste Heizkörper heizt](#nur-der-erste-heizkörper-heizt)
  - [VTherm-Prozentwert und Ventilöffnungsgrad weichen voneinander ab](#vtherm-prozentwert-und-ventilöffnungsgrad-weichen-voneinander-ab)
    - [Welche Werte sollten verglichen werden?](#welche-werte-sollten-verglichen-werden)
    - [Ventilschwellen verstehen](#ventilschwellen-verstehen)
    - [Die Ursache einer Abweichung finden](#die-ursache-einer-abweichung-finden)
  - [Der Heizkörper heizt, obwohl die Solltemperatur überschritten wird, oder er heizt nicht, wenn die Raumtemperatur deutlich unter dem Sollwert liegt](#der-heizkörper-heizt-obwohl-die-solltemperatur-überschritten-wird-oder-er-heizt-nicht-wenn-die-raumtemperatur-deutlich-unter-dem-sollwert-liegt)
    - [Typ `over_switch` oder `over_valve`](#typ-over_switch-oder-over_valve)
    - [Typ `over_climate`](#typ-over_climate)
  - [Einstellen der Parameter für die Erkennung von offenen Fenstern im Automodus](#einstellen-der-parameter-für-die-erkennung-von-offenen-fenstern-im-automodus)
  - [Warum geht mein Versatile Thermostat in den Sicherheitsmodus?](#warum-geht-mein-versatile-thermostat-in-den-sicherheitsmodus)
    - [Wie wird der Sicherheitsmodus erkannt?](#wie-wird-der-sicherheitsmodus-erkannt)
    - [Wie kann ich benachrichtigt werden, wenn dies geschieht?](#wie-kann-ich-benachrichtigt-werden-wenn-dies-geschieht)
    - [Wie kann man das beheben?](#wie-kann-man-das-beheben)
  - [Eine Personengruppe als Anwesenheitssensor verwenden](#eine-personengruppe-als-anwesenheitssensor-verwenden)
  - [Aktivieren von Versatile Thermostat-Protokollen](#aktivieren-von-versatile-thermostat-protokollen)
    - [Log-Collector verwenden (empfohlene Methode)](#log-collector-verwenden-empfohlene-methode)
    - [Aktivierung von Protokollen in Home Assistant (alte Methode)](#aktivierung-von-protokollen-in-home-assistant-alte-methode)
  - [VTherm verfolgt keine Sollwertänderungen, die direkt am zugehörigen Gerät vorgenommen werden (`over_climate`)](#vtherm-verfolgt-keine-sollwertänderungen-die-direkt-am-zugehörigen-gerät-vorgenommen-werden-over_climate)
  - [VTherm schaltet automatisch in den Modus 'Kühlen' oder 'Heizen' um](#vtherm-schaltet-automatisch-in-den-modus-kühlen-oder-heizen-um)
  - [Erkennung von offenen Fenstern verhindert keine Änderungen der Voreinstellungen](#erkennung-von-offenen-fenstern-verhindert-keine-änderungen-der-voreinstellungen)
    - [Beispiel:](#beispiel)
  - [Fehler Stabilisierung/\_Schwellwert ist eine ungültige Option](#fehler-stabilisierung_schwellwert-ist-eine-ungültige-option)

## Verwendung eines Heatzy

Die Heatzy-Integration stellt eine `climate`-Entity bereit, deren Zustand nicht die aktive Voreinstellung ist. Verwenden Sie sie über einen virtuellen Schalter, wie auf der [Heatzy-Seite](https://www.versatile-thermostat.org/de/devices/heatzy/) des Gerätekatalogs beschrieben.

## Verwendung eines Heizkörpers mit Steuerleitung (Nodon SIN-4-FP-21)

Der Nodon wird nativ von einem _VTherm_ `over_switch` mit angepassten Befehlen unterstützt: siehe die [Seite der Pilotdraht-Module](https://www.versatile-thermostat.org/de/devices/pilot-wire-module/) im Gerätekatalog.

Diese Konfiguration wird nur als Referenz aufbewahrt.


Wie beim Heatzy oben können Sie einen virtuellen Schalter verwenden, der die Voreinstellung Ihres Heizkörpers auf der Grundlage des Ein/Aus-Zustands des VTherm ändert.
Beispiel:

```yaml
- platform: template
  switches:
    chauffage_chb_parents:
      unique_id: chauffage_chb_parents
      friendly_name: Chauffage chambre parents
      value_template: "{{ is_state('select.fp_chb_parents_pilot_wire_mode', 'comfort') }}"
      icon_template: >-
        {% if is_state('select.fp_chb_parents_pilot_wire_mode', 'comfort') %}
          mdi:radiator
        {% elif is_state('select.fp_chb_parents_pilot_wire_mode', 'frost_protection') %}
          mdi:snowflake
        {% else %}
          mdi:radiator-disabled
        {% endif %}
      turn_on:
        service: select.select_option
        target:
          entity_id: select.fp_chb_parents_pilot_wire_mode
        data:
          option: comfort
      turn_off:
        service: select.select_option
        target:
          entity_id: select.fp_chb_parents_pilot_wire_mode
        data:
          option: eco
```

Ein anderes, komplexeres Beispiel ist [hier](https://github.com/jmcollin78/versatile_thermostat/discussions/431#discussioncomment-11393065)

## Verwendung eines Netatmo-Systems

Das System, das auf Netatmo TRVs basiert, funktioniert nicht gut mit _VTherm_. Sie können eine Diskussion über das spezifische Verhalten von Netatmo-Systemen (in Französisch) hier finden: [https://forum.hacf.fr/t/vannes-netatmo-et-vtherm/56063](https://forum.hacf.fr/t/vannes-netatmo-et-vtherm/56063). Die bekannten Einschränkungen sind auch im [Gerätekatalog](https://www.versatile-thermostat.org/de/devices/known-limitations/) beschrieben.

Einige Benutzer haben jedoch _VTherm_ erfolgreich in Netatmo integriert, indem sie einen virtuellen Schalter zwischen _VTherm_ und der Netatmo-Klimaeinheit wie folgt eingebaut haben:

```
TODO
```


## Der Heizkessel funktioniert nicht

Wenn der Heizkessel nicht startet, obwohl ein _VTherm_ Heizleistung anfordert, überprüfen Sie die folgenden drei Punkte:
1. Die Funktion für den Zentralheizkessel ist in der zentralen Konfiguration aktiviert (« Zentralheizung hinzufügen »).
2. In der Hauptkonfiguration jedes _VTherm_, das den Heizkessel steuern soll, ist die Option « Zentraler Heizkessel-Trigger » aktiviert.
3. Prüfen Sie schließlich bei den Entitäten der zentralen Konfiguration, ob der Auslöseschwellwert nach Geräteanzahl (`number.boiler_activation_threshold`) oder Leistung (`number.boiler_power_activation_threshold`) auf einen passenden Wert größer als null eingestellt ist. Es werden nur Geräte von _VTherms_ gezählt, die als Auslöser für den Zentralheizkessel gekennzeichnet sind. Der Heizkessel wird aktiviert, sobald einer der von null verschiedenen Schwellwerte überschritten wird. Siehe [Steuerung der Zentralheizung](feature-central-boiler.md) und [Hauptattribute](base-attributes.md).

Wenn ein Plugin über den Heizkessel entscheidet (siehe [Entscheidung durch ein Plugin](feature-central-boiler.md#entscheidung-durch-ein-plugin)), kann es Aus antworten: Die `NEW EVENT`-Zeilen des Kessels enthalten dann `decided by`.

## Nur der erste Heizkörper heizt

Wenn im Modus `over_switch` mehrere Heizkörper für denselben VTherm konfiguriert sind, wird die Heizung nacheinander ausgelöst, um die Verbrauchsspitzen so gut wie möglich zu glätten.
Dies ist völlig normal und gewollt. Es wird hier beschrieben: [For a thermostat of type ```thermostat_over_switch```](#for-a-thermostat-of-type-thermostat_over_switch)

## VTherm-Prozentwert und Ventilöffnungsgrad weichen voneinander ab

Dieser Abschnitt gilt für `over_valve`-VTherms und `over_climate`-VTherms mit **direkter Ventilsteuerung**. Bei `over_climate` ohne direkte Steuerung regelt das zugehörige `climate` sein Ventil selbst; die hier beschriebenen Ventilschwellen gelten dort nicht.

Eine Abweichung zwischen VTherm-Anforderung, Ventilbefehl, gemeldeter Öffnung und `hvac_action` weist nicht unbedingt auf ein Problem hin: Die Werte beschreiben unterschiedliche Dinge.

### Welche Werte sollten verglichen werden?

Suchen Sie unter **Entwicklerwerkzeuge > Zustände** die `climate`-Entität des VTherm und die konfigurierten zugehörigen Entitäten. Notieren Sie die Werte zum selben Zeitpunkt und prüfen Sie anschließend ihren Verlauf um die Abweichung herum:

| Wert | Bedeutung |
| --- | --- |
| `hvac_mode` | Thermostatmodus (`heat`, `cool`, `off` ...). Er bedeutet allein nicht, dass das Ventil aktiv ist. |
| `on_percent` | Leistungsanforderung des Algorithmus zwischen 0 und 1: `0.4` entspricht 40 %. |
| `valve_open_percent` | Von VTherm nach der Filterung beibehaltener Anforderungswert vor der Umrechnung anhand der Einstellungen jedes Ventils. Er entspricht nicht zwingend der gesendeten oder gemeldeten Öffnung. |
| `last_sent_opening_value` | Letzter für das Ventil gesendeter oder übernommener Öffnungswert. Bei direkter `over_climate`-Steuerung unter `vtherm_over_climate_valve.underlying_valves`, bei `over_valve` mit Ventilsteuerungsparametern unter `vtherm_over_valve.underlying_valves`. |
| Zustand der `number`-Entität für die Öffnung | Von der Geräteintegration an Home Assistant gemeldete Öffnung. Sie garantiert weder die tatsächliche mechanische Position noch den Wasserfluss. Prüfen Sie auch die Attribute `min` und `max`. |
| `hvac_action` | Von VTherm aus den beobachteten Zuständen abgeleitete Aktivität, etwa `heating`, `cooling`, `idle` oder `off`. Sie misst nicht direkt die erzeugte Wärme. |
| `specific_states` | Vergleichen Sie `should_device_be_active` mit `is_device_active` und prüfen Sie `device_actives`, `devices_calling_for_boiler`, `messages`, `hvac_off_reason` und `is_sleeping`. Die Listen zeigen die betroffenen Geräte. |

Prüfen Sie bei `over_climate` mit direkter Steuerung auch den **Modus** und `hvac_action` des jedem Ventil zugeordneten `climate`. Vergleichen Sie bei mehreren Ventilen jede Entität: Die Minimal- und Maximalwerte folgen der Reihenfolge der zugehörigen Geräte, und dieselbe Anforderung kann unterschiedliche Öffnungen ergeben.

### Ventilschwellen verstehen

| Einstellung | Wirkung |
| --- | --- |
| Regelschwelle (`auto_regulation_dpercent`, auch `regulation_threshold`) | Filtert kleine Änderungen der Anforderung; eine neue Anforderung unterhalb der Schwelle wird auf null gesetzt. Bei `over_climate` mit direkter Steuerung erhöht sie außerdem die effektive Öffnungsschwelle, wenn sie über der konfigurierten Schwelle liegt. Der effektive Wert steht in `vtherm_over_climate_valve.valve_regulation.opening_threshold_degree`. |
| Mindestregelungszeitraum (`auto_regulation_period_min`) | Kann eine Änderung der beibehaltenen Anforderung verzögern. Vergleichen Sie `last_calculation_timestamp`; manche erzwungenen Befehle umgehen diese Wartezeit. |
| Öffnungsschwelle (`opening_threshold_degree`, auch `opening_threshold`) | Eine positive Anforderung **unterhalb** dieser Schwelle verwendet die Schließposition. Bei Gleichheit verwendet die Umrechnung den Öffnungsbereich. Die Schwelle bezieht sich auf die Anforderung, nicht unmittelbar auf die beobachtete Öffnung. |
| Maximale Schließung (`max_closing_degree`) | Die Schließposition beträgt `100 - max_closing_degree`: Bei 90 kann eine Öffnung von 10 % auch ohne Anforderung normal sein. |
| Minimale und maximale Öffnung (`min_opening_degrees` und `max_opening_degrees`) | Sie bestimmen den Umrechnungsbereich pro Ventil. Die Umrechnung interpoliert zwischen diesen Grenzen, berücksichtigt zusätzlich die Schließuntergrenze und rundet den Wert; sie addiert nicht einfach ein Minimum oder begrenzt nur das Maximum. Auch die Grenzen der Entität können wirken. |

Beispiel: Bei einem Ventil mit effektiver Öffnungsschwelle 5 %, Minimum 0 %, Maximum 100 % und maximaler Schließung 100 % ergibt eine beibehaltene Anforderung von 12 % einen Öffnungsbefehl von etwa 7 %. Bei gleicher Begrenzung und einer Schwelle von 0 % wären es 12 %. Eine Regelschwelle von 0 kann die Abweichung verringern, aber auch die Zahl der Befehle erhöhen: Berücksichtigen Sie Ihr Gerät, bevor Sie Einstellungen ändern.

Ein weiteres Beispiel: Bei `max_closing_degree` von 80 beträgt die Untergrenze 20 %. Eine Anforderung unterhalb der Schwelle kann daher eine Öffnung von 20 % ergeben, obwohl das Ventil als inaktiv gilt. Auch genau an der Öffnungsschwelle kann der Befehl auf dieser Untergrenze bleiben, wenn die Umrechnung sie nicht überschreitet.

### Die Ursache einer Abweichung finden

1. **Berechnete Anforderung und `valve_open_percent` unterscheiden sich**: Prüfen Sie Regelschwelle, Regelungszeitraum und Zeitpunkt der letzten Regelung. Eine kleine Änderung kann gefiltert und ein Befehl verzögert werden. Prüfen Sie auch Leistungsgrenzen sowie Sicherheitsmodi oder Einschränkungen in `specific_states.messages`.
2. **`valve_open_percent` und Befehl unterscheiden sich**: Prüfen Sie die **effektive** Öffnungsschwelle, maximale Schließung, minimale und maximale Öffnung des betreffenden Ventils sowie `min` und `max` seiner Entität. Die Abweichung kann das normale Ergebnis der Umrechnung sein. Ein Plugin kann bei direkter Steuerung einen Ventilbefehl auch ändern oder übernehmen.
3. **Befehl und Zustand der Öffnungsentität unterscheiden sich**: Prüfen Sie, ob die richtige Entität konfiguriert ist und weder `unknown` noch `unavailable` meldet. Prüfen Sie den Verlauf und geben Sie dem Gerät Zeit, den Befehl zu empfangen und zu melden. Prüfen Sie auch die Kommunikation, auf die Entität wirkende Automationen oder Plugins und die Protokolle der Geräteintegration. Ein passender `number`-Zustand beweist keine mechanische Bewegung.
4. **Das Ventil ist offen, aber `hvac_action` ist `idle` oder `off`**: Vergleichen Sie die gemeldete Öffnung mit `100 - max_closing_degree`. Bei diesem Wert oder darunter gilt das Ventil als inaktiv, auch wenn es nicht bei 0 % steht. Bei `over_valve` kann das Minimum der Entität diese Aktivitätsgrenze erhöhen. Prüfen Sie auch Modus, `is_sleeping` und bei direkter Steuerung den Modus des zugeordneten `climate`. Im Schlafmodus kann VTherm eine Öffnung anfordern und dennoch `off` anzeigen; auch während der Ventilkalibrierung bei direkter Steuerung wird `off` angezeigt.
5. **`hvac_action` ist `heating` oder `cooling`, aber die Anforderung erscheint gering oder null**: Die Aktivität hängt von der **gemeldeten** Öffnung ab, nicht nur von der aktuellen Anforderung. Ein Schließbefehl kann ausstehen oder nicht angewendet worden sein. Vergleichen Sie die Werte im Verlauf. Bei direkter Steuerung kann sich auch `hvac_action` des zugehörigen `climate` von VTherm unterscheiden, das die gemeldete Öffnung und den `climate`-Modus berücksichtigt; manche Geräte bestimmen ihre Aktivität anhand ihrer internen Temperatur.
6. **Das Ventil ist aktiv, aber der zentrale Heizkessel startet nicht**: Beobachtete Aktivität und Kesselanforderung sind verschieden. Bei direkter Steuerung erfordert eine Kesselanforderung unter anderem den VTherm-Modus `heat` oder `cool`, eine positive berechnete Anforderung, ein aktives Ventil und ein zugeordnetes `climate`, das nicht bekanntermaßen `off` ist. Vergleichen Sie `device_actives` und `devices_calling_for_boiler` und prüfen Sie anschließend VTherms Beteiligung und die Kesselschwellen im [Heizkesselabschnitt](#der-heizkessel-funktioniert-nicht).
7. **Werte bleiben widersprüchlich oder nicht verfügbar**: Prüfen Sie `is_ready`, `not_initialized_entities` und `unavailable_underlying_entities` in den VTherm-Attributen. Notieren Sie VTherm-Typ, Einstellungen, Werte und Zeitpunkte und [laden Sie die Protokolle](feature-logs-collector.md) für den betroffenen Zeitraum herunter. Entfernen Sie persönliche Informationen vor dem Teilen.

Einzelheiten zur Konfiguration: [`over_valve`](over-valve.md#steuerung-der-ventilöffnung) und [direkte Ventilsteuerung](self-regulation.md#selbstregulierung-bei-direkter-ventilkontrolle).

## Der Heizkörper heizt, obwohl die Solltemperatur überschritten wird, oder er heizt nicht, wenn die Raumtemperatur deutlich unter dem Sollwert liegt

### Typ `over_switch` oder `over_valve`
Prüfen Sie bei `over_switch` oder `over_valve` die gemessenen Temperaturen, die berechnete Anforderung und die Algorithmenparameter. Siehe bei TPI den [TPI-Algorithmus](algorithms.md) zur Optimierung. Prüfen Sie bei Ventilen auch [Abweichungen zwischen Anforderung und Öffnung](#vtherm-prozentwert-und-ventilöffnungsgrad-weichen-voneinander-ab).

### Typ `over_climate`
Prüfen Sie bei direkter Ventilsteuerung zuerst [Abweichungen zwischen Anforderung und Öffnung](#vtherm-prozentwert-und-ventilöffnungsgrad-weichen-voneinander-ab).

Ohne direkte Ventilsteuerung regelt das zugehörige `climate` selbst anhand des von VTherm gesendeten Sollwerts. Heizt der Heizkörper über den Sollwert hinaus, prüfen Sie die interne Temperaturmessung des Geräts: Sie kann von der Raumtemperatur abweichen, besonders wenn der Sensor nahe am Heizelement liegt.

Beispiele von Diskussionen zu diesen Themen: [#348](https://github.com/jmcollin78/versatile_thermostat/issues/348), [#316](https://github.com/jmcollin78/versatile_thermostat/issues/316), [#312](https://github.com/jmcollin78/versatile_thermostat/discussions/312), [#278](https://github.com/jmcollin78/versatile_thermostat/discussions/278)

Um dieses Problem zu lösen, ist VTherm mit einer Funktion namens Selbstregulierung ausgestattet, die es ihm ermöglicht, den an das zugehörige Gerät gesendeten Sollwert anzupassen, bis der Sollwert erreicht ist. Diese Funktion kompensiert die Verzerrung der internen Temperatursensoren. Wenn die Verzerrung erheblich ist, sollte auch die Regelung erheblich sein. Zur Konfiguration, siehe [Selfregulierung](self-regulation.md).

## Einstellen der Parameter für die Erkennung von offenen Fenstern im Automodus

Wenn Sie die automatische Fensteröffnungserkennung nicht konfigurieren können (siehe [auto](feature-window.md#auto-mode)), können Sie versuchen, die Parameter des Temperaturglättungsalgorithmus zu ändern.
Die automatische Erkennung des offenen Fensters basiert auf der Berechnung der Temperatursteigung. Um Artefakte zu vermeiden, die durch einen ungenauen Temperatursensor verursacht werden, wird diese Steigung anhand einer mit einem Algorithmus namens Exponential Moving Average (EMA) geglätteten Temperatur berechnet.
Dieser Algorithmus hat 3 Parameter:
1. `lifecycle_sec`: die Dauer in Sekunden, die für die Glättung berücksichtigt wird. Je höher dieser Wert ist, desto glatter wird die Temperatur, aber auch die Erkennungsverzögerung nimmt zu.
2. `max_alpha`: Wenn zwei Temperaturmesswerte zeitlich weit auseinander liegen, wird der zweite Messwert viel stärker gewichtet. Dieser Parameter begrenzt das Gewicht eines Messwerts, der weit nach dem vorhergehenden liegt. Dieser Wert muss zwischen 0 und 1 liegen. Je niedriger er ist, desto weniger weit entfernte Messwerte werden berücksichtigt. Der Standardwert ist 0,5, was bedeutet, dass ein neuer Temperaturmesswert nie mehr als die Hälfte des gleitenden Durchschnitts wiegt.
3. `precision`: Die Anzahl der Nachkommastellen, die für die Berechnung des gleitenden Durchschnitts beibehalten werden.

Um diese Parameter zu ändern, müssen Sie die Datei `configuration.yaml` ändern und den folgenden Abschnitt hinzufügen (die folgenden Werte sind die Standardwerte):

```yaml
versatile_thermostat:
  short_ema_params:
    max_alpha: 0.5
    halflife_sec: 300
    precision: 2
```

Diese Parameter sind empfindlich und ziemlich schwierig zu justieren. Bitte verwenden Sie sie nur, wenn Sie wissen, was Sie tun, und wenn Ihre Temperaturmesswerte nicht bereits geglättet sind.

## Warum geht mein Versatile Thermostat in den Sicherheitsmodus?

Der Sicherheitsmodus ist für die VTherm-Typen `over_switch`, `over_valve` sowie `over_climate` mit direkter Ventilsteuerung oder Synchronisierung der Gerätetemperatur verfügbar. Er tritt ein, wenn eines der beiden Thermometer (Raum- oder Außentemperatur) länger als `safety_delay_min` Minuten keinen Wert gesendet hat (und bei proportionalen Typen die Heizleistung mindestens `safety_min_on_percent` betrug). Bei synchronisierten `over_climate`-Thermostaten stoppt der Sicherheitsmodus das Senden veralteter Temperaturwerte an das Gerät, bis wieder ein aktueller Messwert eingeht. Siehe [Sicherheitsmodus](feature-advanced.md#safety-mode)

Da sich der Algorithmus auf Temperaturmessungen stützt, besteht, wenn diese nicht mehr vom VTherm empfangen werden, die Gefahr einer Überhitzung und eines Brandes. Um dies zu verhindern, wird die Heizung auf den Parameter `safety_default_on_percent` begrenzt, wenn die oben genannten Bedingungen erkannt werden. Dieser Wert sollte daher einigermaßen niedrig sein (10 % ist ein guter Wert). Er trägt dazu bei, einen Brand zu vermeiden und verhindert gleichzeitig, dass der Heizkörper vollständig abgeschaltet wird (Gefahr des Einfrierens). Bei `over_climate`-Thermostaten mit direkter Ventilregelung wird die Ventilöffnung ebenfalls auf `safety_default_on_percent` begrenzt (oder abgeschaltet, wenn der Wert 0 % beträgt); bei `over_climate`-Thermostaten mit Temperatursynchronisation sendet VTherm keine veralteten Temperaturwerte mehr und übermittelt die unregulierte Zieltemperatur, bis ein neuer Messwert eintrifft (oder schaltet ab, wenn `safety_default_on_percent` 0 % beträgt).

Alle diese Parameter werden auf der letzten Seite der VTherm-Konfiguration konfiguriert: "Erweiterte Einstellungen".

### Wie wird der Sicherheitsmodus erkannt?
Das erste Symptom ist eine ungewöhnlich niedrige Temperatur mit einer kurzen und gleichmäßigen Aufheizzeit während jedes Zyklus.
Beispiel:

[Sicherheitsmodus](images/security-mode-symptome1.png)

Wenn Sie die [Versatile Thermostat UI Card](https://www.versatile-thermostat.org/de/plugins/#jmcollin78/versatile-thermostat-ui-card) installiert haben, wird das betroffene VTherm wie folgt angezeigt:

[Sicherheitsmodus UI Card](images/security-mode-symptome2.png)

Sie können auch die Attribute von VTherm auf die Daten der letzten empfangenen Werte überprüfen. **Die Attribute sind in den Developer Tools / States verfügbar**.

Beispiel:

```yaml
safety_state: true
last_temperature_datetime: "2023-12-06T18:43:28.346010+01:00"
last_ext_temperature_datetime: "2023-12-06T13:04:35.164367+01:00"
last_update_datetime: "2023-12-06T18:43:28.351103+01:00"
...
safety_delay_min: 60
```

Das können wir sehen:
1. Das VTherm befindet sich tatsächlich im Sicherheitsmodus (`safety_state: true`),
2. Die aktuelle Zeit ist der 12.06.2023 um 18:43:28 (`last_update_datetime: „2023-12-06T18:43:28.351103+01:00“`),
3. Der letzte Empfangszeitpunkt der Raumtemperatur ist der 12.06.2023 um 18:43:28 (`last_temperature_datetime: „2023-12-06T18:43:28.346010+01:00“`), sie ist also aktuell,
4. Der letzte Empfangszeitpunkt der Außentemperatur ist der 12.06.2023 um 13:04:35 (`last_ext_temperature_datetime: „2023-12-06T13:04:35.164367+01:00“`). Die Außentemperatur ist mehr als 5 Stunden zu spät, was den Sicherheitsmodus auslöst, da der Schwellenwert auf 60 Minuten eingestellt ist (`safety_delay_min: 60`).

### Wie kann ich benachrichtigt werden, wenn dies geschieht?
Das VTherm sendet ein Ereignis, sobald dies geschieht, und erneut am Ende des Sicherheitsalarms. Sie können diese Ereignisse in einer Automatisierung erfassen und eine Benachrichtigung senden, ein Licht blinken lassen, eine Sirene auslösen, usw. Das bleibt Ihnen überlassen.

Zur Behandlung von Ereignissen, die von VTherm erzeugt werden, siehe [Events](#events).

### Wie kann man das beheben?
Das hängt von der Ursache des Problems ab:
1. Wenn ein Sensor defekt ist, sollte er repariert werden (Batterien ersetzen oder austauschen, die Wetterintegration, die die Außentemperatur liefert, überprüfen usw.),
2. Wenn der Parameter `safety_delay_min` zu klein ist, kann er viele Fehlalarme erzeugen. Ein korrekter Wert liegt bei etwa 60 Minuten, insbesondere wenn Sie batteriebetriebene Temperatursensoren haben. Siehe [meine Einstellungen](tuning-examples.md#batteriebetriebener-temperatursensor),
3. Einige Temperatursensoren senden keine Messungen, wenn sich die Temperatur nicht geändert hat. Wenn also die Temperatur lange Zeit sehr stabil bleibt, kann der Sicherheitsmodus ausgelöst werden. Dies ist kein großes Problem, da er deaktiviert wird, sobald das VTherm eine neue Temperatur empfängt. Bei einigen Thermometern (z. B. TuYA oder Zigbee) können Sie eine maximale Verzögerung zwischen zwei Messungen erzwingen. Die maximale Verzögerung sollte auf einen Wert gesetzt werden, der kleiner ist als `safety_delay_min`,
4. Sobald die Temperatur wieder empfangen wird, schaltet sich der Sicherheitsmodus aus, und die vorherigen Werte für Voreinstellung, Zieltemperatur und Modus werden wiederhergestellt.
5. Wenn der externe Temperatursensor defekt ist, können Sie die Auslösung des Sicherheitsmodus deaktivieren, da er nur minimale Auswirkungen auf die Ergebnisse hat. Siehe dazu [hier](feature-advanced.md#safety-mode).

## Eine Personengruppe als Anwesenheitssensor verwenden

Leider werden Personengruppen nicht als Präsenzmelder erkannt. Daher können Sie sie nicht direkt in VTherm verwenden.
Eine Abhilfe besteht darin, eine binäre Sensorvorlage mit dem folgenden Code zu erstellen:

Datei `template.yaml`:

```yaml
- binary_sensor:
    - name: maison_occupee
      unique_id: maison_occupee
      state: "{{is_state('person.person1', 'home') or is_state('person.person2', 'home') or is_state('input_boolean.force_presence', 'on')}}"
      device_class: occupancy
```

In diesem Beispiel ist die Verwendung eines `input_boolean` namens `force_presence` zu beachten, das den Sensor auf `True` setzt und damit jedes VTherm, das ihn verwendet, zu einer aktiven Anwesenheit zwingt. Dies kann z.B. verwendet werden, um ein Vorheizen des Hauses auszulösen, wenn man die Arbeit verlässt oder wenn eine unbekannte Person in HA anwesend ist.

Datei `configuration.yaml`:

```yaml
...
template: !include templates.yaml
...
```

## Aktivieren von Versatile Thermostat-Protokollen

### Log-Collector verwenden (empfohlene Methode)

Um Versatile Thermostat-Protokolle zu sammeln und zu analysieren, **wird es dringend empfohlen, die integrierte Log-Download-Funktion** (log-collector) zu verwenden. Diese Methode:
- ✅ Erfasst Protokolle **unabhängig von der in Home Assistant konfigurierten Stufe**
- ✅ Beeinträchtigt die Home Assistant-Leistung nicht
- ✅ Ermöglicht Filterung nach Zeitraum, Thermostat und Schweregrad
- ✅ Bietet eine leicht zu analysierende herunterladbare Datei

Siehe die vollständige Dokumentation: [Frühere Protokolle herunterladen - Diagnose und Fehlerbehebung](feature-logs-collector.md)

Die heruntergeladene Datei kann anschließend im [Log-Analyser](https://www.versatile-thermostat.org/de/debugger/) der Website geöffnet werden, um den Ablauf zu visualisieren. Wenn Sie ein Issue eröffnen, können Sie auch einen aus dem Analyser exportierten Ausschnitt anhängen, der auf den Zeitraum des Problems eingegrenzt ist.

### Aktivierung von Protokollen in Home Assistant (alte Methode)

Wenn Sie einen erweiterten Debugging-Modus benötigen, können Sie Protokolle auf Home Assistant-Ebene aktivieren, indem Sie die `logger.yaml`-Datei bearbeiten:

```yaml
logger:
  default: warning
  logs:
    custom_components.versatile_thermostat: debug
```

Sie müssen die YAML-Konfiguration neu laden (Entwicklertools / YAML / Alle YAML-Konfiguration neu laden) oder den Home Assistant neu starten, damit diese Änderung wirksam wird.

⚠️ **Warnung**: Im Debug-Modus ist Versatile Thermostat sehr ausführlich und kann Home Assistant verlangsamen oder die Festplatte überlasten. Dieser Ansatz wird nur für erweitertes Debugging über einen kurzen Zeitraum empfohlen. **Bevorzugen Sie den log-collector in allen normalen Fällen.**

Die so erhaltene Datei `home-assistant.log` kann ebenfalls im [Log-Analyser](https://www.versatile-thermostat.org/de/debugger/) geöffnet werden.

## VTherm verfolgt keine Sollwertänderungen, die direkt am zugehörigen Gerät vorgenommen werden (`over_climate`)

Dieses Verhalten ist nicht Teil des _VTherm_-Kerns. Es wird vom Plugin [`vtherm_follow_device_changes`](https://www.versatile-thermostat.org/de/plugins/#jmcollin78/vtherm_follow_device_changes) bereitgestellt, das Sollwertänderungen des zugehörigen Geräts auf den Thermostat überträgt.

## VTherm schaltet automatisch in den Modus 'Kühlen' oder 'Heizen' um

Einige reversible Wärmepumpen verfügen über Modi, mit denen die Wärmepumpe entscheiden kann, ob sie heizen oder kühlen soll. Diese Modi sind je nach Marke als 'Auto' oder 'Heat_cool' gekennzeichnet. Diese beiden Modi sollten nicht mit _VTherm_ verwendet werden, da die Algorithmen von _VTherm_ explizit wissen müssen, ob sich das System im Heiz- oder Kühlmodus befindet, was in diesen Modi nicht der Fall ist.

Sie sollten nur die folgenden Modi verwenden: `Heizen`, `Kühlen`, `Aus`, oder optional `Lüfter` (obwohl `Lüfter` bei _VTherm_ keinen praktischen Nutzen hat).

## Erkennung von offenen Fenstern verhindert keine Änderungen der Voreinstellungen

In der Tat werden voreingestellte Änderungen berücksichtigt, während ein Fenster geöffnet ist, und dies ist das erwartete Verhalten.
Wenn der Aktionsmodus auf _Ausschalten_ oder _Nur Lüfter_ eingestellt ist, werden die voreingestellte Änderung und die Anpassung der Solltemperatur sofort übernommen. Da das Gerät entweder ausgeschaltet ist oder sich im reinen Lüfterbetrieb befindet, besteht keine Gefahr der Aufheizung des Außenbereichs. Wenn der Gerätemodus auf Heizen oder Kühlen umschaltet, werden die Voreinstellung und die Temperatur übernommen und verwendet.

Wenn der Aktionsmodus auf _Frostschutz_ oder _Eco_ eingestellt ist, wird die voreingestellte Temperatur angewendet, **aber die Voreinstellung selbst bleibt unverändert**. Auf diese Weise kann die Voreinstellung bei geöffnetem Fenster geändert werden, ohne die Solltemperatur zu verändern, die wie im Aktionsmodus programmiert bleibt.

### Beispiel:
1. **Initial state**: Fenster geschlossen, Aktionsmodus auf _Frostschutz_ eingestellt, Voreinstellung auf Komfort und Solltemperatur auf 19°C.
2. **Window opens and system waits**: Die Voreinstellung bleibt auf Komfort, **aber die Solltemperatur wechselt auf 10°C** (Frostschutz). Dieser Zustand kann inkonsistent erscheinen, weil die angezeigte Voreinstellung nicht mit der angewendeten Solltemperatur übereinstimmt.
3. **Änderung der Voreinstellung zu Boost** (durch den Benutzer oder den Scheduler): Die Voreinstellung wechselt zu Boost, aber die Solltemperatur bleibt bei 10°C (Frostschutz). Dieser Zustand kann auch inkonsistent erscheinen.
4. **Fenster wird geschlossen**: Die Voreinstellung bleibt auf Boost, und die Solltemperatur ändert sich auf 21°C (Boost). Die Inkonsistenz verschwindet, und die Änderung der Voreinstellung durch den Benutzer wird korrekt übernommen.

## Fehler Stabilisierung/_Schwellwert ist eine ungültige Option

Dieser Fehler trat nach einem Upgrade von Version 8.6.0 (und älter) auf Version 8.6.1 (oder höher) bei Benutzern auf, die die Selbstregulierungsfunktion im Expertenmodus nutzen.
In diesem Modus gab es eine Einstellung namens `stabilization_threshold`, die in die Datei `configuration.yaml` geschrieben werden musste. Diese Einstellung wird seit vielen Jahren nicht mehr verwendet und wurde entfernt.
Diese muss aus der `configuration.yaml` entfernen werden.
