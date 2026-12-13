# Guida alla configurazione e all'uso

Questo progetto si configura quasi interamente con variabili d'ambiente, con un'eccezione: l'edge-agent PyQt6 legge le proprie impostazioni da `src/edge-agent/config.ini`. Non c'è database da predisporre né server da avviare. La CLI legge screenshot e ground truth; Tkinter accetta immagini con valutazione opzionale, mentre l’edge-agent acquisisce il monitor senza CSV di riferimento. Questa guida costruisce una configurazione funzionante da zero, spiega la scelta OpenAI-vs-Gemini che guida la maggior parte del setup, offre ricette copia-incolla per le manopole che girerai davvero, elenca i comandi ricorrenti (Windows/PowerShell-first -- la macchina di sviluppo è Windows 11 con Python 3.13) e documenta gli errori che incontrerai quando qualcosa non va.

Per il catalogo completo di ogni variabile d'ambiente e chiave di configurazione, vedi [Anatomia del progetto](09-project-anatomy.md). Per il primo setup, vedi [Come iniziare](07-getting-started.md). Per dipendenze e dettagli sui provider, vedi [Tech Stack](03-tech-stack.md).

## Procedura di configurazione

La pipeline legge tutta la sua configurazione al momento dell'import. **`src/extraction/config.py`** esegue le chiamate `os.getenv()` al caricamento del modulo, quindi i valori si congelano nel momento in cui `from extraction import *` viene eseguito in `main.py:8`. Impostare una variabile d'ambiente dopo l'avvio del processo non ha effetto. Questo conta per l'ordine dei passi qui sotto.

**Passo 1 -- Creare l'ambiente virtuale.** Su Windows, `run_edge_agent.bat` lo fa per te (preferisce Python 3.13, poi 3.12, e installa `requirements.txt` alla prima esecuzione -- `run_edge_agent.bat:50-54,67-69`; se la venv esistente ha l'interprete di base rotto, la ricostruisce da sola). Manualmente:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Il download di torch/torchvision è la parte lenta; serve solo al router ML di pagina dell'edge-agent. Se ti serve solo la CLI, basta un'installazione minimale (`langchain-core langchain-openai langchain-google-genai pillow pandas python-dotenv`).

**Passo 2 -- Creare il tuo `.env`.** Copia il template:

```powershell
Copy-Item .env.example .env
```

`main.py:7` chiama `load_dotenv()` prima di importare il package `extraction`, quindi tutto ciò che sta in `.env` è nell'ambiente prima che `src/extraction/config.py` lo legga. L'edge-agent carica esplicitamente la stessa `.env` di root (`src/edge-agent/edge_agent.py:9-13`). `.env` è in gitignore (`.gitignore` copre `.env*`) -- che rimanga così.

**Passo 3 — Configurare la chiave per CLI e Tkinter.** `LLM_API_KEY` è la sola variabile che devi fornire; tutto il resto ha default funzionanti. Senza, `create_chat_model()` solleva in `src/extraction/llm_factory.py:41-44`:

```
API key required. Set LLM_API_KEY env var or pass api_key=.
```

Sostituisci il placeholder di `.env.example` con una chiave reale. Anche `gui_app.py` carica `.env` prima del motore, senza sovrascrivere le variabili già esportate. Il campo API key è precompilato con la regola della CLI (`resolve_api_key()`): `LLM_API_KEY` se non è vuota, altrimenti `OPENAI_API_KEY` o `GEMINI_API_KEY` secondo il provider, anche quando lo si cambia nel menu; una chiave inserita manualmente resta. I selettori iniziali usano provider e modello effettivi ([ADR 0021](adr/0021-dotenv-prima-del-motore-nella-gui-tkinter.md)).

**Passo 4 -- Scegliere provider e modello (opzionale).** I default in `src/extraction/config.py:17-18` sono `LLM_PROVIDER=openai` e `LLM_MODEL=gpt-4o`. Con una chiave OpenAI non cambi nulla. Per passare a Gemini, vedi Profili d'ambiente -- provider e modello devono muoversi insieme o la factory li rifiuta.

**Passo 5 -- Mettere i dati dove la CLI li cerca.** La CLI legge gli screenshot da `INPUT_DIR`, default `data/dataset/pratiche/51350695` (la pratica di riferimento), e la verità da un `dati.csv` in quella cartella oppure dalle righe della pratica in `data/dataset/valori.csv` (ADR 0032). Per le pratiche dell'archivio non serve preparare nulla. La GUI Tkinter e l'edge-agent non ne hanno bisogno: la GUI Tkinter è l'alternativa per estrarre **senza** ground truth.

**Desktop offline.** Il preflight verifica modelli e cache locali prima di avviare la cattura.

### Dipendenze d'ordine che mordono

- `INPUT_DIR` va impostata **prima** dell'avvio del processo: `GROUND_TRUTH_CSV` e `DEBUG_CROP_DIR` sono calcolate da essa all'import (`src/extraction/config.py:9,94`). Esportarla dopo il lancio non fa nulla.
- `LLM_PROVIDER` e `LLM_MODEL` devono essere coerenti (provider OpenAI vuole un modello OpenAI e viceversa). La factory lo impone -- vedi Risoluzione dei problemi.
- L’edge-agent esegue `bootstrap.run_preflight()` prima dell’import di `ui.main_window` per verificare gli asset locali.

## Profili d'ambiente

Non ci sono profili dev/staging/prod -- nessun file di config per ambiente e nessun selettore di profilo. La configurazione è un unico insieme piatto di variabili d'ambiente più un file INI. CLI e Tkinter configurano il provider VLM. Il desktop usa il router locale.

### OpenAI vs Gemini (la scelta principale)

Il provider si seleziona con `LLM_PROVIDER` e si risolve in `create_chat_model()` (`src/extraction/llm_factory.py:46-77`). I due profili differiscono in tre variabili.

**Profilo OpenAI (default).** Nulla oltre la chiave:

```
LLM_PROVIDER=openai
LLM_API_KEY=sk-la-tua-chiave-openai
LLM_MODEL=gpt-4o
```

Modelli OpenAI validi secondo `PROVIDER_MODELS` (`src/extraction/config.py:22-23`): `gpt-4o`, `gpt-4o-mini`, `o1`, `o1-mini`.

**Profilo Gemini.** Cambia provider, chiave e modello insieme:

```
LLM_PROVIDER=gemini
LLM_API_KEY=la-tua-chiave-gemini
LLM_MODEL=gemini-1.5-flash
```

Modelli Gemini validi (`src/extraction/config.py:24-32`): `gemini-1.5-pro`, `gemini-1.5-flash`, `gemini-2.0-flash`, `gemini-2.0-flash-exp`, `gemini-2.0-flash-thinking-exp`, `gemini-3-flash-preview`, `gemini-3.1-flash-lite-preview`. Il ramo Gemini imposta tutte e quattro le categorie di `safety_settings` a `BLOCK_NONE` (`src/extraction/llm_factory.py:64-71`). Anche l'output strutturato prende strade diverse per generazione di modello: `gemini-1.5*` usa json_mode con response schema, mentre 2.0+/3.x ricadono su JSON in forma libera più validazione Pydantic manuale (`src/extraction/vlm_client.py:15-18,134-183`).

Due manopole extra:

- `LLM_MODEL_ANCHOR` (`src/extraction/config.py:19`) fa usare al passaggio anchor (economico) un modello diverso dal main; default = `LLM_MODEL`.
- `LLM_THINKING_LEVEL` (`src/extraction/config.py:19`) -- `low`/`medium`/`high`. La decide la famiglia del modello (`src/extraction/model_adapters.py`, [ADR 0016](adr/0016-adapter-per-famiglia-di-modelli.md)): la famiglia Gemini 3 la riceve come `thinking_level`; se non la imposti vale il default del modello, che per Gemini 3 è `high`, il più lento e costoso. Le altre famiglie la ignorano con un avviso all'avvio; un valore diverso dai tre ammessi blocca l'avvio con un errore.

> **Servizio esterno:** entrambi i profili chiamano un'API a pagamento di terzi (OpenAI o Google) via rete. Serve una chiave valida e con credito per il provider scelto. La suite locale sostituisce il confine di rete; le esecuzioni dell’applicazione richiedono il provider reale.

### Profilo di debug

Tre interruttori indipendenti, nessuno legato a un "ambiente":

- `DEBUG_MODE=1` -- stampa log `[DEBUG]` di batch/pipeline (`src/extraction/cli.py::_debug_log`; default `0` in `src/extraction/config.py:92`). **Non elencata in `.env.example`** -- esiste solo nel codice.
- `DEBUG_SAVE_CROPS=1` -- scrive i crop intermedi in `OUTPUT_DIR/debug_crops` (`src/extraction/config.py:93-94`).

## Ricette di configurazione

Ogni ricetta elenca cosa cambiare, dove, e cosa dovresti vedere. Sono inclusi solo scenari che il codice supporta.

### Usare Google Gemini invece di OpenAI

In `.env`:

```
LLM_PROVIDER=gemini
LLM_API_KEY=la-tua-chiave-gemini
LLM_MODEL=gemini-1.5-flash
```

Risultato: `create_chat_model()` costruisce una `ChatGoogleGenerativeAI` (`src/extraction/llm_factory.py:56-75`). Richiede `langchain-google-genai`, importato pigramente solo su questo ramo.

### Passaggio anchor più economico del main

In `.env`:

```
LLM_MODEL=gpt-4o
LLM_MODEL_ANCHOR=gpt-4o-mini
```

Risultato: l'estrazione anchor dell'intestazione usa il modello economico mentre il passaggio main sull'intero contenuto usa `gpt-4o`. Entrambi i nomi fluiscono in `BatchRunner` (`src/extraction/cli.py::BatchRunner.__init__`), che crea due istanze ChatModel condivise separate (`src/extraction/cli.py::BatchRunner.__init__`).

### Puntare la pipeline a un'altra cartella dati

In `.env`:

```
INPUT_DIR=C:\data\bper_screens
```

Risultato: la CLI elenca `*.png`/`*.jpg`/`*.jpeg` da quella directory (`src/extraction/cli.py::main`), si aspetta `dati.csv` al suo interno (`src/extraction/config.py:9`) e vi scrive `poc_outputs_improved.json` / `poc_debug_improved.csv` (`src/extraction/cli.py::main`). Da impostare prima del lancio.

### Modificare i prompt o puntare a un catalogo alternativo

I prompt non stanno più nel codice: vivono in `prompts/`, un file JSON per prompt, letti e validati una volta all'avvio da `src/prompt_store.py`. Per cambiare cosa viene chiesto al modello si edita il JSON e si riavvia; non serve toccare Python né ricompilare. Nel pacchetto portable vale la copia accanto all'exe, che ha la precedenza su quella inclusa nel bundle.

Per lavorare su un catalogo separato (A/B di prompt, prove locali), in `.env`:

```
PROMPTS_DIR=C:\lavoro\prompt_alternativi
```

Risultato: quella directory diventa l'**unico** candidato (`src/prompt_store.py:222`), senza fallback sul catalogo del repo o del bundle: se è incompleta o malformata l'avvio fallisce, di proposito. La directory effettivamente caricata viene stampata come `[PROMPTS] catalog loaded from ...` dalla CLI e da `LocalExtractionClient`.

Due vincoli quando si edita un JSON: le graffe sono significative solo nei prompt che il codice formatta (`extraction_json_schema_instruction`, `extraction_anchor_hints`, `page_router_system`, `page_router_user`) e vanno raddoppiate (`{{`) se servono letterali; aggiungere un nuovo `{placeholder}` richiede anche una riga in `CATALOG` dentro `src/prompt_store.py`.

### Abilitare log di debug e salvataggio dei crop

In `.env`:

```
DEBUG_MODE=1
DEBUG_SAVE_CROPS=1
```

Risultato: la console mostra righe `[DEBUG]` per batch e avanzamento per schermata, e ogni crop intermedio finisce in `INPUT_DIR/debug_crops` (nomi tipo `screen 1__CONTENT.png`, `screen 1__HEADER_IN_CONTENT.png`, `screen 1__RETRY_HEADER.png`). Al termine la CLI stampa `Saved debug crops to: ...` (`src/extraction/cli.py::main`).

### Regolare il parallelismo

In `.env`:

```
PARALLEL_WORKERS=8
PARALLEL_ENABLED=1
```

Risultato: il batch runner usa un `ThreadPoolExecutor` a 8 thread quando c'è più di una schermata (`src/extraction/cli.py::BatchRunner.run`). Default: `4` e `1` (`src/extraction/config.py:11-12`) -- il default nel codice e quello in `.env.example` oggi coincidono. Imposta `PARALLEL_ENABLED=0` per forzare l'elaborazione sequenziale -- utile per leggere l'output per schermata o isolare un guasto.

Per il desktop, imposta `EDGE_AGENT_MAX_JOBS=2` nel file `.env` accanto a `EdgeAgent.exe` e riavvia l’applicazione per elaborare al massimo due screenshot alla volta. Il limite si applica a tutte le sessioni insieme. Gli screenshot in attesa restano nell’archivio locale.

I nuovi pacchetti usano `EDGE_AGENT_MAX_JOBS=auto`. Il calcolo usa il numero di CPU logiche disponibili meno una, con un minimo di un lavoro e un massimo di quattro. Con quattro CPU logiche partono fino a tre lavori. Una configurazione esistente che omette la variabile continua a usare `PARALLEL_WORKERS`.

Il timeout desktop `EDGE_AGENT_JOB_TIMEOUT_SECONDS` vale **600 secondi per tentativo**. Comprende l'invio dei pixel e l'attesa del risultato. Se scade, il dispatcher riavvia il lettore condiviso. Le letture interrotte possono riprovare una volta ciascuna. Un secondo tentativo può ripetere chiamate già arrivate al provider. I risultati già salvati e le schermate ancora in coda mantengono il loro progressivo. [Stati visibili in Coda](02-features.md#risultati-dal-vivo-ed-esportazione-excel)

### Far fermare una schermata sull'incertezza degli anchor

In `.env`:

```
STOP_ON_ANCHOR_UNCERTAIN=1
ANCHOR_CONF_MIN=0.95
```

Risultato: quando entrambi gli anchor sono nulli dopo l’applicazione di `ANCHOR_CONF_MIN`, la pipeline ritorna `_status="ANCHOR_UNCERTAIN"` e salta main e retry. Il gate azzera effettivamente i valori a bassa confidenza (`src/extraction/pipeline.py`). Nell’edge-agent questo stato completa la visita senza innescare un ciclo infinito di tentativi automatici.

### Limitare il costo per schermata

In `.env`:

```
MAX_CALLS_PER_SCREEN=5
```

Risultato: limita i passaggi logici di retry, non le richieste effettive al provider. La pipeline riserva anchor e main e assegna al retry `max(0, MAX_CALLS_PER_SCREEN - 2)` aree. Con 2 o meno restano i due passaggi iniziali, salvo uscita anticipata sugli anchor. Ogni passaggio può ritentare errori transitori dentro `call_vlm_with_retry()`, quindi il valore non è un tetto di rete o di spesa.

Il default è **derivato**, non un letterale: `2 + len(AREA_TO_FIELDS)` = `5` (`src/extraction/config.py:102-103`). Abbassarlo non riduce il costo in modo uniforme: taglia le aree in **coda** all'ordine di dichiarazione di `AREA_TO_FIELDS`, che è HEADER, BODY, FOOTER. Con `4` le aree ritentabili diventano due e `FOOTER` non viene mai riletta; siccome `FOOTER` possiede `note_della_richiesta`, su una pagina di note si perde esattamente il campo per cui quella pagina viene acquisita. Il perché in [ADR 0004](adr/0004-budget-retry-derivato-dalle-aree.md).

### Riconoscimento pagina dell'edge-agent

Il desktop impone `router = ml` anche con un vecchio file di configurazione. Il pacchetto usa DINOv3 con una testa lineare calibrata e riferimenti spaziali locali. Il preflight segnala gli asset mancanti. [Modelli e preparazione](../models/README.md#dinov3--riconoscimento-delle-schermate-pef)

### Configurare quale monitor cattura l'edge-agent

In `src/edge-agent/config.ini`, sezione `[agent]`:

```ini
monitor_index = 2
```

Risultato: `mss` cattura il monitor 2 (indicizzazione a partire da 1). Letto da `AgentConfig` in `src/edge-agent/config.py` (valori sotto 1 ricadono sul default). Se il monitor indicato non è collegato, la cattura non usa un altro schermo: va in pausa con l'avviso «Monitor non disponibile», non disegna il bordo rosso e riprende da sola quando il monitor torna disponibile (`_grab_raw()` in `src/edge-agent/workers/capture/bper_capture_worker.py`, [navigazione edge](navigazione-edge.md)). Un overlay a bordo rosso marca il monitor catturato quando `show_capture_border = true` (`config.ini:6`).

## Operazioni comuni

Esegui i comandi dalla root del progetto con la venv attiva (`.venv\Scripts\Activate.ps1`).

### Eseguire l'estrazione batch da CLI

```powershell
python main.py
```

Cosa fa (`src/extraction/cli.py::main`): trova la verità di `INPUT_DIR` (ADR 0032), elenca ogni immagine in `INPUT_DIR`, esegue l'estrazione multi-passaggio (in parallelo con più di un'immagine), valuta rispetto alla ground truth e scrive i risultati. Output atteso, grosso modo in ordine:

- `Parallel enabled: workers=4, screens=9` (`src/extraction/cli.py::BatchRunner.run`)
- `Done screen 1` ... per ogni schermata completata (`src/extraction/cli.py::BatchRunner.run`)
- Tabelle di accuratezza RAW e FILTERED da `evaluator.eval()` (`src/extraction/cli.py::main`)
- Un riepilogo token/costi per schermata da `print_cost_summary()` (`src/extraction/cli.py::main`)
- `Saved outputs: outputs\51350695\poc_outputs_improved.json` e `Saved debug report: outputs\51350695\poc_debug_improved.csv` (`src/extraction/cli.py::main`)

### Avviare la GUI desktop Tkinter

```powershell
python gui_app.py
```

Apre una finestra nativa con campo API key, dropdown provider/modello e selettori di file/CSV. Il CSV di ground truth qui è opzionale (`gui_app.py:263`), quindi questa è la via per estrarre screenshot estemporanei senza `dati.csv`. Gli output vengono scritti in una nuova cartella `outputs/gui/<data e ora UTC>/` accanto a `gui_app.py`, una per esecuzione: `poc_results_gui.csv`, (se è stato selezionato un CSV di GT) `poc_debug_gui.csv` e per ultimo `poc_outputs_gui.json` (`src/gui_run.py`). Un'esecuzione non sovrascrive mai quelle precedenti.

### Dimensioni delle immagini e soglia dei retry

`MAX_IMAGE_LONG_SIDE=2000` limita il lato lungo delle immagini all’ingresso della pipeline senza ingrandire quelle più piccole. `RETRY_CONF_MIN=0.60` seleziona le aree con campi sotto soglia; i valori nulli richiedono comunque un retry se il budget lo consente. Entrambe sono lette all’import (`src/extraction/config.py`).

### Avviare l’edge-agent (cattura live)

```powershell
.\run_edge_agent.bat            # raccomandato su Windows: crea/ripara la .venv, poi avvia
# equivalenti una volta che esiste una venv:
python src/edge-agent/edge_agent.py
python main.py --gui
```

`run_edge_agent.bat` sonda la `.venv` esistente, la ricostruisce se il suo interprete di base è sparito (`run_edge_agent.bat:23-29`) e inoltra qualsiasi argomento.

Chi configura la postazione imposta la frequenza e il filtro del titolo della finestra con `fps` e `window_title_contains` nella sezione `[agent]` di `config.ini`. Riavvia l’app dopo una modifica. Questi parametri restano esclusi dai comandi dell’operatore.

In **Cattura**, lascia **Nuova sessione** e premi **Avvia**, oppure scegli una sessione salvata e premi **Riprendi**. Porta PEF in primo piano sul monitor configurato. I frame stabili vengono accodati; un processo locale legge le immagini con OCRia-nano e LiLT. Dati Estratti mostra una riga per pratica e consente l’export Excel. «Acquisisci ora» accoda uno scatto della pagina scelta nel thread di cattura: non interrompe un routing già in corso. Un errore consente un nuovo tentativo; una visita completata non viene ripetuta finché il frame resta identico. Il riepilogo conta le schermate acquisite, quelle ancora in elaborazione e le pratiche estratte. `get_results()` attende i risultati precedenti prima di rendere visibili quelli successivi ([API Python](12-python-api.md), ADR [0013](adr/0013-risultati-nell-ordine-di-acquisizione.md), [0014](adr/0014-acquisizione-per-visita-con-esito.md), [0015](adr/0015-scatto-manuale-nel-thread-di-cattura.md)).

### Creare il portable Windows dell’edge-agent

```powershell
.\build_exe.bat
```

La build produce `dist/EdgeAgent` e lo ZIP datato con suffisso `_OFFLINE`. Comprende il checkpoint DINOv3 con la sua licenza, i modelli di estrazione locali e la configurazione del desktop. [Preparazione dei pesi](../models/README.md#dinov3--riconoscimento-delle-schermate-pef)

### Controllare risultati e log

La CLI stampa su stdout. Nel portable senza console, `src/edge-agent/edge_agent.py` reindirizza stdout/stderr su `edge-agent.log`; `_log_extraction()` conserva stato, confidenza, costi e provenienza, mentre la UI mostra i dati di business. Dopo un’esecuzione CLI, ispeziona:

- `outputs/<pratica>/poc_outputs_improved.json` -- risultati completi per schermata, inclusi `_meta_agg` (chiamate, token, `estimated_cost_usd`) e `_field_sources`.
- `outputs/<pratica>/poc_debug_improved.csv` -- classificazione per (schermata, campo); separato da `;`, `utf-8-sig` (si apre pulito in Excel).

La suite locale si esegue con `python -m pytest tests` dopo `pip install -r requirements-dev.txt`. Non esistono migrazioni database, seeding o comandi di avvio di un server.

## Risoluzione dei problemi

Ogni sintomo qui sotto è ancorato a una stringa d'errore o a un comportamento reale del codebase.

### CSV di ground truth non trovato

**Sintomo:**

```
FileNotFoundError: No dati.csv in <INPUT_DIR> and no archive workbook at <cartella superiore>\pratiche.xlsx
```

**Causa:** `INPUT_DIR` non contiene un `dati.csv` e non sta dentro `data/dataset/pratiche`, dove `valori.csv` dà i valori di ogni pratica (`resolve_ground_truth()`, ADR 0032).

**Soluzione:** punta `INPUT_DIR` a una cartella di `data/dataset/pratiche`, oppure metti un `dati.csv` in `INPUT_DIR` (formato in `docs/07-getting-started.md`: colonne `Fotogramma`, `Denominazione da attribuire`, `Valore rilevato`). Per estrarre senza ground truth, usa `python gui_app.py` -- lì il CSV è opzionale (`gui_app.py:263`).

### API key mancante o non valida

**Sintomo (avvio CLI/Tkinter/edge-agent):**

```
ValueError: API key required. Set LLM_API_KEY env var or pass api_key=.
```

**Causa:** né `LLM_API_KEY` né una legacy `OPENAI_API_KEY`/`GEMINI_API_KEY` è impostata (`src/extraction/llm_factory.py:30-44`). Le variabili legacy funzionano ma emettono un `DeprecationWarning`. Nell'edge-agent questo si manifesta come crash all'avvio, perché `LocalExtractionClient` costruisce entrambi i ChatModel nel costruttore di `MainWindow` (`src/edge-agent/ui/main_window.py:37`, `src/edge-agent/local_extraction_client.py:47-48`).

**Soluzione:** imposta `LLM_API_KEY` nella `.env` di root, oppure incolla la chiave nel campo della GUI Tkinter (la GUI si blocca con la finestra `Inserisci la API Key!` se lasciato vuoto, `gui_app.py:214-215`).

### Discrepanza provider / modello

**Sintomo:** uno tra (`src/extraction/llm_factory.py:49-53,59-63,77`):

```
ValueError: Model 'gemini-1.5-flash' looks like a Gemini model but provider is 'openai'. Set LLM_PROVIDER=gemini or choose an OpenAI model.
ValueError: Model 'gpt-4o' looks like an OpenAI model but provider is 'gemini'. Set LLM_MODEL to a Gemini model (e.g. 'gemini-1.5-flash').
ValueError: Unknown provider: 'azure'. Available: ['openai', 'gemini']
```

**Causa:** `LLM_PROVIDER` e `LLM_MODEL` non concordano, o il provider non è `openai`/`gemini`.

**Soluzione:** cambiali insieme, scegliendo da `PROVIDER_MODELS` (`src/extraction/config.py:22-33`).

### Catalogo dei prompt non caricabile

**Sintomo:** all'avvio, prima di qualsiasi chiamata al modello (`src/prompt_store.py`):

```
prompt_store.PromptStoreError: no usable prompt catalog (set PROMPTS_DIR to point at a valid one):
  cannot read ...\prompts\extraction_main.json: Expecting ',' delimiter: line 8 column 5
prompt_store.PromptStoreError: prompt 'page_router_system': unknown placeholder(s) ['"page_type"']; ...
prompt_store.PromptStoreError: ... is missing prompt(s): extraction_anchor
```

**Causa:** un JSON del catalogo è malformato, manca, oppure contiene una graffa non prevista in un prompt che il codice formatta. Il fallimento è voluto e immediato: un prompt corrotto non blocca la pipeline, la fa produrre campi sbagliati che sembrano giusti.

**Soluzione:** correggi il file indicato nel messaggio (raddoppia le graffe letterali, `{{`); dichiara ogni nuovo `{placeholder}` in `CATALOG` dentro `src/prompt_store.py`. Da sorgente, `git checkout prompts/` ripristina il catalogo. Nel pacchetto portable basta cancellare la cartella `prompts/` accanto all'exe: il loader usa la copia dentro il bundle e il bootstrap la risemina al riavvio successivo.

### Risposta del modello non parsabile

**Sintomo:** uno tra (`src/extraction/vlm_client.py:39,44,95-98,199-203`):

```
ValueError: No JSON object found in model response: ...
ValueError: JSON decode error in model response: ...
ValueError: Pydantic validation failed for screen 1/CONTENT_MAIN: ...
ValueError: Structured output parsing failed for screen 1/CONTENT_MAIN: ...
```

**Causa:** il VLM ha restituito output che non corrisponde allo schema Pydantic. Questi errori **non vengono ritentati** per scelta -- `call_vlm_with_retry()` rilancia `ValueError` immediatamente (`src/extraction/vlm_client.py:252-253`). I guasti API transitori (rate limit, timeout) sono diversi: quelli si ritentano fino a 3 volte con backoff esponenziale con tetto, senza attesa dopo l'ultimo tentativo. Un rifiuto del provider (HTTP 4xx diverso da 408 e 429, per esempio chiave errata) non si ritenta (`call_vlm_with_retry()` in `src/extraction/vlm_client.py`).

**Soluzione:** di solito il modello scelto è troppo debole per l'estrazione visiva strutturata. Passa a uno più forte (`gpt-4o`, `gemini-1.5-pro`). Nota che il fallimento di un solo retry non è fatale -- la pipeline conserva i risultati del main e stampa `Warning: retry {AREA} for {screen} failed (keeping main-pass results)` (`src/extraction/pipeline.py:291`).

### Colonna del CSV non riconosciuta

**Sintomo:**

```
ValueError: Cannot find Screenshot column in CSV. Columns=[...]
```

**Causa:** `load_ground_truth()` non ha trovato una colonna richiesta sotto i suoi alias noti (`src/extraction/evaluation.py:31`). Riconosciuti: `Fotogramma`/`Screenshot`/`Screen`, `Denominazione da attribuire`/`Campo`/`Field`, `Valore rilevato`/`Valore`/`Value`.

**Soluzione:** rinomina le intestazioni del CSV con uno dei nomi riconosciuti.

### Edge-agent: la cattura dello schermo fallisce

**Sintomo:** nel log di Cattura, uno tra (`src/edge-agent/workers/capture/bper_capture_worker.py:562,594-596`):

```
mss non disponibile: ...
Cattura fallita 5 volte consecutive. Ultimo errore: ...
```

**Causa:** la libreria `mss` non si è inizializzata, oppure 5 errori di cattura consecutivi hanno fatto scattare l'auto-stop (`_MAX_CONSECUTIVE_CAPTURE_ERRORS = 5`, `bper_capture_worker.py:98`).

**Soluzione:** conferma che `mss` sia installato (`pip install -r requirements.txt`); controlla `monitor_index` in `src/edge-agent/config.ini:5` (a partire da 1). Un indice di un monitor non collegato non produce errori di cattura: la cattura resta in pausa con l'avviso «Monitor non disponibile» e riprende quando il monitor torna disponibile.

### Edge-agent: il riconoscimento locale non parte

Controlla il messaggio del preflight e il log dell’agent. Il pacchetto richiede `models/dinov3/model.safetensors` e l’artefatto locale del router. La stessa cartella `models/` contiene i modelli di estrazione. [File richiesti](../models/README.md)

### Edge-agent: la pagina viene riconosciuta sempre con lo stesso nome sbagliato

**Sintomo:** il router riconosce una pagina a ogni frame, con punteggio plausibile ma sempre lo stesso nome, indipendentemente da cosa c'è a schermo. Il log può ripetere un riconoscimento sbagliato:

```
[Router] Riconosciuta: «Note da Richiesta» (score=0.848)
```

e la schermata indicata è proprio quella che l'operatore ha davanti. Un nome pagina errato può confondere la guida e i metadati del frame.

**Causa:** disallineamento di inquadratura fra i prototipi e il frame. I prototipi sono screenshot di **finestra**; se il frame che arriva al classificatore è un monitor intero, le ROI relative cadono su contenuto diverso e la scelta fra le 9 pagine diventa arbitraria. Una nuova visita può acquisire di nuovo la stessa pagina. La normalizzazione resta necessaria per classificare correttamente.

**Come confermarlo:** confronta i valori estratti con le schermate della pratica di riferimento in `data/dataset/pratiche/51350695`. Se corrispondono a una pagina **diversa** da quella nel log, l'estrazione sta funzionando e il problema è il routing.

Controlla il monitor scelto, porta in primo piano la finestra PEF e rendila interamente visibile. Se hai configurato un filtro titolo, verifica che corrisponda alla finestra. [Selezione della finestra](adr/0042-inquadratura-finestra-attiva-e-guardie-non-bper.md)

### Launcher: nessun Python adatto / venv rotta

**Sintomo:** `run_edge_agent.bat` stampa uno tra:

```
[edge-agent] ERROR: no suitable Python found (need 3.12 or 3.13).
[edge-agent] ERROR: dependency installation failed.
```

**Causa:** nessun `py -3.13`/`py -3.12`/`python` sul PATH (`run_edge_agent.bat:50-58`), oppure `pip install -r requirements.txt` è fallito nella venv fresca (`run_edge_agent.bat:69-74`).

**Soluzione:** installa Python 3.13 da python.org, poi elimina `.venv` e rilancia il launcher. Una venv il cui interprete di base è stato spostato/disinstallato viene rilevata e ricostruita automaticamente (`run_edge_agent.bat:23-29`).

### Errore di estrazione su una singola schermata in un batch

**Sintomo:** `ERROR extracting screen 3: <messaggio>` nell'output CLI, o `Warning: File not found <path>` all'inizio del batch.

**Causa:** un singolo screenshot ha sollevato durante l'estrazione; il runner parallelo lo cattura per schermata e continua (`src/extraction/cli.py::BatchRunner.run`). Il warning di file mancante significa che un percorso elencato non esiste (`src/extraction/cli.py::BatchRunner.run`).

**Soluzione:** leggi il messaggio sottostante (immagine corrotta, retry API esauriti). Il batch si completa e riporta sulle schermate riuscite. Nell'edge-agent la stessa situazione produce un risultato memorizzato con `_status: "ERROR"` (`src/edge-agent/local_extraction_client.py:87-92`).

### Porta già in uso

Non può accadere da questo progetto -- non apre **nessuna** porta. Le voci `http://localhost:8081` (`src/edge-agent/config.ini:10`) e MinIO `:9000` (`config.ini:13`) appartengono al percorso remoto legacy che il flusso BPER-local non tocca mai. Qualsiasi conflitto di porta è di un altro processo.

### Dipendenze mancanti / versioni discordanti

`requirements.txt` usa vincoli laschi e non c'è lockfile; `pyproject.toml` contiene soltanto la configurazione dei marker pytest, non dipendenze o metadati di build. Se un import fallisce, reinstalla nella venv. Occhio agli import pigri: `langchain-google-genai` si carica solo con `LLM_PROVIDER=gemini` (`src/extraction/llm_factory.py:57`), quindi un pacchetto Gemini mancante emerge solo quando cambi provider.

## Riferimento rapido

| Attività | Comando | Note |
|---|---|---|
| Bootstrap su Windows | `.\run_edge_agent.bat` | Crea/ripara la `.venv`, installa le dipendenze, avvia l'edge-agent |
| Installare le dipendenze a mano | `pip install -r requirements.txt` | Il desktop usa torch per DINOv3 e LiLT |
| Creare la configurazione | `Copy-Item .env.example .env` | Poi imposta `LLM_API_KEY` |
| Eseguire il batch CLI | `python main.py` | Verità da `dati.csv` o da `data/dataset/valori.csv`, con fallback al workbook storico; scrive JSON + CSV di debug in `OUTPUT_DIR` |
| Avviare la GUI Tkinter | `python gui_app.py` | CSV di GT opzionale; chiave incollabile in-app; output in `outputs/gui/<data e ora UTC>/` |
| Avviare l'edge-agent | `python src/edge-agent/edge_agent.py` | Equivalente a `python main.py --gui` |
| Usare Gemini | `LLM_PROVIDER=gemini` + `LLM_MODEL=gemini-1.5-flash` | Provider e modello devono concordare |
| Anchor più economico | `LLM_MODEL_ANCHOR=gpt-4o-mini` | Default = `LLM_MODEL` |
| Cambiare directory dati | `INPUT_DIR=...` | Prima del lancio; `dati.csv` deve stare al suo interno |
| Modificare un prompt | edita `prompts/<id>.json` | Nessun rebuild; nuovi `{placeholder}` vanno dichiarati in `CATALOG` |
| Catalogo prompt alternativo | `PROMPTS_DIR=...` | Diventa l'unico candidato: nessun fallback, fallisce chiuso |
| Log / crop di debug | `DEBUG_MODE=1` / `DEBUG_SAVE_CROPS=1` | I crop finiscono in `INPUT_DIR/debug_crops` |
| Esecuzione sequenziale | `PARALLEL_ENABLED=0` | Output più leggibile / guasti isolabili |
| Limitare i passaggi di retry | `MAX_CALLS_PER_SCREEN=N` | Massimo `N - 2` aree; non è un tetto di rete o spesa |
| Monitor dell'edge-agent | modifica `monitor_index` in `src/edge-agent/config.ini` | Numerazione a partire da 1 |
| Creare il portable | `.\build_exe.bat` | Cartella `dist/EdgeAgent` e ZIP datato |
| Eseguire i test | `python -m pytest tests` | Prima installare `requirements-dev.txt` |

---

Riferimenti incrociati: [Anatomia del progetto](09-project-anatomy.md) per il catalogo completo di variabili d'ambiente e file di configurazione. [Come iniziare](07-getting-started.md) per il primo setup. [Tech Stack](03-tech-stack.md) per dipendenze e vincoli di versione.

## Archivio di recupero e priorità Windows

Configurare `EDGE_AGENT_RECOVERY_DIR` per la cartella primaria e `EDGE_AGENT_BACKUP_DIR` per la replica e lo storico. Per impostazione predefinita l’archivio primario è nel profilo utente. La replica e lo storico sono nella sottocartella `backup` accanto all’eseguibile o, da sorgente, in `src/edge-agent/backup/`. `EDGE_AGENT_PRIORITY=above_normal` richiede una priorità Windows superiore alla normale. [Configurazione, limiti e prova di ripristino](recupero-sessioni.md)
