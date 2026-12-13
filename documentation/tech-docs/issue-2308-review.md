# Revue de l’issue #2308 — Mise à niveau de Home Assistant et dépréciations

| Élément          | Constat au 13 décembre 2026                                                                                                                                       |
| ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Issue            | [#2308 — Update minimum HA version](https://github.com/jmcollin78/versatile_thermostat/issues/2308), ouverte le 2 décembre 2026 par @bontiv                          |
| Statut           | Ouverte ; étiquettes `enhancement` et `P0` ; responsable @jmcollin78 ; aucun jalon, aucun champ de type, aucune PR associée hors #2314 (fermée sans fusion)        |
| Nature           | Méta-ticket : il ne décrit pas un comportement à corriger mais regroupe des travaux de mise à niveau, annoncés en mars 2027 et **exécutés immédiatement** sur décision du mainteneur |
| Recommandation   | **Retenir et traiter maintenant** : les dépréciations sont migrées dans cette revue, sans relever le minimum de Home Assistant (voir §3.2)                         |
| État de la revue | Rapport validé ; migration implémentée et couverte par un test de non-régression ; la conception retenue est consignée au §7 |

## 1. Résumé et pertinence

L’issue est un méta-ticket volontairement laconique : « Scheduled for March 2027: modify the minimum required version of Home Assistant for Versatile Thermostat and update obsolete code. » Le mainteneur a décidé de ne pas attendre cette échéance et de traiter les anomalies de dépréciation immédiatement, en laissant le relèvement du minimum pour plus tard. Trois sous-issues y sont rattachées :

| Sous-issue | État   | Objet                                                                                                   | Échéance Home Assistant annoncée |
| ---------- | ------ | ------------------------------------------------------------------------------------------------------- | -------------------------------- |
| [#2163](https://github.com/jmcollin78/versatile_thermostat/issues/2163) | ouverte, `P2` | Dépréciations de HA 2026.11 : propriétés de température de l’entité `climate`             | 2027.11                          |
| [#2307](https://github.com/jmcollin78/versatile_thermostat/issues/2307) | ouverte, `P2` | `DeviceInfo.get('model')` cesse de fonctionner                                           | 2027.12                          |
| [#2116](https://github.com/jmcollin78/versatile_thermostat/issues/2116) | fermée, `P1`  | Renommage des entités en place (`async_entity_id_changed`)                               | 2027.11                          |

Le mainteneur a pris le ticket le 13 décembre 2026 (« Je prends le ticket maintenant »). Une PR communautaire (#2314) proposait de corriger #2307 immédiatement en lisant l’attribut plutôt que la clé ; elle a été refusée et fermée sans fusion. Le refus fixe une politique explicite, rappelée au §2, qui conditionne toute la suite de ce rapport.

**Pertinence : élevée et certaine.** Contrairement à beaucoup d’issues de dépréciation, le problème n’est pas hypothétique : l’intégration émet aujourd’hui, à chaque démarrage sous HA 2026.11, six avertissements de dépréciation sur les propriétés de température et un sur une écriture d’attribut. Ces avertissements sont observés dans les journaux locaux du 13 décembre 2026 et sont reproduits dans [#2163](https://github.com/jmcollin78/versatile_thermostat/issues/2163). Ils deviendront des erreurs à l’échéance annoncée par Home Assistant.

Le méta-ticket porte deux travaux distincts qu’il faut planifier ensemble mais qui n’ont pas la même nature :

1. **Un relèvement de contrat** : la version minimale annoncée (`hacs.json`) et la version de développement/test (`requirements_dev.txt`) doivent être alignées sur une version de Home Assistant postérieure aux échéances, ce qui autorise la suppression de tout le code de compatibilité et rend le code lisible ;
2. **Une migration de code** : cesser de fournir les noms dépréciés par Home Assistant et lire l’attribut `DeviceInfo` au lieu de la clé, puis supprimer le code réellement mort.

## 2. Sources et limites

### Sources externes

- [Issue #2308](https://github.com/jmcollin78/versatile_thermostat/issues/2308), [commentaires](https://api.github.com/repos/jmcollin78/versatile_thermostat/issues/2308/comments), [métadonnées](https://api.github.com/repos/jmcollin78/versatile_thermostat/issues/2308) et [sous-issues](https://api.github.com/repos/jmcollin78/versatile_thermostat/issues/2308/sub_issues).
- [Issue #2163](https://github.com/jmcollin78/versatile_thermostat/issues/2163) : journaux de dépréciation de HA 2026.11 fournis par le rapporteur (six avertissements `provides the deprecated …` et un avertissement d’écriture).
- [Issue #2307](https://github.com/jmcollin78/versatile_thermostat/issues/2307) : liste des cinq occurrences de `device_info.get("model")` et journaux HA 2026.12.
- [Issue #2116](https://github.com/jmcollin78/versatile_thermostat/issues/2116) : déjà traitée, rapport de revue disponible dans ce même dossier.
- [PR #2314](https://github.com/jmcollin78/versatile_thermostat/pull/2314) : fermée sans fusion. Le refus de @bontiv énonce la politique de compatibilité du projet : « We don’t want to keep the compatibility with home assistant 2026.xx », pour trois raisons — Core garantit la compatibilité descendante pendant un an, les conditions de compatibilité rendent le code moins lisible, et le nombre d’utilisateurs en retard de version n’est pas significatif. L’auteur de la PR a accepté ce refus.

Recherche GitHub ciblée : aucune autre PR ne référence #2308. Une recherche par mot-clé ne garantit pas l’exhaustivité.

### Sources locales et méthode

- Contrat de version : [version minimale HACS](../../hacs.json), [dépendances de développement](../../requirements_dev.txt), [dépendances de test](../../requirements_test.txt), [manifeste](../../custom_components/versatile_thermostat/manifest.json), [constantes de version de configuration](../../custom_components/versatile_thermostat/const.py#L43-L44), [migration d’entrée](../../custom_components/versatile_thermostat/__init__.py#L303-L433).
- Code concerné : [propriétés de température de `BaseThermostat`](../../custom_components/versatile_thermostat/base_thermostat.py#L1050-L1052), [cible de température](../../custom_components/versatile_thermostat/base_thermostat.py#L1120-L1122), [température courante](../../custom_components/versatile_thermostat/base_thermostat.py#L1220-L1222), [écriture `_attr_target_temperature`](../../custom_components/versatile_thermostat/base_thermostat.py#L1940), [propriétés de `ThermostatOverClimate`](../../custom_components/versatile_thermostat/thermostat_climate.py#L1198-L1230), [lectures de `DeviceInfo`](../../custom_components/versatile_thermostat/vtherm_central_api.py#L183-L220).
- API Home Assistant installée localement : **2026.11.0** (`requirements_dev.txt`), inspectée directement dans l’environnement virtuel du dépôt (`homeassistant/components/climate/entity.py`, `homeassistant/helpers/deprecation.py`, `homeassistant/helpers/device_registry.py`, `homeassistant/components/climate/services.py`, `homeassistant/components/climate/const.py`).
- Vérifications exécutées : lecture des métadonnées de l’issue et des PR via l’API REST publique ; lecture du code par recherche ciblée et comptage par expression régulière ; **expériences** sur l’API 2026.11 installée pour établir le comportement réel du mécanisme de dépréciation (voir §3.2, chaque affirmation de comportement est issue d’une exécution, pas d’une lecture seule).

### Limites

- Seule l’API de Home Assistant **2026.11.0** est disponible localement. Le comportement des versions **2027.x** (celle qui transformera les avertissements en erreurs) n’est **pas** vérifié : il est déduit des messages de Core (`breaks_in_ha_version`).
- L’analyse initiale n’a exécuté aucun test. Les tests cités au §8 ont été exécutés après la migration, dans le cadre de ce lot.
- La version exacte que le mainteneur voudra retenir comme futur plancher n’est écrite nulle part (voir §9).
- Le dépôt local contient des répertoires de plugins **non suivis** par Git. Leur contenu illustre des dépendances réelles mais ne prouve pas ce que font les versions publiées.

## 3. Constats techniques

### 3.1 Où la version de Home Assistant est déclarée

| Emplacement | Valeur actuelle | Rôle |
| ----------- | --------------- | ---- |
| [hacs.json](../../hacs.json) `homeassistant` | `2026.11.0` | Version minimale annoncée aux utilisateurs et validée par HACS |
| [requirements_dev.txt](../../requirements_dev.txt) `homeassistant==` | `2026.11.0` | Version de développement et de test |
| [requirements_test.txt](../../requirements_test.txt) | inclut `requirements_dev.txt` | Version réellement utilisée par la CI de test |
| [manifest.json](../../custom_components/versatile_thermostat/manifest.json) `version` | `12.0.0` | Version de l’intégration, indépendante de HA |
| [manifest.json](../../custom_components/versatile_thermostat/manifest.json) `requirements` / [requirements_dev.txt](../../requirements_dev.txt) | `vtherm_api>=0.14.1` / `vtherm_api >= 0.14.1` | Contrat de plugins, à garder aligné entre les deux fichiers |

L’historique de `hacs.json` montre une pratique stable : le minimum suit d’assez près la version contre laquelle le projet se développe (2025.1.2 → 2025.3.3 → 2025.5.1 → 2025.9.3 → 2025.12.3 → 2026.3.1 → 2026.10.4 → 2026.11.0). La dernière migration de ce type, « Migrate to HA 2026.11.0 », a touché 31 fichiers : les deux fichiers de version, le manifeste, les cinq `CONTRIBUTING`, `tests/conftest.py`, `tests/commons.py`, une vingtaine d’en-têtes de tests, la carte Lovelace de test et le gabarit de demande de fonctionnalité. Un relèvement de minimum est donc un lot de maintenance, pas une ligne de configuration.

`.agents/workflows/release.md` formalise la règle : `hacs.json` porte le minimum annoncé, `requirements_dev.txt` la version de test, et les deux se relèvent ensemble quand le code a besoin d’une API plus récente. Aucune page de `documentation/<lang>/` n’énonce de version minimale : `hacs.json` en est la seule source publique.

### 3.2 Dépréciation des propriétés de température (`climate`)

Home Assistant 2026.11 déclare, sur `ClimateEntity`, des descripteurs `DeprecatedEntityProperty` / `DeprecatedEntityAttr` pour six noms et leurs formes `_attr_` :

| Nom déprécié | Remplacement | Échéance |
| ------------ | ------------ | -------- |
| `temperature_unit` | `native_temperature_unit` | 2027.11 |
| `current_temperature` | `native_current_temperature` | 2027.11 |
| `target_temperature` | `native_target_temperature` | 2027.11 |
| `target_temperature_high` | `native_target_temperature_high` | 2027.11 |
| `target_temperature_low` | `native_target_temperature_low` | 2027.11 |
| `_attr_temperature_unit`, `_attr_current_temperature`, `_attr_target_temperature`, `_attr_target_temperature_high`, `_attr_target_temperature_low` | formes `_attr_native_*` | 2027.11 |

Le mécanisme (`homeassistant/helpers/deprecation.py`) fonctionne à l’exécution, pas à la compilation : à la création de chaque sous-classe, Core inspecte le `__mro__` et, si la classe fournit un nom déprécié sans fournir son remplacement, émet un avertissement et installe une propriété de secours qui fait pointer le nom `native_*` vers l’ancien. Les comportements suivants ont été vérifiés par exécution sur 2026.11.0 :

1. une sous-classe qui ne fournit **que** le nom déprécié émet un avertissement à la définition de classe ;
2. une sous-classe qui fournit **les deux noms** n’émet **aucun** avertissement, et le nom déprécié reste son propre attribut ;
3. une fois la classe migrée, une **lecture** de l’ancien nom émet un nouvel avertissement distinct (« Detected code that reads the deprecated … »), attribué au module qui effectue la lecture — donc au plugin, pas à VTherm, si c’est un plugin qui lit ;
4. une **écriture** dans `_attr_target_temperature` est signalée ; l’écriture dans `_attr_native_target_temperature` ne l’est pas, et la valeur écrite est bien relue ensuite.

Deux conséquences pour le périmètre, et c’est le point le plus délicat de ce lot :

- Migrer la seule définition des propriétés ne suffit pas : si l’ancien nom n’est plus déclaré par VTherm, toute **lecture** de `target_temperature` ou `current_temperature` — par le cœur comme par les six plugins — passe par le descripteur déprécié de Home Assistant et produit un avertissement attribué au lecteur. Les 34 lectures internes et les 23 lectures croisées des gestionnaires devraient alors être réécrites, et les plugins seraient bruyants sans qu’on puisse les corriger depuis ce dépôt.
- À l’inverse, garder l’ancien nom en simple **attribut** d’instance tout en ajoutant les `native_*` supprime l’avertissement mais rend les lectures internes obsolètes : elles renverraient la valeur d’attribut, figée, au lieu de l’état vivant. C’est un défaut silencieux, bien plus grave que l’avertissement évité.

La conception retenue (§7) évite les deux écueils : les deux noms sont des propriétés VTherm, l’ancien déléguant au nouveau.

État mesuré dans le code local **avant** migration :

| Mesure | Valeur |
| ------ | ------ |
| Définitions dépréciées fournies par le cœur | 6 : `BaseThermostat` (`temperature_unit`, `target_temperature`, `current_temperature`) et `ThermostatOverClimate` (les trois mêmes plus `target_temperature_high`, `target_temperature_low`) |
| Écritures dépréciées | 1 : `base_thermostat.py:1940` (`self._attr_target_temperature = self.target_temperature`), signalée en journal |
| Lectures `self.<nom déprécié>` dans le cœur | 34 (25 `target_temperature`, 8 `current_temperature`, 1 `temperature_unit`), réparties sur `thermostat_climate.py`, `thermostat_climate_valve.py`, `base_thermostat.py`, `thermostat_valve.py`, `thermostat_prop.py` |
| Lectures d’un thermostat par un gestionnaire (`self._thermostat.*`, `self._vtherm.*`) | 23 : `feature_auto_start_stop_manager.py` (8), `feature_heating_failure_detection_manager.py` (6), `feature_safety_manager.py` (6), `underlyings.py` (3) |
| Occurrences dans les tests | `target_temperature` 384 (31 fichiers), `current_temperature` 95 (19 fichiers), `temperature_unit` 10 (5 fichiers), `target_temperature_high`/`low` 6 et 5 (2 fichiers) |

Les tests utilisent aussi `ClimateEntity` comme base de doublures : [MockClimate](../../tests/commons.py#L252), [MockUnavailableClimate](../../tests/commons.py#L450) et [MagicMockClimateWithTemperatureRange](../../tests/commons.py#L596) définissaient ou écrivaient les noms dépréciés (`_attr_temperature_unit`, `_attr_target_temperature`, `_attr_current_temperature`, `target_temperature_high`/`low`) ; ils ont suivi la même migration. `MagicMockClimate` est laissé inchangé : c’est un `MagicMock` pur, pas une sous-classe de `ClimateEntity`.

Point de sémantique, résolu et non couvert par un test : le cœur VTherm travaille dans l’unité du système (`self._unit = hass.config.units.temperature_unit`) et `native_temperature_unit` renvoie cette même unité. La conversion d’affichage de Core est donc l’identité, ce qui préserve le comportement en Celsius comme en Fahrenheit, et le réglage `_attr_precision` calculé pour Fahrenheit reste cohérent. Une double conversion serait invisible en Celsius : faute de test Fahrenheit, ce point repose sur le raisonnement, pas sur une mesure (§8).

### 3.3 `DeviceInfo.get("model")`

`DeviceInfo` est déjà une `@dataclass` en 2026.11, accompagnée d’une couche de compatibilité de type `Mapping` (`_DeviceInfoMapping`, avec `get`, `__getitem__`, `items`, `update`). Cette couche est explicitement décrite comme destinée à disparaître ; `.get()` cesse de fonctionner en **2027.12**. Vérifié par exécution : `DeviceInfo(...).model` renvoie la valeur, et renvoie `UNDEFINED` quand le champ n’est pas défini.

Cinq occurrences subsistent, avec des numéros de ligne qui ont dérivé depuis la rédaction de #2307 :

| Fichier | Ligne | Forme |
| ------- | ----- | ----- |
| [`__init__.py`](../../custom_components/versatile_thermostat/__init__.py#L97) | 97 | `if not entity.device_info or entity.device_info.get("model") != DOMAIN` |
| [`feature_central_power_manager.py`](../../custom_components/versatile_thermostat/feature_central_power_manager.py#L287) | 287 | `and entity.device_info.get("model", None) == DOMAIN` |
| [`vtherm_central_api.py`](../../custom_components/versatile_thermostat/vtherm_central_api.py#L183) | 183 | `if entity.device_info and entity.device_info.get("model", None) == DOMAIN` |
| [`vtherm_central_api.py`](../../custom_components/versatile_thermostat/vtherm_central_api.py#L203) | 203 | idem, avec `and entity.use_central_config_temperature` |
| [`vtherm_central_api.py`](../../custom_components/versatile_thermostat/vtherm_central_api.py#L220) | 220 | `if entity.device_info and entity.device_info.get("model", None) == DOMAIN` |

Deux détails de migration, vérifiés par exécution : `bool(DeviceInfo())` est `True` (la couche `Mapping` ne définit pas `__len__`/`__bool__`), donc les tests `if entity.device_info` sont vrais même pour un `DeviceInfo` vide et ne testent pas la présence d’un modèle ; et, quand `model` n’est pas défini, `device_info.model` vaut `UNDEFINED`, qui est différent de `DOMAIN` — la comparaison directe reste donc correcte, sans test d’existence du champ.

En revanche la garde sur `device_info` elle-même **n’est pas du code mort** : `Entity.device_info` renvoie `self._attr_device_info`, qui vaut `None` pour toute entité `climate` d’une autre intégration. `feature_central_power_manager.py` et `vtherm_central_api.py` parcourent **toutes** les entités du composant `climate` de l’instance, pas seulement les VTherm : sans garde, le premier `climate` tiers rencontré lèverait `AttributeError`. Les gardes deviennent donc `entity.device_info is not None and entity.device_info.model == DOMAIN`, et dans `__init__.py` `device_info is None or device_info.model != DOMAIN`.

L’affirmation initiale de ce rapport, qui annonçait des gardes « devenues sans effet », était erronée sur ce point et est corrigée ici.

### 3.4 Ce qui est déjà fait : renommage des entités en place (#2116)

La sous-issue #2116 est fermée et le code la couvre : `async_entity_id_changed` est implémenté pour la chaudière centrale et les thermostats (voir le rapport dédié de ce dossier). Aucun travail résiduel n’est à prévoir sous #2308 de ce côté, sous réserve de la vérification de la matrice de versions lors de la conception.

### 3.5 Code réellement obsolète, supprimé

| Élément | Emplacement d’origine | Constat et suite donnée |
| ------- | --------------------- | ----------------------- |
| `self._enable_turn_on_off_backwards_compatibility = False` | `base_thermostat.py:130` | **Mort** : plus aucune lecture de cet attribut dans HA 2026.11 (vérifié par recherche exhaustive) ; seules trois intégrations Core le définissent encore, par inertie. **Supprimé.** |
| Décorateur `deprecated(message)` | `commons.py:171-186` | **Non utilisé** : aucune importation ni application dans le cœur ni dans les tests ; l’unique méthode dont le nom contient `_deprecated` (`service_set_auto_fan_mode_deprecated`) n’utilise pas ce décorateur. **Supprimé**, avec l’import `warnings` devenu inutile. |
| Marqueurs `# @deprecated` commentés | `base_thermostat.py:2734 et 2740` | Bruit documentaire : `_set_now` et `now` sont **utilisés par les tests** et par le cœur, donc les méthodes restent ; seuls les commentaires sont retirés. **Supprimés.** |
| Clés de configuration `CONF_HEATER*`, `CONF_CLIMATE*`, `CONF_VALVE*` | [const.py:176-186](../../custom_components/versatile_thermostat/const.py#L176-L186) | **Pas obsolètes** : consommées par la migration `version <= 2.00` de [`async_migrate_entry`](../../custom_components/versatile_thermostat/__init__.py#L303-L433). Leur suppression exigerait d’abandonner la migration des entrées les plus anciennes : décision de rupture, pas nettoyage. **Conservées.** |
| Service `set_auto_fan_mode` et son gestionnaire de repli | [climate.py:128](../../custom_components/versatile_thermostat/climate.py#L128), [thermostat_climate.py:1402](../../custom_components/versatile_thermostat/thermostat_climate.py#L1402) | **Pas dans ce périmètre** : c’est un retrait de fonctionnalité au profit du plugin `vtherm_auto_fan_extended`, régi par la règle « retrait en version majeure » de `.agents/context/plugin-api.md`, pas une dépréciation de Home Assistant. **Conservé.** |

### 3.6 Ce qui est faussement candidat au nettoyage

`SUPPORT_FLAGS`, dans [const.py:505](../../custom_components/versatile_thermostat/const.py#L505), inclut `ClimateEntityFeature.TURN_OFF | TURN_ON`. Ces deux valeurs **existent toujours** en 2026.11 et conditionnent l’enregistrement des services `climate.turn_on` / `climate.turn_off` (`homeassistant/components/climate/services.py`). Le cœur implémente `async_turn_on` et `async_turn_off` ; ces drapeaux doivent donc être conservés. Seul l’attribut `_enable_turn_on_off_backwards_compatibility` est mort (§3.5).

De même, aucune autre dépréciation de HA 2026.11 ou 2026.12 n’a été trouvée dans le code VTherm : pas de `async_forward_entry_setup`, pas de `config.units` déprécié, pas d’usage de `ClimateEntityStateAttribute.TEMPERATURE`/`HUMIDITY` (alias dépréciés en 2027.2), pas de constante Home Assistant dépréciée importée. La sous-issue #2163 est donc, en pratique, entièrement couverte par la migration des propriétés de température.

## 4. Compatibilité, exploitation et migration

- **Pas de relèvement du minimum nécessaire.** Vérification décisive faite sur l’API installée : les membres `native_temperature_unit`, `native_current_temperature`, `native_target_temperature`, `native_target_temperature_high` et `native_target_temperature_low` sont des `@cached_property` **déjà présentes en Home Assistant 2026.11**, lisant les attributs `_attr_native_*`. Le minimum annoncé (`2026.11.0`) suffit donc à migrer sans relever `hacs.json` ni `requirements_dev.txt`. Le relèvement du minimum, objet initial du méta-ticket, reste une décision distincte et non traitée ici.
- **Échéances.** Les deux échéances à ne pas dépasser sont **2027.11** (propriétés de température) et **2027.12** (`DeviceInfo.get`). Les traiter maintenant supprime les avertissements de démarrage observés et évite qu’un futur lot doive tout reprendre sous pression.
- **Aucune rupture pour les utilisateurs.** `hacs.json` est inchangé, aucune exclusion d’installation, aucune migration de données : le format des entrées de configuration ([version 2.5](../../custom_components/versatile_thermostat/const.py#L43-L44)) n’est pas touché.
- **Contrat de plugins préservé.** Le protocole public `InterfaceThermostatRuntime` de `vtherm_api` expose `current_temperature` et `target_temperature` ; les six plugins locaux les lisent sur l’instance VTherm. La conception retenue conserve ces deux noms comme propriétés VTherm servies par les `native_*` (§7), donc **aucun plugin n’est à modifier** et `vtherm_api` reste inchangé. `temperature_unit`, `target_temperature_high` et `target_temperature_low` ne figurent pas dans ce protocole : leur renommage est sans effet observable pour les plugins.
- **Documentation et traductions.** Aucun attribut publié ne disparaît : les noms d’attributs d’état (`current_temperature`, `temperature`, `target_temp_high`, `target_temp_low`, `temperature_unit`) sont produits par Home Assistant et restent identiques. Aucune page utilisateur ni traduction n’est à modifier.

## 5. Impacts et risques

| Risque | Gravité | Probabilité | Traitement retenu |
| ------ | ------- | ----------- | ----------------- |
| Oubli d’une lecture interne d’un nom déprécié | Moyenne | Faible | Les deux noms du contrat restent des propriétés VTherm : les 23 lectures croisées et les 34 lectures internes résolvent vers du code VTherm, pas vers les descripteurs dépréciés de Home Assistant. Le test de non-régression verrouille cet état. |
| Double conversion Celsius/Fahrenheit | Élevée (confort et consigne faux) | Faible, non couverte | `native_temperature_unit` renvoie `hass.config.units.temperature_unit`, déjà l’unité de travail du cœur : la conversion d’affichage de Core est l’identité. Aucun test Fahrenheit dédié n’est ajouté dans ce lot. |
| Rupture silencieuse du contrat de plugins | Élevée | Écartée | Les noms du contrat sont conservés ; les noms renommés n’en font pas partie. |
| Tests devenus faux ou bruyants | Moyenne | Traitée | Doublures de [tests/commons.py](../../tests/commons.py) migrées ; les assertions qui portaient sur les noms dépréciés suivent. `MagicMockClimate` est laissé inchangé : c’est un `MagicMock` pur, pas une sous-classe de `ClimateEntity`. |
| Périmètre qui dérive vers des retraits de fonctionnalités | Moyenne | Écartée | Le service `set_auto_fan_mode`, les clés de configuration historiques et leur migration sont explicitement hors périmètre (§3.5). |
| Effet de bord sur les entités `climate` d’autres intégrations | Élevée | Traitée | La garde `device_info is not None` est conservée : les gestionnaires parcourent toutes les entités `climate` de l’instance (§3.3). |

## 6. Périmètre retenu et exécuté

1. **Contrat de version** : inchangé. L’API nécessaire existe dès 2026.11 ; relever `hacs.json` ou `requirements_dev.txt` n’est pas requis par cette migration.
2. **Propriétés de température** : les noms dépréciés ne sont plus fournis par le cœur. `native_temperature_unit`, `native_current_temperature`, `native_target_temperature` sont déclarés par `BaseThermostat` ; `native_target_temperature_high`/`low` par `ThermostatOverClimate`. L’écriture `_attr_target_temperature` est remplacée par `_attr_native_target_temperature`.
3. **Lectures internes** : aucune réécriture n’était nécessaire pour `target_temperature`/`current_temperature` grâce aux propriétés VTherm du §7 ; les lectures directes de l’unité (`sensor.py`, `number.py`, `tpi_history.py`) et de l’attribut personnalisé `temperature_unit` passent par `native_temperature_unit`.
4. **`DeviceInfo`** : `.model` est lu par attribut aux cinq emplacements, la garde `is not None` étant conservée pour les raisons du §3.3.
5. **Code mort** : `_enable_turn_on_off_backwards_compatibility`, le décorateur `deprecated()` et l’import `warnings`, ainsi que les marqueurs `# @deprecated` commentés, sont supprimés (§3.5).
6. **Tests** : doublures de [tests/commons.py](../../tests/commons.py) migrées ; [tests/test_climate_deprecations.py](../../tests/test_climate_deprecations.py) ajouté comme garde de non-régression.

**Hors périmètre, confirmé :** relèvement du minimum de Home Assistant, retrait du service `set_auto_fan_mode` et de son gestionnaire de repli, suppression des clés de configuration historiques et de la migration `version <= 2.00`, extraction de fonctionnalités vers des plugins, modification des algorithmes de chauffage, correction des plugins.

### Alternatives examinées

| Option | Avantages | Inconvénients | Décision |
| ------ | --------- | ------------- | -------- |
| **A. Migration complète avec relèvement du minimum** | Code lisible, aucun code de compatibilité, conforme à la politique du mainteneur | Rupture pour les utilisateurs de HA anciens, non nécessaire ici puisque l’API existe déjà en 2026.11 | **Écartée dans ce lot** : le relèvement reste une décision distincte |
| **B. Corriger en gardant les anciens noms comme simples attributs** | Migration minimale | Les lectures internes retomberaient sur les descripteurs dépréciés de Home Assistant et produiraient des avertissements « reads » attribués au lecteur ; comportement silencieusement faux pour les attributs d’instance | **Écartée** |
| **C. Déclarer les `native_*` en propriétés VTherm et conserver les noms du contrat comme alias VTherm (retenue)** | Aucun avertissement, aucune réécriture des lectures internes ni des plugins, `vtherm_api` inchangé, lectures toujours fraîches | Deux noms pour la même donnée, justifiés par le contrat public | **Retenue** |
| **D. Renommer aussi `target_temperature`/`current_temperature`** | Un seul nom par donnée dans le cœur | Casse le contrat `vtherm_api` et les six plugins ; impose une version majeure de `vtherm_api` et des avertissements « reads » attribués aux plugins tant qu’ils ne sont pas migrés | **Écartée** |
| **E. Attendre mars 2027** | Aucun travail immédiat | Laisse les avertissements de démarrage visibles pendant plus d’un an | **Écartée par décision du mainteneur** |

## 7. Conception retenue

Le mécanisme de dépréciation de Home Assistant 2026.11 (`migrate_deprecated_entity_members`) ne signale une classe que si elle fournit un nom déprécié **sans** son remplacement. Le comportement exact, établi par lecture du code de Core et par expérimentation, est le suivant : si la classe (ou une base) déclare le nom `native_*` correspondant, aucune migration n’est tentée et aucun avertissement n’est émis.

D’où la forme retenue sur `BaseThermostat` :

| Nom | Nature | Rôle |
| --- | ------ | ---- |
| `native_temperature_unit`, `native_current_temperature`, `native_target_temperature` | propriétés VTherm lisant l’état vivant | membre attendu par Home Assistant, seul lu par Core (`state_attributes`, restauration d’état) |
| `current_temperature`, `target_temperature` | propriétés VTherm déléguant aux `native_*` | noms publics du contrat `vtherm_api`, lus par les plugins et par le cœur |
| `native_target_temperature_high`/`low` (`ThermostatOverClimate`) | propriétés VTherm | noms attendus par Home Assistant ; les accesseurs `UnderlyingEntity.target_temperature_high`/`low` sont laissés inchangés car ils lisent des attributs d’état, pas une entité `climate` |

Le point décisif : les deux alias sont des propriétés **de VTherm**, pas les descripteurs dépréciés de Home Assistant. Une lecture de `target_temperature` renvoie donc l’état courant du gestionnaire d’état, et non une valeur d’attribut figée. La variante « garder l’ancien nom en attribut et ajouter les `native_*` » aurait au contraire rendu les lectures internes obsolètes, ce qui aurait été un défaut silencieux bien plus grave que l’avertissement évité.

Vérifié par exécution avant validation : aucune des cinq classes VTherm concernées ne déclenche de message de dépréciation à la création, et les propriétés `native_*` renvoient bien les valeurs attendues.

`UnderlyingEntity` et `VThermState` ne sont pas des `ClimateEntity` : leurs propriétés `temperature_unit`, `target_temperature_high`/`low` et `target_temperature` sont des accesseurs de données ou d’attributs d’état, hors du champ de la dépréciation, et sont laissées inchangées.

## 8. Critères de validation

Vérifiés pour ce lot :

- Aucune sous-classe du cœur ne fournit un nom déprécié sans son remplacement, et les propriétés `native_*` sont bien des propriétés VTherm. Couvert par [tests/test_climate_deprecations.py](../../tests/test_climate_deprecations.py).
- `target_temperature` et `current_temperature` restent déclarés par `BaseThermostat` comme propriétés VTherm et non comme descripteurs de Home Assistant. Couvert par le même fichier.
- `entity.device_info.model` est lu par attribut aux cinq emplacements, y compris pour une entité dont le `device_info` est `None` ou porte un autre `model`. Couvert par le même fichier.
- En configuration Fahrenheit (`US_CUSTOMARY_SYSTEM`), `native_temperature_unit`, `native_current_temperature`, `current_temperature`, `native_target_temperature`, `target_temperature` et `state_attributes` exposent les valeurs en °F sans double conversion, sur `ThermostatOverSwitch` et `ThermostatOverClimate`. Couvert par le même fichier.
- L’initialisation, la lecture des propriétés de température (`native_*`, `current_temperature`, `target_temperature`, `state_attributes`) et la mise à jour de consigne (`async_set_temperature`) sur de vraies instances `ThermostatOverSwitch` et `ThermostatOverClimate` n’émettent aucun avertissement de dépréciation Home Assistant pour `versatile_thermostat`. Couvert par le même fichier.
- Aucune écriture `_attr_target_temperature`/`_attr_current_temperature`/`_attr_temperature_unit` ne subsiste ; aucune création de classe VTherm n’émet de message de dépréciation. Vérifié par recherche et par exécution.
- La suite de tests ciblée puis complète passe, sans nouvel avertissement de dépréciation attribué à `versatile_thermostat`.

Non couverts par ce lot, et donc à prévoir si le besoin est confirmé :

- Un démarrage complet d’instance Home Assistant réelle hors harnais pytest (avec plugins externes chargés) : le cycle d’exécution des entités (création, lectures, modification de consigne) est désormais couvert par test automatisé, pas un démarrage complet d’instance.
- La cohérence du minimum annoncé avec la version de test : sans objet ici, le minimum est inchangé.

## 9. Décisions et suite

**Décisions prises :**

1. **Exécution immédiate** au lieu de mars 2027, sur décision du mainteneur. Le lot traite les dépréciations, pas le relèvement du minimum.
2. **Minimum de Home Assistant inchangé** : l’API `native_*` existe dès 2026.11, donc relever `hacs.json` n’est pas requis. Le relèvement du minimum reste un sujet ouvert distinct, sans urgence liée à ces dépréciations.
3. **Contrat de plugins préservé** : `current_temperature` et `target_temperature` restent des noms publics de VTherm, servis par les `native_*` (§7). Aucune rupture, aucune version majeure de `vtherm_api`.
4. **`_set_now` et `now` conservés** : utilisés par une cinquantaine de fichiers de test ; seuls les marqueurs `# @deprecated` commentés sont retirés.
5. **Nettoyage annexe hors périmètre** : retrait du service `set_auto_fan_mode`, des clés de configuration historiques et de la migration `version <= 2.00`.

**Sujets restant ouverts :**

1. **Version plancher minimale** de Home Assistant : décision distincte, non urgente au vu des échéances 2027.11/2027.12, mais à trancher avant que le code de compatibilité ne s’accumule.
2. **Réponse type aux correctifs spontanés** de la communauté sur ces dépréciations, pour éviter la répétition du cas #2314.

**Suite proposée :** revue du diff par un relecteur indépendant, puis revue post-développement. La spécification fonctionnelle formelle n’a pas été produite : le périmètre est entièrement déterminé par les échéances de Home Assistant et par les décisions ci-dessus, et la conception retenue est consignée au §7.
