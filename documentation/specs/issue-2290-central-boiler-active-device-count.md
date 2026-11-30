# Issue #2290 — Compteur d'appareils actifs de la chaudière centrale après initialisation d'un VTherm / Central boiler active-device counter after VTherm initialisation

## Métadonnées

| Champ             | Valeur                                                                                                                                                                                                                                                                                                                                                                                                                  |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Nom               | Compteur d'appareils actifs de la chaudière centrale après initialisation des sous-jacents / Central boiler active-device counter after underlying initialisation                                                                                                                                                                                                                                                       |
| Issue             | [#2290 — Central boiler: active-device counter stays at 0 after HA restart when underlyings report heating during VTherm initialisation](https://github.com/jmcollin78/versatile_thermostat/issues/2290)                                                                                                                                                                                                                |
| Version           | 1.0                                                                                                                                                                                                                                                                                                                                                                                                                     |
| Statut            | Proposée ; périmètre et constats issus du rapport de revue validé par le mainteneur. Les décisions de conception D-01/D-02 demandent une validation explicite avant développement                                                                                                                                                                                                                                       |
| Date              | 2026-11-30                                                                                                                                                                                                                                                                                                                                                                                                              |
| Propriétaire      | Projet Versatile Thermostat                                                                                                                                                                                                                                                                                                                                                                                             |
| Sources analysées | [Revue de l'issue #2290](../tech-docs/issue-2290-review.md), `underlyings.py`, `base_thermostat.py`, `sensor.py`, `feature_central_boiler_manager.py`, `thermostat_valve.py`, `thermostat_climate.py`, `thermostat_climate_valve.py`, `vtherm_central_api.py`, `documentation/tech-docs/central-boiler.md`, `tests/test_central_boiler_startup.py`, `tests/test_central_boiler.py`, `tests/test_check_initial_state.py` |

Nature des preuves : analyse statique du code et lecture des tests existants. Aucune reproduction n'a été exécutée, aucune instance Home Assistant n'a été inspectée, aucun journal complet de l'installation rapportée n'est disponible.

---

# Français : spécification fonctionnelle et conception

## 1. Contexte et objectifs

La fonctionnalité « chaudière centrale » agrège la demande de plusieurs VTherm et décide de l'activation d'une chaudière selon deux seuils : un nombre d'appareils actifs et une puissance totale active. Le nombre d'appareils actifs est publié par un capteur dédié ; sa valeur alimente la décision d'activation.

Scénario traité : après un redémarrage de Home Assistant, le capteur du nombre d'appareils actifs est calculé une première fois alors que les appareils sous-jacents (vannes thermostatiques, thermostats, interrupteurs) n'ont pas encore publié d'état exploitable ; il vaut alors `0`. Lorsqu'un appareil sous-jacent publie ensuite un état `heating` pendant la phase d'initialisation d'un VTherm, le VTherm comme le capteur de puissance totale se mettent à jour, mais le compteur d'appareils actifs reste à `0`. La chaudière reste éteinte alors que des pièces demandent du chauffage, jusqu'à un événement ultérieur non borné (dans le relevé de l'issue : un prochain changement d'attribut quinze minutes plus tard).

Objectifs de la spécification :

1. décrire le comportement attendu du compteur d'appareils actifs et de la décision de chaudière pendant et après l'initialisation des VTherm ;
2. garantir qu'un état de sous-jacent exploitable, connu avant la fin de l'initialisation du VTherm, est pris en compte sans intervention de l'utilisateur ;
3. préserver strictement les comportements existants hors du défaut : calcul de la puissance, garde de démarrage, décision de chaudière, seuils, temporisation d'activation, veille des VTherm à vanne.

Le périmètre est interne au cœur : aucun contrat de plugin, aucune nouvelle entité, aucun nouveau service.

## 2. Acteurs et cas d'utilisation

| Acteur                                        | Responsabilités et attentes                                                                                                                                                                      |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Utilisateur                                   | Attend que la chaudière s'active dès que les pièces demandent du chauffage après un redémarrage, sans action manuelle.                                                                           |
| Home Assistant                                | Démarre les entités dans un ordre non garanti et publie les états des appareils avec un délai variable ; il exécute la boucle d'événements dans laquelle toute recalcul doit rester peu coûteux. |
| VTherm (`BaseThermostat` et ses sous-classes) | Termine son initialisation quand tous ses sous-jacents sont connus, puis notifie ce point d'achèvement ; expose la liste des appareils actifs de ses sous-jacents.                               |
| Sous-jacent (`UnderlyingEntity`)              | Reçoit et mémorise l'état des entités pilotées ; détecte le moment où tous ses états sont exploitables.                                                                                          |
| Gestionnaire de chaudière centrale            | Détient les deux capteurs de demande, applique les seuils, temporise et commande la chaudière.                                                                                                   |
| Capteur du nombre d'appareils actifs          | Agrège la demande des VTherm utilisés par la chaudière et publie le compte.                                                                                                                      |
| Capteur de puissance totale active            | Agrège la puissance des VTherm utilisés par la chaudière ; hors périmètre de modification.                                                                                                       |

### UC-01 — Redémarrage avec états de sous-jacents tardifs

1. Home Assistant démarre ; les VTherm et leurs sous-jacents sont créés.
2. Le capteur du nombre d'appareils actifs est calculé une première fois ; les sous-jacents n'ont pas encore d'état exploitable, la valeur est `0`.
3. Un appareil sous-jacent publie un état `heating` pendant que le VTherm n'a pas terminé son initialisation.
4. Le VTherm termine l'initialisation de ses sous-jacents.
5. Le compteur d'appareils actifs est recalculé sur l'état connu ; la valeur reflète la demande réelle.
6. La décision de chaudière est réévaluée sur la nouvelle valeur ; sous réserve des seuils et de la temporisation configurée, la chaudière est activée.

### UC-02 — Rechargement d'une seule entrée de configuration

Un VTherm d'une entrée est rechargé ; il termine son initialisation ; si ce VTherm participe à la chaudière, le compteur est recalculé et la décision suit, sans attendre le rechargement complet des autres VTherms.

### UC-03 — VTherm non utilisé par la chaudière

Un VTherm termine son initialisation sans participer à la chaudière : aucun recalcul de compteur n'est déclenché par ce VTherm.

### UC-04 — Aucune chaudière centrale configurée

Aucun gestionnaire de chaudière n'est disponible : l'initialisation des VTherm se déroule sans recalcul de compteur et sans erreur.

### UC-05 — Changement d'état d'un VTherm déjà prêt

1. Les sous-jacents d'un VTherm participant sont initialisés ; le VTherm est prêt.
2. Un sous-jacent devient actif ou inactif et le VTherm écrit son état avec un `device_actives` modifié.
3. L'écoute du compteur détecte la modification de l'attribut et recalcule ; la valeur reflète la demande.
4. La décision de chaudière suit par l'écoute existante du gestionnaire.

### UC-06 — Retrait ou ajout d'un participant

1. La liste des VTherm participants change, par rechargement d'une entrée ou par changement de configuration.
2. L'écoute du compteur est réarmée sur la nouvelle liste.
3. Un participant change ensuite d'état ; le compteur ne compte que la liste courante.

## 3. Exigences fonctionnelles

| ID     | Exigence                                                                                                                                                                                                                                        |
| ------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| FR-001 | Le système doit recalculer le nombre d'appareils actifs de la chaudière lorsque un VTherm termine l'initialisation de ses sous-jacents.                                                                                                         |
| FR-002 | Le recalcul doit être déclenché pour tout VTherm participant à la chaudière centrale, quel que soit le type de sous-jacent : interrupteur, climat, vanne, régulation de vanne.                                                                  |
| FR-003 | Le recalcul doit survenir après que la valeur des appareils actifs du VTherm est exploitable, c'est-à-dire une fois le VTherm prêt.                                                                                                             |
| FR-004 | Après le recalcul, la décision de chaudière doit être réévaluée sans intervention de l'utilisateur, avec les seuils et la temporisation d'activation configurés.                                                                                |
| FR-005 | Le système doit produire la même valeur de compteur pour un même ensemble d'états de sous-jacents, quel que soit le nombre de notifications d'achèvement d'initialisation reçues par le VTherm.                                                 |
| FR-006 | Le recalcul doit rester borné : il ne doit provoquer ni boucle de recalcul, ni écoute non libérée, ni rafale non bornée de commandes vers la chaudière.                                                                                         |
| FR-007 | Le système doit conserver la sémantique du capteur du nombre d'appareils actifs : compte des appareils actifs et liste de leurs identifiants d'entité, sans changement d'unité ni de classe.                                                    |
| FR-008 | Le système doit conserver inchangé le capteur de puissance totale active, y compris son rafraîchissement sur changement d'état des VTherm.                                                                                                      |
| FR-009 | Le système doit conserver inchangé le comportement des VTherm qui ne participent pas à la chaudière centrale.                                                                                                                                   |
| FR-010 | Le système doit conserver inchangé le comportement d'initialisation en l'absence de gestionnaire de chaudière disponible.                                                                                                                       |
| FR-011 | Le système ne doit exposer ni nouvelle entité, ni nouveau service, ni nouvel attribut utilisateur au titre de ce comportement.                                                                                                                  |
| FR-012 | Le système doit couvrir le cas d'un VTherm à régulation de vanne, dont l'initialisation est notifiée plusieurs fois au cours du démarrage.                                                                                                      |
| FR-013 | Le système doit recalculer le compteur du nombre d'appareils actifs à chaque changement d'état d'un VTherm participant à la chaudière dont l'attribut `device_actives` est modifié, sans dépendre d'un point d'appel situé dans le sous-jacent. |
| FR-014 | Le système doit réarmer l'écoute du compteur sur la liste courante des VTherm participants à chaque rechargement de cette liste, sans jamais conserver une liste périmée, et libérer cette écoute à la suppression de l'entité.                 |

## 4. Règles métier

| ID     | Règle                                                                                                                                                                                                                                         |
| ------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| BR-001 | Un appareil sous-jacent est compté comme actif uniquement lorsque son état mémorisé permet de l'affirmer ; un état absent, `unknown` ou `unavailable` ne le rend pas actif.                                                                   |
| BR-002 | Le compteur est recalculé sur un événement de cycle de vie du VTherm, jamais sur une minuterie ni par interrogation périodique.                                                                                                               |
| BR-003 | Aucun recalcul n'est effectué avant que le VTherm soit prêt ; une notification d'achèvement reçue trop tôt est sans effet.                                                                                                                    |
| BR-004 | Le recalcul est idempotent : une répétition ne modifie pas la valeur publiée et ne provoque aucune commande supplémentaire vers la chaudière lorsque l'état de la chaudière est inchangé.                                                     |
| BR-005 | La garde de démarrage existante reste inchangée : tant que la demande n'est pas connue, aucune décision de chaudière n'est prise ; dès qu'elle est connue, une demande non nulle conduit à l'activation selon les seuils et la temporisation. |
| BR-006 | Le recalcul ne dépend d'aucune option utilisateur autre que l'appartenance du VTherm à la chaudière centrale.                                                                                                                                 |
| BR-007 | Le comportement de veille des VTherm à vanne, qui déclenche déjà un rafraîchissement de la demande à l'entrée et à la sortie de veille, reste inchangé.                                                                                       |
| BR-008 | Un compteur valant `0` pendant l'initialisation reste un état légitime tant que les sous-jacents ne sont pas connus ; la garantie porte sur la correction de la valeur après l'initialisation, pas sur l'absence de valeur intermédiaire.     |
| BR-009 | Le compteur et le capteur de puissance observent la même population, à savoir les entités VTherm participantes, et se réarment par le même chemin ; aucun des deux ne s'abonne directement aux entités sous-jacentes.                         |

## 5. Contraintes fonctionnelles

- **Performance** : le recalcul s'exécute dans la boucle d'événements de Home Assistant ; il doit rester un parcours en mémoire des sous-jacents déjà connus, sans accès bloquant ni attente réseau, et sans écriture d'état en boucle.
- **Compatibilité** : aucune rupture de contrat d'API interne existante, aucune migration de configuration, aucun changement de format persisté.
- **Disponibilité** : l'indisponibilité d'un sous-jacent ne doit ni bloquer l'initialisation du VTherm, ni empêcher le recalcul des autres VTherms.
- **Diagnostic** : les journaux existants du gestionnaire de chaudière et des sous-jacents restent la référence ; aucun nouveau niveau de gravité n'est requis par cette spécification.
- **Confidentialité et sécurité** : aucune donnée supplémentaire n'est collectée ; l'effet du défaut est une absence de chauffe, sans risque de surchauffe.
- **Expérience utilisateur** : l'utilisateur n'a aucune action à effectuer ; aucun service de rafraîchissement n'est nécessaire.

## 6. Critères d'acceptation

| ID     | Scénario                                                                                                                                                                                                       | Résultat attendu                                                                                                                                                                                             |
| ------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| AC-001 | Un VTherm participant à la chaudière termine son initialisation alors qu'un de ses sous-jacents est actif, après une première valeur de compteur à `0` (valeur intermédiaire admise par BR-008, non assertée). | Après l'achèvement de l'initialisation, le compteur vaut le nombre d'appareils actifs et la liste des identifiants correspond.                                                                               |
| AC-002 | Cas AC-001 avec un seuil d'appareils actifs à 1 et une temporisation d'activation nulle.                                                                                                                       | La chaudière est activée sans autre événement d'état de sous-jacent.                                                                                                                                         |
| AC-003 | Cas AC-001 avec une temporisation d'activation configurée et supérieure à zéro.                                                                                                                                | L'activation suit la temporisation existante ; une baisse de la demande pendant l'attente annule l'activation comme aujourd'hui.                                                                             |
| AC-004 | Un sous-jacent est actif mais le VTherm ne participe pas à la chaudière.                                                                                                                                       | Le compteur n'est pas recalculé par ce VTherm ; sa valeur reste celle produite par les VTherm participants.                                                                                                  |
| AC-005 | Aucune chaudière centrale n'est configurée.                                                                                                                                                                    | L'initialisation se déroule sans erreur et sans recalcul de compteur.                                                                                                                                        |
| AC-006 | Un VTherm à régulation de vanne termine son initialisation, avec plusieurs notifications d'achèvement.                                                                                                         | La valeur finale est correcte et identique à celle obtenue avec une notification unique ; aucune commande de chaudière n'est émise en plus de celle déjà justifiée par un changement d'état de la chaudière. |
| AC-007 | Un sous-jacent est `unknown` ou `unavailable` au moment du recalcul.                                                                                                                                           | Il n'est pas compté ; les autres appareils actifs le sont.                                                                                                                                                   |
| AC-008 | Le rechargement d'une seule entrée de configuration contient un VTherm participant à la chaudière.                                                                                                             | Après l'initialisation de ce VTherm, le compteur reflète sa demande sans attendre le rechargement des autres entrées.                                                                                        |
| AC-009 | Le capteur de puissance totale active et le compteur de comptage sont observés pendant le scénario AC-001.                                                                                                     | Le capteur de puissance conserve son comportement (mise à jour sur changement d'état du VTherm) et le compteur devient correct sans dépendre de lui.                                                         |
| AC-010 | Les tests existants de la chaudière centrale et de l'état initial sont exécutés.                                                                                                                               | Ils restent verts ; aucun comportement antérieur n'est modifié hors du scénario couvert.                                                                                                                     |
| AC-011 | Provoquer une notification d'achèvement alors que `is_ready` est faux (sous-jacents encore incomplets) et vérifier que le compteur conserve sa valeur et qu'aucune erreur n'est levée.                         |
| AC-012 | Un VTherm participant dont l'attribut `device_actives` change alors que ses sous-jacents sont déjà initialisés, sans achèvement d'initialisation.                                                              | Le compteur reflète le changement sans attendre un autre événement.                                                                                                                                          |
| AC-013 | La liste des VTherm participants change (rechargement d'une entrée, ajout ou retrait d'un participant) puis un participant change d'état.                                                                      | Le compteur ne prend en compte que la liste courante ; aucun VTherm retiré n'est compté et aucun participant ajouté n'est omis.                                                                              |
| AC-014 | L'entité du compteur est retirée de Home Assistant.                                                                                                                                                            | Aucune écoute ne subsiste et aucun recalcul n'est déclenché après le retrait.                                                                                                                                |
| AC-015 | Le scénario AC-001 est rejoué avec l'écoute du compteur active.                                                                                                                                                | Le compteur est correct, sans recalcul en boucle ni rafale de commandes vers la chaudière (FR-006, BR-004).                                                                                                  |

## 7. Conception proposée

Les décisions ci-dessous engagent le cœur uniquement. Le rapport de revue retient la variante **B** et mentionne **A** comme complément possible ; **C** et **D** y sont examinées puis écartées comme correctif principal.
- **D-08 (symétrie des capteurs — retenue)** — Rétablir pour le capteur du nombre d'appareils actifs une écoute des entités VTherm participantes, calquée sur celle du capteur de puissance, et non un abonnement aux entités sous-jacentes.
  - Portée : le compteur s'abonne aux entités VTherm de la liste courante et ne recalcule que si l'attribut `device_actives` d'un participant a changé ; le capteur de puissance conserve son filtre sur `power_manager.mean_cycle_power`.
  - Réarmement : l'écoute est reprise à chaque appel de `listen_vtherms_entities()`, donc à chaque `reload_central_boiler_entities_list()` et `reload_central_boiler_binary_listener()`, elle-même déclenchée par `init_vtherm_links()`. La liste n'est jamais conservée au-delà du réarmement.
  - Libération : l'écoute est libérée par le nettoyage déjà en place à la suppression de l'entité, sans réintroduire le rappel automatique qui avait causé le défaut antérieur de liste périmée.
  - Motif du choix de la population VTherm plutôt que des sous-jacents : les deux capteurs observent ainsi la même population et se réarment par le même chemin ; l'écoute des sous-jacents dépendait de la propriété des sous-jacents activables, modifiée depuis, et ne pouvait pas non plus voir un changement de `device_actives` sans événement de sous-jacent.
  - Coût : un événement d'état VTherm par cycle de thermostat, filtré par comparaison d'attribut, donc sans recalcul lorsque rien d'utile n'a changé ; aucun accès bloquant.
  - Cette décision ne remplace pas D-01 : l'écoute couvre les changements survenant une fois le VTherm prêt, D-01 couvre le premier état exploitable connu pendant l'initialisation.

- **D-01 (variante B — recommandée)** — Recalculer le compteur à la fin de `BaseThermostat.init_underlyings_completed()`, après les rafraîchissements d'états, le recalcul d'état et la sortie d'inhibition différée qui s'y trouvent déjà. Le recalcul est gardé par `is_used_by_central_boiler` et par la disponibilité du gestionnaire de chaudière et de son capteur de comptage. Le point d'appel reste unique et commun aux trois familles de VTherm (`over_switch`, `over_climate`, `over_valve`), ce qui supprime la dépendance à l'ordre des traitements dans le sous-jacent.
  - Motif : c'est le point où le VTherm est déclaré prêt et où `device_actives` lit un cache d'états exploitable ; il est atteint après la notification d'achèvement de chaque sous-jacent, y compris pour la régulation de vanne.
  - Coût : parcours en mémoire des sous-jacents du seul VTherm concerné, puis écriture de l'état du capteur, dont le changement d'état déclenche la décision de chaudière par l'écoute existante du gestionnaire. Le recalcul n'écrit aucun état de sous-jacent et ne rappelle pas `init_underlyings_completed` : il ne peut pas former de boucle.
- **D-02 (variante A — écartée)** — Recalculer également à la fin de la branche d'initialisation de `UnderlyingEntity._underlying_changed()`, avant sa sortie anticipée, avec les mêmes gardes.
  - Motif invoqué à l'examen : couvrir le cas où l'état valide arrive alors que le VTherm est déjà prêt.
  - Motif de l'abandon, vérifié dans le code : ce cas ne se produit pas. L'indicateur d'initialisation d'un sous-jacent n'est mis à `False` qu'à la construction (`underlyings.py` l. 119) et à `True` qu'une seule fois (l. 176), sans aucune remise à `False` hors recréation de l'entité. La branche d'initialisation ne s'exécute donc qu'une fois par sous-jacent, à l'instant où il vient d'être marqué initialisé. À cet instant, la disponibilité du VTherm exige la fin de son démarrage et l'initialisation de tous ses sous-jacents (`base_thermostat.py` l. 1051‑1055) : il ne peut pas être déjà prêt au sens de la notification, sauf s'il l'était déjà, auquel cas la notification est émise par la même transition. Un état qui arrive après que le VTherm est prêt emprunte le chemin nominal de `_underlying_changed()` (l. 186‑198), qui contient déjà le recalcul.
  - Conséquence : cette variante n'ajoute aucune couverture, duplique le point de déclenchement et maintient une connaissance de la chaudière dans le module des sous-jacents, à l'opposé de l'objectif de cœur allégé.
- **D-03 (périmètre du recalcul)** — Recalculer le seul capteur du nombre d'appareils actifs, puis laisser la décision suivre par l'écoute existante. La variante consistant à appeler l'opération de rafraîchissement globale du gestionnaire, qui recalcule aussi la puissance et la décision, est acceptable mais redondante pour la puissance, déjà tenue à jour par son propre abonnement.
- **D-04 (répétitions)** — Accepter plusieurs recalculs lorsqu'un VTherm notifie plusieurs fois l'achèvement de son initialisation (régulation de vanne). La valeur publiée est identique et la décision est idempotente ; aucune déduplication n'est introduite, faute de bénéfice mesurable.
- **D-05 (écoute des sous-jacents)** — Ne pas réactiver l'abonnement du capteur de comptage aux entités sous-jacentes, retiré par une correction antérieure pour un motif de fiabilité de la liste des VTherm. Cette réactivation reste une décision de conception distincte, hors de ce lot.
- **D-06 (garde de démarrage)** — Ne pas modifier la condition qui autorise la décision de chaudière ni ses capteurs : le correctif porte sur la valeur du compteur, pas sur la garde.
- **D-07 (documentation technique)** — Mettre à jour le document technique de la chaudière centrale pour décrire le point de déclenchement retenu, afin que la description du flux d'initialisation reste exacte.

## 8. Tests attendus

- **AC-001/AC-002/AC-003** : test de non-régression reproduisant le scénario du rapport avec un VTherm participant à la chaudière et un sous-jacent public un état actif pendant l'initialisation ; vérifier compteur, liste d'identifiants, décision, temporisation. Le test doit échouer sans le correctif.
- **AC-004/AC-005** : vérifier l'absence de recalcul et l'absence d'erreur lorsque le VTherm ne participe pas à la chaudière ou qu'aucun gestionnaire n'existe.
- **AC-006** : couvrir un VTherm à régulation de vanne et des notifications d'achèvement répétées ; vérifier la valeur finale et l'absence de commandes redondantes injustifiées.
- **AC-007** : couvrir les états `unknown` et `unavailable` au moment du recalcul.
- **AC-008** : couvrir le rechargement d'une seule entrée.
- **AC-009** : vérifier que le capteur de puissance conserve son comportement et que le compteur ne dépend pas de son rafraîchissement.
- **AC-010** : exécuter les suites existantes de la chaudière centrale et de l'état initial ; les tests simulés par capteurs imposés ne suffisent pas à prouver la chaîne sous-jacent → VTherm → compteur et doivent être complétés par le scénario AC-001.
- **AC-011**: provoquer une notification d'achèvement alors que `is_ready` est faux (sous-jacents encore incomplets) et vérifier que le compteur conserve sa valeur et qu'aucune erreur n'est levée.

Aucun test applicatif n'a été exécuté dans le cadre de cette spécification ; aucune implémentation n'est fournie.

## 9. Fonctions non prises en compte

Sont explicitement hors du périmètre de ce lot :

1. la réactivation de l'abonnement du capteur de comptage **aux entités sous-jacentes**, retiré par une correction antérieure ; la symétrie retenue en `D-08` porte sur les entités **VTherm**, pas sur les sous-jacents ;
2. la refonte de la condition qui autorise la décision de chaudière et de la garde de démarrage associée ;
3. l'exposition d'un service ou d'un bouton de rafraîchissement de la demande ;
4. la modification du capteur de puissance totale active, qui fonctionne comme prévu et sert de modèle à `D-08` ;
5. la réintroduction d'un renvoi systématique de consigne vers les appareils sous-jacents, retiré par une correction antérieure ;
6. toute modification de la temporisation d'activation, des seuils, du keep-alive de la chaudière et du mode veille des VTherm à vanne ;
7. toute persistance nouvelle ou migration de données.

Justification : chacun de ces éléments constitue un changement de comportement ou de contrat distinct, non nécessaire à la correction du défaut démontré et porteur d'un risque propre.

## 10. Évolutions futures proposées

- **Observabilité du recalcul** : exposer le moment du dernier recalcul du compteur pour faciliter le diagnostic d'une installation où la demande semble figée. Non requis par le défaut rapporté.
- **Couverture étendue** : établir si des installations `over_switch` ou `over_valve` rencontrent le même défaut, ce qui orienterait la priorité de la symétrie ci-dessus.

Ces évolutions ne constituent pas des exigences actuelles.

## 11. Hypothèses, questions ouvertes et traçabilité

### Faits vérifiés

- La branche d'initialisation du traitement de changement d'état d'un sous-jacent marque le sous-jacent initialisé, exécute le contrôle d'état initial, notifie le thermostat lorsque celui-ci est initialisé, puis sort de la méthode avant le recalcul du compteur situé plus bas. L'événement qui amène un appareil en `heating` pendant cette phase ne déclenche donc aucun recalcul.
- Les sous-classes de sous-jacents (climat, interrupteur) appellent d'abord le traitement de base et ne compensent pas cette sortie anticipée.
- Le capteur du nombre d'appareils actifs n'a plus d'abonnement aux entités sous-jacentes : il réalise un calcul unique à son initialisation, à un moment où les sous-jacents ne sont pas initialisés ; aucun autre chemin ne le rafraîchit, hormis le rafraîchissement déclenché par un VTherm à vanne sur transition de veille.
- Le capteur de puissance totale active s'abonne aux entités VTherm et se met à jour lorsque les VTherm publient leur état ; c'est ce qui explique l'asymétrie observée entre puissance et compteur.
- L'achèvement d'initialisation du VTherm sort immédiatement si le VTherm n'est pas prêt, ce qui rend la garde de la variante B suffisante pour éviter un recalcul prématuré.
- L'écriture d'état du capteur de comptage déclenche la décision du gestionnaire par l'écoute existante de ses entités de demande.
- En l'absence de sous-jacent initialisé, la valeur d'activité d'un sous-jacent n'est pas affirmable : un état absent, `unknown` ou `unavailable` ne produit pas d'appareil actif.

### Hypothèses

- Un recalcul unique au moment où le VTherm devient prêt suffit à produire la bonne valeur, le calcul lisant le cache d'états des sous-jacents à cet instant.
- Les appareils sous-jacents concernés publient effectivement un état actif avant que le VTherm ne soit déclaré prêt, comme le montre le relevé de l'issue.
- Le coût du recalcul reste négligeable pour une installation comportant quelques dizaines de VTherm participants.

### Points non vérifiés

- **Explication du masquage sur une version antérieure** : l'absence du défaut sur une version antérieure est cohérente avec le retrait du renvoi systématique de consigne et l'arrondi au pas de l'appareil, qui entretenaient des événements d'état masquant le défaut. Cette explication est plausible mais non démontrée : un renvoi de consigne identique ne produit pas nécessairement d'événement d'état côté Home Assistant, et le comportement du thermostat d'ambiance n'a pas été observé.
- **Fréquence et généralité du défaut** : la récurrence dépend du moment d'arrivée des entités après le redémarrage et du comportement d'émission des appareils ; elle n'est pas quantifiée, et sa présence sur les familles `over_switch` et `over_valve` n'est pas établie par une installation réelle.
- **Option « suivre les changements du sous-jacent »** : sa valeur sur les installations concernées n'est pas connue ; elle n'affecte que l'explication du masquage, pas la cause racine.

### Questions ouvertes nécessitant une décision du mainteneur

1. Tranché : correctif **B** seule. La variante **A** est écartée, faute de cas couvert (voir D-02).
2. Tranché : la symétrie des deux capteurs est traitée dans ce lot (`D-08`).
3. Tranché : le document technique de la chaudière centrale est mis à jour dans le même lot que le correctif.

### Divergences constatées avec le rapport de revue

- Le rapport indique que le sous-jacent appelle la notification d'achèvement du thermostat sans condition ; le code lu encadre cet appel d'une vérification de l'initialisation du thermostat. Cette nuance renforce la variante B — la notification n'est émise que lorsque le thermostat est exploitable — et ne change pas la cause racine ni la recommandation.

### Traçabilité

| Exigence                       | Sources vérifiées                                                                                         |
| ------------------------------ | --------------------------------------------------------------------------------------------------------- |
| FR-001, FR-003, BR-003, BR-008 | underlying state-change handler and thermostat initialisation completion; AC-011 for the `is_ready` guard |
| FR-002, FR-012, AC-006         | achèvement d'initialisation du thermostat et surcharge du VTherm à régulation de vanne                    |
| FR-004, AC-002, AC-003, BR-005 | décision de chaudière, seuils, temporisation, garde de démarrage                                          |
| FR-005, FR-006, BR-004, D-04   | idempotence du recalcul et écoute du gestionnaire sur les capteurs de demande                             |
| FR-007, BR-001, AC-001, AC-007 | capteur du nombre d'appareils actifs et calcul de l'activité des sous-jacents                             |
| FR-008, AC-009                 | capteur de puissance totale active                                                                        |
| FR-009, FR-010, AC-004, AC-005 | garde d'appartenance à la chaudière et disponibilité du gestionnaire                                      |
| FR-011                         | aucun élément nouveau exposé                                                                              |
| BR-002, D-03                   | déclenchement sur cycle de vie et non sur minuterie                                                       |
| BR-006, BR-007                 | appartenance à la chaudière et transition de veille des VTherm à vanne                                    |
| AC-008                         | rechargement d'une entrée et notification d'achèvement                                                    |
| D-01, D-02, D-05               | variantes A, B et C du rapport de revue                                                                   |

Lecture statique uniquement ; aucun test exécuté, aucune instance Home Assistant inspectée.

---

# English: Functional Specification and Design

## Metadata

| Field            | Value                                                                                                                                                                                                                                                                                                                                                                                                               |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Name             | Central boiler active-device counter after underlying initialisation / Compteur d'appareils actifs de la chaudière centrale après initialisation des sous-jacents                                                                                                                                                                                                                                                   |
| Issue            | [#2290 — Central boiler: active-device counter stays at 0 after HA restart when underlyings report heating during VTherm initialisation](https://github.com/jmcollin78/versatile_thermostat/issues/2290)                                                                                                                                                                                                            |
| Version          | 1.0                                                                                                                                                                                                                                                                                                                                                                                                                 |
| Status           | Proposed; scope and findings come from the maintainer-approved review report. Design decisions D-01/D-02 require explicit validation before development                                                                                                                                                                                                                                                             |
| Date             | 2026-11-30                                                                                                                                                                                                                                                                                                                                                                                                          |
| Owner            | Versatile Thermostat project                                                                                                                                                                                                                                                                                                                                                                                        |
| Analyzed sources | [Issue #2290 review](../tech-docs/issue-2290-review.md), `underlyings.py`, `base_thermostat.py`, `sensor.py`, `feature_central_boiler_manager.py`, `thermostat_valve.py`, `thermostat_climate.py`, `thermostat_climate_valve.py`, `vtherm_central_api.py`, `documentation/tech-docs/central-boiler.md`, `tests/test_central_boiler_startup.py`, `tests/test_central_boiler.py`, `tests/test_check_initial_state.py` |

Evidence type: static code analysis and reading of existing tests. No reproduction was executed, no Home Assistant instance was inspected, and no complete log from the reporting installation is available.

## 1. Context and objectives

The central boiler feature aggregates demand from several VTherms and decides whether to turn a boiler on, using two thresholds: a number of active devices and a total active power. The active-device count is published by a dedicated sensor and feeds the activation decision.

Case addressed: after a Home Assistant restart, the active-device sensor is computed a first time while the underlying devices (thermostatic valves, climates, switches) have not published a usable state yet, so it reads `0`. When an underlying device then publishes a `heating` state during a VTherm's initialisation phase, both the VTherm and the total-power sensor update, but the active-device counter stays at `0`. The boiler stays off although rooms demand heating, until an unbounded later event (in the issue's trace: an attribute change fifteen minutes later).

Objectives:

1. describe the expected behaviour of the active-device counter and the boiler decision during and after VTherm initialisation;
2. guarantee that a usable underlying state, known before the VTherm finished initialising, is taken into account without user action;
3. strictly preserve existing behaviour outside the defect: power computation, startup guard, boiler decision, thresholds, activation delay, and sleep handling of valve thermostats.

The scope is core-internal: no plugin contract, no new entity, no new service.

## 2. Actors and use cases

| Actor                                    | Responsibilities and expectations                                                                                                                          |
| ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| User                                     | Expects the boiler to activate as soon as rooms demand heating after a restart, without manual action.                                                     |
| Home Assistant                           | Starts entities in no guaranteed order and publishes device states with variable delay; it runs the event loop in which any recalculation must stay cheap. |
| VTherm (`BaseThermostat` and subclasses) | Completes its initialisation when all its underlyings are known, then notifies that completion; exposes the list of active underlying devices.             |
| Underlying (`UnderlyingEntity`)          | Receives and caches entity states; detects when all its states are usable.                                                                                 |
| Central boiler manager                   | Owns both demand sensors, applies thresholds, delays and commands the boiler.                                                                              |
| Active-device sensor                     | Aggregates demand from VTherms used by the boiler and publishes the count.                                                                                 |
| Total active power sensor                | Aggregates power from VTherms used by the boiler; out of modification scope.                                                                               |

### UC-01 — Restart with late underlying states

1. Home Assistant starts; VTherms and their underlyings are created.
2. The active-device sensor is computed a first time; underlyings have no usable state yet, so the value is `0`.
3. An underlying device publishes a `heating` state while the VTherm has not finished initialising.
4. The VTherm completes underlying initialisation.
5. The active-device counter is recalculated from the known state; the value reflects actual demand.
6. The boiler decision is re-evaluated on the new value; subject to thresholds and configured delay, the boiler is activated.

### UC-02 — Reload of a single configuration entry

One entry's VTherm is reloaded; it completes initialisation; if that VTherm contributes to the boiler, the counter is recalculated and the decision follows, without waiting for a full reload of the other VTherms.

### UC-03 — VTherm not used by the boiler

A VTherm completes initialisation without contributing to the boiler: this VTherm triggers no counter recalculation.

### UC-04 — No central boiler configured

No boiler manager is available: VTherm initialisation runs without counter recalculation and without error.

### UC-05 — State change of a VTherm that is already ready

1. A contributing VTherm's underlyings are initialised; the VTherm is ready.
2. An underlying becomes active or inactive and the VTherm writes its state with a changed `device_actives`.
3. The counter listener detects the attribute change and recalculates; the value reflects the demand.
4. The boiler decision follows through the manager's existing listener.

### UC-06 — A contributor is added or removed

1. The list of contributing VTherms changes, through a single-entry reload or a configuration change.
2. The counter listener is re-armed on the new list.
3. A contributor then changes state; the counter only accounts for the current list.

## 3. Functional requirements

| ID     | Requirement                                                                                                                                                                                                        |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| FR-001 | The system shall recalculate the boiler's active-device count when a VTherm completes underlying initialisation.                                                                                                   |
| FR-002 | The recalculation shall be triggered for every VTherm contributing to the central boiler, whatever the underlying type: switch, climate, valve, valve regulation.                                                  |
| FR-003 | The recalculation shall occur after the VTherm's active-device value is usable, that is once the VTherm is ready.                                                                                                  |
| FR-004 | After the recalculation, the boiler decision shall be re-evaluated without user action, using the configured thresholds and activation delay.                                                                      |
| FR-005 | The system shall produce the same counter value for the same set of underlying states, whatever the number of initialisation-completion notifications received by the VTherm.                                      |
| FR-006 | The recalculation shall stay bounded: it shall cause no recalculation loop, no leaked listener and no unbounded burst of commands to the boiler.                                                                   |
| FR-007 | The system shall preserve the active-device sensor semantics: active device count and list of their entity identifiers, with no change of unit or device class.                                                    |
| FR-008 | The system shall keep the total active power sensor unchanged, including its refresh on VTherm state changes.                                                                                                      |
| FR-009 | The system shall keep unchanged the behaviour of VTherms not contributing to the central boiler.                                                                                                                   |
| FR-010 | The system shall keep unchanged the initialisation behaviour when no boiler manager is available.                                                                                                                  |
| FR-011 | The system shall expose no new entity, service or user-facing attribute for this behaviour.                                                                                                                        |
| FR-012 | The system shall cover valve-regulation VTherms, whose initialisation is notified several times during startup.                                                                                                    |
| FR-013 | The system shall recalculate the active-device counter on every state change of a boiler-contributing VTherm whose `device_actives` attribute changed, without relying on a call site inside the underlying.       |
| FR-014 | The system shall re-arm the counter listener against the current list of contributing VTherms on every reload of that list, never keeping a stale list, and shall release the listener when the entity is removed. |

## 4. Business rules

| ID     | Rule                                                                                                                                                                                                       |
| ------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| BR-001 | An underlying device is counted as active only when its cached state allows asserting it; an absent, `unknown` or `unavailable` state does not make it active.                                             |
| BR-002 | The counter is recalculated on a VTherm lifecycle event, never on a timer or periodic poll.                                                                                                                |
| BR-003 | No recalculation is performed before the VTherm is ready; a completion notification received too early has no effect.                                                                                      |
| BR-004 | The recalculation is idempotent: a repetition changes neither the published value nor produces any extra command to the boiler when the boiler state itself is unchanged.                                  |
| BR-005 | The existing startup guard stays unchanged: while demand is unknown, no boiler decision is taken; once known, a non-zero demand leads to activation according to thresholds and delay.                     |
| BR-006 | The recalculation depends on no user option other than the VTherm's membership in the central boiler.                                                                                                      |
| BR-007 | The sleep behaviour of valve thermostats, which already refreshes demand on sleep entry and exit, stays unchanged.                                                                                         |
| BR-008 | A counter reading `0` during initialisation remains a legitimate state while underlyings are unknown; the guarantee covers value correctness after initialisation, not the absence of intermediate values. |
| BR-009 | The counter and the power sensor observe the same population, namely the contributing VTherm entities, and are re-armed through the same path; neither subscribes directly to underlying entities.         |

## 5. Functional constraints

- **Performance**: the recalculation runs in the Home Assistant event loop; it shall remain an in-memory walk over the VTherm's already-known underlyings, with no blocking access and no network wait, and with no state-write loop.
- **Compatibility**: no break of existing internal API contracts, no configuration migration, no persisted-format change.
- **Availability**: an unavailable underlying shall neither block the VTherm's initialisation nor prevent recalculation for the other VTherms.
- **Diagnostics**: existing boiler-manager and underlying logs remain the reference; no new severity level is required by this specification.
- **Privacy and safety**: no additional data is collected; the defect's effect is a lack of heating, with no overheating risk.
- **User experience**: the user performs no action; no refresh service is required.

## 6. Acceptance criteria

| ID     | Scenario                                                                                                                                                                                            | Expected result                                                                                                                                                                 |
| ------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| AC-001 | A VTherm contributing to the boiler completes initialisation while one of its underlyings is active, after a first counter value of `0` (an intermediate value allowed by BR-008 and not asserted). | After initialisation completion, the counter equals the active device count and the identifier list matches.                                                                    |
| AC-002 | AC-001 with an active-device threshold of 1 and a zero activation delay.                                                                                                                            | The boiler is activated without any further underlying state event.                                                                                                             |
| AC-003 | AC-001 with a configured non-zero activation delay.                                                                                                                                                 | Activation follows the existing delay; a demand drop during the wait cancels activation as today.                                                                               |
| AC-004 | An underlying is active but the VTherm does not contribute to the boiler.                                                                                                                           | The counter is not recalculated by that VTherm; its value remains the one produced by contributing VTherms.                                                                     |
| AC-005 | No central boiler is configured.                                                                                                                                                                    | Initialisation runs without error and without counter recalculation.                                                                                                            |
| AC-006 | A valve-regulation VTherm completes initialisation, with several completion notifications.                                                                                                          | The final value is correct and identical to the one obtained with a single notification; no boiler command is issued beyond the one already justified by a boiler state change. |
- **D-08 (sensor symmetry — retained)** — Restore for the active-device counter a listener on the contributing VTherm entities, modelled on the power sensor's listener, rather than a subscription to underlying entities.
  - Scope: the counter subscribes to the VTherm entities of the current list and only recalculates when a contributor's `device_actives` attribute changed; the power sensor keeps its filter on `power_manager.mean_cycle_power`.
  - Re-arming: the listener is taken again on every `listen_vtherms_entities()` call, hence on every `reload_central_boiler_entities_list()` and `reload_central_boiler_binary_listener()`, themselves triggered by `init_vtherm_links()`. The list is never kept beyond the re-arm.
  - Release: the listener is released by the cleanup already in place when the entity is removed, without reintroducing the automatic callback that caused the earlier stale-list defect.
  - Why the VTherm population rather than the underlyings: both sensors then observe the same population and are re-armed through the same path; the underlying listener relied on the activable underlying property, changed since, and could not see a `device_actives` change without an underlying event.
  - Cost: one VTherm state event per thermostat cycle, filtered by attribute comparison, so no recalculation when nothing useful changed; no blocking access.
  - This decision does not replace D-01: the listener covers changes occurring once the VTherm is ready, while D-01 covers the first usable state known during initialisation.
| AC-007 | An underlying is `unknown` or `unavailable` at recalculation time.                                                                                                                                  | It is not counted; the other active devices are.                                                                                                                                |
| AC-008 | A single configuration entry containing a boiler-contributing VTherm is reloaded.                                                                                                                   | After that VTherM's initialisation, the counter reflects its demand without waiting for other entries.                                                                          |
| AC-009 | The total active power sensor and the count sensor are observed during AC-001.                                                                                                                      | The power sensor keeps its behaviour (update on VTherM state change) and the counter becomes correct without depending on it.                                                   |
| AC-010 | Existing central-boiler and initial-state test suites are run.                                                                                                                                      | They stay green; no prior behaviour changes outside the covered scenario.                                                                                                       |
| AC-011 | A completion notification is received while the VTherm is not ready yet (incomplete underlyings).                                                                                                   | No recalculation occurs; the counter keeps its previous value and no error is raised.                                                                                           |
| AC-012 | A contributing VTherm whose `device_actives` attribute changes while its underlyings are already initialised, with no initialisation completion. | The counter reflects the change without waiting for another event. |
| AC-013 | The list of contributing VTherms changes (single-entry reload, a contributor added or removed) and then a contributor changes state. | The counter only accounts for the current list; no removed VTherm is counted and no added contributor is missed. |
| AC-014 | The counter entity is removed from Home Assistant. | No listener remains and no recalculation is triggered after removal. |
| AC-015 | The AC-001 scenario is replayed with the counter listener active. | The counter is correct, with no recalculation loop and no burst of boiler commands (FR-006, BR-004). |

## 7. Proposed design

The following decisions bind the core only. The review report retains variant **B** and mentions **A** as a possible complement; **C** and **D** are examined there and discarded as the primary fix.

- **D-01 (variant B — recommended)** — Recalculate the counter at the end of `BaseThermostat.init_underlyings_completed()`, after the manager state refreshes, the state recalculation and the deferred inhibition exit already there. The recalculation is guarded by `is_used_by_central_boiler` and by the availability of the boiler manager and its count sensor. The call site stays single and common to all three VTherm families (`over_switch`, `over_climate`, `over_valve`), which removes the dependency on the underlying's internal ordering.
  - Rationale: it is the point where the VTherm is declared ready and where `device_actives` reads a usable state cache; it is reached after each underlying's completion notification, including valve regulation.
  - Cost: an in-memory walk over the concerned VTherm's underlyings, then a write of the sensor state, whose change triggers the boiler decision through the manager's existing listener. The recalculation writes no underlying state and does not call `init_underlyings_completed` again: it cannot loop.
- **D-02 (variant A — discarded)** — Also recalculate at the end of `UnderlyingEntity._underlying_changed()`'s initialisation branch, before its early return, with the same guards.
  - Reason raised while examining it: cover a valid state arriving while the VTherm is already ready.
  - Reason for dropping it, verified in the code: that case does not occur. An underlying's initialisation flag is set to `False` only at construction (`underlyings.py` l. 119) and to `True` only once (l. 176), with no reset to `False` outside entity recreation. The initialisation branch therefore runs once per underlying, at the instant it has just been marked initialised. At that instant the VTherm's readiness requires its startup to be complete and all of its underlyings to be initialised (`base_thermostat.py` l. 1051‑1055): it cannot already be ready in the sense of the notification, unless it already was, in which case the notification is emitted by the same transition. A state arriving after the VTherm is ready takes the nominal path of `_underlying_changed()` (l. 186‑198), which already contains the recalculation.
  - Consequence: this variant adds no coverage, duplicates the trigger point and keeps boiler knowledge inside the underlyings module, contrary to the lean-core objective.
- **D-03 (recalculation scope)** — Recalculate only the active-device count sensor, then let the decision follow through the existing listener. Calling the manager's global refresh operation, which also recomputes power and the decision, is acceptable but redundant for power, already kept current by its own subscription.
- **D-04 (repetitions)** — Accept several recalculations when a VTherm notifies completion more than once (valve regulation). The published value is identical and the decision idempotent; no deduplication is introduced, for lack of measurable benefit.
- **D-05 (underlying listener)** — Do not reactivate the count sensor's subscription to underlying entities, removed by an earlier fix for a VTherm-list reliability reason. Reactivation is a separate design decision, outside this batch.
- **D-06 (startup guard)** — Do not modify the condition authorising the boiler decision nor its sensors: the fix addresses the counter value, not the guard.
- **D-07 (technical documentation)** — Update the central boiler technical document to describe the retained trigger point so that the initialisation flow description stays accurate.

## 8. Expected tests

- **AC-001/AC-002/AC-003**: regression test reproducing the report's scenario with a boiler-contributing VTherm and an underlying publishing an active state during initialisation; assert counter, identifier list, decision and delay. The test shall fail without the fix.
- **AC-004/AC-005**: assert no recalculation and no error when the VTherm does not contribute to the boiler or no manager exists.
- **AC-006**: cover a valve-regulation VTherm and repeated completion notifications; assert the final value and the absence of unjustified redundant commands.
- **AC-007**: cover `unknown` and `unavailable` states at recalculation time.
- **AC-008**: cover a single-entry reload.
- **AC-009**: assert the power sensor keeps its behaviour and the counter does not depend on its refresh.
- **AC-010**: run the existing central-boiler and initial-state suites; the sensor-mocked tests do not prove the underlying → VTherm → counter chain and shall be complemented by the AC-001 scenario.
- **AC-011**: raise a completion notification while `is_ready` is false (underlyings still incomplete) and assert that the counter keeps its value and no error is raised.

No application test was executed as part of this specification; no implementation is provided.

## 9. Features not addressed

Explicitly out of scope for this batch:

1. reactivating the count sensor's subscription to **underlying entities**, removed by an earlier fix; the symmetry retained in `D-08` targets **VTherm** entities, not underlyings;
2. redesigning the condition authorising the boiler decision and its startup guard;
3. exposing a demand-refresh service or button;
4. modifying the total active power sensor, which works as expected and serves as the model for `D-08`;
5. reintroducing a systematic setpoint resend to underlying devices, removed by an earlier fix;
6. any change to activation delay, thresholds, boiler keep-alive and valve-thermostat sleep handling;
7. any new persistence or data migration.

Rationale: each item is a distinct behaviour or contract change, not needed to fix the demonstrated defect, and carries its own risk.

## 10. Proposed future evolutions

- **Recalculation observability**: expose when the counter was last recalculated, to ease diagnosis of an installation where demand appears frozen. Not required by the reported defect.
- **Broader coverage**: establish whether `over_switch` or `over_valve` installations hit the same defect, which would prioritise the symmetry above.

These evolutions are not current requirements.

## 11. Assumptions, open questions and traceability

### Verified facts

- The initialisation branch of the underlying state-change handler marks the underlying initialised, runs the initial state check, notifies the thermostat when it is initialised, then returns from the method before the counter recalculation located further down. The event bringing a device to `heating` during that phase therefore triggers no recalculation.
- Underlying subclasses (climate, switch) call the base handler first and do not compensate for the early return.
- The active-device sensor no longer subscribes to underlying entities: it performs a single computation at its own initialisation, when underlyings are not initialised, and no other path refreshes it except the refresh triggered by a valve thermostat on sleep transition.
- The total active power sensor subscribes to VTherm entities and updates when VTherms publish their state; this explains the observed asymmetry between power and count.
- The thermostat's initialisation completion returns immediately when the thermostat is not ready, which makes variant B's guard sufficient to avoid a premature recalculation.
- Writing the count sensor's state triggers the manager's decision through its existing demand-entity listener.
- With no initialised underlying, activity cannot be asserted: an absent, `unknown` or `unavailable` state yields no active device.

### Assumptions

- A single recalculation when the VTherm becomes ready suffices to produce the right value, the computation reading the underlying state cache at that instant.
- The concerned underlying devices do publish an active state before the VTherm is declared ready, as the issue trace shows.
- The recalculation cost remains negligible for an installation with a few dozen contributing VTherms.

### Unverified points

- **Explanation of the masking on an earlier version** : the defect's absence on an earlier version is cohérente avec le retrait du renvoi systématique de consigne et l'arrondi au pas de l'appareil, qui entretenaient des événements d'état masquant le défaut. Cette explication est plausible mais non démontrée : un renvoi de consigne identique ne produit pas nécessairement d'événement d'état côté Home Assistant, et le comportement du thermostat d'ambiance n'a pas été observé.
- **Fréquence et généralité du défaut** : la récurrence dépend du moment d'arrivée des entités après le redémarrage et du comportement d'émission des appareils ; elle n'est pas quantifiée, et sa présence sur les familles `over_switch` et `over_valve` n'est pas établie par une installation réelle.
- **Option « suivre les changements du sous-jacent »** : sa valeur sur les installations concernées n'est pas connue ; elle n'affecte que l'explication du masquage, pas la cause racine.

### Questions ouvertes nécessitant une décision du mainteneur

1. Settled: variant **B** alone. Variant **A** is discarded as it covers no case (see D-02).
2. Settled: the symmetry of the two sensors is handled in this batch (`D-08`).
3. Settled: the central boiler technical document is updated in the same batch as the fix.

### Divergences constatées avec le rapport de revue

- Le rapport indique que le sous-jacent appelle la notification d'achèvement du thermostat sans condition ; le code lu encadre cet appel d'une vérification de l'initialisation du thermostat. Cette nuance renforce la variante B — la notification n'est émise que lorsque le thermostat est exploitable — et ne change pas la cause racine ni la recommandation.

### Traçabilité

| Exigence                       | Sources vérifiées                                                                                         |
| ------------------------------ | --------------------------------------------------------------------------------------------------------- |
| FR-001, FR-003, BR-003, BR-008 | underlying state-change handler and thermostat initialisation completion; AC-011 for the `is_ready` guard |
| FR-002, FR-012, AC-006         | achèvement d'initialisation du thermostat et surcharge du VTherm à régulation de vanne                    |
| FR-004, AC-002, AC-003, BR-005 | décision de chaudière, seuils, temporisation, garde de démarrage                                          |
| FR-005, FR-006, BR-004, D-04   | idempotence du recalcul et écoute du gestionnaire sur les capteurs de demande                             |
| FR-007, BR-001, AC-001, AC-007 | capteur du nombre d'appareils actifs et calcul de l'activité des sous-jacents                             |
| FR-008, AC-009                 | capteur de puissance totale active                                                                        |
| FR-009, FR-010, AC-004, AC-005 | garde d'appartenance à la chaudière et disponibilité du gestionnaire                                      |
| FR-011                         | aucun élément nouveau exposé                                                                              |
| BR-002, D-03                   | déclenchement sur cycle de vie et non sur minuterie                                                       |
| BR-006, BR-007                 | appartenance à la chaudière et transition de veille des VTherm à vanne                                    |
| AC-008                         | rechargement d'une entrée et notification d'achèvement                                                    |
| D-01, D-02, D-05               | variantes A, B et C du rapport de revue                                                                   |

Lecture statique uniquement ; aucun test exécuté, aucune instance Home Assistant inspectée.
