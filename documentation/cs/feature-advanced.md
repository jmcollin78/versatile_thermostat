# Pokročilá konfigurace

- [Pokročilá konfigurace](#pokročilá-konfigurace)
  - [Pokročilá nastavení](#pokročilá-nastavení)
    - [Minimální doba aktivace](#minimální-doba-aktivace)
    - [Bezpečnostní režim](#bezpečnostní-režim)
  - [Dostupnost nástrojů LLM](#dostupnost-nástrojů-llm)
  - [Doba ručního přepsání](#doba-ručního-přepsání)
  - [Oprava nesprávného stavu zařízení](#oprava-nesprávného-stavu-zařízení)

Tato nastavení dolaďují provoz termostatu, zejména bezpečnostní mechanismus _VTherm_. Chybějící teplotní senzory (místnosti nebo venkovní) mohou představovat riziko pro váš domov. Pokud se například teplotní senzor zasekne na 10°C, _VTherm_ typu `over_climate` nebo `over_valve` bude nařizovat maximální vytápění podkladových zařízení, což by mohlo vést k přehřátí místnosti nebo dokonce k poškození majetku, v nejhorším případě k požáru.

Aby se tomu zabránilo, _VTherm_ zajišťuje, že teploměry pravidelně hlásí hodnoty. Pokud to nedělají, _VTherm_ přepne do speciálního režimu nazývaného Bezpečnostní režim. Tento režim zajišťuje minimální vytápění pro prevenci opačného rizika: úplně nevytápěného domova uprostřed zimy.

Výzva spočívá v tom, že některé teploměry—zejména ty na baterie—posílají aktualizace teploty pouze když se hodnota změní. Je zcela možné nedostávat teplotní aktualizace hodiny, aniž by teploměr selhal. Parametry níže umožňují jemné doladění prahových hodnot pro aktivaci Bezpečnostního režimu.

Pokud má váš teploměr atribut `last seen` indikující čas posledního kontaktu, můžete jej specifikovat v hlavních atributech _VTherm_ pro výrazné snížení falešných aktivací Bezpečnostního režimu. Viz [konfigurace](base-attributes.md#volba-základních-atributů) a [řešení problémů](troubleshooting.md#proč-můj-versatile-thermostat-přejde-do-režimu-bezpečnosti-).

Pro _VTherm_ typu `over_climate`, které regulují podle vlastního senzoru zařízení (bez přímého řízení ventilu a bez synchronizace interní teploty zařízení), je Bezpečnostní režim deaktivován, protože hrozí pouze nekomfortní teplota. Při přímém řízení ventilu nastaví Bezpečnostní režim otevření ventilu na `safety_default_on_percent`; při synchronizaci interní teploty zařízení zastaví odesílání neaktuální teploty místnosti, aby zařízení přešlo na vlastní senzor.

## Pokročilá nastavení

Formulář pokročilé konfigurace vypadá takto:

![image](images/config-advanced.png)

### Minimální doba aktivace

První prodleva (`minimal_activation_delay_sec`) v sekundách je minimální přijatelná doba pro zapnutí vytápění. Pokud je vypočítaná doba aktivace kratší než tato hodnota, vytápění zůstane vypnuté. Tento parametr se vztahuje pouze na _VTherm_ s cyklickým spouštěním `over_switch`. Pokud je doba aktivace příliš krátká, rychlé přepínání neumožní zařízení správně se zahřát.

### Minimální doba deaktivace

Prodleva (`minimal_deactivation_delay_sec`) v sekundách je minimální přijatelná doba pro vypnutí vytápění. Pokud je vypočítaná doba deaktivace kratší než tato hodnota, vytápění zůstane zapnuté.

### Bezpečnostní režim

Druhá prodleva (`safety_delay_min`) je maximální čas mezi dvěma teplotními měřeními předtím, než _VTherm_ přepne do Bezpečnostního režimu.

Třetí parametr (`safety_min_on_percent`) je minimální `on_percent`, pod kterým nebude Bezpečnostní režim aktivován. Toto nastavení zabraňuje aktivaci Bezpečnostního režimu, pokud ovládaný radiátor dostatečně netopí. V tomto případě není žádné fyzické riziko pro domov, pouze riziko přehřátí nebo nedotápění.
Nastavení tohoto parametru na `0.00` spustí Bezpečnostní režim bez ohledu na poslední nastavení topení, zatímco `1.00` nikdy nespustí Bezpečnostní režim (efektivně funkci deaktivuje). To může být užitečné pro přizpůsobení bezpečnostního mechanismu vašim specifickým potřebám.

Čtvrtý parametr (`safety_default_on_percent`) definuje `on_percent` používané, když termostat přepne do režimu `security`. Nastavení na `0` vypne termostat v Bezpečnostním režimu, zatímco nastavení na hodnotu jako `0.2` (20%) zajišťuje pokračování určitého vytápění, čímž se zabrání úplně zmrzlému domovu v případě selhání teploměru.

Je možné deaktivovat Bezpečnostní režim spouštěný chybějícími daty z venkovního teploměru. Protože venkovní teploměr má obvykle menší dopad na regulaci (závisí na vaší konfiguraci), nemusí být kritické, pokud není dostupný. Pro to přidejte následující řádky do vašeho `configuration.yaml`:

```yaml
versatile_thermostat:
...
    safety_mode:
        check_outdoor_sensor: false
```

Ve výchozím nastavení může venkovní teploměr spustit Bezpečnostní režim, pokud přestane posílat data. Pamatujte, že Home Assistant musí být restartován, aby se tyto změny projevily. Toto nastavení se vztahuje na všechny _VTherm_ sdílející venkovní teploměr.

> ![Tip](images/tips.png) _*Poznámky*_
> 1. Když teplotní senzor obnoví hlášení, preset bude obnoven na svou předchozí hodnotu.
> 2. Jsou vyžadovány dva teplotní zdroje: vnitřní a venkovní teploty. Oba musí hlásit hodnoty, jinak termostat přepne do presetem "security".
> 3. Je dostupná akce pro úpravu tří bezpečnostních parametrů. To může pomoci přizpůsobit Bezpečnostní režim vašim potřebám.
> 4. Pro normální použití by `safety_default_on_percent` mělo být nižší než `safety_min_on_percent`.
> 5. Pokud používáte UI kartu Versatile Thermostat (viz [zde](additions.md#better-with-the-versatile-thermostat-ui-card)), _VTherm_ v Bezpečnostním režimu je označen šedým překrytím zobrazujícím vadný teploměr a čas od jeho poslední aktualizace hodnoty: ![bezpečnostní režim](images/safety-mode-icon.png).

## Dostupnost nástrojů LLM

Volitelná položka `llm_mode` v sekci `versatile_thermostat` souboru `configuration.yaml` určuje, kde Home Assistant zpřístupní specializované nástroje VTherm a jejich pokyny.

| Režim | Assist a konverzační agenti | Oficiální server MCP Home Assistantu |
| --- | --- | --- |
| `all` (výchozí) | Dostupné | Dostupné |
| `mcp_only` | Nedostupné | Dostupné |
| `disabled` | Nedostupné | Nedostupné |

Pokud `llm_mode` vynecháte, platí výchozí režim. Režim `mcp_only` ponechá pokročilé nástroje klientům MCP a uvolní místo v kontextovém okně konverzačních modelů s omezeným kontextem.

```yaml
versatile_thermostat:
  llm_mode: mcp_only
```

Pokud už sekci `versatile_thermostat` máte, přidejte položku do ní. Poté restartujte Home Assistant, aby se nastavení načetlo.

Termostaty, regulace teploty, automatizace, standardní akce `climate.*` a vestavěné ovládání entit zpřístupněných pro Assist fungují ve všech režimech. Pro specializované nástroje VTherm nadále platí nastavení přístupu k entitám a oprávnění.

## Doba ručního přepsání

Parametr **Doba ručního přepsání** (`manual_override_duration_min`, v minutách) umožňuje, aby se _VTherm_ nějakou dobu po ruční změně cílové teploty automaticky vrátil k předchozímu presetu. Definuje se v centrální konfiguraci a lze ho přepsat ve vlastní pokročilé konfiguraci každého _VTherm_.

| Parametr                  | Popis                                                                                          | Výchozí hodnota |
| ------------------------- | ---------------------------------------------------------------------------------------------- | --------------- |
| **Doba ručního přepsání** | Doba v minutách, po které se ruční změna teploty vrátí na předchozí preset. `0` funkci vypíná. | 0               |

Podrobné chování viz [ruční přepsání s automatickým návratem](feature-timed-preset.md#ruční-přepsání-s-automatickým-návratem).

## Oprava nesprávného stavu zařízení

Volba `repair_incorrect_state` v pokročilé konfiguraci _VTherm_ zapíná automatickou kontrolu a opravu nesprávného stavu ovládaných zařízení. Ve výchozím nastavení je vypnutá. Pokud používáte centrální pokročilou konfiguraci, nastavte volbu v ní nebo její použití pro daný termostat vypněte.

Funkce porovnává skutečný stav s očekávaným stavem: zapnutí/vypnutí u spínačů, režim HVAC u zařízení `climate` a otevření u ventilů. Při zjištěném rozdílu znovu odešle odpovídající příkaz. Samotný rozdíl cílové teploty opravu nespouští.

Každé ovládané zařízení se kontroluje až po uplynutí nejméně 10 sekund od posledního úspěšně odeslaného příkazu tomuto objektu. Kontrola proběhne v následujícím existujícím řídicím cyklu; časté příkazy včetně keep-alive ji mohou odkládat neomezeně. Nový časovač se nevytváří a není zaručena maximální doba do opravy.

Funkce se aktivuje nejdříve 30 sekund po dokončení inicializace termostatu. Počet po sobě jdoucích oprav je omezen na 5, poté se opravy dočasně pozastaví. Stav funkce a počet pokusů jsou dostupné v atributech `is_repair_incorrect_state_configured` a `repair_incorrect_state_manager`.

Opětovné odeslání cílové teploty 2 sekundy po příkazu HEAT/COOL zůstává samostatným mechanismem, a to i po opravě režimu HVAC. Desetisekundová prodleva opravy tento mechanismus nemění.

