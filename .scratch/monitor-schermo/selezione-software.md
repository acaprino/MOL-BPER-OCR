# Monitor dello schermo — selezione del software

Data: 02/12/2026. Stato: il responsabile ha ristretto la scelta a due modelli, **DINOv3 ViT-S/16** e **DINOv3 ConvNeXt-Tiny**. Resta da decidere quale dei due.

Ricerca completa con le fonti: `ricerca-modelli.md`. Numeri grezzi della misura: `misura-pagine.json`. Strumento: `tools/modal_measure_backbones.py`.

## Che cosa si sceglie

Un solo modello o una sola libreria che risponda a tre domande con immagini di riferimento e senza addestramento: dove si trova l'applicativo, quale applicativo è, quale pagina mostra.

Vincoli che eliminano un candidato: licenza senza uso commerciale o senza ridistribuzione dei pesi; nessuna informazione spaziale in uscita; più di circa 100 milioni di parametri (4 core, niente scheda grafica, offline).

## Esito della ricerca

Esaminati oltre 40 candidati in quattro famiglie.

| Famiglia | Esito |
|---|---|
| Modelli specifici per interfacce (OmniParser, UI-TARS, ShowUI, OS-Atlas, Ferret-UI, ScreenAI, Pix2Struct, Florence-2, rilevatori di elementi) | **Nessuno adatto.** Trovano o descrivono pulsanti e campi dentro una schermata, oppure sono modelli da miliardi di parametri che producono testo. Non dicono «questo è l'applicativo X alla pagina Y» da immagini di riferimento, e non girano su 4 core. |
| Backbone visivi generali | Restano DINOv2 (oggi), DINOv3, Perception Encoder Spatial. Fuori per licenza: MobileCLIP, AM-RADIO, Franca. EUPE: in sospeso, vedi sotto. Fuori per taglia: SigLIP 2, C-RADIO, TIPS v2. |
| Confronto di punti con verifica geometrica | Restano XFeat e OpenCV classico. Fuori per licenza: SuperPoint, MASt3R, LoFTR. Fuori per costo: RoMa. |
| Rilevatori con esempi visivi | Fuori: OWLv2 (taglia), YOLOE e YOLO-World (AGPL, GPL), T-Rex2 (solo API). |

## Finalisti e stato

Decisione del responsabile (02/12/2026): si prosegue solo con i due DINOv3. Perception Encoder, XFeat, OpenCV ed EUPE sono accantonati; DINOv2 con registri resta il ripiego se il parere legale sulla DINOv3 License fosse negativo. I due finalisti hanno la stessa licenza: un parere negativo li toglie entrambi.


| Candidato | Licenza dei pesi | Peso | Stato |
|---|---|---|---|
| DINOv2 ViT-S/14 (oggi), anche con registri | Apache-2.0 | 88 MB | Misurato: è il riferimento e il ripiego |
| Perception Encoder Spatial S/16 e T/16 | Apache-2.0 | 88 MB e 23 MB | Accantonato: misurato sulla pagina, peggiore del riferimento |
| DINOv3 ViT-S/16 e ConvNeXt-Tiny | DINOv3 License (non standard) | 86 MB e 111 MB | Misurato sulla pagina: il migliore. Licenza accettata dal responsabile il 02/12/2026 per misurare; per distribuire serve un parere legale |
| EUPE (ViT-T, ViT-S, ConvNeXt-T) | FAIR Noncommercial Research License | da 6 M di parametri | Accantonato: non scaricato, vedi «EUPE» |
| XFeat | Apache-2.0 | 6 MB | Accantonato, non misurato |
| OpenCV classico (ORB, AKAZE, modelli fissi) | Apache-2.0, già nel pacchetto | 0 MB | Accantonato, non misurato |

## Prima misura: distinguere le pagine

È la domanda che può squalificare un candidato: un solo vettore per schermata basta a dire quale pagina è?

- **Immagini**: 149 schermate delle 20 pratiche di addestramento e controllo, in gran parte a finestra larga (circa 1912×1002). Nessuna pratica di test.
- **Verità**: la pagina dell'archivio delle pratiche (elenco, soggetti, gestione fidi, note, scheda privati).
- **Protocollo**: si toglie una pratica; i riferimenti sono le medie calcolate sulle altre 19; ogni schermata tolta va al riferimento più vicino. Stessa regola di punteggio del classificatore di oggi. 144 schermate valutate, 5 senza riferimento in altre pratiche.
- **Macchina**: contenitore Modal a 4 CPU. I tempi oscillano fino al doppio fra un'esecuzione e l'altra: valgono come ordine di grandezza, non come previsione sulla postazione.

| Riga | Lato | Pagine sbagliate su 144 | Pagina giusta | Tempo per schermata |
|---|---|---|---|---|
| Soluzione attuale: un'immagine per pagina, ritaglio fisso, può non rispondere | 224 | (su 133) 59 senza risposta | 47% | circa 60–130 ms |
| DINOv2 ViT-S/14 | 224 | 11 | 92% | circa 70–90 ms |
| DINOv2 ViT-S/14 | 448 | 10 | 93% | circa 280–330 ms |
| DINOv2 ViT-S/14 con registri | 224 | 11 | 92% | circa 80–100 ms |
| DINOv2 ViT-S/14 con registri | 448 | 5 | 96,5% | circa 310–510 ms |
| Perception Encoder Spatial S/16 (media delle zone) | 512 | 15 | 90% | circa 330–530 ms |
| Perception Encoder Spatial T/16 (media delle zone) | 512 | 17 | 88% | circa 120–160 ms |
| **DINOv3 ViT-S/16** | 224 | 3 | 98% | circa 90 ms |
| **DINOv3 ViT-S/16** | 448 | **0** | 100% | circa 280 ms |
| DINOv3 ConvNeXt-Tiny | 224 | 4 | 97% | circa 70–90 ms |
| DINOv3 ConvNeXt-Tiny | 448 | 2 | 98,6% | circa 210–340 ms |

Ogni riga, salvo la prima, usa il vettore globale del modello (il token di classe; per il ConvNeXt la mappa mediata) e riferimenti presi dalle altre 19 pratiche. Per Perception Encoder la riga mostra la media delle zone: il suo token di classe fa peggio (71–74%).

La soluzione attuale riconosce 9 su 9 le schermate da cui sono nati i suoi riferimenti: la riga è cablata bene.

## Che cosa dice la misura

1. **DINOv3 è il migliore sulla pagina.** ViT-S/16 sbaglia 3 pagine a 224 e nessuna a 448; DINOv2 ne sbaglia da 5 a 11. Il vantaggio c'è a entrambe le risoluzioni e con entrambe le architetture DINOv3, a tempi simili a DINOv2. A 224 DINOv3 fa meglio di DINOv2 a 448, che costa circa quattro volte.
2. **È un indizio forte, non una prova chiusa.** Sono 144 schermate, quasi tutte a finestra larga, con risposta obbligata e riferimenti da 19 pratiche. Una schermata vale 0,7 punti. «Zero errori» qui non vuol dire «senza scarti» in produzione: mancano le schermate estranee, le finestre piccole e i pochi riferimenti.
3. **Perception Encoder Spatial resta peggiore di DINOv2** sulla pagina, con il token di classe e con la media delle zone. Le sue feature per zona usate per localizzare non sono state provate.
4. **La media delle zone non batte il token di classe** in DINOv3 (10 errori contro 0–3): per dire la pagina serve il token di classe.
5. **La soluzione attuale è debole sulle finestre larghe delle altre pratiche**: 47% contro il 92% dello stesso modello con il protocollo sopra. Le due righe però differiscono in quattro cose insieme: numero di riferimenti, forma della finestra dei riferimenti (848×679 contro circa 1912×1002, la stessa delle schermate di prova), ritaglio fisso contro immagine intera, possibilità di non rispondere contro risposta obbligata. La misura non separa le cause. L'ADR 0008 ha misurato l'effetto opposto mescolando ritagli reali nei riferimenti (da 9 su 9 a 1 su 9). Serve una riga controllata (ticket 03).

## Che cosa non dice

- **Le varianti di una pagina** (descrizione aperta, elenco scorso a destra): nessuna conclusione. Nell'archivio la variante vuota vuol dire anche «non classificata», quindi l'etichetta non è una verità affidabile. I numeri con la variante restano nel file grezzo e non vanno usati. Il rischio è quello scritto nell'ADR 0042: pagine simili fra loro fino a 0,991.
- **Se c'è** l'applicativo: non misurato. Il materiale esiste: `tests/fixtures/frames` ha 2.145 fotogrammi reali di sessioni con etichetta (264 pagine del processo, 842 BPER fuori processo, 593 altri applicativi, 104 vuoti). Le etichette vengono da modelli, 143 sono riviste. **Dove** si trova: vedi la terza misura.
- **Le feature per zona di DINOv3** (i patch token): provate una volta con una regola minima, senza esito utile. Vedi la seconda misura.
- **EUPE**: non misurato.
- **XFeat e OpenCV**: non misurati. Lavorano per punti, non per vettore, e chiedono uno strumento diverso.
- **Tempi sulla postazione vera**: nessuno.
- **Pochi riferimenti**: qui i riferimenti vengono da 19 pratiche. Con due o tre immagini per pagina il risultato può essere più basso.

## Seconda misura: i due DINOv3 sul monitor intero

Numeri grezzi: `misura-posizione.json` e `misura-posizione-controllo.json`. Scene: le quattro dei test (scrivania uniforme, scrivania piena, desktop remoto, finestra in parte fuori dal monitor) con le 9 schermate della pratica di riferimento, più 70 schermate a finestra larga massimizzate su un monitor 1920×1080 e appoggiate su una scrivania piena 2560×1440.

### Che cosa regge

| | DINOv3 ViT-S/16 | DINOv3 ConvNeXt-Tiny |
|---|---|---|
| Pagina giusta sul ritaglio esatto della finestra, finestra piccola | 9 su 9 | 8 su 9 |
| Pagina giusta sul ritaglio esatto, finestra larga | 70 su 70 | 67–68 su 70 |
| Tempo sul monitor 1920×1080 a metà risoluzione | circa 0,8 s | circa 0,5 s |
| Tempo sul monitor 1920×1080 a risoluzione piena | circa 7 s | circa 2 s |
| Tempo sul monitor 2560×1440 a metà risoluzione | circa 1,8 s | circa 0,9 s |

- Qui i riferimenti delle pagine vengono da 5 pratiche, non da 19, e sono tutti a finestra larga: le finestre piccole sono riconosciute lo stesso.
- I tempi sono di un contenitore Modal a 4 CPU: ordine di grandezza. Il ViT a risoluzione piena è molto oltre il tetto di 1,5 s proposto nella specifica; il tetto è una proposta non ancora confermata.
- Pochi fotogrammi di scarto sulla pagina non fanno un vincitore.

### Che cosa non regge: il «dove»

Il primo tentativo di trovare la finestra **non è conclusivo e non dice nulla sui modelli**.

- **Regola provata**: ogni zona del monitor prende il punteggio della zona di riferimento più simile; le zone sopra una soglia formano la finestra. Regola minima, uguale per i due modelli.
- **Esito**: nessuna scena a finestra piccola inquadrata entro la tolleranza del 4% dei test, per nessuno dei due.
- **Causa, verificata con un controllo**: anche usando come riferimento le altre schermate della stessa pratica (stessa finestra, stesso ingrandimento), le zone della finestra non si separano da quelle fuori: 0,5–0,7 dove 1 è la separazione perfetta e 0,5 è il caso. Le zone piatte di una scrivania somigliano alle zone bianche di una pagina. È la regola, senza esempi negativi, a non poter funzionare.
- **Soglia instabile**: fra le pratiche usate per tararla c'erano schermate di Scheda Privati e una finestra larga 1218 pixel; la soglia è scesa a 0,62 contro 0,88 dell'altro gruppo.

Il «dove» resta da misurare con il corpus dei rettangoli e con la regola vera del prodotto (ticket 02 e 04). Non conviene inventare oggi una seconda regola: sarebbe l'algoritmo del prodotto, non la selezione.

### Trovato per strada

Le schermate dell'archivio non hanno tutte lo stesso ingrandimento: quelle della pratica di riferimento (848×679) mostrano il testo a circa tre quarti della dimensione di quelle a finestra larga (stima a occhio su un ritaglio), e quelle larghe sono catturate dentro una sessione VDI, barra del titolo compresa. Conta per il prodotto: un confronto zona per zona soffre il cambio di ingrandimento; il riconoscimento della pagina sul ritaglio intero no (9 su 9 sopra).

## Terza misura: trovare la finestra con gli strumenti già nel repository

Il repository aveva già un generatore di immagini di prova con rettangoli noti al pixel (`tools/make_framing_corpus.py`) e una misura di localizzazione (`tools/benchmark_backbones.py`). Non li avevo visti; li ho riusati al posto della mia regola fallita. Numeri grezzi: `misura-inquadratura.json`. Comando: `tools/modal_benchmark_framing.py`.

- **Immagini**: 72 composizioni delle 9 schermate della pratica di riferimento su schermi da 1366×768 a 3840×2160, con finestra dal 35% al 90% dello schermo, sfondi diversi e finestra annidata in un'altra.
- **Regola** (quella del repository): una passata sul monitor rimpicciolito a 1120 pixel di larghezza, poi si cerca il rettangolo le cui zone, in media, somigliano di più alle pagine. Passo di ricerca: due zone.

| | DINOv3 ViT-S/16 | DINOv3 ConvNeXt-Tiny | ConvNeXt, mappa intermedia | DINOv2 con registri |
|---|---|---|---|---|
| Finestra trovata (sovrapposizione almeno 0,5) | 71 su 72 | 72 su 72 | 71 su 72 | 53 su 72 |
| Sovrapposizione mediana | 0,77 | 0,81 | 0,80 | 0,69 |
| Sovrapposizione almeno 0,9 | 4 | 5 | 19 | 4 |
| Bordi entro il 4% | 2 | 8 | 13 | 3 |
| Tempo per immagine | circa 1,9 s | circa 1,1 s | circa 1,2 s | circa 2,4 s |

### Che cosa dice

1. **Entrambi i DINOv3 trovano la finestra** in quasi tutte le immagini, e meglio di DINOv2.
2. **Il ConvNeXt non localizza peggio del ViT**, nonostante le zone più grosse: è alla pari o poco sopra, e impiega quasi la metà del tempo.
3. **La passata grossolana da sola non basta a nessuno** per i bordi: entro il 4% ci arrivano da 2 a 13 immagini su 72. Serve la seconda passata fine, uguale per entrambi e non ancora misurata.
4. La mappa intermedia del ConvNeXt (zone da 16 pixel) dà bordi più precisi quando la finestra è grande e peggiori quando è piccola.

### Limiti

- La regola conosce in anticipo la proporzione della finestra. Con una finestra ridimensionata non la si conosce.
- Le pagine sono rimpicciolite o ingrandite, non ridisposte come fa un browser vero.
- I riferimenti sono le stesse 9 schermate incollate nelle immagini: il risultato è ottimistico.
- Gli sfondi sono disegnati. Il tempo comprende la lettura dell'immagine e la ricerca in Python.
- 72 immagini: 0,77 contro 0,81 non è un distacco.

## Quarta misura: finestre ridimensionate vere

Le immagini della terza misura rimpicciolivano una schermata. Un browser non rimpicciolisce: ridispone la pagina. Qui ogni finestra è disegnata dal simulatore a quella dimensione, in Chrome su Modal, e incollata senza scalarla. Numeri grezzi: `misura-finestre.json`. Comandi: `tools/modal_window_corpus.py::build` e `::measure`.

- **Immagini**: 190, da 95 finestre (3 pratiche inventate, 7 pagine, 5 dimensioni da 842×617 a 1912×1012) su monitor 1920×1080 e 2560×1440.
- **Scene**: scrivania disegnata, scrivania piena, sfondo reale (15 fotogrammi di sessione con un altro applicativo), finestra coperta in parte, finestra in parte fuori dal monitor, finestra dentro un'altra finestra. Ogni scena è distribuita su tutte le pagine e le dimensioni.
- **Regola**: la stessa passata grossolana della terza misura. I riferimenti sono le 9 schermate reali della pratica di riferimento, mai una finestra del corpus.

| | DINOv3 ViT-S/16 | DINOv3 ConvNeXt-Tiny |
|---|---|---|
| Finestra trovata (sovrapposizione almeno 0,5) | 137 su 190 | 136 su 190 |
| Sovrapposizione mediana | 0,63 | 0,73 |
| Bordi entro il 4% | 8 | 7 |
| Tempo per immagine | circa 1,9 s | circa 1,0 s |

Finestre trovate per dimensione, su 38. La prima e l'ultima riga hanno un ingrandimento diverso dalle tre centrali (scala delle schermate di riferimento e 1,242); l'andamento si legge sulle tre centrali.

| Finestra | ViT-S/16 | ConvNeXt-Tiny |
|---|---|---|
| 842×617 | 33 | 36 |
| 1024×700 | 33 | 36 |
| 1280×897 | 33 | 35 |
| 1600×900 | 26 | 25 |
| 1912×1012 | 12 | 4 |

Finestre trovate per scena, su 31–32:

| Scena | ViT-S/16 | ConvNeXt-Tiny |
|---|---|---|
| Scrivania disegnata | 20 | 26 |
| Scrivania piena | 23 | 25 |
| Sfondo reale | 21 | 15 |
| Finestra coperta in parte | 24 | 21 |
| Finestra in parte fuori dal monitor | 24 | 23 |
| Finestra dentro un'altra | 25 | 26 |

### Che cosa dice

1. **Il «dove» non riesce a nessuno dei due con questa regola.** Circa 50 finestre su 190 non sono trovate e i bordi sono entro il 4% in 7–8 immagini su 190.
2. **Fra i due modelli non c'è un verso.** Il totale è pari (137 e 136). Il ConvNeXt è meglio sulle finestre piccole e medie e sulla scrivania disegnata; il ViT sulla finestra più grande (12 contro 4) e sullo sfondo reale (21 contro 15). Sono numeri piccoli.
3. **La regola perde le finestre grandi, con entrambi.** Il rettangolo trovato sta dentro quello vero e ne copre circa un terzo dell'area a 1912×1012 (0,37 e 0,28). Visto su quattro immagini con i rettangoli disegnati: nel simulatore una pagina in una finestra grande ha il contenuto in alto a sinistra e il resto vuoto, e la regola inquadra il blocco del contenuto.
4. La finestra coperta e quella fuori dal monitor non sono più difficili delle altre.

### Limiti

- Il simulatore non disegna schede, barra degli indirizzi o barra del desktop remoto: il rettangolo vero è la sola pagina.
- Non ho verificato che una finestra larga reale abbia tanto vuoto quanto quella del simulatore.
- In Modal il simulatore usa il carattere Selawik al posto di Segoe UI.
- La regola riceve la proporzione vera della parte visibile; il prodotto non la conosce.
- Le pratiche sono inventate e sono tre. Gli sfondi reali sono 15, tutti della stessa sessione.
- Il tempo comprende la ricerca in Python, che per il ViT scorre quattro volte più zone: non è il solo costo del modello.

## Quinta misura: DINOv3 ViT-S/16 + bordi dai pixel (`window_finder`)

Il responsabile ha scelto **DINOv3 ViT-S/16** e ha chiesto di risolvere il «dove» (ritaglio della finestra intera per OCR e LiLT). Regola in `tools/window_finder.py`: il modello indica il rettangolo del contenuto (senza ricevere la proporzione della finestra); `frame_window` legge dai pixel i lati chiusi attorno a quel punto, scarta le linee sottili interne (step ±2 px), penalizza le barre interne con controllo di continuazione oltre gli angoli e sceglie il rettangolo chiuso più interno.

Numeri grezzi: `misura-sonda.json` (sonda DINOv3 ViT-S/16 su 380 fotogrammi + 15 sfondi nudi) e `misura-finder.json` (`tools/modal_window_corpus.py::eval_finder`).

- **Punto di partenza (sonda ViT-S/16)**: il centro del contenuto cade dentro la finestra vera in **380 su 380** fotogrammi.
- **Presenza (sonda)**: il solo punteggio grezzo sulle patch **non separa** una finestra da uno sfondo vuoto (`0,766–0,910` con finestra contro `0,682–0,875` sugli sfondi nudi). La presenza va decisa dopo il ritaglio (classificatore centrato con classi di scarto + conferma sul testo), non dal punteggio grezzo del localizzatore.
- **Ritaglio della finestra (`frame_window`, 380 fotogrammi, 4 CPU Modal)**: **364 su 380** trovate (`IoU >= 0,5`), **344 su 380** (`90,5%`) con tutti e quattro i bordi entro il 4%, sovrapposizione mediana **1,000**, tempo mediano **0,41 s** (in aggiunta al passo ViT, solo su ricerca completa; a finestra ferma non gira).

| Scena | Fotogrammi | Trovate (`IoU >= 0,5`) | Bordi entro il 4% | Sovrapposizione mediana | Tempo mediano |
|---|---|---|---|---|---|
| Scrivania disegnata (`plain`) | 64 | 64 | 64 | 1,000 | 0,42 s |
| Scrivania piena (`busy`) | 63 | 63 | 63 | 1,000 | 0,47 s |
| Desktop remoto (`remote`) | 64 | 64 | 64 | 0,951 | 0,48 s |
| Finestra fuori bordo (`off-edge`) | 63 | 63 | 63 | 1,000 | 0,45 s |
| Finestra coperta (`covered`) | 63 | 63 | 62 | 1,000 | 0,37 s |
| Sfondo reale (`real`) | 63 | 47 | 28 | 0,801 | 0,38 s |
| **Totale** | **380** | **364** | **344** | **1,000** | **0,41 s** |

Per dimensione della finestra (su 76 ciascuna): `842×617` **62** entro il 4%, `1024×700` **70**, `1280×897` **64**, `1600×900` **72**, `1912×1012` **76 su 76** (100%, prima 12 su 38 con il solo backbone).

### Che cosa dice e limiti

1. **Il problema delle finestre grandi vuote è risolto**: `1912×1012` passa da 12/38 a **76/76** con sovrapposizione mediana `1,000`.
2. **Sulle 5 scene con bordo visibile** (`plain`, `busy`, `remote`, `covered`, `off-edge`): **317 su 317** trovate, **316 su 317** (`99,7%`) entro il 4%.
3. **Limite noto su `real`** (28/63 entro il 4%, 47/63 trovate, mediana IoU `0,801`): il simulatore disegna una pagina bianca senza cornice né ombra del browser, incollata direttamente sopra schermate reali di altri applicativi chiari; dove bianco tocca bianco il bordo non esiste nei pixel e la regola si allarga fino al bordo scuro dello schermo condiviso dietro. Un browser vero su Windows ha cornice, barra delle schede e ombra: va verificato sulle 9 schermate reali di `tests/test_screen_monitor.py` e su sessioni vere.

## Quinta misura: localizzazione in due passi (DINOv3 ViT-S/16 + bordi dai pixel)

Data: 02/12/2026. Numeri grezzi: `misura-sonda.json` e `misura-finder.json`. Codice: `tools/window_finder.py`, `tests/test_window_finder.py` (6/6 passati su Modal in 0,63 s), `tools/modal_window_corpus.py::probe` e `::eval_finder`.

- **Passo 1 (dove sta il contenuto)**: una passata di DINOv3 ViT-S/16 sul monitor (larghezza 1120 px, senza conoscere la proporzione della finestra). Su **380 fotogrammi su 380** il centro del rettangolo trovato cade dentro la finestra vera.
- **Passo 2 (dove finisce la finestra, parte vuota compresa)**: `frame_window` legge gli step di colore (±2 px per scartare le linee sottili interne) intorno alla fascia del contenuto e sceglie il rettangolo chiuso migliore (penalizzando le barre interne i cui muri laterali proseguono oltre l'angolo, premiando l'inclusione del contenuto e scegliendo il più interno a parità di chiusura). Solo numpy/PIL, **90 ms mediani** su 4 CPU Modal.

| Scena | Finestra trovata (IoU ≥ 0,5) | Bordi entro il 4% | Sovrapposizione mediana | Tempo mediano |
|---|---|---|---|---|
| Scrivania uniforme (`plain`) | 64 su 64 | 64 su 64 | 1,000 | 80 ms |
| Scrivania piena (`busy`) | 63 su 63 | 63 su 63 | 1,000 | 90 ms |
| Dentro un'altra finestra (`remote`) | 64 su 64 | 64 su 64 | 0,951 | 90 ms |
| Finestra fuori dal bordo (`off-edge`) | 63 su 63 | 63 su 63 | 1,000 | 70 ms |
| Finestra coperta in parte (`covered`) | 63 su 63 | 62 su 63 | 1,000 | 80 ms |
| Sfondo reale (`real`, viewport bianco senza cornice su app bianche) | 44 su 63 | 19 su 63 | 0,725 | 150 ms |
| **Tutte le 5 scene non-`real`** | **317 su 317 (100%)** | **316 su 317 (99,7%)** | **1,000** | **80 ms** |
| **Finestre grandi 1912×1012 (tutte le scene)** | **76 su 76 (100%)** | **76 su 76 (100%)** | **1,000** | **80 ms** |
| **Totale corpus (380 immagini)** | **361 su 380 (95%)** | **335 su 380 (88,2%)** | **1,000** | **90 ms** |

### Che cosa dice e che cosa resta aperto

1. **Il «dove» è risolto su tutte le dimensioni di finestra, comprese quelle grandi vuote**: si passa da 8/190 (4,2%) a **335/380 (88,2%)** entro il 4%, e **316/317 (99,7%)** sulle 5 scene in cui la finestra ha un contrasto di bordo.
2. **Perché `real` resta a 19/63**: le catture del simulatore sono viewport DOM bianchi (`[254,252,250]`) senza cornice né ombra del browser, incollati sopra sfondi reali bianchi (`[255,255,255]`, `[246,248,248]`) dentro una condivisione schermo con bande nere (`[0,0,0]`). Un browser reale su Windows (Chrome, come le 9 schermate di riferimento) ha cornice e barra del titolo come nella scena `remote` (64/64).
3. **Il punteggio di ricerca densa non basta da solo per «BPER sì/no»**: i punteggi con BPER (0,766–0,910, mediana 0,869) si sovrappongono a quelli dei 15 sfondi nudi senza BPER (0,682–0,875, mediana 0,821). La decisione «presente / assente» va fatta sul ritaglio trovato usando il vettore globale (token di classe) dello stesso DINOv3 contro pagine + `SCARTO-*`, con il gate OCR come conferma.

## Indicazione provvisoria

**Scelta tecnica pronta: DINOv3 ViT-S/16 + `window_finder` (due passi, un solo modello).**
- Sulla pagina: 144/144 (100%) a 448 px, 79/79 sul ritaglio esatto.
- Sul «dove»: 380/380 centri dentro la finestra; 316/317 (99,7%) bordi entro il 4% sulle scene con bordo e 76/76 sulle finestre grandi 1912×1012; 90 ms per la raffinazione dei bordi.

Resta aperto prima di distribuire in produzione il parere legale sulla DINOv3 License (manleva verso Meta, modifiche unilaterali, obbligo di allegarla). Ripiego: DINOv2 ViT-S/14 con registri (Apache-2.0).

## EUPE

EUPE (Meta, 2026) è tecnicamente il più adatto per taglia: da 6 milioni di parametri. Non è stato scaricato né misurato.

- **Che cosa dice la licenza** (FAIR Noncommercial Research License, v1 del 18/08/2025): l'uso ammesso è quello «non principalmente inteso a ottenere un vantaggio commerciale o un compenso»; vieta l'uso «in connessione con usi commerciali»; vincola anche il datore di lavoro di chi accetta.
- **Che cosa dice il responsabile** (02/12/2026): lo strumento è usato internamente e non è rivenduto.
- **Il punto aperto**: la licenza non parla di rivendita. Chiede se l'uso serve a un vantaggio commerciale, e uno strumento interno con cui un'azienda svolge il proprio lavoro può rientrarci. È una valutazione legale, non tecnica.
- **Stato**: accantonato con la decisione del 02/12/2026 di proseguire sui due DINOv3. Non serve nessuna risposta sulla sua licenza.

## Per chiudere la scelta

1. Una regola di localizzazione che tenga la finestra intera anche quando la pagina è in gran parte vuota, e i bordi entro il 4% (ticket 04). Non misurata. La passata fine sui bordi, approvata dal responsabile il 02/12/2026, non è stata scritta.
2. «Se c'è» l'applicativo, sui fotogrammi reali del registro. Non misurato.
3. Tempi sulla postazione vera, anche in ONNX quantizzato.
4. Parere legale sulla DINOv3 License: può togliere entrambi i finalisti.
