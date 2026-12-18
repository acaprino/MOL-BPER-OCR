# Riconoscere lo schermo intero: esempi e testa per patch

Per confrontare le teste usare la [verifica appaiata della cattura](adr/0078-verifica-cattura-pef.md). Include il contenuto del ritaglio, le finestre piccole e il percorso fino all’accodamento. I confronti storici qui sotto restano riferiti alle revisioni indicate.

Il client osserva la finestra indicata dal sistema o il monitor intero. La [decisione sullo scatto](adr/0071-la-testa-decide-lo-scatto.md) distingue la testa attiva dagli esempi in osservazione. Per i nuovi candidati seguire il [contratto desktop-multiapp](adr/0077-desktop-multiapp.md) e i [comandi di training](../src/training/README.md#testa-dello-schermo-su-desktop-multiapp).

## Riconoscimento dei layout PEF

Per la beta MOL, dare precedenza alle finestre massimizzate o grandi e stabili, anche dentro un desktop remoto. Questo è l’ordine di intervento e di collaudo per ogni modifica alla testa DINOv3 o all’inquadratura. Tutti i layout restano supportati.

| Priorità | Layout PEF | Scatti corretti della candidata | Obiettivo sullo stesso campione |
|---|---|---:|---|
| **P0** | Finestra massimizzata | 236/236 | Mantenere il 100% |
| **P0** | Finestra grande, almeno il 75% del monitor | 394/394 | Mantenere il 100% |
| **P1** | Finestra media, dal 45% a meno del 75% | 80/85 | Recuperare le 5 viste affiancate e raggiungere il 100% |
| **P2** | Finestra piccola, meno del 45% | 116/116 | Mantenere il 100% |
| **P2** | Finestra con pannello laterale | 66/66 | Mantenere il 100% |

Le fasce misurano la superficie visibile della pagina PEF annotata rispetto al monitor intero. In una sessione remota a tutto schermo, PEF può occupare solo metà del monitor. In quel caso la pagina rientra nella fascia media. Massimizzazione e pannello laterale si rilevano anche per le finestre già contate per dimensione. I conteggi delle cinque righe quindi non si sommano.

**Zero regressioni in ogni layout.** Confrontare gli stessi fotogrammi prima e dopo la modifica. Ogni scatto valido deve conservare la pagina e il ritaglio completo. Un solo scatto perso, un ritaglio valido cambiato o un nuovo errore blocca la modifica, anche se il totale migliora. Ridurre i falsi scatti verso zero in tutte le fasce.

I [risultati del 18 dicembre 2026](../models/pef-beta/compact/README.md#conservazione-delle-finestre-medie-e-grandi) riguardano la **candidata sperimentale** su 1.426 fotogrammi sintetici del monitor intero. I falsi scatti sono scesi da 34 a 9 su 831 schermate da ignorare. La testa distribuita resta invariata. Il [collaudo sul dispositivo MOL](playbook-edge-agent.md#controlli-ripetibili-per-la-beta-pef) resta aperto.

## In breve

1. Il fotogramma dello schermo intero entra **una volta** in DINOv3 ViT-S/16, il modello a immagini che il desktop usa già per il router, largo 512 px e alle sue proporzioni.
2. DINOv3 restituisce un vettore di 384 numeri per l'immagine intera (il **vettore di classe**) e uno per ogni quadratino di 16 × 16 px (le **patch**).
3. **Gli esempi** (ADR 0071) confrontano il vettore di classe con quelli di schermate d'esempio e rispondono con l'etichetta più frequente fra le 5 più simili.
4. **La testa** (ADR 0071) è una piccola rete addestrata che dà a ogni patch una classe: «fuori dal processo» oppure una pagina della PEF. Se abbastanza patch nominano la PEF, lo schermo mostra la PEF; la pagina è quella più probabile su quelle patch; dove stanno, dice il riquadro della pagina.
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
   4. `_detect_page` usa la risposta ammessa. Sui soli dettagli PEF un segno univoco di Navigatore o scheda può correggerla (`screen_monitor.detail`). Il [testo](adr/0050-vista-gestione-fidi-letta-dal-testo.md) può poi precisare la vista o correggere la pagina sullo stesso lato della pratica.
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

Questa ricetta ricostruisce la testa storica `7f0730d5…`. I comandi per quel corpus, incluso `fit --control`, non valgono per `desktop-multiapp`. Il nuovo ingresso usa solo `examples.jsonl` e sceglie in validazione.

Tutto con `tools/screen_head_corpus.py`, `tools/desktop_scenes.py`, `bper-emulator/capture_scene_pages.cjs` e `tools/train_screen_head.py`. Il modello DINOv3 resta fisso: si addestra solo la testa.

### Passo 1. Le pratiche e le schermate estranee

- **Pratiche PEF:** 46 pratiche sintetiche del simulatore, tutte di ruolo `addestramento` ([ADR 0027](adr/0027-ogni-pratica-ha-un-ruolo.md)). Le pratiche `controllo` servono solo alla prova finale, quelle `test` restano chiuse. Nessuna schermata reale.
- **Estranei:** una cartella con una sottocartella per gruppo di programmi (`<cartella>/<gruppo>/*.png`). Per la testa di oggi: ScreenSpot-Pro, ScreenSpot-v2 e WebSight (fonti e licenze in [Fonti delle schermate estranee](#fonti-delle-schermate-estranee)). Le pagine WebSight sono solo contenuto di una finestra (`--content-only`), mai un monitor intero.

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

Sul lotto 02 i due metodi di classificazione dello schermo intero presenti nel client hanno ottenuto i risultati seguenti. La terza riga riporta separatamente il candidato sperimentale.

| Metodo | Ruolo nel client | Pagine corrette su 1.440 | Estranei accettati su 1.594 |
|---|---|---:|---:|
| Testa DINOv3 sulle patch | Metodo ufficiale e primario | 1.410 | 0 |
| Confronto per esempi | Secondo per qualità fra i due metodi del client, solo diagnostico | 1.111 | 4 |
| Testa lineare sul vettore globale | Candidato sperimentale escluso dal client | 1.367 | 1 |

Gli estranei accettati in questa tabella sono schermate che il singolo metodo ha classificato come PEF. Il voto degli esempi viene registrato nel log e non provoca acquisizioni.

Col client vero (`_grab_raw` e `_detect_page`, router del pacchetto, nessuna finestra di sistema) su 150 schermi PEF e 150 di altri programmi del lotto 02 (ADR 0071):

| Percorso | Altri programmi acquisiti | PEF di catalogo acquisite | Pagina sbagliata acquisita | Bloccate come parziali | Tempo mediano |
|---|---|---|---|---|---|
| La testa decide, con l'area di lavoro | 0 / 150 | 120 / 136 | 2 | 13 | 0,22 s |
| La testa decide, senza l'area di lavoro | 0 / 150 | 92 / 136 | 0 | 40 | 0,24 s |
| Localizzatore e router (prima) | 85 / 150 | 106 / 136 | 12 | 25 | 1,76 s |

L'area di lavoro (`work_area`) serve quando l'aggancio sul monitor intero fa sembrare tagliata una finestra: senza, le finestre appoggiate a un pannello o massimizzate sotto di lui risultavano tagliate. Le regole dell'area di lavoro sono state messe a punto su questo stesso campione e sulle prove dal vivo, quindi 120 su 136 va confermato su schermi mai visti. Le 13 «parziali» rimaste sono intere (limite sotto). Dal vivo, su un desktop Linux con pannello in alto e Chromium vero sul simulatore, il client vero ha preso 8 soste giuste su 8 con la finestra larga sotto il pannello, 7 su 7 massimizzata, 7 su 8 con una finestra libera di 1280 × 1025 (la Nota presa come Gestione Fidi) e nessuno scatto su 186 fotogrammi di altri programmi. Prima dell'area di lavoro, su uno scenario più lungo con due pratiche, erano 0 su 16 e 4 su 14. Gli errori di pagina della testa per patch sono scambi fra le tre pagine di dettaglio, 22 su 30 con la pagina alta meno di 500 px. Tabelle per colonna in [training](../src/training/README.md#testa-dello-schermo-intero).

## Rifare o aggiornare la testa

Per i nuovi candidati usare [il trainer su desktop-multiapp](../src/training/README.md#testa-dello-schermo-su-desktop-multiapp). La procedura seguente riguarda la riproduzione sui lotti originali.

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
9. Prima della distribuzione ripetere la prova col client reale su un lotto nuovo e documentare le misure nella [scheda dei modelli](../models/README.md). Solo per una promozione deliberata copiare `<esito>/screen-head-patch.json` in `src/edge-agent/assets/templates/bper/screen-head.json` e ripetere le prove di testa, router e cattura.

### Aggiungere una pagina o un applicativo

La testa conosce solo le classi con cui è stata addestrata: una pagina nuova la chiama «fuori dal processo» o «PEF senza pagina» finché non si riaddestra, e poiché la testa decide lo scatto il desktop non la acquisisce in automatico (resta lo scatto manuale).

1. Aggiungi la pagina a `PAGES`, `STEP_PAGE` e `PAGE_KEY` in `tools/screen_head_corpus.py`, con la chiave che ha nel catalogo del desktop (`assets/workflow.json`).
2. Un applicativo nuovo vuole anche schermate catturate in modo nativo, come le pagine del simulatore, e un nome applicativo nelle classi.
3. Per un nuovo candidato seguire il [contratto desktop-multiapp](adr/0077-desktop-multiapp.md) e aggiornare classi, dati ammessi e misure. I passi 3–9 sopra riproducono il percorso originale.

Aggiungere esempi consente di osservare una nuova classe in `screen_monitor.shows`. Per acquisirla automaticamente occorre riaddestrare e verificare la testa.

## Cambiare modello

La testa richiede i vettori di DINOv3 ViT-S/16. Il router verifica `geometry` e la lunghezza dei vettori. Per valutare in futuro un modello diverso che produca un vettore per patch, seguire questa procedura.

1. Fai calcolare i vettori al nuovo modello nel desktop (`dinov3_router.py`, `screen_geometry()`) e nello strumento (`Embedder` in `tools/train_screen_head.py`).
2. Rifai i passi 5-9 di [«Rifare o aggiornare la testa»](#rifare-o-aggiornare-la-testa) sugli stessi esempi: il piano e le catture non cambiano.
3. Confronta con le misure di questa pagina, per colonna, e scrivi un ADR.

Un modello che legge testo (LiLT) o righe (OCRia-nano, PP-OCR) non descrive l'immagine e non può fare da base alla testa.

## Limiti

- Le misure sono su desktop sintetici e su un desktop Linux virtuale con Chromium. Nessuna postazione vera, nessun Chrome su Windows 11. Eppure la testa decide lo scatto: è il rischio accettato dal proprietario (ADR 0071).
- Finestre intere fermate come parziali: 13 su 136 nella prova col client vero (40 senza l'area di lavoro): 5 finestre affiancate a metà schermo, giudicate tagliate al lato del monitor; 4 finestre libere con un lato giudicato coperto; 3 finestre libere agganciate fino al bordo del monitor; 1 finestra massimizzata con un pannello laterale. Una finestra che l'aggancio fa arrivare dentro la barra in basso resta parziale. Va contato su schermi veri.
- Una Nota o un Elenco Soggetti possono essere letti come Gestione Fidi: 2 su 136 sul lotto 02, entrambe finestre massimizzate su monitor piccoli con un pannello laterale, e la Nota in una finestra libera di 1280 × 1025 dal vivo.
- La testa nomina la famiglia di pagine, non la vista (1, 2, 3 o 5-8): la vista resta al testo (ADR 0050).
- Pagine basse (meno di 500 px) confondono le tre pagine di dettaglio.
- Scale dello schermo diverse dal 100% e zoom del browser non sono nell'addestramento.
- Gli estranei sono schermate pubbliche di programmi commerciali (vedi ADR 0071).

## Fonti delle schermate estranee

Per la testa versionata il proprietario ha accettato queste fonti il 16 dicembre. La provenienza delle immagini e la licenza d’uso dei programmi rappresentati vanno valutate separatamente.

| Raccolta | Licenza dichiarata (Hugging Face, 16 dicembre 2026) | Uso |
|---|---|---|
| ScreenSpot-v2 (`OS-Copilot/ScreenSpot-v2`) | Apache 2.0 | addestramento, validazione, controllo |
| ScreenSpot-Pro (`likaixin/ScreenSpot-Pro`) | MIT | addestramento, validazione, controllo |
| WebSight (`HuggingFaceM4/WebSight`) | CC BY 4.0, chiede l'attribuzione | addestramento, validazione, controllo; altre righe nel lotto 02 |
| OmniACT (`Writer/omniact`) | MIT | solo il lotto 02, mai nell'addestramento |

Le licenze sono quelle dichiarate dalle raccolte. Le schermate di ScreenSpot e OmniACT mostrano programmi commerciali: il diritto sulle immagini dei programmi ritratti non è chiarito dalle licenze delle raccolte. Terminali e desktop vuoti sono disegnati dal codice (`tools/desktop_scenes.py`).


## Diagnostica del 15 dicembre 2026

### Viste dell’Elenco e cornici

Prova del percorso con classificatore da 448 px e localizzatore prima dell’adozione della testa dello schermo. Le 432 finestre combinano 18 immagini (due pratiche, tre viste, tre dimensioni) con 24 barre (quattro temi, tre altezze, preferiti presenti o assenti). Prima della modifica, la vista 3 era letta come 2 in 76 casi su 144. A 1920 px lo scorrimento era di 143–182 px e il tooltip di circa 140 × 36 px. Margine fra viste 0–3 contro 14–28 verso «altro BPER».


Misura del 15 dicembre, nel contenitore di sviluppo, con cornici disegnate e non con programmi veri: sei pagine di una pratica sintetica a 1912 × 1012 (le tre viste dell'Elenco, Soggetti, Gestione Fidi, Note) dentro sei cornici (pannello a sinistra da 48 e da 280 px sotto una barra, pannello a destra da 360 px, barra di stato in basso, cornice di un applicativo desktop con titolo, menu, bordi e barra di stato, solo pannello a sinistra) in tre temi, 108 finestre.

- **Pagina.** Giusta in 98 finestre con il ritaglio aggiornato e in 96 con il router di prima. Le 10 sbagliate lo erano già, e hanno due cause:
  - una pagina Note con un pannello a sinistra è chiamata «Elenco Soggetti» in 7 finestre su 9, in 6 delle quali il riquadro trovato è esatto. Nel caso controllato la testa, sul riquadro, risponde Note con punteggio 1,0. Ma dentro la finestra del sistema una pagina che tocca il bordo destro e inferiore è trattata come una finestra tagliata dal monitor, e il confronto per le finestre parziali (`classify_detailed_aligned`) risponde Soggetti;
  - un Elenco con un pannello scuro a destra è chiamato «Gestione Fidi» in 3 finestre: il riquadro comprende il pannello.
- **Riquadro nelle 108 finestre.** Con cornici scure e grigie il ritaglio era esatto in 41/72 casi e includeva parte della cornice negli altri 31. Con cornice chiara la pagina era tagliata in 21/36 casi.

**Prova delle 432 finestre con barre.**

- **Prima e dopo, sulle stesse 432 finestre.** Prima: 132 viste sbagliate, 5 delle quali «Gestione Fidi». Dopo: la pagina è Elenco Pratiche in 432 su 432 e la regola nomina la vista giusta in tutte le 18 schermate. Con il solo ritaglio, senza la regola, la testa sbaglierebbe ancora 59 viste, 46 delle quali una vista 3 letta come 2: per questo servono entrambe le parti.
- **Ritaglio.** Con le barre scura, blu e grigia il localizzatore trova il bordo fra barra e pagina al pixel in 324 finestre su 324. Con la barra chiara non lo trova: in 102 finestre su 108 il router legge la finestra intera come prima, e nelle altre 6 (barra da 96 px a 1920 × 1072) restituisce un sotto-riquadro della pagina, come già faceva prima di questa decisione. Il lettore del desktop, sul fotogramma così come gli arriva in questi 108 casi (la finestra intera in 102, il sotto-riquadro in 6), nomina la vista giusta in tutti.
- **Altre pagine.** Soggetti, Gestione Fidi e Note di due pratiche a 1912 × 1012 sotto le stesse 24 barre, 144 finestre: la pagina è giusta in tutte, prima e dopo, e il ritaglio non entra mai nella pagina. Parte dall'inizio della pagina in 123 finestre e da un bordo interno alla barra in 6 (resta in alto una parte della barra da 128 px). Nelle altre 15, con la barra chiara, il localizzatore restituisce come prima un riquadro senza gli ultimi 47 px a destra.
- **Regola sul testo, emulatore.** 263 schermate di 11 pratiche sintetiche a 18 dimensioni di finestra, da 848 × 679 a 2560 × 1313, lette dal lettore del desktop: 252 viste giuste. Le 11 sbagliate non contengono la differenza: 7 viste 2 a 2560 px, dove la tabella entra intera e l'immagine è quella della vista 1, e 4 viste 3 a 848 px, dove la finestra taglia il tooltip.
- **Regola sul testo, schermate reali.** 48 schermate dell'Elenco delle pratiche di addestramento e di controllo dell'archivio (`data/dataset`), usate come riscontro di fedeltà e non come dati di un modello (ADR 0044). Le 5 con il tooltip dell'evidenza B sono vista 3. Le 9 con un altro tooltip non lo sono. Le 10 senza `N°` né `Tipo` intero in intestazione sono vista 2, le altre 33 vista 1.

### Applicativo, pagina e fase dal testo

Tutte le misure sono fatte nel contenitore di sviluppo, con il lettore del desktop (rilevatore e OCRia-nano, senza LiLT). Non sostituiscono la misura sui lotti di controllo e di test su Modal né la prova sul client Windows, che restano da fare.

- **Emulatore, pagine nude.** 102 schermate: due pratiche sintetiche, le nove viste (una pratica non ha la vista 7), sei dimensioni di finestra da 1280 × 897 a 2560 × 1313. Applicativo 102 su 102, pagina 102 su 102. La fase coincide con quella che il Navigatore dell'emulatore disegna in 66 pagine di pratica su 66 (Soggetti sotto Verifica Preliminare, Gestione Fidi e Note sotto Istruttoria); le 36 dell'Elenco non hanno fase.
- **Emulatore, dentro altre finestre.** 17 pagine (otto viste a 1912 × 1012, nove a 1366 × 768) dentro sei cornici disegnate (barra in alto, pannello a sinistra da 48 e da 280 px, pannello a destra da 360 px, barra di stato, cornice di un applicativo desktop), chiare e scure: 204 finestre. Applicativo, pagina e fase giusti in 204 su 204. Sono le cornici in cui il confronto visivo precedente misurava la pagina sbagliata dall'immagine.
- **Schermate reali.** 149 schermate delle pratiche di addestramento e di controllo dell'archivio (`data/dataset`), usate come riscontro di fedeltà e non come dati di un modello (ADR 0044). Le 144 della PEF sono riconosciute come PEF, le 5 della Scheda Privati no. La pagina è giusta in 142 e non nominata in 2 (Note scorse oltre il titolo); nessuna è sbagliata. La fase è letta in 88 pagine di pratica su 96: Soggetti 16 volte sotto Verifica Preliminare e una sotto Istruttoria, Gestione Fidi e Note sotto Istruttoria. L'archivio non ha la fase fra i suoi valori: queste letture non sono confrontate con una verità.
- **Altri programmi, disegnati.** Due schermate di terminale (un menu e un'interrogazione anagrafica), con regole scritte come dati nello strumento di misura, sono riconosciute con la loro pagina. Una finestra di Word e un desktop vuoto non sono di nessun applicativo. Sono disegni, non programmi veri.
- **Tempo.** Il riconoscimento su una lettura già fatta costa 23 ms in mediana e 61 al massimo, su 251 letture.

### Vicini sul token globale

Tutto eseguito il 15 dicembre 2026 in un contenitore cloud a 4 core, non su Modal né sul PC di collaudo.

- **Esempi:** 826 schermate. 670 pagine PEF dell'emulatore (pratiche da sim-010 a sim-015): dentro Chrome vero a schermo intero, massimizzato e no, chiaro e scuro, e dentro cornici disegnate a caso. 156 schermate estranee: siti in Chrome, programmi Windows della raccolta pubblica ScreenSpot (licenza Apache 2.0), un terminale.
- **Prova:** 1.438 schermi mai visti, con il classificatore per esempi dalla cartella di schermate alla risposta del classificatore.

| Gruppo | Schermi | Giusti | Estranei presi per PEF | PEF non riconosciute |
|---|---|---|---|---|
| PEF in cornici disegnate mai viste (altre pratiche e misure) | 975 | 975 | | 0 |
| PEF in Chrome (altre pratiche, anche 1366 e 2560 px) | 49 | 47 | | 0 |
| PEF reali, schermate della banca | 144 | 142 | | 2 |
| Altri siti in Chrome (siti mai visti) | 72 | 72 | 0 | |
| Schermate in stile AS/400 in un terminale | 40 | 40 | 0 | |
| Terminale con altro dentro | 9 | 9 | 0 | |
| Programmi Windows | 66 | 66 | 0 | |
| Programmi macOS (sistema mai visto) | 78 | 78 | 0 | |
| Scheda Privati reale (applicativo mai visto) | 5 | 5 | 0 | |
| **Totale** | **1.438** | **1.434** | **0** | **2** |

- **Tempo:** 114 ms di mediana a schermo, ridimensionamento compreso. Il file di esempi si costruisce in 115 s.

Nel sottogruppo di 463 con 290 riferimenti il confronto DINOv3 dava 449 risposte esatte contro 429 della prova LiLT con testa, circa 1,3 s con OCR. LiLT scambiava 20 Note su 144 schermi reali con Fidi e accettava 9 terminali su 40. Sulle 975 pagine in cornice la prima testa lineare dava 975 pagine corrette ma accettava un programma estraneo. Il primo esperimento sulle patch dava 969 pagine e 792 riquadri utili. I risultati riguardano versioni e campioni diversi dalla testa poi adottata.

## Localizzazione e dettagli del 16 dicembre 2026

Nel lotto 02 la testa dava 475/480, 468/480 e 467/480 per scala 100%, 125% e 150%. Per finestra libera 495/507, affiancata a metà 73/75, massimizzata 662/678. Sotto 1100 px di larghezza 58/61. Quota massima estranea 0,117 e minima PEF 0,208 contro soglia 0,163.

Sul campione con seme 7 la zona agganciata aveva IoU mediana 0,96 e 16 casi sotto 0,5 fra 1.108 pagine di catalogo su 1.260 schermi PEF. Sul sottoinsieme del localizzatore (263 pagine su 300 schermi), 15 mancanti e 33 sotto 0,5, mediana 0,92 sulle 248 trovate. Nei due gruppi critici l’aggancio della testa raggiungeva mediane 0,98 e 0,91, con 0,14 s contro 1,59 s sui 263 casi. Il confronto del client nella sezione Misure usa seme 11. Dei 13 falsi blocchi, cinque erano affiancamenti, quattro coperture apparenti, tre agganci fino al monitor e uno un pannello laterale. Senza tolleranza di 6 px si passava da 120 a 101 acquisizioni.

### Recupero dei bordi e correzione del dettaglio

| Nuove scene di sviluppo | Prima | Dopo |
|---|---:|---:|
| 35 libere, 74 massimizzate, 23 affiancate | 119/132 | 132/132 |
| 40 massimizzate da 1280 × 720 a 1512 × 944, quattro livelli di zoom | 23/40 | 37/40 |

Sono prove diagnostiche sulla pratica sintetica `sim-006`. Le uscite originali della testa sono state rigiocate sulle stesse immagini. Nel primo gruppo tutte le 13 finestre fermate sono recuperate. Nel secondo, nove errori di pagina e cinque blocchi sono risolti. Restano due parziali e un’astensione. Questi gruppi sono diversi dal lotto 02 dell’ADR 0071. Il [lotto multiapplicativo (serie v2 in desktop-multiapp)](../data/desktop-multiapp/README.md) riporta separatamente il controllo sulle altre applicazioni.

### Finestre affiancate accanto a un’altra finestra

Le scene di `tools.desktop_scenes` mettono accanto a una finestra affiancata soltanto lo sfondo. Nella prova della sera del 16 dicembre la pagina occupa metà, un terzo, due terzi, un quarto o tre quarti del monitor, a sinistra o a destra. Accanto c’è una seconda finestra dello stesso programma, con le barre allineate a quelle della pagina, oppure la finestra di un altro programma. La testa è simulata dal riquadro della pagina. Il conteggio riguarda 236 scene con seed mai usati durante la correzione.

| Cornice della pagina | Prima | Dopo |
|---|---:|---:|
| Intera | 98 | 142 |
| Acquisita con un riquadro diverso dalla pagina | 61 | 39 |
| Persa | 77 | 55 |

Nessuna scena intera è peggiorata. Quattro scene prima perse ora prendono la finestra insieme al suo pannello laterale. Sugli 800 desktop del [precedente lotto mutui-desktop](../data/desktop-multiapp/README.md) nessuna delle 284 cornici delle pagine del catalogo cambia. Le regressioni sono in `test_window_finder.py`.

### Limiti dei bordi

La correzione dipende dai contrasti e dalla disposizione attuale di PEF. Una variante grafica può togliere il riscontro. Una cornice del contenuto e una vera finestra sovrapposta possono avere bordi simili. Conservare casi negativi di trascinamento, copertura e barra in primo piano e verificare sul client Windows prima della distribuzione. Gli [indici delle registrazioni](../data/recordings-index/README.md) documentano cosa riprodurre nel simulatore. Rimangono fuori dal training i fotogrammi con dati reali.

Se una delle due finestre affiancate non ha bordo, il suo contenuto tocca l’altra finestra e il divisore può non vedersi. Nella prova serale la pagina resta unita all’altra finestra o va persa in 46 delle 80 scene di quel tipo, prima e dopo la correzione.

### Prova Linux del 16 dicembre

Su Xvfb 1920 × 1080 con Xfce e Chromium, il worker legge l’intero monitor con `mss`. Il simulatore esegue `careful-wide` limitato a `sim-018`. Il lettore oracolo serve a isolare decisione e inquadratura dall’OCR.

| Finestra | Soste giuste, macchina libera | Latenza mediana | Soste giuste, esecuzione concorrente |
|---|---:|---:|---:|
| Libera | 8/8 | 2,54 s | 2/8 |
| Larga sotto il pannello | 8/8 | 2,44 s | 7/8 |
| Massimizzata | 7/7 | 2,46 s | 7/7 |

Nessuna pagina errata in queste due serie. La prima esecuzione ha condiviso risorse con altri lavori per parte della prova. Le sette mancate sotto carico restano un limite di tempestività da misurare sul dispositivo di destinazione. Nella prova locale isolata precedente alla correzione la finestra libera aveva già ottenuto 8/8. Lo scambio di pagina è stato riprodotto nelle scene sintetiche più piccole. Il blocco cambio pratica è rimasto attivo. Nessuna verifica su ZIP Windows.
