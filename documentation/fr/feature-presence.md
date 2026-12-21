# Gestion de la présence / absence

- [Gestion de la présence / absence](#gestion-de-la-présence--absence)
  - [Configurer la présence (ou l'absence)](#configurer-la-présence-ou-labsence)

## Configurer la présence (ou l'absence)

Si cette fonction est sélectionnée, elle vous permet de modifier dynamiquement la température des préréglages du thermostat lorsqu'une présence (ou absence) est détectée. Pour cela, vous devez configurer la température qui sera utilisée pour chaque préréglage en cas d'absence. Ces températures sont utilisées lorsque toutes les entités sélectionnées signalent une absence. Dès qu'une entité signale une présence, la température « normale » configurée pour le préréglage est utilisée. Les états inconnus, indisponibles ou manquants ne constituent pas une absence confirmée. Voir [gestion des préréglages](feature-presets.md).

Pour configurer la présence remplissez ce formulaire :

![image](images/config-presence.png)

Configurez une ou plusieurs **entités de présence**, un template de présence, ou les deux. Pour les entités, les états `home`/`not_home` de `person` et `on`/`off` de `binary_sensor` ou `input_boolean` correspondent à Présent/Absent. Si plusieurs entités sont sélectionnées, une seule indiquant une présence suffit pour que la liste soit considérée comme présente ; la liste indique une absence uniquement lorsque toutes les entités indiquent une absence.

Les températures sont configurées dans les entités de l'équipement correspondant à votre _VTherm_ (Paramètres/Intégration/Versatile Thermostat/le vtherm)

Le champ `presence_template` accepte une condition Jinja complète. Le booléen `true` ou le texte `true`, `on` ou `home` signifie Présent ; le booléen `false` ou le texte `false`, `off` ou `not_home` signifie Absent. La comparaison du texte ignore la casse et les espaces au début ou à la fin. Les autres résultats et les erreurs de rendu signifient Indéterminé. Par exemple, un template peut utiliser directement `zone.home` :

```jinja
{% set occupants = states('zone.home') %}
{% if occupants in ['unknown', 'unavailable'] %}
  unknown
{% else %}
  {{ occupants | int(0) > 0 }}
{% endif %}
```

Lorsque la liste d'entités et le template sont tous deux configurés, ils sont combinés par OU : Présent depuis l'une des sources signifie Présent, et Absent exige que les deux sources indiquent une absence. Le template ne filtre pas la liste d'entités ; laissez la liste vide si le template doit exprimer une condition complète, par exemple un capteur de présence ET l'une de plusieurs personnes à la maison. Les références du template ne sont pas mises à jour automatiquement lorsqu'un identifiant d'entité est renommé.

Les entités Home Assistant des domaines `group` et `zone` ne peuvent pas être sélectionnées dans la liste. Pour les utiliser, exposez l'agrégat comme capteur binaire template, comme décrit dans [Utilisation d'un groupe de personnes comme capteur de présence](troubleshooting.md#utilisation-dun-groupe-de-personnes-comme-capteur-de-présence).

> ![Astuce](images/tips.png) _*Notes*_
>
> 1. le changement de température est immédiat et se répercute sur le volet avant. Le calcul prendra en compte la nouvelle température cible au prochain calcul du cycle,
> 2. Un état d'entité inconnu, indisponible, manquant ou non pris en charge ne confirme pas l'absence. Si aucune entité de la liste n'indique une présence et qu'au moins une est incertaine, l'état est Indéterminé et les températures d'absence ne sont pas appliquées.
> 3. Pour ajouter une présence forcée manuellement ou par automatisation, sélectionnez un `input_boolean` en plus des entités `person`. Lorsqu'il est `on`, l'état agrégé indique une présence. Par exemple, une automatisation peut l'activer lorsque vous quittez votre travail afin de préchauffer votre logement.
> 4. Un résultat de template `false`, `off` ou `not_home` confirme l'absence. Si un état inconnu ou indisponible doit rester incertain, le template doit explicitement renvoyer `unknown` dans ce cas.

