# Le contrôle d'une chaudière centrale

- [Le contrôle d'une chaudière centrale](#le-contrôle-dune-chaudière-centrale)
  - [Principe](#principe)
    - [Calcul de la puissance activée](#calcul-de-la-puissance-activée)
  - [Configuration](#configuration)
    - [Utiliser un template pour la valeur](#utiliser-un-template-pour-la-valeur)
    - [Comment trouver la bonne action ?](#comment-trouver-la-bonne-action-)
  - [Décision par un plugin](#décision-par-un-plugin)
  - [Les évènements](#les-évènements)
  - [Avertissement](#avertissement)

Vous avez la possibilité de contrôler une chaudière centrale. A partir du moment où il est possible de déclencher ou stopper cette chaudière depuis Home Assistant, alors Versatile Thermostat va pouvoir la commander directement en fonction de l'état de certains _VTherm_. Si suffisamment de _VTherm_ demande à chauffer alors la chaudière sera allumée après un certain délai paramétrable.

## Principe
Le principe mis en place est globalement le suivant :
1. une nouvelle entité de type `binary_sensor` et nommée par défaut `binary_sensor.central_configuration_central_boiler` est ajoutée,
2. dans la configuration des _VTherm_ vous indiquez si le VTherm doit contrôler la chaudière. En effet, dans une installation hétérogène, certains VTherm doivent commander la chaudière et d'autres non. Vous devez donc indiquer dans chaque configuration de VTherm si il contrôle la chaudière ou pas. A chauque _VTherm_ controlant la chaudière vous pouvez associer une puissance,
3. le `binary_sensor.central_configuration_central_boiler` écoute les changements d'états des équipements des VTherm marqués comme contrôlant la chaudière,
4. dès que le nombre d'équipements pilotés par le VTherm demandant du chauffage (ie son `hvac_action` passe à `Heating`)  ou que le total des puissance dépasse un seuil paramétrable, alors le `binary_sensor.central_configuration_central_boiler` passe à `on` et **si un service d'activation a été configuré, alors ce service est appelé**,
5. si aucun des deux seuils non nuls n'est atteint, alors le `binary_sensor.central_configuration_central_boiler` passe à `off` et si **un service de désactivation a été configuré, alors ce service est appelé**,
6. vous avez accès à 4 entités :
   - une de type `number` nommée par défaut `number.boiler_activation_threshold`, donne le seuil de déclenchement. Ce seuil est en nombre d'équipements (radiateurs) qui demandent du chauffage et non pas le nombre de _VTherm_ demandant du chauffage.
   - une de type `sensor` nommée par défaut `sensor.nb_device_active_for_boiler`, donne le nombre d'équipements qui demandent du chauffage. Par exemple, un VTherm ayant 4 vannes dont 3 demandent du chauffage fera passer ce capteur à 3. Seuls les équipements des _VTherm_ qui sont marqués pour contrôler la chaudière centrale sont comptabilisés.
   - une de type `number` nommée `number.boiler_power_activation_threshold` qui donne le seuil de puissance de déclenchement. Si le total des puissances activées par des _Vtherm_ controlant la chaudière est dépassé alors la chaudière sera activée,
   - une de type `sensor` nommée `sensor.total_power_active_for_boiler` qui donne le dernier total de puissance calculé.

La chaudière centrale est activée dès que l'un des deux seuils est atteint ou dépassé : le seuil du nombre de sous-jacents actifs **ou** le seuil de puissance demandée. Il s'agit d'un « ou » logique. Mettre un seuil à zéro désactive le critère correspondant.

> **Remarque sur le seuil du nombre de sous-jacents actifs :** pour les thermostats `over_climate`, y compris avec régulation directe des vannes, le comptage porte sur les équipements de `devices_calling_for_boiler`, et non sur ceux de `device_actives`. Un climat régulé par consigne doit signaler une action thermique dans un mode de thermostat éligible. La régulation directe des vannes exige que le VTherm soit en mode HEAT ou COOL, une demande calculée positive et une vanne active associée à un climat qui n'est pas à l'arrêt ; le sommeil et le recalibrage l'excluent. Les autres types de thermostats conservent leur comptage actuel des équipements actifs.

> **Remarque sur le seuil de puissance :** pour `over_climate`, la contribution à la chaudière est la totalité de `mean_cycle_power` si `devices_calling_for_boiler` n'est pas vide, et zéro sinon. Ce filtre ne modifie pas la valeur de `mean_cycle_power` affichée. Par exemple, une puissance affichée de 300 W contribue 0 W sans équipement demandeur, et 300 W dès qu'un ou plusieurs équipements demandent la chaudière ; elle n'est pas répartie entre eux. Pour les autres types de thermostats basés sur TPI, la puissance demandée peut rester non nulle alors que les seuils d'ouverture empêchent les vannes d'être considérées comme actives.

Vous avez donc en permanence, les informations qui permettent de piloter et régler le déclenchement de la chaudière.

Toutes ces entités sont rattachées au service de configuration centrale :

![Les entités pilotant la chaudière](images/entitites-central-boiler.png)

Dans cet exemple :
1. la chaudière est éteinte,
2. elle se déclenche si 3 équipements sont actifs ou si un total de puissance active est de 500,
3. le nombre d'équipements actifs est 1,
4. le total de la puissance activée est 230.

### Calcul de la puissance activée
Le calcul de la puissance activée est dépendant du type de _VTherm_ :
1. Pour les _VTherm_ basés sur le [TPI](./algorithms.md#lalgorithme-tpi), à l'exception de `over_climate`, la puissance active est [la puissance configurée pour l'équipement](base-attributes.md#choix-des-attributs-de-base) multipliée par `on_percent` de l'algorithme TPI. Elle varie donc selon la puissance de chauffage demandée. Les puissances n'ont pas d'unité : utilisez la même unité dans tous les _VTherm_.
2. Pour `over_climate`, la contribution à la chaudière est tout ou rien : elle correspond à la totalité de `mean_cycle_power` lorsqu'au moins un équipement sous-jacent figure dans `devices_calling_for_boiler`, et vaut zéro sinon. Ce filtre concerne uniquement la contribution au capteur de chaudière, pas la valeur de `mean_cycle_power` affichée par le thermostat.

## Configuration
Pour configurer cette fonction, vous devez avoir une configuration centralisée (cf. [Configuration](#configuration)) et cocher la case 'Ajouter une chaudière centrale' :

![Ajout d'une chaudière centrale](images/config-central-boiler-1.png)

Sur la page suivante vous pouvez donner la configuration des actions (ex services) à appeler lors de l'allumage / extinction de la chaudière :

![Ajout d'une chaudière centrale](images/config-central-boiler-2.png)

Le premier paramètre donne un délai en secondes avant d'activer la chaudière. La valeur par défaut est de 0 donc la chaudière est activée tout de suite dès qu'un seuil est franchi. Si vous avez besoin de laisser du temps aux vannes de s'ouvrir (par exemple), mettez une valeur positive en secondes. Certaines vannes pour des planchers chauffant peuvent mettre plusieurs minutes à s'ouvrir et il peut être dommageable d'activer la pompe de la chaudière avant que les vannes ne soient ouvertes.

Le second paramètre correspond au délai du **maintien actif** (keep-alive) en secondes. Cet paramètre permet de relancer périodiquement la commande d'allumage de la chaudière pour s'assurer que la chaudière reste bien allumée. Par exemple, si une commande de la chaudière n'est pas bien reçue ou si la chaudière s'éteint d'elle-même, le même ordre sera renvoyé à intervalle régulier. La valeur par défaut est de 0, ce qui signifie que le maintien actif est désactivé. Si vous voulez activer cette fonction, mettez une valeur positive en secondes (par exemple 60 pour relancer la commande chaque minute). Ce paramètre est optionnel et peut être laissé à 0 si vous n'en avez pas besoin.

Les actions (ex services) se configurent comme indiqué dans la page :
1. le format général est `entity_id/service_id[/attribut:valeur]` (où `/attribut:valeur` est facultatif),
2. `entity_id` est le nom de l'entité qui commande la chaudière sous la forme `domain.entity_name`. Par exemple: `switch.chaudiere` pour les chaudière commandée par un switch ou `climate.chaudière` pour une chaudière commandée par un thermostat ou tout autre entité qui permet le contrôle de la chaudière (il n'y a pas de limitation).  On peut aussi commuter des entrées (`helpers`) comme des `input_boolean` ou `input_number`.
3. `service_id` est le nom du service à appeler sous la forme `domain.service_name`. Par exemple: `switch.turn_on`, `switch.turn_off`, `climate.set_temperature`, `climate.set_hvac_mode` sont des exemples valides.
4. pour certain service vous aurez besoin d'un paramètre. Cela peut être le 'Mode CVC' `climate.set_hvac_mode` ou la température cible pour `climate.set_temperature`. Ce paramètre doit être configuré sous la forme `attribut:valeur` en fin de chaine.

Exemples (à ajuster à votre cas) :
- `climate.chaudiere/climate.set_hvac_mode/hvac_mode:heat` : pour allumer le thermostat de la chaudière en mode chauffage,
- `climate.chaudiere/climate.set_hvac_mode/hvac_mode:off` : pour stopper le thermostat de la chaudière,
- `switch.pompe_chaudiere/switch.turn_on` : pour allumer le swicth qui alimente la pompe de la chaudière,
- `switch.pompe_chaudiere/switch.turn_off` : pour allumer le swicth qui alimente la pompe de la chaudière,
- ...

### Utiliser un template pour la valeur
La valeur (la partie après `attribut:`) peut être un template Home Assistant. Le template est évalué à chaque envoi de la commande : à l'allumage, à l'extinction et à chaque maintien actif (keep-alive). La valeur peut contenir des `/` et des `:`.

Exemple pour une chaudière pilotée par un régulateur d'ambiance dont la consigne est relative à sa propre température mesurée :
- allumage : `climate.thermostat_hc1/climate.set_temperature/temperature:{{ state_attr('climate.thermostat_hc1', 'current_temperature') | float(20) + 1 }}`
- extinction : `climate.thermostat_hc1/climate.set_temperature/temperature:{{ state_attr('climate.thermostat_hc1', 'current_temperature') | float(20) - 2 }}`

> **Astuce**
> Utilisez `float(défaut)` pour que le template n'échoue jamais, et activez le maintien actif pour que la consigne suive la température mesurée. Si un template ne peut pas être évalué, la commande est ignorée et une erreur est écrite dans les logs. Un template qui ne compile pas est refusé lors de la validation de la configuration.

> **Note**
> Il n'y a pas de délai pour l'extinction de la chaudière. C'est volontaire pour vous éviter de laisser tourner la chaudière alors que toutes les vannes sont fermées. Il faudrait un délai négatif pour bien faire (ie couper la chaudière avant de fermer les vannes) mais ce n'est pas possible en l'état puisque c'est la manipulation des vannes qui délcenche la chaudière et pas l'inverse.

### Comment trouver la bonne action ?
Pour trouver l'action à utiliser, le mieux est d'aller dans "Outils de développement / Actions", chercher l'action à appeler, l'entité à commander et l'éventuel paramètre à donner.
Cliquez sur 'Appeler l'action'. Si votre chaudière s'allume vous avez la bonne configuration. Passez alors en mode Yaml et recopiez les paramètres.

Exemple:

Sous "Outils de développement / Actions" :

![Configuration du service](images/dev-tools-turnon-boiler-1.png)

En mode yaml :

![Configuration du service](images/dev-tools-turnon-boiler-2.png)

Le service à configurer est alors le suivant: `climate.empty_thermostast/climate.set_hvac_mode/hvac_mode:heat` (notez la suppression du blanc dans `hvac_mode:heat`)

Faite alors de même pour le service d'extinction et vous êtes parés.

## Décision par un plugin

Un plugin construit sur le paquet [`vtherm_api`](https://github.com/jmcollin78/vtherm_api) peut décider de l'allumage de la chaudière à la place des deux seuils. Hormis la chaudière centrale configurée comme ci-dessus, avec son action d'activation ou de désactivation, rien n'est à configurer dans _VTherm_ pour cela : le plugin s'enregistre lui-même, et un seul plugin peut le faire. Tant qu'il est enregistré :

1. à chaque décision, _VTherm_ demande au plugin si la chaudière doit chauffer. Le plugin répond marche ou arrêt, ou laisse la décision aux seuils,
2. _VTherm_ appelle toujours les actions d'activation et de désactivation, applique le délai d'activation et le maintien actif (keep-alive), met à jour `binary_sensor.central_configuration_central_boiler` et envoie les [évènements](#les-évènements) décrits plus bas : seul celui qui décide change,
3. les seuils décident de nouveau dès que le plugin leur laisse la décision, échoue ou est retiré. L'arrêt n'a pas de délai : recharger le plugin peut donc arrêter puis relancer la chaudière,
4. tant que la configuration centrale est déchargée (pendant son rechargement, par exemple), le plugin n'est pas interrogé et la chaudière garde son état. Si la chaudière centrale est désactivée dans la configuration centrale, la chaudière reste dans cet état, et un maintien actif configuré continue de renvoyer sa dernière commande, jusqu'à ce que la chaudière centrale soit réactivée ou que Home Assistant redémarre,
5. dans les logs, la ligne `NEW EVENT` qui annonce une activation ou une désactivation contient `decided by` suivi du nom du module et de la classe du décideur du plugin, quand c'est la réponse du plugin qui a été appliquée.

_VTherm_ n'ajoute aucune règle à la décision du plugin ; par exemple, il ne vérifie pas qu'un radiateur demande de la chauffe. Réglez les seuils sur des valeurs sûres par elles-mêmes : ils reprennent la main dès que le plugin ne décide pas. Les plugins sont listés dans le [catalogue des plugins](https://www.versatile-thermostat.org/fr/plugins/) du site.

## Les évènements

A chaque allumage ou extinction réussie de la chaudière un évènement est envoyé par Versatile Thermostat. Il peut avantageusement être capté par une automatisation, par exemple pour notifier un changement.
Les évènements ressemblent à ça :

Un évènement d'allumage :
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

Un évènement d'extinction :
```yaml
event_type: versatile_thermostat_central_boiler_event
data:
  central_boiler: false
  entity_id: binary_sensor.central_configuration_central_boiler
  name: Central boiler
  state_attributes: null
origin: LOCAL
time_fired: "2024-01-14T11:43:52.342026+00:00"
context:
  id: 01HM3VZRJP3WYYWPNSDAFBRW1T
  parent_id: null
  user_id: null
```

## Avertissement

> ![Astuce](images/tips.png) _*Notes*_
>
> Le contrôle par du logiciel ou du matériel de type domotique d'une chaudière centrale peut induire des risques pour son bon fonctionnement. Assurez-vous avant d'utiliser ces fonctions, que votre chaudière possède bien des fonctions de sécurité et que celles-ci fonctionnent. Allumer une chaudière si tous les robinets sont fermés peut générer de la sur-pression par exemple.
