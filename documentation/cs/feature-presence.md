# Správa přítomnosti / nepřítomnosti

- [Správa přítomnosti / nepřítomnosti](#správa-přítomnosti--nepřítomnosti)
  - [Konfigurace přítomnosti (nebo nepřítomnosti)](#konfigurace-přítomnosti-nebo-nepřítomnosti)

## Konfigurace přítomnosti (nebo nepřítomnosti)

Pokud je tato funkce vybrána, umožňuje dynamicky upravovat teploty presetů termostatu podle přítomnosti. Teploty pro nepřítomnost se použijí, když všechny vybrané entity hlásí nepřítomnost. Jakmile přítomnost hlásí kterákoli entita, použije se běžná teplota presetu. Neznámé, nedostupné nebo chybějící stavy se nepovažují za potvrzenou nepřítomnost. Viz [správa preset](feature-presets.md).

Pro konfiguraci přítomnosti vyplňte tento formulář:

![image](images/config-presence.png)

Nakonfigurujte jednu nebo více **entit přítomnosti**. Stav `on` nebo `home` znamená přítomnost; `off` nebo `not_home` znamená nepřítomnost. Pokud vyberete více entit, stačí, aby přítomnost hlásila jedna z nich, a domácnost se považuje za obsazenou.

Teploty jsou konfigurovány v entitách zařízení odpovídajícího vašemu _VTherm_ (Nastavení/Integrace/Versatile Thermostat/vtherm).

Jednotlivé entity `person` můžete vybrat přímo a zkombinovat tak členy domácnosti; šablona k tomu není potřeba. Entity Home Assistant domén `group` a `zone` nelze vybrat přímo. Pokud chcete použít agregovaný stav, například `zone.home`, zpřístupněte jej jako šablonový binární senzor podle návodu [Použití skupiny osob jako senzoru přítomnosti](troubleshooting.md#použití-skupiny-osob-jako-senzoru-přítomnosti).

> ![Tip](images/tips.png) _*Poznámky*_
>
> 1. Změna teploty je okamžitá a odráží se na předním panelu. Výpočet bude uvažovat novou cílovou teplotu při dalším výpočtu cyklu.
> 2. Můžete vybrat více jednotlivých entit `person`. Termostat považuje domácnost za prázdnou pouze tehdy, když všechny vybrané entity hlásí `not_home` nebo `off`. Pokud žádná nehlásí přítomnost a alespoň jeden stav je neznámý nebo nedostupný, teploty pro nepřítomnost se nepoužijí.
> 3. Pro ruční nebo automatizované vynucení přítomnosti vyberte vedle entit `person` také entitu `input_boolean`. Je-li ve stavu `on`, agregovaný stav hlásí přítomnost. Automatizace ji může například zapnout při odchodu z práce a spustit tak předehřátí domu.
