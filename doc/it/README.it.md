<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../custom_components/pool_cover/brand/dark_logo.png">
    <img src="../../custom_components/pool_cover/brand/logo.png" alt="Pool Cover Detection" width="420">
  </picture>
</p>

# Pool Cover Detection
> <a href="https://elwinmage.github.io/elwintech/it/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Fa parte di [**ElwinTech**](https://elwinmage.github.io/elwintech/it/) — tutta la casa in Home Assistant, con la sua vista 3D animata: edificio, acqua, acquario, manutenzione e infrastruttura.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/commits/main)
[![tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/tests.yaml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/tests.yaml)
[![hassfest](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hassfest.yaml?branch=main&style=flat-square&label=hassfest)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hassfest.yaml)
[![HACS](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hacs.yaml?branch=main&style=flat-square&label=HACS)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hacs.yaml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Lingue disponibili:**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](../fr/README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](../es/README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](../de/README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](../pl/README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](../pt/README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](../nl/README.nl.md)

Dire a Home Assistant se la copertura della piscina è **stesa sull'acqua** o
**riposta**, con nient'altro che un'istantanea di una telecamera che già
sorveglia la piscina.

Nessun hardware aggiuntivo, nessun sensore di contatto: la decisione si basa sul colore della
superficie dell'acqua.

> L'interfaccia dell'integrazione esiste in inglese e in francese, quella della scheda in inglese. I nomi delle entità e dei pulsanti sono citati qui in inglese, così come compaiono.

<p align="center">
  <img src="../images/detection.webp" alt="Un'immagine inventata con la copertura su metà della vasca, e la vista di rilevamento dell'integrazione" width="860">
</p>

*A sinistra: un'immagine inventata, con la copertura stesa su metà della vasca. A destra: la* Detection view *dell'integrazione — copertura in magenta, acqua in verde, pixel scartati in arancione.*

## Come funziona

Ogni pixel della superficie della vasca viene classificato rispetto a due colori di riferimento
appresi durante la calibrazione — l'acqua libera e la copertura — espressi come
centroidi nel piano della cromaticità normalizzata:

```
r, g = R, G / (R + G + B)
```

Normalizzare per l'energia totale rende il confronto insensibile all'esposizione
complessiva della telecamera. È ciò che permette a un'unica coppia di riferimenti di servire
sia di giorno sia per un'immagine notturna illuminata dal faretto: sulla vasca di riferimento, centroidi
appresi da un'immagine *diurna* classificano un'immagine *notturna* senza alcun falso
positivo.

Apprendere i riferimenti anziché fissare una formula nel codice è anche ciò che rende
il rilevatore utilizzabile oltre una singola piscina. Misurato sull'installazione di riferimento:

| coppia | distanza nel piano (r, g) |
|---|---|
| acqua ↔ copertura a bolle blu | 0,063 (giorno), 0,057 (notte) |
| acqua ↔ bianco puro | 0,121 (giorno), 0,061 (notte) |

Una tapparella a doghe bianca si trova a distanza doppia da quell'acqua rispetto alla copertura
blu, quindi si separa almeno altrettanto bene. Nulla nel codice presuppone un
colore particolare della copertura.

Un pixel più lontano di `reject_distance` da *entrambi* i centroidi non appartiene a nessuna
delle due superfici: foglie galleggianti, schiuma, il riflesso di un cielo luminoso. Questi vengono
esclusi dal voto, e una zona in cui se ne accumulano troppi viene
dichiarata inutilizzabile anziché decisa sul resto. I pixel bruciati
— il riflesso speculare del faretto sull'acqua — o non illuminati vengono
scartati prima.

### Vota solo l'acqua

Una versione precedente incrociava l'acqua con una seconda zona posta sul
rullo avvolgitore, che porta il segnale opposto. È stata abbandonata: il rullo
è su ruote. Una zona che può uscire dall'inquadratura non è un riferimento.

La banda morta dell'isteresi è quindi la principale salvaguardia rimasta. Restarci
non è un motivo per continuare a rispondere all'infinito in base a una vecchia misura: dopo
alcune immagini indecidibili di fila, `tracker.py` riporta sconosciuto anziché
tirare a indovinare.

Una zona `cover_sample` può ancora essere posta sulla copertura riposta, ma non
vota mai — alimenta soltanto la calibrazione, e solo finché non è disponibile un'immagine della copertura
stesa sull'acqua.

### Calibrare con un clic

L'integrazione è pensata per essere calibrata da una scheda Lovelace anziché
da un file JSON, quindi il motore espone già ciò che serve a una scheda del genere.

`learn_from_click(frame, point, config)` apprende un riferimento da un solo
clic sulla copertura, e il clic porta con sé la propria etichetta: cadere dentro una
zona d'acqua significa che la copertura è stesa sull'acqua, cadere fuori significa che
è riposta. In questo secondo caso i due riferimenti vengono appresi insieme — quello
dell'acqua dall'intera zona, decine di migliaia di pixel, anziché da un
disco. Nessuna domanda «che stato è questo?» a cui rispondere, quindi nessuna risposta sbagliata.

Un clic non è un colore. Il disco campionato attorno a esso viene ridotto a una mediana,
poi un passaggio di rifilatura elimina i pixel più lontani da quella mediana, così che un clic
vicino a un bordo non possa lasciare che una striscia di sfondo definisca un riferimento o gonfi
il raggio di scarto che ne deriva.

Il modello appreso viene poi riapplicato proprio all'immagine da cui proviene — l'unica
immagine di cui si conosce la risposta. Un modello che non riesce a classificare la propria immagine di
calibrazione torna con `acceptable = False` e il motivo, invece di essere
salvato e fallire in silenzio tre giorni dopo.

`explain(frame, point, config)` è la stessa pipetta usata come sonda: cromaticità
campionata, distanza da ciascun riferimento, verdetto risultante. È ciò che
rende diagnosticabile un sensore che si comporta male, anziché ridurre tutto a tentativi sulle
soglie.

`config.model` vale `None` fino al primo clic riuscito, e `analyse` risponde allora
`not calibrated` invece di inventare uno stato.

Il flusso basato su file descritto più sotto rimane, per lo sviluppo e per riprodurre un
insieme di immagini archiviate.

## Installazione

Aggiungere questo repository a HACS come integrazione personalizzata, installarla, riavviare Home
Assistant, poi **Impostazioni → Dispositivi e servizi → Aggiungi integrazione → Pool Cover
Detection** e scegliere la telecamera che vede la piscina. La scheda è servita
dall'integrazione stessa, quindi non c'è alcuna risorsa da aggiungere a mano.

Ogni telecamera sorvegliata riceve sette entità:

| entità | che cos'è |
|---|---|
| `binary_sensor` *Cover deployed* | attivo quando la copertura è sull'acqua, `unknown` finché non si decide |
| `sensor` *Cover score* | quota della superficie della vasca che corrisponde al colore della copertura |
| `sensor` *Cover type* | quale copertura è sull'acqua — `shutter`, `bubble`, `winter` o `other` — vuoto finché la vasca è aperta |
| `sensor` *Detection reason* | perché l'ultima immagine è stata decisa, o perché non lo è stata |
| `number` *Colour tolerance* | la distanza accettata da un colore di riferimento |
| `camera` *Analysed frame* | l'immagine su cui ha lavorato il rilevatore, illuminata dal faretto di notte |
| `camera` *Detection view* | la stessa immagine con i pixel classificati colorati |

La prima misura viene presa quando Home Assistant ha finito di avviarsi,
non mentre la voce viene configurata. Le telecamere spesso si stanno ancora avviando in quel
momento, e per creare le entità non serve alcuna immagine — così una telecamera lenta lascia
i sensori a riferire che non sanno ancora, invece di far fallire la voce
e mandarla in nuovo tentativo. La tolleranza di colore resta modificabile per tutto il tempo,
perché è un'impostazione e non una lettura.

## Configurazione dalla scheda

Aggiungere la scheda **Pool Cover** a una plancia e scegliere la piscina. Ha quattro
modalità, e le prime due sono tutta la configurazione:

1. **Pool area** — fare clic sugli angoli dell'acqua, poi chiudere la forma. Restare
   ben all'interno della vasca, lontano dal bordo e dalla fascia in cui si riflette
   il cielo: è da lì che vengono i falsi positivi.
2. **Reference colour** — fare clic sulla copertura. Farlo *dentro* l'area della vasca
   significa che è stesa sull'acqua; farlo *fuori* significa che è riposta,
   e l'acqua libera viene appresa allo stesso tempo dall'intera zona. Il
   clic porta con sé la propria etichetta, quindi non c'è alcuno stato da dichiarare e nulla da
   sbagliare. Un colore campionato fuori dall'acqua viene accettato ma segnalato come
   provvisorio: una copertura arrotolata non è illuminata come una distesa.
3. **View** — l'immagine analizzata, copertura in magenta, acqua in verde, pixel
   scartati in arancione. Una zona mal posizionata si vede subito.
4. **Probe** — fare clic in un punto qualsiasi per leggere la distanza di quel punto da ciascun
   riferimento e il verdetto risultante. È ciò che rende diagnosticabile un sensore che si
   comporta male, anziché ridurre tutto a tentativi.

Il cursore della **tolleranza** è il margine che il rilevatore concede: quanto un pixel può essere lontano da un
colore di riferimento ed essere ancora contato come quella superficie. Troppo stretto e
tutto finisce in «scartato» e l'immagine viene dichiarata inutilizzabile; troppo largo
e colori estranei — un cielo grigio sull'acqua, foglie bagnate — vengono contati come una
delle due superfici. La scheda verifica ogni nuovo modello sull'immagine da cui è stato
appreso, quindi un riferimento che non riesce a classificare la propria immagine di calibrazione viene
segnalato anziché salvato in silenzio.

### Immagini notturne

Se la telecamera ha un faretto, indicarne l'entità all'integrazione: di notte viene
acceso, la prima immagine viene scartata mentre l'esposizione si assesta, la
seconda viene tenuta, e la luce si spegne — anche quando l'acquisizione fallisce.
La copertura non si muove quasi mai di notte, quindi l'intervallo notturno è per impostazione predefinita di mezz'ora
anziché dei cinque minuti usati di giorno.

La scheda non mostra mai il flusso in diretta, che dopo il tramonto è un'immagine scura su cui non
si può fare clic. Mostra invece l'**immagine analizzata** — quella illuminata. Due
pulsanti si trovano sopra le modalità. *Measure now* acquisisce un'immagine, la analizza e
aggiorna lo stato — il faretto si accende da solo dopo il tramonto. *Measure with
light* esegue la sequenza del faretto su richiesta, anche in pieno giorno. Entrambi contano
come misure, quindi un paio di clic bastano per confermare uno stato a mano
anziché attendere il ciclo programmato successivo.

Quando la scheda viene aperta dopo il tramonto con un faretto configurato e ancora nessuna
immagine, acquisisce da sola un'immagine illuminata, una volta sola, così da avere subito qualcosa di utilizzabile da
contornare e su cui fare clic.

Ogni errore torna con un codice e una frase: una telecamera morta lo dice, una
zona mancante dice di disegnarne prima una, una scheda non aggiornata dice che la piscina non c'è più.
Nulla emerge come «Unknown error». Il messaggio è selezionabile e ha un
pulsante **Copy**, così può finire direttamente in una segnalazione; su una plancia
in semplice http, dove l'API degli appunti non è disponibile, il pulsante seleziona invece
il testo.

Il salvataggio dalla scheda — un'area, un colore, una tolleranza — viene applicato sul posto
anziché ricaricando l'integrazione. Un ricaricamento ricostruirebbe il
coordinatore, butterebbe via l'immagine su cui si sta lavorando e riaccenderebbe il faretto
al ciclo successivo, una volta per ogni clic salvato.

## Tutorial: una vasca, due coperture

Una vasca chiusa in due modi: una tapparella a lamelle bianche sul suo
avvolgitore e, in stagione, una copertura a bolle blu stesa sull'acqua. Le tre
foto sono scene inventate della stessa vasca nei suoi tre stati:

| acqua libera | tapparella chiusa | copertura a bolle |
|---|---|---|
| <img src="../images/tutorial/photo_open.webp" alt="La vasca aperta, tapparella avvolta" width="280"> | <img src="../images/tutorial/photo_shutter.webp" alt="La vasca sotto la tapparella bianca" width="280"> | <img src="../images/tutorial/photo_bubble.webp" alt="La vasca sotto la copertura a bolle blu" width="280"> |

Ogni schermata qui sotto è la vera scheda, eseguita su quelle foto con il vero
rilevatore dietro: stati, punteggi e messaggi sono quelli calcolati
dall'integrazione. `tools/tutorial_shots.py` li rigenera.

### 1. Contornare l'acqua

*Measure now* dà alla scheda un'immagine su cui cliccare. In modalità *Pool
area*, cliccate gli angoli dell'acqua — qui sei punti, lontani dal bordo — poi
*Close the area*.

<p align="center"><img src="../images/tutorial/01_pool_area.webp" alt="Contorno dell'acqua in modalità Pool area" width="560"></p>

### 2. Cliccare la tapparella riposta

In modalità *Reference colour*, scegliete **Slatted shutter** in *Cover
clicked*, poi cliccate la tapparella avvolta sull'avvolgitore, fuori dalla
zona. Un solo clic insegna due colori: quello della tapparella, da un disco
attorno al clic, e quello dell'acqua nuda, da tutta la zona. Il colore della
tapparella è segnalato come provvisorio — avvolta non è illuminata come stesa —
ma la vasca si legge già *Stored*.

<p align="center"><img src="../images/tutorial/02_colour_stored.webp" alt="Clic sulla tapparella avvolta" width="560"></p>

### 3. Cliccare la tapparella sull'acqua

Con la tapparella chiusa, cliccatela di nuovo, questa volta dentro la zona,
sempre come *Slatted shutter*. È il riferimento che conta: appreso su tutta la
zona, illuminato come lo vedrà il rilevatore. La vasca si legge *Deployed —
Slatted shutter*, 100 %.

<p align="center"><img src="../images/tutorial/03_colour_shutter.webp" alt="Clic sulla tapparella chiusa sull'acqua" width="560"></p>

### 4. Una copertura mai insegnata

Viene stesa la copertura a bolle. Il suo blu profondo non è né l'acqua né la
tapparella bianca: il 73 % della zona non corrisponde a nessun riferimento, e la
scheda risponde *Unknown* invece di tirare a indovinare. In modalità *View* i
pixel scartati appaiono di un arancione spento sul blu scuro; *Detection
reason* dà le distanze.

<p align="center"><img src="../images/tutorial/04_bubble_unknown.webp" alt="La copertura a bolle, non ancora insegnata, si legge Unknown" width="560"></p>

### 5. Insegnare la copertura a bolle

Tornati in *Reference colour*, scegliete **Bubble cover** e cliccatela
sull'acqua. Si aggiunge come secondo tipo di copertura: *1 water, 2 slatted
shutter, 1 bubble cover*. Un colore troppo vicino ai riferimenti di un altro
tipo per distinguersene viene rifiutato, con il motivo, invece di essere
salvato.

<p align="center"><img src="../images/tutorial/05_colour_bubble.webp" alt="La copertura a bolle appresa come secondo tipo" width="560"></p>

### 6. Verificare i tre stati

In modalità *View* i pixel di copertura sono in magenta e quelli d'acqua in
verde. Ogni pixel di copertura vota anche per il tipo del suo riferimento più
vicino, e la maggioranza dà il nome alla copertura:

| acqua libera | tapparella | copertura a bolle |
|---|---|---|
| <img src="../images/tutorial/06_view_open.webp" alt="Vasca aperta: Stored" width="280"> | <img src="../images/tutorial/06_view_shutter.webp" alt="Tapparella: Deployed, Slatted shutter" width="280"> | <img src="../images/tutorial/06_view_bubble.webp" alt="Bolle: Deployed, Bubble cover" width="280"> |
| *Stored*, 20 % | *Deployed — Slatted shutter*, 100 % | *Deployed — Bubble cover*, 81 % |

Il tipo è pubblicato dal `sensor` *Cover type* e dall'attributo `cover_type`
del binary sensor, entrambi vuoti finché la vasca è aperta. La vista della casa
di [ElwinTech](https://elwinmage.github.io/elwintech/it/) lo legge per
disegnare la copertura giusta sulla vasca.

### 7. Sondare ciò che sembra dubbio

Con la vasca aperta, la parte profonda mostra chiazze magenta. *Probe* dice
perché: quell'acqua scura è a 0,048 dal riferimento della copertura a bolle e a
0,073 da quello dell'acqua. Al 20 % della zona la vasca si legge ancora
*Stored* — la soglia bassa è al 35 % — ma è il margine da tenere d'occhio. Se si
riduce, tenete il contorno lontano dalla parte profonda, oppure ricliccate la
copertura riposta su un'immagine della vasca aperta presa con quella luce:
aggiunge un riferimento d'acqua.

<p align="center"><img src="../images/tutorial/07_probe_deep_end.webp" alt="Sonda sull'acqua scura della parte profonda" width="560"></p>

### 8. Prendere riferimenti anche di notte

Tutto quanto sopra è di giorno. Di notte il faro della telecamera illumina la
vasca, e i colori cambiano con lui: un faro è raramente di un bianco neutro,
l'acqua ne prende la tinta, una tapparella bianca prende il colore della
lampada, e una copertura a bolle sotto un faro non è quella al sole. Anche le
distanze tra i riferimenti si spostano. Su una vasca con una sola copertura, i
riferimenti diurni hanno tenuto di notte; con due coperture da distinguere,
nulla lo garantisce.

Insegnate quindi ogni stato una volta in più di notte, con gli stessi clic:

1. vasca aperta, copertura riposta: *Measure with light* — o aprite
   semplicemente la scheda dopo il tramonto, prende da sola un'immagine
   illuminata — poi, in *Reference colour*, cliccate la copertura riposta con
   il suo tipo. Insieme viene appreso un riferimento d'acqua notturno;
2. ogni copertura sull'acqua: *Measure with light*, poi cliccatela sull'acqua
   con il suo tipo.

Per la vasca qui sopra sono sei clic in tutto, tre di giorno e tre di notte, e
un modello che riconosce ogni stato con entrambe le luci. Verificate il
risultato in modalità *View* su un'immagine illuminata, e passate la *Probe* su
ciò che resta arancione.

## Sviluppo

Gli hook portano con sé le proprie dipendenze, quindi un semplice `git commit` funziona su una
copia appena clonata senza installare nulla a mano:

```bash
pip install pre-commit && pre-commit install
```

Gli hook eseguono ruff (controllo e formattazione) e l'intera suite di test. La copertura è
configurata in `pyproject.toml` e l'esecuzione **fallisce sotto il 100 %**; i rapporti
finiscono in `reports/` (`coverage.xml` e `htmlcov/`), ignorata da git.

```bash
pytest                       # i test e la copertura
pre-commit run --all-files   # tutto ciò che esegue la CI
```

Le revisioni degli hook non sono fissate a mano: un workflow settimanale `pre-commit autoupdate`
apre una pull request con gli aggiornamenti, e dependabot fa lo stesso per
le action di GitHub e i requisiti pip.

### Workflow

| workflow | che cosa fa |
|---|---|
| `tests.yaml` | pytest su Python 3.13 e 3.14, copertura caricata come artefatto |
| `lint.yaml` | tutti gli hook di pre-commit, sull'intero albero |
| `hassfest.yaml` | validazione del manifest di Home Assistant |
| `hacs.yaml` | validazione HACS |
| `release.yaml` | avviato a mano: fissa la versione, crea il tag, allega `pool_cover.zip` |
| `pre-commit-autoupdate.yaml` | aggiornamento settimanale degli hook, come pull request |

Pubblicare una versione significa avviare il workflow **Release** dalla scheda Actions con il
numero di versione in ingresso. Rifiuta un numero malformato o già taggato,
scrive la versione in `manifest.json`, fa il commit, poi pubblica una release
GitHub con note generate e il pacchetto che HACS scarica. In questo repository non c'è un
CHANGELOG, quindi quelle note generate fanno da registro delle modifiche.

Il tag `vX.Y.Z` è creato dalla release stessa, tramite l'API di GitHub,
anziché inviato come riferimento: una regola sui tag blocca il push lasciando
aperta la via dell'API. Il commit, invece, viene inviato al ramo da cui il
workflow è stato avviato, quindi un ramo protetto deve permettere al
bot `github-actions` di scriverci.

### Icone

Le immagini del marchio si trovano in `custom_components/pool_cover/brand/` e viaggiano con
l'integrazione: da Home Assistant 2026.3 un'integrazione personalizzata serve le
proprie, e le immagini locali hanno la precedenza sul CDN dei marchi, quindi non c'è alcuna pull
request da fare a home-assistant/brands.

| file | dimensione |
|---|---|
| `icon.png` | 256 × 256 |
| `icon@2x.png` | 512 × 512 |
| `logo.png` | 512 × 256 |
| `logo@2x.png` | 1024 × 512 |
| `dark_logo.png`, `dark_logo@2x.png` | lo stesso logotipo, schiarito per gli sfondi scuri |

Per rigenerarle:

```bash
python3 tools/make_brand_icons.py custom_components/pool_cover/brand
```

Il disegno è costruito con primitive — una vasca vista dall'alto, metà acqua libera
e metà sotto la copertura a bolle, che è la distinzione che l'integrazione
riporta. Colori e proporzioni sono costanti in cima allo script, quindi una
tavolozza diversa è una modifica di una riga. Nulla è ripreso da un logo
di terzi.
