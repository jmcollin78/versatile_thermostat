[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)
[![hacs][hacs_badge]][hacs]
[![BuyMeCoffee][buymecoffeebadge]][buymecoffee]

# VTherm
### (dawniej: _*Versatile Thermostat*_)

Ten plik README dostępny jest
w językach : [Angielski](README.md) | [Francuski](README-fr.md) | [Niemiecki](README-de.md) | [Czeski](README-cs.md) | [Polski](README-pl.md)
<div><br></div>
<p align="center">
<img src="https://github.com/jmcollin78/versatile_thermostat/blob/main/images/icon.png" />
</p>

> ![Tip](images/tips.png) **VTherm** to wysoce konfigurowalny wirtualny termostat, który przekształca każde urządzenie grzewcze (grzejniki, klimatyzatory, pompy ciepła itp.) w inteligentny i adaptacyjny system. Umożliwia on konsolidację i centralne kontrolowanie wielu różnych systemów grzewczych, jednocześnie automatycznie optymalizując zużycie energii. Dzięki zaawansowanym algorytmom (TPI, auto-TPI) i możliwościach uczenia się, termostat dostosowuje się do Twojego domu 🏠 i Twoich zwyczajów, zapewniając optymalny komfort i znaczne zmniejszenie rachunków za ogrzewanie 💰.
> Integracja termostatyczna ma na celu znaczne uproszczenie automatyzacji zarządzania ogrzewaniem. Ponieważ wszystkie typowe zdarzenia związane z ogrzewaniem (obecność w domu, wykrycie aktywności w pomieszczeniu, otwarte okno, wyłączenie zasilania, itp.) są natywnie zarządzane przez termostat, nie musisz zajmować się skomplikowanymi skryptami i automatyzacjami, aby zarządzać termostatami. 😉

Ten niestandardowy komponent Home Assistanta jest ulepszoną i napisaną całkowicie od nowa wersją komponentu „Awesome Thermostat” (patrz: [Github](https://github.com/dadge/awesome_thermostat)) z dodatkowymi funkcjami.

# Dokumentacja
Cała dokumentacja jest dostępna na [Versatile Thermostat Web site](https://www.versatile-thermostat.org/).

# Asystent VTherm

[VTherm Assistant](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_assistant) pomaga diagnozować i wyjaśniać sytuacje oraz przeszukiwać dokumentację.

# Zrzuty ekranu
Karta integracji VTherm UI (dostępna na [Github](https://github.com/jmcollin78/versatile-thermostat-ui-card)) :

![Card1](https://github.com/jmcollin78/versatile-thermostat-ui-card/raw/master/assets/1.png) ![Card2](https://github.com/jmcollin78/versatile-thermostat-ui-card/raw/master/assets/7.png)

# Co nowego?
![New](images/new-icon.png)

## Wydanie 12.0

- **Śledzenie urządzenia bazowego opuszcza rdzeń**: przełącznik `Follow underlying temp change` termostatów `over_climate` oraz sterowana przez niego logika śledzenia są usuwane. Funkcję zapewnia wtyczka [vtherm_follow_device_changes](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_follow_device_changes). Dodaje przełącznik do każdego termostatu `over_climate`, który ma własne ustawienia wtyczki lub korzysta z jej ustawień globalnych. Ustawienia globalne określają wartości domyślne i nie mają wspólnego przełącznika.
- **Istniejące automatyzacje działają dalej**: wtyczka przejmuje identyfikator encji przełącznika publikowanego wcześniej przez rdzeń, więc automatyzacje i skrypty, które go używają, nie wymagają zmian.

## Wydanie 11.0

- **Auto TPI napisane od nowa** (zobacz [Auto TPI](documentation/pl/feature-autotpi.md)):
  - Kint jest uczony na oknach wzrostu temperatury dobranych do szybkości wzrostu, w kierunku szybkości docelowej wyznaczonej przez **czas nagrzewania** grzejnika. Zaszumione czujniki lub krok 0,1 °C nie ściągają już Kint w dół.
  - Kext jest uczony po ustabilizowaniu pomieszczenia blisko wartości zadanej, jako średnia ważona. Ciągły Kext zachowuje stałe wygładzanie i jest od razu używany przez regulację.
  - Konfiguracja zachowuje tylko czas nagrzewania i ciągły Kext. Moc grzewcza, bootstrap, typ uczenia, parametry zaawansowane, agresywność i czas chłodzenia są usuwane.
  - Wcześniej nauczone współczynniki mogą być błędne: naprawa proponuje uruchomienie nowej sesji uczenia. Akcja `auto_tpi_calibrate_capacity` jest usuwana.
- **Progi TPI**: górny i dolny próg działają jako histereza wyłącznie na temperaturę i nie zależą już od nachylenia temperatury.
- **Funkcje zastąpione wtyczkami**: cztery funkcje rdzenia są zastąpione wtyczkami. Formularze konfiguracji informują o tym i odsyłają do katalogu wtyczek; istniejąca konfiguracja działa dalej:
  - automatyczne włączanie/wyłączanie, przez [vtherm_auto_start_stop](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_auto_start_stop),
  - wykrywanie anomalii ogrzewania, przez [vtherm_heating_failure_detection](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection),
  - auto-fan, przez [vtherm_auto_fan_extended](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_auto_fan_extended),
  - śledzenie zmian temperatury urządzenia podrzędnego (`Follow underlying temp change`), przez [vtherm_follow_device_changes](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_follow_device_changes).
- **Usunięcie zastąpionych funkcji na początku 2027 roku**: te funkcje rdzenia znikną na początku 2027 roku. Ważne jest, aby się na to przygotować i przejść na wtyczki już teraz.
- **Nadchodzi VTherm Dashboard**: [VTherm Dashboard](https://www.versatile-thermostat.org/en/plugins/#bontiv/vtherm_dashboard) dodaje do menu bocznego Home Assistant stronę Versatile Thermostat. Łączy przegląd całego domu, szczegółowy widok każdego termostatu i **całą ich konfigurację w jednym miejscu**, z podglądem efektu ustawień przed zapisaniem. Centralizuje także konfigurację wszystkich wtyczek ekosystemu. Jego celem jest stopniowe zastąpienie obecnego przebiegu konfiguracji (ConfigFlow).

## Wydanie 10.6

- **Rozszerzone narzędzia diagnostyczne LLM/MCP**: odczyty udostępniane asystentowi obejmują konfigurację centralną oraz dla każdego _VTherm_ jego grupy dziedziczenia; diagnostyka rozróżnia ustawienia centralne, wartości efektywne, tryb centralny i kocioł. Dodatkowe narzędzia obejmują diagnostykę termostatu oraz historię Recordera tylko do odczytu.

Historia wydań jest dostępna [tutaj](documentation/pl/releases.md)

## 🍻 Dziękuję za piwo! 🍻
[!["Buy Me A Coffee"](https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png)](https://www.buymeacoffee.com/jmcollin78)

Wielkie podziękowania dla wszystkich moich 'piwnych' sponsorów za ich donacje i wszelkie formy zachęty. To bardzo wiele dla mnie znaczy i motywuje do dalszej pracy! Jeśli integracja ta pozwala Ci oszczędzać pieniądze, w zamian za to możesz kupić mi piwo. Z pewnością będę umiał to docenić!

# Słownik

  `VTherm`: Versatile Thermostat, jako odnośnik do dokumentacji.

  `TRV`: Termostatyczny Zawór Grzejnikowy (_ang: Thermostatic Radiator Valve_) wyposażony w zawór. Zawór, otwierając się lub zamykając, umożliwia kontrolę przepływu ciepłej wody.

  `AC`: Klimatyzacja Powietrza. Urządzenie AC chłodzi lub grzeje. Oznaczenie temperatur: Tryb Eko jest cieplejszy niż Komfort, który z kolei jest cieplejszy niż tzw. Boost. Algorytmy integracji biorą to pod uwagę.

  `EMA`: Średnia Zmienna Wykładnicza. Służy do wygładzania pomiarów temperatury z czujnika. Reprezentuje zmienną średnią temperaturę w pomieszczeniu i służy do obliczania nachylenia krzywej temperatury, co byłoby zbyt niestabilne w przypadku danych surowych.

  `slope`: Nachylenie krzywej temperatury, mierzone w stopniach (°C lub °K)/h. Jest dodatnie, gdy temperatura rośnie, i ujemne, gdy spada. Nachylenie to oblicza się na podstawie `EMA`.

  `PAC`: Pompa ciepła

  `HA`: Home Assistant

  `underlying`: Urządzenie sterowane integracją `Versatile Thermostat`

# Dokumentacja

Dla wygody Użytkownika, a także w celu dostępu do pomocy kontekstowej podczas konfiguracji, dokumentacja podzielona jest na rozdziały i sekcje:
1. [Wprowadzenie](documentation/pl/presentation.md)
2. [Instalacja](documentation/pl/installation.md)
3. [Szybki start](documentation/pl/quick-start.md)
4. [Wybór typu termostatu](documentation/pl/creation.md)
5. [Atrybuty podstawowe](documentation/pl/base-attributes.md)
6. [Konfigurowanie `termostatu na przełączniku`](documentation/pl/over-switch.md)
7. [Konfigurowanie `termostatu na klimacie`](documentation/pl/over-climate.md)
8. [Konfigurowanie `termostatu na zaworze`](documentation/pl/over-valve.md)
9. [Ustawienia presetów](documentation/pl/feature-presets.md)
10. [Zarządzanie oknami](documentation/pl/feature-window.md)
11. [Zarządzanie obecnością](documentation/pl/feature-presence.md)
12. [Zarządzanie ruchem](documentation/pl/feature-motion.md)
13. [Zarządzanie mocą/zasilaniem](documentation/pl/feature-power.md)
14. [AutoSTART i autoSTOP](documentation/pl/feature-auto-start-stop.md)
15. [Scentralizowane zarządzanie wszystkimi termostatami _VTherm_](documentation/pl/feature-central-mode.md)
16. [Sterowanie kotłem centralnym](documentation/pl/feature-central-boiler.md)
17. [Zaawansowane ustawienia, tryb bezpieczny](documentation/pl/feature-advanced.md)
18. [Samoregulacja](documentation/pl/self-regulation.md)
19. [Uczenie Auto TPI](documentation/pl/feature-autotpi.md)
20. [Dokumentacja techniczna Auto TPI](documentation/pl/feature-autotpi-technical.md)
21. [Algorytmy](documentation/pl/algorithms.md)
22. [Funkcja blokady](documentation/pl/feature-lock.md)
23. [Synchronizacja temperatury](documentation/pl/feature-sync_device_temp.md)
24. [Preset czasowy](documentation/pl/feature-timed-preset.md)
25. [Dokumentacja referencyjna](documentation/pl/reference.md)
24. [Przykłady dostrajania układu](documentation/pl/tuning-examples.md)
25. [Usuwanie problemów](documentation/pl/troubleshooting.md)
26. [Informacje o wersjach](documentation/pl/releases.md)
27. [Wykrywanie awarii ogrzewania](documentation/pl/feature-heating-failure-detection.md)

---
# Kilka przykładów...

**Stabilizacja temperatury skonfigurowana dzięki ustawieniu presetu**:

![image](documentation/en/images/results-1.png)
<h1></h1>

**Cykle Zał/Wył obliczane przez integrację `Termostat na Klimacie`**:

![image](documentation/en/images/results-2.png)
<h1></h1>

**Regulacja `Termostatem na Przełączniku`**:

![image](documentation/en/images/results-4.png)
<h1></h1>

**Regulacja `Termostatem na Klimacie`**:

![image](documentation/en/images/results-over-climate-1.png)
<h1></h1>

**Regulacja `Termostatem na Klimacie` z bezpośrednim sterowaniem zaworu**:

![image](documentation/en/images/results-over-climate-2.png)
<h1></h1>


## Ciesz się i korzystaj!


## Wybrane komentarze do integracji `Versatile Thermostat`
|                                             |                                             |                                             |
| ------------------------------------------- | ------------------------------------------- | ------------------------------------------- |
| ![testimonial 1](images/testimonials-1.png) | ![testimonial 2](images/testimonials-2.png) | ![testimonial 3](images/testimonials-3.png) |
| ![testimonial 4](images/testimonials-4.png) | ![testimonial 5](images/testimonials-5.png) | ![testimonial 6](images/testimonials-6.png) |

# ⭐ Historia gwiazdek

[![Star History Chart](https://star-history.dera.page/svg?repos=jmcollin78/versatile_thermostat&type=Date)](https://star-history.dera.page/#jmcollin78/versatile_thermostat&Date)

## Współpraca mile widziana!

Chciałbyś wnieść swój wkład do projektu? Zapoznaj się z [zasadami współpracy](CONTRIBUTING-pl.md).



[versatile_thermostat]: https://github.com/jmcollin78/versatile_thermostat
[buymecoffee]: https://www.buymeacoffee.com/jmcollin78
[buymecoffeebadge]: https://img.shields.io/badge/Buy%20me%20a%20beer-%245-orange?style=for-the-badge&logo=buy-me-a-beer
[commits-shield]: https://img.shields.io/github/commit-activity/y/jmcollin78/versatile_thermostat.svg?style=for-the-badge
[commits]: https://github.com/jmcollin78/versatile_thermostat/commits/master
[hacs]: https://github.com/custom-components/hacs
[hacs_badge]: https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge
[forum-shield]: https://img.shields.io/badge/community-forum-brightgreen.svg?style=for-the-badge
[forum]: https://community.home-assistant.io/
[license-shield]: https://img.shields.io/github/license/jmcollin78/versatile_thermostat.svg?style=for-the-badge
[maintenance-shield]: https://img.shields.io/badge/maintainer-Joakim%20Sørensen%20%40ludeeus-blue.svg?style=for-the-badge
[releases-shield]: https://img.shields.io/github/release/jmcollin78/versatile_thermostat.svg?style=for-the-badge
[releases]: https://github.com/jmcollin78/versatile_thermostat/releases
