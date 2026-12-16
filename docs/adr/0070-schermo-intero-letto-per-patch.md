# 0070 — Leggere lo schermo intero per patch con una testa addestrata, in osservazione

- **Stato:** Proposto; i punti 4 e 5 e il limite del punto 6 («finché la risposta è solo scritta nel log») sono sostituiti dalla [0071](0071-la-testa-decide-lo-scatto.md)
- **Data della proposta:** 2026-12-16
- **Integra:** [0067](0067-schermo-intero-riconosciuto-per-esempi.md), di cui riusa la passata sullo schermo intero e la regola sugli esempi estranei e rivede due alternative scartate (vedi «Che cosa cambia rispetto alla 0067»); [0069](0069-test-robustezza-desktop.md) per l'uso del lotto 01
- **Scheda:** [EA-04](../problemi-edge-agent.md#ea-04)
- **Guida tecnica:** [Riconoscere lo schermo intero](../riconoscimento-schermo-intero.md)

## Contesto

La 0067 riconosce lo schermo intero dagli esempi più vicini al suo vettore di classe. Sul lotto 01 dei desktop sintetici ([0069](0069-test-robustezza-desktop.md)) gli esempi nel pacchetto hanno riconosciuto 36 schermi PEF su 46. Nel controllo di questa prova ne hanno nominati giusti 425 su 572, con 3 schermi estranei presi per PEF su 992; 88 dei 147 errori sono pagine PEF fuori catalogo (Home, Ricerca), per cui il pacchetto non ha esempi. Il vettore di classe descrive tutto lo schermo, quindi cambia con lo spazio che la pagina occupa e con quello che c'è attorno; le patch invece dicono dove la pagina è.

Il proprietario ha chiesto, il 16 dicembre 2026, che il desktop capisca se lo schermo mostra un'interfaccia del processo e, in caso, quale.

## Decisione

1. **La stessa passata, letta per patch.** La passata della 0067 (DINOv3 ViT-S/16 sullo schermo intero largo 512 px, alle sue proporzioni) dà anche un vettore per ogni patch di 16 px. Una testa piccola, due strati (384, 512, una classe per identità) con una ReLU in mezzo, dà a ogni patch una classe: un programma fuori dal processo, oppure un applicativo e una pagina (`screen_head.py`).
2. **Il voto delle patch.** Lo schermo mostra il processo quando le patch che lo nominano sono almeno una quota fissata (`min_share`, 0,163 nella testa scelta). La pagina è quella con la somma di probabilità più alta fra quelle patch. Le righe e colonne che ne contengono almeno metà della più piena danno il riquadro della pagina, in frazioni dello schermo.
3. **Il vocabolario è nel file.** `screen-head.json` (accanto a `screen-references.json`) tiene per ogni classe l'applicativo e la pagina che nomina, la prima sempre «fuori dal processo», con le chiavi del catalogo (`screen 1`, `screen 4`, `screen 5`, `screen 9`, e la PEF senza pagina di catalogo). Il codice non contiene un elenco di pagine. Il file è rifiutato se è stato addestrato con un altro modello o un'altra larghezza (stessa geometria della 0067), se nomina una pagina senza applicativo, se due classi nominano lo stesso schermo o se i pesi non tornano.
4. **Un solo passaggio del modello per entrambe le risposte.** `DINOv3PageClassifier.observe_screen` fa una passata e ne ricava il voto degli esempi (0067) dal vettore di classe e la lettura della testa dalle patch. Senza il file il router lavora come prima e nel log manca solo la riga della testa. Con un file danneggiato, o addestrato su vettori di un'altra larghezza, lavora come prima e il log lo dice («Screen head disabled»). Se l'osservazione fallisce durante la cattura, il client lo scrive nel log (`screen_monitor.observe failed`) e la cattura prosegue come senza osservazione.
5. **Solo osservazione.** Il client scrive nel log `screen_monitor.head application=… page=… share=… box=… located=…` accanto a `screen_monitor.shows`, solo quando la risposta o la pagina del localizzatore cambia. Nessuno scatto cambia. Il testo resta la fonte di vista, fase e pagina di uno scatto automatico (0050, 0065, 0066).
6. **Gli esempi estranei vengono da fuori, come nella 0067.** L'emulatore non produce altri programmi. La testa è stata addestrata anche su schermate pubbliche (sotto): è la stessa eccezione alla regola sui dataset ([0044](0044-corpus-emulatore-hd.md)) che la 0067 ammette finché la risposta è solo scritta nel log. Nel file ci sono solo pesi, nessuna immagine.

## Fonti delle schermate estranee

| Raccolta | Licenza dichiarata (Hugging Face, 16 dicembre 2026) | Uso |
|---|---|---|
| ScreenSpot-v2 (`OS-Copilot/ScreenSpot-v2`) | Apache 2.0 | addestramento, validazione, controllo |
| ScreenSpot-Pro (`likaixin/ScreenSpot-Pro`) | MIT | addestramento, validazione, controllo |
| WebSight (`HuggingFaceM4/WebSight`) | CC BY 4.0, chiede l'attribuzione | addestramento, validazione, controllo; altre righe nel lotto 02 |
| OmniACT (`Writer/omniact`) | MIT | solo il lotto 02, mai nell'addestramento |

Le licenze sono quelle dichiarate dalle raccolte. Le schermate di ScreenSpot e OmniACT mostrano programmi commerciali: il diritto sulle immagini dei programmi ritratti non è chiarito dalle licenze delle raccolte. Terminali e desktop vuoti sono disegnati dal codice (`tools/desktop_scenes.py`).

## Che cosa cambia rispetto alla 0067

La 0067 aveva scartato due strade che questa decisione riprende, solo per osservare.

- **Una testa per patch.** Nella 0067 dava la pagina giusta in 969 schermi su 975 ma un riquadro buono solo in 792, peggio con cornici chiare. Qui la testa ha due strati ed è addestrata su desktop disegnati con programmi dietro la pagina e cornici diverse: sul lotto 02 il riquadro ha IoU mediano 0,952 e 15 schermi su 1.440 sotto 0,8.
- **Una testa addestrata.** Nella 0067 era scartata perché ogni applicativo nuovo vorrebbe un addestramento. Il costo resta: una pagina o un applicativo nuovo vuole esempi nuovi (`PAGES` e `PAGE_KEY` in `tools/screen_head_corpus.py`) e una testa riaddestrata e misurata di nuovo. Finché non lo si fa, la testa chiama la pagina nuova «fuori dal processo» o «PEF senza pagina». Lo si accetta perché la risposta è solo nel log; gli esempi della 0067 restano il modo di aggiungere un applicativo senza addestrare.

## Alternative scartate

Le tre candidate sono state misurate sugli stessi esempi (`tools/train_screen_head.py`), soglie dalla validazione, scelta dal controllo letto una volta.

- **Gli esempi della 0067 con gli esempi nuovi.** Controllo: 27 estranei presi per PEF su 992, 510 PEF giuste su 572.
- **Una testa lineare sul vettore di classe.** Controllo: 0 estranei, 539 giuste; la regola di scelta, fissata prima di leggere il controllo, la preferiva per un estraneo accettato in meno (0 contro 1). Sul lotto 01 ha riconosciuto 39 schermi PEF su 46 e ha preso un documento Word quasi per PEF (0,9922 contro la soglia 0,9944). 30 dei suoi 33 errori nel controllo hanno un altro programma dietro la finestra.
- **La testa per patch** (questa decisione): controllo 1 estraneo, 561 giuste. Il proprietario l'ha scelta il 16 dicembre 2026, al posto di quella della regola, dopo aver visto anche il lotto 01: per le pagine con un programma dietro e perché dà anche il riquadro. Per questo è stata congelata e letta una sola volta su un lotto nuovo, il lotto 02.
- **Una testa per patch lineare.** Sulla validazione prendeva per PEF parti di altri programmi: la soglia saliva a 0,38 e le finestre libere PEF riconosciute scendevano a 81 su 99. Sostituita dalla testa a due strati prima di leggere il controllo.

## Verifica

Eseguito il 16 dicembre 2026 in un contenitore cloud a 4 core, non su Modal né sul PC di collaudo.

- **Esempi:** pagine dell'emulatore catturate nativamente ([0049](0049-qualsiasi-risoluzione-e-dimensione-di-finestra.md)) e composte senza ridimensionarle in desktop disegnati (finestra libera, a metà, massimizzata; programmi dietro, barre, temi). Le 46 pratiche sintetiche usate sono tutte di ruolo `addestramento` ([0027](0027-ogni-pratica-ha-un-ruolo.md)), divise per chiave in tre insiemi, una pratica in uno solo (`split_groups`): addestramento 1.560 schermi PEF e 2.774 estranei, validazione 260 e 503, controllo 572 e 992. Le pratiche di ruolo `controllo` sono entrate solo nel lotto 02, quelle `test` restano chiuse. Il lotto 01 non entra in addestramento né soglie; la scelta del proprietario lo ha visto (sopra).
- **Lotto 02, letto una volta con il codice già versionato:** 15 pratiche di controllo catturate a scala 100, 125 e 150 % (1.440 schermi PEF) e 1.594 estranei mai usati prima.

| Insieme | Estranei presi per PEF | PEF riconosciute | Pagina giusta | Riquadro, IoU mediano |
|---|---|---|---|---|
| Controllo | 1 / 992 | 572 / 572 | 561 / 572 | 0,95 |
| Lotto 01 (non cieco, [0069](0069-test-robustezza-desktop.md)) | 0 / 54 | 45 / 46 | 45 / 46 | 0,946 |
| Lotto 02 | 0 / 1.594 | 1.440 / 1.440 | 1.410 / 1.440 | 0,952 |

- **Lotto 02 per colonna:** scala 100 % 475/480, 125 % 468/480, 150 % 467/480; finestra libera 495/507, a metà 73/75, massimizzata 662/678; larghezza sotto 1.100 px 58/61. Margini: la quota più alta di un estraneo 0,117, la più bassa di uno schermo PEF 0,208, soglia 0,163. I 30 errori di pagina sono scambi fra pagine di dettaglio, 22 con la pagina alta meno di 500 px.
- **La testa nel pacchetto è quella scelta.** `screen-head.json` è stato scritto da `fit --control` (deterministico) nel formato del desktop; i suoi pesi sono identici, byte per byte, a quelli della testa misurata, e `check` sul lotto 02 ridà gli stessi numeri.
- **Test:** `tests/test_screen_head.py` (voto, quota, riquadro, ReLU, file scritto e riletto, file danneggiati e di altra geometria), `tests/test_shipped_screen_head.py` (il file nel pacchetto si legge con la geometria del router e nomina solo pagine del catalogo o programmi estranei), `tests/test_dinov3_router.py` (una sola passata per esempi e testa, gli esempi rispondono come senza testa, un vettore per patch in righe per colonne, testa assente, danneggiata o di un'altra larghezza di vettore), `tests/test_bper_capture_framing.py` (la riga di log, lo scatto invariato anche quando l'osservazione fallisce), `tests/test_train_screen_head.py` (lo strumento usa lo stesso modulo e le stesse chiavi di pagina).

## Limiti noti

- Tutti gli schermi PEF misurati vengono dall'emulatore composto in desktop disegnati. Nessuna schermata di una postazione vera, nessun Chrome su Windows 11.
- Lotto 01 e lotto 02 sono stati letti dopo aver visto altri risultati: il lotto 01 non è cieco, il lotto 02 è stato letto una volta ma da chi ha costruito la testa.
- La testa nomina la famiglia di pagine (Elenco, Soggetti, Gestione Fidi, Note), non la vista (1, 2, 3 o 5-8): la vista resta al testo.
- Le pagine PEF fuori catalogo (Home, Ricerca) sono nominate «PEF senza pagina»; Note a Istruttoria non è stata misurata.
- Non c'è un secondo applicativo vero: AS/400, Word e gli altri sono solo «fuori dal processo».
- Il tempo sulla postazione di collaudo non è misurato. Nel contenitore la testa da sola costa 2,5 ms di mediana a schermo; la passata resta una, e su 30 schermi del lotto 01 alternati `observe_screen` (esempi e testa) e `recognize_screen` (solo esempi) costano lo stesso entro il rumore della macchina (154 e 246 ms di mediana).

## Passi successivi

1. **Il sì del proprietario sulla fonte degli estranei** (tabella sopra) prima che la risposta decida uno scatto. Con un no, la testa si riaddestra senza la raccolta esclusa e si rimisura.
2. **Leggere il log su postazioni vere**, confrontando `screen_monitor.head`, `screen_monitor.shows` e la pagina del localizzatore.
3. **Far decidere alla testa** se lo schermo mostra il processo e dove sta la pagina, al posto del localizzatore, dopo la misura per forma sui lotti sigillati e il collaudo del pacchetto Windows.
