# Sterowanie kotłem głównym

- [Sterowanie kotłem głównym](#le-contrôle-dune-chaudière-centrale-controlling-a-central-boiler)
  - [Zasady](#principle)
    - [Udział mocy w zapotrzebowaniu kotła](#udział-mocy-w-zapotrzebowaniu-kotła)
  - [Konfiguracja](#configuration)
    - [Jak znaleźć właściwą akcję?](#how-to-find-the-right-action)
  - [Decyzja wtyczki](#decyzja-wtyczki)
  - [Zdarzenia](#events)
  - [Ostrzeżenie](#warning)

Możesz sterować kotłem głównym. Jak długo możliwe jest jego załączanie lub wyłączanie z poziomu Home Assistanta, integracja `Versatile Thermostat` będzie w stanie kontrolować go bezpośrednio.

## Zasady

Podstawowa zasada działania jest następująca:
1. Dodawana jest nowa encja typu `binary_sensor`, domyślnie nazwana `binary_sensor.central_configuration_central_boiler`.
2. W konfiguracji termostatu określasz, czy ma on sterować kotłem. W instalacji heterogenicznej niektóre termostaty _VTherm_ powinny sterować kotłem, a inne nie. Dlatego w konfiguracji każdego termostatu należy wskazać, czy ma on sterować kotłem. Każdemu termostatowi _VTherm_ sterującemu kotłem można przypisać moc.
3. `binary_sensor.central_configuration_central_boiler` nasłuchuje zmian stanu w urządzeniach typu _VTherm_ oznaczonych jako sterujące kotłem.
4. Gdy liczba urządzeń sterowanych termostatem _VTherm_, które żądają ogrzewania (tj. gdy ich `hvac_action` zmienia się na `Heating`), osiągnie konfigurowalny próg **lub** suma żądanej mocy osiągnie próg mocy, `binary_sensor.central_configuration_central_boiler` włącza się, a jeśli skonfigurowano usługę aktywacji, zostanie ona wywołana.
5. Jeśli żaden z niezerowych progów nie jest już osiągany, `binary_sensor.central_configuration_central_boiler` wyłącza się, a jeśli skonfigurowano usługę dezaktywacji, zostanie ona wywołana.
6. Masz dostęp do czterech encji:
   - Encja typu `number`, domyślnie nazwana `number.boiler_activation_threshold`, która określa próg aktywacji. Próg ten to liczba urządzeń (grzejników) żądających ogrzewania.
   - Encja typu `sensor`, domyślnie nazwana `sensor.nb_device_active_for_boiler`, która pokazuje liczbę urządzeń żądających ogrzewania. Na przykład termostat z 4 zaworami, z których 3 żądają ogrzewania, spowoduje, że sensor ten pokaże wartość 3. Zalicza się tu tylko te urządzenia spośród tych termostatów _VTherm_, które oznaczone są jako sterujące kotłem głownym.
  - Encja typu `number` o nazwie `number.boiler_power_activation_threshold`, która określa próg żądanej mocy. Kocioł zostanie uruchomiony, gdy suma mocy żądanej przez termostaty _VTherm_ oznaczone jako sterujące kotłem osiągnie lub przekroczy ten próg.
  - Encja typu `sensor` o nazwie `sensor.total_power_active_for_boiler`, która pokazuje ostatnio obliczoną sumę mocy.

Kocioł główny zostanie uruchomiony, gdy zostanie osiągnięty lub przekroczony którykolwiek z dwóch progów: próg liczby aktywnych urządzeń podrzędnych **lub** próg żądanej mocy. Obowiązuje logiczne „LUB”. Ustawienie progu na zero wyłącza odpowiadające mu kryterium.

> **Uwaga dotycząca progu liczby aktywnych urządzeń podrzędnych:** W przypadku termostatów `over_climate`, również z bezpośrednim sterowaniem zaworami, zliczane są urządzenia z `devices_calling_for_boiler`, a nie z `device_actives`. Termostat klimatyczny sterowany nastawą musi zgłaszać działanie grzewcze lub chłodzące w obsługiwanym trybie. Przy bezpośrednim sterowaniu zaworami VTherm musi działać w trybie HEAT lub COOL, zapotrzebowanie musi być dodatnie, a aktywny zawór musi być sparowany z encją `climate`, która nie jest wyłączona; tryb uśpienia i rekalibracja wykluczają takie urządzenie. Pozostałe typy termostatów zachowują dotychczasowe zliczanie aktywnych urządzeń.

> **Uwaga dotycząca progu mocy:** W przypadku `over_climate` do zapotrzebowania kotła dodawana jest pełna wartość `mean_cycle_power`, jeśli `devices_calling_for_boiler` nie jest puste; w przeciwnym razie wkład wynosi zero. Filtr nie zmienia wartości `mean_cycle_power` wyświetlanej przez termostat. Na przykład wyświetlane 300 W daje wkład 0 W, gdy żadne urządzenie nie zgłasza zapotrzebowania, i pełne 300 W, gdy zgłasza je co najmniej jedno urządzenie; moc nie jest dzielona między urządzenia. W pozostałych typach termostatów opartych na TPI żądana moc może być niezerowa, mimo że progi otwarcia nie pozwalają uznać zaworów za aktywne.

Dzięki temu masz zawsze pod ręką informacje potrzebne do zarządzania i dostosowywania uruchamiania kotła.

Wszystkie te encje są powiązane z konfiguracją centralną.

![Boiler Control Entities](images/entitites-central-boiler.png)

### Udział mocy w zapotrzebowaniu kotła
Sposób obliczania mocy zależy od typu _VTherm_:
1. W termostatach opartych na TPI, z wyjątkiem `over_climate`, aktywna moc jest równa mocy skonfigurowanej dla urządzenia pomnożonej przez `on_percent` z algorytmu TPI. Zmienia się więc wraz z żądaną mocą grzewczą. Moc nie ma jednostki; należy używać tej samej jednostki we wszystkich termostatach _VTherm_.
2. W przypadku `over_climate` wkład do zapotrzebowania kotła jest albo pełny, albo zerowy: odpowiada całej wartości `mean_cycle_power`, jeśli co najmniej jedno urządzenie podrzędne znajduje się na liście `devices_calling_for_boiler`; w przeciwnym razie wynosi zero. Filtr wpływa wyłącznie na wkład do sensora kotła, a nie na wartość `mean_cycle_power` wyświetlaną przez termostat.

## Konfiguracja
Aby skonfigurować tę funkcję, użyj konfiguracji centralnej (patrz: [konfiguracja](#configuration)) i zaznacz pole `Dodaj kocioł główny`:

![Add a Central Boiler](images/config-central-boiler-1.png)

W kolejnym oknie konfiguracyjnym możesz podać konfigurację dla akcji (np. usług), które mają być wywoływane przy włączaniu/wyłączaniu kotła:

![Add a Central Boiler](images/config-central-boiler-2.png)

Pierwszy parametr określa opóźnienie w sekundach przed aktywacją kotła. Wartość domyślna to 0, co oznacza, że kocioł jest aktywowany natychmiast po przekroczeniu progu. Jeśli musisz dać zawórom czas na otwarcie (na przykład), ustaw dodatnią wartość w sekundach. Niektóre zawory systemów ogrzewania podłogowego mogą otwierać się przez kilka minut i mogłoby być szkodliwe aktywować pompę kotła przed pełnym otwarciem zaworów.

Drugi parametr odpowiada **opóźnieniu keep-alive** w sekundach. Ten parametr umożliwia okresowe ponowne wysyłanie polecenia aktywacji kotła, aby zapewnić, że kocioł pozostaje włączony. Na przykład, jeśli polecenie kotła nie zostanie prawidłowo odebrane lub kocioł wyłączy się samodzielnie, to samo polecenie będzie wysyłane w regularnych odstępach czasu. Wartość domyślna to 0, co oznacza, że keep-alive jest wyłączony. Jeśli chcesz włączyć tę funkcję, ustaw dodatnią wartość w sekundach (na przykład 60, aby ponownie wysłać polecenie co minutę). Ten parametr jest opcjonalny i można go pozostawić na 0, jeśli go nie potrzebujesz.

Akcje (np. usługi) są konfigurowane zgodnie z opisem na stronie:
1. Ogólny format to `entity_id/service_id[/attribute:value]` (gdzie `/attribute:value` jest opcjonalne).
2. `entity_id` to nazwa encji sterującej kotłem w formie `domain.entity_name`. Na przykład: `switch.chaudiere` dla kotła sterowanego przełącznikiem, `climate.chaudière` dla kotła sterowanego termostatem lub dowolna inna encja umożliwiająca sterowanie kotłem (nie ma tu ograniczeń). Możesz także przełączać pomocnicze encje (`helpers`), takie jak `input_boolean` czy `input_number`.
3. `service_id` to nazwa usługi, która ma zostać wywołana, w formie `domain.service_name`. Na przykład: `switch.turn_on`, `switch.turn_off`, `climate.set_temperature`, `climate.set_hvac_mode` są poprawnymi przykładami.
4. Niektóre usługi wymagają parametru. Może to być `HVAC Mode` dla `climate.set_hvac_mode` lub docelowa temperatura dla `climate.set_temperature`. Parametr ten powinien być skonfigurowany w formacie `attribute:value` na końcu ciągu.

Przykłady (dostosuj je do Twojego przypadku):
- `climate.chaudiere/climate.set_hvac_mode/hvac_mode:heat`: aby włączyć termostat kotła w tryb grzania.
- `climate.chaudiere/climate.set_hvac_mode/hvac_mode:off`: aby wyłączyć termostat kotła.
- `switch.pompe_chaudiere/switch.turn_on`: aby włączyć przełącznik zasilający pompę kotła.
- `switch.pompe_chaudiere/switch.turn_off`: aby wyłączyć przełącznik zasilający pompę kotła.
-  ...

### Użycie szablonu jako wartości
Wartość (część po `attribute:`) może być szablonem Home Assistant. Szablon jest renderowany przy każdym wysłaniu polecenia: przy włączeniu, wyłączeniu oraz przy każdym keep-alive. Wartość może zawierać `/` i `:`.

Przykład dla kotła sterowanego regulatorem pokojowym, którego temperatura zadana jest względna do jego własnej zmierzonej temperatury:
- włączenie: `climate.thermostat_hc1/climate.set_temperature/temperature:{{ state_attr('climate.thermostat_hc1', 'current_temperature') | float(20) + 1 }}`
- wyłączenie: `climate.thermostat_hc1/climate.set_temperature/temperature:{{ state_attr('climate.thermostat_hc1', 'current_temperature') | float(20) - 2 }}`

> **Wskazówka**
> Użyj `float(wartość_domyślna)`, aby szablon nigdy nie zawodził, i włącz keep-alive, aby temperatura zadana podążała za zmierzoną temperaturą. Jeśli szablonu nie można wyrenderować, polecenie jest pomijane, a błąd zapisywany w logach. Szablon, który się nie kompiluje, jest odrzucany podczas walidacji konfiguracji.

### Jak znaleźć właściwą akcję?
Aby wybrać właściwą akcję, możesz przejść w Home Assistancie do sekcji `Narzędzia deweloperskie -> Akcje`, wyszukać akcję do wywołania, encję do sterowania oraz wszelkie wymagane parametry. Kliknij przycisk `Wykonaj akcję`. Jeśli Twój kocioł się uruchomi, oznacza to, że konfiguracja jest poprawna. Następnie przełącz się w tryb YAML i skopiuj parametry.

Przykład:

W sekcji `Narzędzia deweloperskie -> Akcje`:

![Service Configuration](images/dev-tools-turnon-boiler-1.png)

W trybie YAML:

![Service Configuration](images/dev-tools-turnon-boiler-2.png)

Konfiguracja akcji załączenia będzie wyglądać następująco: `climate.sonoff/climate.set_hvac_mode/hvac_mode:heat` (zwróć uwagę na usunięcie spacji w `hvac_mode:heat`).

Zrób to samo dla akcji wyłączenia.

## Decyzja wtyczki

Wtyczka zbudowana na pakiecie [`vtherm_api`](https://github.com/jmcollin78/vtherm_api) może podejmować decyzję o kotle zamiast obu progów. Poza kotłem głównym skonfigurowanym jak wyżej, z jego akcją włączenia lub wyłączenia, w _VTherm_ nie trzeba niczego konfigurować: wtyczka rejestruje się sama i może to zrobić tylko jedna wtyczka. Dopóki jest zarejestrowana:

1. przy każdej decyzji _VTherm_ pyta wtyczkę, czy kocioł ma grzać. Wtyczka odpowiada: włącz albo wyłącz, albo zostawia decyzję progom,
2. _VTherm_ nadal wywołuje akcje włączenia i wyłączenia, stosuje opóźnienie włączenia i keep-alive, aktualizuje `binary_sensor.central_configuration_central_boiler` i wysyła opisane niżej [zdarzenia](#zdarzenia): zmienia się tylko to, kto decyduje,
3. progi znów decydują, gdy tylko wtyczka zostawi im decyzję, zakończy się błędem albo zostanie usunięta. Wyłączenie nie ma opóźnienia, więc przeładowanie wtyczki może wyłączyć i ponownie włączyć kocioł,
4. dopóki konfiguracja centralna nie jest załadowana (na przykład podczas jej przeładowania), wtyczka nie jest pytana, a kocioł zachowuje swój stan. Jeśli kocioł główny zostanie wyłączony w konfiguracji centralnej, kocioł pozostaje w tym stanie, a skonfigurowany keep-alive dalej ponawia jego ostatnie polecenie, dopóki kocioł główny nie zostanie ponownie włączony albo Home Assistant nie uruchomi się ponownie,
5. w logach wiersz `NEW EVENT` zapowiadający włączenie lub wyłączenie zawiera tekst `decided by`, a po nim nazwę modułu i klasy decydenta wtyczki, gdy zastosowano odpowiedź wtyczki.

_VTherm_ nie dodaje do decyzji wtyczki żadnej własnej reguły; na przykład nie sprawdza, czy jakiś grzejnik żąda ciepła. Ustaw progi na wartościach bezpiecznych same w sobie: przejmują sterowanie, gdy tylko wtyczka nie decyduje. Wtyczki są wymienione w [katalogu wtyczek](https://www.versatile-thermostat.org/en/plugins/) na stronie.

## Zdarzenia

Każde pomyślne włączenie lub wyłączenie kotła wysyła zdarzenie z termostatu _VTherm_. Może ono zostać przechwycone przez automatyzację, na przykład w celu powiadomienia Cię o zmianie.
Zdarzenia wyglądają następująco:

Zdarzenie aktywacji:
```yaml
event_type: versatile_thermostat_central_boiler_event
data:
  central_boiler: true
  entity_id: binary_sensor.central_configuration_central_boiler
  name: Kocioł główny
  state_attributes: null
origin: LOCAL
time_fired: "2024-01-14T11:33:52.342026+00:00"
context:
  id: 01HM3VZRJP3WYYWPNSDAFARW1T
  parent_id: null
  user_id: null
```

Zdarzenie deaktywacji:
```yaml
event_type: versatile_thermostat_central_boiler_event
data:
  central_boiler: false
  entity_id: binary_sensor.central_configuration_central_boiler
  name: Kocioł główny
  state_attributes: null
origin: LOCAL
time_fired: "2024-01-14T11:43:52.342026+00:00"
context:
  id: 01HM3VZRJP3WYYWPNSDAFBRW1T
  parent_id: null
  user_id: null
```

## Ostrzeżenie

> ![Astuce](images/tips.png) _*Uwaga*_
>
> Sterowanie kotłem za pomocą oprogramowania lub automatyki domowej może stwarzać ryzyko dla jego prawidłowego działania. Przed użyciem tych funkcji upewnij się, że Twój kocioł posiada odpowiednie zabezpieczenia i że działają one poprawnie.

Na przykład włączenie kotła przy wszystkich zamkniętych zaworach może spowodować nadmierny i niekontrolowany wzrost ciśnienia, co może stwarzać zagrożenie.
