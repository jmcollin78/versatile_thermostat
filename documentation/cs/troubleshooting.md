# Řešení problémů

S diagnostikou či vysvětlením situace nebo vyhledáváním v dokumentaci vám pomůže [VTherm Assistant](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_assistant).

- [Řešení problémů](#řešení-problémů)
  - [Použití Heatzy](#použití-heatzy)
  - [Použití radiátoru s pilotním drátem (Nodon SIN-4-FP-21)](#použití-radiátoru-s-pilotním-drátem-nodon-sin-4-fp-21)
  - [Použití systému Netatmo](#použití-systému-netatmo)
  - [Centrální kotel nefunguje](#centrální-kotel-nefunguje)
  - [Topí jen první radiátor](#topí-jen-první-radiátor)
  - [Procento VTherm a stupeň otevření ventilu se liší](#procento-vtherm-a-stupeň-otevření-ventilu-se-liší)
    - [Které hodnoty porovnat?](#které-hodnoty-porovnat)
    - [Jak fungují prahy ventilu](#jak-fungují-prahy-ventilu)
    - [Hledání příčiny rozdílu](#hledání-příčiny-rozdílu)
  - [Radiátor topí, i když je překročena cílová teplota, nebo netopí, když je teplota místnosti výrazně pod cílem](#radiátor-topí-i-když-je-překročena-cílová-teplota-nebo-netopí-když-je-teplota-místnosti-výrazně-pod-cílem)
    - [Typ `over_switch` nebo `over_valve`](#typ-over_switch-nebo-over_valve)
    - [Typ `over_climate`](#typ-over_climate)
  - [Úprava parametrů detekce otevřených oken v auto režimu](#úprava-parametrů-detekce-otevřených-oken-v-auto-režimu)
  - [Proč můj Versatile Thermostat přechází do bezpečnostního režimu?](#proč-můj-versatile-thermostat-přechází-do-bezpečnostního-režimu)
    - [Jak detekovat bezpečnostní režim?](#jak-detekovat-bezpečnostní-režim)
    - [Jak být upozorněn, když se to stane?](#jak-být-upozorněn-když-se-to-stane)
    - [Jak to opravit?](#jak-to-opravit)
  - [Použití skupiny osob jako senzoru přítomnosti](#použití-skupiny-osob-jako-senzoru-přítomnosti)
  - [Povolení logů pro Versatile Thermostat](#povolení-logů-pro-versatile-thermostat)
  - [VTherm nesleduje změny setpointu provedené přímo na podkladovém zařízení (`over_climate`)](#vtherm-nesleduje-změny-setpointu-provedené-přímo-na-podkladovém-zařízení-over_climate)
  - [VTherm automaticky přepíná do režimu 'Chlazení' nebo 'Vytápění'](#vtherm-automaticky-přepíná-do-režimu-chlazení-nebo-vytápění)
  - [Detekce otevřených oken nebrání změnám preset](#detekce-otevřených-oken-nebrání-změnám-preset)
    - [Příklad:](#příklad)


## Použití Heatzy

Heatzy je nyní nativně podporováno _VTherm_. Viz [Rychlý start](quick-start.md#heatzy-ecosy-nebo-podobný-climate-entita).

Tato konfigurace je zachována pouze pro referenci.

Použití Heatzy nebo Nodon je možné za podmínky, že použijete virtuální spínač s tímto modelem:

```yaml
- platform: template
  switches:
    chauffage_sdb:
      unique_id: chauffage_sdb
      friendly_name: Bathroom heating
      value_template: "{{ is_state_attr('climate.bathroom', 'preset_mode', 'comfort') }}"
      icon_template: >-
        {% if is_state_attr('climate.bathroom', 'preset_mode', 'comfort') %}
          mdi:radiator
        {% elif is_state_attr('climate.bathroom', 'preset_mode', 'away') %}
          mdi:snowflake
        {% else %}
          mdi:radiator-disabled
        {% endif %}
      turn_on:
        service: climate.set_preset_mode
        entity_id: climate.bathroom
        data:
          preset_mode: "comfort"
      turn_off:
        service: climate.set_preset_mode
        entity_id: climate.bathroom
        data:
          preset_mode: "eco"
```
Díky @gael za tento příklad.

## Použití radiátoru s pilotním drátem (Nodon SIN-4-FP-21)

Nodon je nyní nativně podporováno _VTherm_. Viz [Rychlý start](quick-start.md#nodon-sin-4-fp-21-nebo-podobný-pilotní-drát).

Tato konfigurace je zachována pouze pro referenci.


Stejně jako u Heatzy výše můžete použít virtuální spínač, který změní preset vašeho radiátoru na základě stavu zapnuto/vypnuto VTherm.
Příklad:

```yaml
- platform: template
  switches:
    chauffage_chb_parents:
      unique_id: chauffage_chb_parents
      friendly_name: Chauffage chambre parents
      value_template: "{{ is_state('select.fp_chb_parents_pilot_wire_mode', 'comfort') }}"
      icon_template: >-
        {% if is_state('select.fp_chb_parents_pilot_wire_mode', 'comfort') %}
          mdi:radiator
        {% elif is_state('select.fp_chb_parents_pilot_wire_mode', 'frost_protection') %}
          mdi:snowflake
        {% else %}
          mdi:radiator-disabled
        {% endif %}
      turn_on:
        service: select.select_option
        target:
          entity_id: select.fp_chb_parents_pilot_wire_mode
        data:
          option: comfort
      turn_off:
        service: select.select_option
        target:
          entity_id: select.fp_chb_parents_pilot_wire_mode
        data:
          option: eco
```

Další složitější příklad je [zde](https://github.com/jmcollin78/versatile_thermostat/discussions/431#discussioncomment-11393065)

## Použití systému Netatmo

Systém založený na Netatmo TRV nefunguje dobře s _VTherm_. Můžete najít diskusi o specifickém chování Netatmo systémů (ve francouzštině) zde: [https://forum.hacf.fr/t/vannes-netatmo-et-vtherm/56063](https://forum.hacf.fr/t/vannes-netatmo-et-vtherm/56063).

Někteří uživatelé však úspěšně integrovali _VTherm_ s Netatmo pomocí virtuálního spínače mezi _VTherm_ a Netatmo entitou `climate`, takto:

```
TODO
```


## Centrální kotel nefunguje

Pokud se centrální kotel nespustí, přestože _VTherm_ požaduje vytápění, zkontrolujte následující tři body:
1. Funkce centrálního kotle je povolena v centralizované konfiguraci (je zaškrtnuto « Přidat centrální kotel »).
2. V hlavní konfiguraci každého _VTherm_, který má kotel ovládat, je povolena volba pro použití _VTherm_ ke spuštění centrálního kotle.
3. Nakonec zkontrolujte, zda je mezi entitami centralizované konfigurace nastaven vhodný aktivační práh větší než nula, a to podle počtu zařízení (`number.boiler_activation_threshold`) nebo podle výkonu (`number.boiler_power_activation_threshold`). Započítávají se pouze zařízení patřící k _VThermům_ označeným jako spouštěče centrálního kotle. Kotel se aktivuje, jakmile je překročen jeden z nenulových prahů. Viz [ovládání centrálního kotle](feature-central-boiler.md) a [základní atributy](base-attributes.md).

Pokud o centrálním kotli rozhoduje plugin (viz [Rozhodování pluginem](feature-central-boiler.md#rozhodování-pluginem)), může odpovědět vypnout: řádky `NEW EVENT` kotle pak obsahují `decided by`.

## Topí jen první radiátor

V režimu `over_switch`, pokud je pro stejný VTherm nakonfigurováno více radiátorů, vytápění bude spuštěno postupně, aby se co nejvíce vyhladily špičky spotřeby.
To je zcela normální a záměrné. Je to popsáno zde: [Pro termostat typu ```thermostat_over_switch```](#pro-termostat-typu-thermostat_over_switch)

## Procento VTherm a stupeň otevření ventilu se liší

Tato část platí pro VTherm `over_valve` a `over_climate` s **přímým řízením ventilu**. U `over_climate` bez přímého řízení ovládá ventil podkladové zařízení `climate`; zde popsané prahy ventilu se nepoužijí.

Rozdíl mezi požadavkem VTherm, příkazem ventilu, hlášeným otevřením a `hvac_action` nemusí znamenat problém: tyto hodnoty vyjadřují různé věci.

### Které hodnoty porovnat?

V **Nástroje pro vývojáře > Stavy** vyhledejte entitu `climate` termostatu VTherm a nakonfigurované podkladové entity. Zaznamenejte hodnoty ve stejný okamžik a prohlédněte jejich historii kolem pozorovaného rozdílu:

| Hodnota | Význam |
| --- | --- |
| `hvac_mode` | Režim termostatu (`heat`, `cool`, `off`...). Sám o sobě neznamená, že je ventil aktivní. |
| `on_percent` | Požadavek výkonu algoritmu mezi 0 a 1: `0.4` odpovídá 40 %. |
| `valve_open_percent` | Procento požadavku zachované VTherm po filtrování, před převodem podle nastavení jednotlivých ventilů. Nemusí se rovnat odeslanému ani hlášenému otevření. |
| `last_sent_opening_value` | Poslední hodnota otevření odeslaná pro ventil nebo zpracovaná jiným způsobem. U přímého řízení `over_climate` je v `vtherm_over_climate_valve.underlying_valves`; u `over_valve` s nastavením řízení ventilu v `vtherm_over_valve.underlying_valves`. |
| Stav entity `number` pro otevření | Otevření hlášené integrací zařízení do Home Assistant. Samo o sobě nezaručuje skutečnou mechanickou polohu ani průtok vody. Zkontrolujte také atributy `min` a `max`. |
| `hvac_action` | Aktivita odvozená VTherm z pozorovaných stavů, například `heating`, `cooling`, `idle` nebo `off`. Neměří přímo vyrobené teplo. |
| `specific_states` | Porovnejte `should_device_be_active` s `is_device_active` a zkontrolujte `device_actives`, `devices_calling_for_boiler`, `messages`, `hvac_off_reason` a `is_sleeping`. Seznamy určují příslušná zařízení. |

U `over_climate` s přímým řízením zkontrolujte také **režim** a `hvac_action` zařízení `climate` přiřazeného ke každému ventilu. Při více ventilech porovnejte jednotlivé entity: minimální a maximální hodnoty odpovídají pořadí podkladových zařízení a stejný požadavek může vést k různému otevření.

### Jak fungují prahy ventilu

| Nastavení | Účinek |
| --- | --- |
| Regulační práh (`auto_regulation_dpercent`, též `regulation_threshold`) | Filtruje malé změny požadavku; nový požadavek pod prahem se nastaví na nulu. U `over_climate` s přímým řízením také zvýší efektivní práh otevření, pokud je vyšší než nastavený práh. Efektivní hodnota je v `vtherm_over_climate_valve.valve_regulation.opening_threshold_degree`. |
| Minimální doba regulace (`auto_regulation_period_min`) | Může oddálit změnu zachovaného požadavku. Porovnejte `last_calculation_timestamp`; některé vynucené příkazy toto čekání obcházejí. |
| Práh otevření (`opening_threshold_degree`, též `opening_threshold`) | Kladný požadavek **pod** tímto prahem používá zavřenou polohu. Při rovnosti převod použije rozsah otevření. Práh se vztahuje k požadavku, nikoli přímo k pozorovanému otevření. |
| Maximální zavření (`max_closing_degree`) | Zavřená poloha odpovídá `100 - max_closing_degree`: při hodnotě 90 může být otevření 10 % normální i bez požadavku. |
| Minimální a maximální otevření (`min_opening_degrees` a `max_opening_degrees`) | Určují rozsah převodu pro každý ventil. Převod interpoluje mezi těmito mezemi, respektuje i dolní mez zavření a výsledek zaokrouhluje; nejde jen o přičtení minima nebo omezení maxima. Mohou se uplatnit i meze entity. |

Například u jednoho ventilu s efektivním prahem otevření 5 %, minimem 0 %, maximem 100 % a maximálním zavřením 100 % vede zachovaný požadavek 12 % k příkazu otevření asi 7 %. Při stejných mezích a prahu 0 % by příkaz činil 12 %. Nastavení regulačního prahu na 0 může rozdíl zmenšit, ale také zvýšit počet příkazů: před změnou nastavení zohledněte své zařízení.

Další příklad: při `max_closing_degree` 80 je dolní mez 20 %. Požadavek pod prahem tedy může vést k otevření 20 %, přestože je ventil považován za neaktivní. I při rovnosti s prahem otevření může příkaz zůstat na této mezi, pokud ji vypočtený převod nepřekročí.

### Hledání příčiny rozdílu

1. **Vypočtený požadavek a `valve_open_percent` se liší**: zkontrolujte regulační práh, dobu regulace a čas poslední regulace. Malá změna může být odfiltrována a příkaz odložen. Zkontrolujte také omezení výkonu a bezpečnostní režimy či omezení uvedená v `specific_states.messages`.
2. **`valve_open_percent` a příkaz se liší**: zkontrolujte **efektivní** práh otevření, maximální zavření, minimální a maximální otevření daného ventilu a meze `min` a `max` jeho entity. Rozdíl může být běžným výsledkem výše uvedeného převodu. Při přímém řízení může příkaz ventilu také upravit nebo převzít plugin.
3. **Příkaz a stav entity otevření se liší**: ověřte správnou konfiguraci entity a zda není `unknown` ani `unavailable`. Prohlédněte historii a poskytněte zařízení čas na přijetí a nahlášení příkazu. Zkontrolujte také komunikaci, automatizace či pluginy působící na entitu a logy integrace zařízení. Shoda stavu `number` s příkazem nedokazuje mechanický pohyb ventilu.
4. **Ventil je otevřený, ale `hvac_action` je `idle` nebo `off`**: porovnejte hlášené otevření s `100 - max_closing_degree`. Při této hodnotě nebo pod ní není ventil považován za aktivní, i když není na 0 %. U `over_valve` může tuto mez aktivity zvýšit minimum entity. Zkontrolujte také režim, `is_sleeping` a při přímém řízení režim přiřazeného `climate`. V režimu spánku může VTherm požadovat otevření a zároveň zobrazovat `off`; během rekalibrace ventilů s přímým řízením se také zobrazuje `off`.
5. **`hvac_action` je `heating` nebo `cooling`, ale požadavek vypadá malý nebo nulový**: aktivita závisí na **hlášeném** otevření, nejen na aktuálním požadavku. Příkaz zavření může čekat nebo nebyl proveden. Porovnejte hodnoty v historii. Při přímém řízení se může lišit i `hvac_action` podkladového `climate` od hodnoty VTherm, který zohledňuje hlášené otevření a režim `climate`; některá zařízení hodnotí vlastní aktivitu podle vnitřní teploty.
6. **Ventil je aktivní, ale centrální kotel se nespustí**: pozorovaná aktivita a požadavek kotle se liší. Při přímém řízení vyžaduje požadavek kotle mimo jiné režim VTherm `heat` nebo `cool`, kladný vypočtený požadavek, aktivní ventil a přiřazené `climate`, které není známé jako `off`. Porovnejte `device_actives` a `devices_calling_for_boiler` a poté zkontrolujte účast VTherm a prahy kotle v [části o centrálním kotli](#centrální-kotel-nefunguje).
7. **Hodnoty zůstávají nesourodé nebo nedostupné**: zkontrolujte atributy VTherm `is_ready`, `not_initialized_entities` a `unavailable_underlying_entities`. Zaznamenejte typ VTherm, nastavení, hodnoty a časy a potom [stáhněte logy](feature-logs-collector.md) z daného období. Před sdílením odstraňte osobní údaje.

Podrobnosti o konfiguraci najdete v části [`over_valve`](over-valve.md#řízení-otevření-ventilu) nebo [přímé řízení ventilu](self-regulation.md#samo-regulace-přímým-ovládáním-ventilu).

## Radiátor topí, i když je překročena cílová teplota, nebo netopí, když je teplota místnosti výrazně pod cílem

### Typ `over_switch` nebo `over_valve`
U VTherm `over_switch` nebo `over_valve` zkontrolujte naměřené teploty, vypočtený požadavek a nastavení algoritmu. Pro nastavení TPI viz [algoritmus TPI](algorithms.md). U ventilu zkontrolujte také [rozdíly mezi požadavkem a otevřením](#procento-vtherm-a-stupeň-otevření-ventilu-se-liší).

### Typ `over_climate`
Při přímém řízení ventilu nejprve zkontrolujte [rozdíly mezi požadavkem a otevřením](#procento-vtherm-a-stupeň-otevření-ventilu-se-liší).

Bez přímého řízení ventilu se podkladové `climate` reguluje samo podle cílové teploty zaslané VTherm. Pokud radiátor topí nad cílovou teplotou, zkontrolujte vnitřní měření zařízení: může se lišit od teploty v místnosti, zejména je-li senzor blízko topného prvku.

Příklady diskusí na tato témata: [#348](https://github.com/jmcollin78/versatile_thermostat/issues/348), [#316](https://github.com/jmcollin78/versatile_thermostat/issues/316), [#312](https://github.com/jmcollin78/versatile_thermostat/discussions/312), [#278](https://github.com/jmcollin78/versatile_thermostat/discussions/278)

Pro vyřešení tohoto problému je VTherm vybaven funkcí zvanou samo-regulace, která mu umožňuje upravit setpoint zaslaný podkladovému zařízení, dokud není setpoint splněn. Tato funkce kompenzuje zkreslení vnitřních teplotních senzorů. Pokud je zkreslení značné, regulace by měla být také značná. Viz [Samo-regulace](self-regulation.md) pro konfiguraci samo-regulace.

## Úprava parametrů detekce otevřených oken v auto režimu

Pokud nemůžete nakonfigurovat funkci automatické detekce otevřených oken (viz [auto](feature-window.md#auto-mode)), můžete zkusit upravit parametry algoritmu vyhlazování teploty.
Automatická detekce otevřených oken je totiž založena na výpočtu sklonu teploty. Aby se zabránilo artefaktům způsobeným nepřesným teplotním senzorem, tento sklon se vypočítává pomocí teploty vyhlazené algoritmem nazvaným Exponential Moving Average (EMA).
Tento algoritmus má 3 parametry:
1. `lifecycle_sec`: doba v sekundách uvažovaná pro vyhlazování. Čím vyšší je, tím hladší bude teplota, ale také se zvýší zpoždění detekce.
2. `max_alpha`: pokud jsou dvě čtení teploty časově vzdálená, druhé bude mít mnohem větší váhu. Tento parametr omezuje váhu čtení, které přijde dlouho po předchozím. Tato hodnota musí být mezi 0 a 1. Čím nižší je, tím méně se berou v úvahu vzdálená čtení. Výchozí hodnota je 0.5, což znamená, že nové čtení teploty nikdy nebude vážit více než polovina klouzavého průměru.
3. `precision`: počet číslic za desetinnou čárkou zachovaných pro výpočet klouzavého průměru.

Pro změnu těchto parametrů musíte upravit soubor `configuration.yaml` a přidat následující sekci (hodnoty níže jsou výchozí hodnoty):

```yaml
versatile_thermostat:
  short_ema_params:
    max_alpha: 0.5
    halflife_sec: 300
    precision: 2
```

Tyto parametry jsou citlivé a poměrně obtížné na úpravu. Použijte je prosím pouze pokud víte, co děláte, a pokud vaše čtení teploty již nejsou vyhlazená.

## Proč můj Versatile Thermostat přechází do bezpečnostního režimu?

Bezpečnostní režim je dostupný pro typy VTherm `over_switch`, `over_valve` a `over_climate` s přímým řízením ventilu nebo synchronizací teploty zařízení. Nastává, když jeden ze dvou teploměrů (poskytujících teplotu místnosti nebo vnější teplotu) neposlal hodnotu déle než `safety_delay_min` minut (a u proporcionálních typů byl požadavek na vytápění alespoň `safety_min_on_percent`). U synchronizovaného `over_climate` bezpečnostní režim zastaví odesílání neaktuální teploty do zařízení až do přijetí nového měření. Viz [bezpečnostní režim](feature-advanced.md#safety-mode)

Protože algoritmus spoléhá na měření teploty, pokud je VTherm už nedostává, existuje riziko přehřátí a požáru. Aby se tomu zabránilo, když jsou detekované výše uvedené podmínky, vytápění je omezeno na parametr `safety_default_on_percent`. Tato hodnota by proto měla být rozumně nízká (10% je dobrá hodnota). Pomáhá vyhnout se požáru při současném zabránění úplnému vypnutí radiátoru (riziko zamrznutí). U termostatů `over_climate` s přímou regulací ventilu je otevření ventilu rovněž omezeno na `safety_default_on_percent` (nebo se vypne při 0 %); u termostatů `over_climate` se synchronizací teploty zařízení přestane VTherm odesílat zastaralá měření a předává původní cílovou teplotu, dokud nepřijde nové měření (nebo se vypne, pokud je `safety_default_on_percent` 0 %).

Všechny tyto parametry jsou konfigurovány na poslední stránce konfigurace VTherm: "Pokročilá nastavení".

### Jak detekovat bezpečnostní režim?
Prvním příznakem je neobvykle nízká teplota s krátkým a konzistentním časem vytápění během každého cyklu.
Příklad:

[security mode](images/security-mode-symptome1.png)

Pokud máte nainstalovanou [Versatile Thermostat UI Card](https://github.com/jmcollin78/versatile-thermostat-ui-card), postižený VTherm se zobrazí takto:

[security mode UI Card](images/security-mode-symptome2.png)

Můžete také zkontrolovat atributy VTherm pro data posledních přijatých hodnot. **Atributy jsou dostupné v Developer Tools / States**.

Příklad:

```yaml
security_state: true
last_temperature_datetime: "2023-12-06T18:43:28.346010+01:00"
last_ext_temperature_datetime: "2023-12-06T13:04:35.164367+01:00"
last_update_datetime: "2023-12-06T18:43:28.351103+01:00"
...
safety_delay_min: 60
```

Můžeme vidět, že:
1. VTherm je skutečně v bezpečnostním režimu (`security_state: true`),
2. Aktuální čas je 06/12/2023 v 18:43:28 (`last_update_datetime: "2023-12-06T18:43:28.351103+01:00"`),
3. Čas posledního příjmu teploty místnosti je 06/12/2023 v 18:43:28 (`last_temperature_datetime: "2023-12-06T18:43:28.346010+01:00"`), takže je aktuální,
4. Čas posledního příjmu vnější teploty je 06/12/2023 v 13:04:35 (`last_ext_temperature_datetime: "2023-12-06T13:04:35.164367+01:00"`). Vnější teplota má zpoždění více než 5 hodin, což spustilo bezpečnostní režim, protože práh je nastaven na 60 minut (`safety_delay_min: 60`).

### Jak být upozorněn, když se to stane?
VTherm pošle událost, jakmile se to stane, a znovu na konci bezpečnostního upozornění. Tyto události můžete zachytit v automatizaci a poslat upozornění, blikat světlem, spustit sirénu atd. To je na vás.

Pro zpracování událostí generovaných VTherm viz [Události](#události).

### Jak to opravit?
Závisí to na příčině problému:
1. Pokud je senzor vadný, měl by být opraven (vyměnit baterie, změnit jej, zkontrolovat weather integraci, která poskytuje vnější teplotu atd.),
2. Pokud je parametr `safety_delay_min` příliš malý, může generovat mnoho falešných upozornění. Správná hodnota je kolem 60 minut, zejména pokud máte teplotní senzory na baterie. Viz [moje nastavení](tuning-examples.md#battery-powered-temperature-sensor),
3. Některé teplotní senzory neposílají měření, pokud se teplota nezměnila. Takže pokud teplota zůstává velmi stabilní po dlouhou dobu, bezpečnostní režim se může spustit. To není velký problém, protože se deaktivuje, jakmile VTherm obdrží novou teplotu. Na některých teploměrech (např. TuYa nebo Zigbee) můžete vynutit maximální zpoždění mezi dvěma měřeními. Maximální zpoždění by mělo být nastaveno na hodnotu nižší než `safety_delay_min`,
4. Jakmile je teplota znovu přijata, bezpečnostní režim se vypne a předchozí preset, cílová teplota a hodnoty režimu budou obnoveny.
5. Pokud je vnější teplotní senzor vadný, můžete zakázat spuštění bezpečnostního režimu, protože má minimální dopad na výsledky. Viz [zde](feature-advanced.md#safety-mode).

## Použití skupiny osob jako senzoru přítomnosti

Bohužel skupiny osob nejsou rozpoznány jako senzory přítomnosti. Proto je nemůžete použít přímo ve VTherm.
Obejití je vytvoření šablony binárního senzoru s následujícím kódem:

Soubor `template.yaml`:

```yaml
- binary_sensor:
    - name: maison_occupee
      unique_id: maison_occupee
      state: "{{is_state('person.person1', 'home') or is_state('person.person2', 'home') or is_state('input_boolean.force_presence', 'on')}}"
      device_class: occupancy
```

V tomto příkladu si všimněte použití `input_boolean` nazvaného `force_presence`, který nutí senzor na `True`, čímž nutí jakýkoli VTherm, který jej používá, mít aktivní přítomnost. To lze použít například pro spuštění předehřívání domu při odchodu z práce nebo když je v HA přítomna nerozpoznaná osoba.

Soubor `configuration.yaml`:

```yaml
...
template: !include templates.yaml
...
```

## Povolení logů pro Versatile Thermostat

Někdy budete muset povolit logy pro jemné doladění vaší analýzy. Upravte soubor `logger.yaml` v konfiguraci a nakonfigurujte logy takto:

```yaml
default: xxxx
logs:
  custom_components.versatile_thermostat: info
```
Musíte znovu načíst YAML konfiguraci (Developer Tools / YAML / Reload all YAML configuration) nebo restartovat Home Assistant, aby se tato změna projevila.

Pozor, v debug režimu je Versatile Thermostat velmi podrobný a může rychle zpomalit Home Assistant nebo nasytit váš pevný disk. Pokud přepnete do debug režimu pro analýzu anomálií, udělejte to pouze po dobu potřebnou k reprodukci chyby a debug režim okamžitě poté zakažte.

## VTherm nesleduje změny setpointu provedené přímo na podkladovém zařízení (`over_climate`)

Toto chování není součástí jádra _VTherm_. Zajišťuje jej plugin [`vtherm_follow_device_changes`](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_follow_device_changes), který přenáší změny žádané teploty provedené na podkladovém zařízení zpět do termostatu.

## VTherm automaticky přepíná do režimu 'Chlazení' nebo 'Vytápění'

Některá reverzibilní tepelná čerpadla mají režimy, které umožňují tepelnému čerpadlu rozhodnout, zda topit nebo chladit. Tyto režimy jsou označeny jako 'Auto' nebo 'Heat_cool' v závislosti na značce. Tyto dva režimy by neměly být používány s _VTherm_, protože algoritmy _VTherm_ vyžadují explicitní znalost toho, zda je systém v režimu vytápění nebo chlazení, což tyto režimy neposkytují.

Měli byste používat pouze následující režimy: `Heat`, `Cool`, `Off` nebo volitelně `Fan` (ačkoli `Fan` nemá s _VTherm_ praktický účel).

## Detekce otevřených oken nebrání změnám preset

Skutečně, změny preset při otevřeném okně jsou brány v úvahu a to je očekávané chování.
Pokud je režim akce nastaven na _Vypnout_ nebo _Pouze ventilátor_, změna preset a úprava cílové teploty se aplikuje okamžitě. Protože je zařízení buď vypnuto nebo v režimu pouze ventilátoru, není riziko vytápění venku. Když se režim zařízení přepne na Vytápění nebo Chlazení, preset a teplota budou aplikovány a používány.

Pokud je režim akce nastaven na _Ochrana proti mrazu_ nebo _Eco_, teplota preset se aplikuje, **ale samotný preset zůstává nezměněn**. To umožňuje změny preset při otevřeném okně bez změny cílové teploty, která zůstává jak naprogramována v režimu akce.

### Příklad:
1. **Počáteční stav**: Okno zavřeno, režim akce nastaven na _Ochrana proti mrazu_, preset na Comfort a cílová teplota na 19°C.
2. **Okno se otevře a systém čeká**: Preset zůstává na Comfort, **ale cílová teplota se přepne na 10°C** (ochrana proti mrazu). Tento stav může vypadat nekonzistentně, protože zobrazený preset neodpovídá aplikované cílové teplotě.
3. **Změna preset na Boost** (uživatelem nebo Schedulerem): Preset se přepne na Boost, ale cílová teplota zůstává na 10°C (ochrana proti mrazu). Tento stav může také vypadat nekonzistentně.
4. **Okno se zavře**: Preset zůstává na Boost a cílová teplota se změní na 21°C (Boost). Nekonzistence zmizí a uživatelova změna preset se správně aplikuje.
