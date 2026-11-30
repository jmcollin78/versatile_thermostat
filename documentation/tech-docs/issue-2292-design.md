# Conception technique — issue #2292 : durée égale au minimum d'activation ou de désactivation dans un cycle

| Élément                       | Valeur                                                                                                                      |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Issue                         | [#2292](https://github.com/jmcollin78/versatile_thermostat/issues/2292)                                                     |
| Spécification de référence    | [`issue-2292-min-duration-equality.md`](../specs/issue-2292-min-duration-equality.md)                                       |
| Rapport de revue de référence | [`issue-2292-review.md`](./issue-2292-review.md)                                                                            |
| Statut                        | Conception proposée, soumise à validation ; aucune implémentation, aucun test exécuté                                       |
| Version                       | 1.0                                                                                                                         |
| Date                          | 2026-11-30                                                                                                                  |
| Propriétaire                  | Projet Versatile Thermostat                                                                                                 |
| Périmètre                     | `cycle_tick_logic.py` (logique pure), `calculate_cycle_times()` et `_tick()` de `cycle_scheduler.py`                        |
| Modification réalisée         | Documentation uniquement ; aucun code, test, configuration, dépendance ni état Home Assistant n'est modifié par ce document |

## 1. Problème et cause racine

Une même borne — la durée minimale d'une phase du cycle — est comparée de deux façons incompatibles, et aucune des deux n'est stable en arithmétique flottante.

| Étape                              | Comparaison                                                                   | Égalité      | Référence                                          |
| ---------------------------------- | ----------------------------------------------------------------------------- | ------------ | -------------------------------------------------- |
| Planification                      | `on_time_sec > 0 and on_time_sec < min_on`                                    | **acceptée** | `cycle_scheduler.py::calculate_cycle_times`, l. 80 |
| Exécution, allumage                | `under_dt >= min_deactivation and state_duration > min_activation`            | **refusée**  | `cycle_tick_logic.py::evaluate_need_on`, l. 75     |
| Garde de conservation de la marche | `under_dt < min_deactivation_delay and state_duration > min_activation_delay` | **refusée**  | `cycle_scheduler.py::_tick`, l. 752                |
| Planification, borne OFF           | `on_time_sec < cycle_sec and off_time_sec < min_off`                          | **acceptée** | `cycle_scheduler.py::calculate_cycle_times`, l. 86 |
| Exécution, extinction              | `under_dt >= min_activation and state_duration > min_deactivation`            | **refusée**  | `cycle_tick_logic.py::evaluate_need_off`, l. 122   |

La planification retient donc une durée que l'exécution refuse. La branche de refus n'est pas neutre : `evaluate_need_on` calcule `new_on_t = max(0.0, on_t - state_duration)`, `state.off_t` reste inchangé, la fenêtre se referme sur elle-même et le tick suivant produit la même décision. Le relais n'est jamais sollicité pendant le cycle (`skip` perpétuel). Le côté extinction est symétrique : `evaluate_need_off` calcule `new_off_t = max(0.0, off_t - state_duration)` et repousse l'extinction à chaque tick, si bien que le relais reste alimenté.

La seconde cause est numérique. La durée exécutée est reconstruite par `_init_cycle()` (`cycle_scheduler.py`, l. 660) à partir du pourcentage **réalisé** `on_time_sec / cycle_duration_sec` (l. 332), lui-même issu de la troncature entière de `calculate_cycle_times` (l. 91). Ce double aller-retour n'est pas exact : mesuré sur la grille atteignable (pourcentages à deux décimales, cycles de 5 à 180 min), **479 cas sur 17 424** produisent une durée exécutée inférieure au minimum publié, avec un écart maximal de **−9,094 947 017 729 282e-13 s** (cycle 141 min, 52 %). Le cas cité par la revue (cycle 90 min, `on_percent = 0,69`) donne `state_duration = 3724.9999999999995` pour un minimum de 3725, soit `−4,547 473 508 864 641e-13 s`. Côté OFF, les mêmes mesures donnent **386 cas sur 17 424** (écart maximal identique), et **15 cas** avec des minima multiples de 60 s réalistes (cycle 150 min, 56 % : `off_time_sec = 3959.999999999999` pour un minimum de 3960).

Une comparaison `>` remplacée par `>=` ne supprime donc pas le défaut : elle le déplace sur les 479 + 386 points mesurés. La conception doit traiter les deux causes ensemble : **une seule sémantique de seuil** et **une tolérance explicite**.

## 2. Décision d'architecture

**Retenu : un prédicat unique exporté par le module pur `cycle_tick_logic.py`, avec une tolérance absolue nommée, utilisé par les quatre points de décision et par `calculate_cycle_times()`, complété par l'alignement de la valeur entière publiée sur le minimum lorsqu'elle est acceptée à la tolérance près.**

Justification :

1. `cycle_tick_logic.py` est un module sans aucune dépendance (aucune ligne `import` dans le fichier, vérifié sur les 148 lignes). Il est testable sans Home Assistant, ce que la spécification exige comme support des cas limites (`AC-007`, `AC-013`).
2. Le sens de l'import est déjà correct et ne crée aucun cycle : `cycle_scheduler.py` importe `cycle_tick_logic` (l. 27-35) et `cycle_tick_logic` n'importe rien. `calculate_cycle_times()`, défini dans `cycle_scheduler.py` (l. 50), peut donc appeler le prédicat sans inversion de dépendance. **Vérifié.**
3. Un prédicat unique satisfait `FR-006` et `BR-005` par construction : il n'existe plus qu'un seul endroit où la notion de « durée suffisante » est définie, donc aucune divergence planification / exécution n'est possible.
4. La constante vit dans le module pur et non dans `const.py` : `const.py` est le registre des clés d'options, des valeurs par défaut de configuration et des énumérations (`CONF_*`, `DEFAULT_*`, `DOMAIN`, l. 49-160). La tolérance de comparaison est une propriété numérique du calcul, pas une option utilisateur ; elle n'a rien à y faire. **Vérifié** par lecture des préfixes du fichier.

**Non retenu :**

- **Comparaison en secondes entières arrondies** (`round(duration) >= minimum`) : elle couvre le résidu flottant (arrondi de 3724.9999999999995 vaut 3725) mais élargit matériellement le seuil à ±0,5 s. Une durée de 9,6 s serait acceptée pour un minimum de 10 s (`FR-007`, `BR-002`), et une durée de 1799,6 s pour un minimum de 1800 s. L'erreur relative atteint 4 % sur les petits minima et le prédicat ne dit plus ce qu'il prétend dire. Elle contredit aussi la sémantique « strictement inférieur est rejeté » (`BR-002`, `BR-003`).
- **Comparaison `>=` seule** : laisse subsister les 865 points mesurés.
- **Refuser l'égalité côté planification** (`on_time_sec <= min_on → 0`) : met à zéro une puissance non nulle, contredit la documentation utilisateur et laisse la borne OFF intacte.

**Règle « plugin first, lean core »** : elle n'impose pas de plugin ici. Le seuil minimal de commutation est un invariant du mécanisme de cycle, partagé par tous les algorithmes (`BR-007`, `FR-014`) : il n'est ni optionnel, ni métier, ni substituable. Le paquet `vtherm_api` n'expose d'ailleurs que la déclaration `minimal_activation_delay: int` de l'interface thermostat (`vtherm_api/src/vtherm_api/interfaces.py`, l. 109) et aucun contrat de décision de tick. Aucun plugin du dépôt ne référence ces seuils pour décider d'une commutation. **Vérifié** par recherche sur `custom_components/vtherm_api/` et `custom_components/vtherm_*/`.

## 3. Conception détaillée

### 3.1 Le prédicat partagé

Dans `cycle_tick_logic.py`, en tête de module, avant `UnderlyingCycleState` :

```python
# Tolerance, in seconds, of the minimum ON/OFF duration comparison. It absorbs the
# floating-point residual of the second -> fraction -> second round trip that rebuilds
# a planned duration for the tick. Measured residuals stay below 1e-12 s, so a
# microsecond keeps the comparison deterministic without widening the equipment guard.
MIN_DURATION_TOLERANCE_SEC: float = 1e-6


def is_duration_sufficient(duration_sec: float, minimum_sec: float) -> bool:
    """Tell whether a planned ON or OFF duration honours the configured minimum.

    A duration is sufficient when it reaches the minimum, up to
    MIN_DURATION_TOLERANCE_SEC. A duration shorter than the minimum by more than
    the tolerance is insufficient, so the equipment guard keeps its meaning. A
    minimum of zero puts no constraint on the duration.
    """
    if minimum_sec <= 0:
        return True
    return duration_sec >= minimum_sec - MIN_DURATION_TOLERANCE_SEC
```

| Propriété         | Valeur                                                                                              |
| ----------------- | --------------------------------------------------------------------------------------------------- |
| Nom               | `is_duration_sufficient`                                                                            |
| Signature         | `(duration_sec: float, minimum_sec: float) -> bool`                                                 |
| Module            | `cycle_tick_logic.py` (pur, sans dépendance Home Assistant)                                         |
| Constante         | `MIN_DURATION_TOLERANCE_SEC = 1e-6` dans le module pur                                              |
| Symétrie ON / OFF | le même prédicat sert les deux bornes ; il ne connaît pas la phase, seulement une durée et un seuil |
| Minimum à `0`     | retourne `True`, ce qui satisfait `FR-009` / `BR-008` sans branche spéciale à l'appel               |

**Couverture numérique de la tolérance.** L'écart maximal mesuré est de `9,094 947 017 729 282e-13 s`, soit environ `1,1 × 10⁶` fois moins que `1e-6`. Sur la plage de cycle admise par la configuration (`cycle_min` de 1 à 1000, `config_schema.py` l. 147), l'ULP d'un flottant double vaut `1,8e-15 s` à 10 s et `7,3e-12 s` à 60 000 s : `1e-6 s` couvre encore `1,4 × 10⁵` ULP au cycle maximal, donc tout résidu d'aller-retour futur, y compris un aller-retour supplémentaire.

**Absence de faux positif matériel.** `1e-6 s` vaut `10⁻⁷` d'un minimum de 10 s et `5,6 × 10⁻¹⁰` d'un minimum de 1800 s. Une durée réellement inférieure d'une milliseconde est refusée : `9,999 + 1e-6 >= 10.0` est faux, et `1799,9 + 1e-6 >= 1800.0` est faux (**vérifié par calcul**). Aucune commutation plus courte que le minimum n'est introduite, ce qui satisfait `FR-007`.

### 3.2 Points de code modifiés

Cinq points, tous dans deux petits modules dédiés.

| #   | Fichier::symbole                            | Ligne   | Forme cible                                                                                                                          | Exigences                    |
| --- | ------------------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------- |
| 1   | `cycle_tick_logic.py` (module)              | en-tête | constante `MIN_DURATION_TOLERANCE_SEC` et fonction `is_duration_sufficient`                                                          | `FR-005`, `BR-004`           |
| 2   | `cycle_tick_logic.py::evaluate_need_on`     | 75      | `if under_dt >= min_deactivation and is_duration_sufficient(state_duration, min_activation):`                                        | `FR-001`, `BR-001`, `BR-002` |
| 3   | `cycle_tick_logic.py::evaluate_need_off`    | 122     | `if under_dt >= min_activation and is_duration_sufficient(state_duration, min_deactivation):`                                        | `FR-002`, `BR-001`, `BR-003` |
| 4   | `cycle_scheduler.py::_tick`                 | 752     | `if under_dt < self.min_deactivation_delay and is_duration_sufficient(state_duration, self.min_activation_delay):`                   | `FR-008`, `BR-006`           |
| 5   | `cycle_scheduler.py::calculate_cycle_times` | 80, 86  | règles ON et OFF exprimées avec `is_duration_sufficient`, puis alignement de la valeur entière publiée sur le minimum accepté (§3.4) | `FR-003`, `FR-004`, `FR-006` |

Le symbole `is_duration_sufficient` s'ajoute à la liste d'import de `cycle_scheduler.py` (l. 27-35), qui importe déjà six symboles de `cycle_tick_logic`. Aucun autre import n'est nécessaire.

### 3.3 Forme cible des règles de `calculate_cycle_times()`

La fonction conserve sa signature, son type de retour `tuple[int, int, bool]` et l'ensemble de ses appelants (`start_cycle()` l. 315, `apply_valve_update()` l. 476). Forme cible, avec intents plutôt que patch :

```python
    # A requested zero stays zero and is not reported as forced by timing: the
    # guard below must keep the "on_time_sec > 0" test before the predicate.
    if on_time_sec > 0 and not is_duration_sufficient(on_time_sec, min_on):
        on_time_sec = 0
        forced_by_timing = True

    off_time_sec = cycle_sec - on_time_sec

    # Same predicate on the OFF bound, so planning and execution cannot diverge.
    if on_time_sec < cycle_sec and not is_duration_sufficient(off_time_sec, min_off):
        on_time_sec = cycle_sec
        off_time_sec = 0
        forced_by_timing = True
```

Le test `on_time_sec > 0` (l. 80) et le test `on_time_sec < cycle_sec` (l. 86) sont conservés : sans eux, un `on_percent` demandé à `0` serait compté comme « forcé par le temps » et déclencherait l'altération `MIN_ON_OFF` (`cycle_scheduler.py` l. 324) ainsi qu'un `forced_by_timing` erroné, alors que rien n'a été forcé. Ce maintien est une condition de `FR-009` et de `BR-008`.

### 3.4 Alignement de la valeur publiée sur le minimum accepté

Le prédicat décide sur le flottant, mais la fonction publie `int(on_time_sec)` / `int(off_time_sec)` (l. 91). Une durée valant `6003 − 9,1e-13` est acceptée par le prédicat puis tronquée à `6002`, soit **une seconde entière sous le minimum de 6003** : la durée publiée et exécutée ne respecterait plus le seuil, contredisant `FR-004` et `BR-010`. Ce cas est atteint : **139 points** mesurés sur la grille (exemple : cycle 145 min, 69 %, `on_time_sec = 6002.999999999999` pour un minimum de 6003) et **155 points côté OFF**.

Forme cible, appliquée après chaque règle, avant le retour :

```python
    # When the predicate accepts a duration that is nominally the minimum, publish
    # the minimum itself: integer truncation would otherwise drop one second below
    # the bound that was just accepted, and the executed duration would differ from
    # the published one.
    if 0 < on_time_sec < min_on and is_duration_sufficient(on_time_sec, min_on):
        on_time_sec = float(min_on)
    # ... same three lines for off_time_sec / min_off, after the OFF rule ...
```

Effet vérifié par calcul sur le cas 145 min / 69 % : publier `6003` au lieu de `6002` ramène la durée reconstruite à `6002.999999999999`, que le prédicat accepte ; publier `6002` donnait `6002.0`, sous le minimum. Pour la borne OFF (cycle 150 min, 56 %), publier `3960` donne une durée reconstruite de `3959.999999999999`, acceptée ; publier `3959` aurait ramené la fenêtre ON à une seconde de plus que prévu.

La chaîne complète devient donc : planification tronquée **au minimum ou au-dessus** → `realized_on_percent = on_time_sec / cycle_sec` (l. 332) → `_init_cycle()` (l. 660) → `state_duration` reconstruite à moins de `1e-6 s` du minimum → prédicat satisfait → commutation exécutée. `FR-004` et `BR-010` sont satisfaits sur toute la grille.

Ce paragraphe est une conséquence directe du prédicat, volontairement exprimée à deux endroits plutôt que factorisée dans un second symbole public : une fonction `align_duration_on_minimum()` créerait une deuxième définition de ce que « suffisant » veut dire. Le prédicat reste l'unique contrat.

### 3.5 Ordre des règles quand les deux bornes sont proches

Les deux règles de `calculate_cycle_times()` sont conservées **dans leur ordre actuel** : rejet ON d'abord, extension OFF ensuite.

| Situation                                                        | Règle ON (l. 80)                     | Règle OFF (l. 86)                | Résultat              | Motif                                                                                                                                                              |
| ---------------------------------------------------------------- | ------------------------------------ | -------------------------------- | --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `on_time` proche de `min_on`, `off_time` très supérieur          | accepte, valeur alignée sur `min_on` | sans effet                       | durée ON = `min_on`   | cas nominal de l'issue (`AC-001`)                                                                                                                                  |
| `on_time` très supérieur, `off_time` proche de `min_off`         | sans effet                           | accepte, fenêtre ON étendue      | durée OFF = `min_off` | cas nominal symétrique (`AC-002`)                                                                                                                                  |
| `on_time` à `min_on` **et** `off_time` à `min_off` simultanément | accepte                              | rejette car `off_time < min_off` | activation continue   | ne peut survenir que si `min_on + min_off ≈ cycle_sec` ; la priorité à la marche continue est la règle métier existante (`BR-003`) et reste sûre pour l'équipement |

L'ordre actuel reste donc correct et n'est pas modifié. La seule interaction nouvelle est l'alignement de §3.4 : il déplace `on_time_sec` de moins de `1e-6 s` avant l'évaluation OFF, ce qui ne peut franchir une borne que dans le cas déjà prioritaire de la troisième ligne, où l'extension OFF est la décision attendue. Aucun autre cas n'est concerné : hors du voisinage `1e-6 s` d'un minimum, les valeurs calculées et publiées sont identiques à la forme actuelle.

`prop_handler_tpi.py` (l. 109-118) avertit déjà lorsque `minimal_activation_delay + minimal_deactivation_delay > cycle_min`. La troisième ligne n'introduit donc aucune configuration nouvelle, seulement un comportement défini dans une configuration déjà signalée.

### 3.6 Symétrie exacte du cas OFF

`evaluate_need_on` et `evaluate_need_off` deviennent strictement symétriques : la même fonction, avec les deux minima échangés en arguments (`min_deactivation` ↔ `min_activation`).

| Aspect                                | Allumage (`evaluate_need_on`)                            | Extinction (`evaluate_need_off`)                           |
| ------------------------------------- | -------------------------------------------------------- | ---------------------------------------------------------- |
| Condition de durée de l'autre phase   | `under_dt >= min_deactivation`                           | `under_dt >= min_activation`                               |
| Condition de durée de la phase propre | `is_duration_sufficient(state_duration, min_activation)` | `is_duration_sufficient(state_duration, min_deactivation)` |
| Retour en cas de succès               | `('turn_on', None, 0.0)`                                 | `('turn_off', None, 0.0)`                                  |
| Branche de refus                      | `new_on_t = max(0.0, on_t - state_duration)`             | `new_off_t = max(0.0, off_t - state_duration)`             |
| Signe du penalty                      | positif (chauffe perdue)                                 | négatif (chauffe excédentaire)                             |

Les branches de refus, leurs calculs de `penalty` et les conditions `under_dt` ne changent pas : seuls les deux prédicats de durée changent. Une durée strictement inférieure au minimum de plus de `1e-6 s` continue d'emprunter exactement le même chemin qu'aujourd'hui.

### 3.7 Non-régression du report de #2194

Le mécanisme `keep_on_duration_when_postponed()` (`cycle_tick_logic.py`, l. 90) n'est pas modifié. Il est appelé dans la branche `skip` de `_tick()` sous la garde l. 752, dont la comparaison passe au prédicat. Effet sur les scénarios de `tests/test_issue_2194.py` :

- `CYCLE_SEC = 3600`, `MIN_ACTIVATION = 899`, `MIN_DEACTIVATION = 600`, `ON_PERCENT = 0,34` : `state_duration = 1224`, très supérieur à 899. La garde reste vraie avant comme après le changement ; la marche reportée conserve sa durée (`FR-008`, `BR-006`).
- Le test conserve donc son attente `on_t ≈ 561`, `off_t ≈ 561 + 1224`, `penalty ≈ 0`.

Le prédicat rend en revanche la garde vraie à l'égalité exacte (`state_duration == min_activation`), ce qui étend la conservation de durée à ce cas au lieu de laisser la fenêtre se refermer : c'est l'effet recherché, et il ne touche aucun scénario existant puisque #2194 n'exerce pas l'égalité (minima 899 s et 600 s, non multiples du pas de `on_percent`).

### 3.8 Flux de décision cible

```mermaid
flowchart TD
    A["on_percent (algorithme)"] --> B["calculate_cycle_times()"]
    B --> C{"is_duration_sufficient<br/>on_time_sec, min_on ?"}
    C -- non --> D["on_time_sec = 0<br/>forced_by_timing"]
    C -- oui --> E["aligner on_time_sec sur min_on<br/>si accepté à la tolérance près"]
    D --> F{"is_duration_sufficient<br/>off_time_sec, min_off ?"}
    E --> F
    F -- non --> G["activation continue<br/>off_time_sec = 0"]
    F -- oui --> H["publier (on_time_sec, off_time_sec)"]
    H --> I["_init_cycle() : reconstruit on_t, off_t"]
    I --> J["_tick() : state_duration"]
    J --> K{"is_duration_sufficient<br/>state_duration, minimum de la phase ?"}
    K -- oui --> L["turn_on / turn_off"]
    K -- non --> M["raccollage : on_t ou off_t décalé"]
    M --> J
```

Le même losange `is_duration_sufficient` apparaît aux deux étages : c'est la garantie structurelle de `FR-006`.

### 3.9 Interfaces et contrats

| Élément                                                           | Contrat                                                                                            |
| ----------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| `is_duration_sufficient`                                          | pure, sans effet de bord, sans I/O, sans accès à Home Assistant ; retourne `bool`                  |
| `MIN_DURATION_TOLERANCE_SEC`                                      | constante module `float`, non configurable, non exposée à l'utilisateur                            |
| `calculate_cycle_times`                                           | signature et type de retour inchangés ; sémantique des bornes inchangée hors du voisinage `1e-6 s` |
| `evaluate_need_on` / `evaluate_need_off`                          | signature et tuples de retour inchangés ; seules les valeurs aux bornes changent                   |
| `keep_on_duration_when_postponed`                                 | inchangé                                                                                           |
| `e_eff`, `penalty`, `realized_on_percent`                         | formules inchangées ; les durées qui les alimentent suivent le comportement cible                  |
| Options `minimal_activation_delay` / `minimal_deactivation_delay` | sens, unité (secondes), valeur par défaut (10 s / 0 s) et clés `CONF_*` inchangés                  |

Aucun nouveau service, aucune entité, aucun attribut, aucune clé de traduction, aucune migration.

## 4. Coût en boucle d'événements

| Aspect                        | Constat                                                                                                                                                                                                  |
| ----------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Appels ajoutés                | au plus 1 par sous-jacent et par tick dans `evaluate_need_on` **ou** `evaluate_need_off` (une seule branche s'exécute), plus 1 dans la garde l. 752 et seulement dans la branche `skip`                  |
| Coût mesuré d'un appel        | environ **27 ns** (mesure `timeit` locale, 10⁶ appels)                                                                                                                                                   |
| Coût par tick                 | de l'ordre de quelques dizaines de nanosecondes par sous-jacent, contre des microsecondes à millisecondes déjà consommées par `compute_target_state`, la lecture `dt_util.utcnow()` et la journalisation |
| I/O                           | aucune : comparaison de deux `float` en mémoire                                                                                                                                                          |
| Accès à l'état Home Assistant | aucun : le prédicat ne prend que deux nombres                                                                                                                                                            |
| Écriture d'état               | aucune : le prédicat ne touche ni entité ni service                                                                                                                                                      |
| Planification des ticks       | `async_call_later` et le calcul de `next_global_tick` ne changent pas dans leur forme                                                                                                                    |

Le coût ajouté est négligeable devant le travail déjà effectué par tick et n'ajoute aucune attente, aucune allocation d'entité et aucun événement.

## 5. Matrice de traçabilité

| Exigence | Réalisation                                                                                  | Preuve                                         |
| -------- | -------------------------------------------------------------------------------------------- | ---------------------------------------------- |
| FR-001   | §3.2 point 2 : `is_duration_sufficient` dans `evaluate_need_on`                              | AC-001, `test_switch_on_at_equality`           |
| FR-002   | §3.2 point 3 : `is_duration_sufficient` dans `evaluate_need_off`                             | AC-002, `test_switch_off_at_equality`          |
| FR-003   | §3.3 : rejet conservé hors tolérance, dans `calculate_cycle_times`                           | AC-004, AC-005                                 |
| FR-004   | §3.4 : alignement de la valeur entière publiée sur le minimum accepté                        | AC-008, `test_published_on_time_not_below_min` |
| FR-005   | §3.1 : tolérance `1e-6 s`, couverture mesurée `1,1 × 10⁶` fois l'écart maximal               | AC-007, AC-013                                 |
| FR-006   | §3.1 et §3.8 : un seul symbole, quatre points d'appel                                        | revue de code, matrice §3.2                    |
| FR-007   | §3.1 : `1e-6 s` n'accepte pas 9,999 s pour 10 s                                              | `test_is_duration_sufficient_bounds`           |
| FR-008   | §3.7 : `keep_on_duration_when_postponed` inchangé, garde l. 752 alignée                      | AC-009, `test_issue_2194.py`                   |
| FR-009   | §3.3 : gardes `on_time_sec > 0` et `on_time_sec < cycle_sec` conservées, minimum nul accepté | AC-006, AC-011                                 |
| FR-010   | §3.9 : `compute_e_eff` et `penalty` inchangés                                                | `test_compute_e_eff`, suite existante          |
| FR-011   | §3.9 : aucune option, clé `CONF_*` ou unité modifiée                                         | revue de code                                  |
| FR-012   | hors périmètre : chemin `_active_on_time_sec > 0` (l. 362) non touché                        | AC-012, suite existante                        |
| FR-013   | aucun appel à `repair_incorrect_state` ; `const.py` non modifié                              | AC-010                                         |
| FR-014   | §3.2 : `cycle_tick_logic` partagé par tous les algorithmes ; aucun code d'algorithme modifié | AC-001, AC-002                                 |
| FR-015   | `prop_algo_tpi.py` et l'arrondi de `on_percent` non touchés                                  | revue de code                                  |
| BR-001   | §3.1 : sémantique « minimum acceptable »                                                     | AC-001, AC-002                                 |
| BR-002   | §3.3 : rejet sous `min_on` hors tolérance                                                    | AC-004                                         |
| BR-003   | §3.3 : extension à activation continue sous `min_off`                                        | AC-005                                         |
| BR-004   | §3.1 : tolérance dédiée au résidu d'arrondi                                                  | AC-007, AC-013                                 |
| BR-005   | §3.1 : décision unique par symbole partagé                                                   | §3.2, revue de code                            |
| BR-006   | §3.7 : report sans raccourcissement                                                          | AC-009                                         |
| BR-007   | §3.2 : indépendant de l'algorithme                                                           | AC-001, AC-002                                 |
| BR-008   | §3.1 et §3.3 : minimum nul sans contrainte                                                   | AC-011                                         |
| BR-009   | §3.5 : cumul des deux minima, ordre des règles conservé                                      | AC-002, AC-005                                 |
| BR-010   | §3.4 : durée publiée non nulle toujours exécutable                                           | AC-008                                         |
| AC-001   | `tests/test_cycle_scheduler.py::test_switch_on_at_equality`                                  | échoue sans le correctif                       |
| AC-002   | `tests/test_cycle_scheduler.py::test_switch_off_at_equality`                                 | échoue sans le correctif                       |
| AC-003   | `tests/test_cycle_scheduler.py::test_switch_off_every_cycle_at_equality`                     | test dédié                                     |
| AC-004   | `tests/test_tpi.py` (minima existants) + `test_on_time_strictly_below_min_is_rejected`       | test dédié                                     |
| AC-005   | `test_minimal_deactivation_delay` existant + cas OFF à 1728 s                                | test existant                                  |
| AC-006   | `test_default_minima_cycle_behaviour`                                                        | test dédié                                     |
| AC-007   | `test_evaluate_need_on_float_residual_equality`                                              | test dédié                                     |
| AC-008   | `test_published_on_time_not_below_min` et `test_published_off_time_not_below_min`            | test dédié                                     |
| AC-009   | `tests/test_issue_2194.py` conservé                                                          | suite existante                                |
| AC-010   | AC-001 et AC-002 avec `repair_incorrect_state` par défaut                                    | tests dédiés                                   |
| AC-011   | `test_default_minima_cycle_behaviour` (minima `10` / `0`)                                    | test dédié                                     |
| AC-012   | `test_switch_pending_request_receipt_at_next_cycle` et suite existante                       | test existant                                  |
| AC-013   | `test_is_duration_sufficient_bounds` et les deux tests de résidu flottant                    | tests dédiés                                   |

## 6. Tests

### 6.1 Tests à inverser — ils affirment le comportement erroné

`tests/test_cycle_tick_logic.py` contient deux tests qui figent la sémantique à remplacer, et non une protection. Ils sont **inversés**, pas conservés.

| Ligne actuelle | Nom actuel                                        | Nom cible                                    | Attendu cible                                                                                                 |
| -------------- | ------------------------------------------------- | -------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| 109            | `test_evaluate_need_on_racollage_exact_equality`  | `test_evaluate_need_on_equality_is_applied`  | `('turn_on', None, 0.0)` pour `under_dt=60`, `state_duration=20`, `min_deactivation=30`, `min_activation=20`  |
| 160            | `test_evaluate_need_off_racollage_exact_equality` | `test_evaluate_need_off_equality_is_applied` | `('turn_off', None, 0.0)` pour `under_dt=60`, `state_duration=20`, `min_activation=30`, `min_deactivation=20` |

Les tests voisins restent inchangés et valident la non-régression du rejet : `test_evaluate_need_on_racollage_min_activation` (durée 10 pour minimum 20) et `test_evaluate_need_off_racollage_min_activation` (durée 30 pour minimum 20 côté activation, minimum de désactivation non atteint) conservent leurs attentes `skip`.

### 6.2 Tests à ajouter

| Fichier                          | Nom du test                                            | Assertion clé                                                                                                                                                                                                     |
| -------------------------------- | ------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `tests/test_cycle_tick_logic.py` | `test_is_duration_sufficient_bounds`                   | minimum `0` → `True` ; exact → `True` ; `minimum - 5e-7` → `True` ; `9.999` pour `10` → `False` ; `1799.9` pour `1800` → `False`                                                                                  |
| `tests/test_cycle_tick_logic.py` | `test_evaluate_need_on_float_residual_equality`        | `state_duration=3724.9999999999995`, `min_activation=3725`, `under_dt=3600` → `('turn_on', None, 0.0)` (cas cycle 90 min, `on_percent = 0,69`)                                                                    |
| `tests/test_cycle_tick_logic.py` | `test_evaluate_need_off_float_residual_equality`       | `state_duration=3959.999999999999`, `min_deactivation=3960`, `under_dt=3600` → `('turn_off', None, 0.0)` (cas cycle 150 min, `on_percent = 0,56`)                                                                 |
| `tests/test_cycle_scheduler.py`  | `test_switch_on_at_equality` (AC-001)                  | cycle `7200`, minima `1800`, `on_percent = 0.25` : après `start_cycle` puis ticks à `1800` s, `turn_on` appelé une fois ; `_states[0].off_t == 1800`                                                              |
| `tests/test_cycle_scheduler.py`  | `test_switch_off_at_equality` (AC-002)                 | même cycle, `on_percent = 0.75` : `turn_on` au tick initial, `turn_off` appelé au tick à `5400` s                                                                                                                 |
| `tests/test_cycle_scheduler.py`  | `test_switch_off_every_cycle_at_equality` (AC-003)     | douze cycles consécutifs à `0.75` : une extinction par cycle, jamais zéro                                                                                                                                         |
| `tests/test_cycle_scheduler.py`  | `test_published_on_time_not_below_min` (AC-008)        | `calculate_cycle_times(0.69, 145, 6003, 0)` retourne `on_time_sec == 6003` (et non `6002`), `forced_by_timing` inchangé                                                                                           |
| `tests/test_cycle_scheduler.py`  | `test_published_off_time_not_below_min` (AC-008)       | `calculate_cycle_times(0.56, 150, 0, 3960)` retourne `off_time_sec == 3960`                                                                                                                                       |
| `tests/test_cycle_scheduler.py`  | `test_default_minima_cycle_behaviour` (AC-006, AC-011) | `CycleScheduler(cycle=300, min_activation=10, min_deactivation=0)` : `on_percent` nul, intermédiaire et plein → allumages et extinctions conformes à la proportion, aucune restriction ajoutée par le minimum nul |

Les scénarios de non-régression au niveau `CycleScheduler` suivent la chaîne de ticks comme `tests/test_issue_2194.py` : fixture `freezer`, `patch` de `async_call_later`, `make_relay` dont les commandes mettent à jour `last_change`, puis `freezer.tick(...)` et `await scheduler._tick()`.

**Preuve de la cause racine.** Sans le correctif, `test_switch_on_at_equality` échoue sur `relay.turn_on.assert_called_once()` (mesure de la revue : `turn_on` jamais appelé, `on_t`/`off_t` à `0`/`1800` inchangés) et `test_switch_off_at_equality` échoue sur `turn_off.assert_called_once()` (mesure : sur douze cycles, `turn_on = 1`, `turn_off = 0`). Les deux tests inversés de §6.1 échouent également, ce qui prouve la sémantique du seuil côté logique pure.

### 6.3 Suites à conserver vertes

`tests/test_issue_2194.py`, `tests/test_cycle_scheduler.py`, `tests/test_cycle_tick_logic.py` (hors les deux inversions), `tests/test_tpi.py`, `tests/test_bugs.py`. `tests/test_tpi.py` vérifie des valeurs de `calculate_cycle_times` hors voisinage d'un minimum (`0,09` de 300 s avec minimum 10 s refusé ; `0,89` de 300 s avec minimum de désactivation 30 s étendu) : aucune de ces valeurs n'est à moins de `1e-6 s` d'une borne, donc aucune attente ne change.

## 7. Documentation technique à mettre à jour

Formulation d'état cible dans les deux langues, sans marqueur de changement.

| Fichier                                         | Section / ligne    | Contenu cible                                                                                                                                                                                                                                                    |
| ----------------------------------------------- | ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `documentation/tech-docs/cycle_scheduler.md`    | §4, tableau l. 143 | remplacer la condition `0 < on_time < min_activation_delay` par la formulation fondée sur `is_duration_sufficient` ; indiquer que la valeur publiée est le minimum lui-même lorsqu'il est atteint à la tolérance près, et que la borne OFF suit le même prédicat |
| `documentation/tech-docs/cycle_scheduler.md`    | §8.1, l. 294       | `state_duration` est suffisante lorsqu'elle atteint `minimal_activation_delay` à `MIN_DURATION_TOLERANCE_SEC` près ; une durée égale au minimum est exécutée                                                                                                     |
| `documentation/tech-docs/cycle_scheduler.md`    | §8.2, l. 311       | la garde de conservation de la marche utilise le même prédicat ; elle s'applique aussi à l'égalité                                                                                                                                                               |
| `documentation/tech-docs/cycle_scheduler.md`    | §9.1, l. 327       | même formulation pour `minimal_deactivation_delay`, en symétrie explicite                                                                                                                                                                                        |
| `documentation/tech-docs/cycle_scheduler-fr.md` | §4, l. 143         | équivalent français de la ligne §4 ci-dessus                                                                                                                                                                                                                     |
| `documentation/tech-docs/cycle_scheduler-fr.md` | §8.1, l. 294       | équivalent français                                                                                                                                                                                                                                              |
| `documentation/tech-docs/cycle_scheduler-fr.md` | §8.2, l. 311       | équivalent français                                                                                                                                                                                                                                              |
| `documentation/tech-docs/cycle_scheduler-fr.md` | §9.1, l. 327       | équivalent français                                                                                                                                                                                                                                              |

La section §7.3 (l. 274, « Application de l'état — Need ON / Need OFF ») ne cite aucune comparaison et n'a pas besoin d'être modifiée ; elle peut recevoir une phrase de renvoi vers `is_duration_sufficient` si la revue le souhaite, sans obligation.

`documentation/fr/algorithms.md` et `documentation/en/algorithms.md` décrivent déjà la valeur comme un **minimum** (« lorsque le calcul donne un délai inférieur à cette valeur, le chauffage reste éteint ») : elles sont conformes au comportement cible et ne sont pas modifiées.

## 8. Conformité aux règles du dépôt

| Règle                                            | Constat                                                                                                                                                                                                                                 |
| ------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Plugin first, lean core (§2)                     | aucun plugin n'est requis : le seuil est un invariant du mécanisme de cycle, partagé par tous les algorithmes, absent des contrats `vtherm_api` de décision de commutation. Aucun plugin n'est créé, aucun contrat n'est ajouté au cœur |
| Fichiers volumineux non modifiés                 | `base_thermostat.py`, `underlyings.py`, `config_flow.py`, `thermostat_climate.py`, `llm/__init__.py` ne sont pas touchés. Les deux fichiers modifiés font 148 et 1 087 lignes, et `cycle_tick_logic.py` reste un module pur dédié       |
| Aucune option, traduction ou migration           | aucune clé `CONF_*`, aucune valeur `DEFAULT_*`, aucun fichier `translations/*.json`, aucune version de configuration n'est concerné ; `const.py` n'est pas modifié                                                                      |
| Aucun fichier de test supprimé sans remplacement | les deux tests inversés gardent leur objet et changent d'attente ; les autres suites restent inchangées                                                                                                                                 |
| Documentation bilingue                           | les deux versions de `cycle_scheduler` sont mises à jour dans le même lot                                                                                                                                                               |

## 9. Risques résiduels

| Risque                                                                                    | Gravité | Probabilité                                | Traitement                                                                                                                     |
| ----------------------------------------------------------------------------------------- | ------- | ------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------ |
| Oubli d'un point d'appel : le prédicat reste défini mais une comparaison stricte subsiste | Moyenne | Faible                                     | cinq points listés en §3.2 ; revue de code sur `grep` des comparaisons `state_duration >` et `off_time_sec <`                  |
| Tolérance trop large : acceptation d'une durée matériellement courte                      | Moyenne | Très faible                                | `1e-6 s` vaut `10⁻⁷` d'un minimum de 10 s ; test `test_is_duration_sufficient_bounds` fige les deux bornes de refus            |
| Oubli de l'alignement de §3.4 : durée publiée une seconde sous le minimum                 | Moyenne | Moyenne si le prédicat seul est implémenté | deux tests dédiés (`test_published_on_time_not_below_min`, `test_published_off_time_not_below_min`) sur les 294 points mesurés |
| Baseline énergétique : les cycles à l'égalité exécutent la totalité de la durée planifiée | Faible  | Certaine                                   | attendu ; `e_eff` reste cohérent puisque la durée planifiée est respectée                                                      |
| Régression du report #2194                                                                | Moyenne | Faible                                     | `keep_on_duration_when_postponed` inchangé ; `test_issue_2194.py` conservé                                                     |
| Effet sur le mode vanne : `calculate_cycle_times` y sert des secondes de diagnostic       | Faible  | Faible                                     | la valeur diagnostique s'aligne sur le minimum à la tolérance près ; aucune commande de vanne n'en dépend (`_is_valve_mode`)   |
| Configuration `min_on + min_off > cycle_min` : priorité à l'activation continue           | Faible  | Faible                                     | comportement existant, déjà signalé par `prop_handler_tpi.py` l. 109-118 ; §3.5 le documente                                   |

## 10. Hypothèses, points non vérifiés et points ouverts

### Hypothèses

- Une durée égale au minimum est sûre pour l'équipement, conforme à la documentation utilisateur et déjà acceptée par la planification.
- Un résidu de `1e-13 s` n'a aucune signification métier.
- Aucun cas d'usage documenté ne dépend du refus à l'égalité.

### Points non vérifiés

- Le comportement de l'installation à l'origine de l'issue avec d'autres minima que `1800` s n'a pas été observé ; seuls les scénarios reproduits par la revue sont mesurés.
- L'absence d'effet du mode vanne sur les secondes diagnostiques n'est établie que par lecture du code (`start_cycle()` l. 315-334, `apply_valve_update()` l. 476), pas par observation d'une exécution.
- Les mesures de grille portent sur `on_percent` à deux décimales et des cycles de 5 à 180 min ; au-delà de 180 min, seuls le raisonnement sur l'ULP (§3.1) et la borne de configuration à 1000 min couvrent la tolérance, sans relevé exhaustif.
- Le coût mesuré (environ 27 ns par appel) provient d'une mesure locale sur le poste de conception ; il donne un ordre de grandeur, pas une garantie sur toutes les plateformes.

### Points ouverts

1. Nom définitif des deux tests inversés (§6.1) : la proposition privilégie la description du comportement plutôt que la référence à l'ancien nom.
2. Opportunité d'une phrase de renvoi en §7.3 de la documentation technique : sans incidence sur le comportement.
3. Note de dépannage pour les versions antérieures, évoquée en §8 de la spécification : hors de ce lot.

Aucune divergence de fond n'est relevée avec la spécification. Une précision d'interprétation est apportée : l'exigence « durée égale au minimum à l'arrondi près » (`FR-005`, `BR-004`) est réalisée par une tolérance absolue de `1e-6 s` sur le résidu numérique, et non par un arrondi à la seconde entière, dont la revue de conception écarte la portée matérielle (§2).
