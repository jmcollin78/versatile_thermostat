# Plan de suppression de la fonction cœur auto-fan

Ce document suit l'avancement du retrait complet de l'implémentation cœur de la fonction **auto-fan** (`over_climate`) dans `versatile_thermostat`, désormais fournie par le plugin externe `vtherm_auto_fan_extended` via `vtherm_api`.

> Note : la fonction auto-fan n'était pas portée par un fichier `feature_*_manager.py` dédié mais intégrée directement dans `ThermostatOverClimate` (`thermostat_climate.py`) avec une surcharge dans `ThermostatOverClimateValve` (`thermostat_climate_valve.py`), un champ dans `config_schema.py`, des constantes dans `const.py` et un service `versatile_thermostat.set_auto_fan_mode`.

## Décisions validées

- **Migration v2.5 → v2.6 (inchangée)** : on reste sur `CONFIG_MINOR_VERSION = 6` et on enrichit le bloc existant `if version <= 205:` dans `async_migrate_entry` pour retirer la clé obsolète `auto_fan_mode` (`OBSOLETE_AUTO_FAN_KEYS`) de `entry.data`. Les entrées déjà en 2.6 sont également nettoyées de manière idempotente au chargement dans `async_setup_entry` (avec un avertissement dans les logs uniquement si une valeur active autre que `auto_fan_none` était configurée). Aucune entité cœur n'étant créée par auto-fan, aucun nettoyage du registre d'entités n'est nécessaire.
- **Transition des réglages** : la valeur historique n'est pas transférée automatiquement ; les utilisateurs doivent installer et configurer le plugin. Les anciennes versions du plugin qui lisaient cette valeur comme solution de repli ne la retrouveront plus après migration.
- **Service `versatile_thermostat.set_auto_fan_mode`** : suppression complète du service cœur (déjà déprécié au profit du plugin `vtherm_auto_fan_extended`) dans `climate.py`, `services.yaml` et `thermostat_climate.py`.
- **Recorder & LLM** :
  - Ajout de `"auto_fan"` dans `ThermostatOverClimate._entity_component_unrecorded_attributes` afin d'exclure du Recorder la section d'attributs publiée par `vtherm_auto_fan_extended`.
  - Conservation du support diagnostic du plugin `vtherm_auto_fan_extended` dans `llm/diagnostics.py` (aucune branche legacy cœur n'y existe).
- **Contrat `vtherm_api` préservé pour `vtherm_auto_fan_extended`** :
  - Cycle de vie générique des feature managers externes (`_external_managers`, `get_feature_manager`, `_load_external_feature_managers`, `async_start_new_external_managers`) ;
  - Surface `InterfaceThermostatRuntime` consommée par le plugin : `name`, `unique_id`, `entity_id`, `hass`, `entry_infos`, `current_temperature`, `target_temperature`, `regulated_target_temperature`, `vtherm_hvac_mode`, `underlying_fan_modes`, `async_set_underlying_fan_mode`, `update_custom_attributes`, `async_write_ha_state` ;
  - Support fan natif du thermostat `over_climate` : `fan_mode`, `fan_modes`, `async_set_fan_mode` dans `thermostat_climate.py`, et `UnderlyingClimate.set_fan_mode` (y compris la temporisation après `set_temperature`) dans `underlyings.py` ;
  - Événements/observations génériques (`ExternalCommandKind.FAN_MODE`, `UnderlyingObservationKind.FAN_MODE`).
- **Préservation du test de délai `set_fan_mode`** : portage du scénario de temporisation de `UnderlyingClimate.set_fan_mode` après `set_temperature` (actuellement dans `tests/test_auto_fan_mode.py`) vers `tests/test_overclimate.py` avant suppression de `tests/test_auto_fan_mode.py`.

---

## Suivi d'avancement

### Phase 0 — Branche et suivi
- [x] Créer la branche `feat/remove-core-auto-fan` à partir de `v13`
- [x] Créer `documentation/tech-docs/remove-core-auto-fan-plan.md`

### Phase 1 — Suppression du cœur métier et du service `set_auto_fan_mode`
- [x] Mettre à jour `custom_components/versatile_thermostat/const.py` :
  - conserver `CONFIG_MINOR_VERSION = 6` ;
  - ajouter `OBSOLETE_AUTO_FAN_KEYS = ("auto_fan_mode",)` ;
  - supprimer `CONF_AUTO_FAN_MODE`, `CONF_AUTO_FAN_NONE`, `CONF_AUTO_FAN_LOW`, `CONF_AUTO_FAN_MEDIUM`, `CONF_AUTO_FAN_HIGH`, `CONF_AUTO_FAN_TURBO`, `CONF_AUTO_FAN_MODES`, `AUTO_FAN_DTEMP_THRESHOLD`, `AUTO_FAN_DEACTIVATED_MODES`, `SERVICE_SET_AUTO_FAN_MODE`.
- [x] Mettre à jour `custom_components/versatile_thermostat/thermostat_climate.py` :
  - supprimer `AUTO_FAN_PLUGIN_DOMAIN` et `AUTO_FAN_PLUGIN_TARGET_VTHERM_KEY` ;
  - ajouter `"auto_fan"` dans `_entity_component_unrecorded_attributes` (section publiée par le plugin) ;
  - supprimer les attributs d'état `_auto_fan_mode`, `_current_auto_fan_mode`, `_auto_activated_fan_mode`, `_auto_deactivated_fan_mode` et leur lecture depuis `entry_infos` ;
  - supprimer `_send_auto_fan_mode`, `choose_auto_fan_mode`, son appel dans `async_startup` et son appel dans `async_control_heating` ;
  - retirer les 4 clés `auto_fan_mode`, `current_auto_fan_mode`, `auto_activated_fan_mode`, `auto_deactivated_fan_mode` de `vtherm_over_climate` dans `update_custom_attributes` ;
  - supprimer la propriété `auto_fan_mode` ainsi que `service_set_auto_fan_mode` et `service_set_auto_fan_mode_deprecated` ;
  - **conserver** `underlying_fan_modes`, `async_set_underlying_fan_mode`, `fan_mode`, `fan_modes`, `async_set_fan_mode` (contrat `vtherm_api` et pilotage natif).
- [x] Mettre à jour `custom_components/versatile_thermostat/thermostat_climate_valve.py` :
  - supprimer la surcharge `choose_auto_fan_mode`.
- [x] Mettre à jour `custom_components/versatile_thermostat/climate.py` et `custom_components/versatile_thermostat/services.yaml` :
  - retirer l'enregistrement et la déclaration du service `set_auto_fan_mode`.
- [x] Vérifier `custom_components/versatile_thermostat/underlyings.py` :
  - conserver `UnderlyingClimate.set_fan_mode` (et sa temporisation) sans aucune dépendance à `auto_fan`.

### Phase 2 — Migration v2.6 dans `__init__.py`
- [x] Mettre à jour `custom_components/versatile_thermostat/__init__.py` :
  - dans `async_migrate_entry` (`if version <= 205:`), supprimer `OBSOLETE_AUTO_FAN_KEYS` de `entry.data` (avec log warning si une valeur active était configurée) ;
  - dans `async_setup_entry`, appliquer ce même nettoyage de façon idempotente pour les entrées déjà en 2.6.

### Phase 3 — Suppression du ConfigFlow, du schéma et des traductions
- [x] Mettre à jour `custom_components/versatile_thermostat/config_schema.py` :
  - retirer le champ `CONF_AUTO_FAN_MODE` de `STEP_THERMOSTAT_CLIMATE`.
- [x] Nettoyer les 13 fichiers `custom_components/versatile_thermostat/translations/*.json` (`cs`, `de`, `el`, `en`, `es`, `fr`, `it`, `ja`, `pl`, `ru`, `sk`, `zh-Hans`, `zh-Hant`) :
  - retirer `auto_fan_mode` dans `config.step.climate.{data,data_description}` et `options.step.climate.{data,data_description}` ;
  - retirer le sélecteur `selector.auto_fan_mode`.

### Phase 4 — Nettoyage et adaptation des tests
- [x] Porter le test de délai `UnderlyingClimate.set_fan_mode` après `set_temperature` vers `tests/test_overclimate.py` (en appelant `async_set_underlying_fan_mode` directement)
- [x] Supprimer `tests/test_auto_fan_mode.py`
- [x] Retirer les références à `CONF_AUTO_FAN_MODE` / `CONF_AUTO_FAN_*` dans :
  - `tests/const.py`
  - `tests/test_config_flow.py`
  - `tests/test_overclimate.py`
  - `tests/test_overclimate_valve.py`
  - `tests/test_overclimate_sync_device_temp.py`
  - `tests/test_auto_regulation.py`
  - `tests/test_auto_start_stop.py`
  - `tests/test_bugs.py`
  - `tests/test_central_boiler.py`
  - `tests/test_inhibition.py`
  - `tests/test_power.py`
  - `tests/test_recalibrate_valves.py`
  - `tests/test_swing_mode.py`
- [x] Mettre à jour `tests/test_unrecorded_attributes.py` (vérifier l'exclusion de `"auto_fan"` sur `ThermostatOverClimate`)
- [x] Enrichir `tests/test_migration.py` (nettoyage de `auto_fan_mode` sur entrées 2.5 et 2.6, avertissement si valeur active, idempotence)
- [x] Vérifier `tests/test_external_feature_manager.py`, `tests/test_external_runtime_contracts.py` et `tests/test_llm_diagnostics.py` (contrat `vtherm_api` et diagnostic plugin préservés)
- [x] Vérifier l'intégration du plugin réel dans `tests/test_auto_fan_plugin_integration.py` ainsi que ses tests de sélection et de factory

### Phase 5 — Documentation (5 langues) et mémoire `.agents/`
- [x] Mettre à jour la documentation utilisateur dans les 5 langues (`en`, `fr`, `de`, `pl`, `cs`) :
  - `documentation/{en,fr,de,pl,cs}/over-climate.md` (retirer l'option de configuration cœur `auto_fan_mode`, renvoyer vers le plugin `vtherm_auto_fan_extended`) ;
  - `documentation/{en,fr,de,pl,cs}/reference.md` (retirer le service `set_auto_fan_mode` et les attributs cœur `auto_fan_*`) ;
  - `documentation/en/presentation.md` et `documentation/{en,fr}/feature-llm-mcp.md` si des mentions de l'auto-fan cœur y figurent.
- [x] Documenter dans `CHANGELOG.md` la suppression de l'action et l'absence de transfert automatique des réglages.
- [x] Mettre à jour la mémoire `.agents/` :
  - `context/status.md` (retirer Auto fan du tableau des features encore dans le core) ;
  - `context/decisions.md` (ajouter la décision d'externalisation complète d'auto-fan) ;
  - `context/architecture.md`, `context/config-flow.md`, `context/plugin-api.md` si des références à l'auto-fan cœur y subsistent.

### Vérification finale
- [x] Manual functional testing confirmed by the user.
- [x] Exécuter les tests ciblés (`pytest -q tests/test_overclimate.py tests/test_overclimate_valve.py tests/test_config_flow.py tests/test_migration.py tests/test_external_feature_manager.py tests/test_external_runtime_contracts.py tests/test_unrecorded_attributes.py tests/test_llm_diagnostics.py`)
- [x] Exécuter la suite complète (`pytest -q tests`) en arrière-plan
- [x] Vérifications statiques : grep cœur (`AUTO_FAN` / `auto_fan`), validité JSON des 13 fichiers de traduction et `git diff --check`
- [ ] Vérifier `python3 .agents/scripts/check_memory.py` : 14 erreurs préexistantes de divergence entre profils d'agents, hors du périmètre de ce changement.
- [ ] Revue indépendante : profil `vt-reviewer` indisponible dans cet environnement (modèle configuré introuvable).
- [x] Mettre à jour ce fichier de suivi avec les vérifications effectuées et les éventuels blocages
