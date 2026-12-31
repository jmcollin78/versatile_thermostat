# Ovládání centrálního kotle

- [Ovládání centrálního kotle](#ovládání-centrálního-kotle)
  - [Princip](#princip)
    - [Příspěvek výkonu kotli](#příspěvek-výkonu-kotli)
  - [Konfigurace](#konfigurace)
    - [Jak najít správnou akci?](#jak-najít-správnou-akci)
  - [Rozhodování pluginem](#rozhodování-pluginem)
  - [Události](#události)
  - [Varování](#varování)

Můžete ovládat centralizovaný kotel. Pokud je možné spustit nebo zastavit kotel z Home Assistant, Versatile Thermostat jej bude moci přímo ovládat.

## Princip
Základní princip je následující:
1. Přidá se nová entita typu `binary_sensor`, pojmenovaná ve výchozím nastavení `binary_sensor.central_boiler`.
2. V konfiguraci _VTherm_ specifikujete, zda by _VTherm_ měl ovládat kotel. V heterogenní instalaci by některé _VTherm_ měly ovládat kotel a jiné ne. Proto musíte v každé konfiguraci _VTherm_ uvést, zda ovládá kotel. Každému _VTherm_, který kotel ovládá, lze přiřadit výkon.
3. `binary_sensor.central_boiler` poslouchá změny stavu zařízení _VTherm_ označených jako ovládající kotel.
4. Když počet zařízení ovládaných _VTherm_, která požadují vytápění (tj. když se jejich `hvac_action` změní na `Heating`), dosáhne konfigurovatelného prahu, **nebo** když součet požadovaných výkonů dosáhne prahu výkonu, `binary_sensor.central_boiler` se zapne `on` a **pokud byla nakonfigurována aktivační služba, tato služba se zavolá**.
5. Pokud již není dosažen žádný z nenulových prahů, `binary_sensor.central_boiler` se vypne `off` a **pokud byla nakonfigurována deaktivační služba, tato služba se zavolá**.
6. Máte přístup ke čtyřem entitám:
   - Entita typu `number`, pojmenovaná ve výchozím nastavení `number.boiler_activation_threshold`, která udává aktivační práh. Tento práh je počet zařízení (radiátorů) požadujících vytápění.
   - Entita typu `sensor`, pojmenovaná ve výchozím nastavení `sensor.nb_device_active_for_boiler`, která zobrazuje počet zařízení požadujících vytápění. Například _VTherm_ se 4 ventily, z nichž 3 požadují vytápění, způsobí, že tento senzor zobrazí 3. Počítají se pouze zařízení z _VTherm_ označených pro ovládání centrálního kotle.
  - Entita typu `number` s názvem `number.boiler_power_activation_threshold`, která udává práh požadovaného výkonu. Pokud součet výkonů požadovaných zařízeními _VTherm_ označenými pro ovládání kotle dosáhne nebo překročí tento práh, kotel se aktivuje.
  - Entita typu `sensor` s názvem `sensor.total_power_active_for_boiler`, která zobrazuje naposledy vypočtený součet výkonů.

Kotel se aktivuje, jakmile je dosaženo nebo překročeno alespoň jedno ze dvou prahových hodnot: práh počtu aktivních podřízených zařízení **nebo** práh požadovaného výkonu. Jde o logickou podmínku „NEBO“. Nastavením prahu na nulu se příslušné kritérium deaktivuje.

> **Poznámka k prahu počtu aktivních podřízených zařízení:** U termostatů `over_climate`, včetně přímé regulace ventilů, se počítají zařízení v `devices_calling_for_boiler`, nikoli zařízení v `device_actives`. Klimatický termostat řízený žádanou teplotou musí v podporovaném režimu hlásit tepelnou akci. Při přímé regulaci ventilů musí být VTherm v režimu HEAT nebo COOL, požadavek musí být kladný a aktivní ventil musí být spárován s klimatickým zařízením, které není vypnuté; režim spánku a rekalibrace zařízení vylučují. Ostatní typy termostatů zachovávají stávající počítání aktivních zařízení.

> **Poznámka k prahu výkonu:** U `over_climate` se do požadavku kotle započítá celá hodnota `mean_cycle_power`, pokud `devices_calling_for_boiler` není prázdné; jinak je příspěvek nulový. Filtr nemění hodnotu `mean_cycle_power` zobrazenou termostatem. Například zobrazených 300 W přispívá 0 W, když žádné zařízení kotel nepožaduje, a celými 300 W, když jej požaduje alespoň jedno zařízení; výkon se mezi zařízení nerozděluje. U ostatních typů termostatů založených na TPI může požadovaný výkon zůstat nenulový, i když prahové hodnoty otevření brání započítání ventilů jako aktivních.

Máte tedy vždy informace pro správu a úpravu spouštění kotle.

Všechny tyto entity jsou propojeny s centrální konfigurační službou:

![Entity ovládání kotle](images/entitites-central-boiler.png)

### Příspěvek výkonu kotli
Výpočet výkonu závisí na typu _VTherm_:
1. U termostatů založených na TPI kromě `over_climate` se aktivní výkon rovná nakonfigurovanému výkonu zařízení vynásobenému hodnotou `on_percent` z algoritmu TPI. Mění se tedy podle požadovaného výkonu vytápění. Výkony nemají jednotku; pro všechny _VTherm_ použijte stejnou jednotku.
2. U `over_climate` je příspěvek kotli buď celý, nebo nulový: odpovídá celé hodnotě `mean_cycle_power`, pokud je alespoň jedno podřízené zařízení uvedeno v `devices_calling_for_boiler`, jinak je nulový. Tento filtr ovlivňuje pouze příspěvek senzoru kotle, nikoli hodnotu `mean_cycle_power` zobrazenou termostatem.

## Konfigurace
Pro konfiguraci této funkce potřebujete centralizovanou konfiguraci (viz [Konfigurace](#konfigurace)) a zaškrtněte pole 'Přidat centrální kotel':

![Přidat centrální kotel](images/config-central-boiler-1.png)

Na další stránce můžete poskytnout konfiguraci pro akce (např. služby), které se mají volat při zapnutí/vypnutí kotle:

![Přidat centrální kotel](images/config-central-boiler-2.png)

Akce (např. služby) se konfigurují podle popisu na stránce:
1. Obecný formát je `entity_id/service_id[/attribute:value]` (kde `/attribute:value` je volitelné).
2. `entity_id` je název entity ovládající kotel ve formě `domain.entity_name`. Například: `switch.chaudiere` pro kotel ovládaný spínačem, nebo `climate.chaudière` pro kotel ovládaný termostatem, nebo jakákoli jiná entita, která umožňuje ovládání kotle (není žádné omezení). Můžete také přepínat vstupy (`helpers`) jako `input_boolean` nebo `input_number`.
3. `service_id` je název služby, která se má volat, ve formě `domain.service_name`. Například: `switch.turn_on`, `switch.turn_off`, `climate.set_temperature`, `climate.set_hvac_mode` jsou platné příklady.
4. Některé služby vyžadují parametr. To by mohla být 'HVAC Mode' pro `climate.set_hvac_mode` nebo cílová teplota pro `climate.set_temperature`. Tento parametr by měl být nakonfigurován ve formátu `attribute:value` na konci řetězce.

Příklady (přizpůsobte svému případu):
- `climate.chaudiere/climate.set_hvac_mode/hvac_mode:heat`: pro zapnutí termostat kotle v režimu vytápění.
- `climate.chaudiere/climate.set_hvac_mode/hvac_mode:off`: pro vypnutí termostat kotle.
- `switch.pompe_chaudiere/switch.turn_on`: pro zapnutí spínače napájejícího čerpadlo kotle.
- `switch.pompe_chaudiere/switch.turn_off`: pro vypnutí spínače napájejícího čerpadlo kotle.
- ...

### Použití šablony pro hodnotu
Hodnota (část za `atribut:`) může být šablona Home Assistant. Šablona se vyhodnocuje při každém odeslání příkazu: při aktivaci, deaktivaci i při každém keep-alive. Hodnota může obsahovat `/` a `:`.

Příklad pro kotel řízený pokojovým regulátorem, jehož požadovaná hodnota je relativní k jeho vlastní naměřené teplotě:
- aktivace: `climate.thermostat_hc1/climate.set_temperature/temperature:{{ state_attr('climate.thermostat_hc1', 'current_temperature') | float(20) + 1 }}`
- deaktivace: `climate.thermostat_hc1/climate.set_temperature/temperature:{{ state_attr('climate.thermostat_hc1', 'current_temperature') | float(20) - 2 }}`

> **Tip**
> Použijte `float(výchozí_hodnota)`, aby šablona nikdy neselhala, a zapněte keep-alive, aby požadovaná hodnota sledovala naměřenou teplotu. Pokud nelze šablonu vyhodnotit, příkaz se přeskočí a zapíše se chyba. Šablona, kterou nelze zkompilovat, je při ověření konfigurace odmítnuta.

### Jak najít správnou akci?
Pro nalezení správné akce je nejlepší jít do "Developer Tools / Services", vyhledat akci k zavolání, entitu k ovládání a jakékoli požadované parametry.
Klikněte na 'Call Service'. Pokud se váš kotel zapne, máte správnou konfiguraci. Pak přepněte do YAML režimu a zkopírujte parametry.

Příklad:

V "Developer Tools / Actions":

![Konfigurace služby](images/dev-tools-turnon-boiler-1.png)

V YAML režimu:

![Konfigurace služby](images/dev-tools-turnon-boiler-2.png)

Služba k nakonfigurování bude pak: `climate.sonoff/climate.set_hvac_mode/hvac_mode:heat` (všimněte si odstranění mezer v `hvac_mode:heat`).

Udělejte totéž pro službu vypnutí a jste připraveni.

## Rozhodování pluginem

Plugin postavený na balíčku [`vtherm_api`](https://github.com/jmcollin78/vtherm_api) může o kotli rozhodovat místo obou prahů. Kromě centrálního kotle nastaveného výše, s jeho akcí pro aktivaci nebo deaktivaci, se ve _VTherm_ pro to nic nenastavuje: plugin se zaregistruje sám a zaregistrovat se může jen jeden plugin. Dokud je zaregistrován:

1. _VTherm_ se při každém rozhodnutí ptá pluginu, zda má kotel topit. Plugin odpoví zapnout nebo vypnout, nebo nechá rozhodnutí na prazích,
2. _VTherm_ dál volá akce pro aktivaci a deaktivaci, používá zpoždění aktivace a keep-alive, aktualizuje `binary_sensor.central_configuration_central_boiler` a posílá níže popsané [události](#události): mění se jen to, kdo rozhoduje,
3. prahy rozhodují znovu, jakmile jim plugin rozhodnutí ponechá, selže nebo je odebrán. Vypnutí nemá zpoždění, takže opětovné načtení pluginu může kotel vypnout a znovu zapnout,
4. dokud centrální konfigurace není načtena (například během jejího opětovného načítání), plugin není dotazován a kotel si ponechá svůj stav. Pokud je centrální kotel v centrální konfiguraci vypnut, kotel v tomto stavu zůstane a nastavený keep-alive dál opakuje jeho poslední příkaz, dokud se centrální kotel znovu nezapne nebo se Home Assistant nerestartuje,
5. v lozích obsahuje řádek `NEW EVENT` ohlašující aktivaci nebo deaktivaci text `decided by` následovaný názvem modulu a třídy rozhodovače pluginu, pokud byla použita odpověď pluginu.

_VTherm_ k rozhodnutí pluginu nepřidává žádné vlastní pravidlo; například nekontroluje, zda nějaký radiátor požaduje topení. Ponechte prahy na hodnotách, které jsou samy o sobě bezpečné: převezmou řízení, kdykoli plugin nerozhoduje. Pluginy jsou uvedeny v [katalogu pluginů](https://www.versatile-thermostat.org/en/plugins/) na webu.

## Události

Každá úspěšná aktivace nebo deaktivace kotle odešle událost z Versatile Thermostat. To může být zachyceno automatizací, například pro upozornění na změnu.
Události vypadají takto:

Událost aktivace:
```yaml
event_type: versatile_thermostat_central_boiler_event
data:
  central_boiler: true
  entity_id: binary_sensor.central_boiler
  name: Central boiler
  state_attributes: null
origin: LOCAL
time_fired: "2024-01-14T11:33:52.342026+00:00"
context:
  id: 01HM3VZRJP3WYYWPNSDAFARW1T
  parent_id: null
  user_id: null
```

Událost vypnutí:
```yaml
event_type: versatile_thermostat_central_boiler_event
data:
  central_boiler: false
  entity_id: binary_sensor.central_boiler
  name: Central boiler
  state_attributes: null
origin: LOCAL
time_fired: "2024-01-14T11:43:52.342026+00:00"
context:
  id: 01HM3VZRJP3WYYWPNSDAFBRW1T
  parent_id: null
  user_id: null
```

## Varování

> ![Tip](images/tips.png) _*Poznámky*_
>
> Softwarové nebo domácí automatizační ovládání centrálního kotle může představovat rizika pro jeho správný provoz. Před použitím těchto funkcí se ujistěte, že váš kotel má správné bezpečnostní prvky a že fungují správně. Například zapnutí kotle se všemi uzavřenými ventily může vytvořit nadměrný tlak.
