# Plan de suppression de la fonction cœur auto-start/stop

Ce document suit l'avancement du retrait complet de l'implémentation cœur de la fonction **auto-start/stop** dans `versatile_thermostat`, désormais fournie par le plugin externe `vtherm_auto_start_stop` via `vtherm_api`.

## Décisions actées

- **Migration v2.5 → v2.6** : suppression de la migration au démarrage (`async_migrate_auto_start_stop`) et remplacement par un bloc unique `if version <= 205:` dans `async_migrate_entry` qui retire les 4 clés obsolètes de `entry.data` (`use_auto_start_stop_feature`, `auto_start_stop_level`, `auto_start_stop_migrated_by`, `auto_start_stop_entity_ids`) et supprime du registre d'entités Home Assistant les éventuelles entités cœur orphelines (`_enable_auto_start_stop`, `_auto_start_stop_stop_mode`), afin d'éviter le blocage `waiting_for_core` dans `vtherm_auto_start_stop`.
- **Plateforme `Platform.SWITCH`** : suppression de `custom_components/versatile_thermostat/switch.py` et retrait de `Platform.SWITCH` dans `const.py::PLATFORMS`.
- **Recorder & LLM** : conservation des attributs `"is_auto_start_stop_configured"` et `"auto_start_stop_manager"` dans `ThermostatOverClimate._entity_component_unrecorded_attributes` et dans `llm/__init__.py` pour les utilisateurs du plugin.
- **Contrat plugin préservé** : cycle de vie des managers externes (`_external_managers`, `get_feature_manager`, `_load_external_feature_managers`, `async_start_new_external_managers`), slot stable `CONF_AUTO_START_STOP_STABLE_NAME = "auto_start_stop"`, motifs `HVAC_OFF_REASON_AUTO_START_STOP` et `AUTO_START_STOP_HVAC_MODE_REASONS`, propriété `BaseThermostat.auto_start_stop_manager`, arbitrage `StateManager.calculate_current_hvac_mode`, boucle `ThermostatOverClimate.async_control_heating` (protégée contre `None`), `keeps_regulating_when_stopped`, hooks `reset_switch_delay`, `refresh_and_update_if_changed`, `refresh_state` (fenêtre), et surface `InterfaceThermostatRuntime`.

---

## Suivi d'avancement

### Phase 0 — Suivi
- [x] Créer `documentation/tech-docs/remove-core-auto-start-stop-plan.md`

### Phase 1 — Suppression du cœur métier, des entités et de `Platform.SWITCH`
- [x] Supprimer `custom_components/versatile_thermostat/feature_auto_start_stop_manager.py`
- [x] Supprimer `custom_components/versatile_thermostat/auto_start_stop_algorithm.py`
- [x] Supprimer `custom_components/versatile_thermostat/switch.py`
- [x] Mettre à jour `custom_components/versatile_thermostat/const.py` (retirer `Platform.SWITCH`, passer `CONFIG_MINOR_VERSION = 6`, ajouter `OBSOLETE_AUTO_START_STOP_KEYS`, supprimer les constantes core inutiles, conserver les constantes de contrat)
- [x] Mettre à jour `custom_components/versatile_thermostat/base_thermostat.py` (retirer `_auto_start_stop_manager`, `set_inert`, `is_auto_start_stop_delegated`, simplifier `auto_start_stop_manager`, sécuriser les appels optionnels)
- [x] Mettre à jour `custom_components/versatile_thermostat/thermostat_climate.py` (retirer l'instanciation core, garder les 2 clés Recorder en littéral, garder le garde `if self.auto_start_stop_manager is not None:` dans `async_control_heating`)
- [x] Mettre à jour `custom_components/versatile_thermostat/select.py` (supprimer `AutoStartStopStopModeSelect` et ses imports)

### Phase 2 — Migration v2.6 et nettoyage de `__init__.py`
- [x] Mettre à jour `custom_components/versatile_thermostat/__init__.py` (supprimer la migration startup, ajouter le bloc `if version <= 205:` nettoyant les 4 clés obsolètes et les entités orphelines du registre HA)

### Phase 3 — Suppression du ConfigFlow, des schémas et des traductions
- [x] Mettre à jour `custom_components/versatile_thermostat/config_schema.py` (retirer `CONF_USE_AUTO_START_STOP_FEATURE` et `STEP_AUTO_START_STOP`)
- [x] Mettre à jour `custom_components/versatile_thermostat/config_flow.py` (retirer placeholders/lien, `_init_feature_flags`, menu, `async_step_auto_start_stop`, `async_step_finalize`)
- [x] Nettoyer les 13 fichiers `custom_components/versatile_thermostat/translations/*.json` (`cs`, `de`, `el`, `en`, `es`, `fr`, `it`, `ja`, `pl`, `ru`, `sk`, `zh-Hans`, `zh-Hant`)

### Phase 4 — Nettoyage et adaptation des tests
- [ ] Supprimer `tests/test_auto_start_stop_feature_manager.py`
- [ ] Supprimer `tests/test_auto_start_stop_stop_mode.py` (après portage du scénario d'arbitrage `stop_mode`)
- [ ] Remanier `tests/test_auto_start_stop.py` (supprimer les tests core, convertir les régressions cœur/arbitrage vers un faux manager externe)
- [ ] Adapter `tests/test_config_flow.py`
- [ ] Adapter `tests/test_external_feature_manager.py`
- [ ] Adapter `tests/test_keep_regulating_when_stopped.py`
- [ ] Adapter `tests/test_bugs.py`
- [ ] Adapter `tests/test_overclimate.py`
- [ ] Adapter `tests/test_migration.py` (nouveaux tests v2.6, suppression des anciens tests startup)

### Phase 5 — Documentation (5 langues) et mémoire `.agents/`
- [ ] Supprimer `documentation/{en,fr,cs,de,pl}/feature-auto-start-stop.md` et les 15 images associées
- [ ] Mettre à jour `README*.md` (5 langues)
- [ ] Mettre à jour `documentation/{en,fr,cs,de,pl}/{algorithms,base-attributes,over-climate,presentation,quick-start,feature-presets,reference}.md`
- [ ] Mettre à jour la mémoire `.agents/` (`status.md`, `decisions.md`, `architecture.md`, `config-flow.md`, `plugin-api.md`, `runtime-flow.md`, `diagnostics.md`, `pitfalls.md`, `testing.md`)

### Vérification finale
- [ ] Exécuter les tests ciblés (`pytest`)
- [ ] Exécuter la suite complète (`pytest -q tests`) en arrière-plan
- [ ] Vérifications statiques (grep cœur, validité JSON traductions, liens cassés documentation, `check_memory.py`)
- [ ] Mettre à jour ce fichier de suivi avec toutes les cases cochées
