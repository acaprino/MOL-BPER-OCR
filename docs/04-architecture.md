# Architettura

Il sistema ha due percorsi. [CLI e Tkinter](adr/0004-budget-retry-derivato-dalle-aree.md) leggono file con `ExtractionPipeline` e il provider configurato. L’[Edge Agent PyQt6](adr/0041-edge-agent-solo-offline.md) usa DINOv3, un processo locale OCRia-nano e LiLT, un archivio cifrato e un export per pratica. I due percorsi condividono schema, mapping e normalizzatori.

La [guida alla pratica](adr/0043-stato-pratica-e-blocco-cattura.md) segue il numero PEF. Il raggruppamento per NDG resta per le sessioni storiche. [Indice delle decisioni](adr/README.md) · [Confronto dei lettori](ocr-lilt.md)

## Diagramma dei componenti

Le due catene di inferenza hanno dipendenze diverse. La freccia tratteggiata indica una notifica Qt. I [workflow](05-workflows.md) descrivono l’ordine delle operazioni.

```mermaid
flowchart TB
    subgraph Interfacce["Interfacce"]
        CLI["main.py · CLI"]
        TK["gui_app.py · Tkinter"]
        QT["MainWindow · PyQt6"]
    end
    subgraph Coordinamento["Coordinamento locale"]
        BATCH["BatchRunner"]
        CAP["BPERCaptureWorker"]
        ROUTER["MLPageRouter · DINOv3"]
        CLIENT["LocalExtractionClient"]
        POOL["Smistatore di screenshot"]
        OUTPUT["Consolidamento e Excel"]
    end
    subgraph Motore["extraction"]
        PIPE["ExtractionPipeline"]
        VLM["vlm_client + llm_factory"]
        EVAL["evaluation"]
    end
    PROMPTS["prompt_store + JSON"]
    PROVIDER(["API del provider"])
    CLI --> BATCH
    TK --> BATCH
    BATCH --> PIPE --> VLM --> PROVIDER
    CLI --> EVAL
    TK -->|"CSV facoltativo"| EVAL
    QT --> CAP --> ROUTER
    ROUTER -->|"pagina e area"| CAP
    CAP -->|"scatto ammesso"| CLIENT --> POOL --> LOCAL["OfflineExtractionPipeline"]
    LOCAL -->|"esiti"| CLIENT
    CLIENT -->|"risultati ordinati"| OUTPUT
    CLIENT <-->|"persistenza"| REC["SQLite e replica"]
    OUTPUT -.->|"righe aggiornate"| QT
    PROMPTS --> PIPE
    CATALOG["workflow.json e catalogo pagine"] --> CAP
```

<!-- Source: src/extraction/cli.py::BatchRunner.__init__; src/extraction/cli.py::BatchRunner.run; src/edge-agent/workers/capture/bper_capture_worker.py:687; src/edge-agent/local_extraction_client.py:145; src/edge-agent/local_extraction_client.py:170; src/edge-agent/excel_export.py:217; src/extraction/prompts.py:1; src/edge-agent/llm_router.py:111 -->

## Struttura delle directory

```text
poc-data-extraction/
  main.py                       # CLI; --gui inoltra all'edge-agent
  gui_app.py                    # Tkinter: file, valutazione facoltativa, export
  run_edge_agent.bat            # Launcher Windows
  build_exe.bat / edge_agent.spec # Build portable PyInstaller
  prompts/                      # Testi LLM in JSON
  processes/                    # Definizioni di processo BPER (bper-p1.json)
  requirements.txt              # Dipendenze runtime, training offline e build
  requirements-dev.txt          # Dipendenze di sviluppo
  src/
    prompt_store.py             # Catalogo prompt condiviso, solo stdlib
    extraction/                 # Motore, schema, immagini, valutazione, batch
    training/                   # Dataset da archivio revisionato, OCR e training/valutazione LiLT
    edge-agent/
      edge_agent.py             # Avvio Qt, preflight, import della UI
      app_paths.py / bootstrap.py # Percorsi source/bundle e preparazione avvio
      config.py / config.ini    # Configurazione della cattura e del router
      local_extraction_client.py # Accodamento e pubblicazione ordinata
      extraction_pool.py        # Gestione della coda
      extraction_service.py     # Processo locale e timeout
      offline_extraction.py     # Rilevamento righe, OCRia-nano e LiLT
      llm_router.py             # Interfaccia PageRouter e router ML locale
      page_classifier.py        # Geometria condivisa e classificatore storico DINOv2
      dinov3_router.py          # Backbone locale e classificazione di compatibilità
      screen_head.py            # Classi per patch e riquadro
      screen_decision.py        # Ammissione della pagina automatica
      page_registry.py          # Nomi, ordine, template e risoluzione pagine
      stability.py             # Conferme e permanenza della pagina candidata
      frame_normalize.py        # Dal monitor alla finestra applicativa
      image_ops.py              # Preparazione dell'immagine per la lettura
      practice_consolidation.py # Numero PEF, NDG per lo storico
      practice_versions.py      # Registro delle versioni
      recovery_store.py         # SQLite, cifratura e replica
      excel_export.py           # Workbook con 45 colonne canoniche
      ui/                       # Cattura, dati, coda, mappa e debug opzionale
      workers/capture/          # Loop QThread BPER
      assets/templates/bper/    # Catalogo pagine, router, testa ed esempi
  tests/                        # Test di comportamento
  tools/                        # Script di verifica (check.py) e calibrazione prototipi
  data/
    dataset/                    # pratiche/, pratiche.csv, schermate.csv e valori.csv
  models/                       # Riferimenti ai checkpoint e lettore Nano derivato
  outputs/                      # Cache OCR, dataset derivati e risultati locali
  docs/                         # Guida ufficiale e ADR
```

Per orientarsi dentro `src/extraction/`, usare la tabella seguente; per le firme dei punti di ingresso, il [riferimento API Python](12-python-api.md).

## Layer / moduli

### Layer delle interfacce

- **CLI:** `main.py` carica `.env`, importa `extraction` e avvia il batch. `--gui` inoltra all'edge-agent dopo quell'import: non ha lo stesso ordine di inizializzazione dell'avvio diretto Qt.
- **Tkinter:** `gui_app.py` carica `.env` prima del motore, inizializza menu provider/modello coerenti con la configurazione effettiva e conserva un eventuale modello personalizzato. Chiama `run_extraction_batch()` da un thread di background sui file selezionati; la valutazione usa un CSV facoltativo ([ADR 0016](adr/0016-adapter-per-famiglia-di-modelli.md)).
- **PyQt6** condivide `LocalExtractionClient` fra cattura, tabella e coda. La Mappa mostra il processo e la copertura della sessione.

<!-- Source: main.py:4; gui_app.py:24; gui_app.py:225; gui_app.py:238; src/edge-agent/ui/main_window.py:31; src/edge-agent/ui/main_window.py:43; src/edge-agent/edge_agent.py:15; src/edge-agent/edge_agent.py:87; src/edge-agent/workers/capture/bper_capture_worker.py:636; src/edge-agent/local_extraction_client.py:41 -->

CLI e Tkinter riusano `BatchRunner`: la creazione dei modelli, l'esecuzione parallela e le callback hanno un solo proprietario. `on_complete` e `on_error` vengono chiamate dal thread che esegue il batch, non dai suoi worker.
<!-- Source: src/extraction/cli.py::_debug_log; src/extraction/cli.py::BatchRunner.run; src/extraction/cli.py::BatchRunner.run -->

### Layer di configurazione

`src/extraction/config.py` legge le variabili VLM all’importazione del motore. Nel desktop `bootstrap.run_preflight()` precede l’apertura della finestra principale e verifica i modelli locali. `AgentConfig` usa l’INI della postazione e impone `ml`. `resolve_llm_settings()` restituisce valori vuoti. [Configurazione](10-configuration-guide.md)

### Layer del modello dati

| File | Responsabilità |
|---|---|
| [fields.py](../src/extraction/fields.py) | `FIELD_KEYS` e corrispondenza delle etichette CSV con le chiavi italiane. |
| [schemas.py](../src/extraction/schemas.py) | `FieldResult`, risposte anchor/main e righe soggetti, fidi, garanzie. |
| [field_definitions.py](../src/extraction/field_definitions.py) | Nome visualizzato, pagina di origine e gruppo di export di ogni campo. |
| [page_definitions.py](../src/extraction/page_definitions.py) | Cinque pagine di origine e quattro gruppi di export. |
| [canonical_mapping.py](../src/extraction/canonical_mapping.py) | Trasformazione dei campi in voci rivolte al cliente. |

<!-- Source: src/extraction/fields.py:12; src/extraction/schemas.py:31; src/extraction/schemas.py:73; src/extraction/field_definitions.py:1; src/extraction/page_definitions.py:5; src/extraction/canonical_mapping.py:20 -->

`FieldsModel` è generato da `FIELD_KEYS`: lo schema segue automaticamente le 45 chiavi. Le altre corrispondenze restano esplicite: un nuovo campo richiede di aggiornare mapping CSV, area di retry o esclusione deliberata in `UNRETRIED_FIELDS`, definizione canonica e prompt. `FieldResult` contiene valore facoltativo, confidenza ricondotta a 0–1, testo di evidenza e sezione. `ExtractionResponse` aggiunge le liste tabellari; `AnchorResponse` comprende NDG, denominazione e numero pratica. I dettagli sono nel [modello dei dati](06-data-model.md).
<!-- Source: src/extraction/schemas.py:11; src/extraction/schemas.py:31; src/extraction/schemas.py:73; src/extraction/schemas.py:76; src/extraction/schemas.py:82; src/extraction/config.py:105 -->

`page_key` descrive l'origine del campo; `export_group_key` ne può separare il raggruppamento di presentazione. I tredici campi Scheda Privati hanno origine `scheda_privati` e gruppo `note_da_richiesta`. `resolve_field_export_group_key()` è la regola condivisa da ordinamento canonico e colonne Excel, che mantengono quattro bande e 45 colonne ([ADR 0058](adr/0058-nessun-export-parziale.md)). Questo metadato non introduce selezione dei retry per pagina.

### Layer delle immagini

`_grab_raw()` seleziona il monitor o la finestra di sistema. La [testa sulle patch](adr/0071-la-testa-decide-lo-scatto.md) stima pagina e regione prima della deduplicazione della visita. Il worker [aggancia i bordi](adr/0001-normalizzazione-inquadratura-frame.md), valuta copertura e dettaglio, quindi usa il medesimo ritaglio per stabilità, identità e preparazione OCR.

Il motore distingue due ingressi. `extract_from_screen()` apre il file, esegue `normalize_image()` e autorizza il controllo del ritaglio calibrato. `extract_from_image()` salta quel preprocessing e, per default, conserva l'immagine intera; impone comunque il limite dimensionale `MAX_IMAGE_LONG_SIDE`. Il ritaglio di contenuto è ammesso solo quando rapporto d'aspetto e lato lungo corrispondono alla famiglia di riferimento 848×679: tolleranza d'aspetto 5%, lato lungo 800–900 pixel. Fuori calibrazione anche l'anchor legge l'immagine intera e il retry BODY può riempire una tabella vuota, ma non sostituirne una esistente. Per riempire `soggetti` vuoto, sia in calibrazione sia fuori, ogni riga proposta deve raggiungere `RETRY_CONF_MIN` e contenere NDG o denominazione non nulli; le altre righe vengono scartate. Vedi [ADR 0004](adr/0004-budget-retry-derivato-dalle-aree.md).
<!-- Source: src/extraction/imaging.py:19; src/extraction/imaging.py:52; src/extraction/config.py:78; src/extraction/pipeline.py:92; src/extraction/pipeline.py:138; src/extraction/pipeline.py:231; src/extraction/pipeline.py:266 -->

### Layer LLM e prompt

`llm_factory.create_chat_model()` è la factory del motore. Rifiuta chiavi mancanti, provider sconosciuti, nomi che non appartengono a nessuna famiglia e combinazioni provider/modello incoerenti; accetta ancora variabili di credenziale precedenti con avviso di deprecazione. Tutto ciò che cambia per famiglia sta in `src/extraction/model_adapters.py`, un adapter per famiglia scelto da `adapter_for()` ([ADR 0016](adr/0016-adapter-per-famiglia-di-modelli.md)): OpenAI usa output strutturato; `gemini-1.5*` usa `json_mode`; le altre famiglie Gemini percorrono JSON libero con validazione Pydantic manuale, e la famiglia Gemini 3 riceve `LLM_THINKING_LEVEL`. `vlm_client.call_vlm()` delega all'adapter e calcola `_meta` e costo; l'adapter decide anche quali errori del provider sono rifiuti permanenti (`is_permanent_error()`), che `call_vlm_with_retry()` non ritenta. Queste sono diramazioni dell'implementazione, non una garanzia sulla compatibilità futura dei provider.
<!-- Source: src/extraction/llm_factory.py:21; src/extraction/model_adapters.py:207; src/extraction/model_adapters.py:218; src/extraction/vlm_client.py:22 -->

Il wrapper tenta fino a tre volte. `ValueError`, `KeyError`, `IndexError` e rifiuti permanenti del provider interrompono la chiamata. La pipeline aggrega token, costo e latenza da `_meta`. Un modello privo di prezzo vale zero nella stima. Il desktop non effettua chiamate VLM.

`src/prompt_store.py` valida i prompt in `prompts/*.json` prima del batch. Con `PROMPTS_DIR` esplicito deve essere valida quella directory. Altrimenti vale il primo catalogo interamente caricabile. La copia resta in memoria. Il desktop usa il catalogo locale delle pagine `assets/templates/bper/prompts.json`.

### Layer di orchestrazione

`ExtractionPipeline` conserva l'ordine anchor → main → merge → normalizzazione `tipo` → retry → coerenza → metadati → appiattimento soggetti → campi canonici → stato. Il gate anchor annulla realmente i valori sotto `ANCHOR_CONF_MIN` prima di hint e merge. I retry selezionano le aree deboli nell'ordine HEADER, BODY, FOOTER e le eseguono in parallelo entro il budget disponibile. Vedi il [flusso multi-pass](05-workflows.md#pipeline-di-estrazione-multi-pass).
<!-- Source: src/extraction/pipeline.py:110; src/extraction/pipeline.py:122; src/extraction/pipeline.py:295 -->

`BatchRunner` condivide due ChatModel fra i worker. I retry usano un executor temporaneo per immagine, quindi le chiamate simultanee al provider possono superare il numero di immagini in elaborazione. `LocalExtractionClient` usa il [processo offline](adr/0046-processo-locale-di-estrazione.md).

L'appiattimento dei primi quattro soggetti usa lo stesso `pick_best()` dei retry per le dodici chiavi numerate e aggiorna `_field_sources` solo quando vince il candidato tabellare, con la sorgente della tabella accettata ([ADR 0004](adr/0004-budget-retry-derivato-dalle-aree.md)). Restano limiti del risultato: i campi prodotti dal flatten non aggiungono `evidence_text`, il main assegna una sorgente anche ai campi assenti, le correzioni di coerenza non registrano la trasformazione e i retry falliti non aggiungono metadati. `creazione` appartiene a HEADER; solo i cinque tooltip sono esclusi esplicitamente dai retry in `UNRETRIED_FIELDS`, perché la loro posizione transitoria non autorizza un ritaglio fisso. La suite verifica che ogni campo abbia esattamente una politica di retry e che mapping CSV e definizioni canoniche coprano `FIELD_KEYS`; non sono guardie di avvio.
<!-- Source: src/extraction/pipeline.py:180; src/extraction/pipeline.py:203; src/extraction/pipeline.py:353; src/extraction/pipeline.py:378; src/extraction/config.py:105; src/extraction/config.py:122; tests/test_domain_vocabulary.py:11; tests/test_pipeline_postprocessing.py:187 -->

### Layer di valutazione

`evaluation.py` carica la ground truth, calcola accuratezza RAW/FILTERED ed esporta report. `normalization.py` contiene confronti, normalizzazioni, `pick_best()` e `dataset_mismatch_guard()`. La funzione di modulo `build_debug_report(outputs, gt, path)` riceve la ground truth; il metodo `Evaluator.build_debug_report(outputs, path)` usa quella già conservata nell'istanza. Vedi [valutazione dell'accuratezza](05-workflows.md#valutazione-dellaccuratezza).
<!-- Source: src/extraction/evaluation.py:47; src/extraction/evaluation.py:88; src/extraction/evaluation.py:139; src/extraction/evaluation.py:269; src/extraction/normalization.py:120; src/extraction/normalization.py:218 -->

### Layer di cattura e rilevamento dell'edge-agent

Il worker BPER possiede camera e stato delle visite. Una visita identifica un'immagine normalizzata invariata tramite dimensioni, modalità colore e digest dei pixel; il pHash serve a limitare lavoro di routing, senza decidere se una pratica è nuova. `PageRegistry` risolve nomi del router e template, `StabilityTracker` richiede conferme e permanenza. Il set dei nomi già elaborati guida l'operatore: non impedisce di acquisire ancora la stessa pagina in una visita diversa.
<!-- Source: src/edge-agent/workers/capture/bper_capture_worker.py:55; src/edge-agent/workers/capture/bper_capture_worker.py:267; src/edge-agent/workers/capture/bper_capture_worker.py:329; src/edge-agent/page_registry.py:69; src/edge-agent/stability.py:10 -->

Il client assegna il progressivo e conferma dopo la scrittura su archivio e replica. Lo smistatore invia un lavoro alla volta al processo offline. Il limite configurabile riguarda la pipeline iniettata. Tabella ed Excel seguono il [prefisso contiguo](adr/0046-processo-locale-di-estrazione.md).

Le conferme sono associate a `(job_id, sequenza)` e quindi a visita e pagina. Solo la conferma corrente può completare o liberare la cattura pendente. `force_capture()` inserisce un comando; il loop lo esegue nel thread che usa e chiude mss. Una chiamata router in corso può ritardare il comando. Vedi [ADR 0046](adr/0046-processo-locale-di-estrazione.md) e [0014](adr/0014-acquisizione-per-visita-con-esito.md).
<!-- Source: src/edge-agent/workers/capture/bper_capture_worker.py:216; src/edge-agent/workers/capture/bper_capture_worker.py:278; src/edge-agent/workers/capture/bper_capture_worker.py:299; src/edge-agent/workers/capture/bper_capture_worker.py:722 -->

L’unico [routing attivo](05-workflows.md#routing-di-pagina-edge-agent) è ML locale. La configurazione disabilita router remoti e upload generico.

## Flusso dei dati

Il contratto centrale è un risultato per immagine: campi, liste tabellari, `canonical_fields`, `_attempts`, `_meta_agg`, `_field_sources`, `_content_crop` e `_status`. L'uscita anticipata senza anchor omette `canonical_fields`. Il client aggiunge pagina, numero, confidenza del routing e `_capture_sequence`; un'eccezione del motore diventa un risultato ridotto `ERROR` con campi vuoti. Un errore diagnostico aggiunge `_diagnostic_error` conservando il risultato.
<!-- Source: src/extraction/pipeline.py:151; src/extraction/pipeline.py:196; src/edge-agent/local_extraction_client.py:170; src/edge-agent/local_extraction_client.py:182 -->

Nel batch gli output sono indicizzati dallo stem del file e salvati prima della valutazione. Dal vivo ogni cattura ha un progressivo e una copia persistente. Quando l’estrazione riesce il risultato sostituisce i pixel salvati. Il motore incrementale `PracticeEngine` li raggruppa per numero pratica PEF (le righe storiche senza numero per NDG normalizzato), applica `pick_best()` solo fra celle abbinate allo stesso soggetto o fido e produce `PracticeRecord`. `consolidate_practice()` unisce poi le sessioni della stessa pratica, con la lettura più recente di ogni campo. La tabella e l'export Excel riusano questa fusione. `LocalExtractionClient.export_practice()` scrive una versione solo per una pratica completa e registra acquisizioni, correzioni, decisioni ed export, firmati dall'operatore, in un registro append-only con catena di hash nell'archivio cifrato ([ADR 0056](adr/0056-export-per-pratica-tra-sessioni.md), [0057](adr/0057-versioni-export-acquisizioni-operatore.md), [0058](adr/0058-nessun-export-parziale.md)). Excel contiene 45 colonne, NDG e denominazione all'inizio, due righe di intestazione e una riga per pratica; i valori sono testo anche quando iniziano con `=` o hanno segno negativo.
<!-- Source: src/extraction/imaging.py:29; src/extraction/cli.py::main; src/extraction/normalization.py:40; src/edge-agent/practice_consolidation.py:67; src/edge-agent/practice_consolidation.py:87; src/edge-agent/ui/data_table_tab.py:194; src/edge-agent/excel_export.py:92; src/edge-agent/excel_export.py:124; src/edge-agent/excel_export.py:177 -->

## Configurazione

Le impostazioni del motore vengono dall'ambiente; quelle della cattura e del router da `AgentConfig`. Le geometrie delle immagini e la mappa delle aree sono costanti del motore, mentre `RETRY_CONF_MIN`, `MAX_IMAGE_LONG_SIDE` e i limiti di parallelismo possono essere configurati via ambiente. I prompt hanno un catalogo dedicato e le pagine un catalogo distinto. Non è presente un sistema separato di feature flag o profili dev/staging/prod: i punti di variazione sono ambiente, INI, parametri Python e scelte della UI.
<!-- Source: src/extraction/config.py:7; src/extraction/config.py:59; src/extraction/config.py:65; src/extraction/config.py:105; src/edge-agent/config.py:123; src/prompt_store.py:220; src/edge-agent/page_registry.py:40 -->

La configurazione del provider riguarda solo i file affidati alla CLI o a Tkinter. La build dell’Edge Agent deve rimanere priva di credenziali.

Vedi anche: [Tech Stack](03-tech-stack.md), [Workflow](05-workflows.md), [Modello dei dati](06-data-model.md), [API Python](12-python-api.md), [ADR](adr/README.md).
