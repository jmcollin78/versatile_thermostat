# Versatile Thermostat + Home Assistant MCP

**Versatile Thermostat (VTherm)** udostępnia specjalistyczne narzędzia i instrukcje dla Assist API Home Assistanta. Klienci mogą uzyskać do nich dostęp przez agenta konwersacyjnego Home Assistanta lub oficjalny serwer MCP Home Assistanta, w zależności od `llm_mode`.

Pakiet `llm/` udostępnia:

- 6 narzędzi do odczytu/diagnostyki, logów i historii;
- 3 proste narzędzia akcji: temperatura, preset i tryb HVAC;
- 2 narzędzia TPI tylko do odczytu i 1 jawne narzędzie TPI do zapisu;
- opisy i instrukcje używalne w **języku francuskim i angielskim**;
- odnośniki do dokumentacji VTherm, kolektora logów i analizatora logów przydatne przy rozwiązywaniu problemów.

> Plik nie tworzy własnego serwera MCP. Korzysta z natywnej platformy LLM Home Assistanta, a oficjalny **Model Context Protocol Server** udostępnia te narzędzia klientom MCP.

---

## 1. Pliki integracji

Poniższe moduły muszą być obecne razem w katalogu integracji:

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

Instaluj całą integrację z jednej wersji, aby jej schemat konfiguracji i moduły LLM były zgodne. `TPIHistory` odpowiada za kontekst Home Assistanta i źródła jednego termostatu, a `TPIIdentification` za siatkę i parametry analizy; dwa moduły `llm/diagnostic*` udostępniają odczyty logów i wtyczek.

Struktura katalogów:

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

Nie trzeba modyfikować `manifest.json`, aby zadeklarować platformę `llm`.

Home Assistant wykrywa platformy integracji dynamicznie i ładuje `llm/__init__.py` na żądanie, gdy API LLM potrzebuje narzędzi integracji.

Po skopiowaniu plików wykonaj **pełny restart Home Assistanta**.

---

## Udostępnianie narzędzi LLM

Opcjonalne ustawienie `llm_mode` w sekcji `versatile_thermostat` w `configuration.yaml` określa, gdzie Home Assistant umieszcza specjalistyczne narzędzia VTherm i ich instrukcje.

| Tryb | Assist i agenci konwersacyjni | Oficjalny serwer MCP Home Assistanta |
| --- | --- | --- |
| `all` (domyślnie) | Dostępne | Dostępne |
| `mcp_only` | Niedostępne | Dostępne |
| `disabled` | Niedostępne | Niedostępne |

Pomiń `llm_mode`, aby zachować domyślne zachowanie. Użyj `mcp_only`, aby zaawansowane narzędzia VTherm pozostały dostępne dla klientów MCP, a agenci konwersacyjni korzystający z mniejszych modeli mieli więcej dostępnego kontekstu.

```yaml
versatile_thermostat:
  llm_mode: mcp_only
```

Dodaj to ustawienie do istniejącej sekcji `versatile_thermostat`, jeśli ją masz. Aby zastosować ustawienie YAML, uruchom ponownie Home Assistanta.

We wszystkich trybach termostaty, regulacja temperatury, automatyzacje, standardowe akcje `climate.*` oraz wbudowane elementy sterowania Assist w Home Assistant dla udostępnionych encji pozostają dostępne. Gdy opcja jest włączona dla klienta, specjalistyczne narzędzia VTherm nadal wymagają odpowiedniego udostępnienia encji i uprawnień.

## 2. Udostępnione narzędzia

Przy API `assist` serwer MCP Home Assistanta dodaje prefiks `assist__` do narzędzi.

### Tylko odczyt — poziom 1

```text
assist__versatile_thermostat__list_vtherms
assist__versatile_thermostat__get_status
assist__versatile_thermostat__diagnose
assist__versatile_thermostat__get_history
assist__versatile_thermostat__get_logs
assist__versatile_thermostat__get_plugins
```

### Akcje — poziom 2A

```text
assist__versatile_thermostat__set_temperature
assist__versatile_thermostat__set_preset
assist__versatile_thermostat__set_hvac_mode
```

Narzędzia tylko do odczytu są oznaczone:

```python
read_only=True
destructive=False
idempotent=True
open_world=False
```

Trzy narzędzia akcji są oznaczone:

```python
read_only=False
destructive=False
idempotent=True
open_world=False
```

Faktycznie zmieniają stan termostatu, ale wyłącznie przez standardowe usługi Home Assistanta `climate.*`.

---

## Logi i wtyczki

`get_logs` odczytuje istniejący kolektor w pamięci, a nie historię Recordera. Przyjmuje `entity_id`, opcjonalne `start_time` i `end_time` w formacie ISO z jawnym przesunięciem strefy (`2026-11-08T02:00:00+02:00` lub `2026-11-08T00:00:00Z`) oraz `min_level` o wartościach `DEBUG`, `INFO`, `WARNING` lub `ERROR` (domyślnie `DEBUG`). Koniec domyślnie odpowiada czasowi zapytania; początek domyślnie to godzina przed efektywnym końcem. Granice są włączone, bez maksymalnego okresu i bez paginacji.

Wybór obejmuje wiadomości bez wskazówki termostatu i stosuje istniejące dopasowanie nazw kolektora. Przy ponad 5 000 wybranych wpisach zwracane są ostatnie 5 000 w kolejności kolektora, wraz z liczbami wybranych, zwróconych i pominiętych wpisów oraz jawną flagą obcięcia. Pusty lub nieobcięty wynik nie gwarantuje kompletności historii: usunięcie wpisów i restart mogą je usunąć. Limit nie gwarantuje ani pełnej godziny, ani maksymalnego rozmiaru odpowiedzi.

`get_plugins` przyjmuje `entity_id` i sprawdza skonfigurowane powiązania dla SmartPI, Hysteresis, Pellet Regulation, Auto-fan, Heating Failure Detection, Climate Replication i Inhibition. Tam, gdzie to możliwe, rozróżnia konfigurację, ładowanie, dostępność i opublikowane diagnostyki. Niedostępne źródła, nierozwiązane tożsamości lub producenci oraz nieznane pola pozostają jawne; częściowy stan nie dowodzi braku ani prawidłowego działania. Przyszłe wtyczki mogą nie być wykrywalne, a lista nie jest wyczerpującym spisem komponentów firm trzecich. Odczyt nie uruchamia żadnych obliczeń, odświeżeń ani poleceń.

Czasy publikacji źródeł to ciągi UTC ISO z `Z`; osobne pola wartości surowych i wiedzy zachowują oryginalną wartość oraz ewentualną niepewność strefy czasowej. Aktywność Hysteresis, jeśli jest znana, to opublikowany logiczny stan regulatora, a nie dowód fizycznego grzania. Czujnik należący do innego wpisu konfiguracji nie jest przypisywany zidentyfikowanej wtyczce.

Oba narzędzia odnoszą się do załadowanego VTherm udostępnionego Assist. Faktyczna dostępność dla klienta zależy od zgodności Home Assistanta/MCP i zachowania kanału; interpretacja logów i diagnostyki pozostaje odpowiedzialnością agenta.

---

## 3. `list_vtherms`

To narzędzie wypisuje wyłącznie encje VTherm, które są:

- załadowane w Home Assistant;
- w domenie `climate`;
- powiązane z wpisem konfiguracji Versatile Thermostat;
- udostępnione Assist.

Dla każdego termostatu zwraca między innymi:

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

Uproszczony przykład:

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

`get_status` zwraca pełny surowy stan encji VTherm:

```text
entity_id
state
last_changed
last_updated
attributes
```

`attributes` zawiera atrybuty Home Assistanta oraz atrybuty specyficzne dla VTherm dostępne na encji.

To narzędzie jest przydatne, gdy agent potrzebuje informacji, które nie zostały wyodrębnione do strukturalnego wyniku diagnostycznego.

---

## 5. `diagnose`

`diagnose` to preferowane narzędzie dla próśb typu:

- „Dlaczego mój termostat nie grzeje?”
- „Dlaczego jest w stanie idle?”
- „Czy jest odcinany?”
- „Czy występuje problem związany z oknem?”
- „Dlaczego VTherm się zatrzymał?”
- „Zdiagnozuj termostat w salonie.”
- „Zdiagnozuj, dlaczego ten VTherm nie grzeje.”

Zwraca między innymi:

### Bieżący stan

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

### Przyczyny z VTherm

Plik priorytetowo traktuje informacje obliczone przez sam VTherm:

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

Celem jest uniemożliwienie modelowi wymyślania przyczyny wyłącznie na podstawie różnicy między temperaturą bieżącą a docelową.

### Sekcje diagnostyczne

Jeśli są dostępne, zwracane są w całości następujące sekcje:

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

Sekcja nieobecna na encji po prostu nie jest zwracana.

---

### Konfiguracja centralna i dziedziczenie

`list_vtherms`, `get_status` i `diagnose` dodają obiekt `central_configuration`. Lista podaje jego obecność oraz zawiera grupy dziedziczenia każdego termostatu, udział w trybie centralnym i udział kotła. Stan i diagnoza zawierają także istotne ustawienia centralne oraz wartości efektywne załadowanego termostatu.

`configured` informuje, czy istnieje wpis centralny; `active` zależy od kryteriów wyboru VTherm. Wyłączony lub błędny wpis nie może być traktowany jako aktywny. Wiele uprawnionych wpisów zwraca `status: ambiguous`, bez dowolnego wyboru. Grupy to `main`, `tpi`, `window`, `motion`, `power`, `presence`, `presets`, `advanced` i `lock`. Flagi `inheritance` opisują wybory załadowanego termostatu; `uses_central_configuration` wymaga też aktywnej konfiguracji centralnej. Tryb centralny i udział kotła pozostają odrębnymi funkcjami.

Te dodatkowe dane wymagają załadowanego celu VTherm nadal udostępnionego Assist oraz uwierzytelnionego użytkownika z uprawnieniem `READ`. Administratorzy mogą odczytać przejrzane grupy centralne; pozostali użytkownicy widzą tylko grupy dziedziczone przez ich autoryzowane cele. Jeśli dostęp lub odczyt się nie powiedzie, `configured: null` i `status: unavailable` zachowują niepewność, nie odrzucając zwykłej diagnozy.

`settings` to celowa projekcja przejrzanych pól wpisu centralnego, nigdy surowa konfiguracja, kody blokad, ciągi poleceń kotła ani szablony. `thermostat.effective_settings` pochodzi z załadowanych `entry_infos`. Efektywne presety pochodzą z `preset_temperatures`, ponieważ ich temperatury są przechowywane w encjach Number; same wartości wpisu centralnego nie wystarczają. Jednostki mocy centralnej mogą mieć wartość `auto`, podczas gdy termostat używa W lub kW. Ustawienia skonfigurowane i efektywne mogą się różnić podczas przeładowania. Te odczyty nigdy nie zmieniają konfiguracji.

## 6. Dokumentacja VTherm i rozwiązywanie problemów

Wynik `diagnose` zawiera także `support_resources` z zasobami zarówno w języku francuskim, **jak i** angielskim:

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

Główne odnośniki:

- dokumentacja francuska: https://www.versatile-thermostat.org/fr/
- dokumentacja angielska: https://www.versatile-thermostat.org/en/
- referencja francuska: https://www.versatile-thermostat.org/fr/docs/reference/
- referencja angielska: https://www.versatile-thermostat.org/en/docs/reference/
- kolektor logów francuski: https://www.versatile-thermostat.org/fr/docs/feature-logs-collector/
- kolektor logów angielski: https://www.versatile-thermostat.org/en/docs/feature-logs-collector/
- analizator logów: https://www.versatile-thermostat.org/fr/debugger/
- oficjalne repozytorium VTherm: https://github.com/jmcollin78/versatile_thermostat

Przy złożonym debugowaniu prompt przekazany LLM prosi o to, aby:

1. najpierw używał informacji zwróconych przez VTherm;
2. nie wymyślał przyczyny, której nie ma w danych;
3. jeśli klient ma dostęp do sieci, konsultował dokumentację francuską lub angielską zgodnie z językiem zapytania;
4. zaproponował kolektor logów, a następnie analizator logów, jeśli stan chwilowy nie wystarcza do wniosku.

### Ważne

`llm/__init__.py` **sam nie pobiera stron internetowych**.

Dostarcza adresy URL i instrukcje klientowi LLM. Jeśli używany klient (Codex, Gemini, Claude itd.) ma dostęp do sieci, może konsultować dokumentację. W przeciwnym razie może przynajmniej przekazać użytkownikowi odnośniki.

Sama strona versatile-thermostat.org informuje, że jest serwisem społecznościowym, i podaje, że oficjalnym źródłem projektu pozostaje repozytorium VTherm na GitHubie.

---

## 7. Kolektor logów

VTherm udostępnia akcję:

```text
versatile_thermostat.download_logs
```

Plik `llm/__init__.py` nie wykonuje tej akcji automatycznie; zgłasza ją jako zasób do rozwiązywania problemów.

Przykład w Home Assistant:

```yaml
action: versatile_thermostat.download_logs
data:
  entity_id: climate.thermostat_salon
  log_level: DEBUG
```

Powstały plik można następnie wczytać do analizatora:

```text
https://www.versatile-thermostat.org/fr/debugger/
```

---

# Poziom 2 — akcje

## 8. `set_temperature`

Używa:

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

Przed wywołaniem narzędzie sprawdza:

- czy VTherm jest udostępniony Assist;
- czy z wywołaniem powiązany jest uwierzytelniony użytkownik Home Assistanta;
- czy użytkownik ma uprawnienie do sterowania tą encją;
- czy żądana temperatura mieści się w zakresie min/max termostatu, jeśli te wartości są dostępne.

Wynik zawiera:

```text
success
action
requested
state_after_call
note
```

`state_after_call` pozwala modelowi zweryfikować stan bezpośrednio po poleceniu.

VTherm może następnie zmienić efektywny stan zgodnie z własnymi regułami: tryb centralny, okno, odcinanie mocy, bezpieczeństwo, preset, automatyczne włączanie/wyłączanie, regulacja itd.

---

## 9. `set_preset`

Używa:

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

Przed akcją żądany preset musi występować w:

```text
preset_modes
```

dla docelowej encji.

Model nie może więc dowolnie zażądać presetu, który nie jest dostępny na danym termostacie.

---

## 10. `set_hvac_mode`

Używa:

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

Tryb musi występować w:

```text
hvac_modes
```

Aby wyłączyć termostat, gdy `off` jest obsługiwane:

```json
{
  "entity_id": "climate.thermostat_salon",
  "hvac_mode": "off"
}
```

Plik celowo nie udostępnia narzędzia `toggle`: żądany stan musi być jawny.

---

## 11. Bezpieczeństwo akcji

Trzy powyższe akcje klimatyzacji stosują następujące zabezpieczenia (akcja TPI jest opisana osobno):

1. wyłącznie encje VTherm udostępnione Assist;
2. kontekst użytkownika Home Assistanta jest wymagany przy operacjach zapisu;
3. sprawdzane jest uprawnienie `CONTROL`;
4. presety i tryby HVAC są walidowane względem rzeczywistej encji;
5. zakres temperatury jest walidowany;
6. używane są wyłącznie standardowe usługi `climate.*`;
7. wewnętrzna konfiguracja VTherm nie jest modyfikowana;
8. nie zmienia się żadne ustawienie TPI, odcinania mocy, okna, bezpieczeństwa ani algorytmu.

Akcje są oznaczone `read_only=False`, co pozwala serwerowi MCP Home Assistanta ukryć je, gdy włączona jest opcja **Read only**.

---

# Instalacja oficjalnego serwera MCP Home Assistanta

## 12. Włącz serwer MCP

W Home Assistant:

```text
Settings
→ System
→ AI
→ Model Context Protocol
```

W razie potrzeby włącz serwer MCP.

Można go też dodać przez:

```text
Settings
→ Devices & services
→ Add integration
→ Model Context Protocol Server
```

Home Assistant podaje wtedy adres URL MCP, zwykle w sieci lokalnej:

```text
http://homeassistant.local:8123/api/mcp
```

---

## 13. Zalecana konfiguracja serwera MCP

W opcjach **Model Context Protocol Server**:

```text
Expose all LLM APIs      : OFF (zalecane, aby ograniczyć udostępnianą powierzchnię)
Control Home Assistant   : Assist / Device control
Require administrator    : ON
Read only                : OFF, aby korzystać z poziomu 2
```

### Gdy włączono `Read only`

Narzędzia akcji:

```text
set_temperature
set_preset
set_hvac_mode
set_tpi_coefficients
```

są odfiltrowywane z katalogu MCP, ponieważ są zadeklarowane jako `read_only=False`.

Narzędzia diagnostyczne pozostają dostępne.

Jest to przydatne, gdy chcesz tymczasowo wrócić do działania na poziomie 1 bez modyfikowania `llm/__init__.py`.

---

## 14. Udostępnianie encji VTherm w Assist

Narzędzia mają dostęp wyłącznie do termostatów udostępnionych Assist.

W Home Assistant udostępnij wymagane encje, na przykład:

```text
climate.thermostat_salon
climate.thermostat_cuisine
climate.thermostat_salle
```

Nie trzeba udostępniać każdego urządzenia w domu.

---

# Łączenie z Codex

## 15. Dodaj serwer MCP

```bash
codex mcp add homeassistant \
  --url http://homeassistant.local:8123/api/mcp
```

Codex otwiera Home Assistant w przeglądarce w celu uwierzytelnienia OAuth.

Weryfikacja:

```bash
codex mcp list
```

Przykład:

```text
homeassistant  http://homeassistant.local:8123/api/mcp  enabled
```

Instalację i konfigurację oficjalnego serwera MCP Home Assistanta opisuje [dokumentacja referencyjna Home Assistanta](https://www.home-assistant.io/integrations/mcp_server/).

---

## 16. Sprawdź narzędzia VTherm

Prompt:

```text
Use only the homeassistant MCP server.
List all tools available on this server whose name contains
versatile_thermostat. Do not perform any action.
```

Przy poziomie 2A powinny być dostępne:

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

Pełny katalog zawiera sześć narzędzi odczytu i cztery narzędzia zapisu. Przy włączonej opcji **Read only** widoczne pozostaje tylko sześć narzędzi odczytu.

---

# Przykładowe pytania

## 17. Po francusku — odczyt i diagnostyka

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

## 18. Po francusku — akcje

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

## 19. Po angielsku — odczyt i diagnostyka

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

## 20. Po angielsku — akcje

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

# Rozwiązywanie problemów

## 21. Żadne narzędzie VTherm się nie pojawia

Najpierw sprawdź `llm_mode`. Użyj `all` lub `mcp_only` dla klientów połączonych przez oficjalny serwer MCP, a `all` dla agentów konwersacyjnych.

Sprawdź:

1. czy plik istnieje tutaj:

   ```text
   /config/custom_components/versatile_thermostat/llm/__init__.py
   /config/custom_components/versatile_thermostat/llm/exposure.py
   /config/custom_components/versatile_thermostat/recorder_export.py
   /config/custom_components/versatile_thermostat/tpi_history.py
   /config/custom_components/versatile_thermostat/tpi_regulation.py
   /config/custom_components/versatile_thermostat/tpi_identification.py
   ```

2. czy Home Assistant został uruchomiony ponownie;
3. czy VTherm ładuje się normalnie;
4. czy co najmniej jedna encja `climate` VTherm jest udostępniona Assist;
5. czy serwer MCP udostępnia API Assist/Device control;
6. czy klient MCP połączył się ponownie po restarcie.

Platforma `llm/__init__.py` jest ładowana na żądanie: brak komunikatu przy starcie w Home Assistant nie oznacza koniecznie, że plik nie został wykryty.

---

## 22. Narzędzia odczytu się pojawiają, narzędzia akcji nie

Sprawdź opcję:

```text
Model Context Protocol Server → Read only
```

Dla poziomu 2A:

```text
Read only = OFF
```

---

## 23. Akcja zostaje odrzucona

Wynik narzędzia zwykle podaje przyczynę:

- brak uwierzytelnionego kontekstu użytkownika;
- niewystarczające uprawnienia;
- temperatura poza dozwolonym zakresem;
- preset nie istnieje;
- tryb HVAC nieobsługiwany;
- błąd zwrócony przez usługę Home Assistanta.

Użyj `list_vtherms` lub `get_status`, aby pobrać wartości faktycznie obsługiwane przez encję.

---

# Optymalizacja współczynników TPI na podstawie historii

Wystarczy proste zapytanie, na przykład: „Czy współczynniki termostatu w sypialni rodziców są optymalne?” lub „Czy moje współczynniki są dobrze dostrojone?”. Opisy narzędzi kierują asystenta do sprawdzenia TPI tylko do odczytu i obliczenia, w razie potrzeby rozpoznając nazwę pomieszczenia. Użytkownicy nie muszą podawać nazw narzędzi ani `entity_id`, a dostęp do dashboardu nie jest warunkiem. Wybrany konektor musi udostępniać `check_tpi_optimization` i `analyze_tpi_coefficients`: przeformułowanie zapytania nie udostępni brakujących narzędzi. Wyniki pozostają eksploracyjnymi szacunkami, a nie dowodem optimum.

Trzy narzędzia uzupełniają istniejące:

| Narzędzie (sufiks `versatile_thermostat__…`) | Dostęp          | Etap                        |
| -------------------------------------------- | --------------- | --------------------------- |
| `check_tpi_optimization`                     | Tylko odczyt    | 1/3 — sprawdzenie           |
| `analyze_tpi_coefficients`                   | Tylko odczyt    | 2/3 — analiza               |
| `set_tpi_coefficients`                       | Jawny zapis     | 3/3 — opcjonalne zastosowanie |

Narzędzia odczytu przyjmują tylko `entity_id`. Klient zapowiada każdy etap przed wywołaniem; żadna praca w tle nie jest symulowana. Każda odpowiedź zawiera `stage`, `stage_number`, `stage_total` i `state_changed`.

Wykrywanie wykorzystuje załadowane obiekty natywnego handlera, algorytmu i menedżera, a nie zachowane opcje konfiguracji ani pozostałe dane uczenia. `regulation` podaje wykryty typ, `compatible` (założenie stałych współczynników), `analysis_mode`, `blocking_criterion` i `missing_information`. Przy wyłączonym głównym uczeniu i wyłączonym runtime `continuous_kext` klasyczne TPI jest akceptowane, nawet jeśli konfiguracja nadal zawiera te opcje. Przy włączonym natywnym Auto-TPI lub `continuous_kext` w czasie działania podejmowana jest próba obliczenia tylko do odczytu jako `adaptive_exploratory`, z `adaptive_tpi_fixed_coefficient_assumption_not_met`. `continuous_kext` może uczyć się i trwale zapisywać Kext niezależnie od `autolearn_enabled`; tymczasowe wykluczenie cyklu nie dowodzi bezczynności. SmartPI, inny algorytm lub niemożliwy do zweryfikowania stan natywny powoduje precyzyjną odmowę, bez twierdzenia o niewykazanej aktywności. Zapisy nadal wymagają klasycznego TPI. Aktualna migawka nie dowodzi braku uczenia w całym okresie historycznym.

`assessment` podaje ograniczenia spójności i nigdy nie certyfikuje optimum. `comparison.percent_delta` to ze znakiem zmiana procentowa (null od zera). `large_proposed_coefficient_change` oznacza bezwzględne zmiany ≥0,15 wewnętrznie / ≥0,01 zewnętrznie lub względne zmiany ≥50 %, w tym każdą zmianę od zera. Te progi wymagają przeglądu i nie dowodzą błędu. Odmowy naukowe i kontrole brakujących danych pozostają egzekwowane; nieudanych dopasowań nigdy nie wymusza się.

Ta wersja obsługuje `over_switch` z jednym lub wieloma fizycznymi przełącznikami. Zarejestrowane czasy WŁĄCZENIA są całkowane i uśredniane zgodnie z konwencją VTherm równego udziału mocy `device_power / N`, w tym przy przesuniętych fazach i przejściach krótszych niż minuta. Moc bezwzględna grzałki nie jest potrzebna. Ta konwencja nie mierzy nierównych mocy poszczególnych grzałek.

`over_valve` i `over_climate_valve` (klimatyzatory z bezpośrednią regulacją zaworu) są również obsługiwane **eksperymentalnie**. Wejście `u` to wspólne polecenie `valve_open_percent` zarejestrowane na VTherm, podzielone przez 100 i całkowane w każdej minucie. `sources.heating_source_kind` to `valve_open_percent_command_proxy`. Ten proxy nie jest potwierdzonym położeniem fizycznym, zmierzonym przepływem ani mocą cieplną; nieliniowość zaworu, progi otwarcia, temperatura wody, dostępność kotła, równoważenie i opóźnienia mogą wypaczać parę. Dobre dopasowanie statystyczne nie waliduje tych założeń. Brakujące, niekończone lub poza zakresem (0–100) polecenia są nieznane, nigdy nie są uzupełniane zerami, przycinane ani rekonstruowane z `hvac_action`.

Dla **wszystkich obsługiwanych typów**, `over_switch`, `over_valve` i `over_climate_valve`, każda odpowiedź sprawdzenia/analizy zawiera `experimental: true`, `verification_required_before_application: true`, `recommendation_reliable: false` oraz `experimental_notice` (FR/EN). Asystent musi przekazać: **„Experimental calculation: verify before any application; this pair is not a validated optimal setting.“** Dla zaworów wyjaśnij również `heating_proxy_note`. Zweryfikuj założenia i analizowany okres, porównaj z bieżącymi współczynnikami i monitoruj zachowanie po każdej jawnej decyzji o zastosowaniu. Ta kontrola nie certyfikuje niezawodności.

Zwykły `over_climate` bez bezpośredniej regulacji zaworem pozostaje odrzucany z `eligible: false`, `supported: false`, `reason: unsupported_thermostat_type`. Niejednoznaczne wirtualne polecenia także są odrzucane. Odczyty wymagają udostępnionego celu i uwierzytelnionego uprawnienia `READ` przed dostępem do Recordera.

Recorder dostarcza co najwyżej **ostatnie 14 dni**. Po wykluczeniach wymagane są co najmniej **7 dni faktycznie użytecznych minut**. Czujniki wewnętrzne i zewnętrzne pochodzą z efektywnej konfiguracji VTherm, w tym konfiguracji centralnej. Wyniki zawierają szczegóły `sources`, `history_requested_days`, `history_available_days`, `history_usable_days`, wykluczenia i bieżące ustawienia. Nie zakłada się żadnego okresu retencji Recordera.

Odpowiedź zawiera `applicability_note` (FR/EN): współczynniki są eksploracyjnymi szacunkami wynikającymi z analizowanego okresu, a ich przydatność w innych warunkach nie jest ustalona. Powtórz analizę na reprezentatywnym okresie, jeśli warunki grzania lub sposób użytkowania domu istotnie się zmienią albo regulacja się pogorszy, zanim rozważysz korektę. Sama zmiana temperatury zewnętrznej nie wymaga ponownego obliczenia.

Porównanie z Kalmanem jest wyłączone w odpowiedzi MCP: symulacje pokazują, że współczynniki w granicach mogą nadal być niedokładne. `experimental_estimator` zwraca `unavailable` z przyczyną `experimental_model_not_validated_for_application`, bez uruchamiania ani zwracania współczynników Kalmana. Estymator pozostaje dostępny do badań offline i odrzuca wartości spoza `[0, 10]` (wewnętrzne) i `[0, 1]` (zewnętrzne), niewystarczającą wzbudzenie oraz niestabilne estymacje. Przycinanie nigdy nie zamienia nieudanego dopasowania w użyteczny wynik. Te kontrole nie dowodzą niezawodności; OLS pozostaje eksploracyjny, a zastosowanie nigdy nie jest automatyczne. Przedziały bootstrap pozostają nieskalibrowane i nie są obcinane do granic usługi.

Temperatury używają siatki jednominutowej i przyczynowego podtrzymania ograniczonego do 60 minut. W przeciwieństwie do interpolacji zewnętrznej skryptu referencyjnego nie wykorzystuje się żadnego przyszłego pomiaru. Stany binarne HA utrzymują się do następnego zdarzenia; `unknown`/`unavailable` unieważniają interwał. Czujniki bezpieczeństwa fizycznego i diagnostycznego, odcinania mocy i okien są odczytywane przez Recorder, ponieważ sekcje diagnostyczne climate często nie są rejestrowane. Brak wymaganego źródła wykluczenia powoduje odmowę. Okresy trybów HVAC innych niż `heat`, aktywne zabezpieczenia, otwarte okna i brakujące dane są wykluczane. Każda rozdzielczość raportuje wykluczone cykle okien. Ta wersja wymaga, aby VTherm był skonfigurowany w °C; źródła w °F są przeliczane na °C.

Model zachowuje `ΔT = g × (T_ext - T_int) + B × u + q`, `coef_ext = g/B`, `A = 1-g` oraz `coef_int = (A-exp(-dt/tau_cl))/B`. Preferowana zbieżność to nadal **6 h**, z tabelą 3/4/5/6/8/10/12 h. Główna jest rzeczywista wartość `cycle_min`, obok dopasowań 10/20/30/60 minut, z jawnym przejściem awaryjnym do najbliższej poprawnej rozdzielczości. Każde dopasowanie wymaga 40 cykli, 80% poprawnych minut i referencyjnych granic fizycznych. Brakujące przedziały nigdy po cichu nie stają się dłuższymi cyklami.

Chronologiczny podział 70% trening / 30% walidacja, OLS `numpy.linalg.lstsq`, MAE, RMSE, R² ΔT i uwarunkowanie są zachowywane. Bootstrap czasowy używa 1000 powtórzeń, bloków 24-godzinnych i ziarna `20261030`; luki nie kompresują bloków. Zwracane są przybliżone 95% przedziały ufności. Mniej niż 30 zaakceptowanych fizycznych powtórzeń powoduje `bootstrap_failed`. Niefizyczne dopasowania lub liczby uwarunkowania ≥1000 są odrzucane; 100–1000 wymaga ostrożności. Niskie R² samo w sobie nie jest kryterium odrzucenia. Względny rozrzut `coef_ext` powyżej 25%, mniej niż trzy rozdzielczości lub szeroki przedział ufności wywołują ostrzeżenia. `recommendation_reliable: false` oznacza, że kandydata nie wolno opisywać jako wiarygodnego. Nie są wymagane ani generowane pliki CSV, wykresy, raporty ani inne pliki; zależności pandas/matplotlib nie są dodawane.

Analiza **nigdy nie stosuje** współczynników. Przedstaw wyniki, ograniczenia i porównanie, a następnie czekaj na decyzję użytkownika. Jawna bezpośrednia zmiana nie wymaga historii ani analizy:

```json
{"entity_id": "climate.thermostat_salon", "coef_int": 0.35, "coef_ext": 0.025}
```

Wymagany jest co najmniej jeden współczynnik; obsługiwane są częściowe aktualizacje. Zakresy usługi VTherm: `0 <= coef_int <= 10`, `0 <= coef_ext <= 1`, wyłącznie wartości skończone. Narzędzie ponownie sprawdza udostępnienie Assist, klasyczne TPI, uwierzytelnionego użytkownika i `CONTROL`, a następnie wywołuje wyłącznie `versatile_thermostat.set_tpi_parameters` z tym kontekstem. Istniejące ograniczenia konfiguracji centralnej i blokad nadal obowiązują w usłudze. Usługa może zapisać ustawienia; narzędzie nigdy nie zapisuje ConfigEntry bezpośrednio.

`large_change` oznacza bezwzględną zmianę o **0,15 dla coef_int**, **0,01 dla coef_ext** lub względną zmianę o **50%** (każda zmiana od zera jest duża). Są to progi potwierdzenia, a nie gwarancje bezpieczeństwa cieplnego. Narzędzie zwraca `large_change_confirmation_required`, `confirmation_required: true`, porównanie oraz `confirmation_token`, bez zapisu. Po dodatkowym jawnym potwierdzeniu użytkownika powtórz te same wartości z `confirm_large_change: true` i tokenem. Token wygasa po 10 minutach i jest powiązany z użytkownikiem, termostatem i dokładnym porównaniem; zmiana bieżących ustawień unieważnia go.

Po wywołaniu wartości są ponownie odczytywane z załadowanego obiektu VTherm, także po przeładowaniu: `previous`, `requested`, `applied`. Błędy po wywołaniu usługi zwracają `state_changed: null` i wymagają weryfikacji; nie twierdzą, że nic się nie zmieniło. Odmowy przed wywołaniem informują, że żaden współczynnik nie został zmieniony. Nigdy nie omijaj odmowy ogólnymi usługami.

MCP **Read only** zachowuje oba narzędzia analizy i ukrywa `set_tpi_coefficients`, podobnie jak pozostałe akcje.

---

# Odniesienia techniczne

- Home Assistant — Model Context Protocol Server
  https://www.home-assistant.io/integrations/mcp_server/

- Home Assistant Core — platforma LLM `climate`
  https://github.com/home-assistant/core/blob/dev/homeassistant/components/climate/llm.py

- Home Assistant Core — API `Tool`, `ToolResult`, `ToolAnnotations`
  https://github.com/home-assistant/core/blob/dev/homeassistant/helpers/llm.py

- Home Assistant Core — usługi `climate`
  https://github.com/home-assistant/core/blob/dev/homeassistant/components/climate/

- Home Assistant Core — konfiguracja MCP Server (`read_only`, `require_admin`)
  https://github.com/home-assistant/core/blob/dev/homeassistant/components/mcp_server/config_flow.py

- Versatile Thermostat — oficjalne repozytorium
  https://github.com/jmcollin78/versatile_thermostat

- Versatile Thermostat — dokumentacja referencyjna
  https://www.versatile-thermostat.org/fr/docs/reference/

- Versatile Thermostat — kolektor logów
  https://www.versatile-thermostat.org/fr/docs/feature-logs-collector/

- Versatile Thermostat — analizator logów
  https://www.versatile-thermostat.org/fr/debugger/


---

## Historia Recordera: eksporty CSV i wykresy

Dla prośby „Zrób profesjonalny opisany wykres termostatu w kuchni z 48 h” asystent jest kierowany do `get_history`, a następnie do utworzenia wykresu po stronie klienta po pobraniu każdej strony. YAML ApexCharts/Lovelace jest proponowany tylko wtedy, gdy wyraźnie zażądano konfiguracji dashboardu. Historię klimatu SmartPI można wykreślić, mimo że analiza współczynników TPI odrzuca SmartPI. Adnotacje muszą pochodzić z zarejestrowanych zdarzeń; narzędzie nie udostępnia historycznej mocy SmartPI ani historii fizycznych przekaźników. Bieżące wartości nie mogą odtworzyć tych serii. Jeśli `get_history` nie występuje w katalogu konektora, asystent musi wyjaśnić to ograniczenie.

Narzędzie tylko do odczytu `versatile_thermostat__get_history` wysyła do klienta MCP zarejestrowaną historię encji klimatu VTherm: stan, zmierzoną temperaturę, cel, akcję HVAC i preset, jeśli zostały zarejestrowane. Obsługuje wszystkie typy VTherm niezależnie od analizy TPI. Nie udostępnia całego Recordera ani historii powiązanych czujników i przekaźników.

Klient (ChatGPT, Claude, Gemini, Codex itd.) pobiera dane i tworzy pliki CSV lub wykresy zgodnie ze swoimi możliwościami. Przykłady: „Wyeksportuj tydzień historii salonu jako CSV” lub „Narysuj temperaturę i cel w biurze z dwóch dni”.

Parametry: `entity_id`, `start_time`, `end_time` (ISO 8601 ze strefą czasową), `offset` (domyślnie 0) i `limit` (domyślnie 500, maksimum 500). Okres obejmuje co najwyżej 14 dni; dłuższe okresy podziel. Pobieraj każdą stronę za pomocą `next_offset` i tych samych granic, aż wartość wyniesie `null`. Wyniki zawierają `rows`, `total_rows`, `next_offset`, `pagination_complete`, znaczniki czasu UTC oraz dostępne zarejestrowane atrybuty. Paginacja nie jest zamrożoną migawką Recordera.

Dostęp mają tylko VTherm nadal udostępnione Assist, dla uwierzytelnionego użytkownika z uprawnieniem odczytu. Punkty reprezentują zarejestrowane zmiany, a nie regularne próbki; Recorder może przenieść stan do początku okresu. Brakujące pola pozostają `null`, a `unknown`/`unavailable` są jawnie zachowane. Retencja, wykluczenia i przerwy mogą ograniczać dane; ukończona paginacja nie gwarantuje pełnej historii. Klient musi ujawniać te ograniczenia i nigdy nie może wymyślać brakujących wartości. Konfiguracja nie jest zmieniana.
