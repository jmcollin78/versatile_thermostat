# Steuerung der Zentralheizung

- [Steuerung der Zentralheizung](#steuerung-der-zentralheizung)
  - [Prinzip](#prinzip)
    - [Berechnung der Wirkleistung](#berechnung-der-wirkleistung)
  - [Konfiguration](#konfiguration)
    - [Wie findet man die richtige Maßnahme?](#wie-findet-man-die-richtige-maßnahme)
  - [Entscheidung durch ein Plugin](#entscheidung-durch-ein-plugin)
  - [Ereignisse](#ereignisse)
  - [Warnhinweis](#warnhinweis)

Es besteht die Möglichkeit, einen Zentralheizungskessel zu steuern. Sobald es möglich ist, diesen Kessel über Home Assistant zu starten oder zu stoppen, kann Versatile Thermostat ihn direkt entsprechend dem Status bestimmter _VTherm_ steuern. Wenn genügend _VTherm_ Heizung anfordern, wird der Kessel nach einer bestimmten, einstellbaren Verzögerungszeit eingeschaltet.

## Prinzip
Grundlegend funktioniert das so:
1. Eine neue Entität des Typs `binary_sensor` mit dem Standardnamen `binary_sensor.central_configuration_central_boiler` wird hinzugefügt.
2. In der Konfiguration des _VTherms_ wird festgelegt, ob das _VTherm_ den Heizkessel steuern soll. In einer heterogenen Installation müssen einige _VTherms_ den Kessel steuern, andere hingegen nicht. Daher muss in jeder _VTherm_-Konfiguration angeben werden, ob es den Heizkessel steuert oder nicht. Jedem _VTherm_, der den Heizkessel steuert, kannen eine Leistung zuordnen werden.
3. Der `binary_sensor.central_configuration_central_boiler` überwacht Statusänderungen der _VTherm_-Geräte, die als Kesselsteuerung gekennzeichnet sind.
4. Sobald die Anzahl der vom _VTherm_ gesteuerten Geräte, die eine Heizung anfordern (d. h. deren `hvac_action` auf `Heizen` wechselt), oder die Gesamtleistung einen konfigurierbaren Schwellwert überschreitet, wechselt der `binary_sensor.central_configuration_central_boiler` auf ein (`on`), und **wenn ein Aktivierungsdienst konfiguriert wurde, wird dieser Dienst aufgerufen**.
5. Wenn keiner der beiden von null verschiedenen Schwellwerte mehr erreicht wird, wechselt der `binary_sensor.central_configuration_central_boiler` zu aus (`off`), und **wenn ein Deaktivierungsdienst konfiguriert wurde, wird dieser Dienst aufgerufen**.
6. Sie haben Zugriff auf vier Entitäten:
   - Eine vom Typ `number` mit dem Namen `number.boiler_activation_threshold` gibt den Auslöseschwellwert an. Dieser Schwellwert bezieht sich auf die Anzahl der Geräte (Heizkörper), die Heizleistung benötigen, und nicht auf die Anzahl der _VTherm_, die Heizleistung anfordern.
   - Eine vom Typ `sensor` mit dem Namen `sensor.nb_device_active_for_boiler`, die die Anzahl der Geräte angibt, die Heizleistung benötigen. Beispielsweise setzt ein _VTherm_ mit 4 Ventilen, von denen 3 Heizleistung anfordern, diesen Sensor 3. Es werden nur die Geräte von _VTherms_ gezählt, die zfür die Steuerung des Zentralheizkessels gekennzeichnet sind.
   - Ein Sensor vom Typ `number` mit dem Namen `number.boiler_power_activation_threshold`, der den Schwellenwert für die Auslösung der Leistung angibt. Wenn die Gesamtleistung, durch die von den Heizkessel steuernden _Vtherms_ überschritten wird, wird der Heizkessel gestartet.
  - Eine vom Typ `sensor` mit dem Namen `sensor.total_power_active_for_boiler`, die die zuletzt berechnete Gesamtleistung angibt.

Der Heizkessel wird aktiviert, sobald einer der beiden Schwellwerte erreicht oder überschritten wird: entweder der Schwellwert für die Anzahl aktiver untergeordneter Geräte **oder** der Schwellwert für die angeforderte Leistung. Es gilt eine logische ODER-Verknüpfung. Ein Schwellwert von null deaktiviert das entsprechende Kriterium.

> **Hinweis zum Schwellwert für die Anzahl aktiver untergeordneter Geräte:** Bei `over_climate`-Thermostaten, auch mit direkter Ventilregelung, zählt die Anzahl der Geräte in `devices_calling_for_boiler`, nicht die Anzahl in `device_actives`. Ein sollwertgeregeltes Klimagerät muss in einem zulässigen Thermostatmodus eine thermische Aktion melden. Bei direkter Ventilregelung muss VTherm im Modus HEAT oder COOL sein; außerdem sind ein positiver berechneter Bedarf und ein aktives Ventil erforderlich, das einem nicht ausgeschalteten Klimagerät zugeordnet ist. Im Schlafmodus und während der Rekalibrierung ist es nicht berechtigt. Andere Thermostattypen behalten ihre bisherige Zählung aktiver Geräte bei.

> **Hinweis zum Leistungsschwellwert:** Bei `over_climate` wird die vollständige `mean_cycle_power` zum Kesselbedarf addiert, wenn `devices_calling_for_boiler` nicht leer ist, andernfalls null. Dieser Filter ändert nicht den angezeigten Wert von `mean_cycle_power`. Eine angezeigte Leistung von 300 W trägt beispielsweise ohne anforderndes Gerät 0 W und bei mindestens einem anfordernden Gerät die vollen 300 W bei; sie wird nicht auf die Geräte aufgeteilt. Bei anderen TPI-basierten Thermostattypen kann die angeforderte Leistung ungleich null bleiben, obwohl die Ventile aufgrund ihrer Öffnungsschwellwerte nicht als aktiv gelten.

Der Zugriff auf Informationen zur Steuerung und Regulierung des Heizkessels ist jederzeit gegeben.

Alle diese Entities sind dem zentralen Konfigurationsdienst zugeordnet:

![Kesselsteuer-Entities](images/entitites-central-boiler.png)

In diesem Beispiel:
1. Der Heizkessel ist ausgeschaltet.
2. Er schaltet sich ein, wenn 3 Geräte aktiv sind oder wenn die Gesamtleistungsaufnahme 500 beträgt.
3. Die Anzahl der aktiven Geräte beträgt 1.
4. Die Gesamtleistungsaufnahme beträgt 230.

### Berechnung der Wirkleistung
Die Berechnung der Wirkleistung hängt vom Typ des _VTherm_ ab:
1. Bei TPI-basierten _VTherm_ außer `over_climate` entspricht die aktive Leistung [der für das Gerät konfigurierten Leistung](base-attributes.md#auswahl-der-grundlegenden-attribute) multipliziert mit `on_percent` des TPI-Algorithmus. Sie variiert daher mit der angeforderten Heizleistung. Leistungen haben keine Einheit; verwenden Sie für alle _VTherm_ dieselbe Einheit.
2. Bei `over_climate` ist der Kesselbeitrag entweder vollständig oder null: Er entspricht der gesamten `mean_cycle_power`, wenn mindestens ein untergeordnetes Gerät in `devices_calling_for_boiler` steht, andernfalls null. Dieser Filter betrifft nur den Beitrag zum Kesselsensor, nicht den angezeigten Wert von `mean_cycle_power`.

## Konfiguration
Um diese Funktion zu konfigurieren, wird eine zentrale Konfiguration (siehe [Konfiguration](#konfiguration)) benötigt, durch setzen von 'Zentralheizung hinzufügen' wird es aktiviert:

![Zentralheizung hinzufügen](images/config-central-boiler-1.png)

Auf der nächsten Seite können Sie die Aktionen (z. B. Dienste) konfigurieren, die beim Ein- und Ausschalten des Heizkessels aufgerufen werden sollen:

![Hinzufügen einer Zentralheizung](images/config-central-boiler-2.png)

Der erste Parameter gibt eine Verzögerung in Sekunden vor der Heizkesselaktivierung an. Der Standardwert ist 0, sodass der Heizkessel sofort startet, sobald ein Schwellenwert überschritten wird. Wenn Beispielsweise die Ventile Zeit zum Öffnen benötigen, sollte ein positiver Wert in Sekunden angegeben werden. Bei einigen Ventilen für Fußbodenheizungen kann das Öffnen mehrere Minuten dauern, und es kann schädlich sein, die Kesselpumpe zu aktivieren, bevor die Ventile geöffnet sind.

Der zweite Parameter entspricht der **Keep-Alive-Verzögerung** in Sekunden. Mit diesem Parameter können Sie den Kesselaktivierungsbefehl regelmäßig erneut senden, um sicherzustellen, dass der Kessel eingeschaltet bleibt. Wenn ein Kesselbefehl beispielsweise nicht ordnungsgemäß empfangen wird oder sich der Kessel von selbst ausschaltet, wird derselbe Befehl in regelmäßigen Abständen erneut gesendet. Der Standardwert ist 0, d. h. Keep-Alive ist deaktiviert. Wenn Sie diese Funktion aktivieren möchten, stellen Sie einen positiven Wert in Sekunden ein (zum Beispiel 60, um den Befehl jede Minute erneut zu senden). Dieser Parameter ist optional und kann auf 0 gesetzt werden, wenn Sie ihn nicht benötigen.

Die Aktionen (ehemals Dienste) werden folgendermaßen konfiguriert:
1. Das allgemeine Format ist `entity_id/service_id[/attribute:value]` (wobei `/attribute:value` optional ist).
2. `entity_id` ist der Name der Entity, die den Kessel steuert, in der Form `domain.entity_name`. Zum Beispiel: `switch.heizungsanlage` für einen Kessel, der von einem Schalter gesteuert wird, oder `climate.heizungsanlage` für einen Kessel, der von einem Thermostat gesteuert wird, oder jede andere Entity, die eine Kesselsteuerung erlaubt (es gibt keine Einschränkung). Sie können auch Eingänge (`Helfer`) wie `input_boolean` oder `input_number` umschalten.
3. `service_id` ist der Name des aufzurufenden Dienstes in der Form `domain.service_name`. Beispielsweise: `switch.turn_on`, `switch.turn_off`, `climate.set_temperature`, `climate.set_hvac_mode` sind gültige Beispiele.
4. Einige Dienste benötigen einen Parameter. Dies könnte der 'HVAC-Modus' für `climate.set_hvac_mode` oder die Zieltemperatur für `climate.set_temperature` sein. Dieser Parameter sollte im Format `Attribut:Wert` am Ende des Strings konfiguriert werden.

Beispiele (zur Anpassung an Ihre Gegebenheiten):
- `climate.heizungsanlage/climate.set_hvac_mode/hvac_mode:heat`: um den Kesselthermostat im Heizbetrieb einzuschalten.
- `climate.heizungsanlage/climate.set_hvac_mode/hvac_mode:off`: zum Ausschalten des Kesselthermostats.
- `switch.pumpe_heizungsanlage/switch.turn_on`: zum Einschalten des Schalters, der die Kesselpumpe steuert.
- `switch.pumpe_heizungsanlage/switch.turn_off`: zum Ausschalten des Schalters, der die Kesselpumpe steuert.
- ...

### Ein Template für den Wert verwenden
Der Wert (der Teil nach `Attribut:`) kann ein Home-Assistant-Template sein. Das Template wird bei jedem Senden des Befehls ausgewertet: beim Einschalten, beim Ausschalten und bei jedem Keep-Alive. Der Wert darf `/` und `:` enthalten.

Beispiel für einen Kessel, der von einem Raumregler gesteuert wird, dessen Sollwert relativ zu seiner eigenen gemessenen Temperatur ist:
- Aktivierung: `climate.thermostat_hc1/climate.set_temperature/temperature:{{ state_attr('climate.thermostat_hc1', 'current_temperature') | float(20) + 1 }}`
- Deaktivierung: `climate.thermostat_hc1/climate.set_temperature/temperature:{{ state_attr('climate.thermostat_hc1', 'current_temperature') | float(20) - 2 }}`

> **Tipp**
> Verwenden Sie `float(Standardwert)`, damit das Template nie fehlschlägt, und aktivieren Sie Keep-Alive, damit der Sollwert der gemessenen Temperatur folgt. Kann ein Template nicht ausgewertet werden, wird der Befehl übersprungen und ein Fehler protokolliert. Ein Template, das sich nicht kompilieren lässt, wird bei der Validierung der Konfiguration abgelehnt.

### Wie findet man die richtige Maßnahme?
Um den richtige Auslöser zu finden, gehen Sie am besten zu "Entwicklertools / Dienste" und suchen Sie nach der aufzurufenden Aktion, der zu steuernden Entität und allen erforderlichen Parametern.
Klicken Sie auf 'Dienst aufrufen'. Wenn sich Ihr Kessel einschaltet, haben Sie die richtige Konfiguration. Wechseln Sie dann in den YAML-Modus und kopieren Sie die Parameter.

Beispiel:

Unter "Entwicklertools / Aktionen":

![Servicekonfiguration](images/dev-tools-turnon-boiler-1.png)

Im YAML-Mmode:

![Servicekonfiguration](images/dev-tools-turnon-boiler-2.png)

Der zu konfigurierende Dienst wird dann sein: `climate.sonoff/climate.set_hvac_mode/hvac_mode:heat` (bitte das Entfernen der Leerzeichen in `hvac_mode:heat` beachten).

Machen Sie das Gleiche für den ausgeschalteten Dienst, und schon sind Sie startklar.

## Entscheidung durch ein Plugin

Ein Plugin, das auf dem Paket [`vtherm_api`](https://github.com/jmcollin78/vtherm_api) aufbaut, kann anstelle der beiden Schwellenwerte entscheiden, ob der Kessel heizt. Abgesehen vom wie oben konfigurierten Zentralheizkessel mit seiner Aktivierungs- oder Deaktivierungsaktion ist in _VTherm_ dafür nichts zu konfigurieren: Das Plugin registriert sich selbst, und nur ein Plugin kann das tun. Solange es registriert ist:

1. fragt _VTherm_ bei jeder Entscheidung das Plugin, ob der Kessel heizen soll. Das Plugin antwortet mit Ein oder Aus oder überlässt die Entscheidung den Schwellenwerten,
2. ruft _VTherm_ weiterhin die Aktionen zum Aktivieren und Deaktivieren auf, wendet die Aktivierungsverzögerung und das Keep-Alive an, aktualisiert `binary_sensor.central_configuration_central_boiler` und sendet die unten beschriebenen [Ereignisse](#ereignisse): Nur wer entscheidet, ändert sich,
3. entscheiden die Schwellenwerte wieder, sobald das Plugin ihnen die Entscheidung überlässt, fehlschlägt oder entfernt wird. Das Ausschalten hat keine Verzögerung: Ein Neuladen des Plugins kann den Kessel daher aus- und wieder einschalten,
4. wird das Plugin nicht gefragt, solange die zentrale Konfiguration nicht geladen ist (zum Beispiel während sie neu geladen wird), und der Kessel behält seinen Zustand. Wird der Zentralheizkessel in der zentralen Konfiguration deaktiviert, bleibt der Kessel in diesem Zustand, und ein konfiguriertes Keep-Alive sendet seinen letzten Befehl weiter, bis der Zentralheizkessel wieder aktiviert wird oder Home Assistant neu startet,
5. enthält in den Logs die Zeile `NEW EVENT`, die eine Aktivierung oder Deaktivierung ankündigt, `decided by` gefolgt vom Modul- und Klassennamen des Entscheiders des Plugins, wenn die Antwort des Plugins angewendet wurde.

_VTherm_ fügt der Entscheidung des Plugins keine eigene Regel hinzu; zum Beispiel prüft es nicht, ob ein Heizkörper Wärme anfordert. Halten Sie die Schwellenwerte auf Werten, die für sich allein sicher sind: Sie übernehmen, sobald das Plugin nicht entscheidet. Die Plugins sind im [Plugin-Katalog](https://www.versatile-thermostat.org/de/plugins/) der Website aufgeführt.

## Ereignisse

Bei jedem erfolgreichen Ein- und Ausschalten des Heizkessels, wird von Versatile Thermostat ein Ereignis gesendet. Dieses kann von einer Automatisierung erfasst werden, um eine Änderung zu melden.
Die Ereignisse sehen so aus:

Ein Einschalt-Ereignis:
```yaml
event_type: versatile_thermostat_central_boiler_event
data:
  central_boiler: true
  entity_id: binary_sensor.central_configuration_central_boiler
  name: Central boiler
  state_attributes: null
origin: LOCAL
time_fired: "2024-01-14T11:33:52.342026+00:00"
context:
  id: 01HM3VZRJP3WYYWPNSDAFARW1T
  parent_id: null
  user_id: null
```

Ein Ausschalt-Ereignis:
```yaml
event_type: versatile_thermostat_central_boiler_event
data:
  central_boiler: false
  entity_id: binary_sensor.central_configuration_central_boiler
  name: Zentralheizung
  state_attributes: null
origin: LOCAL
time_fired: "2024-01-14T11:43:52.342026+00:00"
context:
  id: 01HM3VZRJP3WYYWPNSDAFBRW1T
  parent_id: null
  user_id: null
```

## Warnhinweis

> ![Tipp](images/tips.png) _*Hinweise*_
>
> Die Steuerung einer Zentralheizungsanlage durch Software oder Hausautomation kann deren ordnungsgemäßen Betrieb gefährden. Vergewissern Sie sich vor der Nutzung dieser Funktionen, dass Ihr Heizkessel über geeignete Sicherheitsvorrichtungen verfügt und dass diese korrekt funktionieren. Wenn Sie beispielsweise einen Heizkessel bzw. dessen Pumpe, bei geschlossenen Ventilen einschalten, kann ein Überdruck entstehen.
