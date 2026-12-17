# How It Works -- poc-data-extraction

English reference for the extraction pipeline, its three entry points and live capture.
The official Italian guide covers [architecture](04-architecture.md),
[workflows](05-workflows.md), [data](06-data-model.md) and [Python APIs](12-python-api.md).

## Multi-pass extraction pipeline

Each screenshot is processed in three stages by `ExtractionPipeline` in `src/extraction/pipeline.py`
(`extract_from_screen()` / `extract_from_image()`):

1. **Anchor pass** -- `extract_anchors()` reads the header region on calibrated file images,
   or the whole image off calibration, and extracts only NDG +
   DENOMINAZIONE. A confidence gate (`>= 0.95`, `ANCHOR_CONF_MIN`) nulls the `value` of any anchor
   read below the threshold, and it **is** effective: `safe_field()` returns a fresh dict
   (`src/extraction/normalization.py`) and the gate mutates those same dicts in place before returning
   them from `extract_anchors()`. Below threshold the value reaches neither `_merge_anchors()` nor the
   main-pass hint, so the model-reported confidence is a binary switch here, not a soft signal.
   With `STOP_ON_ANCHOR_UNCERTAIN=1` the pipeline exits early when both anchor *values* are null.
2. **Main pass** -- the selected content crop, or the whole image when cropping is not
   authorized or calibrated, is sent to the VLM together with anchor hints
   (`extraction_anchor_hints`, framed as non-authoritative clues the model must verify against the
   image). Extracts all scalar fields plus the soggetti / fidi / garanzie arrays in one call.
3. **Conditional retry** -- an area (HEADER / BODY / FOOTER) is retried when any of its fields is
   nullish or below `RETRY_CONF_MIN` (default `0.60`). Each area gets a dedicated crop and an
   area-specific Italian prompt; only BODY (contrast 1.3 / sharpness 2.5) and HEADER (1.4 / 3.5)
   also get an image boost, FOOTER gets none (`ExtractionPipeline._retry_areas()`). At most
   `max(0, MAX_CALLS_PER_SCREEN - 2)` areas are retried (anchor + main already count,
   `ExtractionPipeline._retry_areas()`), selected in `AREA_TO_FIELDS` declaration order and then executed
   concurrently. `MAX_CALLS_PER_SCREEN` therefore
   defaults to `2 + len(AREA_TO_FIELDS)` (= 5), derived rather than a literal: below that the
   trailing areas are structurally unreachable. A page showing a single section makes every *other*
   area look weak (their fields legitimately are not there), so those areas consume the whole budget
   before the area holding the page's payload is ever retried. That is how FOOTER, which owns
   `note_della_richiesta`, used to lose its retry on the Note da Richiesta page.
   The per-field winner is chosen by
   `pick_best()`: non-null beats null; on equal nullness the current value wins unless the candidate
   has strictly higher confidence. Only the retried area's own fields are merged back, and the
   arrays only for BODY (`ExtractionPipeline._merge_tables()`). An empty subject table can only
   be seeded with rows at or above `RETRY_CONF_MIN` containing a non-nullish NDG or denomination;
   each row is filtered independently, both on and off calibration
   ([ADR 0019](adr/0004-budget-retry-derivato-dalle-aree.md#adr-0019)). Populated-table selection
   and fidi/garanzie admission stay unchanged.
   `creazione` belongs to HEADER. The five `tooltip_*` fields are explicitly listed in
   `UNRETRIED_FIELDS`: they are transient overlays with no reliable fixed retry crop, so only
   the main pass reads them. `test_domain_vocabulary.py` checks that every field has exactly
   one retry policy, either an area or this explicit exclusion; these are test checks, not
   startup guards. A failed area retry is non-fatal (main-pass values are kept, warning printed).

The call budget counts logical passes, not HTTP requests. `call_vlm_with_retry()` can
attempt each pass up to three times. It immediately re-raises `ValueError`, `KeyError`
and `IndexError`, and a provider refusal (an HTTP 4xx other than 408 and 429, recognized
by the family adapter's `is_permanent_error()`); other exceptions enter backoff, with no
wait after the final attempt. Anchor and main still run when the
configured budget is below two, unless the early anchor exit applies.
<!-- Source: src/extraction/vlm_client.py:63; src/extraction/pipeline.py:151; src/extraction/pipeline.py:317 -->

Post-processing order is load-bearing in `ExtractionPipeline.extract_from_image()`: anchors are merged back and `tipo`
normalized *before* retries; the coherence check (repairs `evidenze` / `tipo` from their tooltips)
runs *after* retries; then `soggetti[:4]` are flattened to `ndg_1..4` / `denominazione_1..4` /
`ruolo_1..4` for CSV-style evaluation. Each table value competes with the current scalar through
`pick_best()`: non-null wins, then higher confidence, and the current scalar wins ties. When the
table value wins, `_field_sources` records the accepted table's origin (`CONTENT_MAIN` or
`RETRY_BODY`); a rejected retry table cannot change that origin. Only rows actually present
produce candidates, so an empty `soggetti` leaves scalar values intact
([ADR 0018](adr/0004-budget-retry-derivato-dalle-aree.md#adr-0018)). Flattened candidates
still omit `evidence_text`. Main-pass source labels for absent fields and coherence repairs
remain limitations of `_field_sources`.

Evaluation compares `ndg` and `ndg_1..4` with the same `normalize_ndg()` used by the dataset
mismatch guard and live practice consolidation. It lives in `src/extraction/normalization.py`,
preserves alphanumeric suffixes and removes leading zeros only for entirely numeric
identifiers ([ADR 0017](adr/0017-identita-ndg-condivisa-tra-valutazione-e-consolidamento.md)).
Quantity comparison for `importo_euro` continues to use `norm_number_str()`. `n_fido` and
`rapporto` are codes, compared like the training evaluator does (only spacing and case ignored,
no fuzzy match), and only `valori.csv` rows with a scored outcome enter the score
([ADR 0054](adr/0017-identita-ndg-condivisa-tra-valutazione-e-consolidamento.md#adr-0054)).
<!-- Source: src/extraction/normalization.py:40; src/extraction/normalization.py:150; src/extraction/normalization.py:218; src/edge-agent/practice_consolidation.py:22; tests/test_normalization.py:22 -->

Two entry methods exist by design:
- `extract_from_screen(path)` -- used by CLI and the Tkinter GUI; normalizes the image internally
  and permits the content crop only when the image belongs to the calibrated family.
- `extract_from_image(img, screen_id)` -- used by `LocalExtractionClient`; the image is already
  preprocessed by the edge-agent, so `normalize_image()` is intentionally bypassed. Content
  cropping defaults to disabled; the method still clamps the long side to
  `MAX_IMAGE_LONG_SIDE` (default 2000 pixels).

## Three run modes

- **CLI** (`python main.py`): batch-processes every `.png/.jpg/.jpeg` in `INPUT_DIR`, writes JSON
  results, prints accuracy metrics and a cost summary. Takes the truth of `INPUT_DIR` from a `dati.csv`
  in it, else from its rows of `data/dataset/valori.csv` (ADR 0032; `FileNotFoundError` at
  `src/extraction/cli.py::main` when neither exists) -- see Data & Evaluation.
- **Tkinter GUI** (`python gui_app.py`): desktop window for uploading screenshots, picking
  provider/model, viewing per-screen results, and exporting CSV/JSON. It loads dotenv before
  the engine and initializes its selections from effective configuration. Imports
  `run_extraction_batch()` from the `extraction` package.
- **Edge-agent** (`python src/edge-agent/edge_agent.py`, or `python main.py --gui`): PyQt6 app that
  captures BPER screens in real time, detects the page type, and runs extraction locally via
  `LocalExtractionClient`. Both entry points run desktop preflight before importing the main window.

Canonical metadata names five source pages; the thirteen private-sheet fields belong to
`scheda_privati`. A separate export-group override preserves the four existing UI/Excel bands
and all 45 column positions ([ADR 0020](adr/0056-export-per-pratica-tra-sessioni.md#adr-0020)).
The batch keeps all processed screenshots; no canonical-page deduplication is applied.

CLI and the Tkinter GUI share `run_extraction_batch()` in `src/extraction/cli.py` -- do not duplicate the
`ThreadPoolExecutor` logic.

## Edge-agent capture flow

The edge-agent coordinates live extraction locally, without a separate application backend.
A local child process runs the OCR detector, OCRia-nano recognizer and LiLT.

```
BPERCaptureWorker (QThread)
  ├── Drains queued manual requests and extraction acknowledgements
  ├── Captures screenshot via mss (whole monitor)
  ├── Normalizes framing to the app window via frame_normalize.normalize_frame()
  ├── With the shipped screen head, the head reads the frame and frames the page it names (ADR 0071); with a
  │   missing or damaged head only a uniform border frames an automatic frame and nothing is acquired; a router
  │   that reports no head (reads_screen_head None) frames by the uniform border or its locator, as before
  ├── Skips a frame left UNCHANGED (no window rectangle, no catalogue page named by the head, or with a router that
  │   reports no head no uniform border and no BPER window found by its locator): capture pauses and nothing is routed; the visit
  │   shown before goes on when the window returns (ADR 0050)
  ├── Compares pixel identity: changed frame starts a new visit and stability interval
  ├── Skips unchanged visits whose extraction is pending or completed
  ├── Uses pHash to confirm an existing candidate without another router call
  ├── Preprocesses (scale, unsharp, autocontrast) when routing or extraction needs the image
  ├── Takes the page from the head's decision; only a router that reports no head (reads_screen_head None) is asked
  ├── Stability check (StabilityTracker: >= 2 concordant matches AND >= 2.0s presence, 1 miss tolerated)
  └── _upload_page() → LocalExtractionClient.ingest_frame() -- returns accepted capture sequence
                           Save pixels and page metadata in the recovery archive and replica.
                           Dispatch up to EDGE_AGENT_MAX_JOBS stored slots to one local child process.
                           Its workers share one OfflineExtractionPipeline.
                           Store successful results with their capture sequence.
                           Release the contiguous prefix to PracticeEngine.
                           Notify the table that consolidated rows are ready via practices_updated.
                           Send a separate completion acknowledgement to the capture worker.
```

- **Detection hook:** `BPERCaptureWorker._upload_page()` detects `LocalExtractionClient` via
  `hasattr(api_client, "ingest_frame")` and calls it directly (asynchronously: the frame is queued and
  dispatched to the model process by a background worker). A rejected enqueue raises
  `RuntimeError`; it emits no `frame_queued` event and does not consume a capture sequence.
- **Capture order:** accepted frames get a zero-based sequence per job. Results carry
  `_capture_sequence`, including errors. `result_ready` reports each completion as it happens;
  `get_results()` exposes only the contiguous completed prefix in capture order. The engine incrementally merges that prefix and publishes the same rows to the table and Excel in capture order. A numbered list row waits for selection. Detail frames without a practice number wait for confirmation within that visit. A slow earlier result can delay later rows even when the completion counter has advanced.
  An error occupies its sequence and releases following results; jobs progress independently.
  See [ADR 0013](adr/0014-acquisizione-per-visita-con-esito.md#adr-0013).
- **Visits and acknowledgements:** the worker compares size, color mode and a BLAKE2b digest of
  normalized raw pixels before preprocessing. Any changed identity starts a new visit, even on the
  same page. Pending and completed visits suppress automatic duplicates and further router calls
  while the image stays unchanged. Only the matching job/sequence acknowledgement can complete or
  release the current pending capture. `ERROR` restarts the stability interval before retry;
  non-error results, including `ANCHOR_UNCERTAIN`, complete the visit because headerless pages can
  still contain useful fields. The [navigation guide](navigazione-edge.md) tracks processed views by the number of the selected PEF. Older archives retain NDG-based coverage. The operator may revisit any view. Pixel identity detects small identifier changes that pHash
  can miss, but animation can keep restarting stability and cause further routing calls.
  See [ADR 0014](adr/0014-acquisizione-per-visita-con-esito.md).
- **Manual capture and stop:** `force_capture()` only enqueues a command. The capture loop performs
  the screenshot, preprocessing and submission, bypassing routing and stability. A request for the
  same page already pending in the current visit is coalesced; a request after success may capture
  again. The result signal also only enqueues an acknowledgement; the loop applies it. An ongoing
  router call can delay a manual shot. Stop checks prevent later submission once control returns;
  the worker closes mss in `run()`'s `finally`, on the capture thread. Already running extraction
  calls continue in the daemon pool. See [ADR 0015](adr/0014-acquisizione-per-visita-con-esito.md#adr-0015).
- **Frame and page recognition.** The worker normalizes the capture to the application window. DINOv3 ViT-S/16 reads the whole screen and, since ADR 0071, its patch head (described below) names the page and frames the window; the locator and the linear head at 448 px, trained on many window sizes, now frame only manual shots the head does not name (and manual shots when the head is missing) and serve routers that report no head (`reads_screen_head()` returns `None`); a router whose head is missing or damaged takes nothing automatically; the offline reader names the Gestione Fidi view from the tooltip text (ADR 0050) and the Elenco Pratiche view from the table header and the evidence tooltip (ADR 0065). The reader also reports the application, page and phase the text shows, from the marks declared in `assets/workflow.json` (`screen_identity.py`): an automatic capture takes the page its text shows, and the head's page when the text names none (ADR 0066, 0071). With the shipped `screen-references.json` (the trial examples), the router also names the whole frame in one forward pass by its nearest example screens (`screen_recognizer.py`) and the worker logs the answer as `screen_monitor.shows`; it is observed only and changes no capture (ADR 0067). The same forward feeds the shipped `screen-head.json`, a two-layer head over the patch tokens (`screen_head.py`): the screen shows the process when enough patches name it, the page is the one with the highest summed probability over those patches and their rows and columns give the page's box; since ADR 0071 that head decides automatic captures: the worker hands it the frame it used to hand the locator (the OS window, or the whole monitor, a plain desktop too; a manual shot on a plain desktop is framed by the background as before), a frame with no catalogue page is not framed, a catalogue page is acquired as the head's page without asking the router, framed by snapping the head's box to the window edges first on the whole monitor and, if the window looks cut or the framing starts at a top panel's edge, again within the monitor's work area (`frame_window_in_work_area`: there a panel along the top edge counts as the screen's edge, so a window docked against it or maximized under it is not cut there; a taskbar along the bottom never does, since a window can run behind it) and only when the two overlap by half (`screen_decision.py`); without a shipped head nothing is acquired automatically and a critical alert says so. The decision is logged as `screen_monitor.decide`. A blank frame is never routed: capture pauses and the visit keeps its status. For manual shots the head does not name and for routers that report no head, the locator works as before: inside an OS window whose page fills it below the toolbar, the 448 px head reads the page without the toolbar when the locator finds its edge, the whole window otherwise (ADR 0065), and a window nested in a remote desktop is located and read on its own, page or not. The preflight verifies the local checkpoint and routing references. OCR preprocessing runs when the worker acquires the stable image. [Window selection](adr/0042-inquadratura-finestra-attiva-e-guardie-non-bper.md) · [Router benchmark](adr/0044-corpus-emulatore-hd.md)

### Recovery of desktop sessions

The GUI commits incoming pixels and sequence numbers before acknowledging a capture. A successful extraction replaces those pixels with the result. On restart the client replays unfinished frames and orders the durable results before consolidation. Corrections, uncommitted cell drafts and navigation decisions retain their session identity. [Operator recovery guide](recupero-sessioni.md)

### Operator, practice export and versions

At every launch, after the preflight and before the recovery store opens, `operator_dialog.ask_operator_name()` asks who is working; «Esci» quits. Each capture after the first asks again, and so does a second launch while the app is open. The client signs grabs, corrections, decisions and exports with that name. A PEF practice is consolidated across every session that read it: within a session `pick_best()` chooses each field, across sessions the most recent reading wins. «Esporta pratica N» writes `pratica-N_vK.xlsx` only when the practice is complete; otherwise nothing is written, the operator may declare a view unavailable or exclude a session, each with a reason, and the practice stays in progress. A reading to review is closed in Coda with a reason signed by the operator: «Escludi questa lettura» for an unattributed, conflicting, failed or timed-out reading, «Accetta così» for an incomplete one, whose read fields count and whose empty ones are corrected by hand (ADR 0059). There is no partial export anywhere (ADR 0058): the session workbook of rows without a PEF number is refused too while readings are pending or to review, and `--recovery-export` writes only finished practices and sessions, listing the others in `riepilogo.txt` as to resume. Every version, grab and decision is an entry of the practice's append-only, hash-chained ledger in the encrypted store. Rows without a PEF number keep the per-session workbook. [ADR 0056](adr/0056-export-per-pratica-tra-sessioni.md) · [ADR 0057](adr/0060-operatore-mancante-e-decisioni-sigillate.md#adr-0057) · [ADR 0058](adr/0058-nessun-export-parziale.md)
