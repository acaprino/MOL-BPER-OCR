# 0041 - Edge-agent sempre e solo offline con OCRia-nano, LiLT e DINOv2

- **Stato:** Accettato
- **Data:** 2026-12-02
- **Supera:** [0006](0006-router-llm-come-predefinito.md)
- **Interessa:** `src/edge-agent/offline_extraction.py`, `src/edge-agent/extraction_service.py`, `src/edge-agent/config.py`, `src/edge-agent/config.ini`, `src/edge-agent/llm_router.py`, `src/edge-agent/bootstrap.py`, `src/edge-agent/workers/capture/bper_capture_worker.py`, `src/edge-agent/workers/capture/default_capture_worker.py`, `src/edge-agent/app_paths.py`, `src/extraction/__init__.py`, `tools/bundle_offline_models.py`, `build_exe.bat`, `edge_agent.spec`
- **Correlati:** [0005](0005-router-ml-invece-di-router-llm.md), [0022](0022-addestramento-lilt-da-revisione-umana.md), [0030](0030-prototipi-delle-pagine-distribuiti-con-l-app.md), [0031](0031-modello-dinov2-nel-pacchetto.md), [0037](0037-navigazione-per-pratica.md)

## Contesto

L'edge-agent desktop nasceva con un percorso remoto per l'estrazione (VLM via LangChain, chiave API richiesta all'avvio o inserita nel pacchetto) e, dall'ADR [0006](0006-router-llm-come-predefinito.md), con `router = llm` come predefinito. Anche il bootstrap poteva scaricare DINOv2 da rete al primo avvio, e la modalità generica (`DefaultCaptureWorker`) inviava frame via HTTP.

Nel frattempo il progetto ha completato l'addestramento e la prova cieca finale dello stack locale basato su **LlamaIndex OCRia-nano-1** riaddestrato (`models/ocria-nano-rec/rec_latin.onnx`, corsa `h-x1.5-w1-s0`) + **LiLT** (`models/lilt/`, corsa `synth2_comb-h-x1.5-w1-s0-rw4_s7_e4048510ae85`, dettagli e linee guida in `models/README.md`).

Il requisito operativo per il client desktop diventa ora **elaborazione sempre e solo offline**, con la modalità remota disattivata nel client: nessuna chiamata a API esterne di routing o estrazione, nessun upload HTTP, nessuna richiesta o distribuzione di chiavi API, nessun download di pesi all'avvio.

## Decisione

1. **Estrazione solo locale nell'edge-agent (`OfflineExtractionPipeline`).**
   `src/edge-agent/extraction_service.py::live_pipeline()` istanzia `OfflineExtractionPipeline` (`src/edge-agent/offline_extraction.py`) invece della pipeline VLM LangChain.
   La catena locale su CPU esegue:
   - rilevazione dei riquadri di riga con il solo file locale `PP-OCRv6_det_small.onnx` (SHA-256 verificato, `use_det=True, use_cls=False, use_rec=False`, percorso esplicito `Det.model_path` senza download né riconoscitore RapidOCR);
   - riconoscimento del testo con il modello LlamaIndex OCRia-nano-1 riaddestrato `models/ocria-nano-rec/rec_latin.onnx` (pre-elaborazione `h=32`, allargamento `stretch=1.5`, CTC greedy su `rec_latin.charset.json`) via `onnxruntime` su CPU;
   - assegnazione dei 45 campi canonici con `models/lilt/` (`LiltForTokenClassification`, `local_files_only=True`) e decodifica condivisa `training.evaluation.decode_fields()` + post-processing canonico (`normalize_tipo`, coerenza tooltip, numero pratica PEF `_practice_number` / `_practice_number_source` per `SelectedPracticeFlow`).

2. **Routing solo locale (`router = ml`) e disattivazione esplicita della modalità remota.**
   - `src/edge-agent/config.ini` spedisce solo `router = ml` e rimuove le sezioni `[llm]`, `[api]`, `[minio]`, `[dataset]`.
   - `AgentConfig` impone `router_mode = "ml"` anche se un `config.ini` esistente contiene `llm`, `hybrid` o `local-first` (annotando il valore ignorato in `ignored_remote_router`) e `resolve_llm_settings()` restituisce sempre `("", "", "")`.
   - `BPERCaptureWorker` inizializza sempre `MLPageRouter` (DINOv2 locale con prototipi distribuiti, ADR 0030/0031) e non esegue mai ripieghi remoti.
   - `LLMPageRouter.route()` non istanzia il client `OpenAI` e restituisce sempre un rifiuto esplicito di modalità remota disabilitata.
   - `DefaultCaptureWorker` non esegue più richieste HTTP di upload remoto e si arresta emettendo un errore chiaro.

3. **Preflight senza chiavi API né download di rete.**
   - `src/edge-agent/bootstrap.py` verifica localmente, prima dell'avvio UI, sia i modelli di estrazione (`offline_extraction.validate_offline_models()`: integrità SHA-256 di `rec_latin.onnx` e `PP-OCRv6_det_small.onnx`, presenza e rifiuto puntatori Git LFS per `models/lilt/model.safetensors`) sia la cache locale DINOv2 (`torch-cache`). In caso di assenza o corruzione, blocca l'avvio con un messaggio diagnostico (`fail-closed`) senza aprire dialog di API key né connessioni di rete.
   - `src/extraction/__init__.py` usa re-export lazy (`__getattr__`) così i moduli puri condivisi (`fields`, `normalization`, `canonical_mapping`, `field_definitions`, `page_definitions`) si importano nell'edge-agent senza trascinare `langchain_*`, `openai` o `prompts/*.json`.

4. **Pacchetto portabile completamente autosufficiente.**
   - `tools/bundle_offline_models.py` copia e verifica `models/ocria-nano-rec/`, `models/lilt/` e `PP-OCRv6_det_small.onnx` dentro `dist/EdgeAgent/models/`.
   - `build_exe.bat` rimuove la gestione della chiave API (`EDGE_AGENT_PACKAGE_KEY`, `_CON-CHIAVE`) e produce `EdgeAgent_<data>_OFFLINE.zip` insieme a `dist/EdgeAgent/torch-cache` (DINOv2, ADR 0031) e `dist/EdgeAgent/models`.
   - `edge_agent.spec` esclude `langchain_*`, `openai` e `prompts/*.json`, includendo le dipendenze CPU locali (`onnxruntime`, `safetensors`, `transformers`, `tokenizers`, `cv2`, `pyclipper`, `shapely`, `omegaconf`, `rapidocr` per il solo detector).

5. **CLI batch (`main.py` senza `--gui`) e GUI Tkinter (`gui_app.py`) restano invariate.**
   La pipeline VLM in `src/extraction/` rimane intatta per i batch di valutazione e confronti offline/VLM; solo l'edge-agent (`src/edge-agent/` e `main.py --gui`) è forzato offline.

## Misure

Dal candidato promosso documentato in `models/README.md` (`h-x1.5-w1-s0` + `synth2_comb` seme 7, prova cieca finale del 2026-12-02 sulle 13 pratiche `test` reali, ADR 0027):

- **Controllo reale (`val`, 146 campi):** **97,3%** (142/146), campi di credito **100%** (30/30), tempo di lettura ~0,52 s su 4 core CPU.
- **Prova cieca su originali da video (`test`, 544 campi, tetto OCR 91,2%):** **90,3%** (491/544), F1 non-nota **0,913**, fidi **91,7%**.
- **Prova cieca su simulatore pulito `wide` 1912×1012 (871 campi):** **93,7%** (816/871), F1 non-nota **0,994**, fidi **96,6%**, 9 allucinazioni.
- **Costo API per schermata:** `$0.00` (0 token).

## Alternative valutate

- **Mantenere un selettore runtime locale/remoto nell'edge-agent.** Scartato: contraddice il requisito di disattivare la modalità remota e mantiene superficie d'errore su chiavi API, configurazioni `config.ini` miste e invii involontari di schermate bancarie verso servizi esterni.
- **Usare RapidOCR completo (A0/A1) al posto di OCRia-nano.** Scartato: OCRia-nano `h-x1.5-w1-s0` è circa 4–13× più veloce su CPU (~0,52 s contro 2–7 s) e supera sia A0 (93,2%) sia A1 (95,2%) sul controllo reale (97,3%), ed è la sorgente OCR esatta su cui è addestrato `models/lilt/`. Il solo modello detector `PP-OCRv6_det_small.onnx` è usato localmente in modalità `use_det=True, use_cls=False, use_rec=False` perché `rec_latin.onnx` è un puro riconoscitore di righe ritagliate e i riquadri addestrati in `models/lilt/` provengono da quel detector.

## Conseguenze

- L'edge-agent funziona in assenza completa di rete e di chiavi API, con costo zero per schermata e senza esportare immagini bancarie fuori dalla postazione.
- Il pacchetto portabile cresce di ~1,1 GB (peso `models/lilt/model.safetensors`, tracciato via Git LFS nel repository; su una copia clonata serve `git lfs pull` prima di eseguire o pacchettizzare).
- Il riconoscimento pagina torna interamente su `MLPageRouter` (DINOv2 + `frame_normalize.py`); restano quindi rilevanti i limiti di inquadratura già descritti negli ADR 0001 e 0006 qualora la finestra applicativa sia fortemente annidata o ridimensionata, con recupero manuale tramite scatto forzato.
- I test che proteggono questa decisione sono `tests/test_offline_extraction.py` e `tests/test_offline_only_mode.py`.
