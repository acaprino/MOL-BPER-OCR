# API Python

Riferimento delle interfacce usate dal batch e dall'edge-agent. Il repository espone
funzioni Python e segnali Qt; non implementa un server HTTP per l'estrazione BPER.
Solo la pipeline VLM da file richiede rete e credenziali del provider. Il desktop
usa il processo locale OCRia-nano e LiLT. Le firme riportate servono da riferimento.
<!-- Source: src/extraction/__init__.py:11; src/extraction/llm_factory.py:18; src/edge-agent/local_extraction_client.py:90 -->

Prima di importare `extraction`, prepara l'ambiente: `src/extraction/config.py` legge
le impostazioni all'importazione. Per integrare i moduli dell'edge-agent segui
l'avvio dell'applicazione e la sua risoluzione dei percorsi, descritti in
[Avvio e sviluppo](07-getting-started.md) e [Architettura](04-architecture.md).
<!-- Source: src/extraction/config.py:7; src/edge-agent/edge_agent.py:63; src/edge-agent/local_extraction_client.py:19 -->

Le firme seguenti sono trascritte dal codice; descrivono i punti di integrazione,
non un inventario di tutti gli helper esportati per compatibilità da `extraction`.

## Batch di file

```python
def run_extraction_batch(
    paths: List[str],
    *,
    api_key: Optional[str] = None,
    provider_name: Optional[str] = None,
    model_main: Optional[str] = None,
    model_anchor: Optional[str] = None,
    parallel: bool = True,
    max_workers: int = 4,
    on_complete: Optional[Callable[[str, Dict[str, Any]], None]] = None,
    on_error: Optional[Callable[[str, Exception], None]] = None,
) -> Dict[str, Dict[str, Any]]:
```

**Source:** [extraction/cli.py](../src/extraction/cli.py), righe 285–312.
Restituisce `{screen_id: risultato}`; salta i percorsi inesistenti con un avviso e solleva
`ValueError`, prima di qualsiasi chiamata VLM, se due percorsi hanno lo stesso stem.
Le callback sono eseguite dal thread che chiama il batch. Un errore viene segnalato a
`on_error` oppure stampato, e il batch prosegue con le altre schermate, in parallelo come in sequenza.
Se `model_main` è esplicito e manca `model_anchor`, entrambi usano il modello scelto.
<!-- Source: src/extraction/cli.py::BatchRunner.__init__; src/extraction/cli.py::BatchRunner.run -->

## Pipeline per una singola immagine

```python
def __init__(
    self,
    main_model: BaseChatModel,
    anchor_model: BaseChatModel,
    main_model_name: str,
    anchor_model_name: str,
) -> None:

def extract_anchors(
    self, content_img: Image.Image, screen_id: str, *, calibrated: bool = True
) -> Dict[str, Any]:

def extract_from_image(
    self, img: Image.Image, screen_id: str, *, allow_content_crop: bool = False
) -> Dict[str, Any]:

def extract_from_screen(self, path: str) -> Dict[str, Any]:
```

[ExtractionPipeline](../src/extraction/pipeline.py) riceve i modelli già creati.
`extract_anchors()` restituisce NDG, denominazione, `_practice_number`,
`_practice_number_source` e `_meta`. Gli altri metodi restituiscono il risultato
completo o l’uscita anticipata descritta nei [flussi](05-workflows.md).
Errori di apertura immagine e delle letture iniziali possono propagarsi.

## Client asincrono dell'edge-agent

```python
result_ready = QtCore.pyqtSignal(str, dict)   # (job_id, result)
frame_queued = QtCore.pyqtSignal(str, str)    # (job_id, page_type)
frame_finished = QtCore.pyqtSignal(str, str, str)  # session, page, status
practices_updated = QtCore.pyqtSignal(str)    # session with new consolidated rows

def __init__(
    self,
    parent: Optional[QtCore.QObject] = None,
    pipeline: Optional[ImageReader] = None,
    *,
    recovery_dir: Optional[Path] = None,
    export_only: bool = False,
    max_ram_frames: Optional[int] = None,
    operator: str | None = None,
    clock: UtcClock | None = None,
) -> None:

def start_job(self) -> str:

def ingest_frame(
    self,
    job_id: str,
    img: Image.Image,
    page_no: int = 0,
    page_type: str = "",
    confidence: float = 0.0,
    fields_json: str = "{}",
    practice_view: str = "",
    header_signature: str | None = None,
    view_from_text: bool = False,
) -> int:

def get_results(self, job_id: str) -> List[Dict[str, Any]]:

def get_practices(self, job_id: str) -> tuple[PracticeRecord, ...]:

def pending_extractions(self) -> int:

def shutdown(self) -> None:
```

[LocalExtractionClient](../src/edge-agent/local_extraction_client.py) conserva il contesto
`practice_view` e l’impronta della testata. `view_from_text` abilita l’identificazione
testuale degli automatici. `start_job()` genera un UUID. `ingest_frame()` restituisce una
sequenza da zero per job e solleva `RuntimeError` se il pool è chiuso, senza emettere
`frame_queued`. `fields_json` è accettato per compatibilità ma non guida la pipeline.
`pending_extractions()` conta approssimativamente i lavori ancora in coda, escludendo
quelli già iniziati. `get_results()` copia la lista, non i dizionari annidati: i consumatori
non devono modificarli. `requeue_job()` è uno stub che restituisce `True`, non un retry.
<!-- Source: src/edge-agent/local_extraction_client.py:123; src/edge-agent/local_extraction_client.py:145; src/edge-agent/local_extraction_client.py:157; src/edge-agent/local_extraction_client.py:206; src/edge-agent/local_extraction_client.py:222; src/edge-agent/extraction_pool.py:41 -->

## Navigazione della pratica

Considerare `navigation_changed(job_id, stato)` solo per il worker e la sessione correnti. Per PEF usare `practice_number` e `decision_key` quando disponibili. In attesa dell’identificazione seguire `new_selection` e `action`. `practice_ndg` e `coverage_ndg` riguardano il cliente. La copertura distingue `missing`, `optional`, `unavailable` e `captured`. `set_page_available` e `reopen_page` accodano comandi alla cattura. [Stati ed esempi](navigazione-edge.md)

## Consolidamento ed esportazione

`resolve_field_page_key(schema_key)` restituisce la pagina sorgente, inclusa `scheda_privati`.
`resolve_field_export_group_key(schema_key)` restituisce il gruppo di presentazione e usa
`page_key` come fallback. I tredici campi privati condividono il gruppo `note_da_richiesta`.
`ColumnSpec.page_key/page_name` descrivono tale gruppo, mentre le voci canoniche emettono la
pagina sorgente; l’ordine e le 45 colonne restano compatibili
([ADR 0058](adr/0058-nessun-export-parziale.md)).

```python
def consolidate(results: Sequence[Dict[str, Any]], corrections: Optional[Corrections] = None) -> List[PracticeRecord]:

def export_results(
    results: Sequence[Dict[str, Any]],
    path: str,
    labels: Optional[Mapping[str, str]] = None,
    corrections: Optional[Corrections] = None,
) -> int:
```

[Consolidamento](../src/edge-agent/practice_consolidation.py) · [Scrittura Excel](../src/edge-agent/excel_export.py)

L'input deve rispettare l'ordine di cattura. `consolidate()` non scrive su disco;
`export_results()` consolida, scrive il workbook e restituisce il numero di pratiche.
`labels` sostituisce le etichette visualizzate per chiave di schema. Gli errori del
salvataggio non sono intercettati dall'API di esportazione.
<!-- Source: src/edge-agent/practice_consolidation.py:105; src/edge-agent/excel_export.py:92; src/edge-agent/excel_export.py:214; tests/test_excel_export.py:123 -->

Nell'edge-agent l'export passa da `LocalExtractionClient`, che conosce sessioni,
correzioni, operatore e registro della pratica:

```python
def practice_export_status(self, number: str) -> PracticeExportStatus:
def export_practice(self, number: str, directory: Path | str, *,
                    emergency: bool = False) -> PracticeExportReceipt:
def export_unregistered_copy(self, number: str, directory: Path | str) -> Path:
def practice_history(self, number: str) -> PracticeHistory:
def exclude_practice_session(self, number: str, job: str, reason: str) -> int:
def export_workbook_with_status(self, job_id: str, path: str) -> ExportReceipt:
```

**Source:** [local_extraction_client.py](../src/edge-agent/local_extraction_client.py);
[practice_versions.py](../src/edge-agent/practice_versions.py).
`practice_export_status()` elenca i blocchi (`blocker_lines()`) e la prossima versione;
`complete` è vero solo senza blocchi. `export_practice()` scrive `pratica-N_vK.xlsx`
solo per una pratica completa e altrimenti solleva `PracticeExportBlocked` senza
scrivere nulla: non esiste un export parziale, nemmeno con `emergency=True`, che
cambia solo il caso dell'archivio non scrivibile (copia non registrata, `version`
`None`). `export_unregistered_copy()` vale solo se `complete_but_unrecordable`.
`export_workbook_with_status()` scrive le righe senza numero PEF della sessione e
solleva `ExportPendingError` con letture in sospeso o da verificare
([ADR 0057](adr/0057-versioni-export-acquisizioni-operatore.md),
[ADR 0058](adr/0058-nessun-export-parziale.md)). Dopo `set_operator(None)` su un
client che aveva un operatore, `operator_missing` è vero e correzioni, decisioni
ed export sollevano `OperatorRequired` finché `set_operator()` non riceve un nome.
La voce di ogni versione conserva in `decisions` le decisioni su viste e letture
registrate in quel momento
([ADR 0057](adr/0057-versioni-export-acquisizioni-operatore.md)).

## Contratti da conservare

- Il batch richiama `on_complete` e `on_error` nel thread del chiamante. L'ordine
  dei completamenti paralleli non costituisce l'ordine di acquisizione dell'edge-agent.
- Il client assegna `_capture_sequence` solo ai frame accettati. `result_ready`
  notifica ogni completamento e può precedere il ritorno di `ingest_frame()`;
  `get_results()` espone invece il prefisso contiguo completato, errori compresi.
- Il motore consolida il prefisso appena avanza. Tabella ed export leggono le stesse righe già calcolate con le correzioni confermate.
- `shutdown()` interrompe la pianificazione di nuovi lavori. Nella GUI, i fotogrammi confermati hanno già una copia su disco. Il rilancio riprende gli slot pendenti e mantiene ogni risultato completato nella posizione corretta. [Recupero](recupero-sessioni.md)

<!-- Source: src/extraction/cli.py::BatchRunner.run; src/edge-agent/local_extraction_client.py:127; src/edge-agent/local_extraction_client.py:157; src/edge-agent/local_extraction_client.py:214; src/edge-agent/local_extraction_client.py:222; src/edge-agent/extraction_pool.py:45 -->

I diagrammi e i percorsi di errore sono nel capitolo [Workflow](05-workflows.md).
Le strutture restituite e la regola una riga per pratica sono nel [Modello dei dati](06-data-model.md).
Per scegliere dove intervenire, consulta [Avvio e sviluppo](07-getting-started.md).
I test di riferimento sono [test_local_extraction_client.py](../tests/test_local_extraction_client.py),
[test_practice_consolidation.py](../tests/test_practice_consolidation.py) e
[test_excel_export.py](../tests/test_excel_export.py).
