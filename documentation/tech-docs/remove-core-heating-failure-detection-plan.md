# Plan de suppression de la fonction cœur heating failure detection

Ce document suit l'avancement du retrait complet de l'implémentation cœur de la fonction **heating failure detection** dans `versatile_thermostat`, désormais fournie par le plugin externe `vtherm_heating_failure_detection` via `vtherm_api`.

## Décisions à valider

- **Migration v2.5 → v2.6 (inchangée)** : on reste sur `CONFIG_MINOR_VERSION = 6` et on enrichit le bloc existant `if version <= 205:` dans `async_migrate_entry` pour retirer les 7 clés obsolètes de `entry.data` (`use_heating_failure_detection_feature`, `use_heating_failure_detection_central_config`, `heating_failure_threshold`, `cooling_failure_threshold`, `heating_failure_detection_delay`, `temperature_change_tolerance`, `failure_detection_enable_template`) et supprimer du registre d'entités Home Assistant l'éventuelle entité cœur orpheline `binary_sensor` (`_heating_failure_state`, plateforme `versatile_thermostat`). Les entrées déjà en 2.6 sont nettoyées au chargement : Home Assistant ne relance pas leur migration.
- **Transition acceptée** : les réglages cœur ne sont pas transférés automatiquement au plugin. La suppression de l'ancienne entrée du registre peut empêcher le plugin de reprendre un identifiant personnalisé, même s'il est déjà installé.
- **Recorder & LLM** :
  - Conservation des attributs `"is_heating_failure_detection_configured"` et `"heating_failure_detection_manager"` en littéraux dans `BaseThermostat._entity_component_unrecorded_attributes` (publiés par le plugin).
  - Conservation de `"heating_failure_detection"` dans `llm/__init__.py` et du diagnostic du plugin `vtherm_heating_failure_detection` dans `llm/diagnostics.py`, avec retrait de la branche legacy `use_heating_failure_detection_feature`. L'origine d'un attribut publié reste `unknown` lorsqu'elle ne peut pas être prouvée, notamment si le plugin n'est pas chargé.
- **Contrat plugin préservé** :
  - `HEATING_FAILURE_DETECTION_STABLE_NAME = "heating_failure_detection"` dans `const.py` ;
  - `BaseThermostat.valve_diagnostics` (exposé par `InterfaceThermostatRuntime` et consommé par le plugin pour le diagnostic de vanne bloquée) ;
  - cycle de vie générique des managers externes (`_external_managers`, `get_feature_manager`, boucle `await manager.refresh_state()` dans `BaseThermostat.async_control_heating`) ;
  - intégration Auto TPI dans `prop_handler_tpi.py` et `auto_tpi_manager.py` (interroge déjà `get_feature_manager(HEATING_FAILURE_DETECTION_STABLE_NAME)` et lit `is_detected`) ;
  - surface `InterfaceThermostatRuntime` utilisée par le plugin (`unique_id`, `now`, `current_temperature`, `target_temperature`, `on_percent`, `requested_hvac_mode`, `vtherm_hvac_mode`, `valve_diagnostics`, `send_event`, `update_custom_attributes`, `async_write_ha_state`) et `EventType.HEATING_FAILURE_EVENT` (défini dans `vtherm_api`).

---

## Suivi d'avancement

### Phase 0 — Branche et suivi
- [x] Créer la branche `feat/remove-core-heating-failure-detection` à partir de `v13`
- [x] Créer `documentation/tech-docs/remove-core-heating-failure-detection-plan.md`

### Phase 1 — Suppression du cœur métier et de l'entité `binary_sensor`
- [x] Supprimer `custom_components/versatile_thermostat/feature_heating_failure_detection_manager.py`
- [x] Mettre à jour `custom_components/versatile_thermostat/const.py` :
  - conserver `CONFIG_MINOR_VERSION = 6` ;
  - ajouter `OBSOLETE_HEATING_FAILURE_DETECTION_KEYS` (les 7 clés obsolètes) ;
  - supprimer les 7 constantes `CONF_*`, leur présence dans les clés de configuration centrale, et les 4 constantes `DEFAULT_*` (`DEFAULT_HEATING_FAILURE_THRESHOLD`, `DEFAULT_COOLING_FAILURE_THRESHOLD`, `DEFAULT_HEATING_FAILURE_DETECTION_DELAY`, `DEFAULT_TEMPERATURE_CHANGE_TOLERANCE`) ;
  - conserver `HEATING_FAILURE_DETECTION_STABLE_NAME = "heating_failure_detection"`.
- [x] Mettre à jour `custom_components/versatile_thermostat/base_thermostat.py` :
  - retirer l'import `FeatureHeatingFailureDetectionManager` ;
  - remplacer `FeatureHeatingFailureDetectionManager.unrecorded_attributes` par `frozenset({"is_heating_failure_detection_configured", "heating_failure_detection_manager"})` ;
  - retirer l'instanciation `self._heating_failure_detection_manager`, son `register_manager(...)`, la propriété `heating_failure_detection_manager`, et le fallback `if not self._external_managers.has_manager(HEATING_FAILURE_DETECTION_STABLE_NAME):` dans `async_control_heating` ;
  - conserver `valve_diagnostics` et la boucle générique de rafraîchissement des managers externes.
- [x] Mettre à jour `custom_components/versatile_thermostat/binary_sensor.py` :
  - retirer l'import `CONF_USE_HEATING_FAILURE_DETECTION_FEATURE`, la création conditionnelle dans `async_setup_entry` et la classe `HeatingFailureBinarySensor`.
- [x] Mettre à jour `custom_components/versatile_thermostat/llm/diagnostics.py` :
  - retirer la branche legacy `elif config.get("use_heating_failure_detection_feature"):` ;
  - conserver tout le support diagnostic du plugin `vtherm_heating_failure_detection` sans affirmer une origine non vérifiée.

### Phase 2 — Migration v2.6 dans `__init__.py`
- [x] Mettre à jour `custom_components/versatile_thermostat/__init__.py` :
  - compléter le bloc `if version <= 205:` dans `async_migrate_entry` pour supprimer les clés `OBSOLETE_HEATING_FAILURE_DETECTION_KEYS` de `entry.data` et nettoyer l'entité cœur orpheline `binary_sensor` (`_heating_failure_state`) du registre d'entités Home Assistant.
  - appliquer également ce nettoyage de manière idempotente au chargement d'une entrée déjà en 2.6, avant l'enregistrement de son écouteur de mise à jour ; ne jamais supprimer les entités du plugin.

### Phase 3 — Suppression du ConfigFlow, des schémas et des traductions
- [x] Mettre à jour `custom_components/versatile_thermostat/config_schema.py` :
  - retirer `CONF_USE_HEATING_FAILURE_DETECTION_FEATURE` des 3 schémas de sélection des fonctionnalités ;
  - supprimer `STEP_CENTRAL_HEATING_FAILURE_DETECTION_SCHEMA` et `STEP_HEATING_FAILURE_DETECTION_SCHEMA`.
- [x] Mettre à jour `custom_components/versatile_thermostat/config_flow.py` :
  - retirer `HEATING_FAILURE_DETECTION_PLUGIN_LINK_PLACEHOLDER`, `HEATING_FAILURE_DETECTION_PLUGIN_LINK` et leurs entrées dans `_placeholders` (`__init__` et `OptionsFlowHandler.async_step_init`) ;
  - retirer l'initialisation dans `_init_feature_flags` et l'entrée de menu dans `async_step_menu` ;
  - supprimer `async_step_heating_failure_detection` et `async_step_spec_heating_failure_detection`.
- [x] Nettoyer les 13 fichiers `custom_components/versatile_thermostat/translations/*.json` (`cs`, `de`, `el`, `en`, `es`, `fr`, `it`, `ja`, `pl`, `ru`, `sk`, `zh-Hans`, `zh-Hant`) :
  - entrées `menu_options.heating_failure_detection`, `features.data/data_description.use_heating_failure_detection_feature`, étapes `heating_failure_detection` (dans `config` et `options`), et `entity.binary_sensor.heating_failure_state`.

### Phase 4 — Nettoyage et adaptation des tests
- [x] Supprimer `tests/test_heating_failure_detection.py`
- [x] Adapter `tests/const.py` (retirer `CONF_USE_HEATING_FAILURE_DETECTION_FEATURE`)
- [x] Adapter `tests/test_config_flow.py` (retirer `CONF_USE_HEATING_FAILURE_DETECTION_FEATURE`)
- [x] Adapter `tests/test_auto_tpi.py` (conserver `test_should_learn_heating_failure`, convertir `test_auto_tpi_receives_the_core_heating_failure` vers un faux manager externe `heating_failure_detection`)
- [x] Adapter `tests/test_external_feature_manager.py` (adapter `test_heating_failure_detection_prefers_the_plugin_over_the_core` sans manager cœur)
- [x] Vérifier `tests/test_unrecorded_attributes.py` (les attributs non enregistrés restent bien présents sur `BaseThermostat`)
- [x] Adapter `tests/test_llm_diagnostics.py` (retirer le cas legacy `use_heating_failure_detection_feature` et conserver les assertions sur l'origine non prouvée du diagnostic)
- [x] Vérifier `tests/test_llm_central_configuration.py`
- [x] Enrichir `tests/test_migration.py` (entrées 2.5 et déjà en 2.6, suppression des 7 clés, nettoyage ciblé du registre, idempotence et préservation des entités du plugin).

### Phase 5 — Documentation (5 langues) et mémoire `.agents/`
- [x] Supprimer `documentation/{en,fr,de,cs,pl}/feature-heating-failure-detection.md`
- [x] Supprimer `documentation/{en,fr,de,cs,pl}/images/config-heating-failure-detection.png`
- [x] Mettre à jour `README.md`, `README-fr.md`, `README-de.md`, `README-cs.md`, `README-pl.md`
- [x] Mettre à jour `documentation/{en,fr,de}/presentation.md` et `documentation/{en,fr,de}/base-attributes.md` (et vérifier les autres pages en `de`/`pl`/`cs`)
- [x] Mettre à jour la mémoire `.agents/` (`status.md`, `decisions.md`, `architecture.md`, `config-flow.md`, `plugin-api.md`, `runtime-flow.md`, `diagnostics.md`, `workflows/testing.md`)

### Vérification finale
- [x] Exécuter les tests ciblés (`pytest`)
- [x] Exécuter la suite complète (`pytest -q tests`) en arrière-plan
- [x] Tests manuels utilisateur validés (comportement fonctionnel OK)
- [x] Vérifications statiques (grep cœur, validité JSON des 13 traductions, liens cassés documentation ; `check_memory.py` sans erreur sur nos modifications, 14 erreurs préexistantes de synchronisation des profils Copilot/Claude hors périmètre)
- [x] Correctif rétrocompatible `Undefined` / `UNDEFINED` dans `commons.py` (suppression du warning de dépréciation HA 2026.12+)

La suite complète a réussi : **1 661 tests réussis, 19 ignorés**. Les tests ciblés du plugin ont également réussi : **37 tests réussis**.
