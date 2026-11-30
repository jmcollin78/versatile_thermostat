# Revue de l’issue #2292 — un cycle `over_switch` TPI ne commute jamais quand la durée ON égale `minimal_activation_delay`

| Élément            | Constat                                                                                                                                                                                                             |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Issue              | [#2292 — over_switch TPI: cycle never turns the switch on when on_time equals minimal_activation_delay (< vs > mismatch)](https://github.com/jmcollin78/versatile_thermostat/issues/2292), ouverte par @ggulamtggul |
| Versions citées    | VT 10.6.6, HA 2026.11.3                                                                                                                                                                                             |
| État local vérifié | `main` à `manifest.json` `11.0.0` ; `cycle_tick_logic.py` identique depuis 10.6.6, `cycle_scheduler.py` modifié depuis (#2269) sans toucher aux comparaisons concernées                                             |
| Étiquette / PR     | Aucune étiquette, aucun jalon, aucune PR associée au moment de la revue                                                                                                                                             |
| Recommandation     | **Retenir** — défaut confirmé par lecture du code **et par exécution** ; correctif localisé dans le cœur du cycle                                                                                                   |
| État de la revue   | Analyse statique + reproduction exécutée hors dépôt (tests temporaires supprimés). Aucune spécification ni implémentation autorisée à ce stade                                                                      |

## 1. Résumé fidèle de l’issue

Configuration `over_switch` + TPI, `cycle_min: 120`, `minimal_activation_delay: 1800`, `minimal_deactivation_delay: 1800`, un relais de plancher chauffant.

L’auteur observe qu’un cycle démarré avec `on_percent = 0,25` (soit exactement `on_time_sec = 1800` s, égal au minimum d’activation) ne commute jamais le relais ; les mises à jour ultérieures du même cycle (30 %, 35 %) ne sont que mémorisées comme « prochaine répétition » ; la pièce reste sans chaleur jusqu’à la fin du cycle (2 h), avec `should_device_be_active: true` et `is_device_active: false`. Le journal confirme `realized_e_eff=0.000` en fin de cycle.

Cause avancée : deux comparaisons différentes pour la même limite.

- `cycle_scheduler.calculate_cycle_times()` refuse la durée ON seulement si elle est **strictement inférieure** au minimum (`on_time_sec < min_on`) : l’égalité est donc acceptée et planifiée.
- `cycle_tick_logic.evaluate_need_on()` n’allume que si la durée est **strictement supérieure** au minimum (`state_duration > min_activation`) : l’égalité tombe dans la branche de raccordement (skip).

L’auteur propose soit d’aligner sur `>=` côté tick, soit de refuser `<= min_on` côté planification, avec une préférence pour l’acceptation de l’égalité since la valeur configurée est un *minimum*.

## 2. Sources et éléments vérifiés

### Code consulté (état de `main` local, manifeste `11.0.0`)

- [`cycle_scheduler.py` `calculate_cycle_times()`](../../custom_components/versatile_thermostat/cycle_scheduler.py#L50-L88) : règle de rejet `on_time_sec > 0 and on_time_sec < min_on` (l. 80), règle OFF `off_time_sec < min_off` (l. 86).
- [`cycle_scheduler.py` `_init_cycle()`](../../custom_components/versatile_thermostat/cycle_scheduler.py#L660-L682) : `on_t = offset`, `on_time = cycle × on_percent`, `off_t = (on_t + on_time) % cycle`.
- [`cycle_scheduler.py` `_tick()`](../../custom_components/versatile_thermostat/cycle_scheduler.py#L685-L800) : appels à `evaluate_need_on` (l. 731) et `evaluate_need_off` (l. 772), garde de conservation de la marche l. 752.
- [`cycle_scheduler.py` chemin « cycle en cours »](../../custom_components/versatile_thermostat/cycle_scheduler.py#L360-L376) : `if self._active_on_time_sec > 0:` mémorise la demande sans l’appliquer.
- [`cycle_tick_logic.py` `evaluate_need_on()`](../../custom_components/versatile_thermostat/cycle_tick_logic.py#L64-L86) : condition l. 75 `under_dt >= min_deactivation and state_duration > min_activation`.
- [`cycle_tick_logic.py` `evaluate_need_off()`](../../custom_components/versatile_thermostat/cycle_tick_logic.py#L111-L133) : condition l. 122 `under_dt >= min_activation and state_duration > min_deactivation`.
- [`cycle_tick_logic.py` `compute_target_state()`](../../custom_components/versatile_thermostat/cycle_tick_logic.py#L31-L62) : `state_duration = next_tick - current_t`.
- [`prop_algo_tpi.py`](../../custom_components/versatile_thermostat/prop_algo_tpi.py#L215) : `on_percent` **est bien arrondi à 0,01** (`round(..., 2)`), ce qui rend l’égalité atteignable sur une grille régulière.
- [`prop_handler_tpi.py`](../../custom_components/versatile_thermostat/prop_handler_tpi.py#L305-L310) : la planification réutilise `calculate_cycle_times()`, donc l’égalité est transmise au planificateur.
- [`feature_repair_incorrect_state_manager.py`](../../custom_components/versatile_thermostat/feature_repair_incorrect_state_manager.py#L78-L150) et [`const.py`](../../custom_components/versatile_thermostat/const.py#L529-L531) : la réparation d’état est **désactivée par défaut** (`DEFAULT_REPAIR_INCORRECT_STATE = False`), avec 30 s d’attente et 5 tentatives. Elle ne peut donc pas masquer le défaut chez la majorité des utilisateurs, et ne le corrigerait au mieux qu’après plusieurs cycles.
- [`underlyings.py` `UnderlyingSwitch.is_device_active` / `should_device_be_active`](../../custom_components/versatile_thermostat/underlyings.py#L490-L506) : confirme l’état décrit dans l’issue (`should_device_be_active: true`, relais froid).

### Tests et documentation consultés

- [`tests/test_cycle_tick_logic.py`](../../tests/test_cycle_tick_logic.py#L109-L170) : `test_evaluate_need_on_racollage_exact_equality` (l. 109) et `test_evaluate_need_off_racollage_exact_equality` (l. 160) **affirment explicitement le comportement actuel** (« exact equality … should skip »). Ce ne sont donc pas des tests de non-régression à préserver : ils figent la sémantique à corriger.
- [`tests/test_issue_2194.py`](../../tests/test_issue_2194.py) : utilise des minima non multiples du pas (899 s, 600 s), donc n’exerce jamais l’égalité.
- [`documentation/tech-docs/cycle_scheduler.md`](../../documentation/tech-docs/cycle_scheduler.md#L294) §8.1 et §9.1 (et miroir `-fr.md`) : documentent la comparaison stricte, à mettre à jour avec le correctif.
- [`documentation/en/algorithms.md`](../../documentation/en/algorithms.md#L62-L70) et miroir `fr` : la documentation utilisateur décrit bien la valeur comme un **minimum** (« lorsque le calcul donne un délai inférieur à cette valeur, le chauffage reste éteint »), ce qui rend l’égalité légitime.

### Historique Git consulté

- `abf994eb` : introduction du `CycleScheduler` et de `cycle_tick_logic.py` ; publié à partir de **9.2.0**. La comparaison stricte est donc présente depuis l’origine du nouvel ordonnanceur.
- `5151bfef` (#2194/#2210) : ajoute `keep_on_duration_when_postponed()` et la garde l. 752, qui **reprend la même comparaison stricte** ; présent à partir de 10.6.5.
- `git diff 10.6.6 HEAD` sur `cycle_tick_logic.py` : **aucun changement**. Sur `cycle_scheduler.py` : les comparaisons `min_activation` / `min_deactivation` ne bougent pas (#2269 modifie la source de vérité de l’état, pas les seuils). Le défaut est donc **toujours présent sur `main`**.

### Reproduction exécutée (hors dépôt, fichiers temporaires supprimés)

Tests écrits comme des tests projet (fixtures `freezer`, `make_hass`/`make_thermostat`/`make_underlying`), exécutés puis supprimés ; `git status` revérifié vide.

| Scénario                                                                   | Résultat observé                                                                                                                                                                                   |
| -------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `start_cycle(0.25)`, cycle 7200 s, minima 1800 s, 4 ticks successifs       | `turn_on` **jamais appelé**, `on_t`/`off_t` = 0/1800 inchangés                                                                                                                                     |
| `start_cycle(0.26)`                                                        | `turn_on` appelé immédiatement (un pas de plus suffit)                                                                                                                                             |
| `start_cycle(0.25)` + 4 mises à jour de même demande                       | `_pending` stocké, cycle actif conservé : le relais n’est jamais sollicité — confirme le blocage « tout le cycle »                                                                                 |
| `start_cycle(0.75)` (ON 5400 s, OFF 1800 s = `minimal_deactivation_delay`) | `turn_off` **jamais appelé** : sur 12 cycles simulés, `turn_on = 1`, `turn_off = 0`, relais **allumé en permanence**                                                                               |
| Vérification directe des fonctions pures                                   | `calculate_cycle_times(0.25, 120, 1800, 1800) → (1800, 5400, False)` ; `evaluate_need_on(7000, 1800, 1800, 1800, 0, 0) → ('skip', 0.0, 1800)` ; `evaluate_need_on(7000, 1872, …) → ('turn_on', …)` |

L’asymétrie **côté arrêt** est donc réelle également, et sa conséquence est plus grave que celle décrite : le relais ne s’éteint jamais, sur aucun cycle, tant que les valeurs restent sur l’égalité. L’issue ne mentionne pas ce cas.

### Robustesse flottante de l’égalité (mesurée)

Le seuil est atteint par un aller-retour `int(on_time) → on_time/cycle → cycle × realized` dans `_init_cycle()`, qui n’est pas exact en flottant.

- Sur la grille réellement atteignable (pourcentages à deux décimales, cycles 5 à 180 min) : **1 cas sur 12 600 environ** où la durée reconstruite vaut `min − 4,5e-13` (cycle 90 min, `on_percent = 0,69`).
- Sur une grille élargie (minima multiples d’un pas de 1 %) : **141 cas sur 6 300** strictement inférieurs au minimum pour des écarts de l’ordre de 1e-14 à 1e-12.

Conséquence directe : remplacer `>` par `>=` **ne suffit pas** à rendre le comportement déterministe. Un correctif seulement `>=` laisse subsister des cycles bloqués, rares mais non reproductibles de façon stable, ce qui est le pire cas pour le diagnostic utilisateur.

## 3. Analyse de pertinence et constats techniques

### 3.1 Le défaut est confirmé par lecture et par exécution (confirmé)

Les deux extrêmes de la même limite ne s’accordent pas :

| Étape                                     | Comparaison                         | Égalité      |
| ----------------------------------------- | ----------------------------------- | ------------ |
| `calculate_cycle_times()` (planification) | `on_time < min_on`                  | **acceptée** |
| `evaluate_need_on()` (exécution)          | `state_duration > min_activation`   | **refusée**  |
| `_tick()` garde de conservation (l. 752)  | `state_duration > min_activation`   | refusée      |
| `calculate_cycle_times()` (règle OFF)     | `off_time < min_off`                | acceptée     |
| `evaluate_need_off()`                     | `state_duration > min_deactivation` | refusée      |

La branche `skip` n’est pas neutre : `new_on_t = max(0, on_t − state_duration)` ramène `on_t` à 0, puis la garde de conservation ne s’applique pas (`state_duration > min_activation` faux), donc `off_t` reste à 1800 et la fenêtre se referme sur elle-même. Le prochain tick recalcule exactement la même chose. Le relais n’est **jamais** sollicité dans le cycle.

### 3.2 L’effet « tout le cycle » vient du chemin `pending` (confirmé)

`start_cycle()` traite une demande sans `force` sur un cycle actif dont `_active_on_time_sec > 0` en simple mémorisation (l. 362). Comme le cycle actif est décompté comme « réel » (durée ON > 0, donc pas de branche « cycle inactif »), toute correction de `on_percent` pendant les 2 h est ignorée, ce qui correspond exactement aux 30 % et 35 % du journal de l’issue. Ce comportement est **correct en soi** (ne pas interrompre un cycle en cours) ; il ne fait qu’amplifier un défaut situé en amont.

### 3.3 Le cas symétrique côté arrêt est plus grave que celui rapporté (confirmé)

`evaluate_need_off()` refuse l’arrêt quand `state_duration == min_deactivation`, avec la même mécanique de raccordement : `new_off_t = max(0, off_t − state_duration)`, puis l’arrêt est repoussé à chaque tick. Sur 12 cycles simulés à 75 % avec `minimal_deactivation_delay = 1800`, `turn_off` n’est **jamais** appelé : le relais reste alimenté en continu pour une consigne de 75 %.

Impact : surconsommation, dépassement de consigne, et dans le cas d’un plancher chauffant, dérive thermique. La correction doit donc traiter les deux côtés, ce que l’issue suggère sans le démontrer.

### 3.4 La sémantique « minimum » tranche le sens du correctif (confirmé)

- La documentation utilisateur définit la valeur comme un **minimum acceptable** ; une durée exactement égale au minimum est donc conforme.
- `calculate_cycle_times()` accepte déjà l’égalité, et c’est ce résultat qui est publié dans les attributs (`on_time_sec`) et utilisé pour `realized_percent`.
- Refuser l’égalité côté planification (variante proposée par l’auteur) ferait passer à 0 une puissance non nulle sans raison métier, et contredirait la documentation.

→ Le correctif doit aligner l’**exécution** sur la planification, pas l’inverse.

### 3.5 Le seuil exact n’est pas fiable en flottant (confirmé, cas mesurés)

`state_duration` provient de `off_t − on_t` où `off_t` a subi un modulo sur un produit flottant. Une comparaison exacte à la limite est donc structurellement fragile, comme mesuré §2. Un correctif limité à `>=` déplace le défaut au lieu de le supprimer.

### 3.6 Les tests existants figent la sémantique erronée (confirmé)

`test_evaluate_need_on_racollage_exact_equality` et `test_evaluate_need_off_racollage_exact_equality` affirment `skip` à l’égalité. Ils doivent être inversés avec le correctif ; ils ne constituent pas une protection contre la régression inverse.

### 3.7 Ni doublon ni travail en cours (vérifié)

Aucun commit, aucune PR et aucune mention de #2292 dans l’historique local. Les issues voisines citées par l’auteur (#2194, #2269) portent sur d’autres mécanismes (#2194 : conservation de la marche lors d’un report par l’arrêt minimal ; #2269 : décision sur l’état commandé). Aucune ne couvre l’égalité au seuil.

### 3.8 Place dans l’architecture (confirmé)

La correction porte sur une logique de mécanisme du cœur (`cycle_tick_logic.py`, module pur sans dépendance HA) et sur une garde de `cycle_scheduler.py`. Elle ne relève pas d’un plugin : le `vtherm_api` n’expose aucune notion de seuil d’activation, et cette sémantique doit rester identique pour tous les algorithmes. Les fichiers volumineux (`base_thermostat.py`, `underlyings.py`) ne sont pas concernés ; `cycle_tick_logic.py` reste un petit module dédié.

## 4. Périmètre proposé

Inclus :

1. Définir **un seul prédicat** de « durée suffisante » (durée ≥ minimum, avec tolérance), utilisé par `evaluate_need_on()`, `evaluate_need_off()` et la garde de conservation de `_tick()`.
2. Aligner `calculate_cycle_times()` sur le même prédicat pour que planification et exécution ne puissent plus diverger, y compris sur les bornes OFF (`minimal_deactivation_delay`).
3. Tests unitaires : égalité ON et égalité OFF (inversion des deux tests existants), plus un test de non-régression au niveau `CycleScheduler` reproduisant les deux scénarios mesurés §2 (relais jamais allumé ; relais jamais éteint), et un cas à l’arrondi flottant défavorable (cycle 90 min, `on_percent = 0,69`).
4. Mise à jour de `documentation/tech-docs/cycle_scheduler.md` et `-fr.md` (§8.1, §9.1, §4) pour décrire la sémantique retenue.

Exclus :

- toute modification du chemin `pending` (`_active_on_time_sec > 0`) : son comportement est correct et hors sujet ;
- la réparation d’état (`repair_incorrect_state`) : désactivée par défaut, elle ne doit pas servir de filet de sécurité à un défaut déterministe ;
- l’arrondi de `on_percent` dans `prop_algo_tpi.py` : la grille à 0,01 n’est pas la cause ;
- les algorithmes TPI/SmartPI eux-mêmes, `e_eff`, `penalty` et la comptabilité énergétique : non affectés par le changement de borne ;
- les plugins et le paquet `vtherm_api`.

## 5. Impacts et risques

| Risque                                                                                                       | Gravité | Probabilité                                | Traitement                                                                    |
| ------------------------------------------------------------------------------------------------------------ | ------- | ------------------------------------------ | ----------------------------------------------------------------------------- |
| Correctif limité à `>=` : cycles encore bloqués sur l’arrondi flottant (cas mesurés)                         | Moyenne | Certaine sur les configurations concernées | Tolérance explicite partagée, plus test dédié                                 |
| Divergence future entre planification et exécution si les deux prédicats restent séparés                     | Moyenne | Moyenne                                    | Un seul helper de comparaison exporté par `cycle_tick_logic.py`               |
| Baseline énergétique modifiée : des cycles à l’égalité exécutent désormais la totalité de la durée planifiée | Faible  | Certaine                                   | Attendu ; `e_eff` reste cohérent puisque la durée planifiée est respectée     |
| Régression sur #2194 (report par l’arrêt minimal)                                                            | Moyenne | Faible                                     | Le correctif n’altère pas le report ; tests de `test_issue_2194.py` conservés |
| Régression sur les minima par défaut (10 s / 0 s) : l’égalité y est très improbable mais possible            | Faible  | Faible                                     | Couverture par un test dédié à un petit cycle                                 |
| Documentation technique contradictoire laissée en place                                                      | Faible  | Certaine si oubliée                        | Inclus dans le périmètre                                                      |

Aucun impact sécurité/confidentialité. Aucune migration de configuration nécessaire : la valeur saisie garde son sens.

## 6. Alternatives examinées

| Option                                                                             | Avantages                                                                                            | Inconvénients                                                                                                                                | Verdict                                    |
| ---------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------ |
| **A. Aligner l’exécution sur la planification, avec tolérance et prédicat unique** | Respecte la sémantique « minimum », corrige ON et OFF, supprime la cause racine, robuste au flottant | Modifie deux tests existants et la doc technique                                                                                             | **Retenue**                                |
| B. Refuser l’égalité dans `calculate_cycle_times()` (`on_time <= min_on → 0`)      | Un seul point modifié                                                                                | Contredit la documentation, met à 0 une puissance non nulle, laisse le cas OFF intact                                                        | Écartée                                    |
| C. Comparaison `>=` seule                                                          | Très petite                                                                                          | Laisse subsister des cycles bloqués sur l’arrondi flottant (cas mesurés)                                                                     | Écartée                                    |
| D. Comparer en secondes entières (`round(state_duration) >= min`)                  | Supprime le flottant                                                                                 | Ne corrige pas l’asymétrie de sémantique si `calculate_cycle_times` reste sur `<` ; à combiner                                               | À évaluer en conception, compatible avec A |
| E. S’appuyer sur `repair_incorrect_state`                                          | Aucun code de cycle touché                                                                           | Option désactivée par défaut, action différée de 30 s et bornée à 5 tentatives, ne corrige pas `e_eff` ni l’absence de commutation planifiée | Écartée                                    |

## 7. Hypothèses, décisions nécessaires et questions ouvertes

Hypothèses :

- une durée ON exactement égale à `minimal_activation_delay` est un comportement voulu et sûr pour l’équipement (documentation utilisateur + `calculate_cycle_times`) ;
- l’écart de 1e-13 n’a aucune signification métier : une tolérance est acceptable ;
- aucun utilisateur ne dépend volontairement du refus à l’égalité (aucun cas d’usage documenté).

Décisions nécessaires :

1. **Sens du correctif** : exécution alignée sur la planification (option A) — proposition à valider.
2. **Forme de la tolérance** : valeur absolue (par exemple de l’ordre de la milliseconde) ou comparaison en secondes entières arrondies ; à trancher en conception, avec une constante nommée.
3. **Traitement du cas OFF** : inclus dans le même lot (recommandé) ou traité séparément.

Questions ouvertes (non bloquantes) :

- d’autres utilisateurs constatent-ils le blocage sur `over_valve` ? Le mode vanne n’utilise pas les ticks, donc la réponse attendue est « non » ; utile pour la note de version.
- faut-il mentionner le contournement (minimum non multiple du pas) dans la documentation de dépannage en attendant la correction ?

## 8. Suite proposée et critères de passage au développement

1. Validation de ce rapport et des décisions du §7.
2. Spécification fonctionnelle : sémantique exacte du seuil d’activation et de désactivation, comportement à l’égalité, comportement en cas d’écart d’arrondi, effets attendus sur `e_eff` et sur les attributs publiés.
3. Conception technique : emplacement du prédicat partagé, forme de la tolérance, ordre des règles dans `calculate_cycle_times()`, tests à inverser et tests à ajouter.
4. Convergence spécification / conception, puis autorisation explicite de développement.

Critères de passage au développement :

- le rapport est approuvé explicitement ;
- la cause racine est reproduite par un test qui échoue sans le correctif (les deux scénarios mesurés §2) ;
- le correctif couvre ON **et** OFF et ne laisse aucun cas d’égalité non déterministe sur la grille atteignable ;
- `tests/test_issue_2194.py`, `tests/test_cycle_scheduler.py`, `tests/test_bugs.py` et `tests/test_issue_2269.py` restent verts ;
- la documentation technique est mise à jour dans les deux langues ;
- aucun élargissement au chemin `pending`, à la réparation d’état ou aux algorithmes.
