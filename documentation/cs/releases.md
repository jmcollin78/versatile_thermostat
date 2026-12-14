# Poznámky k vydáním

## Verze 12.1.1
> 1. **Oprava regrese čtení `model` z device info**: `model` device info se čte jedním helperem, který přijímá všechny podoby poskytované Home Assistantem — `DeviceInfo`, `ChildDeviceInfo` nebo prostý slovník — takže výběrové smyčky VTherm cizí climate entity přeskočí místo toho, aby vyhodily výjimku. Inicializace centrálních presetů, oznámení změny centrálního režimu, omezování výkonu v centrální správě výkonu a migrace auto-start/stop už neselžou, když nesouvisející climate entita publikuje prostý slovník nebo `ChildDeviceInfo`.

## Verze 12.1
> 1. **Migrace zastaralých rozhraní Home Assistant 2026.11 / 2026.12**: teplotní vlastnosti `ClimateEntity` byly migrovány na `native_*` (`native_temperature_unit`, `native_current_temperature`, `native_target_temperature`, `native_target_temperature_high`, `native_target_temperature_low`) při zachování veřejného kontraktu pro pluginy.
> 2. **Přejmenování entit na místě**: entity VTherm implementují `async_entity_id_changed`, takže je Home Assistant přejmenuje na místě místo jejich odebrání a znovuvytvoření; doprovodné entity a posluchači centrálního kotle automaticky sledují přejmenovaná ID entit.
> 3. **Opravy regulace a centrálního kotle**:
>    - **Auto TPI**: vyhodnocuje centrální kotel během fáze ON cyklu.
>    - **Centrální kotel**: zruší čekající aktivaci, když poptávka po vytápění klesne.
>    - **`over_climate`**: udržuje výpočet regulace během automatického zastavení, pokud o to požádá vlastník auto-start/stop.
>    - **`over_climate_valve`**: neposílá znovu požadovanou teplotu, kterou TRV již přijala.
>    - **`over_valve`**: vynutí přepočet ventilu při změně `hvac_mode`.
>    - **Krok teploty**: konfigurační formuláře odmítají nekladný krok teploty a uložené konfigurace s nulovým krokem jsou omezeny na výchozí hodnotu.

## Verze 11.0
> 1. **Auto TPI přepsáno** (viz [Auto TPI](feature-autotpi.md)):
>    - Kint se učí v oknech nárůstu teploty, jejichž délka se určuje podle rychlosti nárůstu, směrem k cílové rychlosti danou **dobou ohřevu** topného tělesa. Hlučná čidla nebo čidla s krokem 0,1 °C už Kint nesnižují.
>    - Kext se učí, když se místnost ustálí blízko požadované hodnoty, váženým průměrem. Průběžné učení Kext udržuje pevné vyhlazení a regulace ho používá hned.
>    - Konfigurace si ponechá pouze dobu ohřevu a průběžné učení Kext. Odstraněny jsou výkon topení, bootstrap, typ učení, pokročilá nastavení, agresivita a doba chlazení.
>    - Odstraněno: akce `auto_tpi_calibrate_capacity` a pole `allow_kint_boost_on_stagnation` / `allow_kext_compensation_on_overshoot` služby `set_auto_tpi_mode`. Upravte automatizace, které je používají.
>    - Koeficienty naučené dříve mohou být chybné (Kint často výrazně příliš nízký): oprava vyzve ke spuštění nové učební relace.
> 2. **Prahy TPI**: vysoký a nízký práh fungují jako hystereze pouze na teplotě a dále nezávisí na sklonu teploty.
> 3. **Zastaralé funkce v konfiguraci**: automatické spouštění/zastavení a detekce poruch vytápění jsou zastaralé a nahrazují je pluginy [`vtherm_auto_start_stop`](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_auto_start_stop) a [`vtherm_heating_failure_detection`](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection). Konfigurační formuláře a položky nabídky na to upozorňují a odkazují na katalog pluginů. Konfigurace v jádru funguje dál beze změny. Přepínač `Follow underlying temp change` u termostatů `over_climate` nyní poskytuje plugin [`vtherm_follow_device_changes`](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_follow_device_changes).

## Verze 9.3 (stabilní)
> 1. **Detekce zaseknutého ventilu**: významné vylepšení detekce poruch vytápění. Při anomálii u _VTherm_ typu `over_climate_valve` termostat diagnostikuje, zda je příčinou zaseknutý TRV ventil (zaseknutý otevřený/zavřený), a pošle `root_cause` v události. Více informací [zde](documentation/cs/feature-heating-failure-detection.md),
> 2. **Automatické opětovné zamčení po odemčení**: přidán parametr `auto_relock_sec` ve funkci zámku. Při nastavení se termostat po odemčení automaticky znovu zamkne po zadaném počtu sekund. Více informací [zde](documentation/cs/feature-lock.md),
> 3. **Opětovné odeslání příkazu**: nová funkce, která detekuje a opravuje nesoulad mezi požadovaným stavem termostatu a skutečným stavem podřízených zařízení. Pokud se příkaz neprovede správně, odešle se znovu. Více informací [zde](documentation/cs/feature-advanced.md),
> 4. **Obnovení časovaného presetu po restartu**: časovaný preset se po restartu termostatu nebo Home Assistant obnoví a pokračuje normálně. Více informací [zde](documentation/cs/feature-timed-preset.md),
> 5. **Přesnější řízení výkonu**: práh aktivace kotle (`power_activation_threshold`) nově přijímá desetinné hodnoty (0.1, 0.5, ...), což umožňuje jemnější řízení spotřeby. Více informací [zde](documentation/cs/feature-power.md),
> 6. **Zlepšení dostupnosti senzorů**: lepší určování dostupnosti teplotních senzorů přes metadata `last_updated` v Home Assistant.
> 7. **Háky pro podřízená zařízení (pluginy)**: správci funkcí z pluginů nyní mohou sledovat příkazy odeslané podřízeným zařízením (změna režimu HVAC, příkazy ventilu, výkon požadovaný a použitý plánovačem cyklů) pomocí volitelných háků `vtherm_api` 0.9.0. Ve VTherm není nic k nastavení. Další informace [zde](https://github.com/jmcollin78/versatile_thermostat/issues/2181).
> 8. **Pluginy mohou měnit některé příkazy**: s `vtherm_api` 0.10.0 mohou správci funkcí z pluginů změnit stupeň otevření zapisovaný do ventilu (nebo ventil zapsat sami), a upravit kalibrační offset. Ve VTherm není nic k nastavení.

## Verze 9.2
> 1. Nový způsob řízení cyklů topení/zastavení pro VTherm `over_switch`. Současný algoritmus má časový drift a první cykly nejsou optimální. To narušuje TPI a zejména auto-TPI. Nový `Cycle Scheduler` řeší tyto potíže. Tato změna je pro vás zcela transparentní,
> 2. Kolektor záznamů. Vaše žádosti o podporu často selhávají kvůli vaší schopnosti poskytnout záznamy v správném období, zaměřené na termostat s chybou a na správné úrovni záznamů. Jedná se zejména o obtížně reprodukovatelné chyby. Kolektor záznamů má za cíl vyřešit tuto potíž. Sbírá pro vás záznamy na pozadí na nejjemnější úrovni a akce (dříve služba) umožňuje jejich extrakci do souboru. Poté je můžete stáhnout a připojit k vaší žádosti o podporu. Analyzátor záznamů spojený s webovými stránkami – spuštěný ve verzi 9.1 (viz níže) – se přizpůsobuje, aby mohl tyto záznamy zpracovat. Více informací o kolektoru záznamů [zde](documentation/cs/feature-logs-collector.md),
> 3. Stabilizace verze 9.x. Hlavní verze 9 přinesla mnoho změn, které způsobily některé anomálie. Tato verze přináší poslední opravy týkající se verze 9.

## Verze 9.1
> 1. Nové logo. Inspirováno prací @Krzysztonek (viz [zde](https://github.com/jmcollin78/versatile_thermostat/pull/1598)), VTherm využívá novou funkci představenou v [HA 206.03](https://developers.home-assistant.io/blog/2026/02/24/brands-proxy-api/) pro změnu svého loga. Celý tým doufá, že se vám bude líbit. Užijte si to!
> 2. Webová stránka vytvořená @bontiv řeší jeden z hlavních problémů VTherm: dokumentaci. Tato stránka navíc umožňuje analyzovat vaše logy! Poskytněte své logy (v debug režimu) a budete je moci analyzovat, přiblížit konkrétní termostat, zaměřit se na určité období, filtrovat to, co vás zajímá, atd. Objevte tuto první verzi zde: [Versatile Thermostat Web site](https://www.versatile-thermostat.org/). Velké poděkování patří @bontiv za tuto skvělou práci.
> 3. Oficiální vydání funkce auto-TPI. Tato funkce vypočítává optimální hodnoty koeficientů pro algoritmus [TPI](documentation/cs/algorithms.md#algoritmus-tpi). Je třeba ocenit neuvěřitelnou práci @KipK a @gael1980 na tomto tématu. Pokud ji chcete používat, určitě si přečtěte dokumentaci.
> 4. VTherm se nyní opírá o stav hlášený podřízenými zařízeními v HA. Dokud všechna podřízená zařízení nemají v HA známý stav, VTherm zůstává deaktivovaný.

> * **Vydání 7.1**:
>   - Přepracování funkce odlehčení zátěže (správa výkonu). Odlehčení zátěže je nyní řízeno centrálně (dříve byl každý _VTherm_ autonomní). To umožňuje mnohem efektivnější správu a prioritizaci odlehčení zátěže na zařízeních, která jsou blízko setpointu. Všimněte si, že musíte mít centralizovanou konfiguraci se zapnutou správou výkonu, aby to fungovalo. Více informací [zde](./feature-power.md).

> * **Vydání 6.8**:
>   - Přidána nová metoda regulace pro Versatile Termostaty typu `over_climate`. Tato metoda, nazývaná 'Přímé ovládání ventilu', umožňuje přímé ovládání ventilu TRV a případně offset pro kalibraci vnitřního teploměru vašeho TRV. Tato nová metoda byla testována se Sonoff TRVZB a rozšířena na další typy TRV, kde lze ventil přímo ovládat prostřednictvím entit `number`. Více informací [zde](over-climate.md#lauto-régulation) a [zde](self-regulation.md#auto-régulation-par-contrôle-direct-de-la-vanne).

## **Vydání 6.5** :
  - Přidána nová funkce pro automatické zastavení a restart `VTherm over_climate` [585](https://github.com/jmcollin78/versatile_thermostat/issues/585)
  - Vylepšeno zpracování otvorů při spuštění. Umožňuje zapamatovat a přepočítat stav otvoru při restartu Home Assistant [504](https://github.com/jmcollin78/versatile_thermostat/issues/504)

## **Vydání 6.0** :
  - Přidány entity domény `number` pro konfiguraci teplot presetů [354](https://github.com/jmcollin78/versatile_thermostat/issues/354)
  - Kompletní přepracování konfiguračního menu pro odstranění teplot a použití menu místo konfiguračního tunelu [354](https://github.com/jmcollin78/versatile_thermostat/issues/354)

## **Vydání 5.4** :
  - Přidán teplotní krok [#311](https://github.com/jmcollin78/versatile_thermostat/issues/311),
  - Přidány regulační prahy pro `over_valve` pro prevenci nadměrného vybíjení baterie pro TRV [#338](https://github.com/jmcollin78/versatile_thermostat/issues/338),
  - Přidána možnost použití vnitřní teploty TRV pro vynucení auto-regulace [#348](https://github.com/jmcollin78/versatile_thermostat/issues/348),
  - Přidána funkce keep-alive pro `over_switch` VTherms [#345](https://github.com/jmcollin78/versatile_thermostat/issues/345)

<details>
<summary>Starší vydání</summary>

> * **Vydání 5.3** : Přidána funkce pro ovládání centrálního kotle [#234](https://github.com/jmcollin78/versatile_thermostat/issues/234) - více informací zde: [Ovládání centrálního kotle](#le-contrôle-dune-chaudière-centrale). Přidána možnost deaktivace bezpečnostního režimu pro externí teploměr [#343](https://github.com/jmcollin78/versatile_thermostat/issues/343)
> * **Vydání 5.2** : Přidán `central_mode` pro centrální ovládání všech VTherms [#158](https://github.com/jmcollin78/versatile_thermostat/issues/158).
> * **Vydání 5.1** : Omezení hodnot posílaných do ventilů a do podkladové klimatické teploty.
> * **Vydání 5.0** : Přidána centrální konfigurace pro kombinování konfigurovatelných atributů [#239](https://github.com/jmcollin78/versatile_thermostat/issues/239).
> * **Vydání 4.3** : Přidán auto-ventilátor režim pro typ `over_climate` pro aktivaci ventilace při velkém teplotním rozdílu [#223](https://github.com/jmcollin78/versatile_thermostat/issues/223).
> * **Vydání 4.2** : Sklon teplotní křivky je nyní vypočítán v °/hodinu místo °/min [#242](https://github.com/jmcollin78/versatile_thermostat/issues/242). Opravena automatická detekce otevření přidáním vyhlazení teplotní křivky.
> * **Vydání 4.1** : Přidán **Expertní** regulační režim, kde uživatelé mohou specifikovat své vlastní parametry auto-regulace místo používání předprogramovaných [#194](https://github.com/jmcollin78/versatile_thermostat/issues/194).
> * **Vydání 4.0** : Přidána podpora pro **Versatile Thermostat UI Card**. Viz [Versatile Thermostat UI Card](https://github.com/jmcollin78/versatile-thermostat-ui-card). Přidán **Pomalý** regulační režim pro topná zařízení s pomalou latencí [#168](https://github.com/jmcollin78/versatile_thermostat/issues/168). Změněno jak **se vypočítává výkon** pro VTherms s více podkladovými zařízeními [#146](https://github.com/jmcollin78/versatile_thermostat/issues/146). Přidána podpora pro AC a Heat pro VTherms prostřednictvím spínače [#144](https://github.com/jmcollin78/versatile_thermostat/pull/144)
> * **Vydání 3.8**: Přidána funkce **auto-regulace** pro termostaty `over_climate` regulované podkladovou klimatizací. Viz [Auto-regulace](#lauto-régulation) a [#129](https://github.com/jmcollin78/versatile_thermostat/issues/129). Přidána **možnost invertovat ovládání** pro termostaty `over_switch` pro řešení instalací s pilotním vodičem a diodou [#124](https://github.com/jmcollin78/versatile_thermostat/issues/124).
> * **Vydání 3.7**: Přidán typ Versatile Thermostat `over_valve` pro přímé ovládání ventilu TRV nebo jakéhokoli jiného zařízení typu dimmer pro vytápění. Regulace se provádí přímo úpravou procenta otevření podkladové entity: 0 znamená, že ventil je vypnutý, 100 znamená, že ventil je plně otevřený. Viz [#131](https://github.com/jmcollin78/versatile_thermostat/issues/131). Přidána funkce obejití pro detekci otevření [#138](https://github.com/jmcollin78/versatile_thermostat/issues/138). Přidána podpora slovenského jazyka.
> * **Vydání 3.6**: Přidán parametr `motion_off_delay` pro vylepšení zpracování detekce pohybu [#116](https://github.com/jmcollin78/versatile_thermostat/issues/116), [#128](https://github.com/jmcollin78/versatile_thermostat/issues/128). Přidán AC režim (klimatizace) pro `over_switch` VTherm. Připraven GitHub projekt pro usnadnění příspěvků [#127](https://github.com/jmcollin78/versatile_thermostat/issues/127)
> * **Vydání 3.5**: Možné více termostatů v režimu "thermostat over climate" [#113](https://github.com/jmcollin78/versatile_thermostat/issues/113)
> * **Vydání 3.4**: Oprava chyb a vystavení teplot presetů pro AC režim [#103](https://github.com/jmcollin78/versatile_thermostat/issues/103)
> * **Vydání 3.3**: Přidán režim klimatizace (AC). Tato funkce vám umožňuje používat AC režim vašeho podkladového termostatu. Pro použití musíte zaškrtnout možnost "Použít AC režim" a definovat teplotní hodnoty pro presety a away presety.
> * **Vydání 3.2** : Přidána možnost ovládat více spínačů ze stejného termostatu. V tomto režimu jsou spínače spouštěny s prodlevou pro minimalizaci výkonu požadovaného v daném čase (minimalizace období překrývání). Viz [Konfigurace](#sélectionnez-des-entités-pilotées)
> * **Vydání 3.1** : Přidána detekce otevření okna/dveří poklesem teploty. Tato nová funkce automaticky zastaví radiátor, když teplota náhle klesne. Viz [Auto režim](#le-mode-auto)
> * **Hlavní vydání 3.0** : Přidáno zařízení termostatu a přidružené senzory (binární i nebinární). Mnohem blíže filozofii Home Assistant, nyní máte přímý přístup k energii spotřebované radiátorem řízeným termostatem a mnoha dalším senzorům užitečným pro vaše automatizace a dashboardy.
> * **Vydání 2.3** : Přidáno měření výkonu a energie pro radiátor řízený termostatem.
> * **Vydání 2.2** : Přidána bezpečnostní funkce pro prevenci ponechání radiátoru topícího donekonečna v případě selhání teploměru.
> * **Hlavní vydání 2.0** : Přidán termostat "over climate" umožňující transformovat jakýkoli termostat na Versatile Thermostat a získat všechny jeho funkce.

</details>

> ![Tip](images/tips.png) _*Poznámky*_
>
> Kompletní poznámky k vydáním jsou k dispozici na [GitHubu integrace](https://github.com/jmcollin78/versatile_thermostat/releases/).
