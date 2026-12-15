[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)
[![hacs][hacs_badge]][hacs]
[![BuyMeCoffee][buymecoffeebadge]][buymecoffee]

# Versatile Thermostat

Ce fichier README est disponible en
[Anglais](README.md) | [Français](README-fr.md) | [Allemand](README-de.md) | [Czech](README-cs.md) | [Polski](README-pl.md)

<p align="center">
<img src="images/icon.png" />
</p>

> ![Tip](images/tips.png) **Versatile Thermostat** est un thermostat virtuel hautement configurable qui transforme n'importe quel équipement de chauffage (radiateurs, climatiseurs, pompes à chaleur, etc.) en un système intelligent et adaptatif. Il vous permet de consolider et de contrôler centralement plusieurs systèmes de chauffage différents, tout en optimisant automatiquement votre consommation d'énergie. Grâce à ses algorithmes avancés (TPI, auto-TPI) et ses capacités d'apprentissage, le thermostat s'adapte à votre maison 🏠 et à vos habitudes, vous apportant confort optimal et réduction significative de vos factures de chauffage 💰.
> Cette intégration de thermostat vise à simplifier considérablement vos automatisations autour de la gestion du chauffage. Parce que tous les événements autour du chauffage classiques sont gérés nativement par le thermostat (personne à la maison ?, activité détectée dans une pièce ?, fenêtre ouverte ?, délestage de puissance ?), vous n'avez pas à vous encombrer de scripts et d'automatismes compliqués pour gérer vos thermostats. 😉

# Documentation

L'ensemble de la documentation est disponible sur le [Versatile Thermostat Web site](https://www.versatile-thermostat.org/).

# Captures d'écran

Le composant Versatile Thermostat UI Card (Disponible sur [Github](https://github.com/jmcollin78/versatile-thermostat-ui-card)) :

![Card1](https://github.com/jmcollin78/versatile-thermostat-ui-card/raw/master/assets/1.png) ![Card2](https://github.com/jmcollin78/versatile-thermostat-ui-card/raw/master/assets/7.png)

# Quoi de neuf ?

![Nouveau](images/new-icon.png)

## Release 12.0

- **Le suivi du sous-jacent quitte le cœur** : l'interrupteur `Follow underlying temp change` des thermostats `over_climate` et la logique de suivi qu'il pilotait sont supprimés. La fonctionnalité est assurée par le plugin [vtherm_follow_device_changes](https://www.versatile-thermostat.org/fr/plugins/#jmcollin78/vtherm_follow_device_changes), qui ajoute un interrupteur à chaque thermostat `over_climate` qui dispose de réglages spécifiques ou auquel s'appliquent les réglages globaux du plugin. Les réglages globaux fournissent les valeurs par défaut, sans interrupteur d'activation globale.
- **Les automatisations existantes continuent de fonctionner** : le plugin reprend l'identifiant d'entité de l'interrupteur publié auparavant par le cœur, si bien que les automatisations et les scripts qui l'utilisent n'ont pas à être modifiés.

## Release 11.0

- **Auto TPI réécrit** (voir [Auto TPI](documentation/fr/feature-autotpi.md)) :
  - Kint est appris sur des fenêtres de montée en température dimensionnées d'après la vitesse de montée, vers une vitesse cible fixée par le **temps de chauffe** de l'émetteur. Les capteurs bruités ou au pas de 0,1 °C ne font plus dériver Kint vers le bas.
  - Kext est appris une fois la pièce stabilisée près de la consigne, par moyenne pondérée. Le Kext continu garde un lissage fixe et est utilisé immédiatement par la régulation.
  - La configuration ne garde que le temps de chauffe et le Kext continu. La capacité de chauffe, le bootstrap, le type d'apprentissage, les paramètres avancés, l'agressivité et le temps de refroidissement sont supprimés.
  - Les coefficients appris auparavant peuvent être faux : une réparation invite à lancer une nouvelle session d'apprentissage. L'action `auto_tpi_calibrate_capacity` est supprimée.
- **Seuils TPI** : les seuils haut et bas fonctionnent comme une hystérésis sur la seule température et ne dépendent plus de la pente de température.
- **Fonctionnalités remplacées par des plugins** : quatre fonctionnalités du cœur sont remplacées par des plugins. Les formulaires de configuration l'indiquent et renvoient vers le catalogue des plugins ; la configuration existante continue de fonctionner :
  - le démarrage/extinction automatique par [vtherm_auto_start_stop](https://www.versatile-thermostat.org/fr/plugins/#jmcollin78/vtherm_auto_start_stop),
  - la détection d'anomalie de chauffe par [vtherm_heating_failure_detection](https://www.versatile-thermostat.org/fr/plugins/#jmcollin78/vtherm_heating_failure_detection),
  - l'auto-fan par [vtherm_auto_fan_extended](https://www.versatile-thermostat.org/fr/plugins/#jmcollin78/vtherm_auto_fan_extended),
  - le suivi des changements du sous-jacent (`Follow underlying temp change`) par [vtherm_follow_device_changes](https://www.versatile-thermostat.org/fr/plugins/#jmcollin78/vtherm_follow_device_changes).
- **Suppression des fonctionnalités remplacées début 2027** : ces fonctionnalités du cœur disparaîtront début 2027. Il est important de s'y préparer en passant aux plugins dès maintenant.
- **Arrivée de VTherm Dashboard** : [VTherm Dashboard](https://www.versatile-thermostat.org/fr/plugins/#bontiv/vtherm_dashboard) ajoute une page Versatile Thermostat au menu latéral de Home Assistant. Il réunit la vue d'ensemble de l'installation, une vue détaillée de chaque thermostat et **toute leur configuration au même endroit**, avec un aperçu de l'effet des réglages avant de les enregistrer. Il centralise aussi la configuration de tous les plugins de l'écosystème. Son objectif est de remplacer à terme le parcours de configuration (ConfigFlow) actuel.

## Release 10.6

- **Outils de diagnostic LLM/MCP enrichis** (voir [Intégration LLM/MCP](documentation/fr/feature-llm-mcp.md)) : les lectures exposées à l'assistant incluent la configuration centrale et, pour chaque _VTherm_, ses groupes d'héritage ; les diagnostics distinguent réglages centraux, valeurs effectives, mode central et chaudière. Des outils supplémentaires couvrent le diagnostic d'un thermostat et l'historique Recorder en lecture seule.

L'historique des releases est accessible [ici](documentation/fr/releases.md)

# 🍻 Merci pour les bières 🍻
[!["Buy Me A Coffee"](https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png)](https://www.buymeacoffee.com/jmcollin78)

Un grand merci à tous mes fournisseurs de bières pour leurs dons et leurs encouragments. Ca me fait très plaisir et ça m'encourage à continuer ! Si cette intégration vous a fait économiser, payez moi une p'tite bière en retour, j'en vous en serais très reconnaissant !

# Intégration native LLM/MCP

VTher utilise la plateforme LLM native de Home Assistant. L’option YAML `llm_mode` permet de rendre les outils spécialisés et leurs instructions disponibles pour les agents conversationnels et les clients MCP officiels (par défaut), de les réserver aux clients MCP ou de les désactiver. Les assistants peuvent lister les VTher exposés à Assist, lire leur état et obtenir un diagnostic structuré fondé sur les messages et raisons fournis par VTher.

Les lectures MCP incluent la présence de la configuration centrale et l'héritage de chaque VTher ; les diagnostics distinguent réglages centraux, valeurs effectives, mode central et chaudière, selon les permissions de lecture.

Sur demande explicite, trois outils permettent de modifier la consigne, le preset ou le mode HVAC via les services standards `climate.*`, avec vérification des permissions utilisateur et des valeurs. Les demandes de diagnostic restent en lecture seule ; l'option **Read only** du serveur MCP masque les outils d'action.

Les coefficients TPI classiques peuvent aussi être analysés à partir de 7 à 14 jours exploitables d’historique Recorder, avec application explicite et confirmation supplémentaire pour les gros changements. L’analyse accepte `over_switch`, `over_valve` et, expérimentalement, `over_climate_valve` à partir des commandes de vanne enregistrées, utilisées comme proxy et non comme chaleur mesurée. Pour tous les types pris en charge, les estimations sont expérimentales, à vérifier avant application ; elles ne constituent pas des réglages optimaux validés.

Le TPI natif adaptatif peut être analysé à titre exploratoire avec avertissements sur les hypothèses, bilan de cohérence et fortes variations en pourcentage ; les écritures restent réservées au TPI classique.

Consultez la [documentation LLM/MCP](documentation/fr/feature-llm-mcp.md) pour la configuration, les garde-fous et les exemples.

Pour vous aider à diagnostiquer ou expliquer une situation, ou à rechercher dans la documentation, essayez le [VTherm Assistant](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_assistant).

Historique Recorder en lecture seule pour exports CSV et graphiques réalisés par le client LLM.

# Glossaire

  `VTherm` : Versatile Thermostat dans la suite de ce document

  `TRV` : tête thermostatique équipée d'une vanne. La vanne s'ouvre ou se ferme permettant le passage de l'eau chaude

  `AC` : Air conditionné. Un équipement est AC si il fait du froid. Les températures sont alors inversées : Eco est plus chaud que Confort qui est plus chaud que Boost. Les algorithmes tiennent compte de cette information.

  `EMA` : Exponential Moving Average. Utilisé pour lisser les mesures de températures de capteur. Elle correspond à une moyenne glissante de la température de la pièce. Elle est utilisée pour calculer la pente de la courbe de température (slope) qui serait trop instable sur la courbe brute.

  `slope` : la pente de la courbe de température. Elle est mesurée en °(C ou K)/h. Elle est positive si la température augmente et négative si elle diminue. Cette pente est calculée sur l'`EMA`

  `PAC` : Pompe à chaleur

  `HA` : Home Assistant

  `sous-jacent` : l'équipement controlé par `VTherm`


# Documentation

La documentation est maintenant découpée en plusieurs pages pour faciliter la lecture et la recherche d'informations :
1. [Présentation](documentation/fr/presentation.md)
2. [Installation](documentation/fr/installation.md)
3. [Démarrage rapide](documentation/fr/quick-start.md)
4. [Choisir un type de VTherm](documentation/fr/creation.md)
5. [Les attributs de base](documentation/fr/base-attributes.md)
6. [Configurer un VTherm sur un `switch`](documentation/fr/over-switch.md)
7. [Configurer un VTherm sur un `climate`](documentation/fr/over-climate.md)
8. [Configurer un VTherm sur une vanne](documentation/fr/over-valve.md)
9. [Les pré-régages (preset)](documentation/fr/feature-presets.md)
10. [La gestion des ouvertures](documentation/fr/feature-window.md)
11. [La gestion de la présence](documentation/fr/feature-presence.md)
12. [La gestion de mouvement](documentation/fr/feature-motion.md)
13. [La gestion de la puissance](documentation/fr/feature-power.md)
14. [L'auto start and stop](documentation/fr/feature-auto-start-stop.md)
15. [La contrôle centralisé de tous vos VTherms](documentation/fr/feature-central-mode.md)
16. [La commande du chauffage central](documentation/fr/feature-central-boiler.md)
17. [Aspects avancés, mode sécurité](documentation/fr/feature-advanced.md)
18. [Détection d'anomalie de chauffe](documentation/fr/feature-heating-failure-detection.md)
19. [L'auto-régulation](documentation/fr/self-regulation.md)
20. [L'apprentissage Auto TPI](documentation/fr/feature-autotpi.md)
21. [Verrouillage / Déverrouillage](documentation/fr/feature-lock.md)
22. [Synchronisation des température](documentation/fr/feature-sync_device_temp.md)
23. [Preset temporisé](documentation/fr/feature-timed-preset.md)
24. [Exemple de réglages](documentation/fr/tuning-examples.md)
25. [Les algorithmes](documentation/fr/algorithms.md)
26. [Documentation de référence](documentation/fr/reference.md)
27. [Dépannage](documentation/fr/troubleshooting.md)
28. [Notes de version](documentation/fr/releases.md)

# Quelques résultats

**Stabilité de la température autour de la cible configurée par preset:** :

![image](documentation/fr/images/results-1.png)

**Cycle de marche/arrêt calculé par l'intégration `over_climate`** :

![image](documentation/fr/images/results-2.png)

**Régulation avec un `over_switch`** :

![image](documentation/fr/images/results-4.png)

**Regulation forte en `over_climate`** :

![image](documentation/fr/images/results-over-climate-1.png)

**Regulation avec contrôle direct de la vanne en `over_climate`** :

![image](documentation/fr/images/results-over-climate-2.png)

# Quelques commentaires sur l'intégration
|                                             |                                             |                                             |
| ------------------------------------------- | ------------------------------------------- | ------------------------------------------- |
| ![testimonial 1](images/testimonials-1.png) | ![testimonial 2](images/testimonials-2.png) | ![testimonial 3](images/testimonials-3.png) |
| ![testimonial 4](images/testimonials-4.png) | ![testimonial 5](images/testimonials-5.png) | ![testimonial 6](images/testimonials-6.png) |


Enjoy !

# ⭐ Star history

[![Star History Chart](https://star-history.dera.page/svg?repos=jmcollin78/versatile_thermostat&type=Date)](https://star-history.dera.page/#jmcollin78/versatile_thermostat&Date)

# Les contributions sont les bienvenues !

Si vous souhaitez contribuer, veuillez lire les [directives de contribution](CONTRIBUTING.md)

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
