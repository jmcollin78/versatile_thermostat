# Revue post-développement — issue #2292 : durée égale au minimum d'activation ou de désactivation

| Élément                  | Valeur                                                                                                                                                                                |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Issue                    | [#2292](https://github.com/jmcollin78/versatile_thermostat/issues/2292)                                                                                                               |
| Référence de comparaison | `HEAD` (`7da31a1`) contre l'arbre de travail non commité                                                                                                                              |
| Documents de référence   | [revue pré-dev](./issue-2292-review.md), [exigences OpenSpec sur le contrôle des cycles](../../openspec/specs/switch-and-cycle-control/spec.md), [conception](./issue-2292-design.md) |
| Nature de la revue       | Lecture du diff, mesures et mutations exécutées hors dépôt, tests exécutés. Aucun fichier du dépôt n'a été modifié par la revue, hormis ce rapport                                    |
| Décision actuelle        | **Approuver** : aucun constat bloquant ni élevé sur l'implémentation à la seconde, voir [§14](#14-revue-finale-de-limplémentation-à-la-seconde)                                       |
| Décision historique      | ~~Corriger avant approbation~~ : verdict **obsolète** de la version à tolérance de 10 ms (§1 à §12), remplacé par le §14                                                              |

Les sections 1 à 12 conservent, à titre d'historique **obsolète**, les constats et mesures de la version à tolérance de 10 ms ; leur verdict « corriger avant approbation » ne s'applique plus. La section 13 consigne l'implémentation autorisée à la seconde, rapportée par l'implémenteur. La section 14 est la revue indépendante finale de cette implémentation et porte le verdict actuel.

## Conclusion finale actuelle

**Approuver** (validation recommandée, sans déploiement ni approbation métier). Aucun constat bloquant ni élevé. Seules deux observations non bloquantes existent (§14.4). Le correctif `round(duration_sec) >= minimum_sec` est conforme aux exigences validées : prédicat pur partagé, minimum `<= 0` inchangé, gardes `under_dt` strictes conservées, aucun timer, état, configuration ni compensation ajouté. Détail, preuves et limites au [§14](#14-revue-finale-de-limplémentation-à-la-seconde).

## 1. Périmètre et référence

`git status --short` : exactement six fichiers modifiés, tous dans le périmètre annoncé.

| Fichier                                                                                      | Diff réel (hors blancs)                                                  |
| -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| [cycle_tick_logic.py](../../custom_components/versatile_thermostat/cycle_tick_logic.py)      | +27 / −2, plus six suppressions d'espaces en fin de ligne sans rapport   |
| [cycle_scheduler.py](../../custom_components/versatile_thermostat/cycle_scheduler.py)        | +15 / −3                                                                 |
| [test_cycle_tick_logic.py](../../tests/test_cycle_tick_logic.py)                             | deux tests inversés, quatre ajoutés                                      |
| [test_cycle_scheduler.py](../../tests/test_cycle_scheduler.py)                               | une classe de six tests ajoutée                                          |
| [cycle_scheduler.md](./cycle_scheduler.md), [cycle_scheduler-fr.md](./cycle_scheduler-fr.md) | environ 50 lignes utiles chacun, le reste est un reformatage de tableaux |

Fait vérifié : aucun changement dans le chemin `pending`, `feature_repair_incorrect_state_manager.py`, `prop_algo_tpi.py`, `prop_handler_tpi.py`, les plugins ni `vtherm_api`. `_active_on_time_sec > 0` (chemin du cycle en cours) n'est pas touché.

## 2. Exigences et critères

Les critères FR-001 à FR-015, BR-001 à BR-010 et AC-001 à AC-013 de la spécification historique ont servi de base à la vérification ; le comportement actuel est décrit dans la [capacité OpenSpec de contrôle des cycles](../../openspec/specs/switch-and-cycle-control/spec.md). Décision d'architecture de la conception : prédicat unique `is_duration_sufficient` dans le module pur, quatre points d'appel, alignement de la valeur publiée sur le minimum.

## 3. Composants inspectés

- Prédicat et constante : [cycle_tick_logic.py L10-L24](../../custom_components/versatile_thermostat/cycle_tick_logic.py#L10-L24).
- Calcul de `state_duration` : [cycle_tick_logic.py L83](../../custom_components/versatile_thermostat/cycle_tick_logic.py#L83) (`next_tick - current_t`).
- Décisions : [evaluate_need_on L98](../../custom_components/versatile_thermostat/cycle_tick_logic.py#L98), [evaluate_need_off L145](../../custom_components/versatile_thermostat/cycle_tick_logic.py#L145).
- Planification et alignement : [calculate_cycle_times L51-L104](../../custom_components/versatile_thermostat/cycle_scheduler.py#L51-L104).
- Garde de conservation : [_tick L764](../../custom_components/versatile_thermostat/cycle_scheduler.py#L764).
- Plancher de planification : [_tick L811](../../custom_components/versatile_thermostat/cycle_scheduler.py#L811) (`max(0.1, next_global_tick)`).
- Sous-jacent switch : `turn_on` / `turn_off` appellent `hass.services.async_call` sans `blocking` ([underlyings.py L591](../../custom_components/versatile_thermostat/underlyings.py#L591), [L622](../../custom_components/versatile_thermostat/underlyings.py#L622)).

## 4. Validations exécutées

| Commande ou contrôle                                                                                                                      | Résultat                                                                                                                                                                                                                                                                                                        |
| ----------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `.venv/bin/python -m pytest -q` sur `test_cycle_tick_logic`, `test_cycle_scheduler`, `test_issue_2194`, `test_bugs`, `test_issue_2269`    | 124 passed, 1 skipped (reconfirmé)                                                                                                                                                                                                                                                                              |
| Suite complète `tests` en arrière-plan (`-x`)                                                                                             | 1 642 tests : 1 622 passed, 20 skipped, 0 failed, 0 error ; code de sortie 0                                                                                                                                                                                                                                    |
| `python3 .agents/scripts/check_memory.py`                                                                                                 | 0 error, 0 warning                                                                                                                                                                                                                                                                                              |
| Diagnostics éditeur                                                                                                                       | `cycle_tick_logic.py`, `test_cycle_tick_logic.py`, `test_cycle_scheduler.py` : aucun. `cycle_scheduler.py` : uniquement des alertes préexistantes (accès à des membres protégés, `except Exception`, imports inutilisés) ; aucune sur les lignes modifiées                                                      |
| Mutation A (copie hors dépôt) : comparaisons `>` d'origine aux deux décisions et à la garde, prédicat conservé en planification           | 7 rouges : `test_evaluate_need_on_equality_is_applied`, `test_evaluate_need_off_equality_is_applied`, `test_evaluate_need_on_float_residual_equality`, `test_evaluate_need_off_float_residual_equality`, `test_switch_on_at_equality`, `test_switch_off_at_equality`, `test_switch_off_every_cycle_at_equality` |
| Mutation A2 : A plus retour intégral de `calculate_cycle_times` à l'ancien code                                                           | 9 rouges : les 7 ci-dessus plus `test_published_on_time_not_below_min` et `test_published_off_time_not_below_min`                                                                                                                                                                                               |
| Mutation B : seule la tolérance retirée (`>= min`, tolérance 0)                                                                           | 6 rouges : `test_is_duration_sufficient_bounds`, `test_is_duration_sufficient_absorbs_tick_lateness`, les deux tests de résidu flottant, les deux tests de durée publiée. Les trois tests d'égalité au niveau ordonnanceur restent **verts** (temps gelé, égalité exacte)                                       |
| Mutation C : tolérance `1e-6` (valeur de la conception)                                                                                   | 2 rouges seulement : les deux tests qui figent la valeur `1e-2`                                                                                                                                                                                                                                                 |
| Mutation D : tolérance 0 et sans alignement publié                                                                                        | 6 rouges (mêmes que B)                                                                                                                                                                                                                                                                                          |
| Mutation E : tolérance `1e-6` et sans alignement publié                                                                                   | 4 rouges : les deux tests figeant `1e-2` et les deux tests de durée publiée                                                                                                                                                                                                                                     |
| Mutation F : seule la garde de `_tick` restaurée en `>`                                                                                   | **0 rouge** (145 passed) : aucune assertion ne protège ce point d'appel                                                                                                                                                                                                                                         |
| Sonde de retard de tick (copie hors dépôt) : cycle 7200 s, 75 %, minima 1800 s, tick d'extinction retardé de 0 à 500 ms                   | voir §5, constat 2                                                                                                                                                                                                                                                                                              |
| Grille de 1 490 760 points (cycles 1 à 180 min, `on_percent` à 0,01, minima aux égalités) : ancien contre nouveau `calculate_cycle_times` | 334 différences, toutes aux égalités (dont 323 où `forced_by_timing` passe de vrai à faux) ; `on_time + off_time != cycle` : 309 324 points dans l'ancien comme dans le nouveau code, **0 introduit** ; `on_time > cycle` : 0 ; durée publiée non nulle sous le minimum : 0 (ancien et nouveau)                 |
| Même contrôle, minima `0/0`, `None`, supérieurs au cycle, négatifs (18 180 points chacun)                                                 | 0 différence                                                                                                                                                                                                                                                                                                    |
| Cohérence durée publiée / exécutable sur 622 400 points (minima égaux aux durées nominales, cycles 5 à 180 min)                           | 0 durée publiée non exécutable avec la tolérance `1e-2` comme avec `1e-6` ; écart maximal sous le minimum 9,095e-13 s                                                                                                                                                                                           |
| Mesure de retard de timer asyncio sur boucle inactive (300 timers)                                                                        | médiane 0,5 ms, p99 1,3 ms, maximum 2,7 ms                                                                                                                                                                                                                                                                      |

Nettoyage : copie `/tmp/vt_mut` et scripts supprimés ; `git status --short` revérifié, identique (six fichiers) avant la création de ce rapport.

## 5. Constats classés par gravité

### Élevé 1 — Documentation technique française corrompue et contradictoire

- **Preuve** : [cycle_scheduler-fr.md L147](./cycle_scheduler-fr.md#L147) annonce la tolérance « (1 µs) » alors que le code vaut `1e-2` et que la version anglaise dit « 10 ms ». La ligne [L152](./cycle_scheduler-fr.md#L152) contient une barrière de code orpheline de sept apostrophes inversées suivie de `markdown`, absente de `HEAD`. Un contrôle d'équilibre des barrières donne : `HEAD` sans barrière ouverte, arbre de travail avec une barrière de 7 ouverte à la ligne 152 qui n'est jamais fermée. La phrase « Cette fonction est également appelée directement par les gestionnaires (TPI, SmartPI)… » et le séparateur `---` avant la section 5 ont été supprimés ; la version anglaise conserve la phrase.
- **Impact** : tout le reste du document français (sections 5 et suivantes) s'affiche comme un bloc de code ; deux langues décrivent deux tolérances différentes.
- **Probabilité** : certaine (défaut présent dans l'arbre de travail).
- **Recommandation** : supprimer la ligne 152, rétablir la phrase et le séparateur, aligner la valeur sur la décision finale de tolérance.

### Moyen 2 — La tolérance de 10 ms n'est pas une garantie contre le retard de tick ; le symptôme de l'issue subsiste au-delà

- **Faits vérifiés** :
  - `state_duration = next_tick - current_t` avec `current_t` issu de l'horloge réelle ([cycle_tick_logic.py L83](../../custom_components/versatile_thermostat/cycle_tick_logic.py#L83), [cycle_scheduler.py L712](../../custom_components/versatile_thermostat/cycle_scheduler.py#L712)). Un tick qui se déclenche avec un retard δ voit donc une durée restante réduite de δ. Seul le tick initial est exempt (`current_t` forcé à 0) : le cas AC-001 à l'allumage initial n'est pas concerné, mais l'extinction (AC-002, AC-003) et tout allumage décalé d'un offset le sont.
  - L'ordonnanceur replanifie après `await under.turn_on()` / `turn_off()` ([L755](../../custom_components/versatile_thermostat/cycle_scheduler.py#L755)) : la latence de la commande s'ajoute au retard. Les appels de service ne sont pas bloquants, donc cette latence est faible, mais elle n'est pas nulle.
  - Sonde exécutée (extinction à l'égalité, retard δ du tick d'extinction) : `turn_off` appelé avec tolérance `1e-2` pour δ ≤ 9 ms, **non appelé** pour δ = 11, 50 et 500 ms ; avec `1e-6` ou `0`, non appelé dès δ = 0,5 ms ; appelé uniquement pour δ = 0.
- **Inférence** (non exécutée jusqu'à la fin de cycle) : un `skip` à ce point replanifie dans le passé (`new_off_t = max(0, off_t − state_duration)`), le relais reste alimenté jusqu'à la fin du cycle, ce qui est le symptôme de l'issue.
- **Impact** : sur un Home Assistant chargé, un retard supérieur à 10 ms est plausible ; la correction fonctionne alors par intermittence. Mesure indicative sur boucle inactive : maximum 2,7 ms, donc le cas nominal est couvert ; le comportement en charge n'est **pas vérifié**.
- **Probabilité** : faible à moyenne, dépend de la charge.
- **Recommandation** : décision humaine. Option 1, accepter la limite et la documenter (retard maximal toléré 10 ms). Option 2, supprimer la dépendance au retard en comparant la durée de phase **planifiée** (indépendante de l'horloge) au minimum, plutôt que la durée restante ; cela relève d'une modification de conception de `evaluate_need_*`.

### Moyen 3 — Écart conception / implémentation sur la tolérance, conception non mise à jour

Lors de l'examen du code, la conception indiquait `1e-6` et l'implémentation `1e-2`. La préférence initiale de la revue pour `1e-2` ne résout pas le défaut au-delà de 10 ms de retard. La spécification et la conception proposent une comparaison à la seconde, conformément au cadrage fonctionnel des §10 et §11 ; le code examiné reste à `1e-2` dans l'attente de la validation de cette proposition.

### Moyen 4 — La garde de conservation de `_tick` n'est protégée par aucun test (mutation survivante)

- **Preuve** : mutation F, 145 passed. `test_issue_2194` n'exerce pas l'égalité (minima 899 s et 600 s).
- **Analyse de l'effet de bord** : dans la branche `skip`, `under_dt < min_deactivation` est toujours vrai quand la durée est suffisante (sinon l'action serait `turn_on`). Le prédicat étend donc la conservation de durée à l'égalité et à la bande de 10 ms sous le minimum, sans toucher #2194. Report de #2194 préservé (tests verts, `keep_on_duration_when_postponed` inchangé). Pas d'effet de bord relevé, mais la modification n'est pas verrouillée.
- **Recommandation** : un test d'égalité avec report par le minimum de désactivation (`under_dt < min_deactivation`, `state_duration == min_activation`) qui échoue avec la garde en `>`.

### Moyen 5 — Critères d'acceptation non couverts ou partiels (voir §7)

AC-008 (parcours de grille) n'est testé que sur deux points ; AC-004 et AC-005 ne sont pas testés avec les valeurs spécifiées ; aucun test de bout en bout planification → tick avec résidu flottant (AC-007 uniquement sur fonctions pures) ; aucun test de retard de tick, qui est pourtant la justification de la valeur `1e-2`.

### Faible 6 — Justification de la tolérance inexacte dans le code et la documentation anglaise

[cycle_tick_logic.py L3-L9](../../custom_components/versatile_thermostat/cycle_tick_logic.py#L3-L9) et [cycle_scheduler.md L147](./cycle_scheduler.md#L147) présentent `10 ms` comme « un dixième du plancher de 0,1 s » sous lequel aucun tick n'est planifié. Le plancher ([L811](../../custom_components/versatile_thermostat/cycle_scheduler.py#L811)) borne la durée **demandée** d'un tick, sans lien avec son retard ; il peut même **créer** un retard allant jusqu'à 100 ms lorsque l'évènement suivant est à moins de 0,1 s. Le plancher existe bien, mais l'argument de proportion n'est ni dérivé ni mesuré. L'affirmation « ne peut que se déclencher en retard » est approximative (asyncio peut déclencher au plus d'une résolution d'horloge en avance, négligeable). Le commentaire de sept lignes dépasse aussi la consigne de commentaire court du projet.

### Faible 7 — Bruit hors périmètre dans le diff

Six suppressions d'espaces en fin de ligne dans `cycle_tick_logic.py` et le reformatage de nombreux tableaux dans les deux documents (`git diff --stat` : 160 et 179 lignes contre environ 50 utiles). Règle de périmètre de `AGENTS.md` (règle 5). Sans effet fonctionnel.

### Faible 8 — Tests

- `test_switch_on_at_equality` vérifie `on_t` et `off_t`, pas `on_time_sec` ni `realized_on_percent` = 25 comme l'énonce AC-001.
- `test_default_minima_cycle_behaviour` utilise les minima 10/0, pas 0/0 (AC-011) ; le cas 0/0 n'est couvert que par `is_duration_sufficient(0.0, 0)`.
- Les trois tests d'égalité de l'ordonnanceur restent verts avec une tolérance nulle (mutation B) : ils ne prouvent pas la tolérance, seuls les tests de fonctions pures le font.

## 6. Écart de tolérance `1e-6` (conception) contre `1e-2` (code), tranché

| Question                                                                    | Réponse                                                                                                                                                                                                                                                                                                                                      | Statut                                                                  |
| --------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| (a) La justification du code est-elle exacte ?                              | Le mécanisme est exact : `state_duration` dépend de l'horloge réelle, un tick retardé de δ réduit la durée de δ, ce qui transforme l'égalité en `minimum − δ`. La proportion « un dixième du plancher 0,1 s » est arbitraire et non liée au code (constat 6).                                                                                | Fait vérifié (mécanisme, sonde) ; argument de proportion non fondé      |
| Un tick tardif produit-il vraiment `state_duration < minimum` ?             | Oui : sonde exécutée, tolérance `1e-6`, retard 0,5 ms : `turn_off` n'est pas appelé. Avec `1e-2` : appelé jusqu'à 9 ms, pas à 11 ms.                                                                                                                                                                                                         | Fait vérifié                                                            |
| Le plancher de 0,1 s existe-t-il ?                                          | Oui, [L811](../../custom_components/versatile_thermostat/cycle_scheduler.py#L811).                                                                                                                                                                                                                                                           | Fait vérifié                                                            |
| La tolérance `1e-6` couvre-t-elle le résidu flottant ?                      | Oui : écart maximal mesuré 9,095e-13 s, couvert par `1e-6` comme par `1e-2` (0 durée publiée non exécutable sur 622 400 points pour les deux).                                                                                                                                                                                               | Fait vérifié                                                            |
| (b) Une tolérance de 10 ms contredit-elle FR-007 / la sécurité équipement ? | Littéralement, une phase peut être exécutée jusqu'à 10 ms sous le minimum, mais la durée publiée est relevée au minimum et la durée physique d'un relais varie déjà de la latence du timer. Ordre de grandeur : 10 ms pour un minimum de 10 s (valeur par défaut, 0,1 %) ou de 1 800 s (5,6e-6). Aucun effet matériel démontré.              | Inférence ; impact matériel non mesuré ; risque faible                  |
| (c) Où corriger l'écart ?                                                   | **Ne retenir ni 1 µs ni 10 ms comme précision fonctionnelle.** Les deux couvrent le résidu flottant, mais aucune ne traite suffisamment les petits retards d'exécution. La proposition des §10 et §11 compare à la seconde dans le prédicat existant, sans mécanisme supplémentaire et sans supprimer les gardes de temps réellement écoulé. | Convergence documentaire réalisée ; implémentation soumise à validation |

Le prédicat seul (mutation B, `>=` sans tolérance) ne suffit pas : il laisse échouer le résidu flottant et la durée publiée ; l'alignement de la durée publiée est nécessaire (mutations D et E : les deux tests de durée publiée échouent sans lui). La nécessité fonctionnelle de l'alignement de bout en bout (cas 145 min / 69 %, minimum 6003 s) découle de ces tests et du raisonnement de la conception ; elle n'a pas été rejouée dans un scénario d'ordonnanceur complet.

## 7. Vérification exigence par exigence

| ID              | Statut                 | Preuve                                                                                        |
| --------------- | ---------------------- | --------------------------------------------------------------------------------------------- |
| FR-001          | Satisfait              | `test_switch_on_at_equality`, rouge en mutation A                                             |
| FR-002          | Satisfait sous réserve | `test_switch_off_at_equality`, rouge en A ; vrai pour un retard de tick ≤ 10 ms (constat 2)   |
| FR-003          | Satisfait              | mêmes durées qu'avant hors égalité (grille : 0 différence hors égalités) ; `test_tpi.py` vert |
| FR-004          | Satisfait              | 0 durée publiée non nulle sous le minimum sur la grille ; tests de durée publiée              |
| FR-005          | Satisfait              | tests de résidu flottant sur fonctions pures                                                  |
| FR-006          | Satisfait              | un seul prédicat, quatre points d'appel (lecture du code)                                     |
| FR-007          | Partiel                | bande de 10 ms sous le minimum acceptée (§6 b)                                                |
| FR-008          | Partiel                | `test_issue_2194` vert ; garde modifiée non verrouillée (mutation F)                          |
| FR-009          | Satisfait              | 0 différence avec minima `0/0`, `None`, supérieurs au cycle, négatifs                         |
| FR-010          | Satisfait              | `compute_e_eff` et pénalités non modifiés, suite complète verte                               |
| FR-011          | Satisfait              | aucun fichier de configuration, constante `CONF_*` ni traduction modifié                      |
| FR-012          | Satisfait              | chemin non modifié ; `test_switch_pending_request_receipt_at_next_cycle` et `test_bugs` verts |
| FR-013          | Satisfait              | `repair_incorrect_state` non touché, non nécessaire aux scénarios                             |
| FR-014          | Satisfait              | logique partagée, aucun algorithme modifié                                                    |
| FR-015          | Satisfait              | `prop_algo_tpi.py` non modifié                                                                |
| BR-001 à BR-003 | Satisfait              | égalité exécutée, strictement sous le minimum rejeté                                          |
| BR-004          | Satisfait              | tolérance déterministe ; plus large que nécessaire pour le seul résidu (§6)                   |
| BR-005          | Satisfait              | prédicat unique                                                                               |
| BR-006          | Partiel                | voir FR-008                                                                                   |
| BR-007          | Satisfait              | indépendant de l'algorithme (lecture du code)                                                 |
| BR-008          | Satisfait              | minimum nul : le prédicat retourne vrai ; 0 différence mesurée                                |
| BR-009          | Satisfait              | règles dans l'ordre existant ; `on + off == cycle` : 0 cas introduit                          |
| BR-010          | Satisfait              | 0 durée publiée sous le minimum                                                               |

| AC     | Statut                      | Test ou mesure                                                                                                 |
| ------ | --------------------------- | -------------------------------------------------------------------------------------------------------------- |
| AC-001 | Partiel                     | `test_switch_on_at_equality` ; `on_time_sec` et `realized_on_percent` non assertés                             |
| AC-002 | Satisfait                   | `test_switch_off_at_equality`                                                                                  |
| AC-003 | Satisfait                   | `test_switch_off_every_cycle_at_equality` (douze cycles) ; sans retard de tick                                 |
| AC-004 | Non couvert                 | pas de test à 1 728 s ; cas équivalents dans `test_tpi.py` (0,09 pour 300 s, minimum 10 s)                     |
| AC-005 | Non couvert                 | pas de test à 1 728 s ; équivalent dans `test_tpi.py` (0,89 pour 300 s, minimum 30 s)                          |
| AC-006 | Satisfait                   | `test_default_minima_cycle_behaviour` (0 %, 50 %, 100 %)                                                       |
| AC-007 | Partiel                     | fonctions pures seulement ; aucun test de bout en bout                                                         |
| AC-008 | Partiel                     | deux points testés ; grille non parcourue dans la suite (mesurée dans cette revue : OK)                        |
| AC-009 | Partiel                     | `test_issue_2194` vert ; égalité du report non testée                                                          |
| AC-010 | Non couvert                 | aucun test n'affirme l'absence de recours à la réparation ; le comportement découle de l'absence de dépendance |
| AC-011 | Partiel                     | minima 10/0 testés, pas 0/0 en test d'ordonnanceur                                                             |
| AC-012 | Satisfait (tests existants) | `test_switch_pending_request_receipt_at_next_cycle`, `test_bugs.py` L865                                       |
| AC-013 | Satisfait                   | `test_evaluate_need_*_float_residual_equality`, `test_is_duration_sufficient_bounds`                           |

Tests inversés : `test_evaluate_need_on_racollage_exact_equality` et `test_evaluate_need_off_racollage_exact_equality` sont bien devenus `test_evaluate_need_on_equality_is_applied` et `test_evaluate_need_off_equality_is_applied`, avec les attentes `turn_on` et `turn_off` ; les tests voisins de rejet sous le minimum sont inchangés.

## 8. Points positifs

- Périmètre respecté, fonctions pures et testables sans Home Assistant.
- Aucune régression mesurée de `calculate_cycle_times` (1,49 million de points, minima nuls, `None`, supérieurs au cycle, négatifs).
- L'implémentation a corrigé de façon pertinente la valeur de tolérance par rapport à la conception.
- La logique « une seule définition de durée suffisante » supprime la divergence planification / exécution.

## 9. Couverture et limites

- Non vérifié : comportement sous charge réelle de Home Assistant (retard de timer au-delà de 3 ms), effet physique sur un relais, fin de cycle après un `skip` tardif exécutée de bout en bout (inférence par lecture du code).
- Non vérifié : mode vanne (`over_climate` avec régulation de vanne) ; seules la lecture du code et la suite verte l'appuient.
- La suite complète a été lancée avec `-x` ; elle a terminé sans échec, la limitation n'a donc pas masqué de résultat.
- Les mesures de grille portent sur `on_percent` à deux décimales ; d'autres algorithmes peuvent produire des pourcentages plus fins (non mesurés).

## 10. Risques résiduels et décisions nécessaires

Le cadrage fonctionnel accepte les écarts de quelques millisecondes pour le pilotage des radiateurs : ils ne doivent pas empêcher un allumage ou une extinction. Une précision à la microseconde n'est pas une exigence de protection de l'équipement.

La spécification et la conception convergent sur `round(duration_sec) >= minimum_sec` dans le prédicat existant. Les gardes `under_dt` restent inchangées ; aucun timer, état, mécanisme de compensation ni option ne s'ajoute. Les demi-secondes suivent l'arrondi Python vers l'entier pair. Cette proposition couvre les petits retards, sans promettre de rattraper une phase entièrement manquée ou une suspension de Home Assistant.

La validation porte sur cette proposition d'ensemble avant modification du code. Les mesures des §4 à §9 décrivent l'implémentation à 10 ms examinée, pas une validation applicative de l'arrondi à la seconde.

## 11. Décision proposée

> Verdict historique **obsolète** (version à tolérance de 10 ms) : le verdict actuel est au [§14](#14-revue-finale-de-limplémentation-à-la-seconde).

**Corriger avant approbation.**

Actions de suivi :

1. Valider la conception simplifiée à la seconde ; la spécification et la conception concordent sur le périmètre, la couverture des exigences, la faisabilité et les tests, sans contradiction bloquante.
2. Après autorisation, adapter le prédicat existant et ses tests, sans ajout de mécanisme de gestion des retards.
3. Vérifier ON et OFF avec des retards de 5, 20 et 100 ms, dont un allumage à offset non nul (AC-014), ainsi que le maintien des protections de temps écoulé (AC-015).
4. Compléter les tests de report à l'égalité, de durées réellement insuffisantes, de minima nuls et les assertions manquantes relevées par la revue.
5. Réparer la documentation française, aligner les deux langues sur le comportement retenu et retirer le bruit du diff. Ces corrections sont autorisées ; leur contenu comportemental dépend de la validation du point 1.

Aucune modification du code ni des tests n'est réalisée pendant cette convergence. Les résultats applicatifs de la solution à la seconde restent à établir après implémentation.

## 12. Mémoire

Aucune mise à jour de `.agents/context/` requise par cette revue. Les fichiers de contexte ne citent ni la comparaison de seuil ni la tolérance (recherche textuelle sur `min_activation`, `racollage`, `calculate_cycle_times`, `cycle_tick_logic`) ; `architecture.md` et `runtime-flow.md` décrivent le rôle des fonctions, resté exact. À proposer à la session d'orchestration, uniquement si le mainteneur retient le piège : « une durée de phase est comparée à l'horloge réelle ; un tick retardé réduit la durée restante, donc un seuil exact est faux en pratique » (test d'admission : pas trouvable par deux recherches, vrai au-delà de la tâche, sans identifiant d'issue), dans `context/pitfalls.md`. Les notes locales `.agents/local/tasks/issue-2292/` (ignorées par git) mentionnent encore `1e-6` et sont à rafraîchir par l'orchestrateur.

## 13. Implémentation après validation

Après validation explicite, le prédicat utilise `round(duration_sec) >= minimum_sec`, conserve le minimum nul et supprime la constante de tolérance. Ses appels, l'alignement publié et les gardes strictes `under_dt` sont conservés. Aucun timer, état, drapeau, configuration, réparation ni contrat supplémentaire ; pending, algorithmes et plugins restent inchangés. Les documentations EN/FR décrivent la seconde et la barrière orpheline française est supprimée.

- **RED** : `rtk proxy .venv/bin/python -m pytest -q tests/test_cycle_tick_logic.py tests/test_cycle_scheduler.py -k late_tick_at_minimum --tb=short` : **8 failed, 4 passed** avec 10 ms ; seuls les retards ON/OFF de 20 et 100 ms échouent.
- **GREEN** : même sélection après correction, avec `or is_duration_sufficient_bounds` : **13 passed** ; les deux fichiers complets : **104 passed**. Une mutation AST en mémoire de la seule garde de report en `>` produit **2 échecs sur `off_t`** ; aucun fichier mutant ni copie temporaire.
- Couverture : ON à offset non nul et OFF à 5/20/100 ms ; gardes écoulées encore bloquantes à 5 ms près ; report à l'égalité ; publication 1800/5400 s et callback réel à 0,25 (25 %) ; douze cycles ; 1728 s refusé pour 1800 s ; minima 0/0 ; cycle 90 min à 69 %, minimum 3725 s ; grille 5..180 min à deux décimales (**34 848 décisions pures**). Le scheduler isolé exécute les commandes sans gestionnaire de réparation.
- `rtk proxy .venv/bin/python -m pytest -q tests/test_cycle_tick_logic.py tests/test_cycle_scheduler.py tests/test_issue_2194.py tests/test_bugs.py tests/test_issue_2269.py tests/test_tpi.py --tb=short` : **171 passed, 1 skipped**.
- `rtk proxy .venv/bin/python -m pytest -q tests` : **1648 passed, 20 skipped**, 5 avertissements de dépréciation déjà présents au RED ; exécution terminée sans arrêt anticipé.
- `get_errors` : aucun diagnostic de production ; alertes pylint préexistantes dans les tests et accès protégés supplémentaires pour les assertions internes, conformément aux conventions locales. `rtk proxy python3 .agents/scripts/check_memory.py` : **0 erreur, 0 avertissement**.

Limites : pas d'instance HA ni de relais physique sollicités ; tests scientifiques optionnels non activés, gros retards et phases manquées hors périmètre. Aucun commit, déploiement, redémarrage ou changement d'état HA. Spécification et tableaux utilisateur préservés. Mémoire durable inchangée : la précision métier est explicite dans le prédicat et les documents techniques, sans autre fait satisfaisant le test d'admission.

## 14. Revue finale de l'implémentation à la seconde

Revue indépendante exécutée par le relecteur sur l'arbre de travail non commité (`HEAD` `7da31a1`), après autorisation explicite. Code et tests lus en lecture seule ; aucune correction du produit ni des documents techniques existants.

### 14.1 Périmètre et exigences

- Huit fichiers modifiés, tous attendus : [cycle_tick_logic.py](../../custom_components/versatile_thermostat/cycle_tick_logic.py), [cycle_scheduler.py](../../custom_components/versatile_thermostat/cycle_scheduler.py), [test_cycle_tick_logic.py](../../tests/test_cycle_tick_logic.py), [test_cycle_scheduler.py](../../tests/test_cycle_scheduler.py), la spécification fonctionnelle historique, la [conception](./issue-2292-design.md) et les deux documents [cycle_scheduler.md](./cycle_scheduler.md) / [cycle_scheduler-fr.md](./cycle_scheduler-fr.md). Le comportement actuel est décrit dans la [capacité OpenSpec de contrôle des cycles](../../openspec/specs/switch-and-cycle-control/spec.md). Le rapport est le neuvième (non suivi).
- `git diff HEAD --stat` vide sur `vtherm_api`, `vtherm_smartpi`, `prop_algo_tpi.py`, `prop_handler_tpi.py` et `feature_repair_incorrect_state_manager.py`. Le chemin `pending` (`_active_on_time_sec > 0`) n'est pas modifié. Aucun changement de configuration, de constante ni de traduction.
- Exigences : FR-001..015, BR-001..010 et AC-001..015 de la spécification ; décision mainteneur validée : `round(duration_sec) >= minimum_sec`, demi-seconde Python vers l'entier pair et limite proche de la demi-seconde déjà définies, non rouvertes.

### 14.2 Lecture du code (faits vérifiés)

- Prédicat unique : [cycle_tick_logic.py L3-L8](../../custom_components/versatile_thermostat/cycle_tick_logic.py#L3-L8) ; `minimum_sec <= 0` retourne vrai, sinon `round(duration_sec) >= minimum_sec`. Aucune constante de tolérance restante.
- Appels : [evaluate_need_on L82](../../custom_components/versatile_thermostat/cycle_tick_logic.py#L82), [evaluate_need_off L129](../../custom_components/versatile_thermostat/cycle_tick_logic.py#L129), [calculate_cycle_times L81-L101](../../custom_components/versatile_thermostat/cycle_scheduler.py#L81-L101) (ON, OFF et alignement publié), garde de report [_tick L764](../../custom_components/versatile_thermostat/cycle_scheduler.py#L764).
- Gardes `under_dt` : `under_dt >= min_deactivation` (ON) et `under_dt >= min_activation` (OFF) inchangées, la valeur n'est jamais arrondie ; la branche de report conserve `under_dt < self.min_deactivation_delay` exact.
- Bords : minimum par défaut `10`/`0`, `0`/`0`, `None` (converti en `0` dans `calculate_cycle_times`, minima entiers dans le scheduler) et demi-entiers (`9,5` suffisant pour `10`, `10,5` insuffisant pour `11`, `10,5` suffisant pour `10`) vérifiés par lecture et par `test_is_duration_sufficient_bounds`. Les flottants non finis sont hors contrat et non évalués.
- Aucune nouvelle structure : pas de timer, d'état, de drapeau, d'option ni de mécanisme de rattrapage. Pas de branche réservée aux tests ni de monkeypatch du produit : les tests utilisent un double de relais (`make_timed_relay`) et le temps gelé.
- Publication : l'alignement relève la durée acceptée à la seconde au minimum (`float(min_on)` / `float(min_off)`) avant le calcul de l'autre phase ; `_init_cycle` reconstruit la durée depuis la valeur publiée, le prédicat accepte le résidu flottant (`test_float_residual_cycle_executes`).

### 14.3 Validations exécutées

| Vérification                                                                                                                                                                                                                     | Auteur       | Résultat                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `.venv/bin/python -m pytest -q tests/test_cycle_tick_logic.py tests/test_cycle_scheduler.py tests/test_issue_2194.py tests/test_bugs.py tests/test_issue_2269.py tests/test_tpi.py --tb=short`                                   | Relecteur    | **171 passed, 1 skipped**, 5 avertissements de dépréciation de dépendances. Identique au résultat de l'implémenteur                                                                                                                                                                                                                                                                                                                                                                    |
| Suite complète `tests`                                                                                                                                                                                                           | Implémenteur | 1648 passed, 20 skipped, sans arrêt anticipé : **rapportée, non rejouée** par le relecteur (aucun défaut changé depuis, pas de relance concurrente inutile)                                                                                                                                                                                                                                                                                                                            |
| Mutations sur copie temporaire hors dépôt (trois fichiers de tests : 111 tests)                                                                                                                                                  | Relecteur    | Voir tableau ci-dessous ; copie supprimée, `git status --short` inchangé                                                                                                                                                                                                                                                                                                                                                                                                               |
| Comparaison ancien (`HEAD`) / nouveau `calculate_cycle_times`, en mémoire : 163 620 points (cycles 1 à 180 min, 0 à 100 %, minima `10/0`, `None`, `0/0`, `1800/1800`, `30/30`, `3725/0`, `0/3960`, négatifs, supérieur au cycle) | Relecteur    | 8 différences seulement, toutes avec une phase à moins de 0,5 s de son minimum (par exemple 1 min à 16 % avec minimum `10` : 9,6 s accepté et publié à `10`) ; 0 hors proximité                                                                                                                                                                                                                                                                                                        |
| Même comparaison : somme `on + off != cycle`                                                                                                                                                                                     | Relecteur    | 68 854 points dans l'ancien comme dans le nouveau code : troncature préexistante, **0 introduit** par le correctif                                                                                                                                                                                                                                                                                                                                                                     |
| Même comparaison : durée publiée non nulle sous son minimum (minima inférieurs ou égaux au cycle)                                                                                                                                | Relecteur    | 0 dans l'ancien, 0 dans le nouveau                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| `rtk proxy python3 .agents/scripts/check_memory.py`                                                                                                                                                                              | Relecteur    | 0 erreur, 0 avertissement                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| `git diff --check HEAD`                                                                                                                                                                                                          | Relecteur    | Aucune sortie, code 0                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| Diagnostics éditeur (`get_errors`)                                                                                                                                                                                               | Relecteur    | `cycle_tick_logic.py`, `cycle_scheduler.md` et `cycle_scheduler-fr.md` : aucun. `cycle_scheduler.py` : alertes préexistantes (membres protégés, `except Exception`, imports inutilisés `logging` et `compute_e_eff`) ; aucune sur les lignes ajoutées (81-101, 764). Les tests listent des accès protégés attendus par les conventions locales et des alertes d'import antérieures ; la sortie de l'outil est tronquée à 50 résultats : **absence absolue de diagnostic non affirmée** |

Mutations (tests ciblés ; chaque mutation est restaurée avant la suivante) :

| Mutation                                                                   | Tests rouges | Tests concernés                                                                                                         |
| -------------------------------------------------------------------------- | ------------ | ----------------------------------------------------------------------------------------------------------------------- |
| M1 : prédicat `duration >= minimum - 0,01` (ancienne tolérance 10 ms)      | 12           | huit retards de 20 et 100 ms (ON et OFF, fonctions pures et scheduler), bornes, grille, report, garde de temps écoulé   |
| M2 : prédicat `duration > minimum` (comparaison d'origine)                 | 28           | noms non détaillés                                                                                                      |
| M3 : prédicat `duration >= minimum` sans arrondi                           | 22           | noms non détaillés                                                                                                      |
| M4 : garde de report de `_tick` en `state_duration > min_activation_delay` | **2**        | `test_postponed_on_at_equality_keeps_duration` (deux valeurs de `last_change_ago`)                                      |
| M5 : alignement de la durée publiée retiré                                 | 3            | `test_reachable_minimum_duration_grid`, `test_published_on_time_not_below_min`, `test_published_off_time_not_below_min` |
| M6 : raccourci `minimum <= 0` retiré                                       | 1            | `test_is_duration_sufficient_bounds`                                                                                    |
| M7 : `int()` à la place de `round()`                                       | 22           | noms non détaillés                                                                                                      |
| M8 : planification ON conservant l'ancienne comparaison `<`                | 2            | grille, publication                                                                                                     |

Les retards de 20 et 100 ms (ON à offset `3600` et OFF) échouent avec le prédicat à 10 ms (M1) ; l'ensemble échoue aussi avec `>` (M2). La garde de report de `_tick`, seule mutation survivante du rapport historique, est maintenant verrouillée (M4). Il ne s'agit pas d'une batterie de mutations exhaustive.

### 14.4 Constats

**Aucun constat bloquant, élevé, moyen ni faible sur le comportement, la sécurité, les performances ou les tests.** Aucun défaut lié aux exigences validées n'a été trouvé ; aucun défaut n'est inventé pour remplir le rapport.

Observations non bloquantes :

1. *Observation, documentation* : la [conception](./issue-2292-design.md) annonce un statut validé et réalisé ([L8](./issue-2292-design.md#L8)) mais conserve, en fin de §10, des formulations au futur : « le code local conserve `1e-2` tant que cette étape n'est pas réalisée » et « ni l'implémentation ni sa validation applicative ne sont acquises » ([L362-L366](./issue-2292-design.md#L362-L366)). Le statut « Proposée » de la spécification historique correspondait à l'état de la proposition à l'époque. Ces textes sont des enregistrements de conception autorisés et non touchés par cette revue ; aucune conséquence fonctionnelle. Recommandation facultative : aligner les formulations restantes avant clôture.
2. *Observation, périmètre* : [cycle_tick_logic.py](../../custom_components/versatile_thermostat/cycle_tick_logic.py) contient des suppressions d'espaces en fin de ligne sans rapport (cinq lignes de commentaires et de séparateurs). Elles n'ont aucun effet fonctionnel ; `git diff -w` ramène le diff de production à 24 insertions et 5 suppressions pour les deux fichiers. À conserver ou à retirer selon la convention du mainteneur.

Points positifs : prédicat de trois lignes, un seul point de vérité pour la planification, l'exécution et le report ; tests écrits à partir du comportement observable ; mutations de comparaison, d'arrondi, d'alignement et de garde de report toutes détectées ; documentation EN/FR cohérente ; paragraphe TPI/SmartPI conservé dans les deux langues ([EN L155](./cycle_scheduler.md#L155), [FR L155](./cycle_scheduler-fr.md#L155)) ; barrière orpheline française supprimée, 46 barrières de code dans chacun des deux documents ; plus aucune mention de `1e-2`, `1e-6`, `10 ms` ni `1 µs`.

### 14.5 Couverture des critères d'acceptation

| AC     | Statut                                | Preuve relue                                                                                                                                                                                                                                          |
| ------ | ------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| AC-001 | Satisfait                             | [test_switch_on_at_equality L1373](../../tests/test_cycle_scheduler.py#L1373) : `_on_time_sec` 1800, callback publié `on_percent=0.25`, `turn_on` attendu, `off_t` 1800 puis extinction à 1800 s                                                      |
| AC-002 | Satisfait                             | [test_switch_off_at_equality L1405](../../tests/test_cycle_scheduler.py#L1405)                                                                                                                                                                        |
| AC-003 | Satisfait                             | [test_switch_off_every_cycle_at_equality L1530](../../tests/test_cycle_scheduler.py#L1530) (douze cycles)                                                                                                                                             |
| AC-004 | Satisfait                             | [test_insufficient_1728_seconds_is_rejected L1473](../../tests/test_cycle_scheduler.py#L1473), cas ON : `(0, 7200, True)`, aucun `turn_on`                                                                                                            |
| AC-005 | Satisfait                             | même test, cas OFF : `(7200, 0, True)`, `_off_time_sec` 0, aucun `turn_off`                                                                                                                                                                           |
| AC-006 | Satisfait                             | [test_default_minima_cycle_behaviour L1552](../../tests/test_cycle_scheduler.py#L1552) (0 %, 50 %, 100 %)                                                                                                                                             |
| AC-007 | Satisfait                             | [test_float_residual_cycle_executes L1499](../../tests/test_cycle_scheduler.py#L1499) (90 min, 69 %), [fonctions pures L240](../../tests/test_cycle_tick_logic.py#L240) et [L252](../../tests/test_cycle_tick_logic.py#L252)                          |
| AC-008 | Satisfait sur fonctions pures         | [test_reachable_minimum_duration_grid L1299](../../tests/test_cycle_scheduler.py#L1299) : 176 cycles × 99 pourcentages × 2 phases = 34 848 décisions pures (`calculate_cycle_times`, `compute_target_state`, `evaluate_need_*`), sans boucle de ticks |
| AC-009 | Satisfait                             | [test_postponed_on_at_equality_keeps_duration L1450](../../tests/test_cycle_scheduler.py#L1450) et `tests/test_issue_2194.py` verts ; garde de report verrouillée (M4)                                                                                |
| AC-010 | Satisfait                             | scheduler isolé avec thermostat factice, sans gestionnaire de réparation : indépendance démontrée ; un test Home Assistant complet n'est pas nécessaire                                                                                               |
| AC-011 | Satisfait                             | [test_zero_minima_execute_on_and_off L1517](../../tests/test_cycle_scheduler.py#L1517) et `is_duration_sufficient(0.0, 0)`                                                                                                                            |
| AC-012 | Satisfait (tests existants conservés) | `test_switch_pending_request_receipt_at_next_cycle` ([L1019](../../tests/test_cycle_scheduler.py#L1019)) et `tests/test_bugs.py`, verts                                                                                                               |
| AC-013 | Satisfait                             | tests de résidu flottant et [bornes L224](../../tests/test_cycle_tick_logic.py#L224)                                                                                                                                                                  |
| AC-014 | Satisfait                             | [test_late_tick_at_minimum L1331](../../tests/test_cycle_scheduler.py#L1331) (5, 20, 100 ms ; ON avec deux relais, offset `3600` ; OFF) et [version pure L17](../../tests/test_cycle_tick_logic.py#L17)                                               |
| AC-015 | Satisfait                             | [test_elapsed_duration_guard_is_strict L1425](../../tests/test_cycle_scheduler.py#L1425) (5 et 100 ms sous le minimum, ON et OFF) et [version pure L29](../../tests/test_cycle_tick_logic.py#L29)                                                     |

FR-001..015 et BR-001..010 : satisfaits. Les anciens manques de la revue à 10 ms (garde de report, 1 728 s, minima `0/0`, assertions de publication, grille) sont tous couverts par les tests actuels ci-dessus.

### 14.6 Limites de la revue

- Aucun Home Assistant chargé, relais physique, redémarrage ni mode vanne exécutés. Mode vanne : hors périmètre fonctionnel de la spécification.
- Gros retards, phases manquées et suspension de Home Assistant : hors périmètre validé, non évalués.
- Résultats flottants non finis hors contrat : non évalués. Les demi-secondes et la limite proche de la demi-seconde (par exemple 9,6 s publié à `10` avec le minimum par défaut sur un cycle de 1 min) suivent la décision validée et ne sont pas rouverts.
- Suite complète non rejouée par le relecteur ; les mutations couvrent trois fichiers de tests, non les 1 648 tests.
- Les diagnostics éditeur sont tronqués par l'outil (50 sur 137) ; aucune absence absolue n'est affirmée, seulement l'absence de nouvelle alerte sur les lignes ajoutées de production.
- Le rapport est un fichier non suivi par git : `git check-ignore -v` ne retourne aucune règle (code 1) et `git ls-files` ne le connaît pas. Il n'est donc pas ignoré mais non ajouté ; aucun `gitignore` ni `git add` modifié.

### 14.7 Risques résiduels et décisions

Aucune décision humaine n'est rouverte. Risque résiduel faible : en cas de retard de tick supérieur à la demi-seconde ou de phase entièrement manquée, le comportement antérieur subsiste par décision de périmètre.

### 14.8 Décision finale

**Approuver.** Aucun constat bloquant ni élevé. Cette décision ne clôt pas l'issue GitHub et ne vaut pas déploiement.

Actions de suivi (non bloquantes) :

1. Décider si les deux observations du §14.4 sont traitées avant clôture.
2. Inclure le rapport (actuellement non suivi) dans le commit si le mainteneur souhaite le conserver ; aucun commit n'est fait par la revue.
3. Rejouer la suite complète avant fusion si du code change après cette revue.

### 14.9 Mémoire

Aucune écriture dans `.agents/context/` (consigne de la revue). Proposition, uniquement si le mainteneur retient le piège : « une durée de phase comparée à l'horloge réelle est réduite par le retard du tick ; un seuil exact au dixième de seconde échoue en pratique, la comparaison se fait à la seconde dans `is_duration_sufficient` » à ajouter à `context/pitfalls.md` après test d'admission. `check_memory.py` : 0 erreur, 0 avertissement ; aucun changement de `.agents/` (`git status --short .agents` vide). Les notes locales ignorées de la tâche mentionnent encore l'ancienne tolérance et sont à rafraîchir par l'orchestrateur.
