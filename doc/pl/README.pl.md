<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../custom_components/pool_cover/brand/dark_logo.png">
    <img src="../../custom_components/pool_cover/brand/logo.png" alt="Pool Cover Detection" width="420">
  </picture>
</p>

# Pool Cover Detection
> <a href="https://elwinmage.github.io/elwintech/pl/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Część [**ElwinTech**](https://elwinmage.github.io/elwintech/pl/) — cały dom w Home Assistant, z animowanym widokiem 3D: budynek, woda, akwarium, konserwacja i infrastruktura.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/commits/main)
[![tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/tests.yaml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/tests.yaml)
[![hassfest](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hassfest.yaml?branch=main&style=flat-square&label=hassfest)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hassfest.yaml)
[![HACS](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hacs.yaml?branch=main&style=flat-square&label=HACS)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hacs.yaml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Dostępne języki:**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](../fr/README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](../es/README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](../de/README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](../pt/README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](../it/README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](../nl/README.nl.md)

Powiedz Home Assistantowi, czy plandeka basenu jest **rozwinięta na wodzie**, czy
**zwinięta i odstawiona** — wyłącznie na podstawie migawki z kamery, która i tak
już obserwuje basen.

Bez dodatkowego sprzętu, bez czujnika stykowego: decyzja zapada na podstawie koloru
powierzchni wody.

> Interfejs integracji jest dostępny po angielsku i francusku, interfejs karty — po angielsku. Nazwy encji i przycisków podano tu po angielsku, tak jak są wyświetlane.

<p align="center">
  <img src="../images/detection.webp" alt="Wymyślony kadr z plandeką na połowie basenu oraz widok detekcji integracji" width="860">
</p>

*Po lewej: wymyślony kadr, plandeka rozwinięta na połowie basenu. Po prawej:* Detection view *integracji — plandeka na magentowo, woda na zielono, odrzucone piksele na pomarańczowo.*

## Jak to działa

Każdy piksel powierzchni basenu jest klasyfikowany względem dwóch kolorów odniesienia
wyuczonych podczas kalibracji — odkrytej wody i plandeki — wyrażonych jako
centroidy na płaszczyźnie znormalizowanej chromatyczności:

```
r, g = R, G / (R + G + B)
```

Normalizacja względem całkowitej energii uniezależnia porównanie od ogólnej
ekspozycji kamery. Dzięki temu jedna para odniesień służy
zarówno w dzień, jak i dla nocnego kadru oświetlonego reflektorem: na basenie wzorcowym centroidy
wyuczone z kadru *dziennego* klasyfikują kadr *nocny* bez ani jednego wyniku
fałszywie dodatniego.

Uczenie się odniesień zamiast zaszywania wzoru w kodzie sprawia też, że
detektor nadaje się nie tylko do jednego basenu. Zmierzone na instalacji wzorcowej:

| para | odległość na płaszczyźnie (r, g) |
|---|---|
| woda ↔ niebieska plandeka bąbelkowa | 0,063 (dzień), 0,057 (noc) |
| woda ↔ czysta biel | 0,121 (dzień), 0,061 (noc) |

Biała roleta lamelowa leży dwa razy dalej od tej wody niż niebieska plandeka,
więc oddziela się co najmniej równie dobrze. Nic w kodzie nie zakłada
konkretnego koloru przykrycia.

Piksel oddalony o więcej niż `reject_distance` od *obu* centroidów nie należy do żadnej
z powierzchni: pływające liście, piana, odbicie jasnego nieba. Takie piksele
nie biorą udziału w głosowaniu, a strefa, w której zbiera się ich zbyt wiele, zostaje
uznana za nieużyteczną, zamiast być rozstrzygana na podstawie reszty. Piksele przepalone
— lustrzane odbicie reflektora na wodzie — albo nieoświetlone są
odrzucane jeszcze wcześniej.

### Głosuje tylko woda

Wcześniejsza wersja porównywała wodę z drugą strefą umieszczoną na
zwijarce, która niesie sygnał przeciwny. Zrezygnowano z tego: zwijarka
stoi na kółkach. Strefa, która może wyjechać z kadru, nie jest odniesieniem.

Głównym pozostałym zabezpieczeniem jest więc martwa strefa histerezy. Pozostawanie
w niej nie jest powodem, by w nieskończoność odpowiadać na podstawie starego pomiaru: po
kilku nierozstrzygalnych kadrach z rzędu `tracker.py` zgłasza stan nieznany, zamiast
zgadywać.

Strefę `cover_sample` nadal można umieścić na zwiniętej plandece, ale nigdy
nie głosuje — zasila jedynie kalibrację, i to tylko dopóki nie ma kadru z plandeką
rozwiniętą na wodzie.

### Kalibracja kliknięciem

Integracja ma być kalibrowana z karty Lovelace, a nie
z pliku JSON, więc silnik udostępnia już to, czego taka karta potrzebuje.

`learn_from_click(frame, point, config)` uczy się odniesienia z jednego
kliknięcia w plandekę, a kliknięcie niesie własną etykietę: trafienie wewnątrz
strefy wody oznacza, że plandeka jest rozwinięta na wodzie, trafienie poza nią — że
jest zwinięta. W tym drugim przypadku oba odniesienia są wyuczane razem —
odniesienie wody z całej strefy, dziesiątek tysięcy pikseli, a nie z
krążka. Nie ma pytania „jaki to stan?”, więc nie ma też błędnej odpowiedzi.

Kliknięcie nie jest kolorem. Krążek próbkowany wokół niego sprowadza się do mediany,
po czym etap przycinania usuwa piksele najdalsze od tej mediany, tak aby kliknięcie
blisko krawędzi nie pozwoliło paskowi tła wyznaczyć odniesienia ani rozdąć
wynikającego z niego promienia odrzucenia.

Wyuczony model jest następnie ponownie stosowany do kadru, z którego pochodzi — jedynego
kadru, dla którego znana jest odpowiedź. Model, który nie potrafi sklasyfikować własnego kadru
kalibracyjnego, wraca z `acceptable = False` i z przyczyną, zamiast zostać
zapisany i po cichu zawieść trzy dni później.

`explain(frame, point, config)` to ta sama pipeta użyta jako sonda: próbkowana
chromatyczność, odległość od każdego odniesienia, wynikowy werdykt. To właśnie
pozwala zdiagnozować źle działający czujnik, zamiast sprowadzać wszystko do prób
z progami.

`config.model` ma wartość `None` aż do pierwszego udanego kliknięcia, a `analyse` odpowiada wtedy
`not calibrated`, zamiast wymyślać stan.

Opisany niżej tryb pracy oparty na plikach pozostaje — do prac rozwojowych i do odtwarzania
zestawu zarchiwizowanych kadrów.

## Instalacja

Dodaj to repozytorium do HACS jako niestandardową integrację, zainstaluj ją, uruchom ponownie Home
Assistanta, a następnie **Ustawienia → Urządzenia oraz usługi → Dodaj integrację → Pool Cover
Detection** i wybierz kamerę, która widzi basen. Kartę udostępnia sama
integracja, więc nie trzeba ręcznie dodawać żadnego zasobu.

Każda obserwowana kamera otrzymuje siedem encji:

| encja | co to jest |
|---|---|
| `binary_sensor` *Cover deployed* | włączony, gdy plandeka leży na wodzie, `unknown`, dopóki nie ma rozstrzygnięcia |
| `sensor` *Cover score* | udział powierzchni basenu odpowiadający kolorowi plandeki |
| `sensor` *Cover type* | które przykrycie leży na wodzie — `shutter`, `bubble`, `winter` lub `other` — puste, gdy basen jest otwarty |
| `sensor` *Detection reason* | dlaczego ostatni kadr został rozstrzygnięty albo dlaczego nie |
| `number` *Colour tolerance* | dopuszczalna odległość od koloru odniesienia |
| `camera` *Analysed frame* | kadr, na którym pracował detektor, nocą oświetlony reflektorem |
| `camera` *Detection view* | ten sam kadr z pokolorowanymi sklasyfikowanymi pikselami |

Pierwszy pomiar jest wykonywany, gdy Home Assistant zakończy uruchamianie,
a nie w trakcie konfigurowania wpisu. Kamery często same jeszcze się wtedy
uruchamiają, a do utworzenia encji nie jest potrzebny żaden kadr — powolna kamera sprawia więc, że
czujniki zgłaszają, iż jeszcze nie wiedzą, zamiast powodować błąd wpisu
i ponawianie próby. Tolerancję koloru można przez cały ten czas zmieniać,
bo jest ustawieniem, a nie odczytem.

## Konfiguracja z karty

Dodaj kartę **Pool Cover** do dashboardu i wybierz basen. Ma cztery
tryby, a dwa pierwsze to cała konfiguracja:

1. **Pool area** — kliknij narożniki wody, a potem zamknij kształt. Trzymaj się
   wyraźnie wewnątrz basenu, z dala od obrzeża i od pasa, w którym odbija się
   niebo: stamtąd biorą się wyniki fałszywie dodatnie.
2. **Reference colour** — kliknij plandekę. Kliknięcie *wewnątrz* obszaru basenu
   oznacza, że jest rozwinięta na wodzie; kliknięcie *poza nim* — że jest zwinięta,
   a odkryta woda jest wtedy jednocześnie wyuczana z całej strefy.
   Kliknięcie niesie własną etykietę, więc nie trzeba deklarować żadnego stanu i nie ma
   w czym się pomylić. Kolor próbkowany poza wodą jest przyjmowany, ale oznaczany jako
   tymczasowy: zwinięta plandeka nie jest oświetlona tak jak rozłożona.
3. **View** — analizowany kadr, plandeka na magentowo, woda na zielono, odrzucone
   piksele na pomarańczowo. Źle ustawioną strefę widać od razu.
4. **Probe** — kliknij w dowolnym miejscu, aby odczytać odległość tego punktu od każdego
   odniesienia i wynikowy werdykt. To właśnie pozwala zdiagnozować źle działający
   czujnik, zamiast sprowadzać wszystko do prób.

Suwak **tolerancji** to luz, na jaki pozwala detektor: jak daleko od koloru
odniesienia może leżeć piksel, by nadal liczyć się jako ta powierzchnia. Za ciasno —
i wszystko trafia do „odrzuconych”, a kadr zostaje uznany za nieużyteczny; za luźno —
i obce kolory, szare niebo na wodzie czy mokre liście, są liczone jako jedna
z dwóch powierzchni. Karta sprawdza każdy nowy model na kadrze, z którego został
wyuczony, więc odniesienie, które nie potrafi sklasyfikować własnego kadru kalibracyjnego, jest
zgłaszane, zamiast zostać po cichu zapisane.

### Kadry nocne

Jeśli kamera ma reflektor, wskaż jego encję integracji: nocą jest on
włączany, pierwszy kadr jest odrzucany, dopóki ekspozycja się nie ustabilizuje,
drugi zostaje zachowany, a światło gaśnie — także wtedy, gdy przechwycenie się nie powiedzie.
Plandeka prawie nigdy nie rusza się nocą, więc nocny interwał wynosi domyślnie pół godziny
zamiast pięciu minut stosowanych w dzień.

Karta nigdy nie pokazuje obrazu na żywo, który po zmroku jest ciemnym obrazem, w który nie
da się kliknąć. Zamiast tego pokazuje **analizowany kadr** — ten oświetlony. Nad trybami znajdują się dwa
przyciski. *Measure now* przechwytuje kadr, analizuje go i
aktualizuje stan — po zmroku reflektor włącza się sam. *Measure with
light* uruchamia sekwencję z reflektorem na żądanie, nawet w biały dzień. Oba liczą się
jako pomiary, więc kilka kliknięć wystarczy, by ręcznie potwierdzić stan,
zamiast czekać na kolejny zaplanowany cykl.

Gdy karta zostanie otwarta po zmroku przy skonfigurowanym reflektorze i bez żadnego
kadru, sama przechwytuje oświetlony kadr, jeden raz, tak aby od razu było coś użytecznego do
obrysowania i klikania.

Każdy błąd wraca z kodem i jednym zdaniem: martwa kamera to mówi, brakująca
strefa każe najpierw ją narysować, nieaktualna karta mówi, że basenu już nie ma.
Nic nie pojawia się jako „Unknown error”. Komunikat można zaznaczyć i ma on
przycisk **Copy**, więc może trafić prosto do zgłoszenia błędu; na dashboardzie
serwowanym po zwykłym http, gdzie API schowka jest niedostępne, przycisk zamiast tego
zaznacza tekst.

Zapis z karty — obszar, kolor, tolerancja — jest stosowany w miejscu,
bez przeładowywania integracji. Przeładowanie odbudowałoby
koordynator, wyrzuciłoby kadr, na którym właśnie pracujesz, i ponownie włączyłoby reflektor
w następnym cyklu, raz na każde zapisane kliknięcie.

## Samouczek: jeden basen, dwa przykrycia

Basen zamykany na dwa sposoby: białą roletą lamelową na zwijaczu oraz, w
sezonie, niebieską plandeką bąbelkową na wodzie. Trzy zdjęcia to wymyślone
sceny tego samego basenu w jego trzech stanach:

| otwarta woda | roleta zamknięta | plandeka bąbelkowa |
|---|---|---|
| <img src="../images/tutorial/photo_open.webp" alt="Otwarty basen, roleta zwinięta" width="280"> | <img src="../images/tutorial/photo_shutter.webp" alt="Basen pod białą roletą" width="280"> | <img src="../images/tutorial/photo_bubble.webp" alt="Basen pod niebieską plandeką bąbelkową" width="280"> |

Każdy zrzut ekranu poniżej to prawdziwa karta uruchomiona na tych zdjęciach, z
prawdziwym detektorem w tle: stany, wyniki i komunikaty to to, co oblicza
integracja. `tools/tutorial_shots.py` generuje je ponownie.

### 1. Obrysować wodę

*Measure now* daje karcie obraz do klikania. W trybie *Pool area* kliknij
narożniki wody — tu sześć punktów, z dala od obrzeża — a potem *Close the
area*.

<p align="center"><img src="../images/tutorial/01_pool_area.webp" alt="Obrys wody w trybie Pool area" width="560"></p>

### 2. Kliknąć zwiniętą roletę

W trybie *Reference colour* wybierz **Slatted shutter** w *Cover clicked*, a
następnie kliknij roletę zwiniętą na zwijaczu, poza obszarem. Jedno kliknięcie
uczy dwóch kolorów: rolety, z koła wokół kliknięcia, i czystej wody, z całego
obszaru. Kolor rolety zostaje oznaczony jako tymczasowy — zwinięta jest inaczej
oświetlona niż rozłożona — ale basen już czyta się jako *Stored*.

<p align="center"><img src="../images/tutorial/02_colour_stored.webp" alt="Kliknięcie zwiniętej rolety" width="560"></p>

### 3. Kliknąć roletę na wodzie

Gdy roleta jest zamknięta, kliknij ją ponownie, tym razem wewnątrz obszaru,
nadal jako *Slatted shutter*. To ta referencja się liczy: wyuczona na całym
obszarze, oświetlona tak, jak zobaczy ją detektor. Basen czyta się jako
*Deployed — Slatted shutter*, 100 %.

<p align="center"><img src="../images/tutorial/03_colour_shutter.webp" alt="Kliknięcie zamkniętej rolety na wodzie" width="560"></p>

### 4. Przykrycie nigdy nie wyuczone

Na wodę trafia plandeka bąbelkowa. Jej głęboki błękit to ani woda, ani biała
roleta: 73 % obszaru nie pasuje do żadnej referencji, a karta odpowiada
*Unknown* zamiast zgadywać. W trybie *View* odrzucone piksele wychodzą matowym
pomarańczem na ciemnym błękicie; *Detection reason* podaje odległości.

<p align="center"><img src="../images/tutorial/04_bubble_unknown.webp" alt="Niewyuczona plandeka bąbelkowa czyta się jako Unknown" width="560"></p>

### 5. Nauczyć plandekę bąbelkową

Wróć do *Reference colour*, wybierz **Bubble cover** i kliknij ją na wodzie.
Dołącza jako drugi rodzaj przykrycia: *1 water, 2 slatted shutter, 1 bubble
cover*. Kolor zbyt bliski referencjom innego rodzaju, by dało się go od nich
odróżnić, zostaje odrzucony, z podaniem powodu, zamiast zapisany.

<p align="center"><img src="../images/tutorial/05_colour_bubble.webp" alt="Plandeka bąbelkowa wyuczona jako drugi rodzaj" width="560"></p>

### 6. Sprawdzić trzy stany

W trybie *View* piksele przykrycia są magentowe, a piksele wody zielone. Każdy
piksel przykrycia głosuje też na rodzaj najbliższej referencji, a większość
nazywa przykrycie:

| otwarta woda | roleta | plandeka bąbelkowa |
|---|---|---|
| <img src="../images/tutorial/06_view_open.webp" alt="Otwarty basen: Stored" width="280"> | <img src="../images/tutorial/06_view_shutter.webp" alt="Roleta: Deployed, Slatted shutter" width="280"> | <img src="../images/tutorial/06_view_bubble.webp" alt="Plandeka: Deployed, Bubble cover" width="280"> |
| *Stored*, 20 % | *Deployed — Slatted shutter*, 100 % | *Deployed — Bubble cover*, 81 % |

Rodzaj publikują `sensor` *Cover type* i atrybut `cover_type` binary sensora,
oba puste, gdy basen jest otwarty. Widok domu
[ElwinTech](https://elwinmage.github.io/elwintech/pl/) odczytuje go, by
narysować nad basenem właściwe przykrycie.

### 7. Sondować to, co budzi wątpliwości

Przy otwartym basenie głęboka część pokazuje magentowe plamy. *Probe* mówi,
dlaczego: ta ciemna woda leży 0,048 od referencji plandeki bąbelkowej i 0,073
od referencji wody. Przy 20 % obszaru basen nadal czyta się jako *Stored* —
dolny próg to 35 % — ale to margines, którego trzeba pilnować. Jeśli się
kurczy, odsuń obrys od głębokiej części albo kliknij ponownie zwinięte
przykrycie na obrazie otwartego basenu zrobionym w tym świetle: dodaje to
referencję wody.

<p align="center"><img src="../images/tutorial/07_probe_deep_end.webp" alt="Sonda na ciemnej wodzie w głębokiej części" width="560"></p>

### 8. Zbierać referencje także nocą

Wszystko powyżej to światło dzienne. Po zmroku reflektor kamery oświetla
basen, a kolory zmieniają się razem z nim: reflektor rzadko świeci neutralną
bielą, woda przyjmuje jego odcień, biała roleta przybiera kolor lampy, a
plandeka bąbelkowa w świetle reflektora to nie ta sama plandeka co w słońcu.
Przesuwają się też odległości między referencjami. Na basenie z jednym
przykryciem referencje dzienne sprawdzały się nocą; przy dwóch przykryciach do
rozróżnienia nic tego nie gwarantuje.

Dlatego naucz każdy stan jeszcze raz nocą, tymi samymi kliknięciami:

1. basen otwarty, przykrycie zwinięte: *Measure with light* — albo po prostu
   otwórz kartę po zmroku, sama zrobi oświetlony obraz — a potem w *Reference
   colour* kliknij zwinięte przykrycie z jego rodzajem. Razem z nim uczy się
   nocna referencja wody;
2. każde przykrycie na wodzie: *Measure with light*, potem kliknij je na wodzie
   z jego rodzajem.

Dla basenu powyżej to sześć kliknięć w sumie, trzy za dnia i trzy nocą, oraz
model rozpoznający każdy stan w obu oświetleniach. Sprawdź wynik w trybie
*View* na oświetlonym obrazie i użyj *Probe* na tym, co zostaje pomarańczowe.

## Prace rozwojowe

Hooki niosą własne zależności, więc zwykłe `git commit` działa na
świeżym klonie bez ręcznego instalowania czegokolwiek:

```bash
pip install pre-commit && pre-commit install
```

Hooki uruchamiają ruff (sprawdzanie i formatowanie) oraz pełny zestaw testów. Pokrycie jest
skonfigurowane w `pyproject.toml`, a przebieg **kończy się błędem poniżej 100 %**; raporty
trafiają do `reports/` (`coverage.xml` i `htmlcov/`), ignorowanego przez gita.

```bash
pytest                       # testy i pokrycie
pre-commit run --all-files   # wszystko, co uruchamia CI
```

Rewizje hooków nie są przypinane ręcznie: cotygodniowy workflow `pre-commit autoupdate`
otwiera pull request z aktualizacjami, a dependabot robi to samo dla
akcji GitHuba i wymagań pip.

### Workflowy

| workflow | co robi |
|---|---|
| `tests.yaml` | pytest na Pythonie 3.13 i 3.14, pokrycie wysyłane jako artefakt |
| `lint.yaml` | wszystkie hooki pre-commit, na całym drzewie |
| `hassfest.yaml` | walidacja manifestu Home Assistanta |
| `hacs.yaml` | walidacja HACS |
| `release.yaml` | uruchamiany ręcznie: przypina wersję, tworzy tag, dołącza `pool_cover.zip` |
| `pre-commit-autoupdate.yaml` | cotygodniowa aktualizacja hooków, jako pull request |

Wydanie wersji polega na uruchomieniu workflowu **Release** z zakładki Actions z
numerem wersji jako danymi wejściowymi. Odrzuca on numer źle sformułowany lub już otagowany,
zapisuje wersję w `manifest.json`, commituje to, a następnie publikuje wydanie
GitHuba z wygenerowanymi notatkami i paczką, którą pobiera HACS. W tym repozytorium nie ma
pliku CHANGELOG, więc te wygenerowane notatki pełnią rolę dziennika zmian.

Tag `vX.Y.Z` tworzy samo wydanie, przez API GitHuba,
zamiast wypychać go jako ref: reguła dotycząca tagów blokuje push, pozostawiając
otwartą drogę przez API. Sam commit jest natomiast wypychany do gałęzi, z której
uruchomiono workflow, więc chroniona gałąź musi pozwalać botowi
`github-actions` na zapis.

### Ikony

Obrazy marki znajdują się w `custom_components/pool_cover/brand/` i są dostarczane
razem z integracją: od Home Assistanta 2026.3 niestandardowa integracja serwuje
własne, a lokalne obrazy mają pierwszeństwo przed CDN-em marek, więc nie trzeba składać żadnego pull
requesta do home-assistant/brands.

| plik | rozmiar |
|---|---|
| `icon.png` | 256 × 256 |
| `icon@2x.png` | 512 × 512 |
| `logo.png` | 512 × 256 |
| `logo@2x.png` | 1024 × 512 |
| `dark_logo.png`, `dark_logo@2x.png` | ten sam znak słowny, rozjaśniony na ciemne tła |

Aby wygenerować je ponownie:

```bash
python3 tools/make_brand_icons.py custom_components/pool_cover/brand
```

Rysunek jest zbudowany z prymitywów — basen widziany z góry, w połowie odkryta woda,
a w połowie pod plandeką bąbelkową, czyli dokładnie to rozróżnienie, które integracja
zgłasza. Kolory i proporcje to stałe na początku skryptu, więc inna
paleta to zmiana jednej linii. Nic nie zostało zaczerpnięte z logo
strony trzeciej.
