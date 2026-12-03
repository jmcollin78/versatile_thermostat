# Některé důležité doplňky

Další doplňky pro _VTherm_ najdete v [katalogu pluginů](https://www.versatile-thermostat.org/en/plugins/).

- [Některé důležité doplňky](#některé-důležité-doplňky)
  - [VTherm Dashboard (téměř povinný)](#vtherm-dashboard-téměř-povinný)
  - [Holm Climate Card (doporučeno)](#holm-climate-card-doporučeno)
  - [Karta Versatile Thermostat UI](#karta-versatile-thermostat-ui)
  - [Grafický plánovač](#grafický-plánovač)
  - [Regulační křivky s Plotly pro doladění vašeho termostatu](#regulační-křivky-s-plotly-pro-doladění-vašeho-termostatu)
  - [Oznámení událostí s AppDaemon NOTIFIER](#oznámení-událostí-s-appdaemon-notifier)

## VTherm Dashboard (téměř povinný)

[VTherm Dashboard](https://www.versatile-thermostat.org/en/plugins/#bontiv/vtherm_dashboard) přidává do postranního menu Home Assistant stránku Versatile Thermostat. Soustřeďuje na jedno místo to, co je jinak rozptýleno mezi entitami, jejich atributy a obrazovkami konfigurace.

Co přináší:

- **Přehled celé domácnosti**: centrální režim, počet termostatů topících, v klidu, vypnutých nebo nedostupných, upozornění, centrální kotel a výkon, který je od něj požadován.
- **Všechny termostaty na jednom místě**: seznam podle podlaží, podle místnosti nebo podle názvu. Každý termostat otevře detailní pohled: teplota a žádaná hodnota, režim a akce, upozornění, podíl topení a cyklus, ventil, předvolba, bezpečnost, zámek, podřízená zařízení, energie...
- **Celá konfigurace s náhledem jejího účinku**: každá část konfigurace _VTherm_ má vlastní stránku. Změny zůstávají v konceptu, dokud je neuložíte, a část používající centrální konfiguraci zobrazuje její hodnoty s odkazem pro jejich změnu. Panel ukazuje, co by _VTherm_ s těmito nastaveními udělal (podíl topení nyní nebo přehrání posledních 24 hodin či 7 dnů), než se cokoli uloží.
- **Centralizovaná konfigurace všech pluginů**: VTherm Dashboard umožňuje konfigurovat termostaty a pluginy ekosystému _VTherm_ na stejném místě, místo procházení každé samostatné obrazovky konfigurace.

VTherm Dashboard je **téměř povinný**: záměrem je, aby nahradil současný konfigurační postup (ConfigFlow). Konfigurace probíhá v dashboardu, s tímto náhledem účinku nastavení, namísto postupných průvodců Home Assistant.

## Holm Climate Card (doporučeno)

[Holm Climate Card](https://www.versatile-thermostat.org/en/plugins/#kaaribou/climate-card-holm) je karta dashboardu kompatibilní s _VTherm_.

Integrace [SmartPI](https://www.versatile-thermostat.org/en/plugins/#kipk/vtherm_smartpi) je také uvedena v katalogu pluginů.

## Karta Versatile Thermostat UI
Vyhrazená karta pro Versatile Thermostat byla vyvinuta (založená na Better Thermostat). Je k dispozici zde: [Versatile Thermostat UI Card](https://github.com/jmcollin78/versatile-thermostat-ui-card) a nabízí moderní pohled na všechny stavy VTherm:

![image](https://github.com/jmcollin78/versatile-thermostat-ui-card/blob/master/assets/1.png?raw=true)

Karta kompatibilní s _VTherm_, jako je tato, je nutná pro použití režimu spánku (`Zzz`): výchozí karta termostatu (climate) Home Assistant `sleep` sice v `hvac_modes` uvádí, ale nelze jej vybrat.

## Grafický plánovač

[Grafický plánovač ha-chauffage](https://www.versatile-thermostat.org/en/plugins/#armellarcier/ha-chauffage) umožňuje vytvářet týdenní plány pro _VTherm_ pomocí vizuální karty Lovelace.

## Regulační křivky s Plotly pro doladění vašeho termostatu
Můžete získat křivku podobnou té ukázané v [některé výsledky](#some-results) pomocí konfigurace grafu Plotly využitím vlastních atributů termostatu popsaných [zde](#custom-attributes):

Nahraďte hodnoty mezi `[[ ]]` vašimi vlastními.
<details>

```yaml
- type: custom:plotly-graph
  entities:
    - entity: '[[climate]]'
      attribute: temperature
      yaxis: y1
      name: Consigne
    - entity: '[[climate]]'
      attribute: current_temperature
      yaxis: y1
      name: T°
    - entity: '[[climate]]'
      attribute: ema_temp
      yaxis: y1
      name: Ema
    - entity: '[[climate]]'
      attribute: on_percent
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

Příklad křivek získaných s Plotly:

![image](images/plotly-curves.png)

## Oznámení událostí s AppDaemon NOTIFIER
Tato automatizace využívá vynikající aplikaci AppDaemon s názvem NOTIFIER, vyvinutou Horizon Domotique, demonstrovanou [zde](https://www.youtube.com/watch?v=chJylIK0ASo&ab_channel=HorizonDomotique), a kód je k dispozici [zde](https://github.com/jlpouffier/home-assistant-config/blob/master/appdaemon/apps/notifier.py). Umožňuje uživatelům být upozorněni na bezpečnostní události probíhající na jakémkoli Versatile Thermostatu.

Toto je skvělý příklad použití oznámení popsaných zde: [notification](#notifications).
<details>

```yaml
alias: Surveillance Mode Sécurité chauffage
description: Envoi une notification si un thermostat passe en mode sécurité ou power
trigger:
  - platform: event
    event_type: versatile_thermostat_security_event
    id: versatile_thermostat_security_event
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
            id: versatile_thermostat_security_event
        sequence:
          - event: NOTIFIER
            event_data:
              action: send_to_jmc
              title: >-
                Radiateur {{ trigger.event.data.name }} - {{
                trigger.event.data.type }} Sécurité
              message: >-
                Le radiateur {{ trigger.event.data.name }} est passé en {{
                trigger.event.data.type }} sécurité car le thermomètre ne répond
                plus.\n{{ trigger.event.data }}
              callback:
                - title: Stopper chauffage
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
                Radiateur {{ trigger.event.data.name }} - {{
                trigger.event.data.type }} Délestage
              message: >-
                Le radiateur {{ trigger.event.data.name }} est passé en {{
                trigger.event.data.type }} délestage car la puissance max je
                dépassée.\n{{ trigger.event.data }}
              callback:
                - title: Stopper chauffage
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
                Le thermomètre du radiateur {{ trigger.event.data.name }} ne
                répond plus
              message: >-
                Le thermomètre du radiateur {{ trigger.event.data.name }} ne
                répond plus depuis longtemps.\n{{ trigger.event.data }}
              image_url: /media/local/thermometre-alerte.jpg
              click_url: /lovelace-chauffage/4
              icon: mdi:radiator-disabled
              tag: radiateur_thermometre_alerte
              persistent: true
mode: queued
max: 30
```
</details>
