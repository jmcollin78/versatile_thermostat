# Gestion de la présence / absence

- [Gestion de la présence / absence](#gestion-de-la-présence--absence)
  - [Configurer la présence (ou l'absence)](#configurer-la-présence-ou-labsence)

## Configurer la présence (ou l'absence)

Si cette fonction est sélectionnée, elle vous permet de modifier dynamiquement la température des préréglages du thermostat lorsqu'une présence (ou absence) est détectée. Pour cela, vous devez configurer la température qui sera utilisée pour chaque préréglage en cas d'absence. Ces températures sont utilisées lorsque toutes les entités sélectionnées signalent une absence. Dès qu'une entité signale une présence, la température « normale » configurée pour le préréglage est utilisée. Les états inconnus, indisponibles ou manquants ne constituent pas une absence confirmée. Voir [gestion des préréglages](feature-presets.md).

Pour configurer la présence remplissez ce formulaire :

![image](images/config-presence.png)

Configurez une ou plusieurs **entités de présence**. L'état `on` ou `home` indique une présence ; `off` ou `not_home` indique une absence. Si plusieurs entités sont sélectionnées, une seule entité signalant une présence suffit pour considérer le logement occupé.

Les températures sont configurées dans les entités de l'équipement correspondant à votre _VTherm_ (Paramètres/Intégration/Versatile Thermostat/le vtherm)

Vous pouvez sélectionner directement plusieurs entités `person` pour regrouper les membres de votre foyer ; aucun template n'est nécessaire dans ce cas. Les entités Home Assistant des domaines `group` et `zone` ne sont pas sélectionnables directement. Pour utiliser un agrégat tel que `zone.home`, exposez-le avec un template de capteur binaire, comme décrit dans [Utilisation d'un groupe de personnes comme capteur de présence](troubleshooting.md#utilisation-dun-groupe-de-personnes-comme-capteur-de-présence).

> ![Astuce](images/tips.png) _*Notes*_
>
> 1. le changement de température est immédiat et se répercute sur le volet avant. Le calcul prendra en compte la nouvelle température cible au prochain calcul du cycle,
> 2. Vous pouvez sélectionner plusieurs entités `person` individuelles. Le thermostat considère l'absence uniquement lorsque toutes les entités sélectionnées signalent `not_home` ou `off`. Si aucune ne signale une présence et qu'au moins un état est inconnu ou indisponible, les températures d'absence ne sont pas appliquées.
> 3. Pour ajouter une présence forcée manuellement ou par automatisation, sélectionnez un `input_boolean` en plus des entités `person`. Lorsqu'il est `on`, l'état agrégé indique une présence. Par exemple, une automatisation peut l'activer lorsque vous quittez votre travail afin de préchauffer votre logement.

