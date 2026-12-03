# Quelques compléments indispensables

De nombreux compléments pour _VTherm_ (cartes pour les tableaux de bord, planificateurs, algorithmes, aides pour les équipements...) sont listés dans le [catalogue des plugins](https://www.versatile-thermostat.org/en/plugins/) du site, avec leur niveau de certification. Cette page en présente quelques exemples d'utilisation.

- [Quelques compléments indispensables](#quelques-compléments-indispensables)
  - [VTherm Dashboard (quasiment indispensable)](#vtherm-dashboard-quasiment-indispensable)
  - [Holm Climate Card (recommandé)](#holm-climate-card-recommandé)
  - [Versatile Thermostat UI Card](#versatile-thermostat-ui-card)
  - [Un planificateur graphique (recommandé)](#un-planificateur-graphique-recommandé)
  - [Courbes de régulattion avec Plotly](#courbes-de-régulattion-avec-plotly)
  - [Les notification avec l'AappDaemon NOTIFIER](#les-notification-avec-laappdaemon-notifier)
  - [Une très belle carte (merci @Jeffodilo)](#une-très-belle-carte-merci-jeffodilo)
  - [Température intérieure ressentie et effet "Froid humide" (merci à @nicola-spreafico)](#température-intérieure-ressentie-et-effet-froid-humide-merci-à-nicola-spreafico)
  - [Une intégration complémentaire pour anticiper les changements de consigne (merci à @RastaChaum)](#une-intégration-complémentaire-pour-anticiper-les-changements-de-consigne-merci-à-rastachaum)


## VTherm Dashboard (quasiment indispensable)

[VTherm Dashboard](https://www.versatile-thermostat.org/fr/plugins/#bontiv/vtherm_dashboard) ajoute une page Versatile Thermostat au menu latéral de Home Assistant. Elle réunit au même endroit ce qui est sinon dispersé entre les entités, leurs attributs et les écrans de configuration.

Ses apports :

- **Une vue d'ensemble du logement** : mode central, nombre de thermostats en chauffe, au repos, éteints ou indisponibles, alertes, chaudière centrale et puissance qui lui est demandée.
- **Tous les thermostats d'un coup d'œil** : liste par étage, par pièce ou par nom. Chaque thermostat s'ouvre sur une vue détaillée : température et consigne, mode et action, alertes, part de chauffe et cycle, vanne, pré-réglage, sécurité, verrouillage, équipements sous-jacents, énergie...
- **Toute la configuration, avec un aperçu de son effet** : chaque section de la configuration de _VTherm_ a sa propre page. Les modifications restent dans un brouillon jusqu'à l'enregistrement, et une section en configuration centrale affiche ses valeurs avec un lien pour les modifier. Un panneau montre ce que ferait _VTherm_ avec ces réglages (part de chauffe maintenant, ou un rejeu des dernières 24 heures ou des 7 derniers jours) avant d'enregistrer quoi que ce soit.
- **La centralisation de la configuration de tous les plugins** : VTherm Dashboard permet de configurer au même endroit les thermostats et les plugins de l'écosystème _VTherm_, au lieu de passer par chaque écran de configuration séparé.

VTherm Dashboard est **quasiment obligatoire** : l'idée est qu'il remplace à terme le parcours de configuration (ConfigFlow) actuel. La configuration se fait dans le tableau de bord, avec cet aperçu de l'effet des réglages, plutôt que dans les assistants successifs de Home Assistant.

## Holm Climate Card (recommandé)

La [Holm Climate Card](https://www.versatile-thermostat.org/en/plugins/#kaaribou/climate-card-holm) est une carte de tableau de bord compatible avec _VTherm_.

L'[intégration SmartPI](https://www.versatile-thermostat.org/en/plugins/#kipk/vtherm_smartpi) est également répertoriée dans le catalogue des plugins.

## Versatile Thermostat UI Card
Une carte spéciale pour le Versatile Thermostat a été développée (sur la base du Better Thermostat). Elle est dispo ici [Versatile Thermostat UI Card](https://github.com/jmcollin78/versatile-thermostat-ui-card) et propose une vision moderne de tous les status du VTherm :

![image](https://github.com/jmcollin78/versatile-thermostat-ui-card/blob/master/assets/1.png?raw=true)

D'autres cartes compatibles avec _VTherm_, comme Equinox, sont listées dans le [catalogue des plugins](https://www.versatile-thermostat.org/fr/plugins/?family=interface).

Une carte compatible avec _VTherm_, comme celle-ci, est nécessaire pour utiliser le mode sommeil (dormant, `Zzz`) : la carte thermostat par défaut de Home Assistant liste `sleep` dans `hvac_modes` mais ne peut pas le sélectionner.

## Un planificateur graphique (recommandé)

Pour programmer vos _VTherm_ sur la semaine, le complément recommandé est le [planificateur graphique](https://www.versatile-thermostat.org/en/plugins/#armellarcier/ha-chauffage) (projet indépendant). Il permet de créer plusieurs programmations hebdomadaires (Normal, Télétravail, Vacances...) avec une carte Lovelace visuelle où l'on fait glisser les plages horaires. Une consigne modifiée à la main devient temporaire, puis le thermostat revient à sa programmation.

## Courbes de régulattion avec Plotly
Vous pouvez obtenir des courbes comme celles de l'exemple présenté à la fin de cette section avec une sorte de configuration de graphique Plotly uniquement en utilisant les attributs personnalisés du thermostat décrits [ici](reference.md#attributs-personnalisés) :

Remplacez les valeurs entre [[ ]] par les votres.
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

Exemple de courbes obtenues avec Plotly :

![image](images/plotly-curves.png)

Pour explorer l'historique de n'importe quelle entité et de ses attributs sans configurer de carte, vous pouvez aussi utiliser [HA Entity Explorer](https://www.versatile-thermostat.org/fr/plugins/#KipK/ha_entity_explorer).

L'[analyseur de logs](https://www.versatile-thermostat.org/fr/debugger/) du site trace aussi les températures, modes et presets d'un _VTherm_ à partir d'un fichier de log, sans aucune configuration dans Home Assistant (cf. [collecteur de logs](feature-logs-collector.md)).

## Les notification avec l'AappDaemon NOTIFIER
Cette automatisation utilise l'excellente App Daemon nommée NOTIFIER développée par Horizon Domotique que vous trouverez en démonstration [ici](https://www.youtube.com/watch?v=chJylIK0ASo&ab_channel=HorizonDomotique) et le code est [ici](https://github.com/jlpouffier/home-assistant-config/blob/master/appdaemon/apps/notifier.py). Elle permet de notifier les utilisateurs du logement lorsqu'un des évènements touchant à la sécurité survient sur un des Versatile Thermostats.

C'est un excellent exemple de l'utilisation des notifications décrites ici [Evènement](reference.md#evènements).

<details>

```yaml
alias: Surveillance Mode Sécurité chauffage
description: Envoi une notification si un thermostat passe en mode sécurité ou power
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
                trigger.event.data.type }} délestage car la puissance max est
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

## Une très belle carte (merci @Jeffodilo)

@Jeffodilo a réalisé et partagé le code d'une très belle carte adaptée au TRV :

![carte Jeffodilo](images/card-trv-jeffodilo.png)

Cette carte n’utilise pas card_mod, elle utilise les cartes custom assez courante suivantes
On garde une partie de l’interface UI, sauf pour l’horizontale de la 2ème ligne
- custom:vertical-stack-in-card
- custom:stack-in-card
- custom:mini-graph-card
- custom:mushroom-template-card
- custom:button-card

L'original est ici (En Français): [forum HACF](https://forum.hacf.fr/t/carte-mise-en-forme-vanne-avec-thermostant-versatile/56132)

Evidemment, vous devez l'adapter à votre code.

Le code:

<details>

```yaml
type: vertical-stack
cards:
  - type: heading
    icon: mdi:bed-double
    heading: Parents
    heading_style: title
  - type: custom:vertical-stack-in-card
    cards:
      - type: custom:mini-graph-card
        entities:
          - entity: sensor.sonde_parents_temperature
            name: Température
            state_adaptive_color: true
          - entity: climate.valve_parents
            name: Temp
            attribute: current_temperature
            unit: °C
            state_adaptive_color: true
            show_graph: false
            show_state: true
        hour24: true
        hours_to_show: 24
        points_per_hour: 2
        font_size: 50
        show:
          name: false
          icon: false
          legend: false
          labels: true
          extrema: false
        color_thresholds:
          - color: "#33ccff"
            value: 19
          - color: "#00ffff"
            value: 19.5
          - color: "#33ffcc"
            value: 20
          - color: "#00ff99"
            value: 20.5
          - color: "#ffff99"
            value: 21
          - color: "#ffff33"
            value: 21.5
          - color: "#ff9933"
            value: 22
          - color: "#cc6633"
            value: 24
          - color: "#ff6000"
            value: 26
      - type: custom:stack-in-card
        mode: horizontal
        cards:
          - type: custom:mushroom-template-card
            secondary: ""
            layout: horizontal
            tap_action:
              action: more-info
            entity: sensor.sonde_parents_temperature
            fill_container: false
            multiline_secondary: false
            primary: >-
              {% if is_state_attr('climate.versatile_parents','hvac_action',
              'idle') %}
               🗜️ {{ states('number.valve_parents_valve_opening_degree', with_unit=True,)}} |🔋{{ states('sensor.valve_parents_battery') }} % | Inactif
              {% elif  is_state_attr('climate.versatile_parents','hvac_action',
              'heating') %}
               🗜️ {{ states('number.valve_parents_valve_opening_degree', with_unit=True,)}} |🔋{{ states('sensor.valve_parents_battery') }} % | Chauffe
              {% else %} 🗜️ {{
              states('number.valve_parents_valve_opening_degree',
              with_unit=True,)}} | 🔋{{ states('sensor.valve_parents_battery')
              }} % | Off {% endif %}
            icon: ""
          - type: horizontal-stack
            cards:
              - type: custom:button-card
                name: Conf.
                entity: climate.versatile_parents
                show_state: false
                show_icon: true
                show_name: false
                icon: mdi:fire
                size: 80%
                styles:
                  icon:
                    - color: |
                        [[[
                          if (states['climate.versatile_parents']) {
                          if (states['climate.versatile_parents'].attributes.preset_mode == 'comfort')
                            return 'darkorange';
                          else
                            return 'white'; }
                        ]]]
                  name:
                    - color: white
                    - font-size: 60%
                  card:
                    - height: 40px
                    - width: 30px
                tap_action:
                  action: perform-action
                  perform_action: climate.set_preset_mode
                  target:
                    entity_id:
                      - climate.versatile_parents
                  data:
                    preset_mode: comfort
              - type: custom:button-card
                name: Eco
                entity: climate.versatile_parents
                show_state: false
                show_icon: true
                show_name: false
                icon: mdi:leaf
                size: 80%
                styles:
                  icon:
                    - color: |
                        [[[
                          if (states['climate.versatile_parents']) {
                          if (states['climate.versatile_parents'].attributes.preset_mode == 'eco')
                            return 'lightgreen';
                          else
                            return 'white'; }
                        ]]]
                  name:
                    - color: white
                    - font-size: 60%
                  card:
                    - height: 40px
                    - width: 30px
                tap_action:
                  action: perform-action
                  perform_action: climate.set_preset_mode
                  target:
                    entity_id:
                      - climate.versatile_parents
                  data:
                    preset_mode: eco
              - type: custom:button-card
                name: Manu
                entity: climate.versatile_parents
                show_state: false
                show_icon: true
                show_name: false
                icon: mdi:hand-back-left
                size: 80%
                styles:
                  icon:
                    - color: |
                        [[[
                          if (states['climate.versatile_parents']) {
                          if (states['climate.versatile_parents'].attributes.preset_mode == 'none')
                            return 'indianred';
                          else
                            return 'white'; }
                        ]]]
                  name:
                    - color: white
                    - font-size: 60%
                  card:
                    - height: 40px
                    - width: 30px
                tap_action:
                  action: perform-action
                  perform_action: climate.set_preset_mode
                  target:
                    entity_id:
                      - climate.versatile_parents
                  data:
                    preset_mode: none
              - type: custom:button-card
                name: Abs.
                entity: climate.versatile_parents
                show_state: false
                show_icon: true
                show_name: false
                icon: mdi:snowflake
                size: 80%
                styles:
                  icon:
                    - color: |
                        [[[
                          if (states['climate.versatile_parents']) {
                          if (states['climate.versatile_parents'].attributes.preset_mode == 'frost')
                            return 'skyblue';
                          else
                            return 'white'; }
                        ]]]
                  name:
                    - color: white
                    - font-size: 60%
                  card:
                    - height: 40px
                    - width: 30px
                tap_action:
                  action: perform-action
                  perform_action: climate.set_preset_mode
                  target:
                    entity_id:
                      - climate.versatile_parents
                  data:
                    preset_mode: frost
              - type: custom:button-card
                name: Boost
                entity: climate.versatile_parents
                show_state: false
                show_icon: true
                show_name: false
                icon: mdi:rocket-launch
                size: 80%
                styles:
                  icon:
                    - color: |
                        [[[
                          if (states['climate.versatile_parents']) {
                          if (states['climate.versatile_parents'].attributes.preset_mode == 'boost')
                            return 'red';
                          else
                            return 'white'; }
                        ]]]
                  name:
                    - color: white
                    - font-size: 60%
                  card:
                    - height: 40px
                    - width: 30px
                tap_action:
                  action: perform-action
                  perform_action: climate.set_preset_mode
                  target:
                    entity_id:
                      - climate.versatile_parents
                  data:
                    preset_mode: boost
      - type: custom:mushroom-climate-card
        entity: climate.versatile_parents
        show_temperature_control: true
        hvac_modes: []
        tap_action:
          action: more-info
        primary_info: state
        icon: mdi:radiator
        secondary_info: last-updated
        fill_container: false
        layout: horizontal
```
</details>

## Température intérieure ressentie et effet "Froid humide" (merci à @nicola-spreafico)
Un article brillant pour ajouter une fonctionnalité nommée "Température ressentie" ou "Froid humide". Vous pouvez forcer la température cible à une valeur plus élevée en fonction des conditions météorologiques comme l'humidité ou le vent.
L'article est disponible [ici](https://github.com/jmcollin78/versatile_thermostat/discussions/1211)

## Une intégration complémentaire pour anticiper les changements de consigne (merci à @RastaChaum)
Cette intégration (en béta au 23/11/2025) propose d'anticiper les changements de consigne de votre Scheduler pour que la température consigne soit atteinte à l'heure du changement du Scheduler. Elle apprend le comportement de votre VTherm (temps de montée en température, vitesse et temps de montée en température) et applique un algorithme prédictif permettant d'anticiper le changement du Scheduler.
La démarche est très intéressante et offre un bon complément au _VTherm_.

Elle est [ici](https://github.com/RastaChaum/Intelligent-Heating-Pilot)
