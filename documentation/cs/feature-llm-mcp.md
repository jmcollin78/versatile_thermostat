# Versatile Thermostat + Home Assistant MCP

**Versatile Thermostat (VTherm)** poskytuje specializované nástroje a instrukce pro Assist API Home Assistanta. Klienti k nim mohou přistupovat přes konverzačního agenta Home Assistanta nebo oficiální MCP server Home Assistanta, podle `llm_mode`.

Balíček `llm/` nabízí:

- 6 nástrojů pro čtení/diagnostiku, logy a historii;
- 3 jednoduché akční nástroje: teplota, preset a režim HVAC;
- 2 nástroje TPI pouze pro čtení a 1 explicitní nástroj TPI pro zápis;
- popisy a instrukce použitelné ve **francouzštině a angličtině**;
- odkazy na dokumentaci VTherm, sběrač logů a analyzátor logů pro řešení problémů.

> Soubor nevytváří vlastní MCP server. Používá nativní platformu LLM Home Assistanta a oficiální **Model Context Protocol Server** pak tyto nástroje zpřístupní MCP klientům.

---

## 1. Soubory integrace

Následující moduly musí být přítomny společně v adresáři integrace:

```text
/config/custom_components/versatile_thermostat/llm/__init__.py
/config/custom_components/versatile_thermostat/llm/diagnostics.py
/config/custom_components/versatile_thermostat/llm/diagnostic_time.py
/config/custom_components/versatile_thermostat/llm/exposure.py
/config/custom_components/versatile_thermostat/llm/central_configuration.py
/config/custom_components/versatile_thermostat/recorder_export.py
/config/custom_components/versatile_thermostat/tpi_history.py
/config/custom_components/versatile_thermostat/tpi_regulation.py
/config/custom_components/versatile_thermostat/tpi_identification.py
```

Celou integraci instalujte z jediné revize, aby její schéma konfigurace a moduly LLM odpovídaly jeden druhému. `TPIHistory` spravuje kontext Home Assistanta a zdroje jednoho termostatu, zatímco `TPIIdentification` spravuje svou mřížku a parametry analýzy; oba moduly `llm/diagnostic*` zajišťují čtení logů a pluginů.

Struktura adresářů:

```text
/config/custom_components/versatile_thermostat/
├── __init__.py
├── climate.py
├── const.py
├── manifest.json
├── ...
├── llm/
│   ├── __init__.py
│   ├── diagnostics.py
│   ├── diagnostic_time.py
│   ├── central_configuration.py
│   └── exposure.py
├── recorder_export.py
├── tpi_history.py
├── tpi_regulation.py
└── tpi_identification.py
```

Pro deklaraci platformy `llm` nemusíte upravovat `manifest.json`.

Home Assistant objevuje platformy integrací dynamicky a soubor `llm/__init__.py` načte na vyžádání, když API LLM potřebuje nástroje integrace.

Po zkopírování souborů proveďte **úplný restart Home Assistanta**.

---

## Zpřístupnění nástrojů LLM

Volitelné nastavení `llm_mode` pod `versatile_thermostat` v `configuration.yaml` určuje, kde Home Assistant zahrne specializované nástroje VTherm a jejich instrukce.

| Režim | Assist a konverzační agenti | Oficiální MCP server Home Assistanta |
| --- | --- | --- |
| `all` (výchozí) | Dostupné | Dostupné |
| `mcp_only` | Nedostupné | Dostupné |
| `disabled` | Nedostupné | Nedostupné |

Pokud `llm_mode` vynecháte, zůstane výchozí chování. Použijte `mcp_only`, chcete-li pokročilé nástroje VTherm ponechat pro MCP klienty a konverzačním agentům, kteří pracují s menšími modely, zpřístupnit více kontextu.

```yaml
versatile_thermostat:
  llm_mode: mcp_only
```

Nastavení přidejte do existující sekce `versatile_thermostat`, pokud ji máte. Pro uplatnění nastavení v YAML restartujte Home Assistant.

Ve všech režimech zůstávají termostaty, regulace teploty, automatizace, standardní akce `climate.*` a vestavěné ovládací prvky Assistu Home Assistanta pro zpřístupněné entity dostupné. Je-li zapnuto pro klienta, specializované nástroje VTherm stále vyžadují odpovídající zpřístupnění entit a oprávnění.

## 2. Zpřístupněné nástroje

S API `assist` přidává MCP server Home Assistanta nástrojům předponu `assist__`.

### Pouze pro čtení — úroveň 1

```text
assist__versatile_thermostat__list_vtherms
assist__versatile_thermostat__get_status
assist__versatile_thermostat__diagnose
assist__versatile_thermostat__get_history
assist__versatile_thermostat__get_logs
assist__versatile_thermostat__get_plugins
```

### Akce — úroveň 2A

```text
assist__versatile_thermostat__set_temperature
assist__versatile_thermostat__set_preset
assist__versatile_thermostat__set_hvac_mode
```

Nástroje pouze pro čtení jsou označeny:

```python
read_only=True
destructive=False
idempotent=True
open_world=False
```

Tři akční nástroje jsou označeny:

```python
read_only=False
destructive=False
idempotent=True
open_world=False
```

Ve skutečnosti mění stav termostatu, ale pouze prostřednictvím standardních služeb Home Assistanta `climate.*`.

---

## Logy a pluginy

`get_logs` čte existující sběrač v paměti, nikoli historii Recorderu. Přijímá `entity_id`, volitelné `start_time` a `end_time` ve formátu ISO s explicitním časovým posunem (`2026-11-08T02:00:00+02:00` nebo `2026-11-08T00:00:00Z`) a `min_level` s hodnotami `DEBUG`, `INFO`, `WARNING` nebo `ERROR` (výchozí `DEBUG`). Konec je výchozí čas dotazu; začátek je výchozí hodina před efektivním koncem. Hranice jsou včetně, bez maximálního období a bez stránkování.

Výběr zahrnuje zprávy bez nápovědy k termostatu a řídí se stávajícím párováním názvů ve sběrači. Při více než 5 000 vybraných záznamech se vrátí posledních 5 000 v pořadí sběrače, s počty vybraných, vrácených a vynechaných záznamů a explicitním příznakem zkrácení. Prázdný nebo nezkrácený výsledek nezaručuje úplnost historie: vyřazení záznamů a restart mohou záznamy odstranit. Limit nezaručuje ani celou hodinu, ani maximální velikost odpovědi.

`get_plugins` přijímá `entity_id` a kontroluje nakonfigurované vazby pro SmartPI, Hysteresis, Pellet Regulation, Auto-fan, Heating Failure Detection, Climate Replication a Inhibition. Tam, kde je to známo, rozlišuje konfiguraci, načtení, dostupnost a publikované diagnostiky. Nedostupné zdroje, neurčené identity nebo producenti a neznámá pole zůstávají explicitní; částečný stav nedokazuje nepřítomnost ani zdravý provoz. Budoucí pluginy nemusí být rozpoznatelné a seznam není vyčerpávajícím inventářem komponent třetích stran. Čtení nespouští žádný výpočet, obnovení ani příkaz.

Časy publikace zdrojů jsou řetězce UTC ISO se `Z`; oddělené pole surových hodnot a pole znalostí zachovávají původní hodnotu i případnou nejistotu časového pásma. Aktivita Hysteresis, je-li známa, je publikovaný logický stav regulátoru, nikoli důkaz fyzického topení. Senzor patřící jinému konfiguračnímu záznamu není připisován identifikovanému pluginu.

Oba nástroje cílí na načtený VTherm zpřístupněný Assistu. Skutečná dostupnost pro klienta závisí na kompatibilitě Home Assistanta/MCP a chování kanálu; interpretace logů a diagnostiky zůstává na odpovědnosti agenta.

---

## 3. `list_vtherms`

Tento nástroj vypisuje pouze entity VTherm, které jsou:

- načtené v Home Assistantu;
- v doméně `climate`;
- přiřazené ke konfiguračnímu záznamu Versatile Thermostat;
- zpřístupněné Assistu.

U každého termostatu vrací mimo jiné:

```text
entity_id
name
hvac_mode
hvac_action
preset_mode
current_temperature
target_temperature
target_minus_current
min_temperature
max_temperature
target_temperature_step
hvac_modes
preset_modes
thermostat_type
messages
```

Zjednodušený příklad:

```json
{
  "entity_id": "climate.thermostat_salon",
  "hvac_mode": "heat",
  "hvac_action": "heating",
  "preset_mode": "comfort",
  "current_temperature": 18.7,
  "target_temperature": 19.5,
  "target_minus_current": 0.8,
  "hvac_modes": ["heat", "off"],
  "preset_modes": ["none", "frost", "eco", "comfort", "boost"]
}
```

---

## 4. `get_status`

`get_status` vrací úplný surový stav entity VTherm:

```text
entity_id
state
last_changed
last_updated
attributes
```

`attributes` obsahuje atributy Home Assistanta a atributy specifické pro VTherm dostupné na entitě.

Tento nástroj je užitečný, když agent potřebuje informace, které nebyly extrahovány do strukturovaného diagnostického výstupu.

---

## 5. `diagnose`

`diagnose` je preferovaný nástroj pro požadavky typu:

- „Proč můj termostat netopí?“
- „Proč je nečinný?“
- „Je odlehčován?“
- „Je problém související s oknem?“
- „Proč VTherm zastavil?“
- „Diagnostikuj termostat v obývacím pokoji.“
- „Diagnostikuj, proč tento VTherm netopí.“

Vrací mimo jiné:

### Aktuální stav

```text
hvac_mode
hvac_action
preset_mode
current_temperature
target_temperature
target_minus_current
hvac_modes
preset_modes
```

### Důvody z VTherm

Soubor upřednostňuje informace vypočítané samotným VTherm:

```text
specific_states.messages
hvac_off_reason
hvac_mode_reason
should_device_be_active
device_actives
unavailable_underlying_entities
temperature_slope
is_sleeping
is_recalculate_scheduled
```

Cílem je zabránit tomu, aby model vymýšlel příčinu pouze na základě rozdílu mezi aktuální teplotou a cílovou teplotou.

### Diagnostické sekce

Pokud jsou dostupné, vrací se celé tyto sekce:

```text
configuration
current_state
requested_state
specific_states
preset_temperatures
presence_manager
motion_manager
power_manager
window_manager
safety_manager
auto_start_stop_manager
lock_manager
heating_failure_detection
vtherm_over_switch
vtherm_over_climate
vtherm_over_valve
```

Sekce, která na entitě chybí, se jednoduše nevrátí.

---

### Centrální konfigurace a dědičnost

`list_vtherms`, `get_status` a `diagnose` přidávají objekt `central_configuration`. Seznam uvádí jeho přítomnost a zahrnuje skupiny dědičnosti každého termostatu, účast na centrálním režimu a účast kotle. Stav a diagnóza obsahují také relevantní centrální nastavení a efektivní hodnoty načteného termostatu.

`configured` uvádí, zda existuje centrální záznam; `active` se řídí kritérii výběru VTherm. Vypnutý nebo chybný záznam nesmí být považován za aktivní. Více způsobilých záznamů vrátí `status: ambiguous`, aniž by se libovolně vybralo. Skupiny jsou `main`, `tpi`, `window`, `motion`, `power`, `presence`, `presets`, `advanced` a `lock`. Příznaky `inheritance` popisují volby načteného termostatu; `uses_central_configuration` vyžaduje také aktivní centrální konfiguraci. Účast na centrálním režimu a kotli zůstávají oddělené funkce.

Tato další data vyžadují načtený cíl VTherm stále zpřístupněný Assistu a ověřeného uživatele s oprávněním `READ`. Administrátoři mohou číst prověřené centrální skupiny; ostatní uživatelé vidí pouze skupiny zděděné jejich oprávněnými cíli. Pokud přístup nebo čtení selže, `configured: null` a `status: unavailable` zachovají nejistotu, aniž by zahodily běžnou diagnózu.

`settings` je záměrná projekce prověřených polí centrálního záznamu, nikdy surová konfigurace, kódy zámků, řetězce příkazů kotle ani šablony. `thermostat.effective_settings` pochází z načtených `entry_infos`. Efektivní presety pochází z `preset_temperatures`, protože jejich teploty drží entity Number; hodnoty centrálního záznamu nestačí. Jednotky centrálního výkonu mohou být `auto`, zatímco termostat používá W nebo kW. Konfigurovaná a efektivní nastavení se mohou během znovunačtení lišit. Tato čtení nikdy nemění konfiguraci.

## 6. Dokumentace VTherm a řešení problémů

Výsledek `diagnose` obsahuje také `support_resources` s francouzskými **i** anglickými zdroji:

```text
documentation_fr
documentation_en
reference_fr
reference_en
log_collector_fr
log_collector_en
log_analyzer
official_repository
log_download_action
```

Hlavní odkazy:

- francouzská dokumentace: https://www.versatile-thermostat.org/fr/
- anglická dokumentace: https://www.versatile-thermostat.org/en/
- francouzská reference: https://www.versatile-thermostat.org/fr/docs/reference/
- anglická reference: https://www.versatile-thermostat.org/en/docs/reference/
- francouzský sběrač logů: https://www.versatile-thermostat.org/fr/docs/feature-logs-collector/
- anglický sběrač logů: https://www.versatile-thermostat.org/en/docs/feature-logs-collector/
- analyzátor logů: https://www.versatile-thermostat.org/fr/debugger/
- oficiální repozitář VTherm: https://github.com/jmcollin78/versatile_thermostat

Pro složité ladění prompt předaný LLM žádá, aby:

1. nejprve použil informace vrácené VTherm;
2. nevymýšlel příčinu, která v datech není;
3. pokud má klient přístup na web, konzultoval francouzskou nebo anglickou dokumentaci podle jazyka požadavku;
4. navrhl sběrač logů a poté analyzátor logů, pokud okamžitý stav nestačí k závěru.

### Důležité

`llm/__init__.py` **sám nestahuje webové stránky**.

Poskytuje URL a instrukce klientovi LLM. Pokud má používaný klient (Codex, Gemini, Claude apod.) přístup na web, může dokumentaci konzultovat. V opačném případě může alespoň uživateli poskytnout odkazy.

Web versatile-thermostat.org sám uvádí, že jde o komunitní web, a specifikuje, že oficiálním zdrojem projektu zůstává GitHub repozitář VTherm.

---

## 7. Sběrač logů

VTherm poskytuje akci:

```text
versatile_thermostat.download_logs
```

Soubor `llm/__init__.py` tuto akci automaticky nespouští; uvádí ji jako zdroj pro řešení problémů.

Příklad pro Home Assistant:

```yaml
action: versatile_thermostat.download_logs
data:
  entity_id: climate.thermostat_salon
  log_level: DEBUG
```

Výsledný soubor pak lze nahrát do analyzátoru:

```text
https://www.versatile-thermostat.org/fr/debugger/
```

---

# Úroveň 2 — akce

## 8. `set_temperature`

Používá:

```text
climate.set_temperature
```

Parametry MCP:

```json
{
  "entity_id": "climate.thermostat_salon",
  "temperature": 19.5
}
```

Před voláním nástroj ověřuje:

- že je VTherm zpřístupněn Assistu;
- že je s voláním spojen ověřený uživatel Home Assistanta;
- že uživatel má oprávnění ovládat tuto entitu;
- že požadovaná teplota zůstává v rozsahu min/max termostatu, pokud jsou tyto hodnoty dostupné.

Výsledek obsahuje:

```text
success
action
requested
state_after_call
note
```

`state_after_call` umožňuje modelu ověřit stav ihned po příkazu.

VTherm může následně změnit efektivní stav podle vlastních pravidel: centrální režim, okno, odlehčení zátěže, bezpečnost, preset, automatické spuštění/zastavení, regulace atd.

---

## 9. `set_preset`

Používá:

```text
climate.set_preset_mode
```

Parametry:

```json
{
  "entity_id": "climate.thermostat_salon",
  "preset": "comfort"
}
```

Před akcí se požadovaný preset musí objevit v:

```text
preset_modes
```

u cílové entity.

Model tak nemůže libovolně požadovat preset, který na daném termostatu není dostupný.

---

## 10. `set_hvac_mode`

Používá:

```text
climate.set_hvac_mode
```

Parametry:

```json
{
  "entity_id": "climate.thermostat_salon",
  "hvac_mode": "heat"
}
```

Režim musí být uveden v:

```text
hvac_modes
```

Vypnutí termostatu, pokud je podporováno `off`:

```json
{
  "entity_id": "climate.thermostat_salon",
  "hvac_mode": "off"
}
```

Soubor záměrně nevystavuje nástroj `toggle`: požadovaný stav musí být explicitní.

---

## 11. Bezpečnost akcí

Tři výše uvedené akce pro klimatizaci uplatňují tyto pojistky (akce TPI je popsána zvlášť):

1. pouze entity VTherm zpřístupněné Assistu;
2. kontext uživatele Home Assistanta je pro zápisy povinný;
3. kontroluje se oprávnění `CONTROL`;
4. presety a režimy HVAC se ověřují proti skutečné entitě;
5. ověřuje se rozsah teploty;
6. používají se pouze standardní služby `climate.*`;
7. interní konfigurace VTherm se nemění;
8. nemění se žádné nastavení TPI, odlehčení zátěže, okna, bezpečnosti ani algoritmu.

Akce jsou označeny `read_only=False`, takže je MCP server Home Assistanta může skrýt, je-li zapnuta volba **Read only**.

---

# Instalace oficiálního MCP serveru Home Assistanta

## 12. Zapnutí MCP serveru

V Home Assistantu:

```text
Settings
→ System
→ AI
→ Model Context Protocol
```

Pokud je to nutné, MCP server zapněte.

Přidat jej lze také přes:

```text
Settings
→ Devices & services
→ Add integration
→ Model Context Protocol Server
```

Home Assistant pak poskytne MCP URL, obvykle v místní síti:

```text
http://homeassistant.local:8123/api/mcp
```

---

## 13. Doporučená konfigurace MCP serveru

V možnostech **Model Context Protocol Server**:

```text
Expose all LLM APIs      : OFF (doporučeno pro omezení vystavené plochy)
Control Home Assistant   : Assist / Device control
Require administrator    : ON
Read only                : OFF pro použití úrovně 2
```

### Je-li zapnuto `Read only`

Akční nástroje:

```text
set_temperature
set_preset
set_hvac_mode
set_tpi_coefficients
```

jsou odfiltrovány z katalogu MCP, protože jsou deklarovány jako `read_only=False`.

Diagnostické nástroje zůstávají dostupné.

Je to užitečné, když se chcete dočasně vrátit k provozu na úrovni 1, aniž byste upravovali `llm/__init__.py`.

---

## 14. Zpřístupnění entit VTherm Assistu

Nástroje mají přístup pouze k termostatům zpřístupněným Assistu.

V Home Assistantu zpřístupněte potřebné entity, například:

```text
climate.thermostat_salon
climate.thermostat_cuisine
climate.thermostat_salle
```

Není třeba zpřístupňovat každé zařízení v domácnosti.

---

# Připojení ke Codexu

## 15. Přidání MCP serveru

```bash
codex mcp add homeassistant \
  --url http://homeassistant.local:8123/api/mcp
```

Codex otevře Home Assistant v prohlížeči kvůli ověření OAuth.

Ověření:

```bash
codex mcp list
```

Příklad:

```text
homeassistant  http://homeassistant.local:8123/api/mcp  enabled
```

Instalaci a konfiguraci oficiálního MCP serveru Home Assistanta popisuje [referenční dokumentace Home Assistanta](https://www.home-assistant.io/integrations/mcp_server/).

---

## 16. Kontrola nástrojů VTherm

Prompt:

```text
Use only the homeassistant MCP server.
List all tools available on this server whose name contains
versatile_thermostat. Do not perform any action.
```

S úrovní 2A by mělo být dostupné:

```text
assist__versatile_thermostat__list_vtherms
assist__versatile_thermostat__get_status
assist__versatile_thermostat__diagnose
assist__versatile_thermostat__get_history
assist__versatile_thermostat__set_temperature
assist__versatile_thermostat__set_preset
assist__versatile_thermostat__set_hvac_mode
assist__versatile_thermostat__check_tpi_optimization
assist__versatile_thermostat__analyze_tpi_coefficients
assist__versatile_thermostat__set_tpi_coefficients
```

Úplný katalog obsahuje šest nástrojů pro čtení a čtyři nástroje pro zápis. Při zapnuté volbě **Read only** zůstanou viditelné pouze šest nástrojů pro čtení.

---

# Příklady dotazů

## 17. Francouzsky — čtení a diagnostika

```text
Liste mes Versatile Thermostat et donne-moi leur température actuelle,
leur consigne et leur état de chauffe.
```

```text
Diagnostique climate.thermostat_salon et explique pourquoi il ne chauffe pas.
N'invente aucune cause non présente dans les données VTherm.
```

```text
Pourquoi le thermostat du salon est-il idle alors que la température est
inférieure à la consigne ? Regarde aussi le délestage, la sécurité et les fenêtres.
```

```text
Fais un diagnostic de climate.thermostat_salon. Si les données ne suffisent pas,
indique quelle documentation VTherm consulter et rappelle-moi comment utiliser
le collecteur et l'analyseur de logs.
```

---

## 18. Francouzsky — akce

```text
Mets la consigne du thermostat du salon à 19,5 °C.
```

```text
Passe climate.thermostat_salon en preset comfort.
```

```text
Passe climate.thermostat_salon en mode HVAC off.
```

```text
Remets climate.thermostat_salon en mode heat puis affiche son état.
```

---

## 19. Anglicky — čtení a diagnostika

```text
List my Versatile Thermostats and show their current temperature,
target temperature and HVAC action.
```

```text
Diagnose climate.thermostat_salon and explain why it is not heating.
Do not infer a cause that is not supported by the VTherm diagnostic data.
```

```text
Debug climate.thermostat_salon. Check power shedding, safety, window detection,
auto start/stop and unavailable underlying entities.
```

```text
If the current diagnostic data is not enough, tell me which VTherm documentation
page or log-analysis workflow I should use next.
```

---

## 20. Anglicky — akce

```text
Set climate.thermostat_salon to 19.5 °C.
```

```text
Set climate.thermostat_salon preset to comfort.
```

```text
Set climate.thermostat_salon HVAC mode to off.
```

---

# Řešení problémů

## 21. Žádný nástroj VTherm se nezobrazuje

Nejprve zkontrolujte `llm_mode`. Pro klienty připojené přes oficiální MCP server použijte `all` nebo `mcp_only`, pro konverzační agenty `all`.

Zkontrolujte:

1. že soubor existuje zde:

   ```text
   /config/custom_components/versatile_thermostat/llm/__init__.py
   /config/custom_components/versatile_thermostat/llm/exposure.py
   /config/custom_components/versatile_thermostat/recorder_export.py
   /config/custom_components/versatile_thermostat/tpi_history.py
   /config/custom_components/versatile_thermostat/tpi_regulation.py
   /config/custom_components/versatile_thermostat/tpi_identification.py
   ```

2. že byl Home Assistant restartován;
3. že se VTherm načetl normálně;
4. že je alespoň jedna entita `climate` VTherm zpřístupněna Assistu;
5. že MCP server zpřístupňuje API Assist/Device control;
6. že se MCP klient po restartu znovu připojil.

Platforma `llm/__init__.py` se načítá na vyžádání: absence zprávy při startu v Home Assistantu nemusí znamenat, že nebyla zjištěna.

---

## 22. Nástroje pro čtení se zobrazují, akční nikoli

Zkontrolujte volbu:

```text
Model Context Protocol Server → Read only
```

Pro úroveň 2A:

```text
Read only = OFF
```

---

## 23. Akce je odmítnuta

Výsledek nástroje obvykle uvádí důvod:

- chybí ověřený kontext uživatele;
- nedostatečné oprávnění;
- teplota mimo povolený rozsah;
- preset neexistuje;
- režim HVAC není podporován;
- služba Home Assistanta vrátila chybu.

Pomocí `list_vtherms` nebo `get_status` zjistěte hodnoty, které entita skutečně podporuje.

---

# Optimalizace koeficientů TPI z historie

Stačí jednoduchý dotaz, například: „Jsou koeficienty termostatu v ložnici rodičů optimální?“ nebo „Jsou moje koeficienty dobře vyladěné?“. Popisy nástrojů vedou asistenta ke kontrole a výpočtu TPI pouze pro čtení a v případě potřeby k určení názvu místnosti. Uživatelé nemusí uvádět názvy nástrojů ani zadávat `entity_id` a přístup k dashboardu není předpokladem. Zvolený konektor musí zpřístupňovat `check_tpi_optimization` a `analyze_tpi_coefficients`: přeformulování nemůže zpřístupnit chybějící nástroje. Výsledky zůstávají průzkumnými odhady, nikoli důkazem optima.

Tři nástroje doplňují stávající nástroje:

| Nástroj (přípona `versatile_thermostat__…`) | Přístup         | Fáze                        |
| ------------------------------------------- | --------------- | --------------------------- |
| `check_tpi_optimization`                    | Pouze čtení     | 1/3 — kontrola              |
| `analyze_tpi_coefficients`                  | Pouze čtení     | 2/3 — analýza               |
| `set_tpi_coefficients`                      | Explicitní zápis | 3/3 — volitelné použití    |

Nástroje pro čtení přijímají pouze `entity_id`. Klient ohlásí každou fázi před voláním; žádná práce na pozadí se nesimuluje. Každá odpověď obsahuje `stage`, `stage_number`, `stage_total` a `state_changed`.

Detekce používá načtené objekty nativního handleru, algoritmu a správce, nikoli uchovávané možnosti konfigurace nebo zbytková data učení. `regulation` uvádí zjištěný typ, `compatible` (předpoklad pevných koeficientů), `analysis_mode`, `blocking_criterion` a `missing_information`. Při vypnutém hlavním učení a runtime `continuous_kext` je klasické TPI přijato, i když konfigurace tyto volby stále obsahuje. Při zapnutém nativním Auto-TPI nebo `continuous_kext` za běhu se pokusí o výpočet pouze pro čtení jako `adaptive_exploratory`, s `adaptive_tpi_fixed_coefficient_assumption_not_met`. `continuous_kext` se může učit a trvale ukládat Kext nezávisle na `autolearn_enabled`; dočasné vyloučení cyklu nedokazuje neaktivitu. SmartPI, jiný algoritmus nebo neověřitelný nativní stav vede k přesnému odmítnutí, aniž by se tvrdila neprokázaná aktivita. Zápisy stále vyžadují klasické TPI. Aktuální snímek nedokazuje absenci učení po celé historické období.

`assessment` uvádí limity koherence a nikdy neosvědčuje optimum. `comparison.percent_delta` je znaménková procentuální změna (null od nuly). `large_proposed_coefficient_change` označuje absolutní změny ≥0,15 interně / ≥0,01 externě nebo relativní změny ≥50 %, včetně každé změny od nuly. Tyto prahy vyžadují kontrolu a neprokazují chybu. Vědecká odmítnutí a kontroly chybějících dat zůstávají vynucena; neúspěšné fity se nikdy nevynucují.

Tato verze podporuje `over_switch` s jedním nebo více fyzickými spínači. Zaznamenané doby ZAPNUTÍ se integrují a průměrují podle konvence rovnoměrného podílu výkonu VTherm `device_power / N`, včetně posunutých fází a přechodů kratších než minuta. Absolutní výkon topidla není potřeba. Tato konvence neměří nerovnoměrné výkony jednotlivých topidel.

`over_valve` a `over_climate_valve` (klimatizace s přímou regulací ventilu) jsou také podporovány **experimentálně**. Vstup `u` je společný příkaz `valve_open_percent` zaznamenaný na VTherm, dělený 100 a integrovaný přes každou minutu. `sources.heating_source_kind` je `valve_open_percent_command_proxy`. Tento proxy není potvrzená fyzická poloha, změřený průtok ani tepelný výkon; nelinearita ventilu, otevírací prahy, teplota vody, dostupnost kotle, vyvážení a zpoždění mohou dvojici zkreslit. Dobrý statistický fit tyto předpoklady neověřuje. Chybějící, nekonečné nebo mimo rozsah (0–100) ležící příkazy jsou neznámé, nikdy se nedoplňují nulami, neořezávají se a nerekonstruují se z `hvac_action`.

Pro **všechny podporované typy**, `over_switch`, `over_valve` a `over_climate_valve`, každá odpověď kontroly/analýzy obsahuje `experimental: true`, `verification_required_before_application: true`, `recommendation_reliable: false` a `experimental_notice` (FR/EN). Asistent musí uvést: **„Experimental calculation: verify before any application; this pair is not a validated optimal setting.“** U ventilů vysvětlete také `heating_proxy_note`. Ověřte předpoklady a analyzované období, porovnejte s aktuálními koeficienty a po každém explicitním rozhodnutí o použití sledujte chování. Tato kontrola nepotvrzuje spolehlivost.

Prosté `over_climate` bez přímé regulace ventilu zůstává odmítnuto s `eligible: false`, `supported: false`, `reason: unsupported_thermostat_type`. Nejednoznačné virtuální příkazy jsou také odmítnuty. Čtení vyžaduje zpřístupněný cíl a ověřené oprávnění `READ` dříve, než dojde k přístupu k Recorderu.

Recorder poskytuje nejvýše **posledních 14 dní**. Po vyloučeních je zapotřebí alespoň **7 dní skutečně použitelných minut**. Vnitřní a venkovní senzory pocházejí z efektivní konfigurace VTherm, včetně centrální konfigurace. Výsledky podrobně uvádějí `sources`, `history_requested_days`, `history_available_days`, `history_usable_days`, vyloučení a aktuální nastavení. Žádná doba uchování v Recorderu se nepředpokládá.

Odpověď obsahuje `applicability_note` (FR/EN): koeficienty jsou průzkumné odhady odvozené z analyzovaného období a vhodnost za jiných podmínek není prokázána. Pokud se podmínky topení nebo používání domácnosti výrazně změní nebo regulace zhorší, analýzu zopakujte na reprezentativním období, než zvážíte úpravu. Samotná změna venkovní teploty nevyžaduje nový výpočet.

Porovnání s Kalmanem je v odpovědi MCP vypnuto: simulace ukazují, že koeficienty v mezích mohou být stále nepřesné. `experimental_estimator` vykazuje `unavailable` s důvodem `experimental_model_not_validated_for_application`, aniž by spustil nebo vrátil koeficienty Kalmana. Odhadovač zůstává dostupný pro offline výzkum a odmítá hodnoty mimo `[0, 10]` (interně) a `[0, 1]` (externě), nedostatečnou excitaci a nestabilní odhady. Ořezání nikdy nepromění neúspěšný fit v použitelný výsledek. Tyto kontroly nedokazují spolehlivost; OLS zůstává průzkumný a použití není nikdy automatické. Bootstrapové intervaly zůstávají nekalibrované a nejsou ořezány na meze služby.

Teploty používají jednominutovou mřížku a kauzální podržení omezené na 60 minut. Na rozdíl od venkovní interpolace referenčního skriptu se nepoužívá žádné budoucí měření. Binární stavy HA trvají do dalšího události; `unknown`/`unavailable` interval zneplatní. Fyzické a diagnostické bezpečnostní senzory, senzory odlehčení zátěže a senzory oken se čtou přes Recorder, protože diagnostické sekce klimatu často nejsou zaznamenávány. Chybějící povinný zdroj vyloučení vede k odmítnutí. Období režimu HVAC jiného než `heat`, aktivní ochrany, otevřená okna a chybějící data se vyřazují. Každé rozlišení uvádí vyloučené cykly oken. Tato verze vyžaduje, aby byl VTherm nakonfigurován ve °C; zdrojové senzory v °F se převádějí na °C.

Model zachovává `ΔT = g × (T_ext - T_int) + B × u + q`, `coef_ext = g/B`, `A = 1-g` a `coef_int = (A-exp(-dt/tau_cl))/B`. Preferovaná konvergence zůstává **6 h**, s tabulkou 3/4/5/6/8/10/12 h. Hlavní je skutečný `cycle_min`, vedle fitů 10/20/30/60 minut, s explicitním záložním řešením na nejbližší platné rozlišení. Každý fit vyžaduje 40 cyklů, 80 % platných minut a referenční fyzikální meze. Chybějící přihrádky se nikdy tiše nestanou delšími cykly.

Chronologické rozdělení 70 % trénink / 30 % validace, OLS `numpy.linalg.lstsq`, MAE, RMSE, R² ΔT a podmíněnost se uchovávají. Časový bootstrap používá 1000 opakování, 24hodinové bloky a seed `20261030`; mezery bloky nestlačují. Vracejí se přibližné 95% intervaly spolehlivosti. Méně než 30 přijatých fyzikálních opakování vede k `bootstrap_failed`. Nefyzikální fity nebo čísla podmíněnosti ≥1000 se odmítají; 100–1000 vyžaduje opatrnost. Nízké R² samo o sobě není kritériem odmítnutí. Relativní rozpětí `coef_ext` nad 25 %, méně než tři rozlišení nebo široký interval spouštějí varování. `recommendation_reliable: false` znamená, že kandidáta nelze popisovat jako spolehlivého. CSV, graf, zpráva ani jiný soubor se nevyžadují ani negenerují; závislosti pandas/matplotlib se nepřidávají.

Analýza nikdy neaplikuje koeficienty. Prezentujte výsledky, omezení a porovnání, poté čekejte na rozhodnutí uživatele. Explicitní přímá změna nepotřebuje historii ani analýzu:

```json
{"entity_id": "climate.thermostat_salon", "coef_int": 0.35, "coef_ext": 0.025}
```

Vyžaduje se alespoň jeden koeficient; částečné aktualizace jsou podporovány. Rozsahy služby VTherm: `0 <= coef_int <= 10`, `0 <= coef_ext <= 1`, pouze konečné hodnoty. Nástroj znovu ověřuje zpřístupnění Assistu, klasické TPI, ověřeného uživatele a `CONTROL`, poté volá pouze `versatile_thermostat.set_tpi_parameters` s tímto kontextem. Stávající omezení centrální konfigurace a zámků zůstávají službou vynucena. Služba může nastavení uložit; nástroj nikdy nezapisuje ConfigEntry přímo.

`large_change` znamená absolutní změnu **0,15 pro coef_int**, **0,01 pro coef_ext**, nebo relativní změnu **50 %** (každá změna od nuly je velká). Jde o prahy pro potvrzení, nikoli o záruky tepelné bezpečnosti. Nástroj vrací `large_change_confirmation_required`, `confirmation_required: true`, porovnání a `confirmation_token`, aniž by zapisoval. Po dalším výslovném potvrzení uživatelem zopakujte stejné hodnoty s `confirm_large_change: true` a tokenem. Token vyprší po 10 minutách a je vázán na uživatele, termostat a přesné porovnání; změna aktuálních nastavení jej zneplatní.

Po volání se hodnoty znovu načtou z načteného objektu VTherm, i po znovunačtení: `previous`, `requested`, `applied`. Selhání po volání služby vrací `state_changed: null` a vyžaduje ověření; netvrdí, že se nic nezměnilo. Odmítnutí před voláním uvádí, že se žádný koeficient nezměnil. Odmítnutí nikdy neobcházejte obecnými službami.

MCP **Read only** ponechává oba analytické nástroje a skrývá `set_tpi_coefficients` stejně jako ostatní akce.

---

# Technické odkazy

- Home Assistant — Model Context Protocol Server
  https://www.home-assistant.io/integrations/mcp_server/

- Home Assistant Core — platforma LLM `climate`
  https://github.com/home-assistant/core/blob/dev/homeassistant/components/climate/llm.py

- Home Assistant Core — API `Tool`, `ToolResult`, `ToolAnnotations`
  https://github.com/home-assistant/core/blob/dev/homeassistant/helpers/llm.py

- Home Assistant Core — služby `climate`
  https://github.com/home-assistant/core/blob/dev/homeassistant/components/climate/

- Home Assistant Core — konfigurace MCP Serveru (`read_only`, `require_admin`)
  https://github.com/home-assistant/core/blob/dev/homeassistant/components/mcp_server/config_flow.py

- Versatile Thermostat — oficiální repozitář
  https://github.com/jmcollin78/versatile_thermostat

- Versatile Thermostat — referenční dokumentace
  https://www.versatile-thermostat.org/fr/docs/reference/

- Versatile Thermostat — sběrač logů
  https://www.versatile-thermostat.org/fr/docs/feature-logs-collector/

- Versatile Thermostat — analyzátor logů
  https://www.versatile-thermostat.org/fr/debugger/


---

## Historie Recorderu: exporty CSV a grafy

Na žádost „Vytvoř profesionální anotovaný graf termostatu v kuchyni za 48 h“ je asistent veden k `get_history` a poté k vytvoření grafu na straně klienta po načtení každé stránky. YAML pro ApexCharts/Lovelace se nabízí pouze tehdy, když je explicitně požadována konfigurace dashboardu. Historii klimatu SmartPI lze vykreslit, i když analýza koeficientů TPI SmartPI odmítá. Anotace musí pocházet ze zaznamenaných událostí; nástroj neexponuje historický výkon SmartPI ani historii fyzických relé. Aktuální hodnoty tyto řady nemohou zrekonstruovat. Pokud `get_history` chybí v katalogu konektoru, asistent musí toto omezení vysvětlit.

Nástroj `versatile_thermostat__get_history` pouze pro čtení posílá MCP klientovi zaznamenanou historii entity klimatu VTherm: stav, měřenou teplotu, cíl, akci HVAC a preset, pokud byly zaznamenány. Podporuje všechny typy VTherm nezávisle na analýze TPI. Nezpřístupňuje celý Recorder ani historii přidružených senzorů a relé.

Klient (ChatGPT, Claude, Gemini, Codex apod.) data získá a podle svých možností vytvoří soubory CSV nebo grafy. Příklady: „Exportuj jeden týden historie obývacího pokoje jako CSV“ nebo „Vykresli teplotu a cíl v kanceláři za dva dny“.

Parametry: `entity_id`, `start_time`, `end_time` (ISO 8601 s časovým pásmem), `offset` (výchozí 0) a `limit` (výchozí 500, maximum 500). Období trvá nejvýše 14 dní; delší období rozdělte. Načtěte každou stránku pomocí `next_offset` a stejných hranic, dokud není `null`. Výsledky obsahují `rows`, `total_rows`, `next_offset`, `pagination_complete`, časová razítka UTC a dostupné zaznamenané atributy. Stránkování není zmrazený snímek Recorderu.

Přístup mají pouze VTherm stále zpřístupněné Assistu, s ověřeným uživatelem s oprávněním ke čtení. Body představují zaznamenané změny, nikoli pravidelné vzorky; Recorder může stav přenést až na začátek období. Chybějící pole zůstávají `null`, `unknown`/`unavailable` zůstávají explicitní. Uchování dat, vyloučení a výpadky mohou data omezit; dokončené stránkování nezaručuje úplnou historii. Klient musí tato omezení uvést a nikdy nesmí vymýšlet chybějící hodnoty. Konfigurace se nemění.
