# Dokumentacja Referencyjna

- [Dokumentacja Referencyjna](#dokumentacja-referencyjna)
  - [Parametry](#parametry)
- [Konfiguracja w trybie eksperckim](#konfiguracja-w-trybie-eksperckim)
  - [Parametry samoregulacji w trybie eksperckim](#parametry-samoregulacji-w-trybie-eksperckim)
  - [Wyłączenie sprawdzania czujnika zewnętrznego w trybie bezpieczeństwa](#wyłączenie-sprawdzania-czujnika-zewnętrznego-w-trybie-bezpieczeństwa)
  - [Maksymalny limit mocy grzewczej](#maksymalny-limit-mocy-grzewczej)
  - [Parametry automatycznej detekcji otwarcia okna](#parametry-automatycznej-detekcji-otwarcia-okna)
  - [Przechowywanie plików dziennika (Log Buffer)](#przechowywanie-plików-dziennika-log-buffer)
- [Sensory](#sensory)
- [Akcje (Usługi)](#akcje-usługi)
  - [Wymuszanie obecności/zajętości](#wymuszanie-obecnościzajętości)
  - [Modyfikacja ustawień bezpieczeństwa](#modyfikacja-ustawień-bezpieczeństwa)
  - [Pomijanie sprawdzania stanu okna](#pomijanie-sprawdzania-stanu-okna)
  - [Zmiana parametrów TPI](#zmiana-parametrów-tpi)
  - [Preset czasowy](#preset-czasowy)
- [Zdarzenia](#zdarzenia)
- [Atrybuty własne](#atrybuty-własne)
  - [For _VTherm_](#for-vtherm)
  - [For central configuration](#for-central-configuration)
  - [Atrybuty własne konfiguracji centralnej](#atrybuty-własne-konfiguracji-centralnej)

## Parametry

| Parametr                                  | Nazwa                                                             | Termostat<br>na<br>Przełączniku | Termostat<br>na<br>Klimacie | Termostat<br>na<br>Zaworze | Konfiguracja<br>Centralna |
| ----------------------------------------- | ----------------------------------------------------------------- | ------------------------------- | --------------------------- | -------------------------- | ------------------------- |
| ``name``                                  | Nazwa                                                             | X                               | X                           | X                          | -                         |
| ``thermostat_type``                       | Typ termostatu                                                    | X                               | X                           | X                          | -                         |
| ``temperature_sensor_entity_id``          | Identyfikator encji sensora temperatury                           | X                               | X (auto-regulacja)          | X                          | -                         |
| ``external_temperature_sensor_entity_id`` | Identyfikator encji sensora temperatury zewnętrznej               | X                               | X (auto-regulacja)          | X                          | X                         |
| ``cycle_min``                             | Czas trwania cyklu (w min.)                                       | X                               | X                           | X                          | -                         |
| ``temp_min``                              | Minimalna dopuszczalna temperatura                                | X                               | X                           | X                          | X                         |
| ``temp_max``                              | Maksymalna dopuszczalna temperatura                               | X                               | X                           | X                          | X                         |
| ``device_power``                          | Moc urządzenia                                                    | X                               | X                           | X                          | -                         |
| ``use_central_mode``                      | Sterowanie centralne aktywne                                      | X                               | X                           | X                          | -                         |
| ``use_window_feature``                    | Z detekcją otwarcia okna                                          | X                               | X                           | X                          | -                         |
| ``use_motion_feature``                    | Z detekcją ruchu                                                  | X                               | X                           | X                          | -                         |
| ``use_power_feature``                     | Z zarządzaniem mocą                                               | X                               | X                           | X                          | -                         |
| ``use_presence_feature``                  | Z detekcją obecności                                              | X                               | X                           | X                          | -                         |
| ``heater_entity1_id``                     | 1-szy grzejnik                                                    | X                               | -                           | -                          | -                         |
| ``heater_entity2_id``                     | 2-gi grzejnik                                                     | X                               | -                           | -                          | -                         |
| ``heater_entity3_id``                     | 3-ci grzejnik                                                     | X                               | -                           | -                          | -                         |
| ``heater_entity4_id``                     | 4-ty grzejnik                                                     | X                               | -                           | -                          | -                         |
| ``heater_keep_alive``                     | Częstość odświerzania stanu                                       | X                               | -                           | -                          | -                         |
| ``proportional_function``                 | Algorytm                                                          | X                               | -                           | -                          | -                         |
| ``climate_entity1_id``                    | 1-szy termostat podstawowy                                        | -                               | X                           | -                          | -                         |
| ``climate_entity2_id``                    | 2-gi termostat podstawowy                                         | -                               | X                           | -                          | -                         |
| ``climate_entity3_id``                    | 3-ci termostat podstawowy                                         | -                               | X                           | -                          | -                         |
| ``climate_entity4_id``                    | 4-ty termostat podstawowy                                         | -                               | X                           | -                          | -                         |
| ``valve_entity1_id``                      | 1-szy zawór podstawowy                                            | -                               | -                           | X                          | -                         |
| ``valve_entity2_id``                      | 2-gi zawór podstawowy                                             | -                               | -                           | X                          | -                         |
| ``valve_entity3_id``                      | 3-ci zawór podstawowy                                             | -                               | -                           | X                          | -                         |
| ``valve_entity4_id``                      | 4-ty zawór podstawowy                                             | -                               | -                           | X                          | -                         |
| ``ac_mode``                               | Tryb AC                                                           | X                               | X                           | X                          | -                         |
| ``tpi_coef_int``                          | Współczynnik delta temperatury wewnętrznej                        | X                               | -                           | X                          | X                         |
| ``tpi_coef_ext``                          | Współczynnik delta temperatury zewnętrznej                        | X                               | -                           | X                          | X                         |
| ``frost_temp``                            | Temperatura antyzamarzania                                        | X                               | X                           | X                          | X                         |
| ``window_sensor_entity_id``               | Identyfikator encji sensora okna                                  | X                               | X                           | X                          | -                         |
| ``window_delay``                          | Zwłoka w wyłączeniu (w sek.)                                      | X                               | X                           | X                          | X                         |
| ``window_auto_open_threshold``            | Górny próg automatycznej detekcji otwarcia okna (°/min)           | X                               | X                           | X                          | X                         |
| ``window_auto_close_threshold``           | Dolny próg automatycznej detekcji zamknięcia okna (°/min)         | X                               | X                           | X                          | X                         |
| ``window_auto_max_duration``              | Maksymalny czas trwania automatycznego wyłączenia (w min.)        | X                               | X                           | X                          | X                         |
| ``motion_sensor_entity_id``               | Identyfikator encji sensora ruchu                                 | X                               | X                           | X                          | -                         |
| ``motion_delay``                          | Zwłoka początku detekcji ruchu (w sek.)                           | X                               | X                           | X                          | -                         |
| ``motion_off_delay``                      | Zwłoka końca detekcji ruchu (w sek.)                              | X                               | X                           | X                          | X                         |
| ``motion_preset``                         | Preset po wykryciu początku ruchu                                 | X                               | X                           | X                          | X                         |
| ``no_motion_preset``                      | Preset po wykryciu końca ruchu                                    | X                               | X                           | X                          | X                         |
| ``power_sensor_entity_id``                | Identyfikator encji sensora mocy                                  | X                               | X                           | X                          | X                         |
| ``max_power_sensor_entity_id``            | Identyfikator encji sensora mocy maksymalnej                      | X                               | X                           | X                          | X                         |
| ``power_temp``                            | Temperatura podczar redukcji mocy                                 | X                               | X                           | X                          | X                         |
| ``presence_sensor_entity_id``             | Identyfikator encji sensora obecności (`true`=obecność)           | X                               | X                           | X                          | -                         |
| ``minimal_activation_delay``              | Minimalna zwłoka aktywacji                                        | X                               | -                           | -                          | X                         |
| ``minimal_deactivation_delay``            | Minimalna zwłoka deaktywacji                                      | X                               | -                           | -                          | X                         |
| ``safety_delay_min``                      | Maksymalna zwłoka między dwoma pomiarami temperatury              | X                               | -                           | X                          | X                         |
| ``safety_min_on_percent``                 | Procent mocy minimalnej do przejścia w tryb bezpieczny            | X                               | -                           | X                          | X                         |
| ``manual_override_duration_min``          | Czas ręcznego nadpisania przed powrotem do presetu (minuty)       | X                               | X                           | X                          | X                         |
| ``auto_regulation_mode``                  | Tryb samoregulacji                                                | -                               | X                           | -                          | -                         |
| ``auto_regulation_dtemp``                 | Próg samoregulacji                                                | -                               | X                           | -                          | -                         |
| ``auto_regulation_period_min``            | Minimalny czas samoregulacji                                      | -                               | X                           | -                          | -                         |
| ``inverse_switch_command``                | Przełącznk inwersji polecenia (przełączanie przewodem sterującym) | X                               | -                           | -                          | -                         |
| ``auto_regulation_use_device_temp``       | Temperatura wewnętrzna (własna) urządzenia                        | -                               | X                           | -                          | -                         |
| ``use_central_boiler_feature``            | Dodanie sterowania kotłem głównym                                 | -                               | -                           | -                          | X                         |
| ``central_boiler_activation_service``     | Usługa aktywacji kotła                                            | -                               | -                           | -                          | X                         |
| ``central_boiler_deactivation_service``   | Usługa deaktywacji kotła                                          | -                               | -                           | -                          | X                         |
| ``central_boiler_activation_delay_sec``   | Opóźnienie załączenia (w sekundach)                               | -                               | -                           | -                          | X                         |
| ``used_by_controls_central_boiler``       | Wskaźnik sterowania kotła termostatem                             | X                               | X                           | X                          | -                         |
# Konfiguracja w trybie eksperckim

Versatile Thermostat umożliwia konfigurację zaawansowanych parametrów bezpośrednio w pliku `configuration.yaml`. Te parametry są zarezerwowane dla zaawansowanych użytkowników i zapewniają dokładną kontrolę nad zachowaniem termostatu.

## Parametry samoregulacji w trybie eksperckim

Gdy _VTherm_ typu `over_climate` używa **trybu eksperckie** samoregulacji, możesz zadeklarować parametry regulacji bezpośrednio w pliku `configuration.yaml`. Pozwala to na precyzyjne dostrojenie zachowania regulacji.

Aby użyć tej funkcji, dodaj następujące wiersze do pliku `configuration.yaml`:

```yaml
versatile_thermostat:
  auto_regulation_expert:
    kp: 0.6
    ki: 0.1
    k_ext: 0.0
    offset_max: 10
    accumulated_error_threshold: 80
    overheat_protection: true
```

Parametry to:

| Parametr                      | Opis                                                                                                                                  | Typ                       | Przykład |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- | ------------------------- | -------- |
| `kp`                          | Współczynnik proporcjonalny zastosowany do surowego błędu temperatury (różnica między temperaturą docelową a rzeczywistą temperaturą) | Liczba zmiennoprzecinkowa | 0.6      |
| `ki`                          | Współczynnik całkowy stosowany do akumulacji błędów w czasie                                                                          | Liczba zmiennoprzecinkowa | 0.1      |
| `k_ext`                       | Współczynnik stosowany do różnicy między temperaturą wewnętrzną a zewnętrzną. Umożliwia kompensację zmian zewnętrznych                | Liczba zmiennoprzecinkowa | 0.0      |
| `offset_max`                  | Maksymalna korekta (przesunięcie), którą regulacja może zastosować do temperatury zadanej                                             | Liczba zmiennoprzecinkowa | 10       |
| `accumulated_error_threshold` | Maksymalny próg akumulacji błędu. Zapobiega nieskończonej akumulacji błędu                                                            | Liczba zmiennoprzecinkowa | 80       |
| `overheat_protection`         | Aktywuje ochronę przed przegrzaniem poprzez ograniczenie poprawek dodatnich (opcjonalnie)                                             | Wartość logiczna          | true     |

> ![Ważne](images/tips.png) _*Ważna uwaga*_
>
> - Te parametry dotyczą **wszystkich _VTherms_ w trybie eksperckim** w systemie. Nie jest możliwe posiadanie różnych konfiguracji dla różnych termostatów.
> - **Home Assistant musi zostać uruchomiony ponownie**, aby zmiany weszły w życie (lub możesz ponownie załadować integrację Versatile Thermostat za pośrednictwem Narzędzi Programisty).
> - Zapoznaj się z [dokumentacją samoregulacji](self-regulation.md#samoregulacja-w-trybie-eksperckim), aby znaleźć przykłady wstępnie zdefiniowanych konfiguracji.

## Wyłączenie sprawdzania czujnika zewnętrznego w trybie bezpieczeństwa

Domyślnie tryb bezpieczeństwa sprawdza, czy **czujnik temperatury zewnętrznej** regularnie wysyła dane. Jeśli jednak czujnik zewnętrzny nie jest obecny lub nie jest krytyczny dla Twojej instalacji, możesz wyłączyć to sprawdzenie.

Aby to zrobić, dodaj następujące wiersze do pliku `configuration.yaml`:

```yaml
versatile_thermostat:
  safety_mode:
    check_outdoor_sensor: false
```

| Parametr               | Opis                                                                                                                                   | Typ              | Domyślnie |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------------------------- | ---------------- | --------- |
| `check_outdoor_sensor` | Jeśli `true`, brak danych czujnika zewnętrznego wyzwoli tryb bezpieczeństwa. Jeśli `false`, będzie sprawdzany tylko czujnik wewnętrzny | Wartość logiczna | true      |

> ![Ważne](images/tips.png) _*Ważna uwaga*_
>
> - Ta modyfikacja dotyczy **wszystkich _VTherms_** w systemie
> - Wpływa na detekcję dla wszystkich termostatów w tym samym czasie
> - **Home Assistant musi zostać uruchomiony ponownie**, aby zmiany weszły w życie

## Maksymalny limit mocy grzewczej

Parametr `max_on_percent` pozwala na globalne ograniczenie maksymalnej mocy grzewczej dla całej instalacji. Może to być przydatne dla poszanowania ograniczeń elektrycznych lub regulowania obciążenia systemu.

Aby skonfigurować ten limit, dodaj następujący wiersz do pliku `configuration.yaml`:

```yaml
versatile_thermostat:
  max_on_percent: 0.9
```

| Parametr         | Opis                                                                               | Typ                       | Zakres     | Domyślnie |
| ---------------- | ---------------------------------------------------------------------------------- | ------------------------- | ---------- | --------- |
| `max_on_percent` | Maksymalny procent dozwolonej mocy grzewczej. `1.0` = 100% mocy, `0.9` = 90%, itd. | Liczba zmiennoprzecinkowa | 0.0 do 1.0 | 1.0       |

**Przykłady użycia**:
- `0.8`: ogranicza ogrzewanie do 80% wydajności
- `0.5`: ogranicza do 50% (przydatne w przypadku przeciążenia elektrycznego)
- `1.0`: brak ograniczenia (zachowanie domyślne)

> ![Ważne](images/tips.png) _*Ważna uwaga*_
>
> - To ograniczenie dotyczy **wszystkich _VTherms_** w systemie
> - Jest stosowane natychmiast bez ponownego uruchamiania
> - Wpływa na maksymalną moc obliczaną w każdym cyklu

## Parametry automatycznej detekcji otwarcia okna

Używając automatycznej detekcji otwarcia okna (opartej na spadzie temperatury), możesz dostroić parametry wygładzania temperatury, aby poprawić detekcję.

Aby skonfigurować te parametry, dodaj następujące wiersze do pliku `configuration.yaml`:

```yaml
versatile_thermostat:
  short_ema_params:
    max_alpha: 0.5
    halflife_sec: 300
    precision: 2
```

| Parametr       | Opis                                                                                                                            | Typ                       | Zakres     | Domyślnie |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------- | ------------------------- | ---------- | --------- |
| `max_alpha`    | Maksymalny współczynnik wygładzania (alfa) dla średniej ruchomej wykładniczej. Kontroluje czułość na szybkie zmiany temperatury | Liczba zmiennoprzecinkowa | 0.0 do 1.0 | 0.5       |
| `halflife_sec` | Okres półtrwania w sekundach dla obliczenia średniej ruchomej. Określa, jak szybko stare wartości tracą wagę                    | Liczba całkowita          | > 0        | 300       |
| `precision`    | Liczba miejsc dziesiętnych zachowywanych w obliczeniu średniej ruchomej                                                         | Liczba całkowita          | > 0        | 2         |

**Znaczenie parametrów**:
- **`max_alpha`**: wyższa wartość sprawia, że detekcja jest bardziej reaktywna na nagłe zmiany (szybsza detekcja, ale bardziej wrażliwa na fałsze alarmy)
- **`halflife_sec`**: krótszy czas sprawia, że algorytm szybciej zapomina stare wartości (szybsza detekcja)
- **`precision`**: kontroluje zaokrąglenie obliczenia (rzadko wymaga dostrojenia)

> ![Ostrzeżenie](images/tips.png) _*Te parametry są czułe*_
>
> - Te parametry wpływają na automatyczną detekcję otwarcia okna
> - Dotyczą **wszystkich _VTherms_** w systemie
> - Dostosuj je tylko w przypadku problemów z detekcją (fałsze alarmy lub brak detekcji)
> - Zapoznaj się z [sekcją rozwiązywania problemów](troubleshooting.md#dostosowanie-parametrów-detekcji-otwarcia-okna-w-trybie-automatycznym), aby uzyskać więcej szczegółów

## Przechowywanie plików dziennika (Log Buffer)

Versatile Thermostat przechowuje wewnętrzne dzienniki do rozwiązywania problemów. Można skonfigurować okres przechowywania tych dzienników.

Aby skonfigurować ten czas przechowywania, dodaj następujący wiersz do pliku `configuration.yaml`:

```yaml
versatile_thermostat:
  log_buffer_max_age_hours: 24
```

| Parametr                   | Opis                                                                                                       | Typ              | Zakres | Domyślnie |
| -------------------------- | ---------------------------------------------------------------------------------------------------------- | ---------------- | ------ | --------- |
| `log_buffer_max_age_hours` | Maksymalny okres przechowywania dziennika w godzinach. Dzienniki starsze niż to będą automatycznie usuwane | Liczba całkowita | > 0    | 24        |

**Przykłady użycia**:
- `12`: przechowuje dzienniki z ostatnich 12 godzin
- `24`: przechowuje dzienniki przez 24 godziny (1 dzień)
- `72`: przechowuje dzienniki przez 72 godziny (3 dni) dla rozszerzonego rozwiązywania problemów

> ![Ważne](images/tips.png) _*Zarządzanie pamięcią*_
>
> - Dłuższy czas przechowywania zużywa więcej pamięci
> - Ta konfiguracja dotyczy **wszystkich _VTherms_** w systemie
> - Dzienniki są przydatne do rozwiązywania problemów za pośrednictwem punktu końcowego pobierania dziennika
# Sensory

W termostacie dostępne są sensory wizualizujące alerty i stan wewnętrzny samego termostatu. Są one dostępne w encjach urządzenia powiązanych z termostatem:

Są to kolejno:
1. główna encja `climate` do sterowania termostatem,
2. energia zużyta przez termostat (wartość stale rosnąca),
3. czas ostatniego odczytu temperatury zewnętrznej,
4. czas ostatniego odczytu temperatury wewnętrznej,
5. średnia moc urządzenia w cyklu (tylko dla TPI),
6. czas trwania stanu wyłączenia podczas cyklu (tylko TPI),
7. czas trwania stanu załączenia podczas cyklu (tylko TPI),
8. stan redukcji obciążenia,
9. procent mocy w trakcie cyklu (tylko TPI),
10. stan obecności (jeśli skonfigurowano zarządzanie obecnością),
11. stan bezpieczeństwa,
12. stan okna (jeśli skonfigurowano zarządzanie oknem),
13. stan ruchu (jeśli skonfigurowano zarządzanie ruchem),
14. procent otwarcia zaworu (dla typu `termostat na zaworze`),

Dostępność tych encji zależy od tego, czy odpowiednia funkcja została załączona.

Aby nadać kolory poszczególnym sensorom, w pliku `configuration.yaml` dodaj poniższe linie kodu , dostosowując je według własnych potrzeb:

```yaml
frontend:
  themes:
    versatile_thermostat_theme:
      state-binary_sensor-safety-on-color: "#FF0B0B"
      state-binary_sensor-power-on-color: "#FF0B0B"
      state-binary_sensor-window-on-color: "rgb(156, 39, 176)"
      state-binary_sensor-motion-on-color: "rgb(156, 39, 176)"
      state-binary_sensor-presence-on-color: "lightgreen"
      state-binary_sensor-running-on-color: "orange"
```

...i wybierz motyw ```versatile_thermostat_theme``` w panelu konfiguracyjnym. Otrzymasz coś podobnego do tego:

![image](images/colored-thermostat-sensors.png)

# Akcje (Usługi)

Ta niestandardowa implementacja oferuje określone akcje (usługi), ułatwiające integrację z innymi komponentami Home Assistanta.

## Wymuszanie obecności/zajętości
Ta usługa umożliwia wymuszenie stanu obecności niezależnie od czujnika obecności. Może to być przydatne, jeśli chcesz zarządzać obecnością za pośrednictwem usługi, a nie czujnika. Na przykład, możesz użyć alarmu do wymuszenia nieobecności, gdy ten jest włączony.

Kod wywołujący tę akcję jest następujący:

```yaml
service : versatile_thermostat.set_presence
Les données:
    présence : "off"
cible:
    entity_id : climate.my_thermostat
```

## Modyfikacja ustawień bezpieczeństwa
Usługa ta umożliwia dynamiczną modyfikację ustawień bezpieczeństwa, opisanych tutaj: [Zaawansowana konfiguracja](#advanced-configuration).
Jeśli termostat jest w trybie ``bezpiecznym``, nowe ustawienia zostaną zastosowane natychmiast.

Aby zmienić ustawienia bezpieczeństwa, zastosuj poniższy kod:
```yaml
service: versatile_thermostat.set_safety
data:
    min_on_percent: "0.5"
    default_on_percent: "0.1"
    delay_min: 60
target:
    entity_id: climate.my_thermostat
```

## Pomijanie sprawdzania stanu okna
Usługa ta umożliwia dynamiczne załączanie i wyłączanie funkcji pomijania stanu otwarcia okien (lub drzwi). To z kolei pozwala termostatom kontunuować grzanie nawet w sytuacji wykrycia otwarcia okna.
Przy wartości ``true``, zmiany stanu okna nie będą wpływały na termostat. Przy wartości ``false``, termostat zostanie wyłączony, jeśli okno będzie nadal otwarte.

Aby zmienić ustawienie pomijania stanu otwarcia okna, zastosuj poniższy kod:
```yaml
service: versatile_thermostat.set_window_bypass
data:
    bypass: true
target:
    entity_id: climate.my_thermostat
```

## Zmiana parametrów TPI
Wszystkie konfigurowalne parametry TPI mogą być modyfikowane poprzez wywołanie akcji (usługi): `versatile_thermostat.set_tpi_parameters`. Zmiany te są trwałe i pozostają zachowane także po ponownym uruchomieniu. Są one stosowane niezwłocznie, a aktualizacja termostatu jest wykonywana natychmiast, w chwili zmiany wartości któregokolwiek z tych parametrów.

Każdy parametr jest opcjonalny. Jeśli któryś z parametrów nie zostanie podany, zachowywana jest jego dotychczasowa wartość.

Oto przykładowy kod zmiany parametrów TPI za pomoca wspomnianej akcji (usługi):

```yaml
action: versatile_thermostat.set_tpi_parameters
data:
  tpi_coef_int: 0.5
  tpi_coef_ext: 0.01
  minimal_activation_delay: 10
  minimal_deactivation_delay: 10
  tpi_threshold_low: -2
  tpi_threshold_high: 5
target:
  entity_id: climate.sonoff_trvzb
```

## Preset czasowy
Te usługi umożliwiają tymczasowe wymuszenie presetu na termostacie przez określony czas. Szczegóły w [Preset czasowy](feature-timed-preset.md).

Aby aktywować preset czasowy:
```yaml
service: versatile_thermostat.set_timed_preset
data:
  preset: "boost"
  duration_minutes: 30
target:
  entity_id: climate.moj_termostat
```

Aby anulować preset czasowy przed upływem jego czasu:
```yaml
service: versatile_thermostat.cancel_timed_preset
target:
  entity_id: climate.moj_termostat
```

# Zdarzenia
Kluczowe zdarzenia z udziałem termostatów wywołują pojawienie się powiadomień za pośrednictwem magistrali komunikacyjnej.
Powiadomienia dotyczą następujących zdarzeń:

- ``versatile_thermostat_safety_event``: termostat wchodzi lub wychodzi z ustawień `bezpieczeństwo`
- ``versatile_thermostat_power_event``: termostat wchodzi lub wychodzi z ustawień `moc`
- ``versatile_thermostat_temperature_event``: co najmniej jeden z pomiarów temperatury termostatu nie został zaktualizowany przez ponad `safety_delay_min` minut.
- ``versatile_thermostat_hvac_mode_event``: termostat jest włączany lub wyłączany. To zdarzenie jest również raportowane podczas uruchamiania termostatu.
- ``versatile_thermostat_preset_event``: w termostacie wybrano nowy preset. To zdarzenie jest również raportowane podczas uruchamiania termostatu.
- ``versatile_thermostat_central_boiler_event``: zdarzenie zmiany stanu kotła
- ``versatile_thermostat_timed_preset_event``: zdarzenie wskazujące aktywację lub dezaktywację presetu czasowego

W przypadku presetów czasowych `start.original_preset` przewiduje preset zastosowany na końcu i odzwierciedla bieżący żądany preset; atrybut `timed_preset_manager.original_preset` jest aktualizowany na bieżąco. Pole `end.restored_preset` podaje faktycznie zastosowany preset. Po upływie czasu i po wywołaniu `cancel_timed_preset` stosowany jest aktualnie żądany preset.

Jeśli śledziłeś instrukcje, gdy termostat przełącza się w tryb bezpieczny, wyzwalane są 3 zdarzenia:
1. ``versatile_thermostat_temperature_event`` – wskazuje, że termometr przestał odpowiadać,
2. ``versatile_thermostat_preset_event`` – wskazuje przełączenie na ustawienie trybu `bezpiecznego`,
3. ``versatile_thermostat_hvac_mode_event`` – wskazuje potencjalne wyłączenie termostatu.

Każde zdarzenie przechowuje kluczowe wartości zdarzenia (temperatury, aktualne ustawienia, bieżąca moc, ...) oraz stany termostatu.
Możesz łatwo przechwytywać te zdarzenia w automatyzacji, na przykład w celu powiadamiania użytkowników.

# Atrybuty własne

Aby dostosować algorytm, masz dostęp do całego kontekstu widzianego i obliczanego przez termostat za pośrednictwem dedykowanych atrybutów. Możesz przeglądać (i używać) te atrybuty w sekcji `Narzędzia deweloperskie -> Stany` w Home Assistant. Wprowadź swój termostat, a zobaczysz:

![image](images/dev-tools-climate.png)

## For _VTherm_

Atrybuty własne są następujace:

| Atrybut                             | Znaczenie                                                                                                                                                                                                                                                                                                                           |
| ----------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| ``hvac_modes``                      | Lista trybów obsługiwanych przez termostat. Może zawierać `sleep`, który można wybrać tylko kartą kompatybilną z VTherm (taką jak [Versatile Thermostat UI Card](additions.md#karta-versatile-thermostat-ui-card)) lub akcją `versatile_thermostat.set_hvac_mode_sleep`; domyślna karta climate HA nie jest obsługiwana dla `sleep` |
| ``temp_min``                        | Temperatura minimana                                                                                                                                                                                                                                                                                                                |
| ``temp_max``                        | Temperatura maksymalna                                                                                                                                                                                                                                                                                                              |
| ``preset_modes``                    | Preset widoczny dla tego termostatu. Ukryte ustawienia nie są tu wyświetlane.                                                                                                                                                                                                                                                       |
| ``temperature_actuelle``            | Aktualna temperatura raportowana przez czujnik                                                                                                                                                                                                                                                                                      |
| ``temperature``                     | Temperatura docelowa                                                                                                                                                                                                                                                                                                                |
| ``hvac_action``                     | Najlepszy dostępny opis obserwowanej aktywności urządzenia podrzędnego; może różnić się od żądanego stanu lub być nieznany. Szczegóły bezpośredniego sterowania zaworem znajdują się poniżej                                                                                                                                          |
| ``preset_mode``                     | Aktualnie wybrany preset. Może być jednym z `preset_modes` lub ukrytym presetem, np. `moc`                                                                                                                                                                                                                                          |
| ``[eco/confort/boost]_temp``        | Temperatura skonfigurowana dla presetu `xxx`                                                                                                                                                                                                                                                                                        |
| ``[eco/confort/boost]_away_temp``   | Temperatura skonfigurowana dla presetu `xxx`, gdy `obecność` jest wyłączona lub ma wartość `not_home`.                                                                                                                                                                                                                              |
| ``temp_power``                      | Temperatura używana podczas wykrywania utraty sygnału                                                                                                                                                                                                                                                                               |
| ``on_percent``                      | Obliczony procent włączenia przez algorytm TPI                                                                                                                                                                                                                                                                                      |
| ``on_time_sec``                     | Okres załączenia (w sek.). Powinien wynosić ```on_percent * cycle_min```                                                                                                                                                                                                                                                            |
| ``off_time_sec``                    | Okres wyłączenia (w sek.). Powinien wynosić ```(1 - on_percent) * cycle_min```                                                                                                                                                                                                                                                      |
| ``cycle_min``                       | Cykl obliczeniowy (w min.)                                                                                                                                                                                                                                                                                                          |
| ``function``                        | Algorytm używany do obliczeń cyklu                                                                                                                                                                                                                                                                                                  |
| ``tpi_coef_int``                    | Wartość `współczynnika delty dla temperatury wewnętrznej` algorytmu TPI                                                                                                                                                                                                                                                             |
| ``tpi_coef_ext``                    | Wartość `współczynnika delty dla temperatury zewnętrznej` algorytmu TPI                                                                                                                                                                                                                                                             |
| ``saved_preset_mode``               | Ostatnio użyty preset przed automatycznym przełączeniem                                                                                                                                                                                                                                                                             |
| ``saved_target_temp``               | Ostatnia temperatura użyta przed automatycznym przełączeniem                                                                                                                                                                                                                                                                        |
| ``window_state``                    | Ostatni znany stan czujnika okna. `Brak`, jeśli czujnik nie jest skonfigurowany                                                                                                                                                                                                                                                     |
| ``is_window_bypass``                | `True`, jeśli pomijanie detekcji otwartego okna jest załączone                                                                                                                                                                                                                                                                      |
| ``motion_state``                    | Ostatni znany stan czujnika ruchu. `Brak`, jeśli detekcja ruchu nie jest skonfigurowana                                                                                                                                                                                                                                             |
| ``overpowering_state``              | Ostatni znany stan czujnika przeciążenia. `Brak`, jeśli zarządzanie energią nie jest skonfigurowane                                                                                                                                                                                                                                 |
| ``presence_state``                  | Ostatni znany stan czujnika obecności. `Brak`, jeśli detekcja obecności nie jest skonfigurowana                                                                                                                                                                                                                                     |
| ``safety_delay_min``                | Zwłoka w aktywacji trybu bezpiecznego, gdy jeden z dwóch czujników temperatury przestaje wysyłać pomiary                                                                                                                                                                                                                            |
| ``safety_min_on_percent``           | Procent grzania, poniżej którego termostat nie przełączy się w tryb bezpieczny                                                                                                                                                                                                                                                      |
| ``safety_default_on_percent``       | Procent grzania używany, gdy termostat pracuje w trybie bezpiecznym                                                                                                                                                                                                                                                                 |
| ``last_temperature_datetime``       | Data i czas ostatniego odczytu temperatury wewnętrznej (w formacie ISO8866)                                                                                                                                                                                                                                                         |
| ``last_ext_temperature_datetime``   | Data i czas ostatniego odczytu temperatury zewnętrznej (w formacie ISO8866)                                                                                                                                                                                                                                                         |
| ``safety_state``                    | Stan bezpieczny. `True` lub `false`                                                                                                                                                                                                                                                                                                 |
| ``minimal_activation_delay_sec``    | Minimalne opóźnienie aktywacji (w sek.)                                                                                                                                                                                                                                                                                             |
| ``minimal_deactivation_delay_sec``  | Minimalne opóźnienie deaktywacji (w sek.)                                                                                                                                                                                                                                                                                           |
| ``last_update_datetime``            | Data i czas tego stanu (w formacie ISO8866)                                                                                                                                                                                                                                                                                         |
| ``friendly_name``                   | Przyjazna nazwa termostatu                                                                                                                                                                                                                                                                                                          |
| ``supported_features``              | Kombinacja wszystkich funkcji obsługiwanych przez ten termostat. Zobacz dokumentację, aby uzyskać więcej informacji                                                                                                                                                                                                                 |
| ``valve_open_percent``              | Procent otwarcia zaworu                                                                                                                                                                                                                                                                                                             |
| ``vtherm_over_climate.underlying_temperature_tracking`` | `underlyings[entity_id].last_sent_temperature` — Temperatura zadana oczekiwana przez VTherm dla danego urządzenia lub `null`, jeśli jest nieznana. Po aktualizacji porównaj ją z atrybutem `temperature` urządzenia. Wartość nie potwierdza odebrania polecenia. |
| ``regulated_target_temperature``    | Temperatura docelowa obliczona przez samoregulację                                                                                                                                                                                                                                                                                  |
| ``is_inversed``                     | `True`, jeśli sterowanie jest odwrócone (dotyczy sterowania przewodowego z diodą)                                                                                                                                                                                                                                                   |
| ``is_controlled_by_central_mode``   | `True`, jeśli termostat może być sterowany centralnie                                                                                                                                                                                                                                                                               |
| ``last_central_mode``               | Ostatni użyty tryb centralny (`None`, jeśli termostat nie jest sterowany centralnie)                                                                                                                                                                                                                                                |
| ``is_used_by_central_boiler``       | Wskazuje, czy termostat może sterować centralnym kotłem                                                                                                                                                                                                                                                                             |
| ``hvac_off_reason``                 | Wskazuje powód wyłączenia termostatu (`hvac_off`). Może to być `Window`, `AutoSTART/autoSTOP`, `Manual` lub `Sleep`                                                                                                                                                                                                                 |
| ``hvac_mode_reason``                | Wskazuje powód bieżącego trybu termostatu (`hvac_mode`). Może to być `Window`, `AutoSTART/autoSTOP` (uszczegółowione według trybu zatrzymania: off, fan-only lub dry), `Central mode`, `Safety`, `Manual` lub `Sleep`                                                                                                               |
| ``is_sleeping``                     | Wskazuje, że VTherm jest w trybie uśpienia (dotyczy `over_climate` z bezpośrednim sterowaniem zaworem oraz `over_valve`)                                                                                                                                                                                                            |
| ``unavailable_underlying_entities`` | Lista podległych encji (climate, switch, zawór, liczby otwarcia/zamknięcia...) w stanie `unavailable` lub `unknown` po uruchomieniu VTherm. Pusta, jeśli wszystkie są dostępne                                                                                                                                                      |
| ``last_change_time_from_vtherm``    | Data i czas ostatniej zmiany dokonanej przez termostat                                                                                                                                                                                                                                                                              |
| ``is_device_active``                | `true`, jeśli co najmniej jedno urządzenie podrzędne jest obecnie obserwowane jako aktywne; nie oznacza to, że może zażądać uruchomienia centralnego kotła                                                                                                                                                                            |
| ``nb_device_actives``               | Liczba urządzeń podrzędnych obecnie obserwowanych jako aktywne                                                                                                                                                                                                                                                                      |
| ``device_actives``                  | Lista identyfikatorów urządzeń podrzędnych obecnie obserwowanych jako aktywne                                                                                                                                                                                                                                                        |
| ``devices_calling_for_boiler``      | Lista identyfikatorów urządzeń podrzędnych obecnie uprawnionych do zgłoszenia zapotrzebowania na centralny kocioł; może różnić się od ``device_actives``                                                                                                                       |
| ``is_calling_for_boiler``           | `true`, jeśli ``devices_calling_for_boiler`` nie jest pusta                                                                                                                                                                                                                                                                         |
| **SEKCJA `timed_preset_manager`**   | ------ |
| ``is_active``                       | `true`, gdy preset czasowy jest aktywny; w przeciwnym razie `false` |
| ``preset``                          | Nazwa aktywnego presetu czasowego (lub `null`, jeśli brak) |
| ``original_preset``                 | Bieżący żądany preset stosowany po zakończeniu; wartość aktualizowana na bieżąco, nie kopia sprzed timera (lub `null`) |
| ``end_time``                        | Data i godzina zakończenia presetu czasowego (format ISO, lub `null`) |
| ``remaining_time_min``              | Pozostały czas w minutach do zakończenia presetu czasowego |
| ``is_manual_override``              | `true`, jeśli aktywny preset czasowy jest ręcznym nadpisaniem |
| ``resume_preset``                   | Przerwany preset czasowy wznawiany po zakończeniu ręcznego nadpisania (lub `null`) |
| ``resume_end_time``                 | Data i godzina zakończenia przerwanego presetu czasowego (format ISO, lub `null`) |

## For central configuration

## Atrybuty własne konfiguracji centralnej

Atrybuty własne konfiguracji centralnej są dostepne w panelu _Narzędzia deweloperskie -> Stany_ w sensorze `binary_sensor.central_configuration_central_boiler`:

| Atrybut                                     | znaczenie                                                                            |
| ------------------------------------------- | ------------------------------------------------------------------------------------ |
| ``central_boiler_state``                    | The state of the central boiler. Can be `on` or `off`                                |
| ``is_central_boiler_configured``            | Indicates whether the central boiler feature is configured                           |
| ``is_central_boiler_ready``                 | Indicates whether the central boiler is ready                                        |
| **SECTION `central_boiler_manager`**        | ------                                                                               |
| ``is_on``                                   | true if the central boiler is on                                                     |
| ``activation_scheduled``                    | true if a boiler activation is scheduled (see `central_boiler_activation_delay_sec`) |
| ``delayed_activation_sec``                  | The boiler activation delay in seconds                                               |
| ``nb_active_device_for_boiler``             | The number of active devices controlling the boiler                                  |
| ``nb_active_device_for_boiler_threshold``   | The threshold of active devices before activating the boiler                         |
| ``total_power_active_for_boiler``           | The total active power of devices controlling the boiler                             |
| ``total_power_active_for_boiler_threshold`` | The total power threshold before activating the boiler                               |
| **SUB-SECTION `service_activate`**          | ------                                                                               |
| ``service_domain``                          | The domain of the activation service (e.g., switch)                                  |
| ``service_name``                            | The name of the activation service (e.g., turn_on)                                   |
| ``entity_domain``                           | The domain of the entity controlling the boiler (e.g., switch)                       |
| ``entity_name``                             | The name of the entity controlling the boiler                                        |
| ``entity_id``                               | The complete identifier of the entity controlling the boiler                         |
| ``data``                                    | Additional data passed to the activation service                                     |
| **SUB-SECTION `service_deactivate`**        | ------                                                                               |
| ``service_domain``                          | The domain of the deactivation service (e.g., switch)                                |
| ``service_name``                            | The name of the deactivation service (e.g., turn_off)                                |
| ``entity_domain``                           | The domain of the entity controlling the boiler (e.g., switch)                       |
| ``entity_name``                             | The name of the entity controlling the boiler                                        |
| ``entity_id``                               | The complete identifier of the entity controlling the boiler                         |
| ``data``                                    | Additional data passed to the deactivation service                                   |

Example values:

```yaml
central_boiler_state: "off"
is_central_boiler_configured: true
is_central_boiler_ready: true
central_boiler_manager:
  is_on: false
  activation_scheduled: false
  delayed_activation_sec: 10
  nb_active_device_for_boiler: 1
  nb_active_device_for_boiler_threshold: 3
  total_power_active_for_boiler: 50
  total_power_active_for_boiler_threshold: 500
  service_activate:
    service_domain: switch
    service_name: turn_on
    entity_domain: switch
    entity_name: controle_chaudiere
    entity_id: switch.controle_chaudiere
    data: {}
  service_deactivate:
    service_domain: switch
    service_name: turn_off
    entity_domain: switch
    entity_name: controle_chaudiere
    entity_id: switch.controle_chaudiere
    data: {}
device_class: running
icon: mdi:water-boiler-off
friendly_name: Central boiler
```

## `hvac_action` dla podległych encji climate ze sterowaną temperaturą zadaną

Dla VTherm `over_climate` bez bezpośredniego sterowania zaworem efektywna akcja jest wyznaczana na podstawie każdej podległej encji climate. Znany tryb HVAC `OFF` podległej encji ma pierwszeństwo przed sprzecznie zgłaszaną akcją. Brakująca akcja jest wyznaczana z temperatur tylko wtedy, gdy zarówno aktualna, jak i zadana temperatura są użyteczne. Nieznane akcje są pomijane podczas agregacji; konflikt `heating` i `cooling` albo `fan` i `drying` bez akcji termicznej daje nieznany wynik. W pozostałych przypadkach akcje termiczne mają pierwszeństwo, następnie `fan` lub `drying`, `idle` i `off`.

`devices_calling_for_boiler` zawiera identyfikatory podległych encji climate z efektywną akcją `heating` lub `cooling` tylko wtedy, gdy tryb VTherm to `HEAT`, `COOL` lub `AUTO`. To uprawnienie jest oddzielone od obserwowanej aktywności.

## `hvac_action` przy bezpośrednim sterowaniu zaworem

Dla VTherm `over_climate` z bezpośrednim sterowaniem zaworem wartość `hvac_action` jest szacowana na podstawie zgłaszanego otwarcia każdego zaworu i trybu HVAC powiązanej encji climate. Nie wynika z ostatniego polecenia zaworu i nie dowodzi rzeczywistego otwarcia ani przekazywania ciepła.

- Zawór jest obserwowany jako aktywny, gdy jego zgłaszane otwarcie jest ściśle większe niż `100 - max_closing_degree`. Ta obserwacja zasila `is_device_active` i `device_actives`, niezależnie od trybu VTherm, uśpienia i kalibracji.
- `devices_calling_for_boiler` zawiera zawór tylko wtedy, gdy VTherm działa w trybie `HEAT` lub `COOL`, obliczone zapotrzebowanie jest dodatnie, zawór jest obserwowany jako aktywny, a powiązana encja climate nie jest znana jako `OFF`. Nieznany lub niedostępny tryb tej encji nie wyklucza zaworu. Uprawnienie do zgłoszenia zapotrzebowania jest oddzielone od obserwowanej aktywności; uśpienie i kalibracja je wyłączają.
- Przy znanym otwarciu tryb powiązanej encji `HEAT` lub `COOL` daje `heating` lub `cooling`, gdy zawór jest obserwowany jako aktywny, a w przeciwnym razie `idle`. Dla `AUTO` lub `HEAT_COOL` kierunek ogrzewania/chłodzenia wynika z `ac_mode` VTherm. Tryb `OFF` powiązanej encji daje `off` tylko wtedy, gdy zawór nie jest obserwowany jako aktywny; w przeciwnym razie akcja jest nieznana. Brak danych o otwarciu lub nieznany tryb encji również oznacza nieznaną akcję. Uśpienie i kalibracja zawsze wymuszają `off`.