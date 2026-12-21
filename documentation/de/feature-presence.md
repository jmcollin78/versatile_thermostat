# Anwesenheits-/Abwesenheitsverwaltung

- [Anwesenheits-/Abwesenheitsverwaltung](#anwesenheits-abwesenheitsverwaltung)
  - [Anwesenheit (oder Abwesenheit) konfigurieren](#anwesenheit-oder-abwesenheit-konfigurieren)

## Anwesenheit (oder Abwesenheit) konfigurieren

Wenn diese Funktion ausgewählt ist, können Sie die voreingestellten Temperaturen des Thermostats abhängig von Anwesenheit oder Abwesenheit anpassen. Die Abwesenheitstemperaturen eines Presets werden verwendet, wenn alle ausgewählten Entitäten Abwesenheit melden. Sobald eine Entität Anwesenheit meldet, gilt wieder die normale Preset-Temperatur. Unbekannte, nicht verfügbare oder fehlende Zustände gelten nicht als bestätigte Abwesenheit. Siehe [Anwesenheitsverwaltung](feature-presets.md).

Um die Präsenz zu konfigurieren, füllen Sie dieses Formular aus:

![image](images/config-presence.png)

Konfigurieren Sie eine oder mehrere **Anwesenheits-Entitäten**, ein Anwesenheits-Template oder beides. Bei Entitäten entsprechen die `person`-Zustände `home`/`not_home` und die Zustände `on`/`off` von `binary_sensor` oder `input_boolean` den Bedeutungen Anwesend/Abwesend. Bei mehreren Entitäten genügt eine anwesende Entität, damit die Liste als Anwesend gilt; Abwesend ist die Liste nur, wenn alle Entitäten Abwesenheit melden.

Die Temperaturen werden in den Entities des Gerätes konfiguriert, das Ihrem _VTherm_ entspricht (Einstellungen/Integration/Versatile Thermostat/das VTherm).

Das Feld `presence_template` nimmt eine vollständige Jinja-Bedingung auf. Boolean `true` oder der Text `true`, `on` oder `home` bedeutet Home; Boolean `false` oder der Text `false`, `off` oder `not_home` bedeutet Away. Bei Text werden Groß-/Kleinschreibung und Leerzeichen am Anfang oder Ende ignoriert. Andere Ergebnisse und Renderfehler bedeuten Unknown. Ein Template kann beispielsweise `zone.home` direkt verwenden:

```jinja
{% set occupants = states('zone.home') %}
{% if occupants in ['unknown', 'unavailable'] %}
  unknown
{% else %}
  {{ occupants | int(0) > 0 }}
{% endif %}
```

Wenn sowohl die Entitätenliste als auch das Template konfiguriert sind, werden sie mit ODER verknüpft: Anwesend aus einer der Quellen bedeutet Anwesend; Abwesend gilt nur, wenn beide Quellen Abwesenheit melden. Ein Template filtert die Entitätenliste nicht. Lassen Sie die Liste leer, wenn das Template eine vollständige Bedingung wie Anwesenheitssensor UND eine von mehreren Personen zu Hause ausdrücken soll. Template-Referenzen werden bei einer Umbenennung der Entity-ID nicht automatisch aktualisiert.

Home-Assistant-Entitäten der Domains `group` und `zone` lassen sich nicht in der Entitätenliste auswählen. Um einen aggregierten Zustand zu verwenden, stellen Sie ihn als binären Template-Sensor bereit, wie unter [Eine Personengruppe als Anwesenheitssensor verwenden](troubleshooting.md#eine-personengruppe-als-anwesenheitssensor-verwenden) beschrieben.

> ![Tip](images/tips.png) _*Hinweise*_
>
> 1. Die Temperaturänderung erfolgt sofort und wird auf dem Bedienfeld angezeigt. Die Berechnung berücksichtigt die neue Solltemperatur bei der nächsten Zyklusberechnung.
> 2. Unbekannte, nicht verfügbare, fehlende oder nicht unterstützte Entitätszustände bestätigen keine Abwesenheit. Wenn keine Entität der Liste Anwesenheit meldet und mindestens eine unsicher ist, ist der Zustand Unbekannt und es werden keine Abwesenheitstemperaturen verwendet.
> 3. Für eine manuelle oder automatisierte Anwesenheitsübersteuerung wählen Sie zusätzlich zu den `person`-Entitäten einen `input_boolean` aus. Bei `on` zählt er als Anwesenheit. Eine Automation kann ihn beispielsweise aktivieren, wenn Sie die Arbeit verlassen, um das Haus vorzuheizen.
> 4. Ein Template-Ergebnis `false`, `off` oder `not_home` bestätigt Abwesenheit. Soll ein unbekannter oder nicht verfügbarer Eingabezustand unsicher bleiben, muss das Template in diesem Fall ausdrücklich `unknown` zurückgeben.