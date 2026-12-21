# Správa přítomnosti / nepřítomnosti

- [Správa přítomnosti / nepřítomnosti](#správa-přítomnosti--nepřítomnosti)
  - [Konfigurace přítomnosti (nebo nepřítomnosti)](#konfigurace-přítomnosti-nebo-nepřítomnosti)

## Konfigurace přítomnosti (nebo nepřítomnosti)

Pokud je tato funkce vybrána, umožňuje dynamicky upravovat teploty presetů termostatu podle přítomnosti. Teploty pro nepřítomnost se použijí, když všechny vybrané entity hlásí nepřítomnost. Jakmile přítomnost hlásí kterákoli entita, použije se běžná teplota presetu. Neznámé, nedostupné nebo chybějící stavy se nepovažují za potvrzenou nepřítomnost. Viz [správa preset](feature-presets.md).

Pro konfiguraci přítomnosti vyplňte tento formulář:

![image](images/config-presence.png)

Nakonfigurujte jednu nebo více **entit přítomnosti**, šablonu přítomnosti, nebo obojí. U entit odpovídají stavy `person` `home`/`not_home` a stavy `binary_sensor` či `input_boolean` `on`/`off` významům Přítomen/Nepřítomen. Pokud vyberete více entit, stačí, aby přítomnost hlásila jedna z nich; seznam hlásí nepřítomnost pouze tehdy, když ji hlásí všechny entity.

Teploty jsou konfigurovány v entitách zařízení odpovídajícího vašemu _VTherm_ (Nastavení/Integrace/Versatile Thermostat/vtherm).

Pole `presence_template` přijímá úplnou podmínku Jinja. Boolean `true` nebo text `true`, `on` či `home` znamená Home; boolean `false` nebo text `false`, `off` či `not_home` znamená Away. U textu se ignoruje velikost písmen a okolní mezery. Ostatní výsledky a chyby vykreslení znamenají Unknown. Šablona může například přímo použít `zone.home`:

```jinja
{% set occupants = states('zone.home') %}
{% if occupants in ['unknown', 'unavailable'] %}
  unknown
{% else %}
  {{ occupants | int(0) > 0 }}
{% endif %}
```

Pokud jsou nakonfigurovány seznam entit i šablona, kombinují se operací OR: Přítomen z kteréhokoli zdroje znamená Přítomen; Nepřítomen platí pouze tehdy, když oba zdroje hlásí nepřítomnost. Šablona seznam entit nefiltruje. Pokud má šablona vyjadřovat úplnou podmínku, například detekční senzor AND jednu z několika osob doma, ponechte seznam prázdný. Odkazy v šabloně se při přejmenování ID entity automaticky neaktualizují.

Entity Home Assistant domén `group` a `zone` nelze vybrat v seznamu entit. Agregovaný stav lze zpřístupnit jako šablonový binární senzor podle návodu [Použití skupiny osob jako senzoru přítomnosti](troubleshooting.md#použití-skupiny-osob-jako-senzoru-přítomnosti).

> ![Tip](images/tips.png) _*Poznámky*_
>
> 1. Změna teploty je okamžitá a odráží se na předním panelu. Výpočet bude uvažovat novou cílovou teplotu při dalším výpočtu cyklu.
> 2. Neznámý, nedostupný, chybějící nebo nepodporovaný stav entity nepotvrzuje nepřítomnost. Pokud žádná entita v seznamu nehlásí přítomnost a alespoň jedna je nejistá, stav je Neznámý a teploty pro nepřítomnost se nepoužijí.
> 3. Pro ruční nebo automatizované vynucení přítomnosti vyberte vedle entit `person` také entitu `input_boolean`. Je-li ve stavu `on`, agregovaný stav hlásí přítomnost. Automatizace ji může například zapnout při odchodu z práce a spustit tak předehřátí domu.
> 4. Výsledek šablony `false`, `off` nebo `not_home` potvrzuje nepřítomnost. Pokud má neznámý nebo nedostupný vstup zůstat nejistý, musí šablona v takovém případě výslovně vrátit `unknown`.
