# 0041 — Edge Agent offline e contenuto del pacchetto Windows

**Accettata il 2026-12-02 · Aggiornata il 2026-12-17**  
Assorbe le regole di distribuzione di 0003, 0030 e 0031. Sostituisce le scelte di 0002 e 0038. La politica di scatto ha stato autonomo in [0071](0071-la-testa-decide-lo-scatto.md).

## Problema e confine

Le schermate bancarie devono restare sulla postazione anche in caso di guasto. Il desktop PyQt6 (`edge_agent.py`, anche via `main.py --gui`) impone `router = ml` anche leggendo vecchi INI, disattiva invio HTTP e percorsi remoti e funziona senza chiavi API. Import differiti in `src/extraction/__init__.py` permettono di riusare schema e normalizzazione senza avviare LangChain.

| Componente | Responsabilità nel sorgente |
|---|---|
| `BPERCaptureWorker` e `MLPageRouter` | Acquisizione e decisione locale con DINOv3. Il catalogo descrive le viste e le tappe. |
| `LocalExtractionClient` | Conserva scatto e contesto, coordina [lettore isolato](0046-processo-locale-di-estrazione.md), sessioni e consegna. |
| `OfflineExtractionPipeline` | Detector PP-OCRv6 tramite RapidOCR, riconoscimento latino OCRia-nano con ONNX Runtime, LiLT e decoder per campo. |
| CLI batch e GUI Tkinter | Percorso separato per [file e provider VLM](0016-adapter-per-famiglia-di-modelli.md). Può inviare immagini al provider selezionato. Nessun ripiego automatico del desktop su questo canale. |

## Distribuzione e invarianti

1. Preparare separatamente il backbone ViT-S/16 con revisione fissata, pesi verificabili e licenza (`tools/bundle_dinov3.py`) e i modelli di lettura (`tools/bundle_offline_models.py`, inclusi i file LiLT gestiti con LFS). Pesi mancanti o puntatori Git non bastano. Costruire sul PC di sviluppo evita download e variazioni del modello al primo avvio.
2. `build_exe.bat` e `edge_agent.spec` producono una directory PyInstaller con asset, configurazione iniziale, modelli e dipendenze native, inclusi dati RapidOCR e runtime Torch. Escludono Tkinter, Modal e client LLM. `tools/package_portable.py` assembla `EdgeAgent_<data>_OFFLINE.zip` con manuale, modello di ambiente e backup pulito. Sessioni, segreti e dati della postazione di build restano esclusi.
3. [Bootstrap](../../src/edge-agent/bootstrap.py) prepara le directory scrivibili, inizializza i file locali mancanti, carica l’eventuale ambiente locale e imposta Hugging Face e Transformers offline. Controlla presenza dei file richiesti, integrità dove prevista e disponibilità di `prompts.json`. `EDGE_AGENT_MODELS_DIR` e `EDGE_AGENT_DET_MODEL` possono cambiare i percorsi effettivi. Lo smoke test ha un percorso ridotto.
4. Per `dinov3-router.json` devono concordare backbone, revisione, lato supportato (224 o 448), nove etichette più `altro-bper`, griglie e metadati del corpus. La validazione successiva di `screen-head.json` governa l’automatico. Le referenze per osservazione sono facoltative. Un preflight riuscito da solo non prova che lo scatto funzioni.

## Alternative, conseguenze e limiti

**Decisione del proprietario del 17 dicembre 2026.** DINOv3 è l’unico modello visivo del router. Il precedente classificatore a prototipi è eliminato anche dagli strumenti di confronto. Mantenerlo avrebbe richiesto una seconda catena di pesi, codice e riferimenti fuori dal percorso di cattura. Le vecchie misure restano recuperabili in Git (`a0551f0`). Un modello remoto di emergenza violerebbe il confine dei dati.

**Implementazione.** `dinov3_router.py` carica i pesi locali, individua le finestre e allinea le viste parziali. `page_classifier.py` conserva le griglie spaziali e i controlli visivi. I riferimenti di schermo usati per diagnosi sono vettori DINOv3 facoltativi. Il pacchetto contiene il catalogo e i tre JSON di riconoscimento descritti sopra.

**Stato effettivo.** Catena presente in `develop`. La ricetta di build e i test sugli asset non identificano i file installati presso MOL. Per ogni consegna confrontare versione, contenuto e funzionamento con il [collaudo Windows](../playbook-edge-agent.md#collaudo-del-pacchetto-windows). Restano aperti la verifica sul dispositivo e i diritti sulle immagini di terzi usate in ricerca.

[Modelli e misure](../../models/README.md) · [Test offline](../../tests/test_offline_only_mode.py) · [Router](../../tests/test_dinov3_router.py) · [Pacchetto](../../tests/test_portable_backup.py)
