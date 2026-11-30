# Issue #2292 — Durée égale au minimum d'activation ou de désactivation dans un cycle `over_switch` / Minimum activation or deactivation duration equality in an `over_switch` cycle

## Métadonnées

| Champ             | Valeur                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Nom               | Exécution des durées égales au minimum d'activation et au minimum de désactivation dans l'ordonnanceur de cycle / Execution of durations equal to the minimum activation and minimum deactivation delays in the cycle scheduler                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| Issue             | [#2292 — over_switch TPI: cycle never turns the switch on when on_time equals minimal_activation_delay](https://github.com/jmcollin78/versatile_thermostat/issues/2292)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Version           | 1.0                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| Statut            | Proposée ; périmètre, cause racine et comportement cible issus du [rapport d'analyse de l'issue #2292](../tech-docs/issue-2292-review.md) validé par le mainteneur. Les points de tolérance et d'emplacement laissés à la conception demandent une validation avant développement                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| Date              | 2026-11-30                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| Propriétaire      | Projet Versatile Thermostat                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| Sources analysées | [Rapport d'analyse de l'issue #2292](../tech-docs/issue-2292-review.md), `cycle_tick_logic.py` (`evaluate_need_on`, `evaluate_need_off`, `keep_on_duration_when_postponed`, `compute_target_state`), `cycle_scheduler.py` (`calculate_cycle_times`, `_init_cycle`, `_tick`, chemin de cycle déjà en cours), `prop_algo_tpi.py` (arrondi de `on_percent`), `prop_handler_tpi.py` (réutilisation de la planification), `feature_repair_incorrect_state_manager.py`, `const.py` (`DEFAULT_REPAIR_INCORRECT_STATE`), `underlyings.py` (`is_device_active`, `should_device_be_active`), `documentation/fr/algorithms.md` et `documentation/en/algorithms.md` (section « Minimum Activation or Deactivation Delay »), `tests/test_cycle_tick_logic.py`, `tests/test_issue_2194.py` |

Nature des preuves : lecture ciblée du code et reproduction exécutée hors dépôt pour le rapport d'analyse. Aucune implémentation, aucun test applicatif ni documentation technique n'est produit par cette spécification.

---

## 1. Contexte et objectifs

Le thermostat `over_switch` piloté par cycles répartit une puissance de chauffe — le pourcentage d'activation calculé par l'algorithme (`on_percent`) — en une alternance d'allumages et d'extinctions à l'intérieur d'un cycle de durée `cycle_min`. Deux délais minimaux bornent cette alternance :

- `minimal_activation_delay` : durée minimale d'allumage en secondes ;
- `minimal_deactivation_delay` : durée minimale d'extinction en secondes.

La documentation utilisateur (`documentation/fr/algorithms.md`, section « Délai minimal d'activation ou de désactivation ») définit ces valeurs comme des **minima** : « lorsque le calcul donne un délai de mise sous tension inférieur à cette valeur, le chauffage reste éteint ». Une durée **égale** au minimum est donc une durée acceptable et exécutable.

Deux défauts de même nature affectent l'ordonnanceur de cycle, l'un côté allumage, l'autre côté extinction :

1. **Côté ON.** Lorsque la durée d'allumage calculée pour le cycle vaut exactement `minimal_activation_delay`, la planification retient cette durée (attribut `on_time_sec` non nul, `realized_on_percent` cohérent), mais le relais n'est jamais commuté pendant toute la durée du cycle ; la pièce peut rester sans chaleur jusqu'à la fin du cycle.
2. **Côté OFF.** Lorsque la durée d'extinction calculée vaut exactement `minimal_deactivation_delay`, le relais n'est jamais éteint, cycle après cycle ; à forte consigne, l'équipement reste alimenté en continu.

La décision de commutation est en outre exposée à un aléa d'arrondi flottant : les durées transitent par une conversion en secondes entières puis par un aller-retour fraction → durée, qui peut reconstruire une durée inférieure d'environ `1e-13` au minimum. Une comparaison exacte au seuil rend alors le comportement dépendant d'un écart sans signification métier.

Objectifs de la spécification :

1. établir qu'une durée égale au minimum considéré est exécutée, côté allumage comme côté extinction ;
2. garantir qu'une durée strictement inférieure au minimum reste rejetée selon la règle métier existante ;
3. garantir que la durée publiée par les attributs correspond toujours à une durée réellement exécutée ;
4. rendre la décision déterministe pour toute valeur de durée « égale au minimum à l'arrondi près », indépendamment de l'aléa flottant ;
5. préserver les comportements voisins : report d'une marche par le minimum de désactivation, minima à zéro, comptabilité énergétique, configuration utilisateur et gestion d'un cycle déjà en cours.

Le périmètre est interne au cœur : aucun contrat de plugin, aucune nouvelle entité, aucun nouveau service, aucune migration de configuration.

---

## 2. Acteurs et cas d'utilisation

| Acteur                                            | Responsabilités et attentes                                                                                                                                                                             |
| ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Utilisateur                                       | Règle `cycle_min`, `minimal_activation_delay` et `minimal_deactivation_delay` ; attend que la chaleur demandée soit effectivement fournie et que l'équipement soit éteint selon la proportion demandée. |
| Home Assistant                                    | Exécute la boucle d'événements dans laquelle les ticks de cycle doivent rester peu coûteux ; applique les commandes d'allumage et d'extinction adressées au relais.                                     |
| Ordonnanceur de cycle (`CycleScheduler`)          | Planifie la fenêtre d'activation et d'extinction de chaque cycle et décide, à chaque tick, s'il commute réellement le relais.                                                                           |
| Logique de décision de tick (`cycle_tick_logic`)  | Fournit les décisions pures d'allumage et d'extinction et le report d'une marche ; porte la sémantique du seuil minimal.                                                                                |
| Algorithme de régulation (TPI, SmartPI, Auto-TPI) | Calcule `on_percent` à chaque cycle et le transmet à l'ordonnanceur.                                                                                                                                    |
| Sous-jacent (`UnderlyingSwitch`)                  | Reçoit et exécute les commandes d'allumage et d'extinction ; publie l'état commandé et l'état constaté du relais.                                                                                       |

La spécification décrit le comportement de l'**ordonnanceur de cycle**, partagé par tous les algorithmes de régulation ; elle ne décrit pas le comportement propre à un algorithme particulier.

### UC-01 — Allumage à la durée minimale

1. L'algorithme fournit un `on_percent` tel que la durée d'allumage du cycle vaut exactement `minimal_activation_delay`.
2. L'ordonnanceur planifie la fenêtre d'activation et publie une durée d'allumage non nulle.
3. Au tick d'activation, l'ordonnanceur commute le relais.
4. Le relais reste alimenté pendant la durée planifiée, puis le cycle se poursuit selon l'alternance normale.

### UC-02 — Extinction à la durée minimale

1. L'algorithme fournit un `on_percent` tel que la durée d'extinction du cycle vaut exactement `minimal_deactivation_delay`.
2. L'ordonnanceur planifie la fenêtre d'extinction et publie une durée d'extinction non nulle.
3. Au tick d'extinction, l'ordonnanceur éteint le relais.
4. Le relais reste éteint pendant la durée planifiée, puis le cycle se poursuit.

### UC-03 — Durée strictement inférieure au minimum

1. La durée calculée côté allumage est strictement inférieure à `minimal_activation_delay` (ou côté extinction strictement inférieure à `minimal_deactivation_delay`).
2. L'ordonnanceur applique la règle métier existante : la durée est ramenée à zéro côté allumage, ou la fenêtre est étendue à l'activation continue côté extinction.
3. Aucune commutation plus courte que le minimum n'est exécutée.

### UC-04 — Cycle déjà en cours

1. Un cycle est en cours avec une durée d'allumage non nulle.
2. Une nouvelle demande de puissance arrive pendant le cycle.
3. L'ordonnanceur mémorise la demande pour la répétition suivante sans interrompre le cycle en cours.

### UC-05 — Minima à zéro

1. `minimal_deactivation_delay` vaut `0` (valeur par défaut) et, le cas échéant, `minimal_activation_delay` vaut `0`.
2. Aucune durée n'est rejetée par un minimum.
3. Le cycle s'exécute selon la proportion demandée, sans restriction ajoutée.

---

## 3. Exigences fonctionnelles

| ID     | Exigence                                                                                                                                                                                                                                                                                                                                                                           |
| ------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| FR-001 | Le système doit exécuter une durée d'allumage égale à `minimal_activation_delay` : le relais est commuté au début de la fenêtre d'activation planifiée et reste alimenté pendant la durée planifiée.                                                                                                                                                                               |
| FR-002 | Le système doit exécuter une durée d'extinction égale à `minimal_deactivation_delay` : le relais est éteint au début de la fenêtre d'extinction planifiée et reste éteint pendant la durée planifiée.                                                                                                                                                                              |
| FR-003 | Le système doit conserver la règle de rejet sous le minimum : une durée d'allumage strictement inférieure à `minimal_activation_delay` est ramenée à zéro, et une durée d'extinction strictement inférieure à `minimal_deactivation_delay` conduit à une activation continue sur le cycle.                                                                                         |
| FR-004 | Le système doit garantir la cohérence entre la durée publiée (`on_time_sec`, `off_time_sec`, `realized_on_percent` / `power_percent`) et la durée réellement exécutée : aucune durée publiée non nulle ne doit correspondre à une absence de commutation ; la durée publiée ne peut pas être inférieure au minimum accepté, y compris après conversion d'unité ou arrondi interne. |
| FR-005 | Le système doit décider de la commutation selon une comparaison déterministe : une durée égale au minimum à l'arrondi près conduit à la même décision que la durée exactement égale, indépendamment de l'écart flottant résiduel.                                                                                                                                                  |
| FR-006 | Le système doit appliquer une même règle de « durée suffisante » à la planification de la fenêtre et à la décision d'exécution, de sorte que planification et exécution ne puissent pas diverger sur la même durée.                                                                                                                                                                |
| FR-007 | Le système doit continuer de respecter les deux minima simultanément : aucune commutation d'allumage ou d'extinction plus courte que le minimum correspondant ne doit être exécutée.                                                                                                                                                                                               |
| FR-008 | Le système doit conserver le mécanisme de report d'une marche par le minimum de désactivation : une marche reportée conserve sa durée planifiée, seule la partie qui ne tient plus dans le cycle étant perdue.                                                                                                                                                                     |
| FR-009 | Le système doit conserver le comportement existant lorsque les minima valent `0` : aucune durée n'est rejetée ni étendue par un minimum nul.                                                                                                                                                                                                                                       |
| FR-010 | Le système doit conserver la comptabilité énergétique (`e_eff`, `penalty`) au-delà de l'effet direct des durées réellement exécutées ; aucune règle de calcul de l'énergie effective ne change.                                                                                                                                                                                    |
| FR-011 | Le système doit conserver le sens et l'unité des options `minimal_activation_delay` et `minimal_deactivation_delay` : aucune migration, aucun renommage, aucune nouvelle option.                                                                                                                                                                                                   |
| FR-012 | Le système doit conserver le traitement d'une demande reçue pendant un cycle actif à durée d'allumage non nulle : la demande est mémorisée pour la répétition suivante sans interrompre le cycle en cours.                                                                                                                                                                         |
| FR-013 | Le système doit assurer un fonctionnement correct sans recourir à l'option de réparation d'état `repair_incorrect_state` ; cette option, désactivée par défaut, ne constitue ni un filet de sécurité ni une condition de bon fonctionnement.                                                                                                                                       |
| FR-014 | Le système doit appliquer ce comportement aux thermostats `over_switch` pilotés par cycles, quel que soit l'algorithme de régulation qui fournit `on_percent`.                                                                                                                                                                                                                     |
| FR-015 | Le système doit conserver inchangé le chemin par lequel `on_percent` est produit et arrondi par l'algorithme ; la résolution de `on_percent` n'est pas modifiée par ce comportement.                                                                                                                                                                                               |

---

## 4. Règles métier

| ID     | Règle                                                                                                                                                                                                                                             |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| BR-001 | `minimal_activation_delay` et `minimal_deactivation_delay` sont des durées **minimales acceptables** ; une durée exactement égale à l'un de ces minima est conforme et doit être exécutée.                                                        |
| BR-002 | Une durée d'allumage strictement inférieure à `minimal_activation_delay` est rejetée : l'allumage est ramené à zéro pour le cycle, afin d'éviter une commutation trop courte pour chauffer l'équipement.                                          |
| BR-003 | Une durée d'extinction strictement inférieure à `minimal_deactivation_delay` est rejetée : le relais reste alimenté sans interruption sur le cycle, afin d'éviter un clignotement inefficace.                                                     |
| BR-004 | La comparaison au seuil s'effectue avec une tolérance qui neutralise l'écart d'arrondi flottant ; un écart de l'ordre de `1e-13` seconde n'a aucune signification métier et ne doit pas changer la décision.                                      |
| BR-005 | La décision est unique pour une durée donnée : une même durée ne peut pas être simultanément rejetée par la planification et retenue par l'exécution, ni l'inverse.                                                                               |
| BR-006 | Le report d'une marche par le minimum de désactivation déplace le début de l'allumage sans raccourcir sa durée planifiée ; le déplacement s'effectue dans la limite du cycle en cours.                                                            |
| BR-007 | La règle de seuil est indépendante de l'algorithme : TPI, SmartPI et Auto-TPI partagent la même décision pour une même durée.                                                                                                                     |
| BR-008 | Un minimum à `0` n'impose aucune contrainte : aucune durée n'est rejetée, aucune fenêtre n'est étendue au-delà de la proportion demandée.                                                                                                         |
| BR-009 | Les deux minima se cumulent sans conflit : une durée d'allumage conforme au minimum d'activation ne dispense pas de respecter le minimum de désactivation, et réciproquement.                                                                     |
| BR-010 | La durée publiée dans les attributs d'état décrit la durée que l'ordonnanceur exécute ; une durée publiée non nulle est toujours associée à une commutation effective dans le cycle, et sa valeur ne peut pas être inférieure au minimum accepté. |

---

## 5. Contraintes fonctionnelles

- **Performance** : la décision de commutation s'exécute à chaque tick dans la boucle d'événements de Home Assistant ; elle reste une comparaison en mémoire, sans accès bloquant, sans attente réseau et sans écriture d'état supplémentaire par tick.
- **Compatibilité** : aucune rupture de contrat d'API interne, aucune migration de configuration, aucun changement du format persisté, aucune modification des noms ni des unités d'options.
- **Sécurité de l'équipement** : aucune commutation plus courte que les minima respectifs n'est introduite ; les durées égales aux minima restent, par définition, considérées sûres par la documentation utilisateur.
- **Disponibilité** : un état de relais absent, `unknown` ou `unavailable` ne change pas la sémantique du seuil ; la décision porte sur la durée calculée.
- **Diagnostic** : l'absence de commutation à l'égalité du seuil ne doit plus constituer un état durable à diagnostiquer ; l'option `repair_incorrect_state` reste une fonction de réparation indépendante.
- **Confidentialité** : aucune donnée supplémentaire n'est collectée ; le comportement concerne uniquement l'ordonnancement des commandes du relais.

---

## 6. Critères d'acceptation

| ID     | Scénario                                                                                                                                                                              | Résultat attendu                                                                                                                                                                                 |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| AC-001 | Cycle de `7200` s, `minimal_activation_delay` = `1800` s, `minimal_deactivation_delay` = `1800` s, `on_percent` = `0,25` (durée d'allumage = `1800` s = minimum d'activation).        | L'ordonnanceur commute le relais ; `on_time_sec` = `1800` et `realized_on_percent` = `25` ; le relais reste alimenté pendant la fenêtre planifiée. Le test échoue sur le comportement antérieur. |
| AC-002 | Même cycle et mêmes minima, `on_percent` = `0,75` (durée d'extinction = `1800` s = minimum de désactivation).                                                                         | L'ordonnanceur éteint le relais ; `off_time_sec` = `1800` ; le relais reste éteint pendant la durée planifiée.                                                                                   |
| AC-003 | Cas AC-002 répété sur douze cycles consécutifs à `on_percent` = `0,75`.                                                                                                               | Chaque cycle comporte une extinction réelle ; le relais n'est pas alimenté en continu sur l'ensemble des cycles (une extinction par cycle, sans blocage).                                        |
| AC-004 | `on_percent` tel que la durée d'allumage vaut `1728` s, strictement inférieure à `minimal_activation_delay` = `1800` s.                                                               | Aucune commutation d'allumage ; `on_time_sec` = `0` ; la règle de rejet sous le minimum est conservée.                                                                                           |
| AC-005 | `on_percent` tel que la durée d'extinction vaut `1728` s, strictement inférieure à `minimal_deactivation_delay` = `1800` s.                                                           | Aucune commutation d'extinction ; la fenêtre est étendue à une activation continue sur le cycle (`off_time_sec` = `0`) ; la règle de rejet sous le minimum est conservée.                        |
| AC-006 | Configuration par défaut : `minimal_activation_delay` = `10` s, `minimal_deactivation_delay` = `0` s, avec un `on_percent` nul, intermédiaire et plein.                               | Les allumages et extinctions correspondent à la proportion demandée ; le minimum de désactivation nul n'ajoute aucune restriction ; aucune régression sur le comportement par défaut.            |
| AC-007 | Cas d'arrondi flottant défavorable : cycle de `90` min, `on_percent` = `0,69`, durée reconstruite inférieure au minimum d'environ `1e-13` seconde.                                    | La décision est identique à celle obtenue pour la durée exactement égale au minimum : la commutation est exécutée ; le comportement ne dépend pas de la valeur résiduelle de l'arrondi.          |
| AC-008 | Parcours de la grille réellement atteignable (`on_percent` à deux décimales, `cycle_min` de `5` à `180`), en comparant pour chaque point la durée publiée et la commutation observée. | Aucun point ne présente une durée publiée non nulle sans commutation correspondante (FR-004, BR-010) ni une durée publiée nulle avec commutation.                                                |
| AC-009 | Non-régression du report : une marche reportée par le minimum de désactivation est observée sur un cycle où le début de l'allumage est décalé.                                        | La marche reportée conserve sa durée planifiée ; seule la partie qui ne tient plus dans le cycle est perdue (FR-008, BR-006).                                                                    |
| AC-010 | `repair_incorrect_state` désactivé (valeur par défaut) sur les scénarios AC-001 et AC-002.                                                                                            | Le relais est correctement commuté sans aucune intervention de la réparation d'état ; la réparation n'est pas requise pour un fonctionnement correct (FR-013).                                   |
| AC-011 | Minima tous les deux à `0`, avec un `on_percent` intermédiaire.                                                                                                                       | Les durées d'allumage et d'extinction non nulles sont exécutées sans rejet ni extension par un minimum nul (FR-009, BR-008).                                                                     |
| AC-012 | Une nouvelle demande de puissance arrive pendant un cycle actif à durée d'allumage non nulle.                                                                                         | Le cycle en cours n'est pas interrompu ; la demande est mémorisée pour la répétition suivante (FR-012).                                                                                          |
| AC-013 | Deux durées égales au minimum d'activation, l'une exactement égale et l'autre inférieure d'environ `1e-13` seconde après conversion.                                                  | Les deux durées conduisent à la même décision d'exécution (FR-005, BR-004).                                                                                                                      |

---

## 7. Fonctions non prises en compte

Sont explicitement hors du périmètre de ce lot :

1. **Mode vanne** (`over_valve`, mode passthrough) : il ne passe pas par le calcul des ticks de cycle et n'est donc pas régi par la décision de seuil décrite ici. Il est exclu et ne nécessite aucun changement pour ce comportement.
2. **Thermostats `over_climate` avec régulation de vanne** (`ThermostatOverClimateValve`) : ce thermostat construit un ordonnanceur de cycle et traverse donc bien le calcul des durées d'allumage et d'extinction. Son ordonnanceur est toutefois détecté en mode vanne, et en mode vanne aucune commutation ne dépend de ces durées : la commande de vanne est une position en pourcentage appliquée directement. Les secondes calculées y restent des valeurs de diagnostic ; la notion de durée minimale d'allumage/extinction décrite ici ne conditionne donc aucune commutation pour ces thermostats. Voir le risque correspondant dans la conception ([`issue-2292-design.md`](../tech-docs/issue-2292-design.md)).
3. **Algorithmes de régulation** (TPI, SmartPI, Auto-TPI) et la production ou l'arrondi de `on_percent` : seul l'ordonnanceur de cycle est concerné ; la résolution de `on_percent` reste inchangée.
4. **Option de réparation d'état** (`repair_incorrect_state`) : elle conserve son rôle, sa valeur par défaut et ses mécanismes ; elle n'est ni modifiée, ni utilisée comme correctif de ce comportement.
5. **Chemin « cycle déjà en cours »** qui mémorise une demande sans interrompre le cycle : son fonctionnement est voulu et reste inchangé.
6. **Comptabilité énergétique** (`e_eff`, `penalty`) : aucune règle de calcul n'est modifiée ; seule la durée effectivement exécutée alimente le calcul comme avant.
7. **Composants externes** : plugins et paquet `vtherm_api`, qui n'exposent aucune notion de seuil de durée d'activation.

Justification : chacun de ces éléments constitue un comportement ou un contrat distinct, non nécessaire à l'exécution correcte des durées égales aux minima.

---

## 8. Évolutions futures proposées

- **Observabilité des décisions de seuil** : exposer, à des fins de diagnostic, la décision prise à l'égalité du seuil (durée calculée, seuil, décision), sans modifier le comportement. Non requis par le défaut traité.
- **Note de dépannage** : documenter un contournement temporaire (choisir un minimum non multiple du pas de puissance) pour les installations antérieures au comportement cible, tant que la version concernée est en service.
- **Couverture élargie du mode vanne** : établir si un mécanisme équivalent de durée minimale a un sens pour le mode vanne, hors du présent périmètre.

Ces évolutions ne constituent pas des exigences actuelles.

---

## 9. Hypothèses, questions ouvertes et traçabilité

### Hypothèses

- Une durée égale au minimum est un comportement sûr et voulu pour l'équipement, conformément à la documentation utilisateur et à la planification existante qui accepte déjà l'égalité.
- L'écart d'arrondi de l'ordre de `1e-13` seconde n'a aucune signification métier ; une tolérance est acceptable.
- Aucun cas d'usage documenté ne dépend du refus d'une durée égale au minimum.

### Questions ouvertes, laissées à la conception

1. **Forme exacte de la tolérance** : valeur absolue (par exemple de l'ordre de la milliseconde) ou comparaison en secondes entières arrondies. La spécification exige une même décision pour une durée « égale au minimum à l'arrondi près » sans imposer la forme.
2. **Emplacement du prédicat de durée suffisante** : un prédicat unique partagé par la planification et l'exécution, à situer dans le module de logique de tick, afin d'éviter toute divergence future.
3. **Ordre des règles de planification** : priorité entre le rejet sous le minimum d'activation et l'extension par le minimum de désactivation lorsqu'une même demande approche les deux bornes.
4. **Portée de l'alignement** : confirmer que la planification et la décision d'exécution utilisent bien la même tolérance sur les deux bornes (allumage et extinction).

### Traçabilité

- Cause racine, mesures de reproduction et décisions de périmètre : [rapport d'analyse de l'issue #2292](../tech-docs/issue-2292-review.md).
- Sémantique de minimum : `documentation/fr/algorithms.md` et `documentation/en/algorithms.md`, section « Minimum Activation or Deactivation Delay ».
- Décision d'allumage/extinction et report : `custom_components/versatile_thermostat/cycle_tick_logic.py` (`evaluate_need_on`, `evaluate_need_off`, `keep_on_duration_when_postponed`).
- Planification et exécution du cycle : `custom_components/versatile_thermostat/cycle_scheduler.py` (`calculate_cycle_times`, `_init_cycle`, `_tick`, chemin de cycle déjà en cours).
- Production de `on_percent` et arrondi : `custom_components/versatile_thermostat/prop_algo_tpi.py`, `prop_handler_tpi.py`.
- Option de réparation par défaut : `custom_components/versatile_thermostat/const.py` (`DEFAULT_REPAIR_INCORRECT_STATE`) et `feature_repair_incorrect_state_manager.py`.
- Tests existants à réviser (ils figent la sémantique du seuil côté exécution) : `tests/test_cycle_tick_logic.py` ; non-régression du report : `tests/test_issue_2194.py`.
