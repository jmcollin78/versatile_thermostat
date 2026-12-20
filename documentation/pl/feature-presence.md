# Zarządzanie obecnością / nieobecnością
- [Zarządzanie obecnością / nieobecnością](#presence--absence-management)
  - [Konfiguracja obecności / nieobecności](#configure-presence-or-absence)

## Konfiguracja obecności / nieobecności

Funkcja ta umożliwia dynamiczne dostosowanie temperatur presetów termostatu w zależności od obecności. Temperatury dla nieobecności są używane, gdy wszystkie wybrane encje zgłaszają nieobecność. Gdy dowolna encja zgłasza obecność, używana jest normalna temperatura presetu. Stany nieznane, niedostępne lub brakujące nie oznaczają potwierdzonej nieobecności. Zobacz: [zarządzanie presetami](feature-presets.md).

Aby skonfigurować obecność, podaj poniższe dane:

![image](images/config-presence.png)

Skonfiguruj jedną lub więcej **encji obecności**. Stan `on` lub `home` oznacza obecność; `off` lub `not_home` oznacza nieobecność. Jeśli wybierzesz kilka encji, wystarczy, że jedna zgłosi obecność, aby dom był uznany za zajęty.

Temperatury są konfigurowane w encjach termostatu _VTherm_.

Poszczególne encje `person` można wybrać bezpośrednio, aby połączyć statusy domowników; nie wymaga to szablonu. Encji Home Assistant z domen `group` i `zone` nie można wybrać bezpośrednio. Aby użyć stanu zbiorczego, takiego jak `zone.home`, udostępnij go jako szablonowy czujnik binarny, zgodnie z opisem w sekcji [Grupa osób jako sensor obecności](troubleshooting.md#grupa-osób-jako-sensor-obecności).

> ![Tip](images/tips.png) _*Wskazówki*_
>
> 1. Zmiana temperatury jest natychmiastowa i widoczna na panelu. Obliczenia uwzględnią nową temperaturę docelową przy następnym cyklu obliczeniowym.
> 2. Możesz wybrać kilka pojedynczych encji `person`. Termostat uznaje nieobecność tylko wtedy, gdy wszystkie wybrane encje zgłaszają `not_home` lub `off`. Jeśli żadna nie zgłasza obecności, a co najmniej jeden stan jest nieznany lub niedostępny, temperatury dla nieobecności nie są stosowane.
> 3. Aby ręcznie lub automatycznie wymusić obecność, wybierz encję `input_boolean` razem z encjami `person`. Gdy ma stan `on`, agregat zgłasza obecność. Automatyzacja może ją włączyć na przykład po wyjściu z pracy, aby wstępnie ogrzać dom.

