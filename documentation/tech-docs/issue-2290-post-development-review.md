# Revue post-développement — issue #2290 : compteur d'appareils actifs de la chaudière centrale

| Élément                   | Valeur                                                                                                                                                 |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Issue                     | [#2290](https://github.com/jmcollin78/versatile_thermostat/issues/2290)                                                                                |
| Commit examiné            | `858b17b` « Fix central boiler active-device synchronization », comparé à son premier parent `0860c36`                                                 |
| Branche                   | `fix/2290-central-boiler-active-device-counter`                                                                                                        |
| Évaluation pré-dev        | [issue-2290-review.md](./issue-2290-review.md) (non modifiée)                                                                                          |
| Spécification, conception | [exigences OpenSpec sur la chaudière centrale](../../openspec/specs/central-mode-and-boiler/spec.md), [conception](./issue-2290-design.md) (§3 et §12) |
| Décision                  | **Approuvé.** Aucun constat bloquant ni élevé ; réserves mineures non bloquantes (§5)                                                                  |

## 1. Périmètre et référence

Commit unique, cinq fichiers : [base_thermostat.py](../../custom_components/versatile_thermostat/base_thermostat.py) (+15), [sensor.py](../../custom_components/versatile_thermostat/sensor.py), [tests/test_central_boiler_startup.py](../../tests/test_central_boiler_startup.py) (+491, 19 cas paramétrés), [central-boiler.md](./central-boiler.md), [runtime-flow.md](../../.agents/context/runtime-flow.md) (mémoire partagée ; la reformatisation des tableaux par l'utilisateur est présente et préservée). Aucun changement dans `underlyings.py`, le capteur de puissance, la garde de démarrage, la temporisation ou la surface API/service/entité/config. Arbre de travail propre avant la revue.

Le périmètre validé par l'utilisateur est B+C (D-01 + D-08), sans A. Les prosés obsolètes (« B seule », statut « proposée ») sont de l'écart éditorial, pas rouverts (§5, O-6).

## 2. Exigences et critères

AC-001 à AC-015 de la spécification (bilingue). Pas d'exigence déduite en dehors de ces sources. AC-010 vise « les suites centrale-chaudière et état initial » (non la suite complète).

## 3. Composants inspectés

- [base_thermostat.py L793-L808](../../custom_components/versatile_thermostat/base_thermostat.py#L793-L808) : rafraîchissement du compteur, dernier traitement de `init_underlyings_completed()`, après la garde `is_ready` ([L757-L759](../../custom_components/versatile_thermostat/base_thermostat.py#L757-L759)). Surcharges `ThermostatClimate` et `ThermostatOverClimateValve` : elles appellent `super()` après leur propre garde `is_ready`.
- [sensor.py L821-L851](../../custom_components/versatile_thermostat/sensor.py#L821-L851) : annulation de l'ancienne écoute avant reconstruction, abonnement aux identifiants des VTherm participants. [L869-L872](../../custom_components/versatile_thermostat/sensor.py#L869-L872) : filtre sur `specific_states.nb_device_actives`. [L915](../../custom_components/versatile_thermostat/sensor.py#L915) et [L925](../../custom_components/versatile_thermostat/sensor.py#L925) : annulation explicite et nettoyage au retrait, sans `async_on_remove`.
- Chemin nominal inchangé : [underlyings.py L164-L198](../../custom_components/versatile_thermostat/underlyings.py#L164-L198) (la branche d'initialisation retourne à L182 avant le recalcul de L193-L198).
- Gestionnaire : [feature_central_boiler_manager.py L406-L417](../../custom_components/versatile_thermostat/feature_central_boiler_manager.py#L406-L417) (rechargements), `calculate_central_boiler_state` (garde `_is_demand_known`, `_is_on == active`, `_call_later_handle`).
- Capteur de puissance : sa propre `listen_vtherms_entities` ne passe pas par `super()` ; son `_cancel_listener_nb_active` reste `None`, donc aucune double libération.

## 4. Validations exécutées (par le relecteur)

| Commande / vérification                                                                                                                             | Résultat                                                                                                                                                                                                                                                  |
| --------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `pytest` sur `test_central_boiler.py`, `test_central_boiler_startup.py`, `test_check_initial_state.py` avec `--timeout=9 -p no:respx` (réglages CI) | **117 passed**, 5 avertissements de dépendances, 13,83 s                                                                                                                                                                                                  |
| Mutation A : production du parent (`0860c36`) + tests du commit, copie hors dépôt, `test_central_boiler_startup.py`                                 | 13 failed, 29 passed : **13 des 19 cas ajoutés sont rouges** sur le code d'origine (les 4 cas du scénario principal, AC-003 ×2, AC-005 ×3, AC-007 ×2, AC-012, AC-013)                                                                                     |
| Mutation B seule (parent + `base_thermostat.py` du commit)                                                                                          | 2 failed (AC-012, AC-013), 40 passed : le scénario principal passe avec B, même écoute annulée                                                                                                                                                            |
| Mutation C seule (parent + `sensor.py` du commit)                                                                                                   | 5 failed, 37 passed : échecs = les 2 cas « écoute annulée » du scénario principal et les 3 cas d'API/gestionnaire/capteur manquants                                                                                                                       |
| Sonde jetable hors dépôt, `over_switch` et `over_valve` : état tardif du sous-jacent, comparé parent / commit                                       | compteur = 1 sur le parent **et** sur le commit dans l'ordonnancement sondé (voir O-2)                                                                                                                                                                    |
| `git diff --check 858b17b^ 858b17b`                                                                                                                 | code 0                                                                                                                                                                                                                                                    |
| `python3 .agents/scripts/check_memory.py`                                                                                                           | 0 erreur, 0 avertissement                                                                                                                                                                                                                                 |
| Diagnostics éditeur                                                                                                                                 | aucun dans `tests/test_central_boiler_startup.py` ; 6 diagnostics préexistants dans `base_thermostat.py` / `sensor.py`, sur des lignes non modifiées (`logging` inutilisé, concaténations implicites ×2, argument inutilisé, `cancel_candidates`, `pass`) |

Rapportés par l'implémenteur et l'orchestrateur, non rejoués : 265 tests de familles voisines, soit 382 au total. Non exécutés : suite complète, instance Home Assistant réelle.

Les copies temporaires utilisées pour les mutations et la sonde sont hors dépôt ; le dépôt, le commit et les fichiers locaux n'ont pas été modifiés par ces essais.

## 5. Constats (par gravité puis priorité)

Aucun défaut factuel de comportement n'a été établi. Aucun constat bloquant, élevé ou moyen.

### O-1 — Faible, conception / couverture : B n'est pas démontré nécessaire seul en configuration réelle

- Preuve : en mutation C seule, les deux cas du scénario principal avec écoute active passent ; seuls échouent ceux où le test annule l'écoute à la main ([test L172-L173](../../tests/test_central_boiler_startup.py#L172-L173)) et ceux qui appellent directement la méthode privée de B. La première écriture d'état du VTherm dans `update_states(force=True)` (à l'intérieur de `init_underlyings_completed`) publie `nb_device_actives` 0 → 1, que l'écoute C voit.
- Impact : la conception §12.6 (« l'écoute ne peut pas voir le premier état exploitable ») est inexacte dans la configuration testée. B reste une défense en profondeur déterministe (aucune dépendance à une écriture d'état), approuvée par l'utilisateur ; aucun défaut.
- Probabilité / sévérité : sans impact utilisateur. Décision utilisateur, pas une correction.
- Recommandation : si B est conservé, nuancer [central-boiler.md L282](./central-boiler.md) et §12.6/§12.7 de la conception ; sinon rien à faire.

### O-2 — Faible, couverture : familles `over_switch` et `over_valve` non testées sur le scénario d'état tardif

- Preuve : les nouveaux tests n'utilisent que `over_climate` (non régulé et avec régulation de vanne). La sonde hors dépôt donne un compteur de 1 sur le parent comme sur le commit pour un interrupteur ou une vanne dont l'état arrive après la création ; dans ces ordonnancements un événement ultérieur de sous-jacent masque le défaut.
- Impact : la généralité du défaut à ces deux familles n'est établie que par lecture du code (déjà admis conception §11) ; la correction ne les régresse pas dans l'ordonnancement sondé. La sonde n'est pas une preuve d'absence du défaut dans un autre ordonnancement.
- Recommandation : accepter comme limite ou ajouter un cas par famille avec un état tardif sans événement ultérieur.

### O-3 — Faible, qualité des tests : six des 19 cas passent aussi sur le code d'origine

- Preuve : sur le parent, passent `test_no_recalculation_when_vtherm_not_ready`, `test_initialisation_of_nonparticipant_does_not_refresh_counter`, `test_counter_refreshed_after_single_entry_reload`, `test_counter_listener_released_on_removal` et les 2 cas de `test_valve_regulation_repeated_completions_are_idempotent`. Ils protègent des invariants (AC-004, AC-006, AC-008, AC-011, AC-014) mais ne démontrent pas un défaut corrigé. En particulier, le rechargement d'une entrée (AC-008) ne reproduit pas de défaut propre.
- Impact : l'étiquette « AC couvert » ne vaut pas preuve de correction pour ces six cas ; ils restent utiles en non-régression.
- Recommandation : aucune correction ; garder cette lecture dans la traçabilité.

### O-4 — Faible, conception : le filtre compare le nombre, non la liste

- Preuve : [sensor.py L869-L872](../../custom_components/versatile_thermostat/sensor.py#L869-L872) compare `nb_device_actives`. Un échange d'appareils à effectif égal n'est pas vu par l'écoute seule ; `active_device_ids` attend alors le prochain événement de sous-jacent (chemin nominal conservé). La spécification AC-012 parle de l'attribut `device_actives` ; la conception §12.2 a choisi le nombre.
- Impact : aucun comportement erroné établi (le nombre, qui pilote la chaudière, est juste).
- Recommandation : accepter, ou comparer `device_actives` si la fraîcheur de la liste devient une exigence.

### O-5 — Faible, performance : une tâche par écriture d'état de VTherm participant

- Preuve : le rappel d'écoute `calculate_nb_active_devices` est une coroutine ; Home Assistant crée une tâche par événement, même filtré, comme pour l'écoute de puissance existante. Les tests bornent les appels et écritures (1 à 2, AC-015) mais ne mesurent pas ce coût.
- Impact : non mesuré ; borné par le nombre de VTherm participants et sans E/S.
- Recommandation : aucune action ; envisager un pré-filtre synchrone (`@callback`) seulement si une mesure l'impose.

### O-6 — Observation, maintenabilité et documentation

- `_refresh_central_boiler_active_devices` répète la chaîne de gardes de [underlyings.py L193-L198](../../custom_components/versatile_thermostat/underlyings.py#L193-L198) et fait croître `base_thermostat.py` (+15 lignes), fichier listé comme volumineux (« une seule mécanique par tâche »). Choix explicite de la conception, validé.
- Résidus éditoriaux non rouverts : statut « proposée » de la conception ; §3.7 et matrice FR-008 « `sensor.py` non modifié » ; §9/§10 « B seule » ; noms et fichiers de tests de §6 et §12.8 différents de ceux livrés ; AC-015 sans test dédié (borné dans deux tests). Décalage cosmétique de l'indentation de `+init_underlyings_completed()` dans le diagramme de [central-boiler.md L28](./central-boiler.md#L28). Docstring de `calculate_nb_active_devices` encore formulée « et la puissance totale » (préexistant).

## 6. Points positifs

- Rafraîchissement unique placé en dernier, derrière la garde `is_ready` existante, sans état supplémentaire.
- Annulation avant reconstruction, sans `await` entre les deux : pas d'écoute orpheline malgré le double appel de `init_vtherm_links` ; libération unique au retrait.
- Aucune boucle : une mise à jour du compteur écrit le capteur et la chaudière, jamais un VTherm ; filtre sur valeur inchangée.
- Idempotence : décision par `_is_on == active`, activation déjà programmée conservée ; vérifié par les tests de répétition.
- Preuves solides : régression réelle sous-jacent → VTherm → compteur → gestionnaire sans forcer `native_value`, rouge sur le parent ; PropertyMock limité à l'isolation de l'écoute.
- Aucune surface publique, chaîne d'interface ni fichier de traduction ajouté ; mémoire à jour (0 erreur).

## 7. Couverture et limites

| Exigence                               | Preuve                                                                 | Discrimine le défaut (parent rouge) |
| -------------------------------------- | ---------------------------------------------------------------------- | ----------------------------------- |
| AC-001, AC-002, AC-009                 | scénario principal (4 combinaisons)                                    | oui                                 |
| AC-003                                 | `test_delayed_activation_after_underlying_initialisation`              | oui                                 |
| AC-005                                 | `test_initial_counter_refresh_with_missing_component` (méthode privée) | oui                                 |
| AC-007                                 | `test_counter_excludes_only_offline_devices`                           | oui                                 |
| AC-012, AC-013                         | cas d'écoute et de réarmement                                          | oui                                 |
| AC-004, AC-006, AC-008, AC-011, AC-014 | cas dédiés                                                             | non (invariants)                    |
| AC-010                                 | 117 tests rejoués ; 265 non rejoués                                    | —                                   |
| AC-015                                 | bornes dans deux tests                                                 | partiel                             |

Limites : pas de suite complète, pas d'instance Home Assistant réelle, aucune mesure de charge, familles `over_switch`/`over_valve` non couvertes par un test d'état tardif, généralité du défaut à ces familles non observée.

## 8. Risques résiduels et décisions

- Aucune décision bloquante. Décisions éventuelles : conserver B malgré O-1 ; accepter O-2 ; choisir nombre ou liste (O-4).
- Risque résiduel : faible ; coût d'écoute (O-5) et non-observation du défaut sur `over_switch`/`over_valve` (O-2).

## 9. Décision proposée

**Approuver** (approbation technique ; pas d'approbation métier ni de déploiement). Aucun défaut ne justifie de refuser le commit. Les points O-1 à O-6 sont des réserves non bloquantes.

## 10. Actions de suivi

1. Utilisateur : décider de la suite des réserves O-1 à O-6 ; aucune correction n'est demandée par la revue.
2. Facultatif : nuancer [central-boiler.md L282](./central-boiler.md) et la conception §12.6 (O-1) ; aligner l'indentation du diagramme (L28).
3. Facultatif : un cas `over_switch` et un cas `over_valve` avec état tardif (O-2).
4. Le rapport reste non commité, en attente de décision. L'issue n'est ni commentée ni fermée.

Mémoire partagée : aucune mise à jour durable suggérée (aucun défaut ; l'observation O-1 vaut pour cette conception, pas pour le projet).
