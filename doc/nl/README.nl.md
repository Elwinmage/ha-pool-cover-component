<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../custom_components/pool_cover/brand/dark_logo.png">
    <img src="../../custom_components/pool_cover/brand/logo.png" alt="Pool Cover Detection" width="420">
  </picture>
</p>

# Pool Cover Detection
> <a href="https://elwinmage.github.io/elwintech/nl/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Onderdeel van [**ElwinTech**](https://elwinmage.github.io/elwintech/nl/) — het hele huis in Home Assistant, met zijn geanimeerde 3D-weergave: gebouw, water, aquarium, onderhoud en infrastructuur.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/commits/main)
[![tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/tests.yaml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/tests.yaml)
[![hassfest](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hassfest.yaml?branch=main&style=flat-square&label=hassfest)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hassfest.yaml)
[![HACS](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hacs.yaml?branch=main&style=flat-square&label=HACS)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hacs.yaml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Beschikbare talen:**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](../fr/README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](../es/README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](../de/README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](../pl/README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](../pt/README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](../it/README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](README.nl.md)

Vertel Home Assistant of het zwembadzeil **over het water uitgerold** of
**opgeborgen** is, met niets anders dan een momentopname van een camera die het
zwembad toch al in de gaten houdt.

Geen extra hardware, geen contactsensor: de beslissing wordt genomen op de kleur van het
wateroppervlak.

> De interface van de integratie bestaat in het Engels en het Frans, die van de kaart in het Engels. De namen van entiteiten en knoppen staan hier in het Engels, zoals ze worden weergegeven.

<p align="center">
  <img src="../images/detection.webp" alt="Een verzonnen beeld met het zeil over de helft van het bad, en de detectieweergave van de integratie" width="860">
</p>

*Links: een verzonnen beeld, het zeil uitgerold over de helft van het bad. Rechts: de* Detection view *van de integratie — zeil in magenta, water in groen, afgewezen pixels in oranje.*

## Hoe het werkt

Elke pixel van het wateroppervlak wordt ingedeeld ten opzichte van twee referentiekleuren
die tijdens de kalibratie zijn geleerd — het open water en het zeil — uitgedrukt als
zwaartepunten in het genormaliseerde chromaticiteitsvlak:

```
r, g = R, G / (R + G + B)
```

Normaliseren op de totale energie maakt de vergelijking ongevoelig voor de algemene
belichting van de camera. Daardoor kan één paar referenties zowel
overdag dienen als voor een nachtbeeld onder de schijnwerper: op het referentiezwembad delen zwaartepunten
die op een *dagbeeld* zijn geleerd een *nachtbeeld* in zonder één enkele vals-positieve
uitkomst.

De referenties leren in plaats van een formule vast in de code te zetten is ook wat
de detector bruikbaar maakt voor meer dan één zwembad. Gemeten op de referentie-installatie:

| paar | afstand in het (r, g)-vlak |
|---|---|
| water ↔ blauw noppenzeil | 0,063 (dag), 0,057 (nacht) |
| water ↔ zuiver wit | 0,121 (dag), 0,061 (nacht) |

Een wit lamellendek ligt twee keer zo ver van dat water als het blauwe zeil,
en is dus minstens even goed te onderscheiden. Niets in de code gaat uit van een
bepaalde kleur van de afdekking.

Een pixel die verder dan `reject_distance` van *beide* zwaartepunten ligt, hoort bij geen van beide
oppervlakken: drijvende bladeren, schuim, de weerspiegeling van een heldere hemel. Die
tellen niet mee in de stemming, en een zone waarin er te veel van voorkomen wordt
onbruikbaar verklaard in plaats van op de rest te worden beslist. Pixels die uitgebrand
zijn — de spiegelende reflectie van de schijnwerper op het water — of onbelicht, worden
al eerder weggelaten.

### Alleen het water stemt

Een eerdere versie controleerde het water aan de hand van een tweede zone op de
oprolas, die het tegenovergestelde signaal draagt. Dat is geschrapt: de oprolas
staat op wielen. Een zone die uit beeld kan rijden is geen referentie.

De dode band van de hysterese is daarom de belangrijkste overgebleven beveiliging. Daarin
blijven is geen reden om eindeloos te blijven antwoorden op basis van een oude meting: na
een paar onbeslisbare beelden op rij meldt `tracker.py` onbekend in plaats van te
gokken.

Een zone `cover_sample` mag nog steeds op het opgeborgen zeil worden gelegd, maar ze stemt
nooit — ze voedt alleen de kalibratie, en alleen zolang er geen beeld beschikbaar is van het zeil
dat over het water is uitgerold.

### Kalibreren met een klik

De integratie is bedoeld om vanaf een Lovelace-kaart te worden gekalibreerd en niet
vanuit een JSON-bestand; de motor biedt dus al wat zo'n kaart nodig heeft.

`learn_from_click(frame, point, config)` leert een referentie uit één
klik op het zeil, en de klik draagt zijn eigen label: valt hij binnen een
waterzone, dan is het zeil over het water uitgerold; valt hij erbuiten, dan is het
opgeborgen. In dat tweede geval worden beide referenties samen geleerd — die
van het water uit de hele zone, tienduizenden pixels, in plaats van uit een
schijfje. Er is geen vraag «welke toestand is dit?» te beantwoorden, dus ook geen fout antwoord.

Een klik is geen kleur. Het schijfje dat eromheen wordt bemonsterd, wordt teruggebracht tot een mediaan,
waarna een snoeistap de pixels verwijdert die het verst van die mediaan liggen, zodat een klik
vlak bij een rand niet toelaat dat een strook achtergrond een referentie bepaalt of
de afwijsstraal die eruit volgt opblaast.

Het geleerde model wordt daarna opnieuw toegepast op het beeld waar het vandaan komt — het enige
beeld waarvan het antwoord bekend is. Een model dat zijn eigen kalibratiebeeld niet kan
indelen, komt terug met `acceptable = False` en de reden, in plaats van te worden
opgeslagen en drie dagen later stilletjes te falen.

`explain(frame, point, config)` is dezelfde pipet, gebruikt als sonde: bemonsterde
chromaticiteit, afstand tot elke referentie, het resulterende oordeel. Dat
maakt een sensor die zich misdraagt diagnosticeerbaar, in plaats van dat alles neerkomt op uitproberen van
drempelwaarden.

`config.model` is `None` tot de eerste geslaagde klik, en `analyse` antwoordt dan
`not calibrated` in plaats van een toestand te verzinnen.

De werkwijze op basis van bestanden die verderop wordt beschreven blijft bestaan, voor ontwikkeling en om een
reeks gearchiveerde beelden opnieuw af te spelen.

## Installatie

Voeg deze repository toe aan HACS als aangepaste integratie, installeer ze, herstart Home
Assistant, ga dan naar **Instellingen → Apparaten en diensten → Integratie toevoegen → Pool Cover
Detection** en kies de camera die het zwembad ziet. De kaart wordt door de
integratie zelf aangeboden, dus je hoeft geen resource met de hand toe te voegen.

Elke bewaakte camera krijgt zeven entiteiten:

| entiteit | wat het is |
|---|---|
| `binary_sensor` *Cover deployed* | aan wanneer het zeil op het water ligt, `unknown` zolang er niet beslist is |
| `sensor` *Cover score* | deel van het wateroppervlak dat overeenkomt met de kleur van het zeil |
| `sensor` *Cover type* | welke afdekking op het water ligt — `shutter`, `bubble`, `winter` of `other` — leeg zolang het bad open is |
| `sensor` *Detection reason* | waarom het laatste beeld is beslist, of waarom niet |
| `number` *Colour tolerance* | de aanvaarde afstand tot een referentiekleur |
| `camera` *Analysed frame* | het beeld waarop de detector heeft gewerkt, 's nachts verlicht door de schijnwerper |
| `camera` *Detection view* | hetzelfde beeld met de ingedeelde pixels ingekleurd |

De eerste meting gebeurt wanneer Home Assistant klaar is met opstarten,
niet terwijl de configuratie wordt ingesteld. Camera's zijn op dat moment vaak zelf nog aan het
opstarten, en er is geen beeld nodig om de entiteiten aan te maken — een trage camera laat
de sensoren dus melden dat ze het nog niet weten, in plaats van de configuratie te laten mislukken
en opnieuw te laten proberen. De kleurtolerantie blijft al die tijd aanpasbaar,
omdat het een instelling is en geen meetwaarde.

## Instellen vanaf de kaart

Voeg de kaart **Pool Cover** toe aan een dashboard en kies het zwembad. Ze heeft vier
modi, en de eerste twee vormen de volledige configuratie:

1. **Pool area** — klik op de hoeken van het water en sluit dan de vorm. Blijf
   ruim binnen het bad, weg van de boordsteen en van de strook waarin de hemel
   weerspiegelt: daar komen de vals-positieven vandaan.
2. **Reference colour** — klik op het zeil. Doe je dat *binnen* het zwembadgebied,
   dan is het over het water uitgerold; doe je dat *erbuiten*, dan is het opgeborgen,
   en wordt het open water tegelijk uit de hele zone geleerd. De
   klik draagt zijn eigen label, dus er valt geen toestand op te geven en niets
   fout te doen. Een kleur die buiten het water is bemonsterd wordt aanvaard maar als
   voorlopig gemarkeerd: een opgerold zeil wordt niet belicht zoals een uitgerold zeil.
3. **View** — het geanalyseerde beeld, zeil in magenta, water in groen, afgewezen
   pixels in oranje. Een verkeerd geplaatste zone valt meteen op.
4. **Probe** — klik ergens om de afstand van dat punt tot elke
   referentie en het resulterende oordeel af te lezen. Dat maakt een sensor die zich
   misdraagt diagnosticeerbaar, in plaats van dat alles op uitproberen neerkomt.

De schuifregelaar **tolerantie** is de speling die de detector toelaat: hoe ver een pixel van een
referentiekleur mag liggen en toch als dat oppervlak mag tellen. Te krap en
alles valt onder «afgewezen» en het beeld wordt onbruikbaar verklaard; te ruim
en vreemde kleuren — een grijze hemel op het water, natte bladeren — worden als een
van de twee oppervlakken geteld. De kaart controleert elk nieuw model op het beeld waaruit het is
geleerd, dus een referentie die haar eigen kalibratiebeeld niet kan indelen wordt
gemeld in plaats van stilletjes opgeslagen.

### Nachtbeelden

Heeft de camera een schijnwerper, geef de entiteit ervan dan op aan de integratie: 's nachts wordt hij
ingeschakeld, het eerste beeld wordt weggegooid terwijl de belichting zich instelt, het
tweede wordt bewaard, en het licht gaat weer uit — ook wanneer de opname mislukt.
Het zeil beweegt 's nachts vrijwel nooit, dus het nachtinterval is standaard een halfuur
in plaats van de vijf minuten die overdag gelden.

De kaart toont nooit de livestream, die na het donker een donker beeld is waarop je niet
kunt klikken. Ze toont in plaats daarvan het **geanalyseerde beeld** — het verlichte. Boven de modi staan twee
knoppen. *Measure now* neemt een beeld, analyseert het en
werkt de toestand bij — de schijnwerper gaat na het donker vanzelf aan. *Measure with
light* voert de schijnwerperreeks op verzoek uit, zelfs op klaarlichte dag. Beide tellen
als metingen, dus een paar klikken volstaan om een toestand met de hand te bevestigen
in plaats van op de volgende geplande cyclus te wachten.

Wordt de kaart na het donker geopend met een ingestelde schijnwerper en nog geen
beeld, dan neemt ze zelf één keer een verlicht beeld, zodat er meteen iets bruikbaars is om
te omlijnen en op te klikken.

Elke fout komt terug met een code en een zin: een dode camera zegt dat, een
ontbrekende zone vraagt om er eerst een te tekenen, een verouderde kaart zegt dat het zwembad weg is.
Niets verschijnt als «Unknown error». Het bericht is selecteerbaar en heeft een
knop **Copy**, zodat het rechtstreeks in een foutmelding kan; op een dashboard
via gewoon http, waar de klembord-API niet beschikbaar is, selecteert de knop in plaats daarvan
de tekst.

Opslaan vanaf de kaart — een gebied, een kleur, een tolerantie — wordt ter plaatse toegepast
in plaats van de integratie opnieuw te laden. Opnieuw laden zou de
coördinator opnieuw opbouwen, het beeld waarop je aan het werken bent weggooien en de schijnwerper
bij de volgende cyclus weer inschakelen, één keer per opgeslagen klik.

## Handleiding: één bad, twee afdekkingen

Een bad dat op twee manieren wordt afgesloten: een wit lamellenrolluik op zijn
oprolas, en in het seizoen een blauw noppenzeil op het water. De drie foto's
zijn verzonnen beelden van hetzelfde bad in zijn drie toestanden:

| open water | rolluik dicht | noppenzeil |
|---|---|---|
| <img src="../images/tutorial/photo_open.webp" alt="Het open bad, rolluik opgerold" width="280"> | <img src="../images/tutorial/photo_shutter.webp" alt="Het bad onder het witte rolluik" width="280"> | <img src="../images/tutorial/photo_bubble.webp" alt="Het bad onder het blauwe noppenzeil" width="280"> |

Elke schermafbeelding hieronder is de echte kaart, uitgevoerd op die foto's met
de echte detector erachter: toestanden, scores en meldingen zijn wat de
integratie berekent. `tools/tutorial_shots.py` maakt ze opnieuw.

### 1. Het water omlijnen

*Measure now* geeft de kaart een beeld om op te klikken. Klik in de modus *Pool
area* de hoeken van het water aan — hier zes punten, weg van de rand — en dan
*Close the area*.

<p align="center"><img src="../images/tutorial/01_pool_area.webp" alt="Het water omlijnen in de modus Pool area" width="560"></p>

### 2. Het opgeborgen rolluik aanklikken

Kies in de modus *Reference colour* **Slatted shutter** bij *Cover clicked* en
klik dan het opgerolde rolluik aan, buiten het gebied. Eén klik leert twee
kleuren: die van het rolluik, uit een schijf rond de klik, en die van het kale
water, uit het hele gebied. De kleur van het rolluik wordt als voorlopig
gemarkeerd — opgerold valt het licht er anders op dan plat — maar het bad leest
al *Stored*.

<p align="center"><img src="../images/tutorial/02_colour_stored.webp" alt="Klik op het opgerolde rolluik" width="560"></p>

### 3. Het rolluik op het water aanklikken

Zodra het rolluik dicht is, klikt u het opnieuw aan, nu binnen het gebied, nog
steeds als *Slatted shutter*. Dit is de referentie die telt: geleerd over het
hele gebied, belicht zoals de detector het zal zien. Het bad leest *Deployed —
Slatted shutter*, 100 %.

<p align="center"><img src="../images/tutorial/03_colour_shutter.webp" alt="Klik op het gesloten rolluik op het water" width="560"></p>

### 4. Een nooit geleerde afdekking

Het noppenzeil gaat erop. Het diepe blauw is noch het water noch het witte
rolluik: 73 % van het gebied past bij geen enkele referentie, en de kaart
antwoordt *Unknown* in plaats van te gokken. In de modus *View* verschijnen de
afgewezen pixels als dof oranje op het donkerblauw; *Detection reason* geeft de
afstanden.

<p align="center"><img src="../images/tutorial/04_bubble_unknown.webp" alt="Het nog niet geleerde noppenzeil leest Unknown" width="560"></p>

### 5. Het noppenzeil leren

Kies terug in *Reference colour* **Bubble cover** en klik het op het water aan.
Het komt erbij als tweede soort afdekking: *1 water, 2 slatted shutter, 1 bubble
cover*. Een kleur die te dicht bij de referenties van een andere soort ligt om
ervan te onderscheiden, wordt met de reden geweigerd in plaats van opgeslagen.

<p align="center"><img src="../images/tutorial/05_colour_bubble.webp" alt="Het noppenzeil geleerd als tweede soort" width="560"></p>

### 6. De drie toestanden controleren

In de modus *View* zijn afdekkingspixels magenta en waterpixels groen. Elke
afdekkingspixel stemt bovendien voor de soort van zijn dichtstbijzijnde
referentie, en de meerderheid geeft de afdekking haar naam:

| open water | rolluik | noppenzeil |
|---|---|---|
| <img src="../images/tutorial/06_view_open.webp" alt="Open bad: Stored" width="280"> | <img src="../images/tutorial/06_view_shutter.webp" alt="Rolluik: Deployed, Slatted shutter" width="280"> | <img src="../images/tutorial/06_view_bubble.webp" alt="Noppenzeil: Deployed, Bubble cover" width="280"> |
| *Stored*, 20 % | *Deployed — Slatted shutter*, 100 % | *Deployed — Bubble cover*, 81 % |

De soort wordt gepubliceerd door de `sensor` *Cover type* en door het attribuut
`cover_type` van de binary sensor, allebei leeg zolang het bad open is. De
huisweergave van [ElwinTech](https://elwinmage.github.io/elwintech/nl/) leest
het om de juiste afdekking over het bad te tekenen.

### 7. Twijfelachtige plekken sonderen

Bij het open bad toont het diepe deel magenta vlekken. *Probe* zegt waarom: dat
donkere water ligt op 0,048 van de referentie van het noppenzeil en op 0,073
van die van het water. Bij 20 % van het gebied leest het bad nog *Stored* — de
lage drempel ligt op 35 % — maar dat is de marge om in de gaten te houden.
Krimpt ze, houd de omlijning dan weg van het diepe deel, of klik de opgeborgen
afdekking opnieuw aan op een beeld van het open bad in dat licht: dat voegt een
waterreferentie toe.

<p align="center"><img src="../images/tutorial/07_probe_deep_end.webp" alt="Sonde op het donkere water van het diepe deel" width="560"></p>

### 8. Ook 's nachts referenties nemen

Al het bovenstaande is daglicht. Na zonsondergang belicht de schijnwerper van
de camera het bad, en de kleuren veranderen mee: een schijnwerper is zelden
neutraal wit, het water neemt zijn tint over, een wit rolluik krijgt de kleur
van de lamp, en een noppenzeil onder een spot is niet hetzelfde als in de zon.
Ook de afstanden tussen referenties verschuiven. Bij een bad met één afdekking
hielden daglichtreferenties 's nachts stand; met twee afdekkingen om uit elkaar
te houden is dat niet gegarandeerd.

Leer daarom elke toestand 's nachts nog een keer, met dezelfde klikken:

1. bad open, afdekking opgeborgen: *Measure with light* — of open de kaart
   gewoon na zonsondergang, dan neemt ze zelf een belicht beeld — en klik in
   *Reference colour* de opgeborgen afdekking aan met haar soort. Er wordt meteen
   een nachtelijke waterreferentie bij geleerd;
2. elke afdekking op het water: *Measure with light*, en klik ze dan op het
   water aan met haar soort.

Voor het bad hierboven zijn dat zes klikken in totaal, drie overdag en drie 's
nachts, en een model dat elke toestand in beide lichtomstandigheden herkent.
Controleer het resultaat in de modus *View* op een belicht beeld, en gebruik
*Probe* op wat oranje blijft.

## Ontwikkeling

De hooks brengen hun eigen afhankelijkheden mee, dus een gewone `git commit` werkt op een
verse kloon zonder iets met de hand te installeren:

```bash
pip install pre-commit && pre-commit install
```

De hooks draaien ruff (controle en opmaak) en de volledige testsuite. De dekking is
ingesteld in `pyproject.toml` en de run **faalt onder 100 %**; de rapporten
komen in `reports/` (`coverage.xml` en `htmlcov/`), dat door git wordt genegeerd.

```bash
pytest                       # de tests en de dekking
pre-commit run --all-files   # alles wat de CI draait
```

De revisies van de hooks worden niet met de hand vastgezet: een wekelijkse workflow `pre-commit autoupdate`
opent een pull request met de updates, en dependabot doet hetzelfde voor
de GitHub-actions en de pip-vereisten.

### Workflows

| workflow | wat het doet |
|---|---|
| `tests.yaml` | pytest op Python 3.13 en 3.14, dekking geüpload als artefact |
| `lint.yaml` | alle pre-commit-hooks, op de volledige boom |
| `hassfest.yaml` | validatie van het Home Assistant-manifest |
| `hacs.yaml` | HACS-validatie |
| `release.yaml` | met de hand gestart: zet de versie vast, maakt de tag, voegt `pool_cover.zip` toe |
| `pre-commit-autoupdate.yaml` | wekelijkse update van de hooks, als pull request |

Een versie uitbrengen komt neer op het starten van de workflow **Release** vanaf het tabblad Actions met het
versienummer als invoer. Hij weigert een slecht gevormd of al getagd nummer,
schrijft de versie in `manifest.json`, commit dat en publiceert dan een GitHub-
release met gegenereerde notities en het pakket dat HACS downloadt. Er is geen
CHANGELOG in deze repository, dus die gegenereerde notities dienen als wijzigingslogboek.

De tag `vX.Y.Z` wordt door de release zelf aangemaakt, via de GitHub-API,
in plaats van als ref te worden gepusht: een regel op de tags blokkeert de push en laat
de weg via de API open. De commit wordt daarentegen wel gepusht naar de branch waarop de
workflow is gestart; een beschermde branch moet de bot `github-actions` dus
toestaan erop te schrijven.

### Pictogrammen

De merkafbeeldingen staan in `custom_components/pool_cover/brand/` en reizen mee
met de integratie: sinds Home Assistant 2026.3 biedt een aangepaste integratie haar
eigen afbeeldingen aan, en lokale afbeeldingen gaan voor op de merken-CDN, dus er hoeft geen pull
request naar home-assistant/brands.

| bestand | grootte |
|---|---|
| `icon.png` | 256 × 256 |
| `icon@2x.png` | 512 × 512 |
| `logo.png` | 512 × 256 |
| `logo@2x.png` | 1024 × 512 |
| `dark_logo.png`, `dark_logo@2x.png` | hetzelfde woordmerk, lichter gemaakt voor donkere achtergronden |

Om ze opnieuw te genereren:

```bash
python3 tools/make_brand_icons.py custom_components/pool_cover/brand
```

De tekening is opgebouwd uit primitieven — een zwembad van bovenaf gezien, half open water
en half onder het noppenzeil, wat precies het onderscheid is dat de integratie
meldt. Kleuren en verhoudingen zijn constanten bovenaan het script, dus een
ander palet is een wijziging van één regel. Niets is overgenomen uit een logo
van derden.
