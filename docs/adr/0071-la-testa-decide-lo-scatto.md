# 0071 — DINOv3 sul monitor intero e decisione di cattura

**Stato** · Proposta implementata su indicazione del responsabile  
**Origine** · 16/12/2026 · **Revisione** · 17/12/2026  
**ID assorbiti** · 0067, 0070

## Motivazione e scelta

La testa per patch decide l’ammissione allo scatto automatico. Il modello per esempi rimane in osservazione. L’assenza di una testa valida disabilita l’automatismo. Il percorso manuale mantiene il proprio inquadramento. Il segno attivo può correggere solo un dettaglio già ammesso, come specificato nella 0042.

## Conseguenze e limiti

Tenere distinti la pagina proposta, i pixel visibili e l’identità della pratica letta dopo lo scatto. La scelta di un nuovo candidato richiede la validazione della 0077. Le precedenti prove di sola osservazione sono storiche.

<a id="adr-0071"></a>

## La testa dello schermo decide lo scatto automatico

- **Cambia:** [0066](0066-applicativo-pagina-e-fase-letti-dal-testo.md): quando il testo non nomina la pagina, lo scatto tiene quella della testa e non più quella del router
- **Scheda:** [EA-04](../problemi-edge-agent.md#ea-04)
- **Guida tecnica:** [Riconoscere lo schermo intero](../riconoscimento-schermo-intero.md)

### Contesto

La 0070 ha messo nel desktop una testa che legge lo schermo intero per patch e dice se mostra il processo, quale pagina e dove; la sua risposta andava solo nel log. Il 16 dicembre 2026 il proprietario ha scelto «Far decidere subito alla testa»: una nuova PR in cui la testa decide se lo schermo è PEF e dove sta la pagina, sapendo che non è mai stata misurata su schermi veri, e con questo ha detto sì alle fonti delle schermate estranee della 0070.

Fino alla 0070 lo scatto automatico dipendeva dal localizzatore del router: una seconda passata di DINOv3 sul monitor cerca la finestra (`locate_window`), la sua testa da 448 px nomina la pagina nel ritaglio. Sul lotto 02 (sotto) quel percorso ha preso per pagine PEF 85 schermi di altri programmi su 150.

### Decisione

1. **La testa legge per prima.** A ogni fotogramma automatico nuovo il client passa alla testa l'immagine che prima passava al localizzatore: la finestra che il sistema indica, oppure il monitor intero. Anche un desktop di colore uniforme va alla testa (`normalize_frame(..., skip_background=True)`), così ogni fotogramma automatico inquadrato ha una sua lettura. Lo scatto manuale su un desktop uniforme è inquadrato dal rilevatore dello sfondo, come prima, senza leggere la testa.
2. **Fuori dal processo: niente inquadratura.** Se la testa vede un altro programma, o la PEF senza una pagina di catalogo (Home, Ricerca), la finestra non viene cercata. Senza finestra di sistema la cattura va in pausa come per un monitor senza finestra BPER (0050); dentro una finestra di sistema il fotogramma ha il motivo del router per una pagina fuori catalogo, `SCARTO-fuori-processo`, e segue la strada che quel motivo aveva già: nessuno scatto.
3. **La pagina viene dalla testa.** Per una pagina di catalogo il router non viene interrogato: la pagina è quella della testa (Elenco, Soggetti, Gestione Fidi, Note), con la quota come punteggio. Come prima, la lettura del testo nomina la vista dentro Elenco e Gestione Fidi e può nominare la pagina dello scatto (0050, 0065, 0066); se non la nomina, lo scatto tiene la pagina della testa, dove la 0066 teneva quella del router.
4. **Dove sta la pagina lo dice la testa, al pixel lo dicono i bordi.** Il riquadro della testa, grosso quanto una patch, viene agganciato alle linee di cambio colore attorno (`frame_window`, la stessa funzione del localizzatore). La finestra trovata è accettata solo se si sovrappone al riquadro della testa almeno per metà (IoU ≥ 0,5, `HEAD_BOX_MIN_IOU`); altrimenti il fotogramma non è acquisito (`SCARTO-inquadratura-discorde`). La finestra parziale o coperta (`assess_visibility`) blocca lo scatto come prima. Il client aggancia prima sul monitor intero; se la finestra risulta tagliata, o se l'aggancio parte dal bordo di un pannello in alto, riprova dentro l'area di lavoro (`frame_window_in_work_area`). Il secondo caso serve perché il bordo del pannello, i lati e il fondo del monitor possono chiudere un rettangolo attorno al desktop che sembra intero: una finestra coperta là dentro resta parziale. In questo secondo caso il taglio trovato nell'area di lavoro vale solo se la finestra trovata lì si sovrappone per almeno metà al riquadro della testa (`WORK_AREA_AGREE`): la barra di una finestra massimizzata può sembrare un pannello, e lì l'aggancio dentro l'area di lavoro si perde in mezzo alla pagina. L'area di lavoro è il monitor senza il pannello o la barra delle applicazioni lungo il bordo alto o basso (`work_area`: la linea più vicina al bordo, entro 96 px, che attraversa almeno il 97 % della larghezza e tocca entrambi i lati del monitor). Nel secondo tentativo solo il bordo del pannello in alto non conta come taglio: una finestra appoggiata al pannello o massimizzata sotto di lui è presa. Una barra in basso non vale come bordo, perché una finestra può passarle dietro e i pixel non distinguono i due casi: la finestra che entra solo ignorando la barra resta parziale, e i bordi del monitor la tagliano sempre. Una finestra che arriva a 6 px dai due lati del monitor conta come larga quanto il monitor, e una che parte entro 6 px dall'alto e finisce entro 64 px dal fondo (`TASKBAR_MARGIN`) conta come alta quanto il monitor: in entrambi i casi non è tagliata (`assess_visibility`, che vale anche per il localizzatore): il bordo di una finestra massimizzata può fermare l'aggancio un pixel dentro.
5. **Stessi pixel, stessa decisione.** Finché i pixel della finestra trovata non cambiano, la decisione resta e la testa non rilegge. Se cambiano ma i bordi tengono e il nuovo riquadro della testa cade nella stessa finestra, la finestra resta quella e la testa decide la pagina nuova.
6. **Senza testa non si scatta da soli.** Se il router non ha la testa (file mancante o danneggiato) il client non acquisisce nulla in automatico e lo dice una volta con un avviso critico (`screen_head_unavailable`), anche quando la finestra è inquadrata senza la testa su uno sfondo uniforme; la prima di queste decisioni scrive `screen_monitor.decide` con `reason=SCARTO-testa-non-disponibile` (come al punto 7, la riga torna solo quando la decisione cambia). Lo scatto manuale resta ed è inquadrato come prima della testa: sfondo uniforme o localizzatore, e senza finestra trovata il monitor intero (0050, punto 7); lo stesso vale per uno scatto manuale di uno schermo che la testa non nomina, e in quel caso la decisione tenuta per i pixel precedenti viene buttata, così il fotogramma automatico seguente è letto di nuovo dalla testa. Se la lettura fallisce su un fotogramma, quel fotogramma non è acquisito e il successivo è letto di nuovo. Un router che non conosce la testa (`reads_screen_head` assente, come nei test che lo simulano) decide come con la 0070: localizzatore e router.
7. **Il log.** Ogni decisione nuova scrive `screen_monitor.decide application=… page=… share=… box=… reason=… framed=…`; `screen_monitor.shows` (esempi della 0067) resta in osservazione.

La logica pura è in `screen_decision.py` (`decide_screen`, `box_to_pixels`, `iou`); il client la usa in `BPERCaptureWorker._locate_window_in_frame` e `_detect_page`.

### Alternative scartate

- **Il localizzatore inquadra, la testa controlla.** Era il progetto di partenza. Su 263 schermi di pagine di catalogo del lotto 02 il localizzatore non ha trovato la finestra in 15 (8 scartati come fuori processo dalla sua testa, 7 non riconosciuti) e in altri 33 ha inquadrato male, spesso quasi tutto il monitor (IoU con la pagina vera sotto 0,5), dove il riquadro grezzo della testa era già vicino alla pagina (IoU 0,68-0,98). Agganciato ai bordi, il riquadro della testa arriva a un IoU mediano di 0,91 in quei 33 casi e di 0,98 nei 15, e costa 0,14 s di mediana invece di 1,59 s su quei 263 schermi. Le 34 Home e Ricerca che il localizzatore scarta sono scartate anche dalla testa.
- **Ripiegare sul router senza testa.** Un pacchetto con la testa rovinata tornerebbe in silenzio al percorso che sul lotto 02 accetta altri programmi. Meglio fermare lo scatto automatico e dirlo.
- **Un motivo nuovo per «altro programma».** Si è tenuto il motivo che il router dava già a una pagina fuori catalogo, così blocchi e avvisi restano quelli che l'operatore conosce.

### Verifica

Eseguito il 16 dicembre 2026 in un contenitore cloud a 4 core, non su Modal né sul PC di collaudo. La soglia 0,5 è fissata prima di leggere i numeri e la testa è quella della 0070. Le regole dell'area di lavoro (96 px, 97 %, solo il pannello in alto) e il margine di 6 px sono stati invece sviluppati guardando questo stesso campione del lotto 02 e le prove dal vivo: 120 su 136 non è una misura indipendente e va confermata su schermi mai visti.

- **Il riquadro della testa contro il localizzatore**, su 1.260 dei 1.440 schermi PEF del lotto 02 estratti a caso (seme 7): 1.108 pagine di catalogo e 152 Home e Ricerca. Il localizzatore è misurato su 300 schermi PEF estratti a caso, di cui 263 pagine di catalogo: il riquadro agganciato ai bordi ha IoU mediano 0,96 con la pagina vera e resta sotto 0,5 in 16 casi su 1.108; il localizzatore ha IoU mediano 0,92 sulle 248 finestre che trova, non trova nulla in 15 casi e inquadra male (sotto 0,5) in 33.
- **Il client vero sul lotto 02** (`BPERCaptureWorker._grab_raw` e `_detect_page` con il router del pacchetto, senza finestra di sistema): 150 schermi PEF e 150 di altri programmi estratti a caso (seme 11), letti con la testa che decide e con il percorso di prima.

| Percorso | Altri programmi acquisiti | PEF di catalogo acquisite | Pagina sbagliata acquisita | Bloccate come parziali | Home/Ricerca acquisite | Tempo mediano |
|---|---|---|---|---|---|---|
| Testa con l'area di lavoro (questa decisione) | 0 / 150 | 120 / 136 | 2 | 13 | 0 / 14 | 0,22 s |
| Testa senza l'area di lavoro (prima versione) | 0 / 150 | 92 / 136 | 0 | 40 | 0 / 14 | 0,24 s |
| Router (prima) | 85 / 150 | 106 / 136 | 12 | 25 | 1 / 14 | 1,76 s |

- **Dal vivo su un desktop vero** (16 dicembre 2026, contenitore cloud): Xvfb 1920 × 1080 con Xfce (pannello in alto, dock in basso, sfondo a disegni), Chromium con le sue barre sul simulatore guidato da `bper-emulator/live_driver.cjs` (scenario `careful-wide`), il client vero che cattura il monitor con `mss` e un lettore oracolo, quindi si misurano riconoscimento e inquadratura, non l'OCR. Lo script riusa `bper-emulator/live_test.py` ed è fuori dal repository. Prima dell'area di lavoro, sullo scenario intero (due pratiche), la finestra larga sotto il pannello non scattava mai (0 soste su 16) e quella massimizzata solo sull'Elenco (4 su 14), sempre perché giudicate tagliate. Dopo, sullo scenario ridotto alla pratica `sim-018` (al cambio di pratica il client blocca la cattura e la prova si fermava), quindi su soste diverse: finestra larga sotto il pannello 8 soste giuste su 8, massimizzata 7 su 7, finestra di 1280 × 1025 libera sullo sfondo 7 su 8 (la Nota presa come Gestione Fidi, lo stesso errore anche prima). Nessuna Home o Ricerca presa. Dopo lo scenario, 186 fotogrammi di altri programmi a tutto schermo (desktop vuoto, editor, terminale, file manager, foglio di calcolo, Chromium su un'altra pagina): nessuno scatto. Latenza mediana dalla sosta allo scatto 2,4-2,6 s. Un fotogramma della finestra massimizzata, tagliato col solo monitor e preso con l'area di lavoro, è ora un test.
- **Test:** `tests/test_screen_decision.py` (decisione pura, soglia di metà sovrapposizione da entrambi i lati), `tests/test_bper_capture_framing.py` (pagina della testa senza router né localizzatore, riquadro agganciato ai bordi, altro programma non acquisito anche dove il router nominerebbe una pagina, PEF senza pagina fuori processo, inquadratura discorde, desktop uniforme letto dalla testa, nessuna rilettura sugli stessi pixel, testa assente con un solo avviso, anche su un desktop uniforme, lettura fallita, riga di log, scatto manuale anche senza testa o di uno schermo che la testa non nomina, sempre inquadrato; dopo uno scatto manuale un altro programma non è inquadrato dal localizzatore; uno scatto manuale non preso non lascia la pagina di prima sui pixel nuovi; pagina nuova nella stessa finestra riletta; finestra tenuta quando i bordi tengono; finestra tagliata dal bordo del monitor non acquisita; inquadratura discorde dentro una finestra di sistema; finestra larga e finestra massimizzata sotto un pannello prese; `MLPageRouter` che passa la decisione al classificatore), `tests/test_window_finder.py` (area di lavoro con pannello in alto, barra in basso, senza pannelli, fascia troppo profonda; finestra appoggiata al pannello non tagliata, finestra oltre il lato del monitor ancora tagliata; finestra massimizzata agganciata un pixel dentro il bordo intera; finestra che passa dietro la barra in basso ancora parziale, anche con un pannello in alto; finestra appoggiata al pannello e coperta ancora parziale; finestra larga quasi quanto il monitor oltre il suo bordo alto ancora tagliata; finestra massimizzata sopra la barra in basso con le sue barre; Chromium massimizzato sotto il pannello, fotogramma della prova dal vivo in `tests/fixtures/desktop/`), `tests/test_frame_normalize.py` (`skip_background`), `tests/test_dinov3_router.py` (`reads_screen_head` con testa presente, assente, danneggiata). Il finto classificatore di `tests/test_bper_capture_lifecycle.py` dichiara di non avere la testa, così quei test restano sul percorso del router che verificano.

### Limiti noti

- **Mai misurata su una postazione vera.** La prova dal vivo è su un desktop Linux virtuale con Chromium; nessun Chrome su Windows 11, nessuna postazione della banca. È il rischio che il proprietario ha accettato.
- **Finestre intere fermate come parziali.** Con l'area di lavoro sono 13 su 136 sul lotto 02 (erano 40; il percorso di prima ne ferma 25), e nessuna finestra del lotto è tagliata o coperta. Misurate una per una: 5 finestre a metà schermo, appoggiate al lato del monitor, giudicate tagliate lì (è la disposizione affiancata di Windows); 4 finestre libere con un lato giudicato coperto; 3 finestre libere agganciate fino al bordo del monitor, oltre il loro; 1 finestra massimizzata con un pannello laterale. Sul desktop l'operatore vede la richiesta di scoprire la finestra.
- **Barra in basso e margine di 6 px.** Una finestra che l'aggancio fa arrivare dentro la barra in basso è parziale anche se è intera; il margine di 6 px lascia passare una finestra larga quasi quanto il monitor e trascinata oltre il suo bordo alto o basso, come già faceva la larghezza esatta. Sul lotto 02 togliere il margine fermava 19 finestre massimizzate su 136 (acquisite da 120 a 101).
- **Pagine sbagliate della testa.** Ora che si scattano più finestre, sul lotto 02 due vengono prese con la pagina sbagliata (un Elenco Soggetti e una Nota letti come Gestione Fidi; prima erano fermate come parziali): sono finestre massimizzate su monitor piccoli (1312 × 738 e 1512 × 944) con un pannello laterale. Dal vivo la Nota in una finestra libera di 1280 × 1025 è letta come Gestione Fidi. È un limite della testa, non dell'aggancio: va riaddestrata con più Note e pagine di dettaglio su monitor piccoli e in finestre di quella misura. La lettura del testo può nominare la pagina giusta (0066), ma non è misurata qui.
- **Una pagina nuova non è vista finché la testa non è riaddestrata.** Oltre alla testa del router, una pagina o un applicativo nuovo vuole ora esempi nuovi per questa testa e una nuova misura ([guida](../riconoscimento-schermo-intero.md#aggiungere-una-pagina-o-un-applicativo)). Fino ad allora la pagina nuova è «fuori dal processo».
- **Le schermate estranee** di ScreenSpot e OmniACT mostrano programmi commerciali; le licenze delle raccolte non chiariscono il diritto sulle immagini ritratte (0070). Nel pacchetto ci sono solo pesi.
- Il lotto 02 era già stato letto una volta per la 0070; qui è riletto per misurare il percorso, non per scegliere.

<a id="adr-0067"></a>

## Riconoscere lo schermo intero con DINOv3, per esempi

Il vettore di classe del ViT-S/16 lavora sul monitor largo 512 px con altezza arrotondata a patch intere. `screen_recognizer.py` usa il voto dei cinque esempi più vicini e la similarità per gli spareggi. `tools/build_screen_references.py` richiede almeno tre esempi per identità. Il log `screen_monitor.shows` resta diagnostico. Nella prova iniziale sulle altre applicazioni la testa lineare ammetteva 26/230 e il voto 5/230. Il riconoscimento delle viste si fermava a 635/975.

<a id="adr-0070"></a>

## Leggere lo schermo intero per patch con una testa addestrata, in osservazione

**Riscontro storico.** Le condizioni della prova si riferiscono alla versione originale.

### Decisione

1. **La stessa passata, letta per patch.** La passata della 0067 (DINOv3 ViT-S/16 sullo schermo intero largo 512 px, alle sue proporzioni) dà anche un vettore per ogni patch di 16 px. Una testa piccola, due strati (384, 512, una classe per identità) con una ReLU in mezzo, dà a ogni patch una classe: un programma fuori dal processo, oppure un applicativo e una pagina (`screen_head.py`).
2. **Il voto delle patch.** Lo schermo mostra il processo quando le patch che lo nominano sono almeno una quota fissata (`min_share`, 0,163 nella testa scelta). La pagina è quella con la somma di probabilità più alta fra quelle patch. Le righe e colonne che ne contengono almeno metà della più piena danno il riquadro della pagina, in frazioni dello schermo.
3. **Il vocabolario è nel file.** `screen-head.json` (accanto a `screen-references.json`) tiene per ogni classe l'applicativo e la pagina che nomina, la prima sempre «fuori dal processo», con le chiavi del catalogo (`screen 1`, `screen 4`, `screen 5`, `screen 9`, e la PEF senza pagina di catalogo). Il codice non contiene un elenco di pagine. Il file è rifiutato se è stato addestrato con un altro modello o un'altra larghezza (stessa geometria della 0067), se nomina una pagina senza applicativo, se due classi nominano lo stesso schermo o se i pesi non tornano.
4. **Un solo passaggio del modello per entrambe le risposte.** `DINOv3PageClassifier.observe_screen` fa una passata e ne ricava il voto degli esempi (0067) dal vettore di classe e la lettura della testa dalle patch. Senza il file il router lavora come prima e nel log manca solo la riga della testa. Con un file danneggiato, o addestrato su vettori di un'altra larghezza, lavora come prima e il log lo dice («Screen head disabled»). Se l'osservazione fallisce durante la cattura, il client lo scrive nel log (`screen_monitor.observe failed`) e la cattura prosegue come senza osservazione.
5. **Solo osservazione.** Il client scrive nel log `screen_monitor.head application=… page=… share=… box=… located=…` accanto a `screen_monitor.shows`, solo quando la risposta o la pagina del localizzatore cambia. Nessuno scatto cambia. Il testo resta la fonte di vista, fase e pagina di uno scatto automatico (0050, 0065, 0066).
6. **Gli esempi estranei vengono da fuori, come nella 0067.** L'emulatore non produce altri programmi. La testa è stata addestrata anche su schermate pubbliche (sotto): è la stessa eccezione alla regola sui dataset ([0044](0044-corpus-emulatore-hd.md)) che la 0067 ammette finché la risposta è solo scritta nel log. Nel file ci sono solo pesi, nessuna immagine.

### Fonti delle schermate estranee

| Raccolta | Licenza dichiarata (Hugging Face, 16 dicembre 2026) | Uso |
|---|---|---|
| ScreenSpot-v2 (`OS-Copilot/ScreenSpot-v2`) | Apache 2.0 | addestramento, validazione, controllo |
| ScreenSpot-Pro (`likaixin/ScreenSpot-Pro`) | MIT | addestramento, validazione, controllo |
| WebSight (`HuggingFaceM4/WebSight`) | CC BY 4.0, chiede l'attribuzione | addestramento, validazione, controllo; altre righe nel lotto 02 |
| OmniACT (`Writer/omniact`) | MIT | solo il lotto 02, mai nell'addestramento |

Le licenze sono quelle dichiarate dalle raccolte. Le schermate di ScreenSpot e OmniACT mostrano programmi commerciali: il diritto sulle immagini dei programmi ritratti non è chiarito dalle licenze delle raccolte. Terminali e desktop vuoti sono disegnati dal codice (`tools/desktop_scenes.py`).

### Che cosa cambia rispetto alla 0067

La 0067 aveva scartato due strade che questa decisione riprende, solo per osservare.

- **Una testa per patch.** Nella 0067 dava la pagina giusta in 969 schermi su 975 ma un riquadro buono solo in 792, peggio con cornici chiare. Qui la testa ha due strati ed è addestrata su desktop disegnati con programmi dietro la pagina e cornici diverse: sul lotto 02 il riquadro ha IoU mediano 0,952 e 15 schermi su 1.440 sotto 0,8.
- **Una testa addestrata.** Nella 0067 era scartata perché ogni applicativo nuovo vorrebbe un addestramento. Il costo resta: una pagina o un applicativo nuovo vuole esempi nuovi (`PAGES` e `PAGE_KEY` in `tools/screen_head_corpus.py`) e una testa riaddestrata e misurata di nuovo. Finché non lo si fa, la testa chiama la pagina nuova «fuori dal processo» o «PEF senza pagina». Lo si accetta perché la risposta è solo nel log; gli esempi della 0067 restano il modo di aggiungere un applicativo senza addestrare.

### Alternative scartate

Le tre candidate sono state misurate sugli stessi esempi (`tools/train_screen_head.py`), soglie dalla validazione, scelta dal controllo letto una volta.

- **Gli esempi della 0067 con gli esempi nuovi.** Controllo: 27 estranei presi per PEF su 992, 510 PEF giuste su 572.
- **Una testa lineare sul vettore di classe.** Controllo: 0 estranei, 539 giuste; la regola di scelta, fissata prima di leggere il controllo, la preferiva per un estraneo accettato in meno (0 contro 1). Sul lotto 01 ha riconosciuto 39 schermi PEF su 46 e ha preso un documento Word quasi per PEF (0,9922 contro la soglia 0,9944). 30 dei suoi 33 errori nel controllo hanno un altro programma dietro la finestra.
- **La testa per patch** (questa decisione): controllo 1 estraneo, 561 giuste. Il proprietario l'ha scelta il 16 dicembre 2026, al posto di quella della regola, dopo aver visto anche il lotto 01: per le pagine con un programma dietro e perché dà anche il riquadro. Per questo è stata congelata e letta una sola volta su un lotto nuovo, il lotto 02.
- **Una testa per patch lineare.** Sulla validazione prendeva per PEF parti di altri programmi: la soglia saliva a 0,38 e le finestre libere PEF riconosciute scendevano a 81 su 99. Sostituita dalla testa a due strati prima di leggere il controllo.

### Verifica

Eseguito il 16 dicembre 2026 in un contenitore cloud a 4 core, non su Modal né sul PC di collaudo.

- **Esempi:** pagine dell'emulatore catturate nativamente ([0049](0044-corpus-emulatore-hd.md#adr-0049)) e composte senza ridimensionarle in desktop disegnati (finestra libera, a metà, massimizzata; programmi dietro, barre, temi). Le 46 pratiche sintetiche usate sono tutte di ruolo `addestramento` ([0027](0044-corpus-emulatore-hd.md#adr-0027)), divise per chiave in tre insiemi, una pratica in uno solo (`split_groups`): addestramento 1.560 schermi PEF e 2.774 estranei, validazione 260 e 503, controllo 572 e 992. Le pratiche di ruolo `controllo` sono entrate solo nel lotto 02, quelle `test` restano chiuse. Il lotto 01 non entra in addestramento né soglie; la scelta del proprietario lo ha visto (sopra).
- **Lotto 02, letto una volta con il codice già versionato:** 15 pratiche di controllo catturate a scala 100, 125 e 150 % (1.440 schermi PEF) e 1.594 estranei mai usati prima.

| Insieme | Estranei presi per PEF | PEF riconosciute | Pagina giusta | Riquadro, IoU mediano |
|---|---|---|---|---|
| Controllo | 1 / 992 | 572 / 572 | 561 / 572 | 0,95 |
| Lotto 01 (non cieco, [0069](0077-desktop-multiapp.md#adr-0069)) | 0 / 54 | 45 / 46 | 45 / 46 | 0,946 |
| Lotto 02 | 0 / 1.594 | 1.440 / 1.440 | 1.410 / 1.440 | 0,952 |

- **Lotto 02 per colonna:** scala 100 % 475/480, 125 % 468/480, 150 % 467/480; finestra libera 495/507, a metà 73/75, massimizzata 662/678; larghezza sotto 1.100 px 58/61. Margini: la quota più alta di un estraneo 0,117, la più bassa di uno schermo PEF 0,208, soglia 0,163. I 30 errori di pagina sono scambi fra pagine di dettaglio, 22 con la pagina alta meno di 500 px.
- **La testa nel pacchetto è quella scelta.** `screen-head.json` è stato scritto da `fit --control` (deterministico) nel formato del desktop; i suoi pesi sono identici, byte per byte, a quelli della testa misurata, e `check` sul lotto 02 ridà gli stessi numeri.
- **Test:** `tests/test_screen_head.py` (voto, quota, riquadro, ReLU, file scritto e riletto, file danneggiati e di altra geometria), `tests/test_shipped_screen_head.py` (il file nel pacchetto si legge con la geometria del router e nomina solo pagine del catalogo o programmi estranei), `tests/test_dinov3_router.py` (una sola passata per esempi e testa, gli esempi rispondono come senza testa, un vettore per patch in righe per colonne, testa assente, danneggiata o di un'altra larghezza di vettore), `tests/test_bper_capture_framing.py` (la riga di log, lo scatto invariato anche quando l'osservazione fallisce), `tests/test_train_screen_head.py` (lo strumento usa lo stesso modulo e le stesse chiavi di pagina).

### Limiti noti

- Tutti gli schermi PEF misurati vengono dall'emulatore composto in desktop disegnati. Nessuna schermata di una postazione vera, nessun Chrome su Windows 11.
- Lotto 01 e lotto 02 sono stati letti dopo aver visto altri risultati: il lotto 01 non è cieco, il lotto 02 è stato letto una volta ma da chi ha costruito la testa.
- La testa nomina la famiglia di pagine (Elenco, Soggetti, Gestione Fidi, Note), non la vista (1, 2, 3 o 5-8): la vista resta al testo.
- Le pagine PEF fuori catalogo (Home, Ricerca) sono nominate «PEF senza pagina»; Note a Istruttoria non è stata misurata.
- Non c'è un secondo applicativo vero: AS/400, Word e gli altri sono solo «fuori dal processo».
- Il tempo sulla postazione di collaudo non è misurato. Nel contenitore la testa da sola costa 2,5 ms di mediana a schermo; la passata resta una, e su 30 schermi del lotto 01 alternati `observe_screen` (esempi e testa) e `recognize_screen` (solo esempi) costano lo stesso entro il rumore della macchina (154 e 246 ms di mediana).
