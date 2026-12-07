[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)
[![hacs][hacs_badge]][hacs]
[![BuyMeCoffee][buymecoffeebadge]][buymecoffee]

# Versatile Thermostat

Tento README soubor je k dispozici v následujících
jazycích: [Angličtina](README.md) | [Francouzština](README-fr.md) | [Němčina](README-de.md) | [Čeština](README-cs.md)

<p align="center">
<img src="https://github.com/jmcollin78/versatile_thermostat/blob/main/images/icon.png" />
</p>

> ![Tip](images/tips.png) **Versatile Thermostat** je vysoce konfigurovatelný virtuální termostat, který transformuje jakékoli vytápěcí zařízení (radiátory, klimatizace, tepelná čerpadla atd.) v inteligentní a adaptivní systém. Umožňuje vám konsolidovat a centrálně řídit více různých topných systémů, přičemž automaticky optimalizuje spotřebu energie. Díky pokročilým algoritmům (TPI, auto-TPI) a možnostem učení se termostat přizpůsobuje vašemu domu 🏠 a vašim zvykům, poskytuje optimální pohodlí a významné snížení vašich topných účtů 💰.
> Tato termostatická integrace má za cíl výrazně zjednodušit vaše automatizace kolem správy vytápění. Protože všechny typické události kolem vytápění (nikdo doma?, detekována aktivita v místnosti?, otevřené okno?, omezení spotřeby energie?) jsou nativně spravovány termostatem, nemusíte se zabývat komplikovanými skripty a automatizacemi pro správu vašich termostatů. 😉

Tato vlastní komponenta pro Home Assistant je vylepšením a kompletním přepsáním komponenty "Awesome thermostat" (viz [Github](https://github.com/dadge/awesome_thermostat)) s přidanými funkcemi.

# Asistent VTherm

S diagnostikou či vysvětlením situace nebo vyhledáváním v dokumentaci vám pomůže [VTherm Assistant](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_assistant).

# Snímky obrazovky

Versatile Thermostat UI Card (K dispozici na [Github](https://github.com/jmcollin78/versatile-thermostat-ui-card)) :

![Card1](https://github.com/jmcollin78/versatile-thermostat-ui-card/raw/master/assets/1.png) ![Card2](https://github.com/jmcollin78/versatile-thermostat-ui-card/raw/master/assets/7.png)

# Co je nového?
![Nové](images/new-icon.png)

## Verze 12.0

- **Sledování podkladového zařízení opouští jádro**: přepínač `Follow underlying temp change` u termostatů `over_climate` a logika sledování, kterou řídil, se odstraňují. Funkci zajišťuje plugin [vtherm_follow_device_changes](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_follow_device_changes). Přidává přepínač ke každému termostatu `over_climate`, který má vlastní nastavení pluginu nebo používá jeho globální nastavení. Globální nastavení poskytuje výchozí hodnoty, nikoli společný přepínač.
- **Stávající automatizace fungují dál**: plugin přebírá identifikátor entity přepínače, který dříve vytvářelo jádro, takže automatizace a skripty, které jej používají, není třeba měnit.

## Verze 11.0

- **Auto TPI přepsáno** (viz [Auto TPI](documentation/cs/feature-autotpi.md)):
  - Kint se učí na oknech nárůstu teploty dimenzovaných podle rychlosti nárůstu, směrem k cílové rychlosti dané **dobou ohřevu** topného tělesa. Zašuměné senzory nebo krok 0,1 °C již nestlačují Kint dolů.
  - Kext se učí až po stabilizaci místnosti poblíž žádané hodnoty, jako vážený průměr. Kontinuální Kext si zachovává pevné vyhlazení a regulace jej používá okamžitě.
  - Konfigurace si ponechává pouze dobu ohřevu a kontinuální Kext. Topný výkon, bootstrap, typ učení, pokročilé parametry, agresivita a doba chladnutí se odstraňují.
  - Dříve naučené koeficienty mohou být chybné: oprava vyzve ke spuštění nového učebního běhu. Akce `auto_tpi_calibrate_capacity` se odstraňuje.
- **Prahové hodnoty TPI**: horní a dolní práh fungují jako hystereze pouze na teplotu a již nezávisí na sklonu teploty.
- **Funkce nahrazené pluginy**: čtyři funkce jádra jsou nahrazeny pluginy. Konfigurační formuláře na to upozorňují a odkazují na katalog pluginů; stávající konfigurace funguje dál:
  - automatické spouštění/zastavení, pluginem [vtherm_auto_start_stop](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_auto_start_stop),
  - detekce poruchy vytápění, pluginem [vtherm_heating_failure_detection](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection),
  - auto-fan, pluginem [vtherm_auto_fan_extended](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_auto_fan_extended),
  - sledování změn teploty podřízeného zařízení (`Follow underlying temp change`), pluginem [vtherm_follow_device_changes](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_follow_device_changes).
- **Odstranění nahrazených funkcí začátkem roku 2027**: tyto funkce jádra zmizí začátkem roku 2027. Je důležité se na to připravit a přejít na pluginy už nyní.
- **Přichází VTherm Dashboard**: [VTherm Dashboard](https://www.versatile-thermostat.org/en/plugins/#bontiv/vtherm_dashboard) přidává do postranního menu Home Assistant stránku Versatile Thermostat. Sdružuje přehled celé domácnosti, detailní pohled na každý termostat a **celou jejich konfiguraci na jednom místě**, s náhledem účinku nastavení před uložením. Centralizuje také konfiguraci všech pluginů ekosystému. Jeho cílem je postupně nahradit současný konfigurační postup (ConfigFlow).

## Verze 10.6

- **Rozšířené diagnostické nástroje LLM/MCP**: čtení nabízená asistentovi zahrnují centrální konfiguraci a u každého _VTherm_ jeho skupiny dědičnosti; diagnostika rozlišuje centrální nastavení, efektivní hodnoty, centrální režim a kotel. Další nástroje pokrývají diagnostiku termostatu a historii Recorderu pouze pro čtení.

Historie vydání je k dispozici [zde](documentation/cs/releases.md)

# 🍻 Děkuji za piva 🍻
[!["Buy Me A Coffee"](https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png)](https://www.buymeacoffee.com/jmcollin78)

Velké díky všem mým donátorům za jejich příspěvky a povzbuzování. Je to pro mě velmi potěšující a motivuje mě to pokračovat! Pokud vám tato integrace pomohla ušetřit, kupte mi malé pivo na oplátku, budu vám velmi vděčný!

# Slovník

  `VTherm` : Versatile Thermostat v následujícím textu tohoto dokumentu

  `TRV` : termostatická hlavice vybavená ventilem. Ventil se otevírá nebo zavírá, čímž umožňuje průchod teplé vody

  `AC` : klimatizace. Zařízení je AC, pokud chladí. Teploty jsou pak obrácené: Eco je teplejší než Komfort, který je teplejší než Boost. Algoritmy tuto informaci berou v úvahu.

  `EMA` : Exponential Moving Average. Používá se k vyhlazení měření teplot senzorů. Odpovídá klouzavému průměru teploty místnosti. Používá se k výpočtu sklonu křivky teploty (slope), který by byl na surové křivce příliš nestabilní.

  `slope` : sklon křivky teploty. Měří se v °(C nebo K)/h. Je pozitivní, pokud teplota stoupá, a negativní, pokud klesá. Tento sklon se počítá na `EMA`

  `PAC` : tepelné čerpadlo

  `HA` : Home Assistant

  `underlying`: zařízení ovládané `VTherm`

# Dokumentace

Dokumentace je nyní rozdělena do několika stránek pro snadnější čtení a vyhledávání:
1. [Úvod](documentation/cs/presentation.md)
2. [Instalace](documentation/cs/installation.md)
3. [Rychlý start](documentation/cs/quick-start.md)
4. [Výběr typu VTherm](documentation/cs/creation.md)
5. [Základní atributy](documentation/cs/base-attributes.md)
6. [Konfigurace VTherm na `spínači`](documentation/cs/over-switch.md)
7. [Konfigurace VTherm na `klimatizaci`](documentation/cs/over-climate.md)
8. [Konfigurace VTherm na ventilu](documentation/cs/over-valve.md)
9. [Předvolby](documentation/cs/feature-presets.md)
10. [Správa oken](documentation/cs/feature-window.md)
11. [Správa přítomnosti](documentation/cs/feature-presence.md)
12. [Správa pohybu](documentation/cs/feature-motion.md)
13. [Správa energie](documentation/cs/feature-power.md)
14. [Auto start a stop](documentation/cs/feature-auto-start-stop.md)
15. [Centralizované řízení všech VTherm](documentation/cs/feature-central-mode.md)
16. [Řízení ústředního vytápění](documentation/cs/feature-central-boiler.md)
17. [Pokročilé aspekty, bezpečnostní režim](documentation/cs/feature-advanced.md)
18. [Detekce poruchy vytápění](documentation/cs/feature-heating-failure-detection.md)
19. [Samoregulace](documentation/cs/self-regulation.md)
20. [Auto TPI učení](documentation/cs/feature-autotpi.md)
21. [Algoritmy](documentation/cs/algorithms.md)
22. [Zamknutí / odemknutí](documentation/cs/feature-lock.md)
23. [Synchronizace teploty](documentation/cs/feature-sync_device_temp.md)
24. [Časovaný preset](documentation/cs/feature-timed-preset.md)
25. [Referenční dokumentace](documentation/cs/reference.md)
26. [Příklady ladění](documentation/cs/tuning-examples.md)
27. [Řešení problémů](documentation/cs/troubleshooting.md)
28. [Poznámky k verzím](documentation/cs/releases.md)

# Některé výsledky

**Stabilita teploty kolem cíle nakonfigurovaného předvolbou**:

![image](documentation/en/images/results-1.png)

**Cykly zapnutí/vypnutí vypočítané integrací `over_climate`**:

![image](documentation/en/images/results-2.png)

**Regulace s `over_switch`**:

![image](documentation/en/images/results-4.png)

**Silná regulace v `over_climate`**:

![image](documentation/en/images/results-over-climate-1.png)

**Regulace s přímým řízením ventilu v `over_climate`**:

![image](documentation/en/images/results-over-climate-2.png)

# Některé komentáře k integraci
|                                             |                                             |                                             |
| ------------------------------------------- | ------------------------------------------- | ------------------------------------------- |
| ![testimonial 1](images/testimonials-1.png) | ![testimonial 2](images/testimonials-2.png) | ![testimonial 3](images/testimonials-3.png) |
| ![testimonial 4](images/testimonials-4.png) | ![testimonial 5](images/testimonials-5.png) | ![testimonial 6](images/testimonials-6.png) |

Užijte si to!

# ⭐ Historie hvězdiček

[![Star History Chart](https://star-history.dera.page/svg?repos=jmcollin78/versatile_thermostat&type=Date)](https://star-history.dera.page/#jmcollin78/versatile_thermostat&Date)

# Příspěvky jsou vítány!

Pokud si přejete přispět, přečtěte si prosím [pokyny pro přispívání](CONTRIBUTING-cs.md).

***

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
