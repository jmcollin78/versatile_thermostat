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

## Wydanie 13.0.2

- **Naprawa pętli odciążania mocy i automatycznego włączania/wyłączania (`over_climate`)**: zapobiega przedwczesnemu anulowaniu odciążania mocy (`overpowering`) oraz reentrantnym pętlom poleceń przy współpracy z `vtherm_auto_start_stop`; odciążanie mocy kończy się tylko po powrocie dostępnej mocy lub zmianie żądanego trybu na `off`/`sleep`, automatyczne włączanie/wyłączanie jest wstrzymywane podczas odciążania, a wyłączone urządzenia podrzędne nie otrzymują poleceń `set_temperature`.
- **Usuwanie osieroconego przełącznika śledzenia temperatury urządzenia podrzędnego**: podczas inicjalizacji termostatu usuwane są przestarzałe wpisy rejestru przełącznika rdzenia `switch.<thermostat>_follow_underlying_temp_change`; przełączniki należące do wtyczki pozostają bez zmian.
- **Automatyczne włączanie/wyłączanie opuszcza rdzeń**: wbudowana funkcja jest usuwana — jej krok konfiguracji i pozycja w menu, jej algorytm oraz publikowany przez nią przełącznik włączenia i selektor trybu zatrzymania. Automatyczne włączanie/wyłączanie zapewnia wtyczka [vtherm_auto_start_stop](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_auto_start_stop), która staje się jedynym sposobem jej używania.
- **Automatyczny wentylator opuszcza rdzeń**: wbudowana funkcja automatycznego wentylatora, jej konfiguracja oraz akcja `versatile_thermostat.set_auto_fan_mode` są usuwane. Automatyczny wentylator zapewnia wtyczka [vtherm_auto_fan_extended](https://github.com/jmcollin78/vtherm_auto_fan_extended).
- **Wykrywanie awarii ogrzewania opuszcza rdzeń**: wbudowana funkcja, jej konfiguracja i czujnik są usuwane. Zapewnia je wtyczka [vtherm_heating_failure_detection](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection). Identyfikator encji dawnego czujnika, również z własną nazwą, może ulec zmianie.
- **Instalacja i konfiguracja wtyczek**: każdą wtyczkę instaluje się osobno, a następnie konfiguruje dla termostatów, które obejmuje.
- **Istniejące instalacje są migrowane**: istniejące instalacje automatycznego włączania/wyłączania są migrowane automatycznie: przestarzałe klucze konfiguracji są usuwane, a osierocone encje rdzenia są usuwane z rejestru encji, aby wtyczka odtworzyła swoje kontrolki pod tymi samymi identyfikatorami encji. Karty, automatyzacje i skrypty, które ich używają, nie wymagają zmian.
- **Migracja i utrata danych**: ustawienia automatycznego wentylatora i wykrywania awarii ogrzewania są usuwane i **nie są** przenoszone do wtyczek: skonfiguruj wtyczki ponownie i zaktualizuj automatyzacje odwołujące się do usuniętych encji lub usuniętej akcji.
- **Rdzeń zachowuje to, co czytają wtyczka, karty i diagnostyka**: zatrzymany termostat nadal podaje powód automatycznego włączania/wyłączania, a atrybuty `is_auto_start_stop_configured` i `auto_start_stop_manager` oraz zdarzenie `versatile_thermostat_auto_start_stop_event` są nadal publikowane.
- **Poziom wykrywania**: poziom zapisany przez funkcję rdzenia nie jest przenoszony. Termostat, którego wtyczka jeszcze nie obejmuje, startuje z domyślnym poziomem wtyczki; ustaw go we wtyczce.
- **Zgodność z `vtherm_dashboard`**: VTherm 13.0 został zaprojektowany do współpracy z `vtherm_dashboard` v0.5.0. Wcześniejsze wersje `vtherm_dashboard` mogą być niezgodne.

Pełna lista zmian jest dostępna [tutaj](CHANGELOG.md)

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

# Natywna integracja LLM/MCP

VTherm integruje natywna platformę LLM Home Assistanta. Ustawienie `llm_mode` określa, czy specjalistyczne narzędzia diagnostyczne i akcje są dostępne dla agentów konwersacyjnych, oficjalnego serwera MCP, czy są wyłączone.

Narzędzia mogą odczytywać stan VTherm, diagnostykę, logi i historię Recorder, a także jawnie zmieniać temperaturę, preset lub tryb HVAC. Ustawienia uprawnień i dalsze przykłady opisano w [dokumentacji LLM/MCP](documentation/pl/feature-llm-mcp.md).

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
14. [Scentralizowane zarządzanie wszystkimi termostatami _VTherm_](documentation/pl/feature-central-mode.md)
15. [Sterowanie kotłem centralnym](documentation/pl/feature-central-boiler.md)
16. [Zaawansowane ustawienia, tryb bezpieczny](documentation/pl/feature-advanced.md)
17. [Samoregulacja](documentation/pl/self-regulation.md)
18. [Uczenie Auto TPI](documentation/pl/feature-autotpi.md)
19. [Dokumentacja techniczna Auto TPI](documentation/pl/feature-autotpi-technical.md)
20. [Algorytmy](documentation/pl/algorithms.md)
21. [Funkcja blokady](documentation/pl/feature-lock.md)
22. [Synchronizacja temperatury](documentation/pl/feature-sync_device_temp.md)
23. [Preset czasowy](documentation/pl/feature-timed-preset.md)
24. [Dokumentacja referencyjna](documentation/pl/reference.md)
25. [Przykłady dostrajania układu](documentation/pl/tuning-examples.md)
26. [Usuwanie problemów](documentation/pl/troubleshooting.md)
27. [Lista zmian](CHANGELOG.md)
28. [Wtyczka wykrywania awarii ogrzewania](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection)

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
