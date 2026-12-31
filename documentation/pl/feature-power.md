# Zarządzanie energią i redukcja obciążenia

- [Zarządzanie energią i redukcja obciążenia](#power-management---load-shedding)
    - [Tryb uśpienia i migracja automatyzacji](#tryb-uśpienia-i-migracja-automatyzacji)
    - [Przykład użycia:](#example-use-case)
  - [Konfiguracja zarządzania energią](#configuring-power-management)

Funkcja ta pozwala regulować zużycie energii elektrycznej przez grzejniki. Znana jako `redukcja obciążenia`, umożliwia ograniczenie poboru energii przez urządzenia grzewcze w przypadku wykrycia warunków nadmiernego zużycia. Wymagany jest **sensor całkowitego chwilowego zużycia energii** w całym domu oraz **sensor maksymalnej dopuszczalnej mocy**.

Zachowanie tej funkcji jest następujące:
1. Gdy odczytany zostanie nowy pomiar zużycia energii w domu lub sensor maksymalnej dopuszczalnej mocy,
2. Jeśli maksymalna moc zostanie przekroczona, centralne sterowanie ograniczy obciążenie wszystkich aktywnych urządzeń, zaczynając od tych najbliższych wartości zadanej. Proces trwa, dopóki wystarczająca liczba termostatów nie zostanie odłączona.
3. Jeśli dostępna jest rezerwa mocy, a część termostatów została odłączona, centralne sterowanie ponownie włączy tyle urządzeń, ile to możliwe, zaczynając od tych najbardziej oddalonych od wartości zadanej (w momencie ich odłączenia).
4. Gdy termostat się uruchamia, wykonywana jest kontrola, czy zadeklarowana moc jest dostępna. Jeśli nie, termostat zostaje przełączony w tryb ograniczenia (`shed mode`).

**Ostrzeżenie:** To nie jest **funkcja bezpieczeństwa**, lecz mechanizm optymalizacji zużycia energii kosztem pewnego pogorszenia ogrzewania. Nadmierne zużycie energii nadal jest możliwe, w zależności od częstotliwości aktualizacji czujnika zużycia oraz rzeczywistej mocy pobieranej przez urządzenia. Zawsze należy zachować margines bezpieczeństwa.

W termostacie _VTherm_ typu `over_switch` sterującym wieloma grzejnikami każdy przekaźnik jest oceniany osobno. Przekaźnik, którego stan w Home Assistant wskazuje już grzanie, nie dodaje krańcowej mocy rozruchowej. Pomiar może być opóźniony: jeśli pobór mocy tego grzejnika nie jest jeszcze w nim uwzględniony, skonfigurowany próg może zostać tymczasowo przekroczony. Ta funkcja programowa nie zastępuje zabezpieczenia elektrycznego i nie chroni wyłącznika nadprądowego.

## Tryb uśpienia i migracja automatyzacji

Termostat VTherm bezpośrednio sterujący zaworem (`over_valve` lub `over_climate` z bezpośrednią regulacją zaworu) nie jest odłączany w ramach redukcji obciążenia w trybie uśpienia i nie zwiększa szacowanego zysku z redukcji, nawet jeśli Home Assistant zgłasza otwarty zawór. Taki odczyt opisuje obserwowaną aktywność; nie potwierdza fizycznego położenia zaworu ani przepływu ciepła.

`device_actives` i `is_device_active` opisują obserwowaną aktywność. Jeśli automatyzacja używa ich jako wskaźnika zapotrzebowania na centralny kocioł, zamiast nich użyj `devices_calling_for_boiler` lub `is_calling_for_boiler`. Migracja zapisanej konfiguracji nie jest wymagana, ale zaktualizuj automatyzacje i pulpity, które opierały się na dotychczasowym powiązaniu obserwowanej aktywności z zapotrzebowaniem na kocioł.

### Przykład użycia:
1. Masz licznik energii elektrycznej ograniczony do 11 kW,
2. Okazjonalnie ładujesz pojazd elektryczny z mocą 5 kW,
3. Pozostaje 6 kW na wszystko inne, w tym ogrzewanie,
4. Masz 1 kW innych aktywnych urządzeń,
5. Deklarujesz sensor (`input_number`) dla maksymalnej dopuszczalnej mocy ustawionej na 9 kW (= 11 kW – zarezerwowana moc dla innych urządzeń – margines bezpieczeństwa).

   Zachowanie systemu

> 1. Jeśli pojazd jest ładowany, całkowite zużycie energii wynosi 6 kW (5 + 1), a termostat włączy się tylko wtedy, gdy jego zadeklarowana moc wynosi maksymalnie 3 kW (9 – 6).
> 2. Jeśli pojazd jest ładowany i dodatkowo działa inny termostat o mocy 2 kW, całkowite zużycie wynosi 8 kW (5 + 1 + 2), a kolejny termostat włączy się tylko wtedy, gdy jego zadeklarowana moc wynosi maksymalnie 1 kW (9 – 8). W przeciwnym razie pominie swoją kolej (cykl).
> 3. Jeśli pojazd nie jest ładowany, całkowite zużycie wynosi 1 kW, a termostat włączy się tylko wtedy, gdy jego zadeklarowana moc wynosi maksymalnie 8 kW (9 – 1).

## Konfiguracja zarządzania energią

Jeśli w konfiguracji centralnej wybrałeś funkcję `Zarządzania energią`, skonfiguruj ją następująco:

![image](images/config-power.png)

Wymagane elementy konfiguracji:
1. **Identyfikator encji** sensora całkowitego chwilowego zużycia energii,
2. **Identyfikator encji** sensora maksymalnej dopuszczalnej mocy,
3. **Temperatura**, która ma być zastosowana, jeśli aktywowana zostanie redukcja obciążenia.

Jednostki mocy można konfigurować niezależnie. Dla mocy urządzenia każdego VTherm wybierz W lub kW. W konfiguracji centralnej wybierz W, kW lub Automatycznie; tryb Automatycznie używa jednostki zadeklarowanej przez każdy czujnik centralny. Wartości są wewnętrznie normalizowane do W, dlatego można bezpiecznie łączyć W i kW.
Posiadanie **sensora maksymalnej dopuszczalnej mocy** pozwala na dynamiczną modyfikację wartości maksymalnej mocy przy użyciu harmonogramu lub automatyzacji.

Ze względu na scentralizowaną redukcję obciążenia nie jest możliwe nadpisanie wartości senssorów zużycia i maksymalnego zużycia na poszczególnych termostatatch. Konfiguracja musi być wykonana w ustawieniach głównych (patrz: [Konfiguracja Centralna](./creation.md#centralized-configuration)).


> ![Tip](images/tips.png) _*Wskazówki*_
>
> 1. Podczas redukcji obciążenia w grzejniku wybierany jest preset o nazwie `moc`. Jest to ukryty preset, którego nie można wybrać ręcznie.
> 2. Zawsze zachowuj margines bezpieczeństwa, ponieważ maksymalna moc może być chwilowo przekroczona w oczekiwaniu na kolejne obliczenie cyklu lub przez niekontrolowane urządzenia.
> 3. Jeśli nie chcesz korzystać z tej funkcji, odznacz ją w menu 'Funkcje'.
> 4. Jeśli pojedynczy termostat steruje wieloma urządzeniami, zadeklarowane zużycie energii grzewczej powinno odpowiadać całkowitej mocy wszystkich urządzeń.
> 5. Jeśli korzystasz z karty interfejsu _Versatile Thermostat UI Card_ (patrz: [tutaj](additions.md#better-with-the-versatile-thermostat-ui-card)), redukcja obciążenia jest reprezentowana jako: ![load shedding](images/power-exceeded-icon.png).
> 6. Może wystąpić opóźnienie do 20 sekund pomiędzy otrzymaniem nowej wartości z czujnika zużycia energii a uruchomieniem redukcji obciążenia dla termostatu. Opóźnienie to zapobiega przeciążeniu Home Assistanta, jeśli aktualizacje zużycia są bardzo częste.
