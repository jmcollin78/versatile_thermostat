
# Usuwanie problemów

[VTherm Assistant](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_assistant) pomaga diagnozować i wyjaśniać sytuacje oraz przeszukiwać dokumentację.

- [Usuwanie problemów](#usuwanie-problemów)
  - [System Heatzy](#system-heatzy)
  - [Grzejnik z przewodem sterującym (Nodon SIN-4-FP-21)](#grzejnik-z-przewodem-sterującym-nodon-sin-4-fp-21)
  - [System Netatmo](#system-netatmo)
  - [Kocioł główny nie działa](#kocioł-główny-nie-działa)
  - [Gdy grzeje tylko pierwszy grzejnik](#gdy-grzeje-tylko-pierwszy-grzejnik)
  - [Procent VTherm i stopień otwarcia zaworu różnią się](#procent-vtherm-i-stopień-otwarcia-zaworu-różnią-się)
  - [Grzejnik grzeje nawet po przekroczeniu zadanej temperatury lub nie grzeje, gdy temperatura w pomieszczeniu jest znacznie niższa od zadanej.](#grzejnik-grzeje-nawet-po-przekroczeniu-zadanej-temperatury-lub-nie-grzeje-gdy-temperatura-w-pomieszczeniu-jest-znacznie-niższa-od-zadanej)
    - [`Termostat na przełączniku` lub `termostat na zaworze`](#termostat-na-przełączniku-lub-termostat-na-zaworze)
    - [`Termostat na klimacie`](#termostat-na-klimacie)
  - [Dostosowanie parametrów detekcji otwarcia okna w trybie automatycznym](#dostosowanie-parametrów-detekcji-otwarcia-okna-w-trybie-automatycznym)
  - [Dlaczego _VTherm_ przechodzi w tryb *bezpieczny*?](#dlaczego-vtherm-przechodzi-w-tryb-bezpieczny)
    - [Jak wykryć tryb *bezpieczny*?](#jak-wykryć-tryb-bezpieczny)
    - [Jak wysłać powiadomienie o wystąpieniu takiej sytuacji?](#jak-wysłać-powiadomienie-o-wystąpieniu-takiej-sytuacji)
    - [Jak to naprawić?](#jak-to-naprawić)
  - [Grupa osób jako sensor obecności](#grupa-osób-jako-sensor-obecności)
  - [Włączenie dzienników Versatile Thermostat](#włączenie-dzienników-versatile-thermostat)
    - [Użyj log-collector (zalecana metoda)](#użyj-log-collector-zalecana-metoda)
    - [Włącz dzienniki w Home Assistant (stara metoda)](#włącz-dzienniki-w-home-assistant-stara-metoda)
  - [_VTherm_ nie śledzi zmian wartości zadanych wprowadzanych bezpośrednio na urządzeniu bazowym (`termostat na klimacie`)](#vtherm-nie-śledzi-zmian-wartości-zadanych-wprowadzanych-bezpośrednio-na-urządzeniu-bazowym-termostat-na-klimacie)
  - [_VTherm_ automatycznie przełącza się na tryb `Chłodzenie` lub `Grzanie`](#vtherm-automatycznie-przełącza-się-na-tryb-chłodzenie-lub-grzanie)
  - [Detekcja otwarcia okien nie zapobiega zmianom presetów](#detekcja-otwarcia-okien-nie-zapobiega-zmianom-presetów)
    - [Przykład pozornej niespójności](#przykład-pozornej-niespójności)


## System Heatzy

System Heatzy jest już natywnie wspierany przez integrację _VTherm_. Zobacz: [Szybki start](quick-start.md#heatzy-or-ecosy-or-similar-climate-entity).

Ta konfiguracja jest przechowywana wyłącznie w celach informacyjnych.

Użycie Heatzy lub Nodon jest możliwe pod warunkiem użycia wirtualnego przełącznika z tym modelem:

```yaml
- platform: template
  switches:
    chauffage_sdb:
      unique_id: chauffage_sdb
      friendly_name: Grzejnik w łazience
      value_template: "{{ is_state_attr('climate.lazienka', 'preset_mode', 'comfort') }}"
      icon_template: >-
        {% if is_state_attr('climate.lazienka', 'preset_mode', 'comfort') %}
          mdi:radiator
        {% elif is_state_attr('climate.lazienka', 'preset_mode', 'away') %}
          mdi:snowflake
        {% else %}
          mdi:radiator-disabled
        {% endif %}
      turn_on:
        service: climate.set_preset_mode
        entity_id: climate.lazienka
        data:
          preset_mode: "comfort"
      turn_off:
        service: climate.set_preset_mode
        entity_id: climate.lazienka
        data:
          preset_mode: "eco"
```


## Grzejnik z przewodem sterującym (Nodon SIN-4-FP-21)

System Nodon jest już natywnie wspierany przez integrację _VTherm_. Zobacz: [Szybki start](quick-start.md#heatzy-or-ecosy-or-similar-climate-entity).

Ta konfiguracja jest przechowywana wyłącznie w celach informacyjnych.

Podobnie jak w przypadku opisanego powyżej systemu Heatzy, można użyć wirtualnego przełącznika, który zmieni ustawienia grzejnika na podstawie stanu załączenia/wyłączenia termostatu _VTherm_.

Przykład:

```yaml
- platform: template
  switches:
    chauffage_chb_parents:
      unique_id: chauffage_chb_parents
      friendly_name: Ogrzewanie w sypialni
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

Jeszcze jeden, bardziej złożony przykład znajdziesz [tutaj](https://github.com/jmcollin78/versatile_thermostat/discussions/431#discussioncomment-11393065).

## System Netatmo

System oparty na termostatach TRV Netatmo nie współpracuje dobrze z _VTherm_. Dyskusję na temat konkretnego działania systemów Netatmo (w języku francuskim) można znaleźć [tutaj](https://forum.hacf.fr/t/vannes-netatmo-et-vtherm/56063).

Niektórym użytkownikom udało się jednak pomyślnie zintegrować _VTherm_ z **Netatmo** poprzez wprowadzenie wirtualnego przełącznika między _VTherm_ a jednostką `climate` Netatmo.


## Kocioł główny nie działa

Jeśli kocioł główny nie uruchamia się, mimo że _VTherm_ żąda ogrzewania, sprawdź trzy poniższe punkty:
1. Funkcja kotła głównego jest włączona w konfiguracji centralnej (zaznaczono « Dodaj kocioł główny »).
2. W konfiguracji głównej każdego _VTherm_, który ma sterować kotłem, zaznaczono opcję « Wyzwalacz głównego bojlera ».
3. Na koniec sprawdź, czy wśród encji konfiguracji centralnej próg aktywacji na podstawie liczby urządzeń (`number.boiler_activation_threshold`) lub mocy (`number.boiler_power_activation_threshold`) ma odpowiednią wartość większą od zera. Liczone są tylko urządzenia należące do _VThermów_ oznaczonych jako wyzwalacze kotła głównego. Kocioł zostaje aktywowany, gdy tylko zostanie przekroczony jeden z progów o wartości większej od zera. Zobacz [sterowanie kotłem głównym](feature-central-boiler.md) i [atrybuty podstawowe](base-attributes.md).

## Gdy grzeje tylko pierwszy grzejnik

W ``termostacie na przełączniku``, jeśli wiele grzejników jest skonfigurowanych dla tego samego termostatu _VTherm_, ogrzewanie będzie uruchamiane sekwencyjnie, aby maksymalnie wygładzić szczyty zużycia mocy grzewczej.
Jest to całkowicie normalne i celowe. Opis znajduje się tutaj: [dla termostatu typu ```termostat na przełączniku```](over-switch.md#over_switch-type-thermostat)

## Procent VTherm i stopień otwarcia zaworu różnią się

W przypadku VTherm typu `over_climate` z bezpośrednim sterowaniem zaworem atrybut `valve_open_percent` oznacza surową wartość żądaną obliczoną przez _VTherm_. Stopień otwarcia wysyłany do zaworu może być inny: ustawienia zaworu (`opening_threshold`, `max_closing_degree`, `minimum_opening_degrees` i `max_opening_degrees`) przekształcają tę wartość zgodnie z wybraną kalibracją.

Istnieje również zależność między progiem regulacji a progiem otwarcia: `regulation_threshold` jest używany jako minimalny próg otwarcia, jeśli jest wyższy od skonfigurowanego `opening_threshold`. Dlatego nawet przy domyślnych wartościach pozostałych ustawień zaworu (0–100) niezerowy próg regulacji może zmienić wartość żądaną. Na przykład przy progu 5% żądanie VTherm wynoszące 12% może skutkować wysłaniem do zaworu stopnia otwarcia 7%. Przy wartości 0% obie wartości są zgodne w tej konfiguracji.

Ta różnica jest oczekiwana i sama w sobie nie oznacza, że zawór jest zablokowany lub źle skalibrowany. Przed uruchomieniem alarmu opartego wyłącznie na porównaniu tych dwóch wartości sprawdź skonfigurowane progi i limity. Ustawienie `regulation_threshold` na 0 może przy neutralnych pozostałych ustawieniach przywrócić zgodność, ale ogranicza filtrowanie niewielkich zmian i może zwiększyć liczbę wysyłanych poleceń. Szczegóły ustawień opisano w sekcji [samoregulacja z bezpośrednim sterowaniem zaworem](self-regulation.md#samoregulacja-z-bezpośrednim-sterowaniem-zaworem).

## Grzejnik grzeje nawet po przekroczeniu zadanej temperatury lub nie grzeje, gdy temperatura w pomieszczeniu jest znacznie niższa od zadanej.

### `Termostat na przełączniku` lub `termostat na zaworze`
W przypadku `termostatu na przełączniku` lub `termostatu na zaworze`, ten problem wskazuje po prostu, że parametry algorytmu TPI nie są poprawnie skonfigurowane. Zobacz: [Algorytm TPI](algorithms.md#the-tpi-algorithm) i popraw ustwienia.

### `Termostat na klimacie`
W przypadku `termostatu na klimacie`, regulacja jest realizowana bezpośrednio przez urządzenie `climate`, a _VTherm_ tylko przesyła do niego ustawienia. Jeśli więc grzejnik grzeje, mimo że temperatura żądana została przekroczona, prawdopodobnie jego wewnętrzny pomiar temperatury jest błędny. Często zdarza się tak w przypadku termostatów i klimatyzatorów rewersyjnych z wewnętrznym czujnikiem temperatury, umieszczonym zbyt blisko elementu grzejnego (przez co zimą jest zbyt zimno).

Przykłady dyskusji na te tematy: [#348](https://github.com/jmcollin78/versatile_thermostat/issues/348), [#316](https://github.com/jmcollin78/versatile_thermostat/issues/316), [#312](https://github.com/jmcollin78/versatile_thermostat/discussions/312), [#278](https://github.com/jmcollin78/versatile_thermostat/discussions/278)

Aby rozwiązać ten problem, _VTherm_ został wyposażony w funkcję samoregulacji, która pozwala mu dostosowywać wartość żądaną wysyłaną do urządzenia bazowego, aż do jej osiągnięcia. Funkcja ta kompensuje odchylenie wewnętrznych czujników temperatury. Jeśli odchylenie jest znaczne, regulacja również powinna być znacząca. Informacje na temat konfiguracji samoregulacji można znaleźć [tutaj](self-regulation.md).

## Dostosowanie parametrów detekcji otwarcia okna w trybie automatycznym

Jeśli nie możesz skonfigurować funkcji automatycznej detekcji otwarcia okna (patrz: [auto](feature-window.md#auto-mode)), możesz spróbować zmodyfikować parametry algorytmu wygładzania temperatury.
W rzeczywistości automatyczna detekcja otwarcia okna opiera się na obliczaniu nachylenia krzywej temperatury. Aby uniknąć artefaktów spowodowanych przez niedokładny czujnik temperatury, nachylenie to jest obliczane za pomocą temperatury wygładzonej algorytmem o nazwie Średnia Zmienna Wykładnicza (EMA).
Algorytm ten ma 3 parametry:
1. `lifecycle_sec`: czas trwania w sekundach uwzględniany przy wygładzaniu. Im wyższy, tym bardziej płynna będzie temperatura, ale wzrośnie również opóźnienie detekcji.
2. `max_alpha`: jeśli dwa odczyty temperatury są oddalone od siebie w czasie, drugi będzie miał znacznie większą wagę. Ten parametr ogranicza wagę odczytu, który następuje znacznie później, niż poprzedni. Wartość ta musi mieścić się w przedziale od 0 do 1. Im niższa, tym mniej odległe odczyty są brane pod uwagę. Wartość domyślna to 0,5, co oznacza, że ​​nowy odczyt temperatury nigdy nie będzie ważył więcej, niż połowę wartości EMA.
3. `precision`: liczba cyfr po przecinku uwzględniana przy obliczaniu EMA.

Aby zmienić te parametry, należy zmodyfikować plik `configuration.yaml` i dodać następującą sekcję (poniższe wartości są wartościami domyślnymi):

```yaml
versatile_thermostat:
  short_ema_params:
    max_alpha: 0.5
    halflife_sec: 300
    precision: 2
```

Te parametry są wrażliwe i dość trudne do regulacji. Używaj ich tylko wtedy, gdy wiesz, co robisz i jeśli odczyty temperatury nie zostały już wcześniej wygładzone w inny sposób.

## Dlaczego _VTherm_ przechodzi w tryb *bezpieczny*?

Tryb *bezpieczny* jest dostępny tylko dla typów _VTherm_ `termostat na przełączniku` oraz `termostat na zaworze`. Występuje, gdy jeden z dwóch termometrów (mierzący temperaturę w pomieszczeniu lub temperaturę zewnętrzną) nie wysłał wartości przez ponad `safety_delay_min` minut, a grzejnik grzał co najmniej przez `safety_min_on_percent`. Zobacz: [tryb *bezpieczny*](feature-advanced.md#safety-mode).

Ponieważ algorytm opiera się na pomiarach temperatury, jeśli nie są one już odbierane przez _VTherm_, istnieje ryzyko przegrzania lub nawet **pożaru**. Aby temu zapobiec, po wykryciu powyższych warunków, ogrzewanie jest ograniczone do parametru `safety_default_on_percent`. Wartość ta powinna być zatem rozsądnie niska (10% to całkiem dobra wartość). Pomaga to uniknąć ryzyka pożaru, jednocześnie zapobiegając całkowitemu wyłączeniu grzejnika (ryzyku zamarzania).

Wszystkie te parametry mozna ustawić w ostatnim oknie konfiguracji 'Ustawienia zaawansowane'.

### Jak wykryć tryb *bezpieczny*?
Pierwszym objawem jest nietypowo niska temperatura oraz krótki i stały czas nagrzewania w każdym cyklu.
Oto przykład:

![image](images/security-mode-symptome1.png)

Jeśli masz zainstalowaną kartę [Versatile Thermostat UI Card](https://github.com/jmcollin78/versatile-thermostat-ui-card), termostat _VTherm_ będzie wyglądał następująco:

![image](images/security-mode-symptome2.png)

Można również sprawdzić atrybuty termostatu _VTherm_ pod kątem dat ostatnio otrzymanych wartości. **Atrybuty są dostępne w 'Narzędzia deweloperskie -> Stany'**.

Przykład:

```yaml
safety_state: true
last_temperature_datetime: "2023-12-06T18:43:28.346010+01:00"
last_ext_temperature_datetime: "2023-12-06T13:04:35.164367+01:00"
last_update_datetime: "2023-12-06T18:43:28.351103+01:00"
...
safety_delay_min: 60
```

Widać z tego, że:
1. Termostat jest rzeczywiście w trybie *bezpiecznym* (`safety_state: true`),
2. Aktualny czas to: *06/12/2023 godz. 18:43:28* (`last_update_datetime: "2023-12-06T18:43:28.351103+01:00"`),
3. Czas ostatniego odczytu temperatury w pomieszczeniu to: *06/12/2023 godz. 18:43:28* (`last_temperature_datetime: "2023-12-06T18:43:28.346010+01:00"`), więc jest aktualny,
4. Czas ostatniego odczytu temperatury zewnętrznej to: *06/12/2023 godz. 13:04:35* (`last_ext_temperature_datetime: "2023-12-06T13:04:35.164367+01:00"`). Temperatura zewnętrzna została odczytana ponad 5 godzin później, niż temperatura w pomieszczeniu, co spowodowało załączenie trybu *bezpiecznego*, ponieważ próg załączenia tego trybu został ustawiony na 60 minut (`safety_delay_min: 60`).

### Jak wysłać powiadomienie o wystąpieniu takiej sytuacji?
VTherm wysyła zdarzenie natychmiast po jego wystąpieniu oraz ponownie po zakończeniu alertu bezpieczeństwa. Można rejestrować te zdarzenia w automatyzacji i wysyłać powiadomienia, załączać światło, uruchamiać syrenę itp. Decyzja należy do Ciebie.

Informacje na temat obsługi zdarzeń generowanych przez VTherm można znaleźć w sekcji [Zdarzenia](reference.md#events).

### Jak to naprawić?
Zależy to od przyczyny problemu:
1. Jeśli czujnik jest uszkodzony, należy go naprawić (wymienić baterie, zmienić jego położenie, sprawdzić integrację pogodową, która podaje temperaturę zewnętrzną itp.),
2. Jeśli parametr `safety_delay_min` jest zbyt mały, może generować wiele fałszywych alertów. Prawidłowa wartość to około 60 minut, szczególnie w przypadku czujników temperatury zasilanych bateryjnie. Sprawdź: [ustawienia](tuning-examples.md#battery-powered-temperature-sensor),
3. Niektóre czujniki temperatury nie wysyłają pomiarów, jeśli temperatura się nie zmieniła. Jeśli więc temperatura pozostaje bardzo stabilna przez długi czas, może uruchomić się tryb *bezpieczny*. Nie stanowi to dużego problemu, ponieważ zostanie on wyłączony, gdy _VTherm_ otrzyma nową temperaturę. W niektórych termometrach (np. TuYA lub Zigbee) można wymusić maksymalne opóźnienie między dwoma pomiarami. Maksymalne opóźnienie powinno być ustawione na wartość niższą, niż `safety_delay_min`.
4. Gdy tylko temperatura zostanie ponownie odczytana, tryb *bezpieczny* wyłączy się, a poprzednie wartości zadane, temperatura docelowa i tryb zostaną przywrócone.
5. Jeśli zewnętrzny czujnik temperatury jest uszkodzony, można wyłączyć wyzwalanie trybu *bezpiecznego*, ponieważ ma to minimalny wpływ na wyniki. Aby to zrobić, zajrzyj [tutaj](feature-advanced.md#safety-mode).
6. Niektóre urządzenia Zigbee mają atrybut `last_seen` ("ostatnio widziany”). Często są one ukryte i wymagają aktywacji, aby można było z nich korzystać. Po aktywacji można skonfigurować ten atrybut na głównym ekranie konfiguracji _*VTherm*_ (patrz: główny ekran konfiguracji).


## Grupa osób jako sensor obecności

_VTherm_ może bezpośrednio agregować kilka pojedynczych encji `person`, więc do połączenia statusów domowników nie jest potrzebny dodatkowy czujnik szablonowy. Encji Home Assistant z domen `group` i `zone` nie można wybrać bezpośrednio na liście. Stan zbiorczy, taki jak `zone.home`, można udostępnić jako szablonowy czujnik binarny lub wpisać kompletny warunek w `presence_template`; zobacz [konfigurację obecności](feature-presence.md). Jeśli skonfigurowano listę i szablon, są łączone operatorem OR. Wynik szablonu `false` potwierdza nieobecność; jeśli niedostępna zależność ma pozostać niepewna, jawnie zwróć `unknown`.

Plik `template.yaml`:

```yaml
- binary_sensor:
    - name: Obecność w domu
      unique_id: maison_occupee
      state: "{{ states('zone.home') | int(0) > 0 }}"
      device_class: occupancy
```

Tutaj `zone.home` udostępnia liczbę osób w strefie domowej, a czujnik template zgłasza `on`, gdy w domu jest co najmniej jedna osoba. To wyrażenie traktuje nieznany stan strefy jako zero; użyj szablonu, który jawnie zwraca `unknown`, jeśli taki stan nie ma potwierdzać nieobecności. Aby ręcznie lub automatycznie wymusić obecność, wybierz encję `input_boolean` bezpośrednio w konfiguracji obecności zamiast dodawać ją do szablonu.

Plik `configuration.yaml`:

```yaml
...
template: !include templates.yaml
...
```

## Włączenie dzienników Versatile Thermostat

### Użyj log-collector (zalecana metoda)

Aby zbierać i analizować dzienniki Versatile Thermostat, **zdecydowanie zaleca się korzystanie ze zintegrowanej funkcji pobierania dzienników** (log-collector). Ta metoda:
- ✅ Zbiera dzienniki **niezależnie od poziomu skonfigurowanego w Home Assistant**
- ✅ Nie wpływa na wydajność Home Assistant
- ✅ Umożliwia filtrowanie według okresu, termostatu i poziomu ważności
- ✅ Zapewnia łatwo analizowalny plik do pobrania

Zapoznaj się z pełną dokumentacją: [Pobieranie starszych dzienników - Diagnostyka i rozwiązywanie problemów](feature-logs-collector.md)

### Włącz dzienniki w Home Assistant (stara metoda)

Jeśli potrzebujesz bardziej zaawansowanego trybu debugowania, możesz włączyć dzienniki na poziomie Home Assistant, edytując plik `logger.yaml`:

```yaml
logger:
  default: warning
  logs:
    custom_components.versatile_thermostat: debug
```

Musisz przeładować konfigurację YAML (Developer Tools / YAML / All Configuration) lub uruchomić ponownie Home Assistant, aby ta zmiana weszła w życie.

⚠️ **Ostrzeżenie**: W trybie debugowania Versatile Thermostat jest bardzo szczegółowy i może spowalniać Home Assistant lub przepełnić dysk twardy. To podejście jest zalecane tylko dla zaawansowanego debugowania przez krótki czas. **W każdym normalnym przypadku wolisz log-collector.**

## _VTherm_ nie śledzi zmian wartości zadanych wprowadzanych bezpośrednio na urządzeniu bazowym (`termostat na klimacie`)

To zachowanie nie jest częścią rdzenia _VTherm_. Zapewnia je wtyczka [`vtherm_follow_device_changes`](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_follow_device_changes), która przenosi na termostat zmiany wartości zadanej wprowadzone na urządzeniu bazowym.

## _VTherm_ automatycznie przełącza się na tryb `Chłodzenie` lub `Grzanie`

Niektóre odwracalne pompy ciepła posiadają tryby, które pozwalają pompie ciepła samodzielnie decydować, czy ma grzać, czy chłodzić. Tryby te są oznaczone jako `Auto` lub `Grzanie-chłodzenie`, w zależności od marki urządzenia. Tych dwóch trybów nie należy używać z _VTherm_, ponieważ algorytmy _VTherm_ wymagają dokładnej wiedzy o tym, czy system pracuje w trybie grzania, czy chłodzenia, czego te tryby niestety nie zapewniają.

Należy używać wyłącznie następujących trybów: `Grzanie` [`Heat`], `Chłodzenie` [`Cool`], `Wył.` [`Off`] lub opcjonalnie `Wentylator` [`Fan`] (chociaż `Wentylator` [`Fan`] nie ma praktycznego zastosowania w _VTherm_).

## Detekcja otwarcia okien nie zapobiega zmianom presetów

Rzeczywiście, gdy okno jest otwarte, zmiany presetów są uwzględniane i jest to oczekiwane zachowanie.
Jeśli tryb działania jest ustawiony na _Wyłącz_ lub _Tylko wentylator_, zmiana ustawień wstępnych i regulacja temperatury docelowej są aplikowane natychmiast. Ponieważ urządzenie jest wyłączone lub pracuje tylko w trybie wentylatora, nie ma ryzyka przegrzania. Po przełączeniu urządzenia w tryb ogrzewania lub chłodzenia, presety zostaną zaaplikowane zgodnie z ich ustawieniem.

Jeśli tryb działania jest ustawiony na _Ochrona przed zamarzaniem_ lub _Eko_, ustawiana jest temperatura wstępna, **ale sama wartość presetu temperatury wstępnej pozostaje niezmieniona**. Pozwala to na zmianę presetu, gdy okno jest otwarte, bez zmiany samej temperatury zadanej, która pozostaje taka sama, jak ustawiono w trybie normalnej pracy.

### Przykład pozornej niespójności
Oto przykład pozornej niespójności stanu wywołany presetem:
1. **Stan początkowy**: Okno zamknięte, tryb działania ustawiony na _Ochrona przed zamarzaniem_, tryb Komfort i temperatura zadana 19°C.
2. **Okno otwiera się, a system czeka**: Preset pozostaje w trybie _Komfort_, **ale temperatura zadana zmienia się na 10°C** (ochrona przed zamarzaniem). Ten stan może wydawać się niespójny, ponieważ wyświetlany preset nie odpowiada zastosowanej temperaturze zadanej.
3. **Zmiana presetu na `Boost`** (przez użytkownika lub harmonogram): preset przełącza się na `Boost`, ale temperatura zadana pozostaje na poziomie 10°C (ochrona przed zamarzaniem). Ten stan również może wydawać się niespójny.
4. **Okno zamyka się**: Preset pozostaje w trybie `Boost`, a temperatura zadana zmienia się na 21°C (`Boost`). Niespójność znika, a zmiana presetu użytkownika zostaje poprawnie zaaplikowana.
