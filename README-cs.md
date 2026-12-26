[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)
[![hacs][hacs_badge]][hacs]
[![BuyMeCoffee][buymecoffeebadge]][buymecoffee]

# Versatile Thermostat

Tento README soubor je k dispozici v následujících
jazycích: [Angličtina](README.md) | [Francouzština](README-fr.md) | [Němčina](README-de.md) | [Čeština](README-cs.md) | [Polština](README-pl.md)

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

## Verze 13.0.2

- **Oprava smyčky omezování výkonu a automatického spouštění/zastavení (`over_climate`)**: zabraňuje předčasnému ukončení omezování výkonu (`overpowering`) a reentrantním smyčkám příkazů při použití s pluginem `vtherm_auto_start_stop`; omezování výkonu se ukončí pouze při návratu dostupného výkonu nebo při přepnutí požadovaného režimu na `off`/`sleep`, automatické spouštění/zastavení je během omezování pozastaveno a vypnutá podřízená zařízení nedostávají příkazy `set_temperature`.
- **Odstranění osiřelého přepínače sledování teploty podřízeného zařízení**: při nastavení termostatu se odstraní zastaralé položky registru přepínače jádra `switch.<thermostat>_follow_underlying_temp_change`; přepínače pluginu zůstanou beze změny.
- **Automatické spouštění/zastavení opouští jádro**: vestavěná funkce se odstraňuje — její konfigurační krok a položka menu, její algoritmus a přepínač povolení a volič režimu zastavení, které publikovala. Automatické spouštění/zastavení zajišťuje plugin [vtherm_auto_start_stop](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_auto_start_stop), který se tak stává jediným způsobem, jak ji používat.
- **Automatický ventilátor opouští jádro**: vestavěná funkce automatického ventilátoru, její konfigurace a akce `versatile_thermostat.set_auto_fan_mode` se odstraňují. Automatický ventilátor zajišťuje plugin [vtherm_auto_fan_extended](https://github.com/jmcollin78/vtherm_auto_fan_extended).
- **Detekce selhání topení opouští jádro**: vestavěná funkce, její konfigurace a senzor se odstraňují. Zajišťuje ji plugin [vtherm_heating_failure_detection](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection). Identifikátor entity bývalého senzoru, včetně vlastního názvu, se může změnit.
- **Instalace a konfigurace pluginů**: každý plugin se instaluje samostatně a poté se nastavuje pro termostaty, které pokrývá.
- **Stávající instalace se migrují**: stávající instalace automatického spuštění/zastavení se migrují automaticky: zastaralé konfigurační klíče se odstraňují a osiřelé entity jádra se mažou z registru entit, aby plugin znovu vytvořil své ovládací prvky pod stejnými identifikátory entit. Karty, automatizace a skripty, které je používají, není třeba měnit.
- **Migrace a ztráta dat**: nastavení automatického ventilátoru a detekce selhání topení se smažou a **nepřenášejí se** do pluginů: pluginy znovu nakonfigurujte a upravte automatizace, které odkazují na odstraněné entity nebo akci.
- **Jádro si ponechává to, co čtou plugin, karty a diagnostika**: zastavený termostat nadále uvádí důvod automatického spuštění/zastavení a atributy `is_auto_start_stop_configured` a `auto_start_stop_manager` i událost `versatile_thermostat_auto_start_stop_event` se nadále publikují.
- **Úroveň detekce**: úroveň uložená funkcí jádra se nepřebírá. Termostat, který plugin zatím nepokrývá, začíná na výchozí úrovni pluginu; nastavte ji v pluginu.
- **Kompatibilita s `vtherm_dashboard`**: VTherm 13.0 je navržen pro spolupráci s `vtherm_dashboard` v0.5.0. Starší verze `vtherm_dashboard` mohou být nekompatibilní.

Úplný seznam změn je k dispozici [zde](CHANGELOG.md)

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

# Nativní integrace LLM/MCP

VTherm integruje nativní platformu LLM Home Assistanta. Nastavení `llm_mode` určuje, zda jsou specializované diagnostické a akční nástroje dostupné konverzačním agentům, oficiálnímu serveru MCP nebo zda jsou vypnuté.

Nástroje mohou číst stav VTherm, diagnostiku, logy a historii Recorderu a mohou explicitně měnit teplotu, preset nebo režim HVAC. Nastavení oprávnění a další příklady jsou popsány v [dokumentaci LLM/MCP](documentation/cs/feature-llm-mcp.md).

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
14. [Centralizované řízení všech VTherm](documentation/cs/feature-central-mode.md)
15. [Řízení ústredního vytápění](documentation/cs/feature-central-boiler.md)
16. [Pokročilé aspekty, bezpečnostní režim](documentation/cs/feature-advanced.md)
17. [Plugin detekce poruchy vytápění](https://www.versatile-thermostat.org/en/plugins/#jmcollin78/vtherm_heating_failure_detection)
18. [Samoregulace](documentation/cs/self-regulation.md)
19. [Auto TPI učení](documentation/cs/feature-autotpi.md)
20. [Algoritmy](documentation/cs/algorithms.md)
21. [Zamknutí / odemknutí](documentation/cs/feature-lock.md)
22. [Synchronizace teploty](documentation/cs/feature-sync_device_temp.md)
23. [Časovaný preset](documentation/cs/feature-timed-preset.md)
24. [Referenční dokumentace](documentation/cs/reference.md)
25. [Příklady ladění](documentation/cs/tuning-examples.md)
26. [Řešení problémů](documentation/cs/troubleshooting.md)
27. [Seznam změn](CHANGELOG.md)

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
