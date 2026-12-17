# Tech Stack

Il desktop PyQt6 usa modelli locali. La CLI e Tkinter usano LangChain per i provider VLM. Le due pipeline condividono schema e normalizzazione. [Confini dei componenti](adr/0041-edge-agent-solo-offline.md)

## Lettura offline su CPU

Il lettore locale usa PP-OCRv6 tramite RapidOCR per rilevare le righe e OCRia-nano latino per riconoscerle. LiLT assegna ruoli alle parole. Il riconoscitore RapidOCR completo rimane un confronto separato. [Modelli e risultati](ocr-lilt.md)

## Linguaggi

| Linguaggio | Versione | Dove è configurato |
|----------|---------|-----------------|
| Python | Target pratico 3.12/3.13 | `run_edge_agent.bat` prova `py -3.13`, poi `py -3.12`, infine `python` sul PATH. Non c’è un vincolo formale di runtime in un `pyproject.toml`. |
| JavaScript | Browser e strumenti Node | Il simulatore usa JavaScript per la navigazione e le esercitazioni. Gli script di cattura e replay usano anche Node. |

Le chiavi italiane dei campi sono parte del contratto con il CSV di riferimento. Conservarle nei prompt, nello schema (`src/extraction/fields.py`) e nelle esportazioni.

## Framework

| Framework | Ruolo | Vincolo di versione |
|-----------|------|--------------------|
| LangChain | `create_chat_model()` crea i client VLM di CLI e Tkinter. L’[adapter](adr/0016-adapter-per-famiglia-di-modelli.md) decide formato e validazione della risposta. | `langchain-core`, `langchain-openai` e `langchain-google-genai` senza vincolo |
| PyQt6 | `edge_agent.py` avvia il desktop. Il worker di cattura usa `QThread`. I segnali riportano gli esiti alla UI. | `PyQt6>=6.5.0` |
| Tema Qt | Stile chiaro o scuro applicato prima del preflight ([0040](adr/0040-daemon-system-tray-e-notifiche.md)) | `src/edge-agent/theme.py` |
| Tkinter | La GUI desktop standalone `gui_app.py` (selettore immagini, menu provider/modello, vista dei risultati, esportazione CSV/JSON). Libreria standard, quindi nessuna voce in `requirements.txt`. | stdlib |
| PyTorch e timm | DINOv3 ViT-S/16 locale, testa sulle patch e riferimenti spaziali | `src/edge-agent/dinov3_router.py` |

## Dipendenze principali

Raggruppate per scopo. Tutto vive nell'unico **`requirements.txt`** alla radice; le dipendenze transitive sono omesse salvo dove contano.

### Accesso LLM
- **`langchain-core` / `langchain-openai` / `langchain-google-genai`** (`requirements.txt:1-3`), trattate sotto Framework. I pacchetti dei provider sono importati in modo lazy dentro `create_chat_model()`, quindi a runtime deve funzionare davvero solo il pacchetto del provider selezionato (`src/extraction/llm_factory.py:47,57`).
- **`openai`** è una dipendenza del percorso VLM da file. La build desktop esclude i client LLM.
- **`pydantic`** (transitiva via LangChain), definisce gli schemi di output strutturato in `src/extraction/schemas.py` (`FieldResult`, `ExtractionResponse`, `AnchorResponse`) e valida manualmente il percorso JSON in forma libera di Gemini (`src/extraction/vlm_client.py:93`).

### Immagini e cattura
- **`Pillow`** (`requirements.txt:11`, `>=10.0.0`), tutto il lavoro di ritaglio/ridimensionamento/miglioramento: `normalize_image()`, `crop_relative()`, `img_to_png_bytes()` in `src/extraction/imaging.py` per la pipeline; `preprocess_for_ocr()` (upscale adattivo, unsharp mask, autocontrasto) in `src/edge-agent/image_ops.py` e la normalizzazione dell'inquadratura in `src/edge-agent/frame_normalize.py` per la cattura.
- **`mss`** (`requirements.txt:9`, `>=9.0.0`), cattura veloce del monitor nel loop dell'edge-agent (`src/edge-agent/workers/capture/bper_capture_worker.py:557-574`).
- **`imagehash`** (`>=4.3.0`), pHash per contenere il routing sui frame simili. L’identità della visita usa invece `hashlib.blake2b` della libreria standard sui pixel normalizzati, per distinguere anche piccole variazioni dell’NDG (`bper_capture_worker.py`).
- **`pyscreenshot`** è dichiarato per Linux. La cattura generica è disabilitata.

### Dati e valutazione
- **`pandas`** (`requirements.txt:4`), carica il CSV di ground truth con auto-rilevamento dei nomi di colonna (`load_ground_truth()`, `src/extraction/evaluation.py:33`) e scrive i CSV di debug/risultati (separatore `;`, `utf-8-sig`).
- **`openpyxl`** (`>=3.1.2`), scrittura del workbook finale con `src/edge-agent/excel_export.py`: una riga per pratica, intestazione a due livelli.

### Configurazione e bootstrap
- **`python-dotenv`** carica `.env` prima dell’importazione del motore nella CLI e in Tkinter. Il bootstrap desktop accetta impostazioni locali senza richiedere credenziali.
- **`requests`** è dichiarato fra le dipendenze condivise. Il client offline disabilita l’upload HTTP.

### Build e test
- **`pyinstaller>=6.10,<7`** è in `requirements.txt` e serve alla build portable `build_exe.bat`, anche se non viene importato dal codice applicativo.
- **`pytest>=8.0`** è in `requirements-dev.txt` e avvia la suite `tests/`. `streamlit` è stato rimosso dalle dipendenze.

## Infrastruttura

L’Edge Agent usa SQLite locale cifrato, una replica e una coda per il processo di lettura. Il pacchetto prepara i modelli prima della consegna. L’avvio non richiede download né credenziali API. La cache Torch Hub di DINOv2 riguarda il confronto storico.

Solo i percorsi VLM da file utilizzano OpenAI o Gemini via HTTPS. La configurazione desktop impone `ml` anche con INI precedenti. Il caricamento remoto dei frame è disabilitato. [Provider](adr/0016-adapter-per-famiglia-di-modelli.md) · [Recupero](adr/0039-recupero-sessioni.md)

## Strumenti di sviluppo

| Strumento | Ruolo | Stato |
|------|------|--------|
| PyInstaller | Build portable dell’edge-agent con `build_exe.bat` e `edge_agent.spec`, output `dist/EdgeAgent` e ZIP datato. | In `requirements.txt`, vincolo `>=6.10,<7` |
| `run_edge_agent.bat` | Launcher Windows: verifica/ricostruisce una `.venv` obsoleta (preferendo Python 3.13), installa `requirements.txt`, lancia l'edge-agent inoltrando gli argomenti. | Committato, funzionante |
| Configurazione di test | `pyproject.toml` definisce i percorsi Python e il marker `slow`. | pytest in `requirements-dev.txt` |
| Esecuzione suite | `tools/modal_tests.py` e `tools/modal_browser_tests.py` | Vedere [regole del repository](../AGENTS.md#testing--validation). |
| CI/CD | Nessuna. Nessun `.github/workflows` o configurazione di pipeline. | Assente |
| Docker | Nessuno. Nessun `Dockerfile`. | Assente |

Le prove in ambiente di sviluppo e il collaudo del pacchetto in postazione sono distinti. [Verifica Windows](playbook-edge-agent.md#collaudo-del-pacchetto-windows)

## Gestione delle dipendenze

`requirements.txt` raccoglie le dipendenze comuni. `requirements-dev.txt` aggiunge quelle di test. In assenza di lockfile una nuova installazione può cambiare, fra gli altri, LangChain e Torch.

- `timm==1.0.31` fissa l’implementazione usata da DINOv3.
- `transformers>=5.15,<6`, `tokenizers>=0.22.2,<0.25` e `safetensors` servono a LiLT. `onnxruntime>=1.20` esegue OCRia-nano e il detector PP-OCRv6 tramite `rapidocr>=3.10,<4` per la rilevazione delle righe.
- `cryptography` è dichiarata fuori da Windows. Il [recupero](adr/0039-recupero-sessioni.md) descrive la protezione per piattaforma.
- `modal>=1.5.5,<2` serve agli esperimenti e ai test remoti. La [build Windows](adr/0041-edge-agent-solo-offline.md) usa PyInstaller 6 ed esclude Modal.

---

Vedi anche: [Architettura](04-architecture.md) per come questi pezzi si incastrano, [Funzionalità](02-features.md) per cosa forniscono e [Workflow](05-workflows.md) per i percorsi end-to-end che li attraversano.
