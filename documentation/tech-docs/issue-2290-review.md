# Revue de l’issue #2290 — compteur d’appareils actifs de la chaudière centrale bloqué à 0 après redémarrage

| Élément          | Constat                                                                                                                                                                                                                       |
| ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Issue            | [#2290 — Central boiler: active-device counter stays at 0 after HA restart when underlyings report heating during VTherm initialisation](https://github.com/jmcollin78/versatile_thermostat/issues/2290), ouverte par @mbev93 |
| Versions citées  | VT 10.6.6 (et 10.6.5, où le défaut est masqué) ; HA 2026.11.3, HA OS, x86-64                                                                                                                                                  |
| Étiquette / PR   | Aucune étiquette, aucun jalon, aucune PR associée au moment de la revue                                                                                                                                                       |
| Recommandation   | **Retenir** — défaut fonctionnel confirmé par lecture du code, correctif ciblé et testable                                                                                                                                    |
| État de la revue | Analyse statique uniquement (aucune reproduction exécutée, aucune spécification ni implémentation autorisée à ce stade)                                                                                                       |

## 1. Résumé fidèle de l’issue

Installation : 7 VTherm `over_climate` sur TRV Zigbee2MQTT plus des VTherm `over_switch`, chaudière centrale pilotée par un `switch`, seuil d’activation à 1 appareil.

Après un redémarrage de Home Assistant, `sensor.<central>_number_of_active_devices_for_boiler` est calculé une première fois alors que les TRV sont encore `unknown` (valeur 0), ce qui éteint la chaudière. Environ 40 s plus tard les TRV reviennent en `hvac_action: heating`, les VTherm passent en `heating`, et le capteur de **puissance active totale** se met correctement à jour (`active_device_ids` contient les deux TRV). En revanche le **compteur d’appareils actifs reste à 0** et la chaudière reste éteinte, jusqu’au prochain changement d’attribut d’un TRV (15 minutes plus tard dans le relevé fourni).

L’auteur propose comme cause la sortie anticipée de `UnderlyingEntity._underlying_changed()` dans la branche d’initialisation, avant l’appel à `calculate_nb_active_devices(None)`, et propose un recalcul après `init_underlyings_completed()` ou dans `notify_vtherms_started()`.

Discussion : @jmcollin78 demande un examen plus approfondi puis interroge l’auteur sur l’option « follow underlying ». @PilaScat confirme la cause par lecture du code, estime que #2257 n’explique pas le masquage en 10.6.5 (car il ne s’exécute qu’après adoption, avec l’option activée) et avance que #2280 (non-renvoi d’une consigne identique et arrondi au pas de l’appareil) explique mieux la disparition des événements de suivi qui masquaient le défaut. La question sur l’option « follow underlying » est restée sans réponse dans le fil.

## 2. Sources et éléments vérifiés

### Code consulté (état de `main` local, manifeste `11.0.0`)

- [`underlyings.py` boucle d’état](../../custom_components/versatile_thermostat/underlyings.py#L164-L198) : `UnderlyingEntity._underlying_changed()`.
- [`underlyings.py` sous-classes](../../custom_components/versatile_thermostat/underlyings.py#L888-L895) (`UnderlyingClimate`), [`l.451`](../../custom_components/versatile_thermostat/underlyings.py#L451) (`UnderlyingSwitch`) : appel de `super()` en premier.
- [`sensor.py` capteur de comptage](../../custom_components/versatile_thermostat/sensor.py#L822-L938) : `NbActiveDeviceForBoilerSensor.listen_vtherms_entities()`, `calculate_nb_active_devices()`.
- [`sensor.py` capteur de puissance](../../custom_components/versatile_thermostat/sensor.py#L983-L1034) : `TotalPowerActiveDeviceForBoilerSensor.listen_vtherms_entities()`.
- [`base_thermostat.py` initialisation](../../custom_components/versatile_thermostat/base_thermostat.py#L755-L805) : `init_underlyings_completed()`, [`device_actives`](../../custom_components/versatile_thermostat/base_thermostat.py#L1246-L1255), attribut `nb_device_actives` publié [`l.2320`](../../custom_components/versatile_thermostat/base_thermostat.py#L2320).
- [`feature_central_boiler_manager.py`](../../custom_components/versatile_thermostat/feature_central_boiler_manager.py#L92-L160) : `start_listening()`, `notify_vtherms_starting()`, `notify_vtherms_started()`, [`_is_demand_known()`](../../custom_components/versatile_thermostat/feature_central_boiler_manager.py#L298-L304), [`refresh_active_devices()`](../../custom_components/versatile_thermostat/feature_central_boiler_manager.py#L587-L593).
- [`vtherm_central_api.py`](../../custom_components/versatile_thermostat/vtherm_central_api.py#L125-L160) : `init_vtherm_links()`.
- [`__init__.py`](../../custom_components/versatile_thermostat/__init__.py#L170-L190) et [`reload_all_vtherm`](../../custom_components/versatile_thermostat/__init__.py#L214-L240).
- [`thermostat_climate.py` régulation](../../custom_components/versatile_thermostat/thermostat_climate.py#L300-L345) et [`apply_candidate`](../../custom_components/versatile_thermostat/thermostat_climate.py#L1030-L1131).

### Historique Git consulté

- `48fd7075` (hotfix 8.3.0, correction #1406) : ajoute le commentaire `# Fix 1406` en lieu et place de `self.async_on_remove(...)` pour les deux capteurs, et ajoute `async_will_remove_from_hass` comme nettoyage.
- `2291c1e1` : commit « Fix #1654: At startup VTherm can be not synchronized with underlying entities (#1719) », publié en 10.0.0 (février 2026). Il commente entièrement l’abonnement du capteur de comptage aux entités sous-jacentes ; c’est la date à laquelle `NbActiveDeviceForBoilerSensor` perd sa seule source d’événements directe.
- `cb38612a` (#2203) : introduit `_vtherms_starting` / `notify_vtherms_starting` / `notify_vtherms_started` et `_is_demand_known()`. Présent dans 10.6.5 **et** 10.6.6 (vérifié par `git tag --contains`).
- `1facfb7` (#2257) et `a548cf4` (#2280) : présents **uniquement** à partir de 10.6.6 (vérifié par `git tag --contains`). `a548cf4` ajoute l’arrêt `if not force and target_temp == under.last_sent_temperature: continue` et l’arrondi au pas.
- Audit de version : `git diff 10.6.5 10.6.6` complet sur `custom_components/versatile_thermostat/` et `tests/`, plus `git diff 10.6.5 10.6.6` ciblé sur `underlyings.py`, `base_thermostat.py`, `feature_central_boiler_manager.py`, `__init__.py`, `sensor.py`, `binary_sensor.py`. Résultat en §3.7.

### Tests existants consultés

- [`test_central_boiler_startup.py`](../../tests/test_central_boiler_startup.py) : couvre l’attente de démarrage, le rechargement et l’état initial inconnu, mais avec des capteurs simulés (`native_value` imposée) ; ne couvre pas le chaînage sous-jacent → VTherm → compteur.
- [`test_central_boiler.py`](../../tests/test_central_boiler.py) : aucun test ne provoque une première transition d’état d’un sous-jacent pendant l’initialisation et ne vérifie le compteur.
- [`test_check_initial_state.py`](../../tests/test_central_boiler.py) : couvre la branche d’initialisation mais pas son effet sur la chaudière.

### Limites

Aucune reproduction n’a été exécutée : ni test, ni instance Home Assistant, ni journal de l’auteur. L’issue ne fournit ni le journal complet, ni les attributs complets des VTherm, ni la valeur de l’option « follow underlying temp change ». La fréquence du défaut sur d’autres installations n’est pas établie.

## 3. Analyse de pertinence et constats techniques

### 3.1 Le défaut est réel et la cause décrite est exacte (confirmé)

`UnderlyingEntity._underlying_changed()` traite d’abord le cas « pas encore initialisé ». Quand le gestionnaire d’états possède enfin un état valide, la branche pose `_is_initialized = True`, appelle `check_initial_state()`, puis `init_underlyings_completed()` sur le thermostat, et **retourne** (`underlyings.py` l. 173‑184). L’appel `calculate_nb_active_devices(None)` se trouve après ce `return`, dans le chemin nominal (l. 191‑198). L’événement qui amène le TRV en `heating` pendant l’initialisation ne déclenche donc aucun recalcul.

Les sous-classes confirment que rien ne compense : `UnderlyingClimate._underlying_changed` et `UnderlyingSwitch._underlying_changed` appellent `super()` en premier, puis sortent si l’entité n’est pas initialisée.

### 3.2 Le capteur de comptage n’a plus aucune source d’événements secondaire (confirmé)

`NbActiveDeviceForBoilerSensor.listen_vtherms_entities()` ne conserve que des objets VTherm dans `_entities` et commente intégralement l’abonnement `async_track_state_change_event` aux entités sous-jacentes (l. 843‑856, `# Fix 1406`). Il ne fait ensuite qu’un calcul unique (`await self.calculate_nb_active_devices(None)`, l. 858), à un moment où les sous-jacents ne sont pas initialisés : `UnderlyingClimate.is_device_active` renvoie `None` pour un état absent, `unknown` ou `unavailable`, donc `device_actives` est vide et la valeur est 0.

Aucun autre appel ne rafraîchit ce capteur :
- `refresh_active_devices()` n’est appelé que par `ThermostatOverValve` lors d’une entrée/sortie de veille ([`thermostat_valve.py`](../../custom_components/versatile_thermostat/thermostat_valve.py#L113-L119)) ;
- `base_thermostat.py` ne référence jamais le gestionnaire de chaudière pour un recalcul ;
- `notify_vtherms_started()` déclenche `calculate_central_boiler_state()` (décision) mais pas le recalcul des capteurs.

### 3.3 L’asymétrie avec le capteur de puissance est structurante (confirmé)

`TotalPowerActiveDeviceForBoilerSensor.listen_vtherms_entities()` s’abonne, lui, aux **entités VTherm** (`async_track_state_change_event(self._hass, entities_id, self.calculate_total_power)`, l. 1002‑1015) et filtre sur l’attribut `power_manager.mean_cycle_power`. C’est exactement pour cela que, dans le relevé de l’issue, la puissance se met à jour à 21:43:04 (les VTherm écrivent leur état en passant en `heating`) alors que le compteur, lui, reste à 0. Le diagnostic de l’auteur (« le capteur de puissance a son propre écouteur d’état ») est donc exact.

Le compteur, à l’inverse, dépend d’un **unique** chemin : l’appel depuis `_underlying_changed`. Ce point unique est à la fois la cause du défaut et une fragilité de conception.

### 3.4 Le garde-fou de démarrage ne protège pas ce cas (confirmé)

`_is_demand_known()` renvoie vrai dès que `_vtherms_starting` est faux et que les deux capteurs ont une valeur non nulle. À `notify_vtherms_started()`, le compteur vaut légitimement 0 (calculé trop tôt) et la puissance vaut 0 ou une valeur sous le seuil : la décision « éteindre » est donc prise sur une mesure fausse, ce qui correspond au `21:42:29 number_of_active_devices -> 0, boiler switch -> off` du relevé. Le garde-fou évite une décision prématurée avant le démarrage des VTherm, mais il ne détecte pas une demande devenue non nulle après coup.

Le maintien à 0 vient ensuite de ce que le capteur n’est plus recalculé : `calculate_central_boiler_state` est bien rappelé (événement d’état du capteur de puissance), mais il relit toujours 0.

### 3.5 Le masquage par les versions antérieures est cohérent avec les faits mais dépend de l’appareil (partiellement vérifié)

Faits vérifiés par audit de versions (§3.7) : #2257 (`1facfb7`) et #2280 (`a548cf4`) ne sont présents qu’à partir de 10.6.6 ; le garde-fou de démarrage (#2203) est présent dans 10.6.5 et 10.6.6. La version 10.6.5 n’avait donc ni l’arrêt « consigne identique » ni l’arrondi au pas de l’appareil, ce qui rendait possible un renvoi de consigne à chaque régulation, donc un événement d’état du TRV, donc le recalcul manquant. C’est cohérent avec la récupération en 1‑3 s observée par l’auteur.

Réserve : un renvoi de consigne strictement identique ne produit pas forcément d’événement `state_changed` côté HA ; le masquage dépend donc du comportement du TRV et de l’écart introduit par l’arrondi. Cette partie reste **non vérifiée** et n’est pas nécessaire au diagnostic : la cause racine du §3.1 est indépendante de ces options. La question de @jmcollin78 sur l’option « follow underlying » ne change pas la conclusion ; elle n’affecte que l’explication du masquage.

### 3.6 Autres sous-jacents concernés

Le défaut n’est pas propre à `over_climate` :

- `over_switch` : `UnderlyingSwitch.is_device_active` renvoie `None` tant que `is_initialized` est faux, puis l’état observé. La même sortie anticipée s’applique, mais un switch piloté par cycle produit ensuite des événements, ce qui masque souvent le défaut.
- `over_valve` : un recalcul existe sur les transitions de veille, mais pas au démarrage.
- `over_climate` avec régulation de vanne : `is_initialized` du thermostat exige aussi les sous-jacents de vanne ; la branche d’initialisation peut donc se produire plusieurs fois, chaque fois sans recalcul.

### 3.7 Audit des évolutions embarquées dans 10.6.6 (vérifié par diff de versions)

Comparaison exhaustive `git diff 10.6.5 10.6.6` sur `custom_components/versatile_thermostat/` (19 fichiers) et sur `tests/` (24 fichiers).

Constat central : **le chemin de comptage est strictement identique dans les deux versions.**

| Élément du chemin de comptage                                            | État 10.6.5 → 10.6.6                                                               |
| ------------------------------------------------------------------------ | ---------------------------------------------------------------------------------- |
| `UnderlyingEntity._underlying_changed()` (sortie anticipée + recalcul)   | Aucun hunk : code identique                                                        |
| `feature_central_boiler_manager.py` (intégralité)                        | Aucun diff : fichier identique                                                     |
| `BaseThermostat.init_underlyings_completed()`                            | Corps identique (seul un commentaire de docstring/formatage a bougé)               |
| `__init__.py` : `notify_vtherms_starting()` / `notify_vtherms_started()` | Séquence identique (mêmes appels, même `try/finally`)                              |
| Appels à `calculate_nb_active_devices()`                                 | Mêmes 3 sites (`feature_central_boiler_manager.py`, `sensor.py`, `underlyings.py`) |
| `NbActiveDeviceForBoilerSensor.listen_vtherms_entities()`                | Inchangé, abonnement toujours commenté                                             |

Seules deux évolutions de 10.6.6 touchent le périmètre chaudière, et aucune ne modifie le compteur :

| Commit    | Ticket | Effet réel                                                                                                                                      | Effet sur le compteur                                                                                                                          |
| --------- | ------ | ----------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `78f7e54` | #2267  | Une ligne dans `CentralBoilerBinarySensor.async_added_to_hass` : `_attr_is_on = manager.is_detected` (+2 assertions de test)                    | **Aucun** (affichage seul)                                                                                                                     |
| `a548cf4` | #2280  | Arrondi au pas de l’appareil (`clamp_sent_value`), gardes `is_initialized`, arrêt `if not force and target_temp == under.last_sent_temperature` | **Indirect** : supprime les renvois de consigne identiques, donc les événements d’état qui déclenchaient accidentellement le recalcul manquant |

Les autres commits du lot (`1facfb7` #2257, `dec268b` #2277, `19271d7` #2279, `2f21c95` #2265, `ce3be33` #2255, `e775f62` #2246, `528658c`, `e6722a3`) portent sur la régulation, le TPI, le repair, l’auto-start/stop, les presets AC et la migration : aucun ne touche `device_actives`, `calculate_nb_active_devices`, `UnderlyingEntity._underlying_changed` ni la décision de la chaudière.

Les tests de 10.6.6 ne couvrent pas le scénario : `tests/test_central_boiler_startup.py` ne reçoit que 2 assertions sur l’état du capteur binaire dans #2267.

Conclusion de l’audit : **10.6.6 n’introduit pas le défaut**. Le défaut est latent depuis `2291c1e1` (#1719, publié en 10.0.0, février 2026), qui a retiré au capteur son abonnement aux sous-jacents. 10.6.6 le rend visible en supprimant le mécanisme qui le masquait fortuitement. La formulation « régression de 10.6.6 » est donc exacte du point de vue de l’utilisateur (le symptôme apparaît à cette version) mais inexacte du point de vue du code (la cause est antérieure de six versions mineures).

## 4. Impacts et risques

| Thème             | Évaluation                                                                                                                                                                                                                         |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Fonctionnel       | **Élevé** : la chaudière reste éteinte alors que des pièces demandent du chauffage. Durée non bornée (dans le relevé : 15 min, jusqu’au prochain changement d’attribut).                                                           |
| Sécurité          | Faible : l’effet est une absence de chauffe, pas une surchauffe. Pas de risque thermique direct.                                                                                                                                   |
| Confort / énergie | Élevé en hiver : pièces non chauffées, régulation faussée, consommation électrique des TRV inutile.                                                                                                                                |
| Récurrence        | Dépend du moment d'arrivée des entités après le redémarrage et de l’émission d’événements par les appareils ; non quantifiée. Le défaut est latent depuis #1719 (`2291c1e1`, 10.0.0) et devient visible à partir de 10.6.6 (§3.7). |
| Compatibilité     | Aucune rupture d’API prévue : correctif interne au cœur.                                                                                                                                                                           |
| Exploitation      | Aucun contournement par service : `refresh_active_devices()` n’est pas exposé. Le seul contournement actuel est de forcer un changement d’état d’un sous-jacent, ou de revenir en 10.6.5.                                          |
| Tests             | Aucun test ne couvre le scénario ; un test de non-régression est indispensable.                                                                                                                                                    |
| Documentation     | `documentation/tech-docs/central-boiler.md` doit rester cohérent avec le point de déclenchement retenu.                                                                                                                            |

## 5. Alternatives examinées

### A. Recalculer aussi dans la branche d’initialisation (proposition de l’auteur)

Ajouter l’appel de recalcul à la fin de la branche `if not self.is_initialized`, après `init_underlyings_completed()`.

- Avantages : correctif minimal, exactement ciblé, faible surface de risque, correspond au défaut démontré §3.1.
- Inconvénients : laisse le compteur dépendant d’un point unique dans le sous-jacent ; ne couvre que le tout premier état ; conserve la connaissance « chaudière » dans `underlyings.py`.
- **Écartée** : le cas qu’elle prétend couvrir en plus de B, à savoir un état valide arrivant alors que le VTherm est déjà prêt, ne se produit pas. La branche d’initialisation d’un sous-jacent s’exécute une seule fois, `_is_initialized` n’étant jamais remis à `False`, et à cet instant le VTherm ne peut pas déjà être prêt puisque `is_ready` exige l’initialisation de tous les sous-jacents. Les états tardifs empruntent le chemin nominal de `_underlying_changed()`, qui contient déjà le recalcul. A n’ajoute donc aucune couverture et maintient une connaissance « chaudière » dans le module des sous-jacents.

### B. Recalculer à la fin de `BaseThermostat.init_underlyings_completed()`

Un seul point, au moment où le VTherm devient prêt, gardé par `is_used_by_central_boiler`.

- Avantages : couvre tous les types de sous-jacents et le cas `over_climate` + vanne (appelé plusieurs fois) ; supprime la dépendance à un détail d’ordre dans le sous-jacent ; reste dans le cœur, sans contrat de plugin.
- Inconvénients : déplace légèrement la responsabilité ; à vérifier pour les appels multiples afin de ne pas produire une rafale de recalculs (un recalcul est peu coûteux et n’écrit que l’état du capteur).

### C. Rétablir un abonnement au niveau VTherm sur le capteur de comptage — **retenue**

Symétrique du capteur de puissance : s’abonner aux entités VTherm participant à la chaudière et ne recalculer que si l’attribut `nb_device_actives` change.

- Avantages : supprime la fragilité du point unique, rend les deux capteurs symétriques, couvre aussi les cas où `device_actives` change sans événement de sous-jacent. Le défaut rapporté aurait été évité : les VTherm écrivent leur état à 21:43:04.
- Inconvénients : exige de conserver `listen_vtherms_entities()` correctement rappelé à chaque rechargement, et de s’assurer qu’aucun recalcul ne se déclenche en boucle.
- **Retenue dans ce lot**, après vérification de l’historique : le motif de retrait invoqué était inexact. `48fd7075` (#1406) n’a commenté que le `async_on_remove` et ajouté un nettoyage explicite ; l’abonnement `async_track_state_change_event` est resté actif. C’est `2291c1e1` (#1719, 10.0.0) qui a commenté tout le bloc, lors de la réécriture du démarrage des sous-jacents, sans reporter la symétrie sur le compteur. La forme retenue s’abonne aux **entités VTherm** — comme le capteur de puissance — et non aux sous-jacents, ce qui écarte le problème de liste périmée de #1406, qui portait sur la collecte `activable_underlying_entities` dans une liste figée. Le réarmement est déjà assuré par `cancel_listening_nb_active()` en tête de `listen_vtherms_entities()`, appelé à chaque rechargement. Voir la conception, §12.

### D. `refresh_active_devices()` dans `notify_vtherms_started()`

- Avantages : très simple.
- Inconvénients : ne couvre que le démarrage HA et le rechargement complet ; ne couvre pas l’initialisation d’une entrée seule (`init_vtherm_links(entry_id)` ne notifie pas) ; ne couvre pas un sous-jacent qui revient tard après le démarrage. Rejeté comme correctif unique, éventuellement complémentaire.

### Recommandation

Retenir **B** comme correctif du défaut démontré, **complétée par C** pour supprimer l’asymétrie entre les deux capteurs de demande, et ajouter les tests de non-régression correspondants. A est écartée faute de cas couvert (voir ci-dessus). B et C ne sont pas redondantes : B couvre le premier état exploitable connu pendant l’initialisation, C couvre les changements survenant ensuite sans passer par un sous-jacent, ainsi que le réarmement de la liste.

## 6. Périmètre proposé

Dans le périmètre :

- recalcul du compteur d’appareils actifs lorsque le VTherm termine l’initialisation de ses sous-jacents, pour les VTherm utilisés par la chaudière centrale ;
- test de non-régression reproduisant le scénario du rapport (premier état valide d’un TRV en `heating` pendant l’initialisation, compteur attendu à 1 et chaudière activée) ;
- rétablissement d’une écoute du compteur sur les entités VTherm participantes, calquée sur le capteur de puissance, avec filtre sur l’attribut `nb_device_actives` et réarmement à chaque rechargement de la liste (§5 option C) ;
- tests de non-régression de cette écoute : changement d’état d’un VTherm prêt, réarmement après rechargement, libération à la suppression de l’entité, absence d’amplification ;
- mise à jour de `documentation/tech-docs/central-boiler.md` (point de déclenchement et symétrie des deux capteurs).

Hors périmètre :

- réactivation de l’abonnement du compteur **aux entités sous-jacentes** ; l’écoute rétablie porte sur les entités **VTherm**, pas sur les sous-jacents ;
- refonte de `_is_demand_known()` ou du garde-fou de démarrage #2203 ;
- exposition d’un service de rafraîchissement ;
- modification du capteur de puissance, qui fonctionne ;
- réintroduction du renvoi systématique de consigne retiré par #2280.

## 7. Hypothèses, décisions nécessaires et questions ouvertes

Hypothèses :

- les TRV remontent bien un `hvac_action: heating` avant que le VTherm ne soit considéré prêt, ce que le relevé de l’issue montre ;
- un recalcul unique au moment où le VTherm devient prêt suffit à produire la bonne valeur, puisque `device_actives` lit le cache d’états du sous-jacent à cet instant.

Décisions :

1. **Tranché** : correctif **B**, complétée par **C**. A est écartée faute de cas couvert (§5).
2. **Tranché** : `documentation/tech-docs/central-boiler.md` est mis à jour dans le même lot que le correctif.
3. **Tranché** : l’asymétrie entre les deux capteurs (option C) est traitée dans ce même lot.

Questions ouvertes (non bloquantes) :

- l’option « follow underlying temp change » est-elle activée sur les VTherm concernés ? Utile pour l’explication du masquage, sans effet sur la cause.
- d’autres utilisateurs constatent-ils le défaut sur `over_switch` ou `over_valve` ? Cela n’oriente plus la priorité de l’option C, désormais retenue, mais documente la généralité du défaut.

## 8. Suite proposée et critères de passage au développement

1. Validation de ce rapport et du correctif retenu (§7, décision 1).
2. Rédaction de la spécification fonctionnelle : comportement attendu du compteur et de la chaudière à l’initialisation, y compris sous-jacent tardif et rechargement d’une entrée seule.
3. Conception technique : point d’appel, garde `is_used_by_central_boiler`, gestion des appels multiples, absence de boucle de recalcul, coût dans la boucle d’événements.
4. Convergence spécification / conception, puis autorisation explicite de développement.

Critères de passage au développement :

- la cause racine est confirmée par un test qui échoue sans le correctif ;
- le correctif ne réintroduit pas de recalcul en boucle ni d’écoute non libérée ;
- les cas de non-régression de #1406 et #2203 restent couverts par les tests existants ;
- documentation technique mise à jour.
