# Conception technique — issue #2290 : compteur d'appareils actifs de la chaudière centrale

| Élément                       | Valeur                                                                                                          |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------- |
| Issue                         | [#2290](https://github.com/jmcollin78/versatile_thermostat/issues/2290)                                         |
| Spécification de référence    | [`issue-2290-central-boiler-active-device-count.md`](../specs/issue-2290-central-boiler-active-device-count.md) |
| Rapport de revue de référence | [`issue-2290-review.md`](./issue-2290-review.md)                                                                |
| Branche                       | `fix/2290-central-boiler-active-device-counter`                                                                 |
| Statut                        | Conception proposée, soumise à validation ; aucune implémentation, aucun test exécuté                           |

## 1. Problème et cause racine

Après un redémarrage de Home Assistant, le compteur d'appareils actifs de la chaudière centrale reste à `0` alors que des sous-jacents sont revenus en chauffe. La cause est une sortie anticipée.

`UnderlyingEntity._underlying_changed()` (dans `underlyings.py`, l. 164-198) traite d'abord le cas « pas encore initialisé » :

1. quand le gestionnaire d'états possède enfin un état valide, il pose `self._is_initialized = True` (l. 176) ;
2. il appelle `await self.check_initial_state()` ;
3. sous `if self._thermostat.is_initialized:`, il notifie `await self._thermostat.init_underlyings_completed(self._entity_id)` ;
4. il exécute `return`.

L'appel `await self._api.central_boiler_manager.nb_device_active_for_boiler_entity.calculate_nb_active_devices(None)` se trouve **après** ce `return`, dans le chemin nominal (l. 191-198). L'événement d'état qui ramène un TRV en `heating` pendant l'initialisation ne déclenche donc aucun recalcul.

Aucune source secondaire ne compense :

- `NbActiveDeviceForBoilerSensor.listen_vtherms_entities()` (`sensor.py`, l. 822-858) n'a plus d'abonnement aux sous-jacents (bloc `async_track_state_change_event` entièrement commenté, marqueur `# Fix 1406`) ; elle n'exécute qu'un calcul unique à l'initialisation, alors que les sous-jacents ne sont pas encore connus, d'où la valeur `0` ;
- `refresh_active_devices()` (`feature_central_boiler_manager.py`, l. 587-593) n'est appelé que par `ThermostatOverValve` sur transition de veille (`thermostat_valve.py`, l. 113-119) ;
- `notify_vtherms_started()` (l. 141-148) déclenche la décision mais pas le recalcul des capteurs.

Le capteur de puissance, lui, s'abonne aux **entités VTherm** (`TotalPowerActiveDeviceForBoilerSensor.listen_vtherms_entities()`, `sensor.py`, l. 983-1015) : il se met à jour quand les VTherm écrivent leur état, ce qui explique l'asymétrie observée dans le rapport. Ce capteur n'est pas modifié.

Les sous-classes `UnderlyingClimate._underlying_changed` (`underlyings.py`, l. 888) et `UnderlyingSwitch._underlying_changed` (l. 451) appellent `super()` en premier et ne compensent pas. Le défaut est donc transversal : `over_switch`, `over_climate` et `over_valve`.

## 2. Décision d'architecture

**Retenu : variante B** — recalculer le compteur à la fin de `BaseThermostat.init_underlyings_completed()`, gardé par l'appartenance à la chaudière.

Justification :

- `init_underlyings_completed()` est le point unique où un VTherm déclare son initialisation terminée, commun aux trois familles. Il est atteint par chaque sous-jacent, y compris les sous-jacents de régulation de vanne.
- Le garde d'entrée `if not self.is_ready: return` déjà présent satisfait `BR-003` sans code supplémentaire.
- Le point d'appel est en aval de `await self.update_states(force=True)` et de `self.recalculate()`, donc l'état du VTherm est à jour quand `device_actives` est lu.
- Le correctif ne dépend plus de l'ordre interne de traitement du sous-jacent : il supprime la fragilité qui a produit le défaut, au lieu de la contourner localement.

**Non retenu comme correctif principal :**

- **A** (recalcul dans la branche d'initialisation du sous-jacent) : ciblé mais duplique le point de déclenchement et conserve une connaissance « chaudière » dans `underlyings.py`. Proposé en complément optionnel (§8).
- **C** (rétablir une écoute du compteur) : **retenue dans ce lot** sous la forme décrite en §12. Elle n'est pas un remplacement de B mais son complément : B couvre le premier état exploitable connu pendant l'initialisation, C couvre les changements survenant ensuite sans passer par un sous-jacent. La forme retenue s'abonne aux **entités VTherm** — comme le capteur de puissance — et non aux sous-jacents, ce qui écarte le motif de retrait de l'ancienne écoute.
- **D** (recalcul dans `notify_vtherms_started()`) : ne couvre ni l'initialisation d'une seule entrée (`init_vtherm_links(entry_id)` ne notifie pas), ni un sous-jacent qui revient après le démarrage, ni le cas où la notification précède l'initialisation des VTherm.

**Règle « plugin first, lean core »** : le comptage des appareils actifs n'est pas une fonctionnalité externalisable. C'est un invariant du cœur qui alimente la décision de la chaudière centrale, au même titre que `device_actives` sur `BaseThermostat`. Aucun contrat `vtherm_api` n'est nécessaire : le correctif ajoute une ligne de coordination interne à deux composants du cœur (`BaseThermostat` et le capteur du gestionnaire), sans exposer de nouvelle surface publique, sans nouveau service, sans nouvel attribut (`FR-011`), et sans faire croître la surface d'API des plugins.

## 3. Conception détaillée

### 3.1 Point d'appel

À la fin de `BaseThermostat.init_underlyings_completed()`, après les rafraîchissements d'états, `update_states`, `recalculate` et `await self._inhibition.async_on_vtherm_ready()`, ajouter une étape de rafraîchissement gardée. Forme proposée :

```python
    async def init_underlyings_completed(self, under_entity_id: Optional[str] = None):
        # ... existing code ...
        # Issue #2087 - complete an inhibition entry stop or exit deferred until ready
        await self._inhibition.async_on_vtherm_ready()

        self.reset_last_change_time_from_vtherm()
        await self._refresh_central_boiler_active_devices()

    async def _refresh_central_boiler_active_devices(self):
        """Recompute the boiler active-device count now that the underlyings are initialized.

        The underlying state change handler returns from its initialization branch before
        running the counter update, so the state that brings a device back as active at
        startup would otherwise never be counted.
        """
        if not self.is_used_by_central_boiler:
            return
        api: VersatileThermostatAPI = VersatileThermostatAPI.get_vtherm_api(self.hass)
        if api is None:
            return
        manager = api.central_boiler_manager
        if manager is None:
            return
        sensor = manager.nb_device_active_for_boiler_entity
        if sensor is None:
            return
        await sensor.calculate_nb_active_devices(None)
```

Le nom de l'enfant (`sensor`) reste local ; `calculate_nb_active_devices(None)` est la même opération que celle déjà utilisée par `underlyings.py` (l. 198), donc aucune nouvelle méthode publique n'est introduite (`D-03`, `FR-011`).

Aucun import nouveau n'est nécessaire : `VersatileThermostatAPI` est déjà importé par `base_thermostat.py` (l. 69) et utilisé dans plusieurs méthodes de la classe. La conception n'ajoute donc aucune dépendance de module.

### 3.2 Gardes et ordre

Les gardes ci-dessous sont évaluées dans cet ordre, du moins coûteux au plus coûteux, et chacune est nécessaire à une exigence distincte :

| Ordre | Garde                                                                         | Motif                                                                                                                                                                                     | Exigence couverte            |
| ----- | ----------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------- |
| 1     | `if not self.is_ready: return` (déjà en tête de `init_underlyings_completed`) | ne jamais recalculer avant que le VTherm soit prêt ; couvre aussi une notification d'achèvement reçue trop tôt                                                                            | `FR-001`, `BR-003`, `AC-011` |
| 2     | `if not self.is_used_by_central_boiler: return`                               | ne pas toucher un VTherm étranger à la chaudière ; neutralise l'appel dans les tests unitaires dont l'API est un `MagicMock` (la valeur par défaut est `False`, lue depuis `entry_infos`) | `FR-009`, `BR-006`           |
| 3     | `api is None`                                                                 | fonctionner si l'API n'est pas encore enregistrée                                                                                                                                         | `FR-010`                     |
| 4     | `manager is None`                                                             | fonctionner sans chaudière configurée                                                                                                                                                     | `FR-010`, `AC-005`           |
| 5     | `sensor is None`                                                              | fonctionner tant que le capteur de comptage n'est pas enregistré (démarrage partiel)                                                                                                      | `FR-010`, `AC-005`           |
| —     | appel placé après `update_states`/`recalculate`                               | lire un `device_actives` cohérent avec l'état courant du VTherm                                                                                                                           | `FR-003`                     |

La garde 1 étant déjà présente avant le corps de la méthode, aucune ligne n'est ajoutée pour elle : elle est héritée, ce qui garantit `BR-003` sans nouveau risque de régression.

### 3.3 Absence de boucle et coût

Chaîne de déclenchement, vérifiée sur le code :

`init_underlyings_completed` → `calculate_nb_active_devices(None)` → `async_write_ha_state()` du capteur et `refresh_central_boiler_custom_attributes()` → `central_boiler_entity.refresh_custom_attributes()` → écriture de l'état du capteur binaire.

Le recalcul n'écrit aucun état de sous-jacent, n'appelle pas `update_states` et ne rappelle jamais `init_underlyings_completed`. Le retour vers la décision passe uniquement par l'écoute d'état du gestionnaire (`start_listening`, l. 92-130), qui appelle `calculate_central_boiler_state` ; celui-ci peut émettre un service de chaudière, jamais provoquer un nouveau `init_underlyings_completed`. Il n'y a donc pas de cycle.

Coût par appel : un parcours en mémoire des sous-jacents déjà connus du seul VTherm concerné, plus une écriture d'état du capteur de comptage. Aucune I/O, aucune attente réseau. C'est négligeable devant les traitements déjà exécutés par `init_underlyings_completed`.

### 3.4 Appels multiples et idempotence

`ThermostatOverClimateValve.init_underlyings_completed()` (`thermostat_climate_valve.py`, l. 134-143) appelle `super()` ; le sous-jacent de vanne comme le sous-jacent climate peuvent chacun notifier l'achèvement, et la surcharge peut elle-même être atteinte plusieurs fois. Le recalcul peut donc s'exécuter plusieurs fois pour un même VTherm.

`BR-004` et `AC-006` exigent que la répétition ne change ni la valeur publiée ni les commandes envoyées à la chaudière. C'est vérifié sur trois propriétés du code réel :

1. `calculate_nb_active_devices(None)` recalcule la valeur et la liste à partir des seuls `device_actives` du moment : pour un même ensemble d'états, la valeur et la liste sont identiques (`FR-005`). `async_write_ha_state()` sur une valeur inchangée n'émet pas de nouvel événement d'état exploitable par l'écoute du gestionnaire.
2. La décision de la chaudière est court-circuitée par `if self._is_on == active: return` (`feature_central_boiler_manager.py`, l. 236-238) : si l'état de la chaudière ne change pas, aucune commande n'est émise. C'est exactement la formulation de `BR-004` (« aucune commande supplémentaire vers la chaudière lorsque l'état de la chaudière est inchangé »).
3. Une activation déjà programmée n'est pas reprogrammée : `if self._call_later_handle: return` (l. 251-253). Une répétition pendant la temporisation ne crée donc ni second minuteur ni rafale (`FR-006`).

`D-04` accepte donc ces répétitions sans déduplication : le coût est un parcours en mémoire supplémentaire et une écriture d'état à valeur égale, sans effet observable. Une déduplication par drapeau ajouterait un état à maintenir et un risque de blocage si le drapeau n'était pas réinitialisé, pour aucun bénéfice mesurable.

### 3.5 Séquençage au démarrage

Deux ordonnancements coexistent et le correctif doit fonctionner dans les deux.

**a) VTherms initialisés pendant que la garde de démarrage est armée.** `init_vtherm_links()` (`vtherm_central_api.py`, l. 125-160) recharge les capteurs, initialise les VTherm (`async_startup`), puis appelle `notify_vtherms_started()` en dernier. Ici `_vtherms_starting` est encore vrai pendant les initialisations : la décision est différée, le compteur est corrigé par chaque VTherm, puis `notify_vtherms_started()` décide sur une valeur juste. C'est le chemin le plus favorable.

**b) VTherms initialisés après que la décision a déjà été prise.** C'est l'ordonnancement du rapport, où la chaudière a été éteinte avant le retour des TRV. Ici le recalcul du VTherm écrit l'état du capteur, ce qui réveille l'écoute du gestionnaire et réévalue la décision : la chaudière est rallumée. Le défaut est donc corrigé dans les deux cas, sans dépendre de `notify_vtherms_started()`. C'est ce qui distingue B de D.

Nuance importante : le réveil de la décision suppose que le capteur de comptage figure dans les entités suivies par le gestionnaire (`start_listening` s'abonne aux identifiants retournés par `_get_all_boiler_entity_ids`, qui inclut ce capteur, l. 540-582). Si le gestionnaire n'était pas encore prêt au moment de l'écriture (configuration partielle), l'état du capteur est déjà correct et la décision, prise plus tard, lira cette valeur. Dans les deux cas la valeur publiée est juste ; seule la réactivité de la décision diffère.

### 3.6 Cas du rechargement d'une seule entrée

`init_vtherm_links(entry_id=...)` n'appelle pas `notify_vtherms_started()` (l. 149-152). Comme le recalcul dépend de l'initialisation du VTherm concerné et non de la notification globale, le compteur reflète sa demande immédiatement (`AC-008`). Le capteur est réabonné au préalable par `reload_central_boiler_binary_listener()`/`reload_central_boiler_entities_list()` (l. 131-132), ce qui préserve `FR-008`.

### 3.7 Points que la conception ne modifie pas

- `_is_demand_known()` et la garde `_vtherms_starting` (`D-06`, `BR-005`) ;
- l'abonnement du capteur de comptage aux sous-jacents, toujours commenté (`D-05`) ;
- le capteur de puissance (`FR-008`, `AC-009`) ;
- la veille des VTherm à vanne (`BR-007`) ;
- l'interface publique, les services et les attributs publiés (`FR-011`) ;
- la forme des états intermédiaires à `0` pendant l'initialisation (`BR-008`).

### 3.8 Interaction avec les post-traitements des sous-classes

`ThermostatClimate.init_underlyings_completed()` appelle `super()` puis `choose_auto_fan_mode()`. Le recalcul, placé dans la méthode de base, s'exécute donc avant la sélection du mode ventilation. Vérification faite : le mode ventilation ne modifie ni `hvac_mode` ni `hvac_action` du sous-jacent, donc `is_device_active` n'en dépend pas ; l'ordre est sans incidence. Aucun déplacement de l'appel dans les sous-classes n'est nécessaire.

### 3.9 Invariant d'ordre à préserver

L'appel de recalcul est le **dernier** traitement de `init_underlyings_completed()`, après `reset_last_change_time_from_vtherm()`. Cet ordre est un invariant : aucun traitement ultérieur de la méthode de base ne doit être inséré après lui sans vérifier qu'il ne modifie pas `device_actives` (par exemple en changeant l'état d'un sous-jacent). Les post-traitements des sous-classes, qui s'exécutent après `super()` (§3.8), sont hors de cet invariant et vérifiés comme sans incidence.

## 4. Interfaces et contrats

- Aucune nouvelle méthode publique : `_refresh_central_boiler_active_devices` est privée.
- Aucun ajout à `vtherm_api`, aucun service, aucune entité, aucun attribut utilisateur.
- `nb_device_active_for_boiler_entity` et `calculate_nb_active_devices` existent déjà et sont déjà invoqués depuis `underlyings.py`.
- Aucune migration de configuration, aucun changement de format persisté.

## 5. Matrice de traçabilité

| Exigence | Composant / symbole                                                                                          | Preuve attendue                  |
| -------- | ------------------------------------------------------------------------------------------------------------ | -------------------------------- |
| FR-001   | `BaseThermostat.init_underlyings_completed` → `_refresh_central_boiler_active_devices`                       | AC-001                           |
| FR-002   | point d'appel unique dans la base, atteint par les trois familles                                            | AC-001, AC-006                   |
| FR-003   | appel placé après `update_states`/`recalculate`                                                              | AC-001                           |
| FR-004   | `calculate_nb_active_devices` → écriture capteur → écoute du gestionnaire → `calculate_central_boiler_state` | AC-002, AC-003                   |
| FR-005   | valeur et liste identiques pour un même ensemble d'états (§3.4.1)                                            | AC-006                           |
| FR-006   | §3.3 (absence de cycle) et §3.4.3 (pas de reprogrammation)                                                   | AC-006, AC-010                   |
| FR-007   | sémantique de `calculate_nb_active_devices` inchangée                                                        | AC-001, AC-007                   |
| FR-008   | `sensor.py` non modifié                                                                                      | AC-009                           |
| FR-009   | garde `is_used_by_central_boiler`                                                                            | AC-004                           |
| FR-010   | gardes `api`/`manager`/`sensor` nuls                                                                         | AC-005                           |
| FR-011   | aucune surface publique ajoutée (§4)                                                                         | revue de code                    |
| FR-012   | §3.4, `ThermostatOverClimateValve`                                                                           | AC-006                           |
| BR-001   | `is_device_active` renvoie `None` pour `unknown`/`unavailable`                                               | AC-007                           |
| BR-002   | déclenchement sur cycle de vie, aucune minuterie ajoutée                                                     | AC-001, AC-010                   |
| BR-003   | `if not self.is_ready: return` existant                                                                      | AC-010                           |
| BR-004   | idempotence de la valeur et de la décision                                                                   | AC-006                           |
| BR-005   | `_is_demand_known()` non modifié                                                                             | AC-002, AC-003                   |
| BR-006   | seule garde d'appartenance, aucune option supplémentaire                                                     | AC-004                           |
| BR-007   | `thermostat_valve.py` non modifié                                                                            | AC-010                           |
| BR-008   | états `0` intermédiaires acceptés                                                                            | AC-001                           |
| AC-001   | scénario de non-régression                                                                                   | test dédié, échec sans correctif |
| AC-002   | seuil à 1, temporisation nulle                                                                               | test dédié                       |
| AC-003   | temporisation non nulle et annulation                                                                        | test dédié                       |
| AC-004   | VTherm non participant                                                                                       | test dédié                       |
| AC-005   | aucune chaudière configurée                                                                                  | test dédié                       |
| AC-006   | régulation de vanne, notifications multiples                                                                 | test dédié                       |
| AC-007   | `unknown` / `unavailable`                                                                                    | test dédié                       |
| AC-008   | rechargement d'une seule entrée                                                                              | test dédié                       |
| AC-009   | capteur de puissance inchangé                                                                                | test existant + test dédié       |
| AC-010   | suites existantes                                                                                            | exécution complète               |
| AC-011   | garde `is_ready` déjà présente en tête de méthode (§3.2, garde 1)                                            | test dédié                       |
| FR-013   | §12.2 : écoute des entités VTherm + filtre `nb_device_actives`                                               | AC-012, AC-015                   |
| FR-014   | §12.3 : `cancel_listening_nb_active()` en tête de `listen_vtherms_entities()`                                | AC-013, AC-014                   |
| BR-009   | §12.2 et §12.6 : même population et même chemin de réarmement que le capteur de puissance                    | AC-012, AC-013                   |
| AC-012   | `test_counter_updates_on_vtherm_state_change_when_ready` (§12.8)                                             | test dédié                       |
| AC-013   | `test_counter_listener_rearmed_on_reload` (§12.8)                                                            | test dédié                       |
| AC-014   | `test_counter_listener_released_on_removal` (§12.8)                                                          | test dédié                       |
| AC-015   | `test_no_listener_amplification` (§12.8), §12.4                                                              | test dédié                       |

## 6. Plan de tests

Le scénario AC-001 doit d'abord être écrit de façon à échouer sans le correctif : c'est la preuve de la cause racine et la base de la non-régression.

| Fichier                                | Test proposé                                                                               | Assertion clé                                                                                                                                                                                         |
| -------------------------------------- | ------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `tests/test_central_boiler.py`         | `test_central_boiler_counter_updated_when_underlying_becomes_active_during_initialisation` | après la première transition d'état du sous-jacent pendant l'initialisation, `nb_device_sensor.state == 1`, `active_device_ids` contient le sous-jacent, chaudière activée (seuil 1, temporisation 0) |
| `tests/test_central_boiler.py`         | `test_central_boiler_delayed_activation_after_initialisation`                              | temporisation > 0 : activation après le délai, annulation si la demande retombe pendant l'attente                                                                                                     |
| `tests/test_central_boiler.py`         | `test_central_boiler_counter_ignores_vtherm_not_used_by_boiler`                            | le compteur n'est pas recalculé par un VTherm non participant                                                                                                                                         |
| `tests/test_central_boiler.py`         | `test_central_boiler_counter_with_unknown_underlying`                                      | `unknown`/`unavailable` non comptés, autres appareils comptés                                                                                                                                         |
| `tests/test_central_boiler_startup.py` | `test_counter_refreshed_after_single_entry_reload`                                         | après `init_vtherm_links(entry_id)`, le compteur reflète la demande sans `notify_vtherms_started`                                                                                                     |
| `tests/test_central_boiler_startup.py` | `test_no_boiler_configured_no_error`                                                       | initialisation sans erreur, aucun recalcul                                                                                                                                                            |
| `tests/test_overclimate_valve.py`      | `test_valve_regulation_multiple_completions_single_final_count`                            | valeur finale correcte et identique avec une ou plusieurs notifications, aucune commande redondante non justifiée                                                                                     |
| `tests/test_central_boiler.py`         | `test_power_sensor_behaviour_unchanged`                                                    | le capteur de puissance conserve sa mise à jour sur changement d'état VTherm                                                                                                                          |
| `tests/test_central_boiler_startup.py` | `test_no_recalculation_when_vtherm_not_ready`                                              | notification d'achèvement alors que `is_ready` est faux : compteur inchangé, aucune erreur, aucun recalcul (AC-011)                                                                                   |
| `tests/test_central_boiler_startup.py` | `test_repeated_completion_does_not_duplicate_boiler_command`                               | deux notifications d'achèvement successives à demande et état de chaudière inchangés : une seule commande émise, aucun second minuteur (AC-006, BR-004)                                               |

Les tests existants de `test_central_boiler_startup.py` imposent la valeur des capteurs simulés ; ils ne prouvent pas la chaîne sous-jacent → VTherm → compteur et doivent être complétés, pas remplacés (`AC-010`).

## 7. Risques résiduels et régressions possibles

| Risque                                                                                                                                                   | Gravité | Mitigation                                                                                                                                                                                  |
| -------------------------------------------------------------------------------------------------------------------------------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Tests unitaires dont l'API est un `MagicMock` : `await` sur un mock non configuré lève `TypeError: object MagicMock can't be used in 'await' expression` | Moyenne | la garde `is_used_by_central_boiler` est fausse par défaut (lue depuis `entry_infos`), donc l'appel n'a pas lieu dans la majorité des tests ; vérifier les tests qui posent la clé à `True` |
| Recalculs supplémentaires pour un VTherm à régulation de vanne                                                                                           | Faible  | `D-04`, valeur identique, décision idempotente                                                                                                                                              |
| Ordre avec `choose_auto_fan_mode` en `over_climate`                                                                                                      | Faible  | vérifié sans incidence (§3.8)                                                                                                                                                               |
| Interférence avec la garde `#2203`                                                                                                                       | Faible  | garde non modifiée (`D-06`) ; §3.5 couvre les deux ordonnancements                                                                                                                          |
| Régression `#1406` (liste incomplète des VTherm)                                                                                                         | Faible  | le correctif ne touche pas `listen_vtherms_entities` ; `D-05`                                                                                                                               |
| Régression `#1654` (synchronisation au démarrage)                                                                                                        | Faible  | aucun changement dans la branche d'initialisation du sous-jacent si la variante A n'est pas retenue                                                                                         |
| Veille `over_valve`                                                                                                                                      | Faible  | `thermostat_valve.py` non modifié ; la veille appelle `refresh_active_devices()`, qui reste compatible                                                                                      |
| Écriture d'état surnuméraire du capteur de comptage                                                                                                      | Faible  | une écriture par achèvement d'initialisation, sans accès bloquant                                                                                                                           |

## 8. Document à mettre à jour

`documentation/tech-docs/central-boiler.md` :

- section **« Interaction Flow → Initialization »** : ajouter l'étape de recalcul du compteur à l'achèvement de l'initialisation des sous-jacents d'un VTherm ;
- section **« State Change Processing »** : préciser que le premier état valide d'un sous-jacent, traité dans la branche d'initialisation, ne déclenche pas lui-même le recalcul, et que celui-ci est assuré par l'achèvement de l'initialisation ;
- section **« BaseThermostat → Interaction with Boiler Manager »** : mentionner le rafraîchissement du compteur à l'initialisation terminée ;
- **nouvelle mention de la symétrie** : décrire que les deux capteurs de demande s'abonnent aux entités VTherm participantes et se réarment par le même chemin, et que le compteur filtre sur l'attribut `nb_device_actives` (`D-08`).

## 9. Variante complémentaire A (écartée)

La variante A consistait à ajouter le même recalcul à la fin de la branche d'initialisation de `UnderlyingEntity._underlying_changed()`, avant le `return` (l. 173-184), afin de couvrir un état valide qui arriverait alors que le VTherm est déjà prêt.

**Elle est écartée sur preuve de code.** Ce cas ne peut pas se produire :

- `_is_initialized` d'un sous-jacent vaut `False` à la construction (`underlyings.py` l. 119) et passe à `True` une seule fois (l. 176). Aucune remise à `False` n'existe hors recréation de l'entité : la branche d'initialisation s'exécute donc **une seule fois par sous-jacent**, à l'instant où celui-ci vient d'être marqué initialisé.
- `BaseThermostat.is_ready` exige `_is_startup_done` **et** l'initialisation de tous les sous-jacents (`base_thermostat.py` l. 1051-1055). Au moment de cette unique exécution, le VTherm ne peut donc pas être déjà prêt au sens de la notification, sauf s'il l'était déjà — auquel cas la notification est émise par la même transition.
- Un état qui arrive **après** que le VTherm est prêt emprunte le chemin nominal de `_underlying_changed()` (l. 186-198), qui contient déjà `calculate_nb_active_devices(None)`.

A n'apporte donc aucune couverture supplémentaire. Elle dupliquerait le point de déclenchement et maintiendrait une connaissance « chaudière » dans le module des sous-jacents, contraire à l'objectif de cœur allégé. Le correctif retenu est **B seule**.

## 10. Points ouverts soumis au mainteneur

1. **B seule ou B + A ?** **Décidé : B seule.** A est écartée sur preuve de code (§9).
2. **Symétrie des deux capteurs (option C) dans ce lot ou lot dédié ?** **Décidé : dans ce lot**, traitée en §12. L'analyse du retrait de l'écoute (§12.1) montre que le motif invoqué était inexact : l'abonnement n'avait pas été retiré pour un problème de fiabilité de liste, mais lors de la réécriture du démarrage des sous-jacents.
3. **Mise à jour de `documentation/tech-docs/central-boiler.md` dans le même lot ?** **Décidé : oui**, dans le même lot, conformément à `D-07`.

## 11. Limites de cette conception

- Analyse statique : aucun test exécuté, aucune instance Home Assistant inspectée, aucun journal complet disponible.
- L'explication du masquage du défaut avant `10.6.6` (effet combiné de l'arrêt de renvoi de consigne identique #2280 et de l'arrondi au pas de l'appareil) reste plausible et **non démontrée** ; elle n'est pas nécessaire au correctif. L'audit de versions (`issue-2290-review.md` §3.7) établit en revanche que le chemin de comptage est identique en `10.6.5` et `10.6.6` : la cause est antérieure à `10.6.6`.
- La généralité du défaut à `over_switch` et `over_valve` est établie par lecture du code (même sortie anticipée), pas par observation.
- La valeur de l'option « follow underlying temp change » sur l'installation de l'auteur n'est pas connue ; elle n'affecte pas la cause racine.
- Le comportement réel du filtre `nb_device_actives` sur une écriture d'état de VTherm n'a pas été observé en exécution : la présence de l'attribut est vérifiée par lecture de `base_thermostat.py` l. 2320, pas par relevé.
- La compatibilité de l'écoute rétablie avec `should_publish_intermediate()` de `over_climate` n'est pas démontrée : si une écriture d'état est différée, l'écoute voit le changement au plus tard à l'écriture suivante, et `D-01` couvre le cas initial.

## 12. Symétrie des deux capteurs (`D-08`)

### 12.1 Ce qui est rétabli, et ce qui ne l'est pas

Le capteur de puissance (`TotalPowerActiveDeviceForBoilerSensor`, `sensor.py` l. 983-1015) s'abonne aux **entités VTherm** participantes et filtre sur `power_manager.mean_cycle_power`. Le capteur de comptage n'a aujourd'hui aucun abonnement : son bloc `async_track_state_change_event` est commenté dans son intégralité (l. 836-857), marqueur `# Fix 1406`.

Il est tentant d'en conclure que l'écoute a été retirée à cause de `#1406`. **C'est inexact, et la distinction commande la conception :**

| Commit                           | Ce qu'il a réellement fait                                                                                                                                                                                |
| -------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `48fd7075` (#1406, hotfix 8.3.0) | Commente seulement `self.async_on_remove(...)` pour les deux capteurs et ajoute `async_will_remove_from_hass()` comme nettoyage explicite. **L'abonnement `async_track_state_change_event` reste actif.** |
| `2291c1e1` (#1719, 10.0.0)       | Commente **tout** le bloc : la collecte des identifiants de sous-jacents (`entity.activable_underlying_entities`), la création de l'écoute, et l'appel `async_on_remove`.                                 |

Le motif du retrait n'était donc pas la fiabilité de la liste — c'était la réécriture du démarrage des sous-jacents introduite par #1719, où l'écoute des états de sous-jacents devenait redondante avec le nouveau `UnderlyingStateManager`. La symétrie avec le capteur de puissance n'a pas été reportée sur le compteur à cette occasion : c'est l'origine de l'asymétrie constatée.

Conclusion de conception : rétablir une écoute sur les **entités VTherm** ne réintroduit pas le problème de liste périmée de #1406, car ce problème portait sur la collecte `activable_underlying_entities` dans une liste figée, et non sur le mécanisme d'écoute lui-même. Le réarmement est déjà en place (§12.3).

### 12.2 Forme retenue

Dans `NbActiveDeviceForBoilerSensor.listen_vtherms_entities()` (`sensor.py` l. 822-858), remplacer le bloc commenté par une écoute calquée sur celle de la sous-classe :

```python
for entity in list(component.entities):
    if isinstance(entity, BaseThermostat) and entity.is_used_by_central_boiler:
        self._entities.append(entity)
        entities_id.append(entity.entity_id)

if entities_id:
    self._cancel_listener_nb_active = async_track_state_change_event(
        self._hass,
        entities_id,
        self.calculate_nb_active_devices,
    )
    _LOGGER.info(
        "%s - the VTherm that could control the central boiler are %s",
        self,
        entities_id,
    )
else:
    _LOGGER.debug("%s - no VTherm could control the central boiler", self)

await self.calculate_nb_active_devices(None)
```

Dans `calculate_nb_active_devices()`, le filtre d'événement remplace la comparaison actuelle (`state` + `hvac_action`) par la comparaison de l'attribut publié :

```python
new_nb_device_actives = new_state.attributes.get("specific_states", {}).get("nb_device_actives")
old_nb_device_actives = (
    old_state.attributes.get("specific_states", {}).get("nb_device_actives")
    if old_state is not None
    else None
)

if old_state is not None and new_nb_device_actives == old_nb_device_actives:
    return
```

L'attribut est déjà publié par `BaseThermostat` (`base_thermostat.py` l. 2320, sous `specific_states`, avec `device_actives` à la ligne précédente). Aucun nouvel attribut n'est donc créé : `FR-011` est respecté.

**Pourquoi `nb_device_actives` et non `device_actives`** : la valeur scalaire suffit à détecter un changement de comptage, elle est moins coûteuse à comparer et elle est déjà ce que le compteur agrège. `device_actives` resterait utilisable pour la liste d'identifiants, mais la comparaison d'une liste identité par identité n'apporte rien ici.

### 12.3 Réarmement et libération

- **Réarmement** : `listen_vtherms_entities()` commence par `self.cancel_listening_nb_active()` (l. 831) puis reconstruit `self._entities`. Elle est appelée par `reload_central_boiler_binary_listener()` (`feature_central_boiler_manager.py` l. 407-412) et `reload_central_boiler_entities_list()` (l. 414-417), elles-mêmes appelées par `init_vtherm_links()` (`vtherm_central_api.py` l. 132-133) à chaque démarrage et à chaque rechargement d'entrée. L'annulation avant réarmement garantit qu'aucune écoute orpheline ne subsiste et que la liste n'est jamais périmée.
- **Libération** : `async_will_remove_from_hass()` appelle déjà `cancel_listening_nb_active()` (`sensor.py` l. 941-943). Il suffit de ne pas réintroduire `async_on_remove` — c'est précisément ce que #1406 avait retiré, pour éviter une double libération.

### 12.4 Absence de boucle

La chaîne déclenchée par un recalcul est : `calculate_nb_active_devices` → `self.async_write_ha_state()` (écrit l'état du **capteur**) → `refresh_central_boiler_custom_attributes()` → `refresh_custom_attributes()` de l'entité **chaudière**. Aucun de ces écritures ne porte sur une entité VTherm, donc aucun événement écouté par le capteur n'est produit. Le recalcul ne peut pas se rappeler lui-même.

Complément : même si un VTherm écrivait son état en réponse à la décision de chaudière, le filtre `nb_device_actives` inchangé provoquerait un retour immédiat.

### 12.5 Coût

Un événement par écriture d'état de VTherm. Le filtre compare un entier de l'attribut `specific_states` : aucun parcours des sous-jacents n'est fait quand la valeur n'a pas changé. Quand elle a changé, le parcours porte sur les sous-jacents déjà en mémoire. Aucun accès bloquant, aucune attente réseau (`FR-006`).

### 12.6 Ce que D-08 ne change pas

- Le capteur de puissance et son filtre `power_manager.mean_cycle_power` : inchangés.
- `device_actives` sur `BaseThermostat` : inchangé.
- L'écoute des **entités sous-jacentes** : toujours absente, et volontairement (`D-05`).
- Le point d'appel de `D-01` : conservé, car l'écoute ne peut pas voir le premier état exploitable connu pendant l'initialisation — à cet instant le VTherm n'a pas encore écrit d'état avec un `nb_device_actives` correct.

### 12.7 Interaction avec `D-01`

Les deux mécanismes sont complémentaires et non redondants :

| Situation                                                       | Couvert par                                         |
| --------------------------------------------------------------- | --------------------------------------------------- |
| Un sous-jacent devient actif pendant l'initialisation du VTherm | `D-01` (achèvement de `init_underlyings_completed`) |
| Un sous-jacent devient actif après que le VTherm est prêt       | `D-08` (écoute VTherm)                              |
| La liste des participants change                                | `D-08` (réarmement)                                 |
| Le VTherm est rechargé seul                                     | `D-01` et `D-08` (les deux chemins sont déclenchés) |

Le premier état exploitable n'est visible par l'écoute qu'après la première écriture d'état consécutive à l'initialisation ; `D-01` garantit qu'elle a lieu au bon moment, y compris quand l'écriture est retardée par `should_publish_intermediate()`.

### 12.8 Critères de test supplémentaires

| Test                                                     | Assertion                                                                                                                              |
| -------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| `test_counter_updates_on_vtherm_state_change_when_ready` | VTherm prêt, `device_actives` change, aucun achèvement d'initialisation : le compteur suit (AC-012)                                    |
| `test_counter_listener_rearmed_on_reload`                | Après `init_vtherm_links(entry_id)`, l'écoute porte sur la liste courante ; un VTherm retiré n'est plus compté (AC-013)                |
| `test_counter_listener_released_on_removal`              | Après `async_will_remove_from_hass()`, plus aucun recalcul n'est déclenché par un événement VTherm (AC-014)                            |
| `test_no_listener_amplification`                         | Le recalcul du compteur ne produit pas d'événement VTherm, donc pas de second recalcul : le nombre d'appels est borné (AC-015, FR-006) |

### 12.9 Risques propres à D-08

| Risque                                                    | Gravité | Mitigation                                                                                                                      |
| --------------------------------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------- |
| Écoute non annulée lors d'un réarmement                   | Moyenne | `cancel_listening_nb_active()` est déjà appelé en tête de `listen_vtherms_entities()` ; test AC-013                             |
| Double libération via `async_on_remove`                   | Moyenne | ne pas le réintroduire ; le nettoyage de #1406 est conservé                                                                     |
| Boucle par écriture d'état du capteur                     | Faible  | §12.4 : la chaîne n'écrit aucune entité VTherm                                                                                  |
| Coût par cycle de thermostat                              | Faible  | filtre entier avant tout parcours (§12.5)                                                                                       |
| Régression du défaut #1654 (synchronisation au démarrage) | Faible  | `D-01` inchangé, aucune modification du démarrage des sous-jacents                                                              |
| Ordre entre réarmement et `notify_vtherms_started()`      | Moyenne | `init_vtherm_links()` réarme avant de notifier ; un recalcul prématuré reste borné par le filtre et la garde `_is_demand_known` |
