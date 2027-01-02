
# Dépannages

Pour vous aider à diagnostiquer ou expliquer une situation, ou à rechercher dans la documentation, essayez le [VTherm Assistant](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_assistant).

- [Dépannages](#dépannages)
  - [Utilisation d'un Heatzy](#utilisation-dun-heatzy)
  - [Utilisation d'un radiateur avec un fil pilote (Nodon SIN-4-FP-21)](#utilisation-dun-radiateur-avec-un-fil-pilote-nodon-sin-4-fp-21)
  - [Utilisation d'un système Netatmo](#utilisation-dun-système-netatmo)
  - [La chaudière centrale ne fonctionne pas](#la-chaudière-centrale-ne-fonctionne-pas)
  - [Seul le premier radiateur chauffe](#seul-le-premier-radiateur-chauffe)
  - [Le pourcentage VTherm et le degré d'ouverture de la vanne diffèrent](#le-pourcentage-vtherm-et-le-degré-douverture-de-la-vanne-diffèrent)
    - [Quelles valeurs comparer ?](#quelles-valeurs-comparer-)
    - [Comprendre les seuils de la vanne](#comprendre-les-seuils-de-la-vanne)
    - [Rechercher la cause d'un écart](#rechercher-la-cause-dun-écart)
  - [Le radiateur chauffe alors que la température de consigne est dépassée ou ne chauffe pas alors que la température de la pièce est bien en-dessous de la consigne](#le-radiateur-chauffe-alors-que-la-température-de-consigne-est-dépassée-ou-ne-chauffe-pas-alors-que-la-température-de-la-pièce-est-bien-en-dessous-de-la-consigne)
    - [Type `over_switch` ou `over_valve`](#type-over_switch-ou-over_valve)
    - [Type `over_climate`](#type-over_climate)
  - [Régler les paramètres de détection d'ouverture de fenêtre en mode auto](#régler-les-paramètres-de-détection-douverture-de-fenêtre-en-mode-auto)
  - [Pourquoi mon Versatile Thermostat se met en Securite ?](#pourquoi-mon-versatile-thermostat-se-met-en-securite-)
    - [Comment détecter le mode sécurité ?](#comment-détecter-le-mode-sécurité-)
    - [Comment être averti lorsque cela se produit ?](#comment-être-averti-lorsque-cela-se-produit-)
    - [Comment réparer ?](#comment-réparer-)
  - [Utilisation d'un groupe de personnes comme capteur de présence](#utilisation-dun-groupe-de-personnes-comme-capteur-de-présence)
  - [Activer les logs du Versatile Thermostat](#activer-les-logs-du-versatile-thermostat)
    - [Utiliser le log-collector (méthode recommandée)](#utiliser-le-log-collector-méthode-recommandée)
    - [Activer les logs dans Home Assistant (ancienne méthode)](#activer-les-logs-dans-home-assistant-ancienne-méthode)
  - [VTherm ne suit pas les changements de consigne faits directement depuis le sous-jacents (`over_climate`)](#vtherm-ne-suit-pas-les-changements-de-consigne-faits-directement-depuis-le-sous-jacents-over_climate)
  - [VTherm passe tout seul en mode 'clim' ou en mode 'chauffage'](#vtherm-passe-tout-seul-en-mode-clim-ou-en-mode-chauffage)
  - [La détection de fenêtre ouverte n'empêche pas le changement de preset](#la-détection-de-fenêtre-ouverte-nempêche-pas-le-changement-de-preset)
  - [Erreur stabilization\_threshold is an invalid option](#erreur-stabilization_threshold-is-an-invalid-option)


## Utilisation d'un Heatzy

L'intégration Heatzy expose une entité `climate` dont l'état n'est pas le preset actif. Utilisez-la à travers un interrupteur virtuel, comme décrit sur la [page Heatzy](https://www.versatile-thermostat.org/fr/devices/heatzy/) du catalogue des matériels.

## Utilisation d'un radiateur avec un fil pilote (Nodon SIN-4-FP-21)

Le Nodon est pris en charge nativement par un _VTherm_ `over_switch` avec des commandes personnalisées : voir la [page des modules fil pilote](https://www.versatile-thermostat.org/fr/devices/pilot-wire-module/) du catalogue des matériels.

Cette configuration est gardée pour mémoire uniquement.

Comme pour le Heatzy ci-dessus vous pouvez utiliser un switch virtuel qui va changer le preset de votre radiateur en fonction de l'état d'allumage du VTherm.
Exemple :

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
Un exemple plus complet est [ici](https://github.com/jmcollin78/versatile_thermostat/discussions/431#discussioncomment-11393065)

## Utilisation d'un système Netatmo
Le système à base de TRV Netatmo fonctionne mal avec _VTherm_. Vous avez ici une discussion sur le fonctionnement particulier des systèmes Netatmo (en Français) : https://forum.hacf.fr/t/vannes-netatmo-et-vtherm/56063. Ses limitations connues sont aussi décrites dans le [catalogue des matériels](https://www.versatile-thermostat.org/fr/devices/known-limitations/).

## La chaudière centrale ne fonctionne pas

Si la chaudière centrale ne se déclenche pas alors qu'un _VTherm_ demande du chauffage, vérifiez les trois points suivants :
1. La fonction de chaudière centrale est activée dans la configuration centrale (« Ajouter une chaudière centrale »),
2. Dans la configuration principale de chaque _VTherm_ qui doit la piloter, l'option « Déclencheur de chaudière centrale » est cochée.
3. Enfin, dans les entités de la configuration centrale, le seuil de déclenchement par nombre d'équipements (`number.boiler_activation_threshold`) ou par puissance (`number.boiler_power_activation_threshold`) est configuré avec une valeur adaptée et supérieure à zéro. Seuls les équipements des _VTherm_ marqués comme déclencheurs sont comptabilisés, et la chaudière est activée dès que l'un des seuils non nul est franchi. Voir [le contrôle d'une chaudière centrale](feature-central-boiler.md) et le [choix des attributs de base](base-attributes.md#choix-des-attributs-de-base).

Si un plugin décide de la chaudière centrale (voir [Décision par un plugin](feature-central-boiler.md#décision-par-un-plugin)), il peut répondre arrêt : les lignes `NEW EVENT` de la chaudière contiennent alors `decided by`.

## Seul le premier radiateur chauffe

En mode `over_switch` si plusieurs radiateurs sont configurés pour un même _VTherm_, l'alllumage va se faire de façon séquentiel pour lisser au plus possible les pics de consommation.
Cela est tout à fait normal et voulu. C'est décrit ici : [Pour un thermostat de type ```thermostat_over_switch```](over-switch.md#thermostat-de-type-over_switch

## Le pourcentage VTherm et le degré d'ouverture de la vanne diffèrent

Cette section concerne les _VTherm_ `over_valve` et `over_climate` avec **contrôle direct de la vanne**. Pour un `over_climate` sans contrôle direct, c'est le `climate` sous-jacent qui pilote sa vanne ; les seuils de vanne décrits ici ne s'appliquent pas.

Un écart entre la demande de _VTherm_, la commande de vanne, l'ouverture rapportée et `hvac_action` n'indique pas nécessairement un problème : ces valeurs ne représentent pas la même chose.

### Quelles valeurs comparer ?

Dans **Outils de développement > États**, recherchez l'entité `climate` du _VTherm_ et les entités sous-jacentes configurées. Relevez les valeurs au même moment, puis consultez leur historique autour de l'écart :

| Valeur | Signification |
| --- | --- |
| `hvac_mode` | Mode demandé au thermostat (`heat`, `cool`, `off`...). Il ne signifie pas à lui seul que la vanne est active. |
| `on_percent` | Demande de puissance de l'algorithme, exprimée entre 0 et 1 : `0.4` correspond à 40 %. |
| `valve_open_percent` | Pourcentage de demande retenu par _VTherm_ après filtrage, avant conversion selon les paramètres propres à chaque vanne. Ce n'est pas nécessairement l'ouverture envoyée ni celle rapportée par l'équipement. |
| `last_sent_opening_value` | Dernière valeur d'ouverture envoyée ou prise en charge pour la vanne. Pour le contrôle direct `over_climate`, elle figure dans `vtherm_over_climate_valve.underlying_valves` ; pour `over_valve` avec paramètres de contrôle de vanne, dans `vtherm_over_valve.underlying_valves`. |
| État de l'entité `number` d'ouverture | Ouverture rapportée à Home Assistant par l'intégration de l'équipement. Elle ne garantit pas à elle seule la position physique du mécanisme ni la circulation effective de l'eau. Vérifiez aussi ses attributs `min` et `max`. |
| `hvac_action` | Activité déduite par _VTherm_ des états observés : `heating`, `cooling`, `idle` ou `off`, notamment. Elle ne mesure pas directement la chaleur produite. |
| `specific_states` | Comparez notamment `should_device_be_active` à `is_device_active`, ainsi que `device_actives`, `devices_calling_for_boiler`, `messages`, `hvac_off_reason` et `is_sleeping`. Les listes permettent d'identifier les équipements concernés. |

Pour un `over_climate` avec contrôle direct, vérifiez également le **mode** et le `hvac_action` du `climate` associé à chaque vanne. Pour plusieurs vannes, comparez chacune de leurs entités : les réglages minimum et maximum suivent l'ordre des sous-jacents et une même demande peut produire des ouvertures différentes.

### Comprendre les seuils de la vanne

| Réglage | Effet |
| --- | --- |
| Seuil de régulation (`auto_regulation_dpercent`, appelé aussi `regulation_threshold`) | Filtre les petites variations de demande ; une nouvelle demande inférieure au seuil est ramenée à zéro. Pour `over_climate` avec contrôle direct, il relève aussi le seuil d'ouverture effectif lorsqu'il est supérieur au seuil configuré. Ce dernier est visible dans `vtherm_over_climate_valve.valve_regulation.opening_threshold_degree`. |
| Période minimale de régulation (`auto_regulation_period_min`) | Peut retarder une modification de la demande retenue. Comparez avec `last_calculation_timestamp` ; certaines commandes forcées ne suivent pas cette attente. |
| Seuil d'ouverture (`opening_threshold_degree`, aussi appelé `opening_threshold`) | Une demande positive **inférieure** à ce seuil utilise la position de fermeture. À égalité, la conversion utilise la plage d'ouverture. Ce seuil porte sur la demande et non directement sur l'ouverture observée. |
| Fermeture maximale (`max_closing_degree`) | La position de fermeture correspond à `100 - max_closing_degree` : avec 90, une ouverture de 10 % peut être normale même sans demande. |
| Ouvertures minimale et maximale (`min_opening_degrees` et `max_opening_degrees`) | Elles définissent la plage utilisée pour convertir la demande de chaque vanne. La conversion interpole entre ces limites, respecte également le plancher de fermeture et arrondit la valeur ; elle ne se limite donc pas à ajouter un minimum ou à appliquer un plafond. Les limites de l'entité peuvent aussi intervenir. |

Par exemple, pour une seule vanne avec seuil d'ouverture effectif de 5 %, minimum de 0 %, maximum de 100 % et fermeture maximale de 100 %, une demande retenue de 12 % donne une commande d'ouverture d'environ 7 %. Avec les mêmes limites et un seuil de 0 %, la commande serait de 12 %. Mettre le seuil de régulation à 0 peut donc réduire cet écart, mais aussi augmenter le nombre de commandes : ne modifiez pas les réglages sans tenir compte de votre équipement.

Autre exemple : avec `max_closing_degree` à 80, le plancher est de 20 %. Une demande sous le seuil peut donc donner une ouverture de 20 % tout en étant considérée comme inactive. Même à l'égalité du seuil d'ouverture, la commande peut rester à ce plancher si la conversion calculée ne le dépasse pas.

### Rechercher la cause d'un écart

1. **La demande calculée et `valve_open_percent` diffèrent** : vérifiez le seuil et la période de régulation, ainsi que l'heure de la dernière régulation. Une petite variation peut être filtrée et une commande peut être différée. Vérifiez aussi les limites de puissance et les éventuels modes sécurité ou restrictions indiqués dans `specific_states.messages`.
2. **`valve_open_percent` et la commande diffèrent** : vérifiez le seuil d'ouverture **effectif**, la fermeture maximale, les ouvertures minimale et maximale de la vanne concernée, puis les bornes `min` et `max` de son entité. L'écart peut être le résultat normal de la conversion ci-dessus. Un plugin peut aussi modifier ou prendre en charge une commande de vanne en contrôle direct.
3. **La commande et l'état de l'entité d'ouverture diffèrent** : vérifiez que la bonne entité est configurée et qu'elle n'est ni `unknown` ni `unavailable`. Consultez l'historique et laissez à l'équipement le temps de recevoir et de rapporter la commande. Vérifiez aussi la communication, les automatismes ou plugins qui agissent sur cette entité, et les journaux de l'intégration du matériel. Un état `number` conforme à la commande ne prouve pas pour autant que la vanne s'est mécaniquement déplacée.
4. **La vanne est ouverte mais `hvac_action` vaut `idle` ou `off`** : comparez l'ouverture rapportée à `100 - max_closing_degree`. À cette valeur ou en dessous, elle n'est pas considérée comme active, même si elle n'est pas à 0 %. Pour `over_valve`, le minimum de l'entité peut relever ce plancher d'activité. Vérifiez aussi le mode, `is_sleeping` et, en contrôle direct, le mode du `climate` associé. En mode sommeil, _VTherm_ peut demander l'ouverture tout en affichant `off` ; le recalibrage des vannes en contrôle direct affiche également `off` pendant l'opération.
5. **`hvac_action` vaut `heating` ou `cooling`, mais la demande paraît faible ou nulle** : l'activité dépend de l'ouverture **rapportée**, pas uniquement de la demande actuelle. Une commande de fermeture peut être en attente ou ne pas avoir été appliquée. Comparez les valeurs dans l'historique. En contrôle direct, le `hvac_action` du `climate` sous-jacent peut aussi être différent de celui de _VTherm_, qui tient compte de l'ouverture rapportée et du mode du `climate` ; certains équipements évaluent leur propre activité à partir de leur température interne.
6. **La vanne est active mais la chaudière centrale ne démarre pas** : activité observée et demande de chaudière sont distinctes. En contrôle direct, la demande de chaudière nécessite notamment un mode _VTherm_ `heat` ou `cool`, une demande calculée positive, une vanne active et un `climate` associé qui n'est pas connu comme `off`. Comparez `device_actives` et `devices_calling_for_boiler`, puis vérifiez la participation du _VTherm_ et les seuils de la chaudière dans [la section chaudière centrale](#la-chaudière-centrale-ne-fonctionne-pas).
7. **Les valeurs restent incohérentes ou indisponibles** : vérifiez `is_ready`, `not_initialized_entities` et `unavailable_underlying_entities` dans les attributs du _VTherm_. Relevez le type de _VTherm_, les réglages, les valeurs et leurs heures, puis [téléchargez les logs](feature-logs-collector.md) couvrant l'écart. Masquez les informations personnelles avant de les partager.

Pour le détail de la configuration, consultez [`over_valve`](over-valve.md#contrôle-de-louverture-de-la-vanne) ou [le contrôle direct de la vanne](self-regulation.md#auto-régulation-par-contrôle-direct-de-la-vanne).

## Le radiateur chauffe alors que la température de consigne est dépassée ou ne chauffe pas alors que la température de la pièce est bien en-dessous de la consigne

### Type `over_switch` ou `over_valve`
Avec un _VTherm_ de type `over_switch` ou `over_valve`, vérifiez les températures mesurées, la demande calculée et les paramètres de l'algorithme. Avec TPI, voir [Algorithme TPI](algorithms.md#lalgorithme-tpi) pour optimiser les réglages. Pour une vanne, vérifiez aussi [les écarts entre demande et ouverture](#le-pourcentage-vtherm-et-le-degré-douverture-de-la-vanne-diffèrent).

### Type `over_climate`
Avec le contrôle direct de la vanne, vérifiez d'abord [les écarts entre demande et ouverture](#le-pourcentage-vtherm-et-le-degré-douverture-de-la-vanne-diffèrent).

Sans contrôle direct de la vanne, le `climate` sous-jacent effectue sa propre régulation à partir de la consigne transmise par _VTherm_. Si le radiateur chauffe alors que la consigne est dépassée, vérifiez notamment la mesure de température interne de l'équipement : elle peut différer de celle de la pièce, en particulier lorsque le capteur est proche de l'élément de chauffe.

Exemple de discussion autour de ces sujets: [#348](https://github.com/jmcollin78/versatile_thermostat/issues/348), [#316](https://github.com/jmcollin78/versatile_thermostat/issues/316), [#312](https://github.com/jmcollin78/versatile_thermostat/discussions/312), [#278](https://github.com/jmcollin78/versatile_thermostat/discussions/278)

Pour s'en sortir, VTherm est équipé d'une fonction nommée auto-régulation qui permet d'adapter la consigne envoyée au sous-jacent jusqu'à ce que la consigne soit respectée. Cette fonction permet de compenser le biais de mesure des thermomètres internes. Si le biais est important la régulation doit être importante. Voir [L'auto-régulation](self-regulation.md) pour configurer l'auto-régulation.

## Régler les paramètres de détection d'ouverture de fenêtre en mode auto

Si vous n'arrivez pas à régler la fonction de détection des ouvertures en mode auto (cf. [auto](feature-window.md#le-mode-auto)), vous pouvez essayer de modifier les paramètres de l'algorithme de lissage de la température.
En effet, la détection automatique d'ouverture est basée sur le calcul de la pente de la température (slope). Pour éviter les artefacts due à un capteur de température imprécis, cette pente est calculée sur une température lissée avec un algorithme de lissage nommée Exponential Moving Average (Moyenne mobile exponentielle).
Cet algorithm possède 3 paramètres :
1. `lifecycle_sec` : la durée en secondes prise en compte pour le lissage. Plus elle est forte et plus le lissage sera important mais plus il y aura de délai de détection,
2. `max_alpha` : si deux mesures de température sont éloignées dans le temps, la deuxième aura un poid beaucoup fort. Le paramètre permet de limiter le poid d'une mesure qui arrive bien après la précédente. Cette valeur doit être comprise entre 0 et 1. Plus elle est faible et moins les valeurs éloignées sont prises en compte. La valeur par défaut est de 0,5. Cela fait que lorsqu'une nouvelle valeur de température ne pèsera jamais plus que la moitié de la moyenne mobile,
3. `precision` : le nombre de chiffre après la virgule conservée pour le calcul de la moyenne mobile.

Pour changer ses paramètres, il faut modifier le fichier `configuration.yaml` et ajouter la section suivante (les valeurs sont les valeurs par défaut):

```yaml
versatile_thermostat:
  short_ema_params:
    max_alpha: 0.5
    halflife_sec: 300
    precision: 2
```

Ces paramètres sont sensibles et assez difficiles à régler. Merci de ne les utiliser que si vous savez ce que vous faites et que vos mesures de température ne sont pas déjà lisses.

## Pourquoi mon Versatile Thermostat se met en Securite ?
Le mode sécurité est disponible sur les _VTherm_ de type `over_switch`, `over_valve`, ainsi que `over_climate` configurés avec contrôle direct de vanne ou synchronisation de la température interne de l'équipement. Il survient lorsqu'un des 2 thermomètres qui donne la température de la pièce ou la température extérieure n'a pas envoyé de valeur depuis plus de `safety_delay_min` minutes (et, pour les types proportionnels, que la demande de chauffe atteignait au moins `safety_min_on_percent`). Sur un `over_climate` synchronisé, le mode sécurité interrompt l'envoi de la température figée jusqu'à la réception d'une mesure fraîche. Cf. [mode sécurité](feature-advanced.md#la-mise-en-sécurité)

Comme l'algorithme est basé sur les mesures de température, si elles ne sont plus reçues par le _VTherm_, il y a un risque de surchauffe et d'incendie. Pour éviter ça, lorsque les conditions rappelées ci-dessus sont détectées, la chauffe est limité au paramètre `safety_default_on_percent`. Cette valeur doit donc être raisonnablement faible (10% est une bonne valeur). Elle permet d'éviter un incendie tout en évitant de couper totalement le radiateur (risque de gel). Pour les thermostats `over_climate` avec régulation directe de vanne, l'ouverture de la vanne est également limitée à `safety_default_on_percent` (ou coupée si la valeur est 0 %) ; pour les thermostats `over_climate` avec synchronisation de température, _VTherm_ cesse d'envoyer des mesures obsolètes et transmet la consigne brute jusqu'à réception d'une nouvelle mesure (ou s'éteint si `safety_default_on_percent` vaut 0 %).

Tous ces paramètres se règlent dans la dernière page de la configuration du VTherm : "Paramètres avancés".

### Comment détecter le mode sécurité ?
Le premier symptôme est une température anormalement basse avec un temps de chauffe faible à chaque cycle et régulier.
Exemple:

[security mode](images/security-mode-symptome1.png)

Si vous avez installé la carte [Versatile Thermostat UI Card](https://www.versatile-thermostat.org/fr/plugins/#jmcollin78/versatile-thermostat-ui-card), le _VTherm_ en question aura cette forme là :

[security mode UI Card](images/security-mode-symptome2.png)

Vous pouvez aussi vérifier dans les attributs du _VTherm_ les dates de réception des différentes dates. **Les attributs sont disponibles dans les Outils de développement / Etats**.

Exemple :

```yaml
safety_state: true
last_temperature_datetime: "2023-12-06T18:43:28.346010+01:00"
last_ext_temperature_datetime: "2023-12-06T13:04:35.164367+01:00"
last_update_datetime: "2023-12-06T18:43:28.351103+01:00"
...
safety_delay_min: 60
```

On voit que :
1. le _VTherm_ est bien en mode sécurité (`safety_state: true`),
2. l'heure courante est le 06/12/2023 à 18h43:28 (`last_update_datetime: "2023-12-06T18:43:28.351103+01:00"`),
3. l'heure de dernière réception de la température intérieure est le 06/12/2023 à 18h43:28 (`last_temperature_datetime: "2023-12-06T18:43:28.346010+01:00"`). Elle est donc récente,
4. l'heure de dernière réception de la température extérieure est le 06/12/2023 à 13h04:35 (`last_ext_temperature_datetime: "2023-12-06T13:04:35.164367+01:00`). C'est donc l'heure extérieure qui a plus de 5 h de retard et qui a provoquée le passage en mode sécurité, car le seuil est limité à 60 min (`safety_delay_min: 60`).

### Comment être averti lorsque cela se produit ?
Pour être averti, le _VTherm_ envoie un évènement dès que ça se produit et un en fin d'alerte sécurité. Vous pouvez capter ces évènements dans une automatisation et envoyer une notification par exemple, faire clignoter un voyant, déclencher une sirène, ... A vous de voir.

Pour manipuler les évènements générés par le _VTherm_, cf. [Evènements](reference.md#evènements).

### Comment réparer ?
Cela va dépendre de la cause du problème :
1. Si un capteur est en défaut, il faut le réparer (remettre des piles, le changer, vérifier l'intégration Météo qui donne la température extérieure, ...),
2. Si le paramètre `safety_delay_min` est trop petit, cela risque de générer beaucoup de fausses alertes. Une valeur correcte est de l'ordre de 60 min, surtout si vous avez des capteurs de température à pile. Cf [mes réglages](tuning-examples.md#le-capteur-de-température-alimenté-par-batterie)
3. Certains capteurs de température, n'envoie pas de mesure si la température n'a pas changée. Donc en cas de température très stable pendant longtemps, le mode sécurité peut se déclencher. Ce n'est pas très grave puisqu'il s'enlève dès que le _VTherm_ reçoit à nouveau une température. Sur certain thermomètre (Tuya par exemple ou Zigbee), on peut forcer le délai max entre 2 mesures. Il conviendra de mettre un délai max < `safety_delay_min`,
4. Dès que la température sera a nouveau reçue le mode sécurité s'enlèvera et les valeurs précédentes de preset, température cible et mode seront restaurées.
5. Si c'est le capteur de température extérieur qui est en défaut, vous pouvez désactiver le déclenchement du mode sécurité puisqu'il influe assez peu sur le résultat. Pour ce faire, cf. [ici](feature-advanced.md#la-mise-en-sécurité)
6. certains capteurs Zigbee possède une entité nommée Last Seen. Elles sont souvent masquées et nécessite d'être activée pour être utilisable. Une fois activée, vous pouvez la paramétrer dans l'écran de configuration principal du VTherm. Cf. [écran de configuration principal](base-attributes.md#choix-des-attributs-de-base).

## Utilisation d'un groupe de personnes comme capteur de présence

Malheureusement, les groupes de personnes ne sont pas reconnus comme des capteurs de présence. On ne peut donc pas les utiliser directement dans _VTherm_.
Le contournement est de créer un template de binary_sensor avec le code suivant :

Fichier `template.yaml` :

```yaml
- binary_sensor:
    - name: maison_occupee
      unique_id: maison_occupee
      state: "{{is_state('person.person1', 'home') or is_state('person.person2', 'home') or is_state('input_boolean.force_presence', 'on')}}"
      device_class: occupancy
```

Vous noterez dans cet exemple, l'utilisation d'un input_boolean nommé force_presence qui permet de forcer le capteur à `True` et ainsi de forcer les _VTherm_ qui l'utilise avec présence active. Ca permet par exemple, de forcer un pré-chauffage du logement lors du départ du travail, ou lorsqu'une personne non reconnue nativement dans HA est présente.

Fichier `configuration.yaml`:

```yaml
...
template: !include templates.yaml
...
```

## Activer les logs du Versatile Thermostat

### Utiliser le log-collector (méthode recommandée)

Pour collecter et analyser les logs du Versatile Thermostat, **il est vivement recommandé d'utiliser la fonction de téléchargement de logs intégrée** (log-collector). Cette méthode :
- ✅ Collecte les logs **indépendamment du niveau configuré dans Home Assistant**
- ✅ N'affecte pas les performances de Home Assistant
- ✅ Permet de filtrer par période, thermostat, et niveau de gravité
- ✅ Fournit un fichier téléchargeable facile à analyser

Consultez la documentation complète : [Télécharger les logs passés - Diagnostic et dépannage](feature-logs-collector.md)

Le fichier téléchargé peut ensuite être ouvert dans l'[analyseur de logs](https://www.versatile-thermostat.org/fr/debugger/) du site pour visualiser ce qui s'est passé. Pour ouvrir une issue, vous pouvez aussi joindre un extrait exporté depuis l'analyseur, centré sur la période du problème.

### Activer les logs dans Home Assistant (ancienne méthode)

Si vous avez besoin d'un mode de débogage plus avancé, vous pouvez activer les logs au niveau de Home Assistant en éditant le fichier `logger.yaml` :

```yaml
logger:
  default: warning
  logs:
    custom_components.versatile_thermostat: debug
```

Vous devez recharger la configuration YAML (Outils de développement / YAML / Toute la configuration YAML) ou redémarrer Home Assistant pour que ce changement soit pris en compte.

⚠️ **Attention** : En mode debug, Versatile Thermostat est très verbeux et peut ralentir Home Assistant ou saturer votre disque dur. Cette approche n'est recommandée que pour un débogage avancé sur une courte durée. **Préférez le log-collector dans tous les cas normaux.**

Le fichier `home-assistant.log` ainsi obtenu peut aussi être ouvert dans l'[analyseur de logs](https://www.versatile-thermostat.org/fr/debugger/).

## VTherm ne suit pas les changements de consigne faits directement depuis le sous-jacents (`over_climate`)

Ce comportement n'est pas assuré par le cœur de _VTherm_. Il est fourni par le plugin [`vtherm_follow_device_changes`](https://www.versatile-thermostat.org/fr/plugins/#jmcollin78/vtherm_follow_device_changes), qui reporte sur le thermostat les changements de consigne effectués sur l'équipement sous-jacent.

## VTherm passe tout seul en mode 'clim' ou en mode 'chauffage'

Certaine _PAC_ réversibles ont des modes qui permettent de laisser le choix à la _PAC_ de chauffer ou de refroidir. Ces modes sont 'Auto' or 'Heat_cool' selon les marques. Ces 2 modes ne doivent pas être utilisés avec _VTherm_ car les algorithmes de _VTherm_ ont besoin de savoir si ils sont en mode chauffe ou refroidissement ce que ne permettent pas ces modes.
Vous devez donc utiliser uniquement les modes : `Heat`, `Cool`, `Off` ou `Fan` éventuellement (bien que fan n'a aucun sens avec _VTherm)

## La détection de fenêtre ouverte n'empêche pas le changement de preset

En effet, les changements de preset alors qu'une fenêtre est ouverte sont pris en compte et c'est un fonctionnement normal.
Si le mode d'action est réglé sur _Eteindre_ ou _Ventilateur seul_ le changement de preset et de température cible est appliqué immédiatement. Comme l'équipement est éteint ou en mode ventilation seule, il n'y a de risque de chauffer l'extérieur. Lorsque le mode de l'équipement passera à Chauffage ou Refroidissement, le preset et la température seront appliqués et utilisés.

Si le mode d'action est un changement de preset _Hors gel_ ou _Eco_ alors la température du preset est appliquée **mais le preset reste comme il était**. Cela permet de changer de preset pendant que la fenêtre sans changer la température de consigne qui reste celle programmée dans le mode d'action.

Exemple :
1. **Etat initial** : fenêtre fermée, mode d'action sur _Hors gel_, preset sur Confort et la température de consigne sur 19°,
2. **Ouverture de la fenêtre et attente** : preset reste sur Confort, **la température de consigne passe sur 10°** (hors gel). Cet état peut paraitre incohérent car la température de consigne n'est pas en accord avec le preset affiché,
3. **Changement de preset en Boost** (par l'utilisateur ou par le Scheduler) : le preset change pour Boost mais la température de consigne reste à 10° (hors gel). Cet état peut aussi paraitre incohérent,
4. **Fermeture de la fenêtre** : le preset reste sur Boost, la température de consigne passe sur 21° (Boost). L'incohérence a disparue et le changement de preset de l'utilisateur est bien appliqué.

## Erreur stabilization_threshold is an invalid option

Cette erreur apparait lors de la mise à jour de la version 8.6.0 ou précédente vers la version 8.6.1 ou ultérieur, pour les utilisateurs utilisant l'auto regulation
en mode expert. Dans le mode expert, il y avait un paramètre `stabilization_threshold` à mettre dans le fichier `configuration.yaml`. Ce paramètre n'est plus utilisé
depuis plusieurs années et a été retiré. Il vous faut le retirer de votre fichier `configuration.yaml`.
