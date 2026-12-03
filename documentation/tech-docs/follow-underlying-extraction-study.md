# Étude d’extraction — Follow underlying temp changes

## Conclusion

**Follow est sorti du core sans changer le comportement observable.** Le core ne connaît plus les règles du suivi : ni activation, ni candidats, ni attribution des échos, ni délai après OFF, ni budget, ni diagnostics. Il expose à la place des contrats génériques qui laissent un gestionnaire externe observer les équipements, formuler une **demande adressée à VTherm** et compter les commandes qu’il induit. Le core reste propriétaire du calcul de l’état effectif, des protections et de l’envoi aux équipements. La politique vit dans l’intégration `vtherm_follow_device_changes`.

L’étude porte sur le retrait effectué et sur la frontière conservée. Le retrait du code, des traductions, de la documentation et des tests de politique est livré tel que décrit ci-dessous. Le plugin lui-même est développé dans son propre dépôt et n’est décrit ici que par ce que le core lui doit.

## 1. Ce que fait le suivi, désormais dans le plugin

Le nom du switch est trompeur : **il active à la fois l’adoption de consignes et celle de modes HVAC**. Il n’est plus créé par le core. Le plugin le crée pour chaque thermostat `thermostat_over_climate` éligible, y compris lorsque ce thermostat régule par vanne : la régulation de vanne est un mode de régulation de `over_climate`, pas un autre type de thermostat. Le switch est rattaché au device du thermostat, ne porte aucun réglage et sert de **garde** à la politique. Le passer à OFF arrête la politique et abandonne une décision en cours, sans toucher à la configuration enregistrée. Il est désactivé par défaut. Son état est restauré au démarrage depuis les données d’état complémentaires, avec repli successif sur un amorçage programmatique, le dernier état connu, puis `False`. Les candidats et le budget ne sont pas restaurés. L’identifiant historique du switch est repris pour que les utilisateurs existants retrouvent le même réglage.

### Du sous-jacent au callback du thermostat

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

### Entre le core et le plugin : observation, demande et compte-rendu

Le second diagramme part d’un rapport d’état utilisable qui a passé le premier filtre. Un même rapport peut contenir un changement de mode **et** une nouvelle consigne : il produit alors une observation par attribut. Le core ne décide plus rien à partir de ces observations ; il les notifie et applique ce que le plugin lui demande.

```mermaid
sequenceDiagram
    participant HA as Home Assistant
    participant UC as UnderlyingClimate
    participant VT as ThermostatClimate
    participant Plugin as Gestionnaire externe
    participant Timer as Minuterie HA
    participant Core as update_states / régulation

    UC->>VT: underlying_changed : écarts filtrés et états ancien/nouveau
    Note over VT: Core : traite les changements d'action HVAC, d'énergie et de ventilation
    VT->>VT: Met à jour le cache des observations
    VT->>Plugin: async_on_underlying_observed, une observation par attribut
    Note over Plugin: Toutes les règles de la politique vivent ici
    alt Le plugin retient un mode HVAC
        Plugin->>VT: Demande externe de mode
        VT->>Core: Applique la demande avec les protections du core
    else Aucun mode retenu, y compris suivi désactivé
        opt Traitement commun à publier
            VT->>Core: Actualise l'état sans adopter de mode
        end
    end
    opt Le plugin retient une nouvelle consigne admissible
        Plugin->>Timer: Enregistre le candidat et arme le délai de 5 s
        Timer-->>Plugin: À l'échéance, relance la vérification
        Plugin->>HA: Relit la consigne observée
        alt Candidat toujours valide
            Plugin->>VT: Demande externe de consigne, en geste manuel
            VT->>Core: Applique la consigne et le preset ou la dérogation
        else Candidat devenu obsolète
            Plugin->>Plugin: Annule le candidat sans adopter la consigne
        end
    end

    Note over UC,Core: Chaque application de demande recalcule l'état effectif avec les protections du core
    opt Si une commande climate induite est nécessaire et autorisée
        Core->>UC: Demande l'envoi du mode ou de la consigne
        UC->>HA: Appelle le service climate
        Core->>Plugin: async_on_underlying_command_sent, origine et résultat
        HA-->>UC: Un éventuel écho revient par le circuit de remontée
    end
```

Le bloc final illustre les sorties possibles **pendant** l’application d’une demande, pas une étape qui attend systématiquement les 5 secondes du délai par défaut du plugin. Un nouveau retour de l’équipement est un événement distinct, pas un accusé de réception du service. Les écritures `number` de régulation directe ne sont pas représentées.

### Les règles qu’il ne faut pas perdre de vue

| Sujet | Comportement à préserver dans le plugin |
|---|---|
| **Mode HVAC** | Transition réelle entre deux états connus du même équipement, et mode proposé par VTherm. Le test porte sur les états livrés, pas sur le seul `new_hvac_mode` filtré. Un retour égal au mode **effectif** ou déjà **demandé** n’est pas une nouvelle intention. Avec plusieurs équipements, les autres doivent être alignés sur le mode effectif VTherm. Un OFF effectif imposé par une protection ne doit pas écraser une demande HEAT. |
| **Consigne** | Le callback amont compare les anciennes et nouvelles consignes et écarte les valeurs hors des bornes VTherm. Le candidat doit être numérique et fini. Sans référence d’envoi, un changement distinct est admissible dès le démarrage, contrairement à un simple état restauré. Avec une référence, égalité et écart inférieur ou égal au pas sont respectivement un écho possible et une valeur ambiguë ; à défaut de pas du sous-jacent, le pas VTherm est utilisé. |
| **Délai et concurrence** | Candidat par sous-jacent, stabilisation de **5 s** par défaut, sans prolongation par un doublon. Une version et un instantané des états demandé/effectif (mode, cible et preset) empêchent une adoption obsolète. La valeur HA et la référence d’envoi sont revérifiées. Un candidat plus récent peut primer même s’il vient d’un autre équipement. Dans un événement mixte, le mode est traité avant le démarrage du délai de consigne ; action et ventilation restent traitées même si le mode est refusé. |
| **Commande OFF** | Un changement de consigne signalé jusqu’à **15 s** par défaut après un ordre OFF de VTherm est écarté ; une consigne de veille du TRV peut être remontée avant, avec ou après le retour de mode OFF. Le marquage intervient avant l’appel HA, et `async_inhibition_stop` marque aussi l’OFF. Une commande de mode autre que OFF efface ce repère sur le chemin normal. L’état OFF à lui seul n’interdit pas une consigne manuelle. |
| **Preset et dérogation** | Pendant le délai d’un candidat, le plugin suspend le traitement de l’expiration du preset temporisé, sans repousser sa date de fin. Si le candidat est abandonné, l’expiration est réarmée ou déclenchée si elle est échue. La consigne adoptée se comporte comme un geste manuel : dérogation avec retour au preset précédent si applicable, sinon `NONE` et annulation du preset temporisé sans restaurer son ancienne demande. Une consigne adoptée sous OFF ne rallume pas VTherm. |
| **Boucles et budget** | Budget unique de **3 unités par VTherm** par défaut, partagé entre mutations effectivement adoptées et tentatives sortantes `climate` marquées comme induites par le plugin. Une tentative compte avant le retour de l’appel HA ; une commande écartée en amont ne consomme pas. La troisième tentative autorisée part ; si la troisième unité est une adoption, elle reste acquise mais les envois induits suivants sont refusés. Les écritures `number` de régulation directe des vannes ne sont pas débitées. Les commandes ordinaires de VTherm ne sont pas plafonnées. |
| **Réarmement et extinction** | Les points qui appellent `_on_external_command_received` réarment et invalident les candidats ; ni les cycles ordinaires ni le temps écoulé ne le font. La désactivation du suivi annule les candidats, mais ne remet pas elle-même le compteur à zéro. Suppression/indisponibilité du sous-jacent, déchargement, changement d’intention et suspension peuvent invalider les candidats. Un rapport sans changement de demande ne doit pas annuler un candidat par effet de bord. |

Les trois durées ci-dessus sont des valeurs par défaut du plugin, réglables par configuration : le délai de stabilisation d’un candidat, la fenêtre après un ordre OFF et le budget d’unités par thermostat. Le core ne les connaît pas.

Deux précisions pour les tests de parité : une consigne déjà égale à la demande peut encore avoir les effets manuels sur le preset **sans** débiter une adoption ; et les points de réarmement doivent être relevés dans le code, pas déduits de la documentation utilisateur. Par exemple, le recalibrage réarme à son entrée mais pas lors de son OFF interne ; les surcharges ventilation et humidité de `ThermostatClimate` ne passent pas par les méthodes de base qui appellent le hook. Le filtrage reste une heuristique : il ne prouve pas qu’une valeur vient d’un geste physique.

## 2. Inventaire de ce qui a été retiré du core

Le tableau ci-dessous décrit **l’état livré**. « Retiré » ne signifie pas « déplacé tel quel » : les dépendances privées et les contournements du chemin nominal ont disparu, sans reparaître côté plugin. Chaque ligne indique ce qui a été supprimé et ce qui a été conservé dans le core pour les autres consommateurs.

| Emplacement | Retiré du core | Conservé dans le core |
|---|---|---|
| [`switch.py`](../../custom_components/versatile_thermostat/switch.py) | `FollowUnderlyingTemperatureChange`, sa création, son lien au setter du climate et son `RestoreEntity` propre. | La plateforme `switch` et `AutoStartStopEnable`, qui garde son consommateur. |
| [`config_flow.py`](../../custom_components/versatile_thermostat/config_flow.py), [`translations/`](../../custom_components/versatile_thermostat/translations/) | `FOLLOW_UNDERLYING_NOTE`, `FOLLOW_UNDERLYING_NOTE_PLACEHOLDER`, les deux initialisations de placeholders, le calcul dans `async_step_type` et les occurrences `{follow_underlying_note}` dans les descriptions `type` du config flow et des options pour les 13 locales. | Les formulaires eux-mêmes, leurs autres placeholders et les options de régulation. Rien n’a été retiré du schéma `ConfigEntry` au titre de l’activation Follow. |
| [`thermostat_climate.py`](../../custom_components/versatile_thermostat/thermostat_climate.py) — état, événements, cycle de vie | `_follow_underlying_temp_change`, setter et propriété ; dictionnaires d’observation/statut/candidats et version ; bloc d’adoption HVAC ; `_adopt_underlying_value`, `_underlying_temperature_step`, `_consider_underlying_temperature_candidate`, annulations et instantanés ; budget, réarmement, raison de suspension ; override de `remove_thermostat` dédié au nettoyage des candidats ; mise à jour des diagnostics Follow. | Initialisation et disparition des équipements, `hvac_action`, énergie et puissance du cycle, ventilation, publication de l’état et de la disponibilité. `underlying_changed` reste le point d’entrée de l’observation, sans branche d’adoption. |
| [`thermostat_climate.py`](../../custom_components/versatile_thermostat/thermostat_climate.py) — sortie | Les tests de `COMMAND_CAUSE_UNDERLYING_TRACKING` dans `_adjust_regulated_temperature`, `_before_underlying_hvac_mode_change` et les deux boucles de `_send_regulated_temperature`. | Les modificateurs de consigne et le pré-envoi normal avant un démarrage, PI, arrondi, bornage, offset, seuils et délais de régulation. Le contexte `command_cause` est conservé de bout en bout et reste alimenté par les entrées reconnues, dont la réentrée auto-start/stop et les envois différés. Hors HEAT/COOL, VTherm peut envoyer la consigne brute : ce comportement ne relève pas du suivi. |
| [`underlyings.py`](../../custom_components/versatile_thermostat/underlyings.py) — entrée | L’appel privé d’annulation de candidat à `new_state is None` et ce qui, dans `new_target_temp`, ne servait qu’à l’adoption ou à ses diagnostics. | `UnderlyingStateManager`, état observé des équipements, initialisation, disponibilités et traitement des changements d’action ou de ventilation. Le getter `underlying_target_temperature` garde ses usages indépendants, notamment la resynchronisation après inhibition. |
| [`underlyings.py`](../../custom_components/versatile_thermostat/underlyings.py) — sortie | Le contrôle et le débit du budget dans `set_hvac_mode` et `set_temperature` ; `off_settle_delay_sec`, `sent_off_recently` et leurs écritures dans les chemins normal et inhibition. | L’inhibition et la puissance, les appels et conversions HA, le contrôle d’initialisation, le cache `last_sent_temperature` utilisé par les voies normales, l’annulation des commandes différées et le renvoi après passage HEAT/COOL (Sonoff TRVZB). Deux faits publics sont conservés : `last_off_sent_at`, que lit le contrat d’observation, et `mark_temperature_as_sent`, dont l’équivalent public est `echo_of_device_state`. **Le délai après OFF de la politique et le renvoi après démarrage sont deux mécanismes distincts.** |
| [`base_thermostat.py`](../../custom_components/versatile_thermostat/base_thermostat.py), [`thermostat_prop.py`](../../custom_components/versatile_thermostat/thermostat_prop.py) et [`const.py`](../../custom_components/versatile_thermostat/const.py) | Dans `update_states`, le `getattr` d’annulation et `_preserve_underlying_temperature_candidates`, y compris dans la surcharge proportionnelle. La constante `COMMAND_CAUSE_UNDERLYING_TRACKING`. | `_on_external_command_received`, la notification de commande directe et le relais `_external_command` : ce sont les entrées génériques du contrat de commande externe, sans réarmement codé dans le thermostat. Calcul demandé/effectif, garde de verrouillage, protections, recalcul et événements, transition des modes, `_control_heating`, horodatage générique `last_change_time_from_vtherm` (diagnostic indépendant). |
| [`thermostat_climate_valve.py`](../../custom_components/versatile_thermostat/thermostat_climate_valve.py) | La branche de non-renvoi propre au suivi dans `_send_regulated_temperature` et le réarmement spécifique dans `service_recalibrate_valves`. Le relais `_external_command` et la signature de `underlying_changed` restent inchangés. | Le verrou et les garde-fous du recalibrage, l’OFF interne, le pilotage des `number` et la déduplication normale de l’envoi de consigne. Le mode HVAC demandé et le mode physique peuvent être différents. |
| [`feature_timed_preset_manager.py`](../../custom_components/versatile_thermostat/feature_timed_preset_manager.py) | Le couplage qui faisait dépendre la politique de suspension d’échéance du suivi. | `pause_expiration`, `resume_expiration`, `_expiration_paused` et leurs gardes, `cancel_without_revert`, `capture_runtime_state` et `restore_runtime_state` : la commande externe les utilise. La suspension bornée passe par le contrat générique `async_hold_preset_expiration` / `async_release_preset_expiration`, que le plugin appelle. Dérogation manuelle des commandes de VTherm, retour au preset d’origine, reprise d’un preset temporisé interrompu et protection contre un callback qui viserait une ancienne échéance. |
| Attributs et documentation | `follow_underlying_temp_change` et le bloc `underlying_temperature_tracking` de `vtherm_over_climate`, comme diagnostics de la politique de suivi. Les sections Follow des cinq langues, les références, les sommaires et les captures devenues orphelines. | Le bloc `vtherm_over_climate`, `temp_synchronisation`, les identifiants des sous-jacents, les diagnostics de régulation, de ventilation et d’énergie. Les notes techniques historiques ne sont pas réécrites. |

### Couplages traités pendant le retrait

- **Observation et référence d’envoi sont deux faits différents.** `mark_temperature_as_sent` enregistrait une consigne *adoptée* comme si elle avait été envoyée, ce qui évitait de la renvoyer à la source tout en permettant de renvoyer l’ancien preset plus tard, y compris sur un VTherm à régulation de vanne. Le retrait n’a pas supprimé ce fait : il est devenu un contrat. `echo_of_device_state` permet à une demande externe de déclarer qu’une consigne observée sur l’équipement ne vient pas d’elle, sans que le plugin n’écrive jamais le cache d’envoi lui-même. `mark_temperature_as_sent` reste privé au core et inchangé pour les voies normales.
- **Un contexte doit rester attaché à l’opération**, y compris lors de la réentrée via auto-start/stop et des envois différés qu’elle entraîne, notamment le renvoi de consigne TRVZB. Les hooks publics de `vtherm_api` documentent `command_cause="underlying_tracking"` : le branchement a été retiré, pas le contrat. Le contexte traverse toujours la chaîne de commandes, la dérogation et les replanifications. À l’inverse, une régulation indépendante n’hérite ni du contexte ni du budget, qui n’existe plus dans le core.
- **Le dashboard lit effectivement le bloc retiré.** `vtherm_dashboard` le consomme via `frontend/src/native/widgets/runtime.ts`, pour `core_sync_temp.widget.sync` : dernière consigne envoyée, écart observé et alerte de suspension. Le parseur retourne `undefined` s’il manque ; cela ne préserve pas le diagnostic. Décider avec le dashboard de la source des données de suivi et, si l’affichage de la dernière consigne est utile hors suivi, de sa source neutre. Ne pas maintenir un faux bloc de suivi dans le core pour garder le widget visible. `temp_synchronisation` est une entrée distincte.

## 3. Frontière API : le contrat retenu

Le minimum déclaré de `vtherm_api` est `0.14.1` et les contrats utilisés ci-dessous sont disponibles à ce niveau. Toute la politique a été remplacée par trois contrats génériques, documentés dans les docstrings publiques du paquet :

- **Observation.** [`underlying_observation.py`](../../custom_components/vtherm_api/src/vtherm_api/underlying_observation.py) notifie une observation par attribut, après que le core a mis à jour son cache. Le contrat fixe les garanties : aucune instance d’équipement ne traverse la frontière, aucun appel pour un état initialisé ou restauré, `REMOVED` et la disponibilité toujours émis, valeurs relevées avant le filtrage du core et révision de l’intention à chaque changement. La même garde `is_configured` s’applique, donc un plugin non configuré ne reçoit rien.
- **Demande.** [`external_demand.py`](../../custom_components/vtherm_api/src/vtherm_api/external_demand.py) ouvre un point d’entrée qui réutilise le moteur d’état du core, ses protections, son verrouillage et son délestage, avec une sémantique de geste manuel, une provenance qui devient le `command_cause`, une révision attendue qui peut rendre la demande périmée et un résultat atomique appliqué ou inchangé. Une demande externe n’éteint jamais le thermostat d’elle-même. `underlying_tracking` reste une provenance valide, et `echo_of_device_state` permet de déclarer qu’une consigne observée ne vient pas de la demande, sans écrire le cache d’envoi du core.
- **Compte-rendu.** Le même module expose une notification après tentative qui distingue une tentative admise, une absence d’envoi et un envoi différé, porte la provenance et le résultat, et ne bloque jamais la commande si le hook échoue.

La suspension bornée d’une échéance de preset passe par `InterfacePresetExpirationHold` dans [`timed_preset.py`](../../custom_components/vtherm_api/src/vtherm_api/timed_preset.py) : le plugin demande une suspension avec une durée maximale et reçoit un jeton qu’il relâche. Le core garde la minuterie, la borne et la libération au déchargement ; le plugin décide seulement quand suspendre et quand relâcher.

| Besoin confirmé pour la parité | Contrat livré |
|---|---|
| Observer un changement d’un `climate` lié, sans confondre état restauré, disparition et transition réelle. | Hook d’observation après mise à jour du cache, avec observations immuables et révision. Le périmètre et les gardes de démarrage et de recalibrage sont préservés. |
| Soumettre un mode ou une consigne manuelle, sans toucher `_state_manager` ni `_timed_preset_manager`. | Demande externe avec provenance, révision attendue et résultat, réutilisant l’admission, le verrouillage, la dérogation et le réarmement du core. |
| Invalider un candidat sans assimiler un changement d’action ou de ventilation à une intention ; gérer l’expiration concurrente. | Le candidat vit entièrement dans le plugin ; la suspension d’échéance passe par le contrat borné de preset, libéré à l’annulation ou au déchargement. Aucun chemin propre au suivi n’a été ajouté aux presets. |
| Distinguer une tentative réellement admise, une absence d’envoi et un envoi différé ; limiter seulement les commandes induites. | Notification après tentative avec provenance, statut et caractère différé. Le budget et l’exclusion de la source quand elle est déjà alignée restent dans le plugin. |

La troisième voie envisagée, un adaptateur résiduel dans le core ou un remplacement par nom avec repli permanent, n’a pas été retenue : elle ne réduit pas le code et laisse deux propriétaires possibles pour le même événement. Le contrat additif avec un plugin factice a été préféré, puis les tests de contrat générique l’ont figé.

## 4. Données et reprise de l’interrupteur

Le risque de mise à jour ne concernait pas un champ de configuration mais **l’état restauré du switch et l’identité HA**. L’ancien `unique_id` dépend du nom du device et le registre peut contenir un `entity_id` renommé : l’identifiant n’est pas reconstruit depuis le nom. Le suffixe historique seul ne suffit pas non plus, puisque la plateforme change avec le domaine du plugin.

Le plugin reprend l’identité en lecture seule et décide avant de modifier quoi que ce soit :

- il recherche l’entité historique parmi les entrées **vivantes et supprimées** du device du thermostat, par suffixe d’identifiant unique, puis vérifie que le propriétaire appartient bien à la plateforme `switch` du domaine Versatile Thermostat ;
- il calcule les identifiants définitifs et les conflits avant toute écriture, de sorte qu’un refus ou un report laisse le registre exactement dans son état antérieur ;
- l’état est restauré depuis les données d’état complémentaires, avec repli successif sur un amorçage programmatique, le dernier état connu, puis `False`. Un état inconnu n’est jamais traité comme OFF. Les candidats et le budget ne sont pas restaurés ;
- la reprise est idempotente et ne prend jamais l’identifiant d’une autre entité.

**Sans plugin**, le core démarre et régule normalement, sans adoption depuis l’équipement. Un utilisateur qui avait activé le suivi retrouve un thermostat inchangé ; aucune configuration n’est perdue, puisque le switch ne portait aucun réglage. Aucune configuration ne permet au core et au plugin d’adopter tous deux le même événement : le core n’a plus de politique, il n’y a donc pas de repli de transition à pérenniser.

## 5. Vérification du retrait

| Vérification | Résultat livré |
|---|---|
| **Core seul, sans plugin** | [`tests/test_overclimate.py`](../../tests/test_overclimate.py) et [`tests/test_overclimate_valve.py`](../../tests/test_overclimate_valve.py) ont été adaptés : une modification de mode ou de consigne sur le sous-jacent n’écrase ni la demande, ni le preset. Action HVAC, énergie, ventilation, indisponibilité, régulation PI et par vanne, recalibrage et renvoi TRV continuent d’être couverts. |
| **Mécanismes partagés** | Les dérogations émises par le VTherm, les hooks et modificateurs, le recalibrage et les contrats d’exécution externes gardent leurs tests, dont [`tests/test_external_runtime_contracts.py`](../../tests/test_external_runtime_contracts.py) qui couvre les contrats d’observation, de demande et de suspension d’échéance. Les assertions propres au suivi ont été retirées, pas converties en assertions de contrat approximatives. Un scénario de renvoi de consigne par vanne, qui ne dépendait pas du suivi, a été déplacé dans le fichier de tests correspondant. |
| **Tests de politique supprimés** | Douze fichiers de tests ont changé. Quatre fichiers dédiés à la politique ont été supprimés intégralement, soit 1 334 lignes, et huit fichiers mixtes ont été élagués de leurs seuls scénarios de suivi, soit 1 245 lignes retirées pour 34 ajoutées. Aucun scénario de régulation, de dérogation ou de recalibrage n’a été perdu au passage. |
| **Reprise de l’interrupteur** | Assurée côté plugin par la recherche dans le registre, la vérification du propriétaire historique et le calcul préalable des conflits décrits en section 4. |
| **Contrôle statique final** | Dans le code d’exécution du core, plus aucune branche de suivi, plus de candidat, plus de budget, plus de provenance dédiée, plus d’appel privé de suivi et plus de placeholder orphelin. Les seules mentions résiduelles sont la documentation utilisateur, qui renvoie au plugin, et les notes techniques historiques. Les modules volumineux ont diminué : 21 fichiers modifiés dans l’intégration, dont 8 modules Python et 13 fichiers de traduction, pour 35 lignes ajoutées et 571 retirées. |
| **Suite complète** | Deux exécutions complètes consécutives ont donné le même résultat, 1 634 tests réussis et 19 ignorés, contre 1 722 et 20 avant le retrait. La différence correspond exactement aux tests supprimés. |

Cette étude repose désormais sur le code livré et sur deux exécutions complètes de la suite, pas seulement sur une lecture. Trois décisions restent ouvertes et n’empêchent pas le retrait : le niveau exact de parité aux frontières d’envoi et d’expiration, la reprise sûre de l’interrupteur pour des cas de registre dégradés, et la destination des diagnostics du dashboard. Le développement du plugin n’est pas couvert ici.
