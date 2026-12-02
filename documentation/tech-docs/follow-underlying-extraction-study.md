# Étude d’extraction — Follow underlying temp changes

## Conclusion

**Follow peut sortir du core, mais pas à comportement identique avec la seule API publique actuelle.** Le chargement d’un gestionnaire externe existe déjà. Ce qui manque, c’est un moyen public de recevoir les observations utiles, d’en faire une **demande adressée à VTherm** et d’en maîtriser les commandes induites sans contourner la régulation. Le core doit rester propriétaire du calcul de l’état effectif, des protections et de l’envoi aux équipements. Il ne doit plus connaître les règles de Follow : activation, candidats, attribution des échos, délai après OFF, budget, ni diagnostics de suivi.

L’étude porte sur le retrait du code existant et sur la frontière à préserver. Elle ne spécifie ni l’implémentation, ni les écrans, ni le dépôt du futur plugin.

## 1. Ce que Follow fait réellement

Le nom du switch est trompeur : **il active à la fois l’adoption de consignes et celle de modes HVAC**. `switch.py` le crée pour `CONF_THERMOSTAT_CLIMATE`, y compris quand cette configuration instancie `ThermostatOverClimateValve`. Il est désactivé par défaut. Son activation est restaurée par le `RestoreEntity` du switch et transmise au thermostat ; ce n’est pas une option de `ConfigEntry.data`. Les candidats et le budget ne sont pas restaurés.

### Du sous-jacent au callback VTherm

```mermaid
flowchart TD
    Device["Équipement : TRV ou PAC"] --> HA["Home Assistant : événement state_changed<br/>entity_id, old_state, new_state"]
    HA --> Cache["UnderlyingStateManager._state_changed<br/>Met à jour le cache, puis planifie le callback"]
    Cache --> Common["UnderlyingEntity._underlying_changed<br/>Initialisation, action HVAC, disponibilité et compteur chaudière"]
    Common --> Filter{"UnderlyingClimate._underlying_changed<br/>L'équipement est-il initialisé et reste-t-il<br/>un changement après filtrage ?"}
    Filter -->|"Non : état supprimé, non initialisé ou rapport écarté"| Stop["Pas d'appel au thermostat<br/>Sur suppression : annulation du candidat"]
    Filter -->|"Oui : écarts détectés et états ancien/nouveau"| Valve{"Régulation directe par vanne<br/>en cours de recalibrage ?"}
    Valve -->|Oui| Ignore["Le callback du thermostat est ignoré"]
    Valve -->|Non| VT["ThermostatClimate.underlying_changed"]
```

Le [gestionnaire d’état](../../custom_components/versatile_thermostat/underlying_state_manager.py) met à jour son cache **avant** le filtrage par l’[adaptateur](../../custom_components/versatile_thermostat/underlyings.py). L’action HVAC ou la disponibilité peuvent donc être publiées même si aucun événement n’arrive ensuite à [`ThermostatClimate.underlying_changed`](../../custom_components/versatile_thermostat/thermostat_climate.py). Le verrou de [recalibrage](../../custom_components/versatile_thermostat/thermostat_climate_valve.py) bloque ce dernier callback, pas la mise à jour du cache.

### Dans le thermostat : observation, adoption et renvoi

Le second diagramme part d’un rapport d’état utilisable qui a passé le premier filtre. Un même rapport peut contenir un changement de mode **et** une nouvelle consigne.

```mermaid
sequenceDiagram
    participant HA as Home Assistant
    participant UC as UnderlyingClimate
    participant VT as ThermostatClimate
    participant Timer as Minuterie HA
    participant Core as update_states / régulation

    UC->>VT: underlying_changed : écarts filtrés et états ancien/nouveau
    Note over VT: Core : traite les changements d'action HVAC, d'énergie et de ventilation
    alt Follow actif et mode HVAC adopté
        VT->>VT: Inscrit le mode dans l'état demandé
        VT->>Core: Applique la demande de mode immédiatement
    else Mode non adopté, y compris si Follow est désactivé
        opt Traitement commun à publier
            VT->>Core: Actualise l'état sans adopter de mode
        end
    end
    opt Follow actif et nouvelle consigne admissible
        VT->>Timer: Enregistre le candidat et arme le délai de 5 s
        Timer-->>VT: À l'échéance, relance la vérification
        VT->>HA: Relit la consigne observée
        alt Candidat toujours valide
            VT->>VT: Traite la consigne comme une demande manuelle
            VT->>Core: Applique la consigne et le preset ou la dérogation
        else Candidat devenu obsolète
            VT->>VT: Annule le candidat sans adopter la consigne
        end
    end

    Note over UC,Core: Chaque application de demande recalcule l'état effectif avec les protections du core
    opt Si une commande climate induite est nécessaire et autorisée
        Core->>UC: Demande l'envoi du mode ou de la consigne
        UC->>HA: Appelle le service climate
        HA-->>UC: Un éventuel écho revient par le circuit de remontée
    end
```

Le bloc final illustre les sorties possibles **pendant** l’application d’une demande, pas une étape qui attend systématiquement les 5 secondes. Un nouveau retour de l’équipement est un événement distinct, pas un accusé de réception du service. Les écritures `number` de régulation directe ne sont pas représentées.

### Les règles qu’il ne faut pas perdre de vue

| Sujet | Comportement observé dans le code |
|---|---|
| **Mode HVAC** | Transition réelle entre deux états connus du même équipement, et mode proposé par VTherm. Le test porte sur les états livrés, pas sur le seul `new_hvac_mode` filtré. Un retour égal au mode **effectif** ou déjà **demandé** n’est pas une nouvelle intention. Avec plusieurs équipements, les autres doivent être alignés sur le mode effectif VTherm. Un OFF effectif imposé par une protection ne doit pas écraser une demande HEAT. |
| **Consigne** | Le callback amont compare les anciennes et nouvelles consignes et écarte les valeurs hors des bornes VTherm. Le candidat doit être numérique et fini. Sans référence d’envoi, un changement distinct est admissible dès le démarrage, contrairement à un simple état restauré. Avec une référence, égalité et écart inférieur ou égal au pas sont respectivement un écho possible et une valeur ambiguë ; à défaut de pas du sous-jacent, le pas VTherm est utilisé. |
| **Délai et concurrence** | Candidat par sous-jacent, stabilisation de **5 s** sans prolongation par un doublon. Une version et un instantané des états demandé/effectif (mode, cible et preset) empêchent une adoption obsolète. La valeur HA et la référence d’envoi sont revérifiées. Un candidat plus récent peut primer même s’il vient d’un autre équipement. Dans un événement mixte, le mode est traité avant le démarrage du délai de consigne ; action et ventilation restent traitées même si le mode est refusé. |
| **Commande OFF** | Un changement de consigne signalé jusqu’à **15 s** après un ordre OFF de VTherm est écarté ; une consigne de veille du TRV peut être remontée avant, avec ou après le retour de mode OFF. Le marquage intervient avant l’appel HA, et `async_inhibition_stop` marque aussi l’OFF. Une commande de mode autre que OFF efface ce repère sur le chemin normal. L’état OFF à lui seul n’interdit pas une consigne manuelle. |
| **Preset et dérogation** | Pendant le délai d’un candidat, Follow suspend le traitement de l’expiration du preset temporisé, sans repousser sa date de fin. Si le candidat est abandonné, l’expiration est réarmée ou déclenchée si elle est échue. La consigne adoptée se comporte comme un geste manuel : dérogation avec retour au preset précédent si applicable, sinon `NONE` et annulation du preset temporisé sans restaurer son ancienne demande. Une consigne adoptée sous OFF ne rallume pas VTherm. |
| **Boucles et budget** | Budget unique de **3 unités par VTherm**, partagé entre mutations effectivement adoptées et tentatives sortantes `climate` marquées comme induites par Follow. Une tentative compte avant le retour de l’appel HA ; une commande écartée en amont ne consomme pas. La troisième tentative autorisée part ; si la troisième unité est une adoption, elle reste acquise mais les envois induits suivants sont refusés. Les écritures `number` de régulation directe des vannes ne sont pas débitées. Les commandes ordinaires de VTherm ne sont pas plafonnées. |
| **Réarmement et extinction** | Les points qui appellent `_on_external_command_received` réarment et invalident les candidats ; ni les cycles ordinaires ni le temps écoulé ne le font. Le désarmement du switch annule les candidats, mais ne remet pas lui-même le compteur à zéro. Suppression/indisponibilité du sous-jacent, déchargement, changement d’intention et suspension peuvent invalider les candidats. Un rapport sans changement de demande ne doit pas annuler un candidat par effet de bord. |

Deux précisions pour les tests de parité : une consigne déjà égale à la demande peut encore avoir les effets manuels sur le preset **sans** débiter une adoption ; et les points de réarmement doivent être relevés dans le code, pas déduits de la documentation utilisateur. Par exemple, le recalibrage réarme à son entrée mais pas lors de son OFF interne ; les surcharges ventilation et humidité de `ThermostatClimate` ne passent pas par les méthodes de base qui appellent le hook. Le filtrage actuel reste une heuristique : il ne prouve pas qu’une valeur vient d’un geste physique.

## 2. Inventaire de retrait dans le core

Les retraits ci-dessous décrivent **l’état final**, une fois les capacités publiques et la transition disponibles. « À retirer » ne signifie pas déplacer tel quel : les dépendances privées et les contournements du chemin nominal doivent disparaître, pas changer de dépôt.

| Emplacement | À retirer ou à découpler | À conserver dans le core |
|---|---|---|
| [`switch.py`](../../custom_components/versatile_thermostat/switch.py) | `FollowUnderlyingTemperatureChange`, sa création, son lien au setter du climate et son `RestoreEntity` propre. | La plateforme `switch` et `AutoStartStopEnable` tant qu’ils ont un autre consommateur. |
| [`config_flow.py`](../../custom_components/versatile_thermostat/config_flow.py), [`translations/`](../../custom_components/versatile_thermostat/translations/) | `FOLLOW_UNDERLYING_NOTE`, `FOLLOW_UNDERLYING_NOTE_PLACEHOLDER`, les deux initialisations de placeholders, le calcul dans `async_step_type` et les occurrences `{follow_underlying_note}` dans les descriptions `type` du config flow et des options pour les 13 locales. | Les formulaires eux-mêmes, leurs autres placeholders et les options de régulation. Rien à supprimer dans le schéma `ConfigEntry` au titre de l’activation Follow. |
| [`thermostat_climate.py`](../../custom_components/versatile_thermostat/thermostat_climate.py) — état, événements, cycle de vie | `_follow_underlying_temp_change`, setter et propriété ; dictionnaires d’observation/statut/candidats et version ; bloc d’adoption HVAC ; `_adopt_underlying_value`, `_underlying_temperature_step`, `_consider_underlying_temperature_candidate`, annulations et instantanés ; budget, réarmement, raison de suspension ; override de `remove_thermostat` dédié au nettoyage des candidats. Ne plus mettre à jour les diagnostics Follow même lorsque le switch est OFF. | Initialisation et disparition des équipements, `hvac_action`, énergie et puissance du cycle, ventilation, publication de l’état et de la disponibilité. |
| [`thermostat_climate.py`](../../custom_components/versatile_thermostat/thermostat_climate.py) — sortie | Les tests de `COMMAND_CAUSE_UNDERLYING_TRACKING` dans `_adjust_regulated_temperature`, `_before_underlying_hvac_mode_change` et les deux boucles de `_send_regulated_temperature`. Auditer la transmission de la cause dans le rappel différé et la réentrée via auto-start/stop : garder seulement le contexte qui a un consommateur public. | Modificateurs de consigne et pré-envoi normal avant un démarrage, PI, arrondi, bornage, offset, seuils et délais de régulation. Hors HEAT/COOL, VTherm peut envoyer la consigne brute : ce comportement n’est pas Follow. |
| [`underlyings.py`](../../custom_components/versatile_thermostat/underlyings.py) — entrée | Appel privé d’annulation à `new_state is None`. Revoir `new_target_temp` et le calcul/filtrage de consigne et de mode de ce callback : supprimer ce qui ne servait qu’à l’adoption ou à ses diagnostics ; ne pas supprimer une notification qui sert au contrat générique retenu. | `UnderlyingStateManager`, état observé des équipements, initialisation, disponibilités et traitement des changements d’action ou de ventilation. Le getter `underlying_target_temperature` a des usages indépendants, notamment la resynchronisation après inhibition. |
| [`underlyings.py`](../../custom_components/versatile_thermostat/underlyings.py) — sortie | Contrôle/débit du budget dans `set_hvac_mode` et `set_temperature` ; `off_settle_delay_sec`, `_last_off_sent_datetime`, `sent_off_recently`, leurs écritures dans les chemins normal et inhibition ; `mark_temperature_as_sent` en tant que primitive privée de Follow. | Inhibition et puissance, appels et conversions HA, contrôle d’initialisation, cache `last_sent_temperature` utilisé par les voies normales, annulation des commandes différées et renvoi après passage HEAT/COOL (Sonoff TRVZB). **Le délai après OFF de Follow et le renvoi après démarrage sont deux mécanismes distincts.** |
| [`base_thermostat.py`](../../custom_components/versatile_thermostat/base_thermostat.py), [`thermostat_prop.py`](../../custom_components/versatile_thermostat/thermostat_prop.py), [`thermostat_valve.py`](../../custom_components/versatile_thermostat/thermostat_valve.py) et [`const.py`](../../custom_components/versatile_thermostat/const.py) | Dans `update_states`, retirer le `getattr` d’annulation et `_preserve_underlying_temperature_candidates`, y compris dans la surcharge proportionnelle. Retirer `_on_external_command_received` et `_external_command` sous leur forme actuelle ; si le contrat exige une notification de commande directe, la rendre générique à partir des entrées reconnues, sans réarmement codé dans le thermostat. Retirer la constante `COMMAND_CAUSE_UNDERLYING_TRACKING` du core, pas systématiquement tout paramètre de contexte utilisé par un hook public. | Calcul demandé/effectif, garde de verrouillage, protections, recalcul et événements, transition des modes, `_control_heating`, horodatage générique `last_change_time_from_vtherm` (diagnostic indépendant). |
| [`thermostat_climate_valve.py`](../../custom_components/versatile_thermostat/thermostat_climate_valve.py) | Branche de non-renvoi propre au suivi dans `_send_regulated_temperature`, réarmement spécifique dans `service_recalibrate_valves`, relais de `_external_command` et adaptation éventuelle de la signature de `underlying_changed`. | Le verrou et les garde-fous du recalibrage, l’OFF interne, le pilotage des `number` et la déduplication normale de l’envoi de consigne. Le mode HVAC demandé et le mode physique peuvent être différents. |
| [`feature_timed_preset_manager.py`](../../custom_components/versatile_thermostat/feature_timed_preset_manager.py) | `pause_expiration`, `resume_expiration`, `_expiration_paused` et leurs gardes n’ont que Follow comme consommateur actuel ; `cancel_without_revert` est aussi appelé uniquement par Follow dans le core. Supprimer ces points sous leur forme actuelle, sauf comportement distinct établi ou opération générique justifiée et testée. Retirer le relais de cause de la dérogation s’il n’est pas utilisé par le nouveau contrat. | Dérogation manuelle des commandes de VTherm, retour au preset d’origine, reprise d’un preset temporisé interrompu et protection contre un callback qui viserait une ancienne échéance. |
| Attributs et documentation | Enlever `follow_underlying_temp_change` et le bloc `underlying_temperature_tracking` de `vtherm_over_climate` comme diagnostics de la politique Follow. Mettre à jour la documentation des équipements, les références et les sommaires des cinq langues ; retirer les captures orphelines après vérification. Les notes techniques historiques n’ont pas à être réécrites. | Bloc `vtherm_over_climate`, `temp_synchronisation`, identifiants des sous-jacents, diagnostics de régulation, de ventilation et d’énergie. |

### Couplages à traiter avant de supprimer

- **Observation et référence d’envoi sont deux faits différents.** Actuellement, `mark_temperature_as_sent` enregistre une consigne *adoptée* comme si elle avait été envoyée. Cela évite de la renvoyer à la source tout en permettant de renvoyer l’ancien preset plus tard, y compris sur un VTherm à régulation de vanne. Le supprimer sans substitut peut soit renvoyer inutilement au TRV, soit empêcher le retour à l’ancienne consigne par déduplication. Ne pas modifier le cache d’envoi depuis le futur plugin pour reproduire cet effet.
- **Un contexte doit rester attaché à l’opération**, y compris lors de la réentrée via auto-start/stop et des envois différés qu’elle entraîne, notamment le renvoi de consigne TRVZB. Les hooks publics de `vtherm_api` documentent déjà `command_cause="underlying_tracking"` : retirer le branchement ne dispense pas de garder ou de faire évoluer ce contrat de façon compatible. À l’inverse, une régulation indépendante ne doit pas hériter du contexte ni du budget.
- **Le dashboard lit effectivement le bloc à retirer.** `vtherm_dashboard` le consomme via `frontend/src/native/widgets/runtime.ts`, pour `core_sync_temp.widget.sync` : dernière consigne envoyée, écart observé et alerte de suspension. Le parseur retourne `undefined` s’il manque ; cela ne préserve pas le diagnostic. Décider avec le dashboard de la source des données Follow et, si l’affichage de la dernière consigne est utile hors Follow, de sa source neutre. Ne pas maintenir un faux bloc de suivi dans le core pour garder le widget visible. `temp_synchronisation` est une entrée distincte.

## 3. Frontière API : le minimum à valider avant le retrait

Le minimum déclaré de `vtherm_api` et la version du checkout examiné sont `0.13.1`. La fabrique de gestionnaires externes et leur cycle de vie sont déjà disponibles. Le runtime expose notamment l’horloge, la consigne effective et les modes demandé, effectif et disponibles. `async_request_state_refresh` recalcule sans accepter de nouvelle demande. `InterfaceUnderlyingHvacModeHook` est une notification avant un envoi normal de mode, sans droit de veto ni couverture du chemin OFF d’inhibition ; `InterfaceSetpointModifier` transforme une consigne **sortante**. Aucun de ces points ne permet à lui seul de reproduire le suivi.

| Besoin confirmé pour la parité | Responsabilité générique envisageable côté core/API |
|---|---|
| Observer un changement d’un `climate` lié, sans confondre état restauré, disparition et transition réelle. | Notification optionnelle après la mise à jour des observations, ou lecture de faits publics et abonnement HA si les mêmes garanties sont démontrées. Exposer des données immuables : identité, ancienne/nouvelle observation, capacité et référence utiles ; jamais d’instance `UnderlyingClimate`. Préserver le périmètre et les gardes de démarrage et recalibrage. |
| Soumettre un mode ou une consigne manuelle, sans toucher `_state_manager` ni `_timed_preset_manager`. | Point d’entrée public pour une demande externe avec provenance et résultat de la demande, réutilisant le moteur d’état du core et la sémantique de dérogation. Ne pas utiliser un setter HA comme substitut avant d’avoir vérifié l’équivalence d’admission, de verrouillage, de dérogation, de réarmement et de propagation. |
| Invalider un candidat sans assimiler un changement d’action/ventilation à une intention ; gérer l’expiration concurrente. | Signal ou révision publique de l’intention et de l’état effectif, distinction entre commande directe, mise à jour interne et rapport matériel. Si la suspension de l’échéance est retenue pour la parité, il faut une coordination bornée, libérée à l’annulation ou au déchargement, sans recréer un chemin « candidat Follow » dans les presets. Vérifier la réentrance : la reprise d’une échéance peut modifier la demande avant la fin d’une adoption. |
| Distinguer une tentative réellement admise, une absence d’envoi et un envoi différé ; limiter seulement les commandes induites. | Réutiliser la chaîne de commandes du core et son contexte. Si la limite exacte est requise, une notification après coup ne suffit pas : la décision doit pouvoir intervenir avant l’envoi, après les gardes ordinaires, et couvrir les chemins différés. Côté core, exposer des faits ou un point de décision générique ; côté plugin, posséder la politique de budget, l’exclusion de la source quand elle est déjà alignée et la stratégie d’écho. Le chemin OFF d’inhibition doit être observable pour l’écho sans être bloqué par cette politique. |

**Recommandation :** préparer un contrat additif avec un gestionnaire factice avant de retirer Follow. Trois voies se distinguent :

1. **Écouter HA et appeler les services publics uniquement.** Peu de changements dans le core, mais aucune preuve de parité pour les commandes induites, le recalibrage, la pause de preset ou le cache d’envoi. À retenir uniquement si ces écarts sont explicitement acceptés.
2. **Ajouter quelques points publics génériques et supprimer toute la politique Follow du core.** Voie préférée si la parité est recherchée. Limiter le contrat aux comportements démontrés : pas de registre spécifique à Follow, de champ privé exposé, ni de politique anti-écho dans le core. Versionner le minimum de `vtherm_api` si nécessaire et laisser les plugins existants fonctionner sans adopter les capacités optionnelles.
3. **Garder un adaptateur Follow dans le core ou remplacer le manager par nom avec un fallback permanent.** Ne satisfait pas l’objectif. `vtherm_auto_start_stop` est utile comme référence de fabrique, de rattachement et de reprise d’identifiants, pas comme modèle de cohabitation définitive. `vtherm_pellet_stove` fournit un exemple de cycle de vie d’intégration autonome et d’enregistrement UI ; il ne valide pas les garanties nécessaires à ce flux inverse.

## 4. Données et ordre de retrait

Le risque de mise à jour ne concerne pas un champ de configuration : il concerne **l’état restauré du switch et l’identité HA**. L’ancien `unique_id` dépend du nom du device et le registre peut contenir un `entity_id` renommé ; ne pas reconstruire cet identifiant depuis le nom. La plateforme change avec le domaine du plugin : avoir le même suffixe ne suffit pas pour reprendre l’identité ni l’état restauré.

- **Avant de retirer le switch**, établir comment retrouver l’état ON/OFF et l’ID historique réel, y compris pour un switch renommé, désactivé ou dont l’état n’est pas disponible au moment de la mise à jour. Ne pas traiter « état inconnu » comme OFF. Utiliser les API de registre HA ; ne pas modifier les fichiers de stockage directement.
- **Ne pas supprimer l’ancien propriétaire avant d’avoir conservé ce qui est nécessaire à la reprise.** La reprise d’ID doit être idempotente et ne jamais prendre l’ID d’une autre entité. Vérifier les références d’automatisation et le rattachement au device. Le code `registry.py::prepare_entity_ids` d’auto-start/stop vérifie précisément l’ancien propriétaire, les conflits et le cas où le core n’a pas encore libéré l’ID ; son stockage de niveau via `ConfigEntry` ne se transpose pas à Follow.
- **Sans plugin**, VTherm doit démarrer et réguler normalement, sans adoption depuis l’équipement. Pour les utilisateurs qui avaient activé Follow, prévoir une transition détectable et récupérable (par exemple avertissement ou réparation avec instruction d’installation). Le mécanisme de découverte de l’état persistant, les cas où il manque, la reprise après installation tardive et le nettoyage du registre restent à valider.
- **Ordre recommandé :** figer les scénarios existants → valider le contrat générique avec un gestionnaire factice → rendre la reprise des réglages et des IDs possible et coordonner le dashboard → retirer la fonctionnalité, les diagnostics dédiés et les tests de politique du core. Ne pas livrer de configuration où core et plugin peuvent tous deux adopter le même événement ; ne pas pérenniser un fallback de transition.

## 5. Vérification du retrait

| À vérifier | Preuves de départ et critère de sortie |
|---|---|
| **Core seul, sans plugin** | Adapter [`tests/test_overclimate.py`](../../tests/test_overclimate.py) et [`tests/test_overclimate_valve.py`](../../tests/test_overclimate_valve.py) : une modification de mode ou de consigne sur le sous-jacent n’écrase ni la demande, ni le preset. Action HVAC, énergie, ventilation, indisponibilité, régulation PI et par vanne, recalibrage et renvoi TRV continuent de fonctionner. |
| **Mécanismes partagés** | Garder les tests des dérogations émises par le VTherm ([`tests/test_manual_override.py`](../../tests/test_manual_override.py)), des hooks/modificateurs ([`tests/test_underlying_hooks.py`](../../tests/test_underlying_hooks.py), [`tests/test_setpoint_modifier.py`](../../tests/test_setpoint_modifier.py)) et du recalibrage ([`tests/test_recalibrate_valves.py`](../../tests/test_recalibrate_valves.py)). Remplacer leurs assertions spécifiques à Follow par des assertions de contrat générique ou les transférer hors du core. |
| **Scénarios de parité à transmettre** | [`tests/test_issue_2159.py`](../../tests/test_issue_2159.py) et [`tests/test_issue_2159_additional.py`](../../tests/test_issue_2159_additional.py) couvrent modes, événements mixtes, budget, échecs et réentrance ; [`tests/test_issue_2185.py`](../../tests/test_issue_2185.py) couvre l’OFF et l’inhibition ; [`tests/test_resend_setpoint_after_adoption.py`](../../tests/test_resend_setpoint_after_adoption.py) couvre le retour à l’ancienne consigne. Ajouter à ce lot les cas Follow de `test_overclimate.py`, `test_overclimate_valve.py`, `test_manual_override.py` et [`tests/test_bugs.py`](../../tests/test_bugs.py). Distinguer les scénarios produit des tests qui figent un détail privé. |
| **Nettoyage des tests mixtes** | [`tests/test_multiple_switch.py`](../../tests/test_multiple_switch.py) active aussi Follow dans des scénarios qui testent les modes et sorties en configuration mixte ; retirer ou isoler la dépendance sans perdre ces régressions. Les assertions sur le budget du recalibrage et sur la cause exacte des hooks ne doivent pas survivre en tant que tests de Follow dans le core. |
| **API et mise à jour** | Gestionnaire factice : provenance, commandes différées, protections prioritaires, cycle de vie sans fuite et plugins existants inchangés. Migration : switch ON/OFF, ID personnalisé, absence/arrivée tardive du plugin, conflit d’ID, redémarrage/reload et deuxième passage. Vérifier le dashboard avec et sans données de suivi. |
| **Contrôle statique final** | Dans le code d’exécution du core, aucune branche `follow_underlying`, aucun candidat ni budget, aucun `COMMAND_CAUSE_UNDERLYING_TRACKING`, aucun appel privé de suivi et aucun placeholder orphelin. Les seules mentions résiduelles admissibles sont la documentation utilisateur, une transition bornée et les références historiques. Le résultat doit réduire le code des modules volumineux, pas seulement répartir la même complexité entre eux. |

Cette étude repose sur la lecture des sources et des assertions existantes, pas sur une exécution des tests. Les décisions restant à prendre sont **le niveau exact de parité aux frontières d’envoi et d’expiration**, **la reprise sûre de l’interrupteur** et **la destination des diagnostics du dashboard**. Ces décisions conditionnent le retrait ; le développement du plugin n’est pas couvert ici.
