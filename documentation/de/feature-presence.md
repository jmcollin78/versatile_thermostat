# Anwesenheits-/Abwesenheitsverwaltung

- [Anwesenheits-/Abwesenheitsverwaltung](#anwesenheits-abwesenheitsverwaltung)
  - [Anwesenheit (oder Abwesenheit) konfigurieren](#anwesenheit-oder-abwesenheit-konfigurieren)

## Anwesenheit (oder Abwesenheit) konfigurieren

Wenn diese Funktion ausgewählt ist, können Sie die voreingestellten Temperaturen des Thermostats abhängig von Anwesenheit oder Abwesenheit anpassen. Die Abwesenheitstemperaturen eines Presets werden verwendet, wenn alle ausgewählten Entitäten Abwesenheit melden. Sobald eine Entität Anwesenheit meldet, gilt wieder die normale Preset-Temperatur. Unbekannte, nicht verfügbare oder fehlende Zustände gelten nicht als bestätigte Abwesenheit. Siehe [Anwesenheitsverwaltung](feature-presets.md).

Um die Präsenz zu konfigurieren, füllen Sie dieses Formular aus:

![image](images/config-presence.png)

Konfigurieren Sie eine oder mehrere **Anwesenheits-Entitäten**. `on` oder `home` bedeutet anwesend; `off` oder `not_home` bedeutet abwesend. Bei mehreren Entitäten reicht es aus, wenn eine Anwesenheit meldet, damit der Haushalt als anwesend gilt.

Die Temperaturen werden in den Entities des Gerätes konfiguriert, das Ihrem _VTherm_ entspricht (Einstellungen/Integration/Versatile Thermostat/das VTherm).

Einzelne `person`-Entitäten lassen sich direkt auswählen, um mehrere Haushaltsmitglieder zusammenzufassen; dafür ist keine Vorlage erforderlich. Home-Assistant-Entitäten der Domains `group` und `zone` lassen sich nicht direkt auswählen. Um einen aggregierten Zustand wie `zone.home` zu verwenden, stellen Sie ihn als binären Template-Sensor bereit, wie unter [Eine Personengruppe als Anwesenheitssensor verwenden](troubleshooting.md#eine-personengruppe-als-anwesenheitssensor-verwenden) beschrieben.

> ![Tip](images/tips.png) _*Hinweise*_
>
> 1. Die Temperaturänderung erfolgt sofort und wird auf dem Bedienfeld angezeigt. Die Berechnung berücksichtigt die neue Solltemperatur bei der nächsten Zyklusberechnung.
> 2. Sie können mehrere einzelne `person`-Entitäten auswählen. Abwesend ist der Thermostat nur, wenn alle ausgewählten Entitäten `not_home` oder `off` melden. Meldet keine Entität Anwesenheit und ist mindestens ein Zustand unbekannt oder nicht verfügbar, werden keine Abwesenheitstemperaturen verwendet.
> 3. Für eine manuelle oder automatisierte Anwesenheitsübersteuerung wählen Sie zusätzlich zu den `person`-Entitäten einen `input_boolean` aus. Bei `on` zählt er als Anwesenheit. Eine Automation kann ihn beispielsweise aktivieren, wenn Sie die Arbeit verlassen, um das Haus vorzuheizen.