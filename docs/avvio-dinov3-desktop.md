# DINOv3 — addestrare la testa del router e verificare lo schermo intero

Lavora in `D:\Projects\MOL-BPER-OCR` su `develop`. Rispondi in italiano.
Esegui su Modal un esperimento riproducibile con DINOv3 ViT-S/16 congelato.
Misura il router distribuito, riaddestra una testa lineare candidata e confronta
le due versioni sullo stesso controllo nativo. Verifica separatamente quanto
riconosce lo schermo intero su CPU. Lascia invariati il pacchetto, il comportamento
di cattura e i modelli distribuiti.

## Prima di eseguire

Leggi `AGENTS.md`, `src/training/README.md`, gli ADR 0027, 0044, 0049, 0050 e
0065–0068 in `docs/adr/`. Distingui le proposte dalle decisioni accettate.
Registra commit, stato del checkout, versioni dei corpus, hash dei pesi e
degli artefatti installati. Conserva le modifiche locali. Sul PC usa solo D,
anche per cache e temporanei. Niente build, lint o test locali.

1. Verifica accesso a Modal, volume `ocria-nano-train`, pesi
   `models/dinov3/model.safetensors` e disponibilità dei manifest. Ispeziona
   gli upload espliciti e automatici prima di avviare un comando. Escludi
   `data/dataset`, schermate reali, backup, credenziali e `--include-reference`.
   Non usare un runner che li carica, incluso `tools/modal_tests.py` se li include.
2. Usa i PNG nativi di `/recvol/emulator-shapes-train-v1` per l'addestramento
   e solo il pannello `controllo` di `/recvol/emulator-shapes-v2` per la verifica.
   Verifica ruoli, disgiunzione delle pratiche, duplicati e attribuzione delle
   Home prima di leggere i pixel. Non aprire, elaborare o incorporare esempi di
   ruolo `test`. Lascia sigillati i lotti riservati. Se il lettore accede a dati
   esclusi prima del filtro, isola i due sottoinsiemi ammessi a monte.
3. Per `outputs/nano-banana-lotto-01/` fai soltanto un controllo locale di
   ammissibilità sul manifest e sul rapporto, se disponibili. Annota le lacune
   rispetto all'ADR 0068, inclusi provenienza, ruolo, hash dei prompt, modello
   effettivo e riquadri a ±35. Le 100 accettazioni riguardano il lancio a ±10.
   Escludi l'intero lotto da questo esperimento, anche come esempi o negativi.
   Non ricostruire etichette leggendo le immagini. Prosegui con il corpus nativo
   anche se manca il lotto.

## Esperimento

1. **Misura di riferimento.** Rileva sul controllo la qualità della testa
   distribuita a 448 px e del percorso effettivo del desktop. Parti da
   1912 × 1012 e confronta con la misura documentata per la stessa versione
   e lo stesso pannello. Se differisce, spiega e risolvi lo scarto prima di
   interpretare le altre forme. Non usare il punteggio storico del test come
   obiettivo di selezione.
2. **Addestramento.** Leggi `tools/window_shape_corpus.py` e
   `tools/modal_train_shape_router.py`. Riusa `modal run tools/modal_train_shape_router.py::main`
   per le teste candidate e l'entry point `::check` con `--candidate` e
   `--rule` ricavati dalla selezione per il confronto nel router. Verifica prima
   che etichette e regole per Gestione Fidi siano quelle dell'ADR 0050.
   Usa radici di lavoro distinte con `--train-root` e `--test-root` per entrambi
   i comandi se necessario per isolare i dati e preservare i risultati esistenti.
   Il secondo argomento identifica la radice del controllo. Non eseguire
   `freeze`, `promote` o misure del test. Se i comandi storici non rispettano
   questi vincoli, riusa le funzioni pertinenti in un esperimento Modal isolato.
3. **Schermo intero.** Esamina `src/edge-agent/screen_recognizer.py`,
   `dinov3_router.py` nello stesso percorso, `src/edge-agent/assets/workflow.json`
   e `tools/build_screen_references.py`. Per la proposta 0067 usa su CPU
   `embed_screen` a 512 px con proporzioni conservate e voto dei 5 vicini.
   Costruisci riferimenti separati dai soli esempi ammessi di addestramento,
   con almeno 3 per identità e `--out` esplicito fuori dagli asset distribuiti.
   La costruzione di esempi non addestra i pesi. Mantieni la modalità di
   osservazione. Vista, fase e decisione di scatto restano al percorso previsto
   dal desktop. Non dedurre la fase dal vettore visivo.
4. **Copertura.** Se mancano desktop indipendenti, programmi estranei o esempi
   autorizzati del vero AS/400, dichiara quelle misure non disponibili.
   Distingui Home e Note a Istruttoria, pagine PEF fuori catalogo, dagli altri
   applicativi. Un risultato sulla sola pagina nativa non dimostra robustezza
   a browser, Citrix o RDP. Non modificare OCR, LiLT o il catalogo per colmare
   le lacune.

## Esito verificabile

Salva sotto `outputs/dinov3-desktop/<id-esecuzione>/` configurazione, comandi,
ID delle esecuzioni Modal, hash, conteggi per ruolo, artefatti candidati,
predizioni per esempio e rapporto in italiano. Conserva i file originali e
non riscalare le catture per creare nuove forme. Se introduci codice, verifica
prima su Modal il comportamento interessato con casi mirati e dati consentiti.

Riporta per ciascun percorso denominatori, accuratezza per applicativo e pagina
dove misurabili, matrice di confusione, falsi positivi e falsi rifiuti, latenza
CPU mediana e p95 a parità di core. Separa forme, fasce di dimensione e, dove
disponibili, contenitore e stato della finestra. Per il router applica l'ADR
0049 per fascia (almeno 97% e zero accettazioni fuori catalogo), distinguendo
pagina, vista e regole testuali. Confronta le predizioni di selezione con quelle
di `::check` e documenta ogni divergenza. Nessuna promozione automatica.

Chiudi con `completo` se addestramento e confronti richiesti hanno risultati
riproducibili, `incompleto` se manca una misura, `bloccato` se nessuna esecuzione
sicura è possibile. Riporta l'esito anche se il candidato peggiora, indica
cosa è stato escluso, i percorsi dei risultati e l'eventuale prerequisito mancante.
