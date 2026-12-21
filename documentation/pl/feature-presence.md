# Zarządzanie obecnością / nieobecnością
- [Zarządzanie obecnością / nieobecnością](#presence--absence-management)
  - [Konfiguracja obecności / nieobecności](#configure-presence-or-absence)

## Konfiguracja obecności / nieobecności

Funkcja ta umożliwia dynamiczne dostosowanie temperatur presetów termostatu w zależności od obecności. Temperatury dla nieobecności są używane, gdy wszystkie wybrane encje zgłaszają nieobecność. Gdy dowolna encja zgłasza obecność, używana jest normalna temperatura presetu. Stany nieznane, niedostępne lub brakujące nie oznaczają potwierdzonej nieobecności. Zobacz: [zarządzanie presetami](feature-presets.md).

Aby skonfigurować obecność, podaj poniższe dane:

![image](images/config-presence.png)

Skonfiguruj jedną lub więcej **encji obecności**, szablon obecności lub oba źródła. Stany `person` `home`/`not_home` oraz stany `binary_sensor` i `input_boolean` `on`/`off` oznaczają odpowiednio Obecność/Nieobecność. Jeśli wybierzesz kilka encji, wystarczy, że jedna zgłosi obecność; lista zgłasza nieobecność tylko wtedy, gdy wszystkie encje ją potwierdzą.

Temperatury są konfigurowane w encjach termostatu _VTherm_.

Pole `presence_template` przyjmuje kompletny warunek Jinja. Wartość logiczna `true` lub tekst `true`, `on` albo `home` oznacza Home; wartość logiczna `false` lub tekst `false`, `off` albo `not_home` oznacza Away. W tekście wielkość liter i otaczające spacje są ignorowane. Inne wyniki i błędy renderowania oznaczają Unknown. Szablon może bezpośrednio używać `zone.home`:

```jinja
{% set occupants = states('zone.home') %}
{% if occupants in ['unknown', 'unavailable'] %}
  unknown
{% else %}
  {{ occupants | int(0) > 0 }}
{% endif %}
```

Jeśli skonfigurowano zarówno listę encji, jak i szablon, źródła są łączone operatorem OR: Obecność z dowolnego źródła oznacza Obecność, a Nieobecność wymaga potwierdzenia przez oba źródła. Szablon nie filtruje listy encji. Pozostaw listę pustą, jeśli szablon ma opisywać kompletny warunek, na przykład czujnik obecności AND jedna z kilku osób w domu. Odwołania w szablonie nie są automatycznie aktualizowane po zmianie identyfikatora encji.

Encji Home Assistant z domen `group` i `zone` nie można wybrać na liście. Stan zbiorczy można udostępnić jako szablonowy czujnik binarny, zgodnie z opisem w sekcji [Grupa osób jako sensor obecności](troubleshooting.md#grupa-osób-jako-sensor-obecności).

> ![Tip](images/tips.png) _*Wskazówki*_
>
> 1. Zmiana temperatury jest natychmiastowa i widoczna na panelu. Obliczenia uwzględnią nową temperaturę docelową przy następnym cyklu obliczeniowym.
> 2. Nieznany, niedostępny, brakujący lub nieobsługiwany stan encji nie potwierdza nieobecności. Jeśli żadna encja z listy nie zgłasza obecności, a co najmniej jedna jest niepewna, stan jest Nieznany i temperatury dla nieobecności nie są stosowane.
> 3. Aby ręcznie lub automatycznie wymusić obecność, wybierz encję `input_boolean` razem z encjami `person`. Gdy ma stan `on`, agregat zgłasza obecność. Automatyzacja może ją włączyć na przykład po wyjściu z pracy, aby wstępnie ogrzać dom.
> 4. Wynik szablonu `false`, `off` lub `not_home` potwierdza nieobecność. Jeśli nieznany lub niedostępny stan wejściowy ma pozostać niepewny, szablon musi w takim przypadku jawnie zwrócić `unknown`.

