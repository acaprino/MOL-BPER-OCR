# Riconoscere lo schermo intero: esempi e testa per patch

Guida tecnica alla parte del desktop che guarda **tutto il monitor** dell'operatore e dice se mostra un'interfaccia del processo (oggi la PEF), quale pagina e dove. Le decisioni sono nelle [ADR 0067](adr/0071-la-testa-decide-lo-scatto.md#adr-0067) (esempi), [ADR 0070](adr/0071-la-testa-decide-lo-scatto.md#adr-0070) (testa per patch) e [ADR 0071](adr/0071-la-testa-decide-lo-scatto.md) (la testa decide lo scatto); i comandi in [training](../src/training/README.md#testa-dello-schermo-intero). Questa pagina spiega la tecnica dall'inizio alla fine e i passi per rifarla.

## In breve

1. Il fotogramma dello schermo intero entra **una volta** in DINOv3 ViT-S/16, il modello a immagini che il desktop usa già per il router, largo 512 px e alle sue proporzioni.
2. DINOv3 restituisce un vettore di 384 numeri per l'immagine intera (il **vettore di classe**) e uno per ogni quadratino di 16 × 16 px (le **patch**).
3. **Gli esempi** (ADR 0067) confrontano il vettore di classe con quelli di schermate d'esempio e rispondono con l'etichetta più frequente fra le 5 più simili.
4. **La testa** (ADR 0070) è una piccola rete addestrata che dà a ogni patch una classe: «fuori dal processo» oppure una pagina della PEF. Se abbastanza patch nominano la PEF, lo schermo mostra la PEF; la pagina è quella più probabile su quelle patch; dove stanno, dice il riquadro della pagina.
5. **La testa decide lo scatto automatico** (ADR 0071, scelta del proprietario del 16 dicembre 2026): uno schermo fuori dal processo non viene inquadrato, la pagina è quella della testa e il suo riquadro, agganciato ai bordi della finestra, dice cosa ritagliare. Gli esempi restano solo nel log (`screen_monitor.shows`); la decisione è in `screen_monitor.decide`.

DINOv3 resta il modello di riferimento (scelta del proprietario, 16 dicembre 2026); un altro modello si valuta in futuro con i passi di [«Cambiare modello»](#cambiare-modello).

## Prova desktop-multiapp del 17 dicembre 2026

Resta in uso la testa distribuita. Nella prova di robustezza la nuova testa a patch sbaglia la pagina in 15 casi e attribuisce alla PEF 14 schermate estranee. Le [due candidate](../models/desktop-multiapp/) restano disponibili per ripetere le prove. Nessun peso viene caricato dal client da quella cartella.

Sul [dataset](../data/desktop-multiapp/README.md) della revisione `42f8145` sono stati usati 1.621 monitor per l’addestramento e 772 per la validazione. Solo quest’ultima ha determinato le soglie. Fra le tre alternative la regola sceglie la lineare, che attribuisce alla PEF due estranei su 390. Il confronto per vicinanza e la rete a patch ne attribuiscono tre ciascuno. Solo la rete a patch localizza anche il contenuto. I pesi delle due reti sono stati fissati prima di aprire il controllo interno di 772 immagini. I [risultati per finestra, dimensioni e pagina](../models/desktop-multiapp/metrics.json) includono le impronte degli ingressi e delle teste.

| Insieme | Modello | Identità PEF corrette | Estranei classificati PEF | Intersezione su unione mediana del riquadro |
|---|---|---:|---:|---:|
| Validazione | Distribuita | 260/382 | 19/390 | 0,953 |
| Validazione | Lineare | 351/382 | 2/390 | — |
| Validazione | Patch candidata | 352/382 | 3/390 | 0,958 |
| Controllo interno | Distribuita | 257/382 | 21/390 | 0,951 |
| Controllo interno | Lineare | 345/382 | 2/390 | — |
| Controllo interno | Patch candidata | 348/382 | 5/390 | 0,958 |
| Robustezza separata | Distribuita | 65/66 | 2/134 | — |
| Robustezza separata | Patch candidata | 51/66 | 14/134 | — |

**Come leggere il guadagno interno.** Delle 91 identificazioni corrette in più sul controllo, 90 riguardano `pef_altra`, cioè pagine PEF sulle quali astenersi dallo scatto. Sulle quattro famiglie da acquisire si passa da 244 a 245 su 250. Elenco scende da 69 a 66 su 69, Soggetti sale da 27 a 29 su 29, Fidi da 93 a 95 su 95 e Note rimane a 55 su 57. Un estraneo classificato PEF non implica automaticamente uno scatto. Il client richiede anche pagina di catalogo, inquadratura accettabile, visibilità e stabilità.

**Limite riscontrato.** Nei 200 monitor separati il calo maggiore riguarda le finestre libere, con 15 identità corrette su 25 contro 24. Sulle massimizzate si passa da 35 a 33 su 35 e sulle affiancate da 6 a 3 su 6. Per una prossima iterazione servono esempi nativi con altre cornici e un nuovo controllo indipendente. Le soglie di questa prova restano quelle scelte in validazione. I 200 monitor del controllo precedente e le 600 immagini di consultazione sono rimasti fuori dalla misura.

### Prova sul monitor Linux

[Procedura ripetibile](../bper-emulator/live_test_README.md#monitor-linux-isolato) con `BPERCaptureWorker`, monitor Xvfb 1920 × 1080, Xfce e Chromium. Un passaggio per combinazione su `sim-018`, scenario `careful-wide` con le soste predefinite da tre secondi. Il lettore usa la verità sintetica del simulatore. La misura riguarda la cattura. L’OCR e il pacchetto Windows richiedono prove separate.

| Finestra effettiva | Distribuita, soste giuste | Latenza mediana | Patch candidata, soste giuste | Latenza mediana |
|---|---:|---:|---:|---:|
| Larga 1912 × 1030 | 7/8 | 2,72 s | 8/8 | 2,65 s |
| Libera 1280 × 1025 | 8/8 | 2,62 s | 1/8 | 2,98 s |
| Massimizzata 1920 × 1053 | 7/7 | 2,74 s | 7/7 | 2,73 s |

In totale la distribuita acquisisce correttamente 22 soste su 23 e la candidata 16 su 23. Nessuna adozione con pagina errata o fuori catalogo. La prova separata su desktop, Mousepad, terminale, Thunar e impostazioni di Chromium dà zero scatti su 69 fotogrammi per la distribuita e su 80 per la candidata. Il conteggio comprende le transizioni.

Con la testa distribuita manca il tooltip Ipoteca della finestra larga. Gli otto fotogrammi della sosta nominano la famiglia Fidi e la sosta termina prima dello scatto. La durata del campionamento dipende anche dal carico della macchina. Durante parte della prova era attiva la suite Python. La mediana della candidata su finestra libera si riferisce all’unico scatto, la Nota.

Nelle sette soste perse dalla candidata in finestra libera tutti i 62 fotogrammi risultano interi. La quota di patch PEF è compresa tra 0,621 e 0,632, sopra la soglia 0,307. Con queste classi il motivo `SCARTO-fuori-processo` indica qui la scelta `pef_altra`, senza pagina acquisibile. Abbassare la soglia non cambia la classe vincente. La prossima verifica riguarda la confusione fra viste da acquisire e viste PEF escluse a zoom 110% con sfondo visibile.

Con `--both --dwell 5000` il blocco «Pratica diversa» ferma il client dopo Soggetti della seconda pratica. Nel passaggio strumentato, sotto carico, si contano 7 soste giuste, 5 mancate per stabilità e 4 interamente bloccate senza fotogrammi. Il blocco resta attivo. La separazione dei conteggi modifica solo la valutazione.

## Parole usate

| Parola | Significato |
|---|---|
| Fotogramma | L'immagine del monitor che il client cattura. |
| Patch | Un quadratino di 16 × 16 px dell'immagine ridotta a 512 px di larghezza. Uno schermo 16:9 ne ha 18 righe per 32 colonne, 576 in tutto. |
| Vettore (token) | I 384 numeri con cui DINOv3 descrive un'immagine o una patch. Il modello è fisso: nessuno lo riaddestra. |
| Vettore di classe | Il vettore che riassume l'immagine intera (il primo che DINOv3 restituisce). |
| Esempi | Il file `screen-references.json`: un vettore di classe per schermata d'esempio, con l'applicativo e la pagina che mostra. |
| Testa | Il file `screen-head.json`: due strati di pesi (384 → 512 → una uscita per classe) che leggono il vettore di una patch. Si addestra in pochi minuti su CPU. |
| Classe | Ciò che una patch può essere. Nella testa di oggi sono 6: fuori dal processo, Elenco pratiche (`screen 1`), Elenco soggetti (`screen 4`), Gestione fidi (`screen 5`), Note da richiesta (`screen 9`), PEF senza pagina di catalogo (Home, Ricerca). |
| Quota (`share`) | La frazione delle patch dello schermo che nominano il processo. |
| Soglia (`min_share`) | La quota minima perché lo schermo sia «del processo»: 0,163 nella testa di oggi. |
| Riquadro (`box`) | Dove sta la pagina, in frazioni dell'immagine letta (la finestra indicata dal sistema, se c'è, altrimenti il monitor): sinistra, alto, destra, basso. |

## Come funziona sul desktop

I nomi sono quelli del codice in `src/edge-agent/`.

1. **Il fotogramma.** `BPERCaptureWorker._grab_raw()` cattura il monitor e lo passa a `normalize_frame`. Con la testa nel pacchetto, l'immagine che riceve la testa è quella che prima riceveva il localizzatore: la finestra che il sistema indica, se c'è, altrimenti il monitor intero, anche quando lo sfondo è di un colore solo (`skip_background=True`). Vale per i fotogrammi automatici: uno scatto manuale su uno sfondo di un colore solo è inquadrato dal rilevatore dello sfondo senza leggere la testa, come prima. `_locate_window_in_frame` la legge con `observe_screen`, a meno che i pixel della finestra già trovata siano identici a quelli del fotogramma prima: allora vale la decisione di prima.
2. **Schermo vuoto.** `shows_nothing(image)` scarta un fotogramma bianco o di caricamento: nessuna risposta.
3. **Riduzione.** `DINOv3PageClassifier._screen_tensor()` porta l'immagine a 512 px di larghezza, l'altezza in proporzione arrotondata a multipli di 16 (al massimo 2048), e la normalizza come vuole il modello.
4. **Un passaggio del modello.** `observe_screen()` chiama `forward_features` una volta. Dal risultato prende il vettore di classe (posizione 0) e i vettori delle patch (dopo i vettori speciali, `num_prefix_tokens`), in ordine di righe per colonne.
5. **Esempi.** `ScreenReferences.match()` (`screen_recognizer.py`) toglie la media degli esempi, confronta per coseno e prende l'identità più frequente fra i 5 più simili; a parità vince la somma delle somiglianze.
6. **Testa.** `ScreenHead.read()` (`screen_head.py`):
   1. Centra e scala i vettori delle patch, applica il primo strato, una ReLU, il secondo strato e una softmax: per ogni patch, la probabilità di ogni classe.
   2. Una patch nomina il processo quando la sua classe più probabile non è «fuori dal processo».
   3. Quota = patch che nominano il processo / tutte le patch. Sotto la soglia lo schermo è «fuori dal processo» e non ha riquadro.
   4. Sopra la soglia, la pagina è la classe con la somma di probabilità più alta su quelle patch (esclusa «fuori dal processo»).
   5. Riquadro: le righe e le colonne che contengono almeno metà delle patch PEF della riga o colonna più piena; il rettangolo va dalla prima all'ultima.
7. **Decisione** (`screen_decision.py`, ADR 0071):
   1. Fuori dal processo, o PEF senza pagina di catalogo (Home, Ricerca): nessuna ricerca della finestra. Senza finestra di sistema la cattura va in pausa; dentro una finestra di sistema il fotogramma ha il motivo `SCARTO-fuori-processo` e non scatta. Uno scatto manuale (`_execute_manual_capture`) di uno schermo così è inquadrato dal localizzatore come prima della testa.
   2. Pagina di catalogo: il riquadro della testa, in pixel, viene agganciato ai bordi della finestra con `frame_window` (`window_finder.py`), come faceva il localizzatore col suo riquadro, prima sul monitor intero e, se la finestra risulta tagliata o l'aggancio parte dal bordo di un pannello in alto, di nuovo dentro l'area di lavoro (`frame_window_in_work_area`; nel secondo caso il taglio trovato lì conta solo se quella finestra si sovrappone per metà al riquadro): `work_area` toglie dal monitor un pannello o una barra delle applicazioni lungo il bordo alto o basso, la cui linea attraversa almeno il 97 % della larghezza e tocca entrambi i lati entro 96 px dal bordo. Lì il bordo del pannello in alto non conta come taglio, così una finestra appoggiata al pannello o massimizzata sotto di lui è presa; la barra in basso invece non vale come bordo, perché una finestra può passarle dietro. Se la finestra trovata prima ha ancora i bordi al loro posto (`edges_hold`) e il riquadro nuovo vi cade per almeno metà, resta quella.
   3. La finestra è accettata se si sovrappone al riquadro della testa almeno per metà (IoU ≥ 0,5, `HEAD_BOX_MIN_IOU`); altrimenti `SCARTO-inquadratura-discorde` e nessuno scatto. Una finestra tagliata o coperta (`assess_visibility`) aspetta di essere scoperta, come prima.
   4. `_detect_page` prende la pagina dalla decisione, con la quota come punteggio, e non interroga il router. La vista di Elenco e Gestione Fidi e, se le scritte la nominano, la pagina vengono poi dal testo (ADR 0065, 0066).
8. **Log.** `screen_monitor.decide` a ogni decisione nuova, `screen_monitor.shows` per gli esempi. Se la lettura fallisce, `screen_monitor.observe failed`: quel fotogramma non scatta e il successivo è letto di nuovo.

Tempo nel contenitore di prova (4 core): la testa da sola 2,5 ms per schermo; aggancio ai bordi 0,16 s di mediana sui 1.260 schermi PEF della misura dell'aggancio (0,14 s sui 263 schermi di catalogo su cui è misurato anche il localizzatore, che ne mette 1,59); cattura, decisione e pagina 0,24 s di mediana sul lotto 02, contro 1,76 s del percorso col localizzatore.

### Leggere le righe del log

```
screen_monitor.shows application=bper-pef page=screen 5 similarity=0.83 votes=5 located=screen 4
screen_monitor.decide application=bper-pef page=screen 4 share=0.61 box=0.17,0.17,0.67,0.70 reason=- framed=(200, 150, 800, 630)
```

- `application`, `page`: cosa vede lo schermo intero. `None` per un programma fuori dal processo; `page=None` con `application=bper-pef` vuol dire PEF ma non una pagina di catalogo.
- `similarity`, `votes`: coseno con l'esempio più simile e quanti dei 5 vicini votano quell'identità.
- `share`: quota di patch PEF. `box`: riquadro della pagina, `-` se lo schermo è fuori dal processo.
- `reason`: perché non scatta (`SCARTO-fuori-processo`, `SCARTO-inquadratura-discorde`, `SCARTO-testa-non-disponibile`), `-` se la pagina è accettata. `framed`: la finestra inquadrata, in pixel dell'immagine letta.
- `located` (riga degli esempi): la pagina accettata dalla decisione.

### Quando la testa manca o è rovinata

| Situazione | Cosa succede |
|---|---|
| `screen-head.json` assente | Nessuno scatto automatico; un avviso critico «Riconoscimento dello schermo non disponibile», una volta. Lo scatto manuale resta, inquadrato come prima della testa (sfondo uniforme o localizzatore). |
| File danneggiato, di un altro modello o larghezza (`geometry`), con vettori di un'altra lunghezza | Come sopra, e il log scrive `Screen head disabled: …` all'avvio. |
| La lettura fallisce durante la cattura | `screen_monitor.observe failed: …` nel log; quel fotogramma non scatta, il successivo è letto di nuovo. |

## Il file `screen-head.json`

In `src/edge-agent/assets/templates/bper/`, copiato nel pacchetto con gli altri file del router. JSON con:

| Campo | Contenuto |
|---|---|
| `geometry` | Modello, revisione dei pesi e larghezza (512) con cui la testa è stata addestrata. Deve coincidere con `screen_geometry()` del router, altrimenti il file è rifiutato. |
| `identities` | Per ogni classe, `[applicativo, pagina]`. La prima è sempre `[null, null]` (fuori dal processo). Le pagine sono le chiavi del catalogo (`screen 1`, ...), come negli esempi. |
| `min_share` | La soglia sulla quota. |
| `scale`, `centre` | Come centrare e scalare i vettori prima del primo strato. |
| `layers` | Pesi e bias di ogni strato, in float32 codificati in base64 con la loro forma. |
| `provenance` | SHA-256 del piano degli esempi e quanti esempi di addestramento e validazione. |

`read_head()` rifiuta un file senza campi, con pesi non finiti o che non si incastrano, una pagina senza applicativo, due classi uguali, una prima classe diversa da «fuori dal processo», una soglia fuori da (0, 1). Il router rifiuta anche una testa che legge vettori di lunghezza diversa da 384.

## Come è stata addestrata

Tutto con `tools/screen_head_corpus.py`, `tools/desktop_scenes.py`, `bper-emulator/capture_scene_pages.cjs` e `tools/train_screen_head.py`. Il modello DINOv3 resta fisso: si addestra solo la testa.

### Passo 1. Le pratiche e le schermate estranee

- **Pratiche PEF:** 46 pratiche sintetiche del simulatore, tutte di ruolo `addestramento` ([ADR 0027](adr/0044-corpus-emulatore-hd.md#adr-0027)). Le pratiche `controllo` servono solo alla prova finale, quelle `test` restano chiuse. Nessuna schermata reale.
- **Estranei:** una cartella con una sottocartella per gruppo di programmi (`<cartella>/<gruppo>/*.png`). Per la testa di oggi: ScreenSpot-Pro, ScreenSpot-v2 e WebSight (fonti e licenze in [ADR 0070](adr/0071-la-testa-decide-lo-scatto.md#fonti-delle-schermate-estranee)). Le pagine WebSight sono solo contenuto di una finestra (`--content-only`), mai un monitor intero.

### Passo 2. Il piano degli esempi

`python -m tools.screen_head_corpus` scrive `examples.jsonl` (un esempio per riga) e `captures.json` (le pagine da chiedere al simulatore).

- **Insiemi.** Pratiche e gruppi di estranei sono divisi per nome in tre insiemi, mai spezzati (`split_groups`): uno su quattro al controllo, uno su sei dei restanti alla validazione, il resto all'addestramento. Per la testa di oggi: 30, 5 e 11 pratiche.
- **Pagine per pratica** (`practice_pages`, `--per-page 10`): ogni pagina di catalogo 10 volte (con le viste 2 e 3 dell'elenco e i tooltip 6, 7, 8 dei fidi), 8 tra Home e Ricerca, più 4 schermate alla misura di controllo 1912 × 1012 (ADR 0049).
- **Scene** (`sample_scene`): monitor da 1152 a 3440 px in sei proporzioni; finestra massimizzata (40%), libera (45%), a metà schermo (15%); barre, pannelli laterali, barra di stato, barra delle applicazioni, barra di desktop remoto, quattro temi. La pagina ha almeno 860 × 420 px.
- **Estranei nelle scene.** Ogni schermata estranea intera compare come monitor; il 35% anche dentro una finestra disegnata, con le stesse cornici delle pagine PEF, perché la testa impari la pagina e non la cornice. Si aggiungono terminali a caratteri (6%) e desktop vuoti (3%).
- **Dietro la finestra.** Nel 35% delle finestre non massimizzate dietro c'è un altro programma estraneo dello stesso insieme.
- **Scala dello schermo** (`--scale`): ogni pratica può essere disegnata anche al 125% o al 150%. La testa di oggi è addestrata al 100%; le altre scale sono solo nel lotto 02.

### Passo 3. Catturare le pagine

`node bper-emulator/capture_scene_pages.cjs` apre il simulatore in Chrome e cattura ogni pagina **alla dimensione esatta** della finestra che la ospiterà, alla sua scala: mai una schermata ridimensionata (ADR 0049). Le pagine si incollano poi nella scena senza cambiarne la dimensione (`compose`).

### Passo 4. Calcolare i vettori

`python -m tools.train_screen_head embed` disegna ogni esempio, lo riduce come fa il desktop e salva per ogni insieme un file `<insieme>.npz` con il vettore di classe, i vettori delle patch e la classe di ogni patch. La classe di una patch è quella della pagina se almeno metà della patch cade dentro la pagina, altrimenti «fuori dal processo» (`patch_labels`). Al primo esempio il programma verifica che il suo vettore di classe coincida con quello del desktop (`embed_screen`). Circa 12 minuti per 3.000 schermi su 4 core.

### Passo 5. Addestrare

`python -m tools.train_screen_head fit` (`fit_classifier`, PyTorch su CPU):

1. Da ogni schermata PEF 64 patch sulla pagina e 64 fuori; da ogni estranea 256 patch.
2. Rete 384 → 512 → 6 con ReLU, AdamW, 12 epoche, lotti di 2.048 patch, pesi di classe limitati a 2. Seme fisso: la stessa esecuzione dà gli stessi pesi.
3. La stessa esecuzione addestra anche gli altri due candidati per confronto: una testa lineare sul vettore di classe e gli esempi nuovi.

### Passo 6. Soglia e scelta

1. **Soglia sulla validazione** (`tune_threshold`): la quota che costa meno, dove un estraneo accettato pesa come dieci schermate PEF rifiutate; a parità, il centro dell'intervallo più largo. Per la testa di oggi 0,163.
2. **Controllo, una volta** (`fit --control`): misura i candidati e applica la regola fissata prima (`choose`: meno estranei accettati, poi più identità giuste, poi il più semplice). La regola indicava la testa lineare (0 estranei contro 1); il proprietario ha scelto la testa per patch.
3. **Prova su un lotto nuovo** (`check`): la testa congelata, letta una volta sul lotto 02.

### Passo 7. Mettere la testa nel pacchetto

`fit --control` scrive `screen-head-patch.json` nel formato del desktop. Si copia in `src/edge-agent/assets/templates/bper/screen-head.json`; `tests/test_shipped_screen_head.py` verifica che si legga con la geometria del router e nomini solo pagine del catalogo.

## Misure

Contenitore cloud a 4 core, 16 dicembre 2026. «Giuste» vuol dire applicativo e pagina giusti.

| Insieme | Estranei presi per PEF | PEF riconosciute | Pagina giusta | Riquadro, IoU mediano |
|---|---|---|---|---|
| Controllo (11 pratiche, 992 estranei mai visti) | 1 / 992 | 572 / 572 | 561 / 572 | 0,95 |
| Lotto 01 (100 desktop sintetici, non cieco) | 0 / 54 | 45 / 46 | 45 / 46 | 0,946 |
| Lotto 02 (15 pratiche `controllo`, scala 100/125/150%, 1.594 estranei nuovi) | 0 / 1.594 | 1.440 / 1.440 | 1.410 / 1.440 | 0,952 |

Confronto sul lotto 02: gli esempi del pacchetto 4 estranei accettati e 1.111 pagine giuste; la testa lineare 1 e 1.367.

Col client vero (`_grab_raw` e `_detect_page`, router del pacchetto, nessuna finestra di sistema) su 150 schermi PEF e 150 di altri programmi del lotto 02 (ADR 0071):

| Percorso | Altri programmi acquisiti | PEF di catalogo acquisite | Pagina sbagliata acquisita | Bloccate come parziali | Tempo mediano |
|---|---|---|---|---|---|
| La testa decide, con l'area di lavoro | 0 / 150 | 120 / 136 | 2 | 13 | 0,22 s |
| La testa decide, senza l'area di lavoro | 0 / 150 | 92 / 136 | 0 | 40 | 0,24 s |
| Localizzatore e router (prima) | 85 / 150 | 106 / 136 | 12 | 25 | 1,76 s |

L'area di lavoro (`work_area`) serve quando l'aggancio sul monitor intero fa sembrare tagliata una finestra: senza, le finestre appoggiate a un pannello o massimizzate sotto di lui risultavano tagliate. Le regole dell'area di lavoro sono state messe a punto su questo stesso campione e sulle prove dal vivo, quindi 120 su 136 va confermato su schermi mai visti. Le 13 «parziali» rimaste sono intere (limite sotto). Dal vivo, su un desktop Linux con pannello in alto e Chromium vero sul simulatore, il client vero ha preso 8 soste giuste su 8 con la finestra larga sotto il pannello, 7 su 7 massimizzata, 7 su 8 con una finestra libera di 1280 × 1025 (la Nota presa come Gestione Fidi) e nessuno scatto su 186 fotogrammi di altri programmi. Prima dell'area di lavoro, su uno scenario più lungo con due pratiche, erano 0 su 16 e 4 su 14 ([ADR 0071](adr/0071-la-testa-decide-lo-scatto.md#verifica)). Gli errori di pagina della testa per patch sono scambi fra le tre pagine di dettaglio, 22 su 30 con la pagina alta meno di 500 px. Tabelle per colonna in [training](../src/training/README.md#testa-dello-schermo-intero).

## Rifare o aggiornare la testa

Dalla radice del repository, nell'ambiente con torch e timm, con i pesi DINOv3 in `models/dinov3` (o `EDGE_AGENT_MODELS_DIR`).

1. Avvia il simulatore (`bper-emulator/README.md`); per le pratiche generate aggiungi `--profiles`.
2. Prepara la cartella degli estranei, una sottocartella per gruppo, e un file con le chiavi delle pratiche (una per riga, solo ruolo `addestramento`).
3. Scrivi il piano:
   ```bash
   python -m tools.screen_head_corpus --url http://127.0.0.1:8765 --practices pratiche.txt \
       --extraneous <estranei> --content-only websight --out <corpus>
   ```
4. Cattura le pagine:
   ```bash
   node bper-emulator/capture_scene_pages.cjs --url http://127.0.0.1:8765 --plan <corpus>/captures.json --out <corpus>/captures
   ```
5. Calcola i vettori: `python -m tools.train_screen_head embed --corpus <corpus> --extraneous <estranei> --out <vettori>`.
6. Addestra e leggi la validazione: `python -m tools.train_screen_head fit --corpus <corpus> --embeddings <vettori> --out <esito>`. Qui si cambia ciò che serve, guardando solo la validazione.
7. Congela il codice in un commit, poi leggi il controllo una volta: aggiungi `--control` al comando del passo 6.
8. Misura su un lotto nuovo, mai letto (pratiche di ruolo `controllo`, scene con un altro `--seed`, estranei di fonti nuove), con `--lot` al passo 3 e `check` alla fine. Vedi la sezione in [training](../src/training/README.md#testa-dello-schermo-intero).
9. Copia `<esito>/screen-head-patch.json` in `src/edge-agent/assets/templates/bper/screen-head.json`, aggiorna l'ADR con le misure e fai girare i test della testa, del router e della cattura. La testa decide lo scatto (ADR 0071): rifai anche la prova col client vero su un lotto nuovo prima di distribuirla.

### Aggiungere una pagina o un applicativo

La testa conosce solo le classi con cui è stata addestrata: una pagina nuova la chiama «fuori dal processo» o «PEF senza pagina» finché non si riaddestra, e poiché la testa decide lo scatto il desktop non la acquisisce in automatico (resta lo scatto manuale).

1. Aggiungi la pagina a `PAGES`, `STEP_PAGE` e `PAGE_KEY` in `tools/screen_head_corpus.py`, con la chiave che ha nel catalogo del desktop (`assets/workflow.json`).
2. Un applicativo nuovo vuole anche schermate catturate in modo nativo, come le pagine del simulatore, e un nome applicativo nelle classi.
3. Rifai i passi 3-9.

Gli esempi della 0067 restano il modo di riconoscere un applicativo nuovo senza addestrare nulla: si aggiungono schermate e si ricostruisce `screen-references.json` con `tools/build_screen_references.py`.

## Cambiare modello

La testa legge i vettori di DINOv3 ViT-S/16 e solo quelli: `geometry` e la lunghezza dei vettori lo impongono. Per provarla su un altro modello a immagini che dia un vettore per patch (per esempio DINOv2):

1. Fai calcolare i vettori al nuovo modello nel desktop (`dinov3_router.py`, `screen_geometry()`) e nello strumento (`Embedder` in `tools/train_screen_head.py`).
2. Rifai i passi 5-9 di [«Rifare o aggiornare la testa»](#rifare-o-aggiornare-la-testa) sugli stessi esempi: il piano e le catture non cambiano.
3. Confronta con le misure di questa pagina, per colonna, e scrivi un ADR.

Un modello che legge testo (LiLT) o righe (OCRia-nano, PP-OCR) non descrive l'immagine e non può fare da base alla testa.

## Limiti

- Le misure sono su desktop sintetici e su un desktop Linux virtuale con Chromium. Nessuna postazione vera, nessun Chrome su Windows 11. Eppure la testa decide lo scatto: è il rischio accettato dal proprietario (ADR 0071).
- Finestre intere fermate come parziali: 13 su 136 nella prova col client vero (40 senza l'area di lavoro): 5 finestre affiancate a metà schermo, giudicate tagliate al lato del monitor; 4 finestre libere con un lato giudicato coperto; 3 finestre libere agganciate fino al bordo del monitor; 1 finestra massimizzata con un pannello laterale. Una finestra che l'aggancio fa arrivare dentro la barra in basso resta parziale. Va contato su schermi veri.
- Una Nota o un Elenco Soggetti possono essere letti come Gestione Fidi: 2 su 136 sul lotto 02, entrambe finestre massimizzate su monitor piccoli con un pannello laterale, e la Nota in una finestra libera di 1280 × 1025 dal vivo.
- La testa nomina la famiglia di pagine, non la vista (1, 2, 3 o 5-8): la vista resta al testo (ADR 0065).
- Pagine basse (meno di 500 px) confondono le tre pagine di dettaglio.
- Scale dello schermo diverse dal 100% e zoom del browser non sono nell'addestramento.
- Gli estranei sono schermate pubbliche di programmi commerciali (vedi ADR 0070).
