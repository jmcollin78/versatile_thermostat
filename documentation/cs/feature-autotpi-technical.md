# 🧠 Auto TPI: Podrobný technický průvodce

> [!NOTE]
> Tento dokument je určen pokročilým uživatelům, kteří chtějí pochopit, jak Auto TPI funguje. Pro jednodušší úvod viz [Uživatelská příručka Auto TPI](feature-autotpi.md).

---

## Obsah

1. [Algoritmus TPI](#algoritmus-tpi)
2. [Model místnosti a cílové koeficienty](#model-místnosti-a-cílové-koeficienty)
3. [Cyklus učení](#cyklus-učení)
4. [Učení Kint](#učení-kint)
5. [Učení Kext](#učení-kext)
6. [Průběžné učení Kext](#průběžné-učení-kext)
7. [Parametry a konstanty](#parametry-a-konstanty)
8. [Služby a API](#služby-a-api)
9. [Diagnostika a řešení problémů](#diagnostika-a-řešení-problémů)

---

## Algoritmus TPI

### Základní princip

Algoritmus **TPI** (Time Proportional & Integral) v každém cyklu vypočítá **procento výkonu**. Toto procento určuje, jak dlouho bude topení během cyklu aktivní (např. 60 % v 10minutovém cyklu = 6 minut topení).

### Základní vzorec

```
Power = (Kint × ΔT_indoor) + (Kext × ΔT_outdoor)
```

Kde:
- **Kint** (`tpi_coef_int`): Vnitřní koeficient, reaguje na odchylku od požadované hodnoty
- **Kext** (`tpi_coef_ext`): Vnější koeficient, kompenzuje tepelné ztráty
- **ΔT_indoor** = Požadovaná hodnota − Vnitřní teplota
- **ΔT_outdoor** = Požadovaná hodnota − Venkovní teplota

Výkon je omezen na 0–100 %. V režimu chlazení jsou rozdíly obráceny.

### Úloha koeficientů

| Koeficient | Úloha | Situace při učení |
|-------------|------|-------------------|
| **Kint** | Určuje **reaktivitu**: čím je vyšší, tím silněji topení reaguje na odchylku | Během **nárůstu teploty** (odchylka ≥ 0,3 °C na začátku okna, výkon mezi 0 a 100 %) |
| **Kext** | Kompenzuje **tepelné ztráty**: dodává výkon potřebný k udržení požadované hodnoty | Když je místnost **ustálená blízko požadované hodnoty** |

---

## Model místnosti a cílové koeficienty

Auto TPI se opírá o jednoduchý model místnosti (jedna tepelná kapacita, jedna ztráta směrem ven):

```
dT/dt = a × P − b × (T − T_ext)
```

- `a` (°C/h): rychlost nárůstu teploty při 100% výkonu, bez ztrát
- `b` (1/h): míra ztrát, převrácená hodnota časové konstanty místnosti
- `P`: topný výkon (0–1)

**Kext**: při požadované hodnotě je potřebný výkon `P = (b/a) × (Setpoint − T_ext)`. Ideální Kext je tedy `b/a`. S touto hodnotou samotný venkovní člen udrží požadovanou hodnotu a nezůstane žádná statická odchylka.

**Kint**: jakmile Kext kompenzuje ztráty, místnost stoupá rychlostí `a × Kint × odchylka`. Aby se odchylka uzavřela s časovou konstantou `T_cl`, musí být Kint `1 / (a × T_cl)`. Slabé topné těleso (malé `a`) tedy potřebuje větší Kint.

`T_cl` je cílová časová konstanta uzavřené smyčky. Odvozuje se od **doby ohřevu** topného tělesa:

```
T_cl = 2 × (heating_time + cycle / 2)     omezeno na [30 min, 180 min]
```

Pomalé topné těleso (dlouhá doba ohřevu) dává delší `T_cl`, tedy jemnější regulaci bez překmitu.

Faktor 2 je bezpečnostní rezerva: zadaná doba ohřevu bývá kratší než skutečná odezva topného tělesa (potěr nebo vodní radiátor vydává teplo i po vypnutí). Když doba ohřevu odpovídá odezvě rychlého topného tělesa, naučený Kint zůstává na jemnější straně: náběhy trvají o něco déle, než je nutné, bez překmitu.

Ani `a` ani `b` není třeba znát: oba koeficienty se učí z pozorování malými kroky směrem k těmto cílům.

---

## Cyklus učení

Na konci každého TPI cyklu správce cyklus zkontroluje a aktualizuje učení.

### Záznam cyklu

Na začátku každého cyklu systém zaznamená vnitřní a venkovní teplotu, požadovanou hodnotu, výkon a režim HVAC. Na konci cyklu se použije skutečně aplikovaný výkon (po časových omezeních).

### Podmínky platnosti cyklu

Cyklus se pro učení ignoruje, pokud:

| Podmínka | Důvod |
|-----------|--------|
| Výkon ≤ 0 % nebo ≥ 100 % | Nasycený cyklus nic neříká o tom, jaký výkon použít |
| Cyklus kratší nebo delší, než se očekávalo | Přerušený cyklus nebo mezera v datech |
| Omezení výkonu během cyklu | Topení bylo omezeno jinou funkcí |
| Centrální kotel vypnut po celou fázi ON | Topné těleso netopilo |
| Zjištěna porucha vytápění | Topné těleso netopilo podle požadavku |
| První cyklus po zastavení | Chybí předchozí stav |
| Požadovaná hodnota změněna během cyklu | Cyklus mísí dva cíle |
| \|Požadovaná hodnota − T_ext\| < 1 °C (Kext) | Venkovní člen je příliš malý na to, aby se dal naučit |

### Konec relace

Relace se ukončí, jakmile je Kint naučen během **15 oken** a Kext během **50 cyklů**. Koeficienty se pak zapíší do konfigurace a odešle se oznámení. Kint se nepovažuje za naučený, dokud jeho posledních **5 kroků** šlo stejným směrem: je stále daleko od své hodnoty a relace pokračuje.

---

## Učení Kint

Kint se učí v **oknech** několika po sobě jdoucích cyklů, nikdy ne z jediného cyklu: u 5minutového cyklu je změna teploty řádově stejná jako rozlišení čidla (často 0,1 °C).

### Pravidla oken

- Okno se otevře, když je místnost alespoň **0,3 °C** od požadované hodnoty, a to až **T_cl / 2** po poslední změně požadované hodnoty, změně režimu, cyklu při 0 % nebo neplatném cyklu (topné těleso na to potřebuje čas, aby zareagovalo). Cyklus při 100 % okno uzavře bez restartu této prodlevy: topné těleso už běží.
- Každý cyklus okna musí být platný s výkonem mezi 0 a 100 %. Jinak se okno uzavře bez učení.
- Délka okna se nastaví v okamžiku jeho otevření podle rychlosti nárůstu změřené během předchozích 20 minut, tak aby okno zachytilo asi 0,3 °C změny: mezi 10 minutami (a alespoň 2 cykly) pro rychlý nárůst a **max(30 min, T_cl)** pro pomalý. Používá pouze data starší než okno, takže nikdy nezávisí na změně, kterou okno měří. Další okno začíná tam, kde předchozí skončilo, za stejné podmínky 0,3 °C.
- Okno se přijímá pouze podle své délky a počáteční odchylky. Nikdy nezáleží na naměřené změně teploty: jinak by se zachovala jen okna, kde šum zvýšil nárůst, a Kint by byl zkreslený.

### Vzorec aktualizace

```
mean_gap    = Setpoint − (T_start + T_end) / 2
target_rate = mean_gap / T_cl
rate        = (T_end − T_start) / duration
ratio       = clamp(target_rate / rate, 1/2, 2)          (2 if rate ≤ 0)
w           = n + 2, omezeno na 50                     n = již naučená okna
Kint_new    = Kint × ratio^(1 / (w + 1))
```

Okno odhaduje Kint, který by dal cílovou rychlost, `Kint × ratio`, omezený na dvojnásobek nebo polovinu aktuálního Kint. Kint je vážený geometrický průměr těchto odhadů, přičemž Kint na začátku relace má váhu 2 oken: každé nové okno váží méně než předchozí, šum oken se zprůměruje a izolované okno narušené šumem nebo sluncem nemůže Kint výrazně posunout. Kint zůstává v rozsahu [0.01, 3.0].

Pokud místnost během okna překročila požadovanou hodnotu (`mean_gap ≤ 0`), okno se nepoužije.

### Požadovaná hodnota dosažená bez okna

Při příliš vysokém Kint zůstává výkon vysoký, dokud se místnost nepřiblíží k požadované hodnotě na méně než 0,3 °C: žádné okno se nemůže otevřít a samotná okna by Kint nikdy nesnížila. Když místnost dosáhne nové požadované hodnoty, aniž by se od změny naučilo jakékoli okno Kint, celé přiblížení dá odhad Kint:

```
P          = průměrný výkon od změny požadované hodnoty po její dosažení
L          = Kext × ((T_start + T_end) / 2 − T_outdoor)
rate       = (T_end − T_start) / duration
estimate   = (P − L) / (rate × T_cl)
```

Místnost se mění rychlostí úměrnou výkonu, který zbývá po vyrovnání ztrát (`P − L`): odhad je Kint, který by dal cílovou časovou konstantu uzavřené smyčky. Použije se jen tehdy, když je nižší než Kint, jako další okno ve váženém průměru (stejné meze a stejná váha). Jakmile je Kint dost nízký, okna se znovu otevírají a učí ho. Přiblížení kratší než 20 minut nebo se změnou teploty menší než 0,3 °C se nepoužije.

---

## Učení Kext

### Podmínka ustálení

Náběh po změně požadované hodnoty patří k Kint. Kext se učí pouze tehdy:
- nejméně **3 × T_cl** po poslední změně požadované hodnoty,
- a jakmile se místnost vrátila do **0,3 °C** od požadované hodnoty, nebo po **12 × T_cl**, aby šlo opravit i velmi chybný Kext (velká statická odchylka).

### Vzorec

Když je místnost ustálená a odchylka malá (|odchylka| ≤ 1 °C, nebo jakákoli odchylka nad požadovanou hodnotou při výkonu alespoň 10 %):

```
Kext_target = Kext + Kint × (ΔT_indoor / ΔT_outdoor)
```

Zbylá vnitřní odchylka se převede na venkovní výkon, který by ji odstranil. Kext_target je omezen na 1.2.

Vzorky nad požadovanou hodnotou se ignorují při velmi nízkém výkonu (místnost se přirozeně ochlazuje nebo ji ohřívá externí zdroj).

### Vyhlazování

Vzorky se kombinují **váženým průměrem**:

```
Kext_new = (Kext × w + Kext_target) / (w + 1)       w = n + 2, omezeno na 50      n = počet vzorků
```

Kext na začátku relace má váhu 2 vzorků, aby ho jediný vzorek pořízený za neobvyklých podmínek nemohl nahradit. Pro pevnou veličinu dává průměr nejméně zašuměný odhad.

---

## Průběžné učení Kext

Je-li zapnuto **Průběžné učení Kext**, Kext se i po relaci dále upravuje, aby sledoval pomalé změny ztrát.

### Podmínky způsobilosti
- Alespoň jeden vzorek Kext z učební relace.
- Stejné podmínky cyklu a ustálení jako u učení Kext.

### Vzorec

```
Kext_new = Kext × (1 − α) + Kext_target × α        α = 0.04
```

Pevná váha umožňuje, aby Kext sledoval veličinu, která se pomalu mění. Nová hodnota se zapíše do konfigurace, jakmile se od nakonfigurované hodnoty liší o více než 0,001 (malé kroky se sčítají), a regulace ji okamžitě použije.

---

## Parametry a konstanty

### Nastavitelné parametry

| Parametr | Popis |
|-----------|-------------|
| `heater_heating_time` | Doba ohřevu topného tělesa (min). Určuje `T_cl`. |
| `auto_tpi_continuous_kext` | Průběžné učení Kext po relaci. |

### Interní konstanty

| Konstanta | Hodnota | Úloha |
|----------|-------|------|
| Minimální odchylka pro okno Kint | 0,3 °C | Kint se učí pouze tehdy, když má místnost odchylku, kterou je třeba uzavřít |
| Délka okna | 10 min až max(30 min, T_cl), podle předchozí rychlosti nárůstu | Asi 0,3 °C změny na okno |
| Meze odhadu Kint jednoho okna | ×2 / ÷2 aktuálního Kint | Omezuje odlehlé okno |
| Váha počátečního Kint | 2 okna | Vážený geometrický průměr odhadů |
| Meze Kint | 0.01 – 3.0 | |
| Počet oken Kint do konce relace | 15 | |
| Kroky Kint stejným směrem, které brání ukončení | 5 | |
| Počet cyklů Kext do konce relace | 50 | |
| Ustálení Kext | 3 × T_cl, poté blízko požadované hodnoty (nebo 12 × T_cl) | Kext se během náběhu neučí |
| Maximální odchylka pro Kext | 1.0 °C | |
| Maximální Kext | 1.2 | |
| Alfa průběžného učení Kext | 0.04 | |

---

## Služby a API

### `versatile_thermostat.set_auto_tpi_mode`

Spustí nebo zastaví učební relaci.

| Parametr | Typ | Popis |
|-----------|------|-------------|
| `auto_tpi_mode` | boolean | `true` pro spuštění, `false` pro zastavení |
| `reinitialise` | boolean | `true` (výchozí): začít znovu od nakonfigurovaných koeficientů. `false`: pokračovat v předchozí relaci |

```yaml
service: versatile_thermostat.set_auto_tpi_mode
target:
  entity_id: climate.living_room
data:
  auto_tpi_mode: true
  reinitialise: true
```

---

## Diagnostika a řešení problémů

### Diagnostický senzor

Entita: `sensor.<name>_auto_tpi_learning_state`

Stav: `active` během relace, jinak `off`.

| Atribut | Popis |
|-----------|-------------|
| `heating_cycles_count` | Celkový počet pozorovaných cyklů |
| `coeff_int_cycles` | Naučená okna Kint |
| `coeff_ext_cycles` | Naučené cykly Kext |
| `model_confidence` | Postup relace 0.0 – 1.0 |
| `calculated_coef_int` | Aktuální Kint |
| `calculated_coef_ext` | Aktuální Kext |
| `last_learning_status` | Výsledek posledního cyklu |
| `learning_start_dt` | Začátek relace |

### Běžné stavy učení

| Stav | Význam |
|--------|---------|
| `learned_indoor_heat` / `learned_indoor_cool` | Kint aktualizován na konci okna |
| `learned_outdoor_heat` / `learned_outdoor_cool` | Kext aktualizován |
| `kext_waiting_settling` | Kext čeká, až se místnost po změně požadované hodnoty ustálí |
| `kint_window_crossed_setpoint` | Místnost překročila požadovanou hodnotu během okna, okno nepoužito |
| `power_out_of_range(...)` | Výkon na 0 % nebo 100 %, cyklus ignorován |
| `cycle_gap_detected` / `cycle_too_short` | Nenormální délka cyklu, cyklus ignorován |
| `setpoint_changed_during_cycle` | Požadovaná hodnota změněna během cyklu |
| `outdoor_delta_too_small(...)` | Venkovní teplota příliš blízko požadované hodnoty |
| `gap_too_large_for_outdoor(...)` | Odchylka nad 1 °C, Kext se neučí |
| `cooling_down_naturally` / `warming_up_naturally` | Místnost se k požadované hodnotě vrací sama, Kext se nemění |
| `continuous_kext_learned_heat` / `continuous_kext_learned_cool` | Kext aktualizován průběžným učením |

### Řešení problémů

| Příznak | Pravděpodobná příčina | Postup |
|---------|--------------|--------|
| Kint nepostupuje | Žádný nárůst alespoň 0,3 °C při nenasyceném výkonu | Na několik hodin snižte požadovanou hodnotu o 1–2 °C a pak ji vraťte zpět |
| Překmit po každém náběhu | Doba ohřevu je pro topné těleso příliš krátká | Zvyšte dobu ohřevu a poté restartujte relaci |
| Pomalý náběh, bez překmitu | Doba ohřevu je příliš dlouhá | Snižte dobu ohřevu a poté restartujte relaci |
| Místnost je trvale pod nebo nad požadovanou hodnotou | Kext ještě není naučen, nebo se změnily ztráty | Nechte relaci doběhnout nebo zapněte průběžné učení Kext |
| Učení vůbec nepostupuje | Topení trvale na 100 % (extrémní mráz) | Počkejte na mírnější počasí |

### Soubor s perzistencí

**Umístění**: `.storage/versatile_thermostat.auto_tpi.<unique_id>`

Tento soubor obsahuje stav učení a obnoví se při restartu Home Assistant. Dokud není zaznamenán žádný cyklus učení, použijí se nakonfigurované koeficienty. Mimo učební relaci je referencí konfigurace: koeficient změněný v konfiguraci (možnosti nebo služba `set_tpi_parameters`) nahradí uložený.

Stav uložený dřívější metodou učení vyvolá opravu, která žádá o novou relaci. Tato relace, spuštěná s resetem i bez něj, začíná znovu od Kint 0,6 s vynulovanými počítadly: dříve naučené koeficienty mohou být příliš nízké.
