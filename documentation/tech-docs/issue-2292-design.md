# Conception technique — issue #2292 : durée égale au minimum d'activation ou de désactivation dans un cycle

| Élément                       | Valeur                                                                                                     |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------- |
| Issue                         | [#2292](https://github.com/jmcollin78/versatile_thermostat/issues/2292)                                    |
| Spécification de référence    | [`issue-2292-min-duration-equality.md`](../specs/issue-2292-min-duration-equality.md)                      |
| Rapport de revue de référence | [`issue-2292-review.md`](./issue-2292-review.md)                                                           |
| Statut                        | Conception validée à la précision de la seconde ; implémentation autorisée et réalisée                     |
| Version                       | 1.0                                                                                                        |
| Date                          | 2026-11-30                                                                                                 |
| Propriétaire                  | Projet Versatile Thermostat                                                                                |
| Périmètre                     | `cycle_tick_logic.py` (logique pure), `calculate_cycle_times()` et `_tick()` de `cycle_scheduler.py`       |
| Modification réalisée         | Prédicat et tests alignés sur la seconde ; aucune configuration, dépendance ni état Home Assistant modifié |

## 1. Problème et cause racine

Le défaut initial vient de comparaisons incompatibles entre planification et exécution. Avant cette implémentation, le code local contenait déjà le prédicat partagé et l'alignement publié, avec `MIN_DURATION_TOLERANCE_SEC = 1e-2`. Le prédicat applique la comparaison à la seconde décrite ci-dessous ; les preuves d'exécution figurent dans la section d'implémentation du rapport post-développement.

| Étape                              | Défaut initial                                       | Code local vérifié / cible                                                                                  |
| ---------------------------------- | ---------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Planification ON / OFF             | accepte l'égalité, mais expose les résidus flottants | `calculate_cycle_times` utilise déjà `is_duration_sufficient` et l'alignement publié ; conserver ces appels |
| Exécution ON / OFF                 | `state_duration > minimum` refuse l'égalité          | `evaluate_need_on` / `evaluate_need_off` utilisent déjà le prédicat ; changer sa comparaison                |
| Conservation d'une marche reportée | `state_duration > min_activation` exclut l'égalité   | `_tick` utilise déjà le prédicat ; conserver cet appel et le verrouiller par un test                        |

Dans le défaut initial, la planification retient une durée que l'exécution refuse. La branche de refus n'est pas neutre : `evaluate_need_on` calcule `new_on_t = max(0.0, on_t - state_duration)`, `state.off_t` reste inchangé, la fenêtre se referme sur elle-même et le tick suivant produit la même décision. Le relais n'est jamais sollicité pendant le cycle (`skip` perpétuel). Le côté extinction est symétrique : `evaluate_need_off` calcule `new_off_t = max(0.0, off_t - state_duration)` et repousse l'extinction à chaque tick, si bien que le relais reste alimenté.

Le résidu flottant n'est pas la seule cause : `compute_target_state()` calcule `state_duration = next_tick - current_t`, et `_tick()` lit l'horloge réelle hors tick initial. Un retard réduit donc la durée restante, notamment à l'extinction et à l'allumage à offset non nul. Le [constat de retard de tick](./issue-2292-post-development-review.md#5-constats-classés-par-gravité) relève qu'une tolérance de `10` ms ne suffit pas au-delà de cette limite. Quelques millisecondes ne sont pas significatives pour les radiateurs ; FR-003/004/005/007 et BR-002/003/004/010 retiennent la précision de la seconde.

La cible est une seule sémantique de suffisance par arrondi à la seconde, sans compensation des retards ni garantie pour une phase manquée ou Home Assistant suspendu. Les gardes de temps réellement écoulé restent strictement inchangées.

## 2. Décision d'architecture

**Retenu : conserver `is_duration_sufficient` et ses appels existants ; remplacer sa comparaison par `round(duration_sec) >= minimum_sec`, après la branche inchangée `minimum_sec <= 0`. Conserver l'alignement publié d'une durée acceptée légèrement sous le minimum.**

Justification :

1. Le module pur ne contient aucun import ; ses décisions sont testables sans Home Assistant (`AC-007`, `AC-013`, `AC-014`, `AC-015`).
2. Planification, exécution et garde de conservation appellent déjà le même prédicat : aucun nouveau symbole, import ou contrat n'est nécessaire (`FR-006`, `BR-005`). L'unicité vaut pour une même durée ; la durée restante peut différer de la durée planifiée.
3. La précision seconde est une décision fonctionnelle, pas une tolérance numérique à dimensionner. Accepter `9,6` s pour `10` s ou `1799,9` s pour `1800` s est conforme à BR-004 ; `1728` s pour `1800` s reste refusé.
4. Le changement tient dans la comparaison et sa documentation, avec suppression de la constante de tolérance devenue inutile. Aucun timer, suivi d'état, mécanisme de rattrapage ou option n'est ajouté.

**Non retenu :**

- **Comparaison `>=` seule ou microtolérance / plafond de `10` ms** : ne couvre pas AC-014, qui exige ON et OFF avec des retards de `5`, `20` et `100` ms, y compris ON à offset non nul.
- **Comparer une autre durée, compenser le retard ou arrondir toute la chaîne des durées** : inutile pour le besoin ; conserver `state_duration`, les conversions et la planification existantes.
- **Refuser l'égalité côté planification** (`on_time_sec <= min_on → 0`) : met à zéro une puissance non nulle, contredit la documentation utilisateur et laisse la borne OFF intacte.

**Règle « plugin first, lean core »** : il s'agit d'une correction locale de l'invariant de cycle partagé par les algorithmes (`BR-007`, `FR-014`), pas d'une fonctionnalité optionnelle. Aucun plugin ni contrat `vtherm_api` n'est requis ; le périmètre reste celui de la spécification.

## 3. Conception détaillée

### 3.1 Le prédicat partagé

Forme validée et implémentée du prédicat existant dans `cycle_tick_logic.py` :

```python
def is_duration_sufficient(duration_sec: float, minimum_sec: float) -> bool:
    """Compare a phase duration at second precision; zero adds no constraint."""
    if minimum_sec <= 0:
        return True
    return round(duration_sec) >= minimum_sec
```

| Propriété         | Valeur                                                                                              |
| ----------------- | --------------------------------------------------------------------------------------------------- |
| Nom               | `is_duration_sufficient`                                                                            |
| Signature         | `(duration_sec: float, minimum_sec: float) -> bool`                                                 |
| Module            | `cycle_tick_logic.py` (pur, sans dépendance Home Assistant)                                         |
| Précision         | seconde entière, `round` Python sans argument `ndigits` ; aucune constante de tolérance             |
| Symétrie ON / OFF | le même prédicat sert les deux bornes ; il ne connaît pas la phase, seulement une durée et un seuil |
| Minimum à `0`     | retourne `True`, ce qui satisfait `FR-009` / `BR-008` sans branche spéciale à l'appel               |

**Bords.** Pour un minimum entier `m > 0`, `m - 0,1` est accepté et `m - 1` refusé. `m - 0,499999` est accepté ; `m - 0,500001` est refusé. Au demi-entier exact, Python arrondit vers l'entier pair : `m - 0,5` est accepté si `m` est pair (`round(9.5) == 10`), refusé s'il est impair (`round(10.5) == 10 < 11`). L'égalité exacte et les durées supérieures au minimum sont acceptées ; `m + 0,5` reste suffisant quelle que soit la parité. Il n'y a pas de tolérance symétrique ajoutée ni de promesse couvrant tous les retards inférieurs à une seconde.

Ces limites portent sur les durées finies de phase et les minima entiers du chemin existant ; aucun contrat de validation supplémentaire n'est introduit. L'arrondi ne s'applique **jamais** à `under_dt` : un manque de `5` ms sur la phase précédente continue d'interdire la commande, même si la phase demandée est suffisante (`FR-007`, `AC-015`).

### 3.2 Points de code modifiés

Cinq points de référence dans les deux fichiers autorisés pour la conception. Les appels et l'alignement existent déjà ; seul le prédicat et sa documentation demandent un changement de code ultérieur.

| #   | Fichier::symbole                              | Intervention cible                                                                                                       | Exigences                              |
| --- | --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ | -------------------------------------- |
| 1   | `cycle_tick_logic.py::is_duration_sufficient` | remplacer la comparaison par `round`, garder la branche de minimum nul ; retirer la constante et sa justification        | `FR-005`, `BR-004`                     |
| 2   | `cycle_tick_logic.py::evaluate_need_on`       | conserver `under_dt >= min_deactivation and is_duration_sufficient(state_duration, min_activation)`                      | `FR-001`, `FR-007`, `BR-001`, `BR-002` |
| 3   | `cycle_tick_logic.py::evaluate_need_off`      | conserver `under_dt >= min_activation and is_duration_sufficient(state_duration, min_deactivation)`                      | `FR-002`, `FR-007`, `BR-001`, `BR-003` |
| 4   | `cycle_scheduler.py::_tick`                   | conserver `under_dt < self.min_deactivation_delay and is_duration_sufficient(state_duration, self.min_activation_delay)` | `FR-008`, `BR-006`                     |
| 5   | `cycle_scheduler.py::calculate_cycle_times`   | conserver les règles ON / OFF et l'alignement publié (§3.4)                                                              | `FR-003`, `FR-004`, `FR-006`           |

Aucun import ni appel supplémentaire n'est nécessaire ; aucune refactorisation de `cycle_scheduler.py` n'est prévue.

### 3.3 Forme cible des règles de `calculate_cycle_times()`

La fonction conserve sa signature, son type de retour `tuple[int, int, bool]` et ses appelants. Les règles existantes restent dans cet ordre, avec l'alignement ON avant de calculer OFF :

```python
    if on_time_sec > 0 and not is_duration_sufficient(on_time_sec, min_on):
        on_time_sec = 0
        forced_by_timing = True

    if 0 < on_time_sec < min_on and is_duration_sufficient(on_time_sec, min_on):
        on_time_sec = float(min_on)

    off_time_sec = cycle_sec - on_time_sec

    if on_time_sec < cycle_sec and not is_duration_sufficient(off_time_sec, min_off):
        on_time_sec = cycle_sec
        off_time_sec = 0
        forced_by_timing = True

    if 0 < off_time_sec < min_off and is_duration_sufficient(off_time_sec, min_off):
        off_time_sec = float(min_off)
```

Les tests `on_time_sec > 0` et `on_time_sec < cycle_sec` sont conservés : une demande nulle ou pleine n'est pas une phase à rejeter par son propre minimum. `forced_by_timing` reste réservé au rejet ON ou à l'extension continue OFF, pas à l'alignement publié. Les minima nuls ne changent rien (`FR-009`, `BR-008`).

### 3.4 Alignement de la valeur publiée sur le minimum accepté

Le prédicat décide sur le flottant, mais la fonction retourne `int(on_time_sec)` / `int(off_time_sec)`. Une durée de `6002.999999999999` acceptée pour `6003` serait publiée à `6002` sans alignement. La même difficulté concerne toute durée légèrement sous le minimum acceptée à la seconde, par exemple `1799,9` pour `1800` (`FR-004`, `BR-010`).

L'alignement existant de §3.3 est conservé, après chaque règle et avant le retour :

```python
    if 0 < on_time_sec < min_on and is_duration_sufficient(on_time_sec, min_on):
        on_time_sec = float(min_on)
```

La règle symétrique utilise `off_time_sec` / `min_off`, sans recalculer la fenêtre ON après cet alignement OFF. Les cas `calculate_cycle_times(0.69, 145, 6003, 0)` et `(0.56, 150, 0, 3960)` doivent publier respectivement `6003` s ON et `3960` s OFF, sans forçage supplémentaire.

La chaîne cible conserve les conversions existantes : alignement local au minimum accepté → publication entière → reconstruction des fenêtres → comparaison de la durée restante par le prédicat. Avec les gardes `under_dt` satisfaites et un tick dans les cas d'AC-014, le raccourcissement sub-seconde ne supprime pas ON/OFF. Cela ne garantit ni une durée physique exacte, ni `on_time_sec + off_time_sec == cycle_sec` : l'ancienne troncature indépendante peut déjà perdre une seconde. Aucun arrondi global ni correction de cette somme n'est prévu.

L'alignement ne modifie pas les gardes de temps écoulé, ne compense pas un tick tardif et n'ajoute aucun helper ou contrat.

### 3.5 Ordre des règles quand les deux bornes sont proches

Les deux règles de `calculate_cycle_times()` sont conservées **dans leur ordre actuel** : rejet ON d'abord, extension OFF ensuite.

| Situation                                              | Règle ON                                        | Règle OFF                                                       | Résultat                                                     | Motif                                                                           |
| ------------------------------------------------------ | ----------------------------------------------- | --------------------------------------------------------------- | ------------------------------------------------------------ | ------------------------------------------------------------------------------- |
| ON suffisant à la seconde, OFF largement suffisant     | accepte ; aligne ON si légèrement sous `min_on` | sans effet                                                      | ON conservé                                                  | AC-001, BR-004                                                                  |
| ON largement suffisant, OFF suffisant à la seconde     | sans effet                                      | accepte ; aligne la valeur publiée si légèrement sous `min_off` | OFF conservé, sans extension continue                        | AC-002, BR-004                                                                  |
| ON exactement à `min_on` et OFF exactement à `min_off` | accepte                                         | accepte                                                         | les deux phases sont exécutables, sous réserve de `under_dt` | BR-001, BR-009 ; aucune priorité ne refuse une égalité                          |
| OFF réellement insuffisant après le traitement ON      | conserve le résultat ON                         | rejette OFF                                                     | activation continue                                          | BR-003 ; ordre existant, sans réinterprétation des configurations incompatibles |

L'alignement ON précède le calcul OFF : OFF est évalué sur la durée restante après cet alignement, pas sur sa valeur antérieure. À l'égalité des deux minima, aucun n'est rejeté. Une configuration dont les minima ne tiennent pas dans le cycle ne reçoit pas de politique supplémentaire ; l'ordre de rejet ON puis d'extension OFF est conservé.

### 3.6 Symétrie exacte du cas OFF

Les deux décisions utilisent le même prédicat, avec les minima échangés (`min_deactivation` ↔ `min_activation`). Cette symétrie concerne les conditions, pas une modification des branches de report.

| Aspect                                | Allumage (`evaluate_need_on`)                            | Extinction (`evaluate_need_off`)                           |
| ------------------------------------- | -------------------------------------------------------- | ---------------------------------------------------------- |
| Condition de durée de l'autre phase   | `under_dt >= min_deactivation`                           | `under_dt >= min_activation`                               |
| Condition de durée de la phase propre | `is_duration_sufficient(state_duration, min_activation)` | `is_duration_sufficient(state_duration, min_deactivation)` |
| Retour en cas de succès               | `('turn_on', None, 0.0)`                                 | `('turn_off', None, 0.0)`                                  |
| Branche de refus                      | `new_on_t = max(0.0, on_t - state_duration)`             | `new_off_t = max(0.0, off_t - state_duration)`             |
| Signe du penalty                      | positif (chauffe perdue)                                 | négatif (chauffe excédentaire)                             |

Les branches de refus, leurs calculs de `penalty` et les conditions `under_dt` ne changent pas. Une durée dont l'arrondi est inférieur au minimum continue d'emprunter le chemin de refus ; une phase suffisante ne force jamais une commande si `under_dt` est insuffisant, même de quelques millisecondes (`AC-015`).

### 3.7 Non-régression du report de #2194

Le mécanisme `keep_on_duration_when_postponed()` n'est pas modifié. Il est déjà appelé par la garde de conservation de `_tick()` utilisant le prédicat. Scénario de non-régression décrit par les documents de référence pour `tests/test_issue_2194.py` :

- `CYCLE_SEC = 3600`, `MIN_ACTIVATION = 899`, `MIN_DEACTIVATION = 600`, `ON_PERCENT = 0,34` : `state_duration = 1224`, très supérieur à 899. La garde reste vraie avant comme après le changement ; la marche reportée conserve sa durée (`FR-008`, `BR-006`).
- Le test conserve donc son attente `on_t ≈ 561`, `off_t ≈ 561 + 1224`, `penalty ≈ 0`.

Un test spécifique de `_tick()` doit verrouiller `under_dt < min_deactivation` et `state_duration == min_activation` : aucune commande prématurée, début ON reporté et fin décalée de même durée, sauf dépassement du cycle. Il doit échouer si la garde de conservation retrouve `state_duration > min_activation`. Le seul test de #2194 ne couvre pas cette égalité, comme le relève la revue. Répéter légèrement sous le minimum accepté à la seconde vérifie la même garde sans ajouter de mécanisme.

### 3.8 Flux de décision cible

```mermaid
flowchart TD
    A["on_percent (algorithme)"] --> B["calculate_cycle_times()"]
    B --> C{"is_duration_sufficient<br/>on_time_sec, min_on ?"}
    C -- non --> D["on_time_sec = 0<br/>forced_by_timing"]
    C -- oui --> E["aligner ON sur min_on<br/>si accepté légèrement sous le minimum"]
    D --> F{"is_duration_sufficient<br/>off_time_sec, min_off ?"}
    E --> F
    F -- non --> G["activation continue<br/>off_time_sec = 0"]
    F -- oui --> H["aligner OFF si nécessaire<br/>publier les durées entières"]
    G --> H
    H --> I["_init_cycle() : reconstruit on_t, off_t"]
    I --> J["_tick() : state_duration"]
    J --> K{"is_duration_sufficient<br/>state_duration, minimum de la phase ?"}
    K -- oui --> N{"under_dt >= minimum<br/>de la phase précédente ?"}
    N -- oui --> L["turn_on / turn_off"]
    N -- non --> O["report existant ; conserver la marche<br/>si sa garde est satisfaite"]
    K -- non --> M["raccollage : on_t ou off_t décalé"]
    M --> J
```

Le même prédicat aux deux étages garantit la même appréciation d'une durée (`FR-006`). Les gardes de demande nulle/pleine de §3.3 restent applicables ; `under_dt` n'est pas arrondi (`AC-015`).

### 3.9 Interfaces et contrats

| Élément                                                           | Contrat                                                                                          |
| ----------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| `is_duration_sufficient`                                          | pure, sans effet de bord, sans I/O, sans accès à Home Assistant ; retourne `bool`                |
| `is_duration_sufficient` : précision                              | `round` Python à la seconde pour la phase ; minimum nul inchangé ; aucun changement de signature |
| `calculate_cycle_times`                                           | signature, retour entier, ordre des règles et conversions inchangés ; alignement local conservé  |
| `evaluate_need_on` / `evaluate_need_off`                          | signature et tuples de retour inchangés ; seules les valeurs aux bornes changent                 |
| `keep_on_duration_when_postponed`                                 | inchangé                                                                                         |
| `e_eff`, `penalty`, `realized_on_percent`                         | formules inchangées ; les durées qui les alimentent suivent le comportement cible                |
| Options `minimal_activation_delay` / `minimal_deactivation_delay` | sens, unité (secondes), valeur par défaut (10 s / 0 s) et clés `CONF_*` inchangés                |

Aucun nouveau service, aucune entité, aucun attribut, aucune clé de traduction, aucune migration.

Les durées et fenêtres restent en mémoire avec les états existants ; aucune persistance, transition de reprise ou annulation supplémentaire n'est introduite. Les erreurs des commandes, l'annulation, le redémarrage et les phases manquées gardent leur traitement existant ; aucune garantie de commutation n'est ajoutée en cas de suspension de Home Assistant.

## 4. Coût en boucle d'événements

Le prédicat conserve ses appels existants : un arrondi et une comparaison en mémoire, sans I/O, attente réseau, accès à l'état Home Assistant ou écriture d'état supplémentaire. `async_call_later`, le plancher existant de `0,1` s et le calcul de `next_global_tick` restent inchangés. Ce plancher n'est pas une borne du retard réel du tick et ne justifie pas une tolérance. Aucun chiffre de microbenchmark n'est requis pour décider de cette correction locale.

## 5. Matrice de traçabilité

Couverture cible de conception ; les preuves ci-dessous sont les vérifications attendues au développement, pas des résultats acquis pour la proposition `round`.

| Exigence | Réalisation                                                                                  | Preuve                                      |
| -------- | -------------------------------------------------------------------------------------------- | ------------------------------------------- |
| FR-001   | §3.2 point 2 : `is_duration_sufficient` dans `evaluate_need_on`                              | AC-001, `test_switch_on_at_equality`        |
| FR-002   | §3.2 point 3 : `is_duration_sufficient` dans `evaluate_need_off`                             | AC-002, `test_switch_off_at_equality`       |
| FR-003   | §3.3 : rejet après arrondi, `1728 < 1800` conservé                                           | AC-004, AC-005                              |
| FR-004   | §3.4 : alignement publié et commutation à la précision seconde, sous préconditions           | AC-008, AC-014                              |
| FR-005   | §3.1 : arrondi Python commun aux deux phases et ON à offset non nul                          | AC-007, AC-013, AC-014                      |
| FR-006   | §3.1 et §3.8 : même prédicat dans les appels existants                                       | revue de code, matrice §3.2                 |
| FR-007   | §3.1 et §3.6 : phases arrondies, gardes `under_dt` strictes inchangées                       | AC-015, bords de §6.2                       |
| FR-008   | §3.7 : conservation de durée reportée, y compris à l'égalité                                 | AC-009, test de garde reportée              |
| FR-009   | §3.3 : gardes `on_time_sec > 0` et `on_time_sec < cycle_sec` conservées, minimum nul accepté | AC-006, AC-011                              |
| FR-010   | §3.9 : `compute_e_eff` et `penalty` inchangés                                                | `test_compute_e_eff`, suite existante       |
| FR-011   | §3.9 : aucune option, clé `CONF_*` ou unité modifiée                                         | revue de code                               |
| FR-012   | hors périmètre : chemin `_active_on_time_sec > 0` (l. 362) non touché                        | AC-012, suite existante                     |
| FR-013   | aucun appel à `repair_incorrect_state` ; `const.py` non modifié                              | AC-010                                      |
| FR-014   | §3.2 : `cycle_tick_logic` partagé par tous les algorithmes ; aucun code d'algorithme modifié | AC-001, AC-002                              |
| FR-015   | `prop_algo_tpi.py` et l'arrondi de `on_percent` non touchés                                  | revue de code                               |
| BR-001   | §3.1 : sémantique « minimum acceptable »                                                     | AC-001, AC-002                              |
| BR-002   | §3.3 : rejet ON si insuffisant après arrondi                                                 | AC-004, bords de §6.2                       |
| BR-003   | §3.3 : activation continue si OFF insuffisant après arrondi                                  | AC-005, bords de §6.2                       |
| BR-004   | §3.1 : précision seconde, demi-entiers vers l'entier pair, hors `under_dt`                   | AC-007, AC-013, AC-014, AC-015              |
| BR-005   | §3.1 : décision unique par symbole partagé                                                   | §3.2, revue de code                         |
| BR-006   | §3.7 : report sans raccourcissement                                                          | AC-009                                      |
| BR-007   | §3.2 : indépendant de l'algorithme                                                           | AC-001, AC-002                              |
| BR-008   | §3.1 et §3.3 : minimum nul sans contrainte                                                   | AC-011                                      |
| BR-009   | §3.5 : deux égalités acceptées, ordre des règles conservé                                    | test aux deux minima, AC-015                |
| BR-010   | §3.4 : publication au minimum accepté, commutation sous préconditions                        | AC-008, AC-014                              |
| AC-001   | `tests/test_cycle_scheduler.py::test_switch_on_at_equality`                                  | échoue sans le correctif                    |
| AC-002   | `tests/test_cycle_scheduler.py::test_switch_off_at_equality`                                 | échoue sans le correctif                    |
| AC-003   | `tests/test_cycle_scheduler.py::test_switch_off_every_cycle_at_equality`                     | test dédié                                  |
| AC-004   | cas ON `1728` s / minimum `1800` s                                                           | test dédié planification et tick            |
| AC-005   | cas OFF `1728` s / minimum `1800` s                                                          | test dédié planification et tick            |
| AC-006   | `test_default_minima_cycle_behaviour`                                                        | test dédié                                  |
| AC-007   | `test_evaluate_need_on_float_residual_equality`                                              | test dédié                                  |
| AC-008   | tests de publication et grille atteignable de §6.2                                           | parcours planification → décision           |
| AC-009   | `tests/test_issue_2194.py` et garde reportée à l'égalité                                     | non-régression et test dédié                |
| AC-010   | AC-001 et AC-002 avec `repair_incorrect_state` par défaut                                    | tests dédiés                                |
| AC-011   | ordonnanceur avec minima `0` / `0`, pourcentage intermédiaire                                | test dédié distinct de `10` / `0`           |
| AC-012   | `test_switch_pending_request_receipt_at_next_cycle` et suite existante                       | test existant                               |
| AC-013   | `test_is_duration_sufficient_bounds` et les deux tests de résidu flottant                    | tests dédiés                                |
| AC-014   | ON / OFF à `5`, `20`, `100` ms de retard ; ON aussi à offset non nul                         | commandes effectives, publication cohérente |
| AC-015   | ON / OFF suffisants mais `under_dt` insuffisant, même de quelques ms                         | `skip`, aucune commande forcée              |

## 6. Tests

### 6.1 Tests d'égalité à conserver

La revue rapporte l'inversion des deux tests d'égalité. Conserver les attentes cibles suivantes ; ces tests ne suffisent pas à prouver la précision seconde.

| Test                                         | Attendu cible                                                                                                 |
| -------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| `test_evaluate_need_on_equality_is_applied`  | `('turn_on', None, 0.0)` pour `under_dt=60`, `state_duration=20`, `min_deactivation=30`, `min_activation=20`  |
| `test_evaluate_need_off_equality_is_applied` | `('turn_off', None, 0.0)` pour `under_dt=60`, `state_duration=20`, `min_activation=30`, `min_deactivation=20` |

Les tests voisins restent inchangés et valident la non-régression du rejet : `test_evaluate_need_on_racollage_min_activation` (durée 10 pour minimum 20) et `test_evaluate_need_off_racollage_min_activation` (durée 30 pour minimum 20 côté activation, minimum de désactivation non atteint) conservent leurs attentes `skip`.

### 6.2 Tests à ajouter ou compléter

| Fichier                                                           | Nom du test                                        | Assertion clé                                                                                                                                                                                                               |
| ----------------------------------------------------------------- | -------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `tests/test_cycle_tick_logic.py`                                  | `test_is_duration_sufficient_bounds`               | minima `0` inchangés ; pour `m=10,11,1800,1801` : exact, `m-0.1`, `m-0.499999` acceptés ; `m-1`, `m-0.500001` refusés ; `m-0.5` accepté seulement si `m` pair ; `m+0.5` accepté                                             |
| `tests/test_cycle_tick_logic.py`                                  | `test_evaluate_need_on_float_residual_equality`    | `state_duration=3724.9999999999995`, `min_activation=3725`, `under_dt=3600` → `('turn_on', None, 0.0)` (cas cycle 90 min, `on_percent = 0,69`)                                                                              |
| `tests/test_cycle_tick_logic.py`                                  | `test_evaluate_need_off_float_residual_equality`   | `state_duration=3959.999999999999`, `min_deactivation=3960`, `under_dt=3600` → `('turn_off', None, 0.0)` (cas cycle 150 min, `on_percent = 0,56`)                                                                           |
| `tests/test_cycle_scheduler.py`                                   | `test_switch_on_at_equality` (AC-001)              | cycle `7200`, minima `1800`, `on_percent=0.25`, garde satisfaite : ON initial effectif ; `on_time_sec=1800`, `realized_on_percent=25`, fin de fenêtre à `1800` s                                                            |
| `tests/test_cycle_scheduler.py`                                   | `test_switch_off_at_equality` (AC-002)             | même cycle, `on_percent = 0.75` : `turn_on` au tick initial, `turn_off` appelé au tick à `5400` s                                                                                                                           |
| `tests/test_cycle_scheduler.py`                                   | `test_switch_off_every_cycle_at_equality` (AC-003) | douze cycles consécutifs à `0.75` : une extinction par cycle, jamais zéro                                                                                                                                                   |
| `tests/test_cycle_scheduler.py`                                   | `test_published_on_time_not_below_min` (AC-008)    | `calculate_cycle_times(0.69, 145, 6003, 0)` retourne `on_time_sec == 6003` (et non `6002`), `forced_by_timing` inchangé                                                                                                     |
| `tests/test_cycle_scheduler.py`                                   | `test_published_off_time_not_below_min` (AC-008)   | `calculate_cycle_times(0.56, 150, 0, 3960)` retourne `off_time_sec == 3960`                                                                                                                                                 |
| `tests/test_cycle_scheduler.py`                                   | minima par défaut et nuls (AC-006, AC-011)         | tester séparément `10/0` avec `on_percent` nul, intermédiaire et plein, puis `0/0` avec proportion intermédiaire ; aucune restriction ni extension ajoutée par zéro                                                         |
| `tests/test_cycle_scheduler.py`                                   | retards ON / OFF (AC-014)                          | cycle `7200`, minima `1800` ; retards `0.005`, `0.020`, `0.100` s ; OFF à `5400+retard`, ON aussi sur fenêtre `[900,2700)` à `900+retard` ; gardes satisfaites, commandes réellement appelées et durées publiées cohérentes |
| `tests/test_cycle_tick_logic.py`, `tests/test_cycle_scheduler.py` | garde réellement écoulée (AC-015)                  | phase suffisante exacte ou `minimum-0.1`, mais `under_dt=minimum_autre_phase-0.005`, `-0.020`, `-0.100` : ON et OFF restent `skip`, aucune commande ; à la garde exacte, commande permise si la phase reste suffisante      |
| `tests/test_cycle_scheduler.py`                                   | conservation de la marche à l'égalité (AC-009)     | garde OFF insuffisante, `state_duration=min_on`, fenêtre confinée : pas de ON anticipé, `on_t` et `off_t` décalés ensemble ; seul le dépassement du cycle est perdu ; échoue avec la garde en `>`                           |
| `tests/test_cycle_scheduler.py`                                   | durées insuffisantes (AC-004, AC-005)              | `1728` s / `1800` s : publication ON `0` ou OFF `0` par extension continue ; décisions pures refusées lorsque la phase demandée est insuffisante                                                                            |
| `tests/test_cycle_scheduler.py`                                   | deux minima exacts (BR-009)                        | cycle `3600`, minima `1800/1800`, proportion `0.5` : publie `1800/1800`, pas de forçage ; ON puis OFF avec `under_dt` satisfait                                                                                             |
| `tests/test_cycle_scheduler.py`                                   | alignement légèrement sous le minimum (FR-004)     | cycle `7200`, durée ON ou OFF demandée `1799.9`, minimum `1800` : publier le minimum accepté, sans forçage ; ne pas imposer une somme exacte des entiers                                                                    |
| `tests/test_cycle_scheduler.py`                                   | grille atteignable (AC-008)                        | cycles `5` à `180` min, pourcentages à deux décimales, minima aux bornes nominales : publication → fenêtres → décision pure avec gardes satisfaites ; aucune phase publiée non nulle sans commande attendue, ni l'inverse   |

Les scénarios de non-régression au niveau `CycleScheduler` suivent la chaîne de ticks comme `tests/test_issue_2194.py` : fixture `freezer`, `patch` de `async_call_later`, `make_relay` dont les commandes mettent à jour `last_change`, puis `freezer.tick(...)` et `await scheduler._tick()`.

**Critères discriminants.** AC-014 doit échouer avec le prédicat local à `1e-2` pour les retards de `20` et `100` ms, puis réussir avec `round`. AC-015 doit rester sans commande dans les deux cas. Le test de conservation doit échouer si seule la garde de `_tick()` est remise en `>`. Compléter AC-007 par un parcours planification → tick avec résidu flottant ; deux tests purs ne prouvent pas ce parcours. Les tests de commandes doivent affirmer l'absence de recours à la réparation (`AC-010`). Aucun de ces tests applicatifs n'est exécuté ou modifié par ce document.

### 6.3 Suites à conserver vertes

Conserver les régressions de `tests/test_issue_2194.py`, `tests/test_cycle_scheduler.py`, `tests/test_cycle_tick_logic.py`, `tests/test_tpi.py` et `tests/test_bugs.py`. Les attentes figeant `1e-2` ou refusant `9,999` pour `10` sont à remplacer par les bords de §3.1, pas à considérer comme des invariants métier. Les comportements hors des durées devenues suffisantes à la seconde, les pénalités et les demandes mémorisées restent à vérifier sans modification de leur logique (`FR-010`, `FR-012`, `FR-015`).

## 7. Documentation technique à mettre à jour

Formulation cible dans les deux langues lors du développement ; aucun de ces autres documents n'est modifié ici.

| Fichier                                         | Section / ligne    | Contenu cible                                                                                                                     |
| ----------------------------------------------- | ------------------ | --------------------------------------------------------------------------------------------------------------------------------- |
| `documentation/tech-docs/cycle_scheduler.md`    | §4, tableau l. 143 | décrire le prédicat à la seconde et l'alignement publié lorsqu'une durée légèrement sous le minimum est acceptée ; même règle OFF |
| `documentation/tech-docs/cycle_scheduler.md`    | §8.1, l. 294       | `round(state_duration) >= minimal_activation_delay`, demi-entiers vers l'entier pair ; garde `under_dt` inchangée                 |
| `documentation/tech-docs/cycle_scheduler.md`    | §8.2, l. 311       | la garde de conservation de la marche utilise le même prédicat ; elle s'applique aussi à l'égalité                                |
| `documentation/tech-docs/cycle_scheduler.md`    | §9.1, l. 327       | même formulation pour `minimal_deactivation_delay`, en symétrie explicite                                                         |
| `documentation/tech-docs/cycle_scheduler-fr.md` | §4, l. 143         | équivalent français de la ligne §4 ci-dessus                                                                                      |
| `documentation/tech-docs/cycle_scheduler-fr.md` | §8.1, l. 294       | équivalent français                                                                                                               |
| `documentation/tech-docs/cycle_scheduler-fr.md` | §8.2, l. 311       | équivalent français                                                                                                               |
| `documentation/tech-docs/cycle_scheduler-fr.md` | §9.1, l. 327       | équivalent français                                                                                                               |

La section §7.3 (l. 274, « Application de l'état — Need ON / Need OFF ») ne cite aucune comparaison et n'a pas besoin d'être modifiée ; elle peut recevoir une phrase de renvoi vers `is_duration_sufficient` si la revue le souhaite, sans obligation.

Les documents de référence rapportent que `documentation/fr/algorithms.md` et `documentation/en/algorithms.md` décrivent des minima. La formulation de la précision seconde reste à vérifier dans la documentation utilisateur au développement ; aucune traduction ni documentation utilisateur n'est modifiée ici.

## 8. Conformité aux règles du dépôt

| Règle                                            | Constat                                                                                                                                                            |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Plugin first, lean core (§2)                     | correction interne du seuil partagé par les algorithmes ; aucun plugin, contrat `vtherm_api` ou mécanisme supplémentaire n'est requis                              |
| Fichiers volumineux non modifiés                 | seule la comparaison du prédicat existant et sa documentation demandent un changement de code ; aucun autre composant ne doit être refactoré                       |
| Aucune option, traduction ou migration           | aucune clé `CONF_*`, aucune valeur `DEFAULT_*`, aucun fichier `translations/*.json`, aucune version de configuration n'est concerné ; `const.py` n'est pas modifié |
| Aucun fichier de test supprimé sans remplacement | conserver les tests d'égalité ; compléter les scénarios de §6, sans développement dans ce document                                                                 |
| Documentation bilingue                           | les deux versions de `cycle_scheduler` devront décrire la même précision ; seul le présent document est modifié ici                                                |

## 9. Risques résiduels

| Risque                                                                  | Gravité   | Probabilité                            | Traitement                                                                                   |
| ----------------------------------------------------------------------- | --------- | -------------------------------------- | -------------------------------------------------------------------------------------------- |
| Retards sub-seconde encore refusés si le code reste à `1e-2`            | Moyenne   | Certaine à `20` / `100` ms dans AC-014 | comparer ON / OFF, dont ON à offset non nul ; ne pas se limiter au tick initial              |
| Arrondi des gardes `under_dt` par confusion avec les durées de phase    | Moyenne   | À prévenir                             | AC-015 : manque de quelques ms toujours bloquant ; garder les comparaisons exactes           |
| Demi-seconde interprétée comme toujours acceptée                        | Faible    | Déterministe selon parité              | tests `m-0.5` pour minima pairs et impairs ; aucune tolérance supplémentaire                 |
| Oubli de l'alignement : publication une seconde sous le minimum accepté | Moyenne   | Si l'alignement est retiré             | conserver §3.4 ; tests résidus et `1799.9/1800` ON / OFF                                     |
| Conservation de la marche non verrouillée à l'égalité                   | Moyenne   | Lacune relevée par la revue            | test de `_tick` échouant avec la garde en `>`, en complément de #2194                        |
| Confusion entre cohérence publiée et somme exacte ON + OFF              | Faible    | Troncature déjà présente               | ne pas imposer une somme exacte ni refactorer les conversions ; §3.4                         |
| Effet sur le mode vanne : secondes diagnostiques partagées              | Faible    | Non réévaluée ici                      | mode hors périmètre fonctionnel selon la spécification ; aucune commande de vanne à modifier |
| Minima incompatibles avec le cycle, gros retard ou suspension HA        | Inchangée | Non évaluée ici                        | conserver l'ordre des règles et les reprises existantes ; aucune garantie supplémentaire     |

## 10. Hypothèses, points non vérifiés et points ouverts

### Hypothèses

- Une durée égale au minimum est sûre pour l'équipement, conforme à la documentation utilisateur et déjà acceptée par la planification.
- Quelques millisecondes n'ont pas de signification métier pour les radiateurs ; les phases sont appréciées à la seconde, mais les gardes `under_dt` restent strictes.
- Aucun cas d'usage documenté ne dépend du refus à l'égalité.

### Points non vérifiés

- Le comportement de l'installation à l'origine de l'issue avec d'autres minima que `1800` s n'a pas été observé ; seuls les scénarios reproduits par la revue sont mesurés.
- Sources locales relues : spécification révisée, conception, constat post-développement, module `cycle_tick_logic.py`, `calculate_cycle_times` et `_tick`. Les mesures et tests du rapport restent des résultats rapportés, pas une validation applicative de `round`.
- Aucun test applicatif, relais physique, Home Assistant chargé, redémarrage ou mode vanne n'est validé ici. Les tests et les autres composants ne sont pas réinspectés ; leurs propriétés citées proviennent des documents de référence.
- La grille d'AC-008 et les parcours complets d'AC-014/015 restent à exécuter au développement ; les sondes de fonctions pures ne remplacent pas ces tests.

### Points ouverts

1. Valider le choix précis de `round` Python, notamment le demi-entier vers l'entier pair (§3.1), comme réalisation de BR-004 ; aucun défaut bloquant n'est identifié dans le périmètre demandé.
2. Autoriser séparément le développement minimal et les vérifications de §6 ; le code local conserve `1e-2` tant que cette étape n'est pas réalisée.
3. Traductions techniques, formulation utilisateur et note de dépannage : suivi documentaire du développement, hors de cette modification unique.

**Convergence de conception :** même périmètre que la spécification, FR-001 à FR-015, BR-001 à BR-010 et AC-001 à AC-015 couverts par la matrice et les tests cibles ; aucune contradiction bloquante relevée. La proposition est réalisable avec le prédicat et l'alignement existants, en quelques lignes, sans nouveau mécanisme. La divergence avec le code local à `1e-2` reste explicite : ni l'implémentation ni sa validation applicative ne sont acquises.
