<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../custom_components/pool_cover/brand/dark_logo.png">
    <img src="../../custom_components/pool_cover/brand/logo.png" alt="Pool Cover Detection" width="420">
  </picture>
</p>

# Pool Cover Detection
> <a href="https://elwinmage.github.io/elwintech/de/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Teil von [**ElwinTech**](https://elwinmage.github.io/elwintech/de/) — das ganze Haus in Home Assistant, mit seiner animierten 3D-Ansicht: Gebäude, Wasser, Aquarium, Wartung und Infrastruktur.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/commits/main)
[![tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/tests.yaml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/tests.yaml)
[![hassfest](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hassfest.yaml?branch=main&style=flat-square&label=hassfest)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hassfest.yaml)
[![HACS](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hacs.yaml?branch=main&style=flat-square&label=HACS)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hacs.yaml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Verfügbare Sprachen:**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](../fr/README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](../es/README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](../pl/README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](../pt/README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](../it/README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](../nl/README.nl.md)

Sagen Sie Home Assistant, ob die Poolabdeckung **über dem Wasser ausgerollt** oder
**verstaut** ist — mit nichts weiter als einem Standbild einer Kamera, die den Pool ohnehin
schon im Blick hat.

Keine zusätzliche Hardware, kein Kontaktsensor: Entschieden wird anhand der Farbe der
Wasseroberfläche.

> Die Oberfläche der Integration gibt es auf Englisch und Französisch, die der Karte auf Englisch. Entitäts- und Schaltflächennamen stehen hier auf Englisch, so wie sie angezeigt werden.

<p align="center">
  <img src="../images/detection.webp" alt="Ein erfundenes Bild mit der Abdeckung über dem halben Becken und die Erkennungsansicht der Integration" width="860">
</p>

*Links: ein erfundenes Bild, die Abdeckung ist über das halbe Becken ausgerollt. Rechts: die* Detection view *der Integration — Abdeckung in Magenta, Wasser in Grün, verworfene Pixel in Orange.*

## Funktionsweise

Jeder Pixel der Beckenoberfläche wird gegen zwei Referenzfarben klassifiziert, die bei der
Kalibrierung gelernt werden — das blanke Wasser und die Abdeckung —, ausgedrückt als
Zentroide in der Ebene der normierten Chromatizität:

```
r, g = R, G / (R + G + B)
```

Die Normierung auf die Gesamtenergie macht den Vergleich unempfindlich gegenüber der
Gesamtbelichtung der Kamera. Deshalb kann ein einziges Referenzpaar sowohl für
Tageslicht als auch für ein nachts mit Scheinwerfer beleuchtetes Bild dienen: Am Referenzbecken klassifizieren
Zentroide, die aus einem *Tagbild* gelernt wurden, ein *Nachtbild* ganz ohne
Fehlalarm.

Die Referenzen zu lernen, statt eine Formel fest einzubauen, macht den Detektor außerdem
über ein einzelnes Becken hinaus brauchbar. Gemessen an der Referenzinstallation:

| Paar | Abstand in der (r, g)-Ebene |
|---|---|
| Wasser ↔ blaue Noppenfolie | 0,063 (Tag), 0,057 (Nacht) |
| Wasser ↔ reines Weiß | 0,121 (Tag), 0,061 (Nacht) |

Eine weiße Lamellenabdeckung liegt doppelt so weit von diesem Wasser entfernt wie die blaue
Folie, sie lässt sich also mindestens genauso gut trennen. Nichts im Code setzt eine
bestimmte Farbe der Abdeckung voraus.

Ein Pixel, der weiter als `reject_distance` von *beiden* Zentroiden entfernt ist, gehört zu keiner
der beiden Flächen: treibende Blätter, Schaum, die Spiegelung eines hellen Himmels. Diese werden
aus der Abstimmung herausgenommen, und ein Bereich, in dem sich zu viele davon häufen, wird
für unbrauchbar erklärt, statt anhand des Rests entschieden zu werden. Ausgebrannte Pixel
— die Spiegelung des Scheinwerfers auf dem Wasser — oder unbeleuchtete werden
schon vorher verworfen.

### Nur das Wasser stimmt ab

Eine frühere Version glich das Wasser mit einem zweiten Bereich auf der
Aufrollvorrichtung ab, die das entgegengesetzte Signal trägt. Das wurde gestrichen: Die Aufrollvorrichtung
steht auf Rädern. Ein Bereich, der aus dem Bild wandern kann, ist keine Referenz.

Das Totband der Hysterese ist damit die wichtigste verbleibende Absicherung. Darin zu verharren
ist kein Grund, ewig mit einer alten Messung zu antworten: Nach
einigen unentscheidbaren Bildern in Folge meldet `tracker.py` unbekannt, statt zu
raten.

Ein Bereich `cover_sample` kann weiterhin über die verstaute Abdeckung gelegt werden, er stimmt aber
nie ab — er speist nur die Kalibrierung, und auch das nur, bis ein Bild der über dem Wasser
ausgerollten Abdeckung vorliegt.

### Kalibrieren per Klick

Die Integration soll aus einer Lovelace-Karte heraus kalibriert werden und nicht
über eine JSON-Datei, daher stellt die Engine bereits bereit, was eine solche Karte braucht.

`learn_from_click(frame, point, config)` lernt eine Referenz aus einem einzigen
Klick auf die Abdeckung, und der Klick bringt sein eigenes Etikett mit: Landet er in einem
Wasserbereich, liegt die Abdeckung auf dem Wasser; landet er außerhalb, ist sie
verstaut. In diesem zweiten Fall werden beide Referenzen auf einmal gelernt — die des
Wassers aus dem ganzen Bereich, Zehntausende Pixel, statt aus einer
Scheibe. Keine Frage „Welcher Zustand ist das?“, die zu beantworten wäre, also keine falsche Antwort.

Ein Klick ist keine Farbe. Die um ihn herum abgetastete Scheibe wird auf einen Median reduziert,
dann entfernt ein Beschneidungsdurchgang die Pixel, die am weitesten von diesem Median entfernt sind, sodass ein Klick
nahe einer Kante weder einen Streifen Hintergrund eine Referenz bestimmen lassen noch
den daraus abgeleiteten Verwerfungsradius aufblähen kann.

Das gelernte Modell wird anschließend auf genau das Bild angewendet, aus dem es stammt — das einzige
Bild, dessen Antwort bekannt ist. Ein Modell, das sein eigenes Kalibrierungsbild nicht
klassifizieren kann, kommt mit `acceptable = False` und dem Grund zurück, statt
gespeichert zu werden und drei Tage später stillschweigend zu versagen.

`explain(frame, point, config)` ist dieselbe Pipette, als Sonde verwendet: abgetastete
Chromatizität, Abstand zu jeder Referenz, resultierendes Urteil. Das macht einen
Sensor, der sich falsch verhält, diagnostizierbar, statt dass man an Schwellen
herumraten muss.

`config.model` ist `None` bis zum ersten erfolgreichen Klick, und `analyse` antwortet dann mit
`not calibrated`, statt einen Zustand zu erfinden.

Der dateibasierte Ablauf weiter unten bleibt bestehen, für die Entwicklung und um einen
Satz archivierter Bilder erneut durchzuspielen.

## Installation

Fügen Sie dieses Repository in HACS als benutzerdefinierte Integration hinzu, installieren Sie sie, starten Sie Home
Assistant neu, dann **Einstellungen → Geräte & Dienste → Integration hinzufügen → Pool Cover
Detection**, und wählen Sie die Kamera, die den Pool sieht. Die Karte wird von der
Integration selbst ausgeliefert, es ist also keine Ressource von Hand hinzuzufügen.

Jede überwachte Kamera erhält sieben Entitäten:

| Entität | was sie ist |
|---|---|
| `binary_sensor` *Cover deployed* | an, wenn die Abdeckung über dem Wasser liegt, `unknown`, solange unentschieden |
| `sensor` *Cover score* | Anteil der Beckenoberfläche, der zur Farbe der Abdeckung passt |
| `sensor` *Cover type* | welche Abdeckung auf dem Wasser liegt — `shutter`, `bubble`, `winter` oder `other` — leer, solange das Becken offen ist |
| `sensor` *Detection reason* | warum das letzte Bild entschieden wurde, oder warum nicht |
| `number` *Colour tolerance* | der akzeptierte Abstand zu einer Referenzfarbe |
| `camera` *Analysed frame* | das Bild, mit dem der Detektor gearbeitet hat, nachts vom Scheinwerfer beleuchtet |
| `camera` *Detection view* | dasselbe Bild mit eingefärbten klassifizierten Pixeln |

Die erste Messung erfolgt, sobald Home Assistant fertig gestartet ist,
nicht während der Eintrag eingerichtet wird. Kameras fahren zu diesem Zeitpunkt oft noch
hoch, und zum Anlegen der Entitäten wird kein Bild gebraucht — eine langsame Kamera lässt die
Sensoren also melden, dass sie es noch nicht wissen, statt den Eintrag scheitern zu lassen
und in die Wiederholung zu schicken. Die Farbtoleranz bleibt die ganze Zeit über einstellbar,
da sie eine Einstellung und kein Messwert ist.

## Einrichtung über die Karte

Fügen Sie die Karte **Pool Cover** einem Dashboard hinzu und wählen Sie den Pool. Sie hat vier
Modi, und die ersten beiden sind die gesamte Einrichtung:

1. **Pool area** — klicken Sie die Ecken des Wassers an und schließen Sie dann die Form. Bleiben Sie
   deutlich innerhalb des Beckens, weg vom Beckenrand und von dem Streifen, in dem sich der Himmel
   spiegelt: Dort entstehen die Fehlalarme.
2. **Reference colour** — klicken Sie auf die Abdeckung. Ein Klick *innerhalb* des Beckenbereichs
   bedeutet, dass sie auf dem Wasser liegt; ein Klick *außerhalb* bedeutet, dass sie verstaut ist,
   und das blanke Wasser wird zugleich aus dem ganzen Bereich gelernt. Der
   Klick bringt sein eigenes Etikett mit, es gibt also keinen Zustand anzugeben und nichts
   falsch zu machen. Eine außerhalb des Wassers abgetastete Farbe wird akzeptiert, aber als
   vorläufig markiert: Eine aufgerollte Abdeckung ist nicht so beleuchtet wie eine flach liegende.
3. **View** — das analysierte Bild, Abdeckung in Magenta, Wasser in Grün, verworfene
   Pixel in Orange. Ein falsch platzierter Bereich fällt sofort auf.
4. **Probe** — klicken Sie irgendwohin, um den Abstand dieser Stelle zu jeder
   Referenz und das resultierende Urteil abzulesen. Das macht einen Sensor, der sich
   falsch verhält, diagnostizierbar, statt dass man raten muss.

Der **Toleranz**-Regler ist der Spielraum, den der Detektor zulässt: wie weit ein Pixel von einer
Referenzfarbe entfernt sein darf und trotzdem als diese Fläche zählt. Zu eng, und
alles fällt unter „verworfen“, und das Bild wird für unbrauchbar erklärt; zu weit,
und fremde Farben — ein grauer Himmel auf dem Wasser, nasse Blätter — werden als eine
der beiden Flächen gezählt. Die Karte prüft jedes neue Modell an dem Bild, aus dem es
gelernt wurde; eine Referenz, die ihr eigenes Kalibrierungsbild nicht klassifizieren kann, wird also
gemeldet, statt stillschweigend gespeichert zu werden.

### Nachtbilder

Hat die Kamera einen Scheinwerfer, geben Sie dessen Entität in der Integration an: Nachts wird er
eingeschaltet, das erste Bild wird verworfen, während sich die Belichtung einpendelt, das
zweite wird behalten, und das Licht geht wieder aus — auch wenn die Aufnahme fehlschlägt.
Die Abdeckung bewegt sich nachts fast nie, daher beträgt das Nachtintervall standardmäßig eine halbe
Stunde statt der fünf Minuten bei Tageslicht.

Die Karte zeigt nie den Livestream, der nach Einbruch der Dunkelheit ein dunkles Bild ist, das man
nicht anklicken kann. Sie zeigt stattdessen das **analysierte Bild** — das beleuchtete. Zwei
Schaltflächen sitzen über den Modi. *Measure now* nimmt ein Bild auf, analysiert es und
aktualisiert den Zustand — der Scheinwerfer geht bei Dunkelheit von selbst an. *Measure with
light* führt die Scheinwerfersequenz auf Wunsch aus, auch am helllichten Tag. Beide zählen
als Messungen, ein paar Klicks genügen also, um einen Zustand von Hand zu bestätigen,
statt auf den nächsten geplanten Zyklus zu warten.

Wird die Karte bei Dunkelheit geöffnet, mit eingerichtetem Scheinwerfer und noch ohne
Bild, nimmt sie von selbst ein beleuchtetes Bild auf, ein einziges Mal, damit sofort etwas Brauchbares zum
Umranden und Anklicken da ist.

Jeder Fehler kommt mit einem Code und einem Satz zurück: Eine tote Kamera sagt das, ein
fehlender Bereich fordert auf, zuerst einen zu zeichnen, eine veraltete Karte sagt, dass der Pool nicht mehr existiert.
Nichts erscheint als „Unknown error“. Die Meldung lässt sich markieren und trägt eine
Schaltfläche **Copy**, sodass sie direkt in ein Issue wandern kann; auf einem Dashboard
über reines http, wo die Zwischenablage-API nicht verfügbar ist, markiert die Schaltfläche stattdessen
den Text.

Speichern aus der Karte — ein Bereich, eine Farbe, eine Toleranz — wird an Ort und Stelle angewendet,
statt die Integration neu zu laden. Ein Neuladen würde den
Koordinator neu aufbauen, das Bild verwerfen, an dem gerade gearbeitet wird, und den Scheinwerfer
im nächsten Zyklus erneut auslösen, einmal je gespeichertem Klick.

## Tutorial: ein Becken, zwei Abdeckungen

Ein Becken, das auf zwei Arten geschlossen wird: mit einer weißen
Lamellenabdeckung auf ihrer Rolle und, in der Saison, mit einer blauen
Luftpolsterfolie auf dem Wasser. Die drei Fotos sind erfundene Szenen desselben
Beckens in seinen drei Zuständen:

| offenes Wasser | Lamellen geschlossen | Luftpolsterfolie |
|---|---|---|
| <img src="../images/tutorial/photo_open.webp" alt="Das offene Becken, Lamellen aufgerollt" width="280"> | <img src="../images/tutorial/photo_shutter.webp" alt="Das Becken unter der weißen Lamellenabdeckung" width="280"> | <img src="../images/tutorial/photo_bubble.webp" alt="Das Becken unter der blauen Luftpolsterfolie" width="280"> |

Jeder Screenshot unten ist die echte Karte, auf diesen Fotos ausgeführt, mit
dem echten Detektor dahinter: Zustände, Werte und Meldungen sind das, was die
Integration berechnet. `tools/tutorial_shots.py` erzeugt sie neu.

### 1. Das Wasser umranden

*Measure now* gibt der Karte ein Bild zum Anklicken. Im Modus *Pool area* die
Ecken des Wassers anklicken — hier sechs Punkte, mit Abstand zum Beckenrand —
dann *Close the area*.

<p align="center"><img src="../images/tutorial/01_pool_area.webp" alt="Umranden des Wassers im Modus Pool area" width="560"></p>

### 2. Die aufgerollte Abdeckung anklicken

Im Modus *Reference colour* unter *Cover clicked* **Slatted shutter** wählen,
dann die auf ihrer Rolle aufgewickelte Abdeckung anklicken, außerhalb der
Fläche. Ein Klick lernt zwei Farben: die der Lamellen, aus einer Scheibe um den
Klick, und die des freien Wassers, aus der ganzen Fläche. Die Farbe der
Lamellen wird als vorläufig markiert — aufgerollt ist sie anders beleuchtet als
flach — aber das Becken liest sich bereits als *Stored*.

<p align="center"><img src="../images/tutorial/02_colour_stored.webp" alt="Klick auf die aufgerollte Lamellenabdeckung" width="560"></p>

### 3. Die Abdeckung auf dem Wasser anklicken

Sobald die Lamellen geschlossen sind, erneut klicken, diesmal innerhalb der
Fläche, weiterhin als *Slatted shutter*. Das ist die Referenz, die zählt: über
die ganze Fläche gelernt, so beleuchtet, wie der Detektor sie sehen wird. Das
Becken liest sich als *Deployed — Slatted shutter*, 100 %.

<p align="center"><img src="../images/tutorial/03_colour_shutter.webp" alt="Klick auf die geschlossene Lamellenabdeckung" width="560"></p>

### 4. Eine nie gelernte Abdeckung

Die Luftpolsterfolie kommt aufs Wasser. Ihr tiefes Blau ist weder das Wasser
noch die weißen Lamellen: 73 % der Fläche passen zu keiner Referenz, und die
Karte antwortet *Unknown*, statt zu raten. Im Modus *View* erscheinen die
verworfenen Pixel als stumpfes Orange auf dem dunklen Blau; *Detection reason*
nennt die Abstände.

<p align="center"><img src="../images/tutorial/04_bubble_unknown.webp" alt="Die noch nicht gelernte Luftpolsterfolie liest sich als Unknown" width="560"></p>

### 5. Die Luftpolsterfolie lernen

Zurück in *Reference colour* **Bubble cover** wählen und sie auf dem Wasser
anklicken. Sie kommt als zweite Art von Abdeckung hinzu: *1 water, 2 slatted
shutter, 1 bubble cover*. Eine Farbe, die den Referenzen einer anderen Art zu
nahe ist, um sie zu unterscheiden, wird mit Begründung abgelehnt statt
gespeichert.

<p align="center"><img src="../images/tutorial/05_colour_bubble.webp" alt="Die Luftpolsterfolie als zweite Art gelernt" width="560"></p>

### 6. Die drei Zustände prüfen

Im Modus *View* sind Abdeckungspixel magenta und Wasserpixel grün. Jedes
Abdeckungspixel stimmt außerdem für die Art seiner nächsten Referenz, und die
Mehrheit benennt die Abdeckung:

| offenes Wasser | Lamellen | Luftpolsterfolie |
|---|---|---|
| <img src="../images/tutorial/06_view_open.webp" alt="Offenes Becken: Stored" width="280"> | <img src="../images/tutorial/06_view_shutter.webp" alt="Lamellen: Deployed, Slatted shutter" width="280"> | <img src="../images/tutorial/06_view_bubble.webp" alt="Luftpolsterfolie: Deployed, Bubble cover" width="280"> |
| *Stored*, 20 % | *Deployed — Slatted shutter*, 100 % | *Deployed — Bubble cover*, 81 % |

Die Art veröffentlichen der `sensor` *Cover type* und das Attribut
`cover_type` des Binary Sensors, beide leer, solange das Becken offen ist. Die
Hausansicht von [ElwinTech](https://elwinmage.github.io/elwintech/de/) liest
sie, um die richtige Abdeckung über das Becken zu zeichnen.

### 7. Zweifelhaftes sondieren

Im offenen Becken zeigt der tiefe Teil magentafarbene Flecken. *Probe* sagt,
warum: Dieses dunkle Wasser liegt 0,048 von der Referenz der Luftpolsterfolie
und 0,073 von der des Wassers entfernt. Bei 20 % der Fläche liest sich das
Becken noch als *Stored* — die untere Schwelle liegt bei 35 % —, aber das ist
die Marge, die man im Blick behalten sollte. Schrumpft sie, die Umrandung vom
tiefen Teil fernhalten oder die aufgerollte Abdeckung erneut auf einem Bild des
offenen Beckens in diesem Licht anklicken: Das fügt eine Wasserreferenz hinzu.

<p align="center"><img src="../images/tutorial/07_probe_deep_end.webp" alt="Sonde auf dem dunklen Wasser im tiefen Teil" width="560"></p>

### 8. Auch nachts Referenzen aufnehmen

Alles Obige ist Tageslicht. Nach Einbruch der Dunkelheit beleuchtet der
Scheinwerfer der Kamera das Becken, und die Farben ändern sich mit ihm: Ein
Scheinwerfer ist selten neutral weiß, das Wasser nimmt seinen Farbton an, weiße
Lamellen nehmen die Farbe der Lampe an, und eine Luftpolsterfolie im Spot ist
nicht dieselbe wie in der Sonne. Auch die Abstände zwischen den Referenzen
verschieben sich. Bei einem Becken mit nur einer Abdeckung hielten
Tagesreferenzen auch nachts; bei zwei zu unterscheidenden Abdeckungen ist das
nicht garantiert.

Deshalb jeden Zustand nachts noch einmal lernen, mit denselben Klicks:

1. Becken offen, Abdeckung aufgerollt: *Measure with light* — oder die Karte
   einfach nach Einbruch der Dunkelheit öffnen, sie nimmt dann selbst ein
   beleuchtetes Bild auf — und in *Reference colour* die aufgerollte Abdeckung
   mit ihrer Art anklicken. Eine Nacht-Wasserreferenz wird dabei mitgelernt;
2. jede Abdeckung auf dem Wasser: *Measure with light*, dann sie auf dem Wasser
   mit ihrer Art anklicken.

Für das Becken oben sind das insgesamt sechs Klicks, drei bei Tag und drei bei
Nacht, und ein Modell, das jeden Zustand in beiden Lichtverhältnissen erkennt.
Das Ergebnis im Modus *View* auf einem beleuchteten Bild prüfen und mit *Probe*
alles untersuchen, was orange bleibt.

## Entwicklung

Die Hooks bringen ihre eigenen Abhängigkeiten mit, ein schlichtes `git commit` funktioniert also auf
einem frischen Checkout, ohne dass etwas von Hand installiert wird:

```bash
pip install pre-commit && pre-commit install
```

Die Hooks führen ruff (Prüfung und Formatierung) und die gesamte Testsuite aus. Die Abdeckung ist
in `pyproject.toml` konfiguriert, und der Lauf **schlägt unter 100 % fehl**; die Berichte
landen in `reports/` (`coverage.xml` und `htmlcov/`), das von git ignoriert wird.

```bash
pytest                       # Tests und Abdeckung
pre-commit run --all-files   # alles, was die CI ausführt
```

Die Hook-Versionen werden nicht von Hand festgeschrieben: Ein wöchentlicher Workflow `pre-commit autoupdate`
eröffnet einen Pull Request mit den Aktualisierungen, und dependabot tut dasselbe für
die GitHub-Actions und die pip-Abhängigkeiten.

### Workflows

| Workflow | was er tut |
|---|---|
| `tests.yaml` | pytest unter Python 3.13 und 3.14, Abdeckung als Artefakt hochgeladen |
| `lint.yaml` | alle pre-commit-Hooks, über den ganzen Baum |
| `hassfest.yaml` | Validierung des Home-Assistant-Manifests |
| `hacs.yaml` | HACS-Validierung |
| `release.yaml` | von Hand gestartet: legt die Version fest, taggt sie, hängt `pool_cover.zip` an |
| `pre-commit-autoupdate.yaml` | wöchentliche Hook-Aktualisierung, als Pull Request |

Veröffentlichen heißt, den Workflow **Release** im Reiter Actions mit der
Versionsnummer als Eingabe zu starten. Er lehnt eine fehlerhafte oder bereits getaggte Nummer ab,
schreibt die Version in `manifest.json`, committet und veröffentlicht dann ein
GitHub-Release mit erzeugten Notes und dem Paket, das HACS herunterlädt. In diesem Repository gibt es
kein CHANGELOG, diese erzeugten Notes sind also das Changelog.

Das Tag `vX.Y.Z` wird vom Release selbst über die GitHub-API angelegt
und nicht als Ref gepusht: Eine Tag-Regel blockiert den Push und lässt den
API-Weg offen. Der Commit dagegen wird auf den Branch gepusht, von dem aus der
Workflow gestartet wurde; ein geschützter Branch muss also dem
Bot `github-actions` das Schreiben erlauben.

### Icons

Die Markenbilder liegen in `custom_components/pool_cover/brand/` und reisen mit der
Integration: Seit Home Assistant 2026.3 liefert eine benutzerdefinierte Integration ihre
eigenen aus, und lokale Bilder haben Vorrang vor dem Brands-CDN, es ist also kein Pull
Request an home-assistant/brands nötig.

| Datei | Größe |
|---|---|
| `icon.png` | 256 × 256 |
| `icon@2x.png` | 512 × 512 |
| `logo.png` | 512 × 256 |
| `logo@2x.png` | 1024 × 512 |
| `dark_logo.png`, `dark_logo@2x.png` | derselbe Schriftzug, aufgehellt für dunkle Hintergründe |

Neu erzeugen mit:

```bash
python3 tools/make_brand_icons.py custom_components/pool_cover/brand
```

Die Zeichnung ist aus Grundformen aufgebaut — ein Becken von oben, zur Hälfte offenes Wasser
und zur Hälfte unter der Noppenfolie, also genau die Unterscheidung, die die Integration
meldet. Farben und Proportionen sind Konstanten am Anfang des Skripts, eine
andere Palette ist also eine Änderung in einer Zeile. Nichts stammt aus einem Logo
Dritter.
