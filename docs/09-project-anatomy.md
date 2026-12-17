# Anatomia del progetto

Questa è la mappa operativa di `poc-data-extraction`: moduli, configurazione, comandi e avvio. Per il design vedi [Architettura](04-architecture.md), per il setup [Come iniziare](07-getting-started.md), per firme e segnali le [API Python](12-python-api.md).

Tre fatti orientano la lettura di tutto il resto:

- **Gli entry point sono script Python**, con launcher Windows `run_edge_agent.bat` e build portable `build_exe.bat` + `edge_agent.spec`. `pyproject.toml` registra solo i marker pytest; non esistono metadati di build, `Makefile` o `setup.py`.
- **Esiste una suite pytest** in `tests/`, con dipendenza di sviluppo in `requirements-dev.txt`. CI e Docker restano assenti; l’accuratezza con provider reali richiede una baseline esterna.
- **Configurazione** — La CLI e Tkinter leggono il provider dall’ambiente. L’INI governa la postazione di cattura. Il router del desktop è sempre locale.

## Albero delle directory

Il repository raccoglie i sorgenti in **`src/`** (`src/extraction/`, `src/edge-agent/`, `src/training/`, `src/prompt_store.py`) più gli entry point alla radice (`main.py`, `gui_app.py`, `run_edge_agent.bat`, `build_exe.bat`, `edge_agent.spec`). L'edge-agent raggiunge `src/` inserendolo in `sys.path` tramite `app_paths.src_dir()` (`src/edge-agent/local_extraction_client.py:18-20`), mentre `main.py` e `gui_app.py` inseriscono `src/` (e `src/edge-agent/` con `--gui`) all'avvio.

```
poc-data-extraction/
  main.py                      # Shim di ingresso: con --gui avvia il bootstrap desktop, altrimenti carica .env e importa l’API batch
  gui_app.py                   # Entry point GUI Tkinter (aggiunge src/ a sys.path, carica .env prima di extraction)
  run_edge_agent.bat           # Launcher Windows: bootstrap auto-riparante della .venv + avvio src/edge-agent/edge_agent.py
  requirements.txt             # Dipendenze applicative, training offline e PyInstaller (vincoli laschi)
  requirements-dev.txt         # pytest
  pyproject.toml               # Configurazione pytest (pythonpath = ["src", "src/edge-agent"]) e marker slow
  build_exe.bat                # Build e ZIP portable dell’edge-agent
  edge_agent.spec              # Specifica PyInstaller (punta a src/edge-agent/ e src/)
  tests/                       # Suite automatica della logica locale (estrazione, edge-agent, training)
  tools/                       # Script di verifica (check.py) e calibrazione prototipi/frame
  processes/                   # Definizioni JSON del processo BPER (bper-p1.json)
  prompts/                     # Catalogo prompt LLM: un JSON per prompt, letto e validato una volta all'avvio
  .env.example                 # Template delle env var (commenti in italiano); da copiare in .env
  .env                         # Segreti locali (in gitignore, presente solo in locale)
  .gitignore                   # Esclusioni locali, fra cui .env, .venv, build e dist
  AGENTS.md / CLAUDE.md        # Guide operative e vincoli architetturali per gli assistenti AI
  README.md                    # README in italiano, incl. la ricetta di build PyInstaller

  src/                         # Sorgenti applicativi e di addestramento
    prompt_store.py            # Loader del catalogo prompt: solo stdlib, fuori da src/extraction/ per non tirarsi dietro LangChain
    training/                  # Package offline per dataset supervisionato e addestramento LiLT
      schema.py                # Vocabolario dei 45 campi e 37 ruoli semantici (letto da src/extraction/fields.py)
      alignment.py             # Allineamento dei valori revisionati sui token OCR e geometria delle celle
      dataset.py               # Costruzione del dataset dagli split di data/dataset e dalla cache del lettore, supervisione e audit anti-leakage
      model.py                 # Chunking senza taglio tabella FIDI, augmentation, training LiLT e inferenza CPU/GPU
      evaluation.py            # Decoder campi e metriche rigorose (disponibilità OCR, F1 parole, accuratezza campi)
      modal_train.py           # Entry point remoto Modal per training GPU e scaricamento cpu_model
      README.md                # Istruzioni per preparazione dataset e training locale/remoto
    extraction/                # Package del motore -- pipeline, valutazione, nessuna UI
      __init__.py              # Re-export dell'API pubblica (la superficie di `from extraction import *`)
      config.py                # Configurazione import-time della pipeline + coordinate crop, pricing, mappe aree di retry
      fields.py                # FIELD_KEYS (45 chiavi), mappatura CSV_TO_SCHEMA per la ground truth
      field_definitions.py     # Display-name canonico + page_key per ogni chiave schema
      page_definitions.py      # Chiavi/nomi canonici delle pagine e cinque pagine sorgenti e quattro gruppi export
      canonical_mapping.py     # build_canonical_field_entries() -- forma di output client-facing
      schemas.py               # Modelli Pydantic: ExtractionResponse, AnchorResponse, FieldResult, ...
      prompts.py               # Costanti dei prompt VLM (main, anchor, 3 retry per area) lette da prompts/*.json
      normalization.py         # Normalizzazione testo, classify_field(), pick_best(), dataset_mismatch_guard()
      imaging.py               # normalize_image(), crop_relative(), codifica PNG, salvataggio debug crop
      vlm_client.py            # call_vlm() / call_vlm_with_retry(), stima costi, percorsi schema Gemini
      llm_factory.py           # create_chat_model() -- l'unica factory di provider LLM (legge LLM_API_KEY)
      model_adapters.py        # Adapter per famiglia di modelli (OpenAI, Gemini 1.5/2.x/3.x)
      pipeline.py              # ExtractionPipeline: orchestrazione anchor -> main -> retry
      evaluation.py            # Loader ground truth, eval_outputs(), report di debug, riepilogo costi
      cli.py                   # main() CLI + BatchRunner + run_extraction_batch() (condiviso con la GUI Tkinter)
    edge-agent/                # App PyQt6 di cattura live (import a nome piatto; richiede src/edge-agent/ in sys.path)
      edge_agent.py            # Entry point Qt: carica .env, applica il tema (theme.py), AgentConfig, MainWindow
      config.py                # AgentConfig: parsa config.ini con default per singola chiave
      config.ini               # INI committato -- l'intera configurazione dell'edge-agent (vedi sotto)
      local_extraction_client.py # Accoda frame e pubblica risultati in ordine di acquisizione
      extraction_pool.py       # Accodamento dei lavori
      extraction_service.py    # Processo locale, timeout e ripresa
      offline_extraction.py    # OCRia-nano, LiLT e decoder
      recovery_store.py        # Archivio cifrato e replica
      practice_versions.py     # Registro delle versioni
      practice_consolidation.py# Consolidamento per PEF, NDG per lo storico
      excel_export.py          # Workbook con intestazione a due livelli
      app_paths.py             # Percorsi da sorgente e bundle
      bootstrap.py             # Preflight prima dell’import della UI
      error_report.py          # sys.excepthook: un errore in uno slot Qt viene registrato e mostrato, non chiude l'app
      llm_router.py            # MLPageRouter locale
      dinov3_router.py         # Backbone e riferimenti DINOv3
      screen_head.py           # Lettura delle patch
      screen_decision.py       # Pagina ammessa o motivo di scarto
      page_classifier.py       # Geometria condivisa e confronto storico DINOv2
      image_ops.py             # preprocess_for_ocr() (scala/unsharp/autocontrast), encoder png8/webp
      frame_normalize.py       # normalize_frame(): dal monitor intero alla finestra applicativa
      theme.py                 # Token di colore, stylesheet, chiaro/scuro come Windows (top-level: non importa ui né extraction)
      ui/
        main_window.py         # Navigazione in alto, barra di stato (Avvia/Ferma), pagine Cattura, Dati estratti, Coda e Mappa (+ Debug con --debug), avviso alla chiusura
        shell.py               # NavBar e StatusHeader
        widgets.py             # Card, CollapsiblePanel, nome file di export
        icons.py               # Icone e illustrazioni SVG adattate al tema
        capture_tab.py         # Scelta e riepilogo della sessione, guida alla pratica, scatto manuale, export, registro richiudibile
        data_table_tab.py      # Vista a foglio: righe = pratiche, colonne = campi canonici, ricerca, correzione dei valori
        frozen_table.py        # Tabella con le prime colonne fisse (NDG, denominazione e numero pratica)
        debug_tab.py           # Visualizzatore prompt/risposta del router LLM
        overlay.py             # Bordo rosso sul monitor catturato
      workers/capture/
        base_capture_worker.py # Loop FPS su QThread; segnali tick / error / llm_debug
        bper_capture_worker.py # Flusso BPER: dedup pHash, routing pagina, stabilità, ingest_frame()
        default_capture_worker.py # Upload remoto disabilitato
      assets/templates/bper/
        prompts.json           # Catalogo delle pagine
        dinov3-router.json     # Riferimenti e classificazione su ritaglio
        screen-head.json       # Testa per lo scatto automatico
        screen-references.json # Esempi in osservazione

  data/
    desktop-multiapp/          # Inventario per il riconoscimento del monitor
    processo-mutui/            # Grafo e registro operativo
    README.md                  # Mappa dell'archivio
    dataset/                   # Archivio pulito (ADR 0027): pratiche/<id>/<pagina>-<NN>.png (INPUT_DIR predefinito: pratiche/51350695),
                               # valori.csv, schermate.csv, pratiche.csv

  docs/                  # Questa documentazione narrativa in italiano (indice, guide operative e ADR)
  .idea/                       # File di progetto PyCharm
  .venv/                       # Virtualenv locale (in gitignore; creato da run_edge_agent.bat)
```

## File di configurazione

### Configurazione dell'applicazione

- `.env.example` descrive le opzioni VLM. Le chiavi servono a CLI e Tkinter e restano fuori dai file versionati e dal pacchetto offline.
- `src/edge-agent/config.ini` contiene `[agent]` con `fps = 3`, titolo vuoto, `router = ml`, monitor 1, bordo attivo, riduzione in tray alla chiusura, avvio nascosto e cattura automatica inizialmente disattivati e `route_retry_seconds = 1.0`. `[debug]` ha `show_llm_tab = false`. Un INI precedente non abilita provider o upload remoti.

- **`src/edge-agent/assets/templates/bper/prompts.json`** è il catalogo locale delle pagine. `PageRegistry.load()` valida nomi, ordine e template per worker e selettore della UI. I prompt di estrazione VLM risiedono separatamente in `prompts/*.json`.

- Gli [asset del desktop](adr/0041-edge-agent-solo-offline.md) includono anche materiale storico. `bper_page_prototypes.json` non governa lo scatto automatico.

### Build / tooling

- **`requirements.txt`** raccoglie le dipendenze condivise, le librerie per DINOv3, OCR e LiLT e PyInstaller. Gli asset locali sono necessari al [desktop offline](adr/0041-edge-agent-solo-offline.md).
- **`run_edge_agent.bat`** -- vedi Script più avanti; è di fatto anche lo strumento di setup ambiente su Windows.
- **`requirements-dev.txt`** installa pytest; esegui `python -m pytest tests`. Non sono configurati linter, formatter, tox, pre-commit, Docker o CI.

### Editor / IDE

- **`.claude/settings.local.json`** -- impostazioni di permesso locali di Claude Code, in gitignore e non versionate.
- **`.idea/`** -- metadati di progetto PyCharm; `.idea/.gitignore` esclude le parti volatili.

### Committato vs. gitignore

Committati: `.env.example`, `src/edge-agent/config.ini`, il catalogo delle pagine e i JSON dei prompt, `requirements.txt`, `data/` per intero, salvo i pesi dei modelli. In gitignore (`.gitignore`): `.env` e varianti, `*.safetensors`, `/outputs/` (risultati della CLI), `.venv/`, `__pycache__/`, `build/`, `dist/`, `*.spec` (salvo `edge_agent.spec`), `temp_uploads/`, `test_no_gt/`, `debug.log`, `*.mp4` (registrazioni della PEF), `.scratch/`, `.claude/settings.local.json`, `.tritech/` (stato locale degli strumenti e database del simulatore).

## Variabili d'ambiente

Tutte le variabili della pipeline sono lette via `os.getenv()` **al momento dell'import del modulo** in `src/extraction/config.py` -- vengono fotografate in costanti quando `extraction` viene importato la prima volta. Conseguenze: (a) vanno impostate prima di qualsiasi `import extraction`, ed è per questo che gli entry point CLI e Tkinter chiamano prima `load_dotenv()`, mentre l’edge-agent completa il preflight prima di importare il motore; (b) valori numerici malformati (`PARALLEL_WORKERS`, `MAX_CALLS_PER_SCREEN`, `ANCHOR_CONF_MIN`) sollevano `ValueError` all'import, non all'uso (`src/extraction/config.py:10,58,102`).

| Variabile | Default | Obbligatoria | Scopo | Letta in |
|---|---|---|---|---|
| `LLM_API_KEY` | — | solo per VLM da file | Chiave del provider, anche da Tkinter o ambiente legacy | `src/extraction/llm_factory.py`, `gui_app.py` |
| `OPENAI_API_KEY` | — | no | Ripiego legacy per OpenAI | `src/extraction/llm_factory.py` |
| `EDGE_AGENT_MODELS_DIR` | `models/` | no | Radice dei modelli locali | `src/edge-agent/app_paths.py` |
| `EDGE_AGENT_DET_MODEL` | ricerca locale | no | Percorso vincolante del detector se impostato | `src/edge-agent/app_paths.py` |
| `EDGE_AGENT_SMOKE` | non impostata | no | Con `1` evita i dialoghi di preflight e chiude automaticamente la finestra dopo 5 secondi; hook di smoke test | `src/edge-agent/bootstrap.py`, `src/edge-agent/edge_agent.py` |
| `GEMINI_API_KEY` | -- | no | Fallback legacy quando `LLM_PROVIDER=gemini` (emette `DeprecationWarning`) | `src/extraction/llm_factory.py:10-13,32-40` |
| `LLM_PROVIDER` | `openai` | no | Selettore di provider: `openai` o `gemini` | `src/extraction/config.py:17` |
| `LLM_MODEL` | `gpt-4o` | no | Modello per il passaggio principale | `src/extraction/config.py:18` |
| `LLM_MODEL_ANCHOR` | = `LLM_MODEL` | no | Modello per il passaggio anchor | `src/extraction/config.py:19` |
| `LLM_THINKING_LEVEL` | non impostata | no | `low`/`medium`/`high`; inviata come `thinking_level` alla famiglia Gemini 3, ignorata con avviso dalle altre, rifiutata se non valida | `src/extraction/config.py:19`, `src/extraction/model_adapters.py:196`, `src/extraction/model_adapters.py:228` |
| `INPUT_DIR` | `data/dataset/pratiche/51350695` | no | Cartella degli screenshot; verità da `dati.csv` o da `valori.csv` (ADR 0027) | `src/extraction/config.py` |
| `OUTPUT_DIR` | `outputs/<cartella di INPUT_DIR>` | no | Risultati della CLI e `debug_crops/` | `src/extraction/config.py` |
| `PARALLEL_ENABLED` | `1` | no | `0` disabilita il thread pool del batch | `src/extraction/config.py:12` |
| `EDGE_AGENT_MAX_JOBS` | `auto` | no | Limite per pipeline iniettata. Il client offline usa un solo posto. | `src/edge-agent/extraction_service.py` |
| `PARALLEL_WORKERS` | `4` | no | Parallelismo batch e valore di riserva per il limite configurabile. | `src/extraction/config.py`, `src/edge-agent/extraction_service.py` |
| `MAX_CALLS_PER_SCREEN` | `2 + len(AREA_TO_FIELDS)` (= `5`) | no | Budget di passaggi: massimo `N - 2` retry per area. Non limita le richieste di rete ritentate dal client; sotto 2 restano anchor e main salvo uscita anticipata | `src/extraction/config.py`, `src/extraction/pipeline.py` |
| `ANCHOR_CONF_MIN` | `0.95` | no | Annulla gli anchor sotto soglia prima di hint, merge ed eventuale uscita anticipata | `src/extraction/config.py`, `src/extraction/pipeline.py` |
| `RETRY_CONF_MIN` | `0.60` | no | Soglia sotto cui un campo seleziona la propria area per retry | `src/extraction/config.py`, `src/extraction/pipeline.py` |
| `MAX_IMAGE_LONG_SIDE` | `2000` | no | Limite del lato lungo all’ingresso di `extract_from_image()`; riduce le immagini più grandi preservando le proporzioni | `src/extraction/config.py`, `src/extraction/imaging.py` |
| `STOP_ON_ANCHOR_UNCERTAIN` | `0` | no | `1` = abbandona in anticipo una schermata quando entrambi gli anchor sono null | `src/extraction/config.py:55` |
| `DEBUG_MODE` | `0` | no | Log `[DEBUG]` verboso nel batch runner | `src/extraction/config.py` |
| `DEBUG_SAVE_CROPS` | `0` | no | Salva i ritagli intermedi in `OUTPUT_DIR/debug_crops` | `src/extraction/config.py` |
| `PROMPTS_DIR` | *(non impostata)* | no | Percorso alternativo del catalogo prompt. È l'unica variabile della pipeline letta **fuori** da `config.py`; se impostata diventa l'unico candidato, senza fallback sulla copia nel bundle | `src/prompt_store.py:222` |

`INPUT_DIR` e `PARALLEL_ENABLED` riguardano il batch. L’Edge Agent usa il router locale e il processo di lettura isolato. [Guida alla configurazione](10-configuration-guide.md)

Setup locale: `Copy-Item .env.example .env` (o `cp` su POSIX), imposta `LLM_API_KEY`, e -- per Gemini -- imposta `LLM_PROVIDER=gemini` più un modello Gemini in `LLM_MODEL` (i nomi modello incrociati tra provider vengono rifiutati all'avvio, `src/extraction/llm_factory.py:49-63`).

## Script ed eseguibili

Principali punti di ingresso per estrazione, cattura e distribuzione.

### Sviluppo / esecuzione

- `python main.py` -- estrazione batch CLI + valutazione. Legge la verità da un `dati.csv` in `INPUT_DIR` o dalle righe della pratica in `data/dataset/valori.csv` (`src/extraction/cli.py::main` solleva `FileNotFoundError` se non trova né l'uno né l'altro) e una `LLM_API_KEY` valida. Elabora ogni `.png`/`.jpg`/`.jpeg` in `INPUT_DIR` (ordinati lessicalmente), poi scrive `poc_outputs_improved.json` e `poc_debug_improved.csv` in `OUTPUT_DIR` e stampa le accuratezze RAW/FILTERED più la tabella dei costi per schermata (`src/extraction/cli.py::main`).
- `python main.py --gui` -- stesso shim, ma inserisce `src/edge-agent/` in `sys.path` e avvia l'edge-agent (`main.py:15-20`).
- `python gui_app.py` -- GUI desktop Tkinter. Esegue `run_extraction_batch()` su un thread in background; scrive `poc_outputs_gui.json`, `poc_results_gui.csv` e (se è stato selezionato un CSV di ground truth) `poc_debug_gui.csv` in una nuova cartella `outputs/gui/<data e ora UTC>/` accanto a `gui_app.py`, una per esecuzione (`src/gui_run.py`), non in `INPUT_DIR`. Carica `.env` prima del motore e usa provider/modello effettivi nei selettori iniziali.
- `python src/edge-agent/edge_agent.py [--debug]` -- l'edge-agent PyQt6 direttamente. `--debug` aggiunge il tab "Debug LLM" (`src/edge-agent/edge_agent.py:51`).
- `run_edge_agent.bat [--debug]` -- launcher Windows. Sonda `.venv\Scripts\python.exe` e ricostruisce la venv se il suo interprete di base è sparito (self-heal); alla prima esecuzione crea la venv (preferendo `py -3.13`, poi `py -3.12`, poi `python` -- deliberatamente non il semplice `py -3`, che potrebbe scegliere una 3.14 senza wheel di torch) e installa `requirements.txt`, quindi avvia l'edge-agent inoltrando tutti gli argomenti (`run_edge_agent.bat:19-75`).

### Setup / build

- `py -3.13 -m venv .venv` + `pip install -r requirements.txt` -- setup manuale dell'ambiente (il batch automatizza esattamente questo). torch rende lenta la prima installazione.
- `build_exe.bat` costruisce la directory portable con `edge_agent.spec`. `tools/package_portable.py` assembla `dist/EdgeAgent_<data>_OFFLINE.zip` con modelli locali e modello di ambiente. Distribuire l’intero pacchetto senza `.env` personale né chiavi.
- `pip install -r requirements-dev.txt` e `python -m pytest tests` -- installazione ed esecuzione della suite completa. `python tools/check.py` seleziona `not slow`, mantenendo i controlli puri della cache ed escludendo le inferenze DINOv2.

### Utility

- `claude_.bat` -- wrapper di comodo per Claude Code; non fa parte dell'applicazione.

Non esistono comandi di lint o migrazione database; il progetto non avvia un server da distribuire.

## Avvio e sequenza di boot

### CLI (`python main.py`)

1. **`main.py`** carica `.env` per il batch. Con `--gui` passa subito al bootstrap desktop per presentare anche gli errori di avvio nella finestra Qt.
2. `from extraction import *` -- questo import è il momento della configurazione: `src/extraction/config.py` fotografa tutte le env var in costanti adesso.
3. `extraction.cli.main()` risolve la verità con `resolve_ground_truth` da `dati.csv` locale o `data/dataset/valori.csv`. `BatchRunner` crea i client main e anchor prima del pool, elabora le immagini di `INPUT_DIR` e scrive i risultati in `OUTPUT_DIR`.
4. **Verifica di funzionamento:** l'esecuzione termina con le righe `Saved outputs: ...` / `Saved debug report: ...` più le tabelle di accuratezza e costo su stdout.

### GUI Tkinter (`python gui_app.py`)

1. `gui_app.py` carica `.env` prima di importare `extraction`. La configurazione già esportata prevale sul file; la chiave può anche essere inserita nel campo in-app ([ADR 0016](adr/0016-adapter-per-famiglia-di-modelli.md)).
2. La finestra si apre con provider e modello effettivi e suggerimenti del provider selezionato; la creazione del menu conserva anche un modello configurato fuori catalogo. I suggerimenti sono alimentati da `PROVIDER_MODELS` (`src/extraction/config.py:22-33`). L'estrazione parte solo alla pressione del pulsante; la costruzione dei modelli (e quindi la validazione della chiave) avviene dentro `run_extraction_batch()` in quel momento.
3. **Verifica:** l'albero dei risultati si popola, il pannello di riepilogo mostra accuratezza/costi, i file di output compaiono nella directory di lavoro.

### Edge-agent (`python src/edge-agent/edge_agent.py`, `run_edge_agent.bat`, oppure `python main.py --gui`)

1. Preparazione dell’ambiente, tema e preflight offline.
2. Istanza singola, identificazione dell’operatore e apertura dell’archivio.
3. `MainWindow` crea il client e la coda. `BPERCaptureWorker` controlla il monitor e le visite.
4. Il processo figlio elabora gli scatti salvati. Il client ricostruisce le righe in ordine.

### Dipendenze di servizio all'avvio

Il desktop usa pesi locali e SQLite. OpenAI e Google Gemini via HTTPS riguardano CLI e Tkinter. Le dipendenze del classificatore DINOv2 servono per i confronti storici.

## Porte, URL ed endpoint dei servizi

Il client desktop usa IPC locale e modelli su disco. Gli indirizzi HTTP dell’ingest remoto e di MinIO appartengono al codice storico disabilitato. CLI e Tkinter chiamano le API HTTPS dei provider. Il server HTTP del [simulatore](../bper-emulator/README.md) si avvia separatamente, di norma su `127.0.0.1:8765`.

Per confermare che l'app è in salute si leggono i suoi output, non una porta: la CLI stampa il report su stdout, le GUI mostrano i risultati nei loro tab, e `DEBUG_MODE=1` / `DEBUG_SAVE_CROPS=1` / `--debug` sono le leve diagnostiche (vedi [Come iniziare](07-getting-started.md) per la prima esecuzione e [Architettura](04-architecture.md) per come i pezzi si connettono). Le ricette di configurazione per gli scenari comuni sono nella [Guida alla configurazione](10-configuration-guide.md).
