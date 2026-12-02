# Plan technique — Messages de dépréciation dans les formulaires de configuration

| Élément              | Valeur                                                                                                         |
| -------------------- | -------------------------------------------------------------------------------------------------------------- |
| Statut               | Implémenté et validé sur une instance Home Assistant de test ; note de version 11.0.0 rédigée                   |
| Version              | 1.2                                                                                                            |
| Date                 | 2026-12-02                                                                                                     |
| Version cible        | 11.0.0 (`manifest.json`)                                                                                       |
| Périmètre            | `config_flow.py`, `translations/*.json`, `documentation/<lang>/*.md`                                           |
| Hors périmètre       | `config_schema.py`, logique d'exécution des features, migration de configuration, `switch.py`                  |
| Nature du changement | Message informatif uniquement : aucune activation bloquée, aucune migration forcée, aucun comportement modifié |

## 1. Objectif

Indiquer à l'utilisateur, au moment où il configure son thermostat, que deux fonctionnalités du cœur sont **dépréciées** et **remplacées par un plugin** :

1. `auto start and stop` ;
2. `heating failure detection`.

Et ajouter une note explicative sur l'entité de configuration **`Follow underlying temp change`**, dont le comportement est aujourd'hui décrit uniquement dans la documentation.

Le message est purement informatif. Il comporte un lien profond vers le plugin concerné dans le catalogue `versatile-thermostat.org/en/plugins/`.

## 2. Constats vérifiés

Tous les points ci-dessous ont été vérifiés par lecture du code avant rédaction de ce plan.

| Élément observé                                                                     | Preuve                                                                                                                                                                                                                                                                                          |
| ----------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Un mécanisme de lien de plugin existe déjà et est injecté dans tous les formulaires | `config_flow.py` : `PLUGINS_LINK`, `PLUGINS_LINK_PLACEHOLDER`, alimentés par `self._placeholders` dans `VersatileThermostatBaseConfigFlow.__init__` et `VersatileThermostatOptionsFlowHandler.async_step_init`, transmis à `async_show_form` / `async_show_menu` via `description_placeholders` |
| Ce mécanisme est déjà utilisé dans une traduction                                   | `translations/en.json` : `proportional_function` contient `{plugins_link}`                                                                                                                                                                                                                      |
| L'étape `auto_start_stop` n'a **aucune** traduction                                 | Aucun bloc `step.auto_start_stop` dans aucun des 13 fichiers ; aucun `auto_start_stop_level` nulle part                                                                                                                                                                                         |
| L'étape `features` n'a **pas** de `data_description`                                | `config.step.features` et `options.step.features` ne contiennent que `title`, `description`, `data`                                                                                                                                                                                             |
| L'étape `heating_failure_detection` a bien une `description`                        | Présente dans les arbres `config` et `options` (même `step_id` pour la variante `spec_`)                                                                                                                                                                                                        |
| L'étape `type` est partagée par switch, valve et climate                            | `async_step_type` sélectionne le schéma selon `CONF_THERMOSTAT_TYPE` mais conserve `step_id="type"`                                                                                                                                                                                             |
| `Follow underlying temp change` n'est pas une option de ConfigFlow                  | C'est l'entité `FollowUnderlyingTemperatureChange` de `switch.py`, créée pour tout `over_climate`                                                                                                                                                                                               |
| Son nom est en dur et n'a pas de `translation_key`                                  | `switch.py` : `self._attr_name = "Follow underlying temp change"` ; aucune entrée `entity.switch.*` dans les traductions                                                                                                                                                                        |
| Le plugin heating failure detection est une intégration séparée                     | `custom_components/vtherm_heating_failure_detection/manifest.json`                                                                                                                                                                                                                              |
| Le site ne permet pas de vérifier l'ancre du plugin auto start/stop                 | Page rendue côté client ; ancres connues pour les autres plugins sous la forme `#jmcollin78/<domaine>`                                                                                                                                                                                          |
| `.agents/context/status.md` documente déjà ces deux extractions                     | Ligne « Heating failure detection » et ligne « Auto start/stop »                                                                                                                                                                                                                                |

## 3. Décisions

| Sujet                      | Décision                                                                                                                                      |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| Portée du message          | Informatif. Aucune case désactivée, aucune exception levée, aucune migration, aucun changement de comportement.                               |
| Emplacements UI            | Description des étapes `auto_start_stop` et `heating_failure_detection`, aide des cases à cocher de `features`, libellés des entrées de menu. |
| Note « Follow underlying » | Texte d'aide dans l'étape `type`, affiché uniquement pour `CONF_THERMOSTAT_CLIMATE`, plus la documentation.                                   |
| Cible des liens            | Lien profond par plugin, plutôt que la page générique déjà utilisée par `plugins_link`.                                                       |
| Locale des liens           | `en`, comme le `plugins_link` existant ; la formulation traduite reste dans chaque fichier de langue.                                         |
| Mécanisme de placeholder   | Extension de `self._placeholders`, aucun nouveau paramètre de `generic_step`.                                                                 |
| `switch.py`                | Aucune modification. Pas de `translation_key`, pas de renommage : les `entity_id` et les tests existants restent valides.                     |

**Pourquoi un placeholder et pas un texte figé dans la traduction** : la même chaîne doit être répétée 26 fois (13 langues × 2 arbres). Un placeholder centralise les deux URL dans le code Python, évite les fautes de recopie et permet de corriger une URL en un seul endroit.

## 4. Conception détaillée

### 4.1 Nouvelles constantes et placeholders

Dans `config_flow.py`, à côté des constantes existantes :

- `AUTO_START_STOP_PLUGIN_LINK` — lien Markdown vers `https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_auto_start_stop`, libellé `vtherm_auto_start_stop` ;
- `HEATING_FAILURE_DETECTION_PLUGIN_LINK` — lien Markdown vers `https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection`, libellé `vtherm_heating_failure_detection` ;
- clés de placeholder correspondantes : `auto_start_stop_plugin_link`, `heating_failure_detection_plugin_link`, `follow_underlying_note`.

Les trois clés sont ajoutées avec une valeur par défaut dans **les deux** dictionnaires `self._placeholders` (`__init__` de la classe de base et `async_step_init` de l'OptionsFlow). Une clé absente du dictionnaire produirait un placeholder non substitué dans le formulaire ; la valeur par défaut est donc obligatoire.

### 4.2 Note conditionnelle sur l'étape `type`

`async_step_type` renseigne `follow_underlying_note` **avant** l'appel à `generic_step` :

- type `CONF_THERMOSTAT_CLIMATE` : texte de la note, préfixé par `"\n\n"` ;
- tout autre type : chaîne vide.

La traduction de `type.description` reste inchangée et se termine par `{follow_underlying_note}`. Le préfixe `\n\n` est porté par la valeur du placeholder, pas par la traduction : un type non climate ne laisse ainsi aucune ligne vide en fin de paragraphe.

Contrainte de forme : `async_step_type` est aussi traversée lors de la création (`CONF_THERMOSTAT_TYPE` déjà renseigné). La valeur doit être recalculée à chaque passage, sans dépendre d'un état résiduel.

### 4.3 Contenu proposé des messages (anglais, source)

Les textes ci-dessous sont les chaînes de référence de `en.json`. Ils sont courts : la description d'une étape est déjà chargée, et l'étape `type` est longue.

**Case à cocher (`step.features.data_description`)**

- `use_auto_start_stop_feature` : *"Deprecated: this feature is being replaced by the `vtherm_auto_start_stop` plugin. Core configuration keeps working, but new installations should use the plugin."*
- `use_heating_failure_detection_feature` : *"Deprecated: this feature is being replaced by the `vtherm_heating_failure_detection` plugin. Core configuration keeps working, but new installations should use the plugin."*

Chacune suivie du lien.

**Étape `auto_start_stop`** (bloc entier à créer)

- `title` : `"Auto start and stop - {name}"` dans l'arbre `options`, `"Auto start and stop"` dans l'arbre `config`, conformément au reste du fichier ;
- `description` : *"Deprecated feature, replaced by the … plugin."* + lien + *"The detection level below is still applied by the core while the feature stays enabled."* ;
- `data.auto_start_stop_level` : *"Detection level"*.

**Étape `heating_failure_detection`**

La `description` existante est conservée, suivie de : *"Deprecated feature, replaced by the … plugin."* + lien.

**Entrées de menu (`step.menu.menu_options`)**

`auto_start_stop` et `heating_failure_detection` reçoivent le suffixe `" (deprecated)"`.

**Note « Follow underlying »**

> *"The `Follow underlying temp change` switch of this VTherm copies setpoint and mode changes made on the underlying device. Both sides then command the device, which may cause conflicts. See the documentation before enabling it."*

Le paragraphe rappelle que l'entité est un `switch` de catégorie configuration et qu'elle n'existe que pour `over_climate`.

### 4.4 Ce qui n'est pas modifié

- `config_schema.py` : aucun champ, aucun schéma. Les placeholders sont purement présentationnels.
- `switch.py` : le nom de l'entité reste `Follow underlying temp change`.
- `const.py`, `__init__.py`, `config_entries` : aucune constante de configuration, aucune migration, `CONFIG_VERSION` et `CONFIG_MINOR_VERSION` inchangés.
- `services.yaml` : aucun service concerné.

## 5. Modifications par fichier

| Fichier                                                       | Nature                                                                                                                                                                                          |
| ------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `custom_components/versatile_thermostat/config_flow.py`       | Constantes de lien, trois clés de placeholder dans les deux `_placeholders`, valorisation conditionnelle dans `async_step_type` (fait)                                                          |
| `custom_components/versatile_thermostat/translations/en.json` | `features.data_description` (création), `auto_start_stop` (création complète), `heating_failure_detection.description`, `type.description`, `menu.menu_options`, dans `config` **et** `options` |
| `custom_components/versatile_thermostat/translations/*.json`  | Mêmes clés dans les 12 autres langues                                                                                                                                                           |
| `documentation/<lang>/feature-auto-start-stop.md`             | Bloc `[!IMPORTANT]` de dépréciation avec lien                                                                                                                                                   |
| `documentation/<lang>/feature-heating-failure-detection.md`   | Bloc `[!IMPORTANT]` existant reformulé en dépréciation explicite                                                                                                                                |
| `documentation/<lang>/over-climate.md`                        | Section « Follow Underlying Temperature Changes » complétée                                                                                                                                     |
| `documentation/<lang>/reference.md`                           | `use_auto_start_stop_feature` marqué déprécié                                                                                                                                                   |
| `documentation/<lang>/releases.md`                            | Puce ajoutée en item 3 de `## Release 11.0` (fait)                                                                                                                                              |
| `.agents/context/config-flow.md`                              | Piège durable : `auto_start_stop` sans traduction, pattern des placeholders                                                                                                                     |
| `.agents/context/decisions.md`                                | Décision : liens profonds, message non bloquant, pas de `translation_key`                                                                                                                       |

Langues : `en`, `fr`, `de`, `cs`, `pl` pour la documentation ; les 13 fichiers de traduction pour l'interface.

## 6. Traductions : points de vigilance

1. Les arbres `config` et `options` doivent rester identiques ; une clé ajoutée d'un seul côté laisse l'un des deux formulaires sans libellé.
2. `{name}` et `\n` doivent être préservés à l'identique.
3. Les placeholders `{auto_start_stop_plugin_link}`, `{heating_failure_detection_plugin_link}` et `{follow_underlying_note}` ne se traduisent pas.
4. Plusieurs fichiers sont déjà incomplets (voir `.agents/workflows/docs-i18n.md`) : ajouter les clés manquantes d'une section touchée, sans dégrader les autres.
5. Le script de comparaison de clés de `.agents/workflows/docs-i18n.md` sert de contrôle, ainsi que la validation JSON de chaque fichier modifié.
6. Aucun test automatisé ne vérifie la parité des traductions ; la vérification est manuelle.

## 7. Vérification

| Étape | Commande ou contrôle                                             | Attendu                                                                                                                       |
| ----- | ---------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| 1     | `python3 -c "import json; ..."` sur chaque fichier modifié       | JSON valide                                                                                                                   |
| 2     | Script de diff de clés (`docs-i18n.md`)                          | Aucune nouvelle clé manquante en `en` et `fr`                                                                                 |
| 3     | `pytest -q tests/test_config_flow.py`                            | Aucune régression ; les enchaînements d'étapes sont inchangés                                                                 |
| 4     | `pytest -q tests/test_migration.py`                              | Aucune régression (aucune migration ajoutée)                                                                                  |
| 5     | `./container hassfest`                                           | Traductions acceptées                                                                                                         |
| 6     | Contrôle manuel, options flow d'un `over_climate`                | Aide visible dans `features`, notes dans `auto_start_stop`, `heating_failure_detection` et `type` ; entrées de menu suffixées |
| 7     | Contrôle manuel, options flow d'un `over_switch` ou `over_valve` | Étape `type` sans la note ; pas d'entrée `auto_start_stop` au menu                                                            |
| 8     | Contrôle manuel, flow de création d'une configuration centrale   | Étape `heating_failure_detection` centrale avec la note                                                                       |

Les tests existants vérifient les `menu_options` par égalité de liste : le suffixe « (deprecated) » porte sur le **libellé**, pas sur la clé, donc aucune assertion n'est touchée. Confirmé à l'implémentation : aucune assertion n'a été modifiée.

### Résultats

| Étape | Résultat                                                                                                                                                                                                   |
| ----- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1     | 13 fichiers JSON valides                                                                                                                                                                                   |
| 2     | Aucune clé nouvelle manquante : 13 langues × 2 arbres couverts                                                                                                                                             |
| 3     | `tests/test_config_flow.py` : aucune régression                                                                                                                                                            |
| 4     | `tests/test_migration.py` : aucune régression                                                                                                                                                              |
| 5     | Non exécutable dans l'environnement de développement (`hassfest` absent, hors périmètre du changement) ; équivalent structurel contrôlé : sections de premier niveau identiques à `en.json` sur 13 fichiers |
| 6     | Validé sur une instance Home Assistant de test                                                                                                                                                             |
| 7     | Validé sur une instance Home Assistant de test                                                                                                                                                             |
| 8     | Validé sur une instance Home Assistant de test                                                                                                                                                             |

Jeu de tests ciblé exécuté après implémentation : `test_config_flow`, `test_migration`, `test_auto_start_stop`, `test_heating_failure_detection` — 93 passés, 1 ignoré, aucune erreur.

Les étapes 6 à 8, non couvertes par les tests unitaires, ont été validées manuellement sur une instance Home Assistant de test.

## 8. Risques identifiés

| Risque                                         | Effet                                            | Parade                                                                        |
| ---------------------------------------------- | ------------------------------------------------ | ----------------------------------------------------------------------------- |
| Placeholder absent du dictionnaire             | Texte brut `{follow_underlying_note}` affiché    | Valeur par défaut dans les deux `_placeholders`                               |
| Étape `type` partagée                          | Note affichée sur un thermostat `over_switch`    | Valorisation conditionnelle sur `CONF_THERMOSTAT_TYPE`                        |
| Bloc `auto_start_stop` créé d'un seul côté     | Formulaire de création ou d'édition sans libellé | Ajout dans les deux arbres, contrôle par diff de clés                         |
| Ancre du plugin auto start/stop                | Lien mort                                        | Levé : ancre `#jmcollin78/vtherm_auto_start_stop` vérifiée sur le site public |
| Traduction du suffixe « (deprecated) » oubliée | Incohérence visuelle entre langues               | Checklist par langue                                                          |

## 9. Ordre d'implémentation

1. Constantes et placeholders dans `config_flow.py`.
2. `en.json`, arbre `config` puis arbre `options`.
3. Propagation aux 12 autres langues.
4. Documentation des cinq langues.
5. Vérifications de la section 7.
6. Mise à jour de `.agents/context/config-flow.md` et `.agents/context/decisions.md`.

Le code Python ne dépend pas des traductions : l'étape 1 peut être relue et testée seule, les formulaires affichant les clés brutes tant que l'étape 2 n'est pas faite.

## 10. Questions ouvertes

Aucune. L'ancre `#jmcollin78/vtherm_auto_start_stop` a été confirmée sur le site public.

## 11. Version cible et notes de version

Version cible : **11.0.0**, celle de `manifest.json` (`custom_components/versatile_thermostat/manifest.json`).

La section `## Release 11.0` existe déjà dans les cinq fichiers `documentation/<lang>/releases.md` et est la section en cours. L'entrée est ajoutée en item 3 de cette section, après « Auto TPI rewritten » et « TPI thresholds ». Le titre reste `## Release 11.0` : `.agents/workflows/release.md` impose la forme `## Release X.Y`, le `X.Y.Z` complet ne servant qu'au tag et au `manifest.json`.

Le texte de la puce, dans les cinq langues :

- décrit les deux fonctionnalités dépréciées et nomme les deux plugins avec un lien profond ;
- précise que la configuration du cœur continue de fonctionner sans changement (message informatif) ;
- mentionne que les formulaires et les entrées de menu renvoient vers le catalogue ;
- renvoie, pour l'entité `Follow underlying temp change`, vers le formulaire « Entités liées » et vers la section correspondante de `over-climate.md`, avec une ancre propre à chaque langue.

Cette entrée est déjà rédigée et présente sur la branche `feature/deprecated-feature-config-flow-messages`. Le reste du plan (ConfigFlow, traductions, autres pages de documentation) reste à implémenter.
