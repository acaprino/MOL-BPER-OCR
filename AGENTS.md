# AGENTS.md -- poc-data-extraction

AI-powered extraction of structured fields from Italian BPER banking screenshots.
A multi-pass Vision-LLM pipeline reads each screenshot, evaluates the result against a
ground-truth CSV, and reports per-field accuracy plus token/cost breakdowns. The same
extraction engine is exposed through three front-ends: a CLI batch runner, a Tkinter
desktop GUI, and a PyQt6 edge-agent that captures the screen live.

- **Language/runtime:** Python 3.12/3.13 (practical target: `run_edge_agent.bat` probes
  `py -3.13`, then `py -3.12`, then `python` on PATH; no packaging metadata pins a version)
- **LLM access:** LangChain. `create_chat_model()` in `src/extraction/llm_factory.py` is the single
  factory that selects the provider from the `LLM_PROVIDER` env var (OpenAI GPT-4o or Google Gemini).
- **Core libs:** LangChain (`langchain-openai` / `langchain-google-genai`), Pillow, Pandas
- **UI:** Tkinter (stdlib) for `gui_app.py`; PyQt6 with its own theme (`src/edge-agent/theme.py`) for the edge-agent
- **Entry points:** `main.py` (CLI batch; `--gui` launches the edge-agent), `gui_app.py`
  (Tkinter GUI), `src/edge-agent/edge_agent.py` (PyQt6 edge-agent)

## Start here

- For critical Edge Agent incidents, open or reopen the [incident record](docs/problemi-edge-agent.md#come-aggiornare-il-registro)
  when the issue is found. Keep the same ID for recurrences. Record the evidence, what allowed the failure,
  the fix and the regression test. Update the [playbook](docs/playbook-edge-agent.md) with the repeatable check.
  Track source fixes and verification of the Windows release ZIP separately.
- **Model dataset policy.** Use only native production-style HD screenshots from the
  [versioned BPER emulator corpus](src/training/README.md) for model training, calibration,
  validation and test. Each synthetic practice stays in one split. Video frames and historical
  screenshots are source material for emulator fidelity and are excluded from model datasets.
  The dataset and evaluation contract is recorded in [ADR 0044](docs/adr/0044-corpus-emulatore-hd.md),
  with window sizes in [ADR 0049](docs/adr/0044-corpus-emulatore-hd.md#adr-0049).
- **Any resolution, any window size (owner requirement, 2026-12-04).** The edge-agent must
  recognize every view and extract its fields at any monitor resolution and any browser
  window size, maximized or not. This binds every offline model (DINOv3 router, OCR, LiLT)
  and every view, step or application added to the flow later. `emulator-hd-v1` holds one
  PEF size (1912 x 1012). The shipped router head (448 px) is trained on the window-shape
  corpus and was measured once on the sealed test lot at random sizes (ADR 0050); the field
  reading (OCR + LiLT) is verified at window sizes only by the ADR 0049 measurements and drops
  past about 2800 px of width. Every new dataset captures each
  view and the off-catalogue pages (PEF Home, Note a Istruttoria) natively at many window
  sizes, never by resizing screenshots, and every measurement reports per shape and per
  size bucket, with the 1912 x 1012 control column checked first. Before adding a view,
  step or application, follow the
  [checklist](src/training/README.md#aggiungere-una-vista-uno-step-o-un-applicativo).
- **Any container, several applications (owner requirement, 2026-12-15).** Pages are recognized
  whatever program hosts them: no rule, crop or measurement may assume one browser. The process
  spans several applications (a browser today, possibly an external AS/400 application later),
  so the agent recognizes the application and what is inside it. Measure every router
  change inside containers other than a top toolbar too (side panel, status bar, a desktop
  application's frame, light and dark). The first measurement and what it leaves open are in
  [ADR 0065](docs/adr/0066-applicativo-pagina-e-fase-letti-dal-testo.md#indipendenza-dal-contenitore).
  Application, page and phase are read from the screen's text with marks declared as data in
  `src/edge-agent/assets/workflow.json` (`recognition`, read by `screen_identity.py`); an automatic
  capture takes the page its text shows ([ADR 0066](docs/adr/0066-applicativo-pagina-e-fase-letti-dal-testo.md)).
  Add an application by adding marks there, not code in the reader.
  The router can also name a whole frame in one DINOv3 forward by its nearest example screens
  (`screen_recognizer.py`, examples built by `tools/build_screen_references.py`); today the answer is only
  logged. The shipped examples (`assets/templates/bper/screen-references.json`) are the trial set, kept for
  observation only ([ADR 0067](docs/adr/0071-la-testa-decide-lo-scatto.md#adr-0067)). The same forward also
  feeds a trained head over the patch tokens (`screen_head.py`, `assets/templates/bper/screen-head.json`, written by
  `tools/train_screen_head.py`) that says whether the screen shows the process, which page and where. That head decides
  automatic captures (`screen_decision.py`, owner's choice of 2026-12-16): nothing outside the process is framed, the
  page is the head's, its box is snapped to the window edges, and without a shipped head nothing is acquired
  automatically ([ADR 0071](docs/adr/0071-la-testa-decide-lo-scatto.md), logged as `screen_monitor.decide`). It was
  trained with public screenshots of other programs, which the owner accepted ([ADR 0070](docs/adr/0071-la-testa-decide-lo-scatto.md#adr-0070)).
- For the bank operator's steps, clues on screen and field list read [the data-entry guide](docs/guida-pef.md).
- The desktop replica and its history default to `backup/` next to the entry script or portable executable. Release archives include that directory empty.
- For crash recovery, drafts, backup paths and offline export read [session recovery](docs/recupero-sessioni.md).
- For per-practice guidance, the process map, capture locks, revisits and missing views, read
  [edge navigation](docs/navigazione-edge.md) and [ADR 0043](docs/adr/0043-stato-pratica-e-blocco-cattura.md).
- Maintain both offline OCR paths with their matching LiLT checkpoint. See [OCR + LiLT](docs/ocr-lilt.md) for the detector and reader used in each measured run, baseline scores and lineage, [models/README.md](models/README.md) for the promoted models, and [training](src/training/README.md) for commands. The desktop edge-agent runs strictly offline on OCRia-nano (`models/ocria-nano-rec/rec_latin.onnx`) + LiLT (`models/lilt/`) + DINOv3 ViT-S/16 (`MLPageRouter`; automatic captures are decided by the whole-screen patch head, ADR 0071, and a package without a valid head acquires nothing automatically; the locator and the 448 px linear head trained on window shapes frame manual shots the head does not name and serve routers that do not expose `reads_screen_head`; the Elenco Pratiche and Gestione Fidi views are read from the text, ADR 0050 and 0065), with all remote modes disabled (ADR 0041); the CLI batch (`main.py`) and Tkinter GUI (`gui_app.py`) keep using the configured VLM.

## How It Works

Read `docs/how-it-works.md` for the multi-pass extraction pipeline (anchor -> main -> conditional
retry), the three run modes, and the edge-agent capture flow.

The rules that follow from that machinery, the ones you must not break, stay inline below under
*Architectural Constraints*. Read them even when you skip the mechanics.

## Running the Project

OpenAI (default):

```bash
export LLM_API_KEY="sk-..."
python main.py                        # CLI batch mode on the reference practice data/dataset/pratiche/51350695
python gui_app.py                     # Tkinter desktop GUI
python src/edge-agent/edge_agent.py       # Edge-agent UI (or: python main.py --gui)
```

Google Gemini:

```bash
export LLM_PROVIDER=gemini
export LLM_API_KEY="AI..."
export LLM_MODEL=gemini-1.5-flash
python main.py
```

`LLM_API_KEY` must be set for the CLI batch and Tkinter GUI (which pre-fills through
`resolve_api_key()` in `llm_factory.py`: `LLM_API_KEY`, then the provider's legacy key, the same order
as `create_chat_model()`). `gui_app.py` calls `load_dotenv()` before importing `extraction`,
as does the CLI entry point. Its initial provider/model selection uses the
effective configuration and keeps a configured custom model available. The edge-agent (`src/edge-agent/edge_agent.py` or `python main.py --gui`) runs strictly offline with no API key: its capture/router settings come from `src/edge-agent/config.ini` (`router = ml` enforced), and its local models live under `models/` (override via `EDGE_AGENT_MODELS_DIR` / `EDGE_AGENT_DET_MODEL`, ADR 0041).

## Configuration (Environment Variables)

The batch defaults are in `src/extraction/config.py`. The desktop job limit is resolved in `src/edge-agent/extraction_service.py`.

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `openai` | Provider: `openai` or `gemini` |
| `LLM_API_KEY` | *(required)* | API credential (OpenAI or Gemini key) |
| `LLM_MODEL` | `gpt-4o` | Model for the main pass |
| `LLM_MODEL_ANCHOR` | same as `LLM_MODEL` | Model for the anchor pass |
| `INPUT_DIR` | `data/dataset/pratiche/51350695` | Screenshot folder. Its truth is a `dati.csv` in it, else its rows of `data/dataset/valori.csv` (ADR 0032) |
| `OUTPUT_DIR` | `outputs/<INPUT_DIR folder name>` | CLI results (`poc_outputs_improved.json`, `poc_debug_improved.csv`) and `debug_crops/`, kept out of the archive |
| `PARALLEL_WORKERS` | `4` | Batch concurrency and fallback for existing desktop configurations |
| `EDGE_AGENT_MAX_JOBS` | `auto` in new desktop configurations | Maximum simultaneous jobs for injected test and replay readers. The shipped offline reader processes one screenshot at a time. |
| `EDGE_AGENT_JOB_TIMEOUT_SECONDS` | `600` | Deadline per live screenshot attempt, including IPC. On expiry the dispatcher restarts the shared reader and interrupted jobs can retry once. |
| `EDGE_AGENT_MODELS_DIR` | `models/` (repo root or next to exe) | Override the root directory containing `dinov3/`, `ocria-nano-rec/`, `lilt/`, and optionally `det/PP-OCRv6_det_small.onnx` (ADR 0041) |
| `EDGE_AGENT_DET_MODEL` | *(unset)* | Explicit override path for `PP-OCRv6_det_small.onnx` (fail-closed; no download fallback) |
| `EDGE_AGENT_OCR_THREADS` | *(auto)* | Intra-op CPU thread count for ONNX Runtime (`rec_latin.onnx`) in `offline_extraction.py` |
| `PARALLEL_ENABLED` | `1` | Enable parallel processing (`0` to disable) |
| `MAX_CALLS_PER_SCREEN` | `2 + len(AREA_TO_FIELDS)` (= `5`) | Max VLM calls per screen (1 anchor + 1 main + 1 retry per retry area). Lowering it starves the trailing areas of `AREA_TO_FIELDS` |
| `ANCHOR_CONF_MIN` | `0.95` | Anchor confidence gate; below it the anchor value is nulled and never reaches the merge or the main-pass hint |
| `STOP_ON_ANCHOR_UNCERTAIN` | `0` | Early exit when both anchor values are null |
| `LLM_THINKING_LEVEL` | *(unset)* | Reasoning depth `low`/`medium`/`high`, sent as `thinking_level` to the Gemini 3 family; unset keeps the model default (`high` on Gemini 3). Other families warn and ignore it; any other value is refused at model creation (`src/extraction/model_adapters.py`, ADR 0016) |
| `DEBUG_MODE` | `0` | Verbose `[DEBUG]` logging in `src/extraction/cli.py` (`config.py:108`) |
| `DEBUG_SAVE_CROPS` | `0` | Save intermediate crop images to `OUTPUT_DIR/debug_crops` |
| `PROMPTS_DIR` | *(unset)* | Override the prompt catalog directory (read in `src/prompt_store.py`, not `config.py`); default is `prompts/` at the repo root, or next to the exe when frozen. An explicit override fails closed: no fallback to the bundled copy |

### Secrets policy

- **Never commit API keys.** An OpenAI key was once committed at `src/edge-agent/config.ini` `[llm]
  api_key`; on 2026-07-21 it was scrubbed from the entire git history (`git filter-repo`,
  force-pushed). Since ADR 0041 the edge-agent runs strictly offline: `src/edge-agent/config.ini`
  ships no `[llm]`/`[api]`/`[minio]` sections, `AgentConfig.resolve_llm_settings()` always returns
  `("", "", "")`, `AgentConfig.save()` writes only `[agent]` (`router = ml`) and `[debug]`, and
  `build_exe.bat` packages zero API keys (producing `EdgeAgent_<date>_OFFLINE.zip`).
- `build_exe.bat` bundles the locally prepared DINOv3 weights and license into
  `dist\EdgeAgent\models\dinov3` via `tools/bundle_dinov3.py`, which verifies the pinned SHA-256,
  and the local extraction models (`models/ocria-nano-rec/`, `models/lilt/`, and
  `PP-OCRv6_det_small.onnx`) into `dist\EdgeAgent\models` via `tools/bundle_offline_models.py`
  (ADR 0041); it fails the build otherwise.
- Real keys for the separate CLI batch / Tkinter GUI belong in `.env` (gitignored; template in `.env.example`).

## Testing & Validation

A pytest suite lives in `tests/` (`python -m pytest tests`) covering the page registry,
the capture stability tracker, the daemon thread pool, the async local-extraction client, the prompt
catalog, frame normalization (`test_frame_normalize.py`), the worker's capture framing
(`test_bper_capture_framing.py`), page recognition from live-shaped frames
(`test_page_classifier.py`), retry-area selection (`test_pipeline_retry.py`) and the content-crop
family gate with off-calibration anchor/table behavior (`test_content_crop.py`), the API key
baked into a packaged `.env` (`test_env_key.py`), a price for every shipped default model
(`test_pricing.py`), the per-family model adapters (`test_llm_factory.py`) and how each family is
asked and read by `call_vlm()` (`test_vlm_call.py`, provider SDK faked). Core behavioral tests
cover the anchor confidence gate, scalar merge order, tooltip coherence and subject flattening
with source attribution (`test_pipeline_postprocessing.py`), shared NDG identity in evaluation
(`test_normalization.py`) and field vocabulary/retry-policy consistency (`test_domain_vocabulary.py`).
Retry subject-row admission, source-page/export-group metadata and GUI environment startup have
dedicated regressions in `test_pipeline_retry_subjects.py`, `test_page_metadata.py` and
`test_gui_config.py`. The offline LiLT training and evaluation package (`src/training/`) is covered by
`test_training_alignment.py`, `test_training_dataset.py`, `test_training_model.py` and
`test_training_evaluation.py` and `test_training_ocr_runner.py`. Archive coverage lives in
`test_dataset_archive.py`. Tests run on Modal, not on this machine (owner's rule of 28/11/2026): `tools/modal_tests.py` is the runner. It uploads the code, the practice archive `data/dataset` (its values included) and `tests/fixtures`. `tools/modal_browser_tests.py` runs the browser tests of `tests/browser/` there, with Node, Playwright and Chrome in the container. The table of the Elenco Pratiche draws the Lato embedded in `bper-emulator/site/fonts.css`, so it measures there as on Windows; the rest of the pages asks for Segoe UI, which the container draws with Selawik. `--measure` re-measures `bper-emulator/list_font_metrics.json` there. Baseline of 28/11/2026: 256 of 256 pass; the reload test of `bper_simulator.cjs` is intermittent.

`test_dinov3_router.py` runs the desktop router on held-out native HD emulator screenshots from the
`ocria-nano-train` volume on Modal. Prepare `models/dinov3` once using `tools/bundle_dinov3.py` so the
runner can upload the weights. `test_page_classifier.py` retains the DINOv2 benchmark on CPU against
the previous prototypes. It skips via `pytest.importorskip` where torch is absent. It rebuilds the
app-window-inside-a-monitor framing from the nine reference screenshots (`data/dataset/pratiche/51350695`,
via `tools/reference_screens.py`) rather than feeding the classifier its own prototypes back, so it
fails if the ROI, the resize or the scoring rule regress. Do not "simplify" it into classifying the
screenshots directly: that variant passes even with the geometry that recognized 1 page out of 9 in the field.

The edge-agent UI has offscreen Qt tests (one shared `QApplication`, created in `tests/conftest.py`):
`test_theme.py` (WCAG contrast of both palettes), `test_icons.py`, `test_main_window.py` (navigation,
status header, the warning on close with unexported data), `test_capture_tab.py`,
`test_data_table_tab.py` (search, operator corrections), `test_frozen_table.py` and
`test_ui_screenshots.py`. The practice export and versions (ADR 0056, 0057) are covered by `test_practice_export.py`,
`test_practice_across_sessions.py`, `test_practice_versions.py`, `test_grab_versions.py`,
`test_workbook_export_coverage.py` (the «Esporta pratica N» dialogs), `test_practice_data_tab.py`,
`test_operator_dialog.py`, `test_operator_window.py` and `test_edge_agent_startup.py`; `tests/conftest.py` answers
the operator dialog for every other test. `python tools/ui_screenshots.py [--scale 1.5]` renders both tabs, light and
dark, to `outputs/ui-review/` for visual review.

`pyproject.toml` only registers pytest's `slow` marker. `python tools/check.py` runs the fast
lane (`python -m pytest tests -m "not slow"`) and accepts additional pytest arguments. It excludes
the slow DINO model cases while keeping the pure cache checks; `python -m pytest tests`
still runs the full suite. No default marker filter, build metadata or CI is configured.

Dev dependencies for the suite install via `pip install -r requirements-dev.txt`. To
verify changes manually:

1. **Run extraction:** `python main.py` -- should complete without errors (needs `LLM_API_KEY`;
   the reference practice takes its truth from `data/dataset/valori.csv`).
2. **Check accuracy:** output includes a per-field accuracy breakdown (RAW + FILTERED). Compare
   against a baseline.
3. **Check costs:** `print_cost_summary()` reports per-screen token counts and USD costs. Watch for
   regressions.
4. **Tkinter GUI smoke test:** `python gui_app.py` -- upload a screenshot, verify results display.
5. **Ground-truth eval:** `eval_outputs()` classifies each field as OK / WRONG / MISSING /
   HALLUCINATED / OK_NULL.
6. **Edge-agent smoke test:** `python src/edge-agent/edge_agent.py` -- start capture in BPER mode, verify
   `ingest_frame()` is called and that one screen's worth of capture yields **one** row in Dati
   Estratti, not one per frame; export the workbook and check the two-level header.

## Test-Suite Rules

1. **A test exists to fail.** Write the test before the fix, watch it fail for the expected reason,
   then make it pass. A test written after the code passes on the first run and proves nothing.
2. **Test behavior, not internals.** Assert on what the code produces, never on how it got there.
   A test that breaks on a rename, but not on a wrong answer, is a liability.
3. **Never weaken a test to make it pass.** If a test fails, the code is wrong until proven
   otherwise. Loosening an assertion, widening a tolerance, or deleting a case to get green is
   forbidden without an explicit decision recorded in the commit message.
4. **No mocks where the real thing fits.** Mock only genuine boundaries: network calls, the clock,
   the filesystem when it is the subject. Mocking the code under test is testing the mock.
5. **One behavior per test, named for that behavior.** If the name needs an "and", split it.
6. **A failing test is never left failing.** Fix it, or quarantine it with an explicit skip and a
   reason. Never commit a red suite silently.
7. **Run the suite before claiming done.** `python -m pytest tests`. Report the actual output,
   including failures. Never assert success from expectation.

## Working Principles

### 1. Think Before Coding
State assumptions explicitly. Ask when uncertain.
Present tradeoffs; don't pick silently.
- Read related code before editing; understand the call sites
- Isolate the root cause; don't patch symptoms
- Surface unknowns instead of guessing

### 2. Simplicity First
Minimum code that solves the problem.
No speculative features or abstractions.
- One responsibility per function or module
- Delete code when it stops paying rent
- Prefer composition over premature inheritance

### 3. Surgical Changes
Touch only what the task requires.
Match existing style. Clean up only your own orphans.
- No drive-by refactors outside the task scope
- Preserve public APIs unless the task requires a change
- Keep diffs small and reviewable

### 4. Goal-Driven Execution
Define success criteria, then loop until verified.
Transform "do X" into "X passes test Y".
- Write tests against behavior, not internals (evergreen tests)
- Verify with real evidence: run the code, read the output
- Stop when the criteria are met; don't gold-plate

### 5. Centralize Shared Logic
Route external calls (HTTP clients, broker APIs, LLM/embedding providers, payment gateways, DB access) and cross-cutting concerns (config, auth, logging) through a single utility, client, or facade module. Apply DRY and Single Source of Truth: one change, one place. Before adding a new call site, check whether an existing client/wrapper already exists and extend it instead of duplicating.

## Architectural Constraints

These patterns are load-bearing. Do not remove or restructure them without understanding the
downstream effects.

1. **Multi-pass pipeline** -- the anchor → main → retry pattern is critical for accuracy. Retries
   use area-specific crops and are capped at `MAX_CALLS_PER_SCREEN - 2`. Post-processing order is
   sequenced (merge → tipo-normalize → retry → coherence → flatten → canonical → status).
   A retry may seed an empty `soggetti` table only with rows at or above `RETRY_CONF_MIN` that
   contain a non-nullish NDG or denomination; this applies both on and off calibration. Existing
   table replacement rules and `fidi`/`garanzie` admission remain unchanged. See
   `src/extraction/pipeline.py`.
2. **Cost tracking** -- every VLM call must populate `_meta` with `estimated_cost_usd`,
   `prompt_tokens`, `completion_tokens`, `latency_ms`, aggregated in `_meta_agg`. Models absent
   from `PRICING_PER_1M` silently cost `$0.00` (`estimate_cost_usd()` returns 0.0), so cost
   reports can under-count. See `src/extraction/vlm_client.py`.
3. **Environment-based config** -- all configuration via `os.getenv()` with sensible defaults,
   read at *import time* in `src/extraction/config.py`. Env (or `.env`) must be populated before
   importing `extraction`. In the edge-agent this is why `edge_agent.main()` imports
   `ui.main_window` (which transitively imports `extraction`) only *after*
   `bootstrap.run_preflight()` has created/loaded the local `.env` -- do not hoist that import
   to module scope.
   The theme follows the same rule: `src/edge-agent/theme.py` is top-level, never in `ui/` (whose
   `__init__` imports `main_window`), does not import `extraction`, and is applied before the
   preflight so the first-run dialog is styled too.
4. **Thread safety** -- LangChain ChatModel instances are treated as thread-safe and shared across
   all workers. Created once in `BatchRunner.__init__()` before the thread pool. See
   `src/extraction/cli.py`.
5. **Structured output** -- VLM calls use LangChain's `.with_structured_output(PydanticModel)` for
   OpenAI and Gemini 1.5; newer Gemini models fall back to free-form JSON plus manual Pydantic
   validation. Everything that differs by model family (construction, reasoning depth, output
   strategy) lives in one adapter per family in `src/extraction/model_adapters.py`, and
   `adapter_for()` is the only name-to-family rule: a name outside every family is refused, never
   guessed. Do not re-add model-name checks to `llm_factory.py` or `vlm_client.py` (ADR 0016).
   Pydantic models live in `src/extraction/schemas.py`.
   `call_vlm_with_retry()` retries only transient errors; `ValueError` (parse failures) is re-raised
   immediately.
6. **Field source tracking** -- the `_field_sources` dict records which pass (ANCHOR_HEADER,
   CONTENT_MAIN, RETRY_{area}) won each scalar merge. Subject flattening uses `pick_best()` too:
   non-null wins, then higher confidence, with the current scalar winning ties. A winning table
   candidate records the accepted table's origin (CONTENT_MAIN or RETRY_BODY); a rejected retry
   table must not change that origin. Table origins stay local to each extraction, with no new
   output metadata (ADR 0018). Caveats: main-pass labels include absent fields, coherence repairs
   do not record a new origin, and flattened table candidates still omit `evidence_text`.
7. **Dataset mismatch guard** -- `dataset_mismatch_guard()` detects when extracted NDG/DENOMINAZIONE
   differs from ground truth, preventing false negatives in evaluation. See
   `src/extraction/normalization.py`.
8. **Shared batch runner** -- `run_extraction_batch()` in `src/extraction/cli.py` (a wrapper over
   `BatchRunner`) is used by both `main()` and the Tkinter GUI (`gui_app.py`). It accepts optional
   `model_main`/`model_anchor` overrides (the GUI provider/model dropdown). Callbacks
   (`on_complete`, `on_error`) run on the calling thread, not on worker threads. Do not
   re-implement batch/threading logic elsewhere. Batch output keeps every processed screenshot;
   there is no deduplication by canonical page. The unused deduplication helpers were removed.
9. **Screenshot discovery** -- the CLI scans `INPUT_DIR` directly for `.png/.jpg/.jpeg`
   in `src/extraction/cli.py::main()`. There is no `get_screenshot_paths()` helper in the current config.
   Do not reintroduce the old mutable global `SCREENSHOTS` list.
10. **Field vocabulary consistency** -- `test_domain_vocabulary.py` checks that CSV mappings and
    canonical definitions cover `FIELD_KEYS`, and that each field has exactly one retry policy:
    one `AREA_TO_FIELDS` area or an explicit `UNRETRIED_FIELDS` exclusion. `creazione` belongs to
    HEADER; only the five transient tooltip fields are explicitly unretried. These are suite
    checks, not startup guards. There is no `FIELD_RETRY_MAP` or `_FIELD_COMPARATORS`. When adding
    a field, update `FIELD_KEYS`, `CSV_TO_SCHEMA`, `field_definitions.py`, the prompts and either
    `AREA_TO_FIELDS` or the deliberate exclusion, then run the vocabulary tests.
11. **Edge-agent is strictly offline and local-only (ADR 0041)** -- `LocalExtractionClient` is the
    only client the edge-agent uses, backed by `OfflineExtractionPipeline` (`offline_extraction.py`:
    local `PP-OCRv6_det_small.onnx` box detector + LlamaIndex OCRia-nano-1 `models/ocria-nano-rec/rec_latin.onnx`
    + `models/lilt/`). `BPERCaptureWorker` always uses `MLPageRouter` (local DINOv3); `LLMPageRouter` and
    `DefaultCaptureWorker` remote upload are explicitly disabled. `src/extraction/__init__.py`
    re-exports lazily via `__getattr__` so edge-agent imports of pure schema/normalization modules
    never pull in LangChain, OpenAI, or `prompts/`. Do not reintroduce remote routing, VLM calls,
    API-key prompts, or online weight downloads into the edge-agent path.
12. **Edge-agent preprocessing** -- `BPERCaptureWorker` preprocesses via
    `image_ops.preprocess_for_ocr()` before calling `ingest_frame()`, so `LocalExtractionClient` calls
    `extract_from_image()` (not `extract_from_screen()`), bypassing `normalize_image()`. The router reads
    the normalized raw viewport before OCR preprocessing. Capture and
    extraction are decoupled: `ingest_frame()` queues and returns. The dispatcher sends one slot at a time to the local reader so the deadline starts when a shot reaches the reader.
    `PracticeEngine` merges the ordered results off the GUI thread during live capture. The table and Excel use the same published rows.
13. **Every relative crop assumes window framing** -- the classifier ROI and the pipeline's
    `RETRY_AREAS` bands are fractions calibrated on the 848x679 window screenshots of the reference practice `data/dataset/pratiche/51350695`
    (`CONTENT_CROP`/`HEADER_IN_CONTENT` now apply only on the file path over the calibrated
    family, ADR 0010; off calibration the anchor pass reads the whole image). `_grab_raw()` captures the whole monitor, so
    `frame_normalize.normalize_frame()` must run there, before dedup, routing and extraction: with a
    full-monitor frame the same fractions point at different content and page recognition drops to
    1 page out of 9. Do not move the normalization into a single consumer, and do not add a consumer
    that re-derives crops from a raw monitor grab.
    See `docs/adr/0042-inquadratura-finestra-attiva-e-guardie-non-bper.md#adr-0001`.
14. **Prompts are data** -- every LLM prompt lives in `prompts/*.json` (one file per prompt) and is
    read once at import by the shared `src/prompt_store.py`, then served from memory. Do not re-add
    prompt literals to Python: `src/extraction/prompts.py`, `vlm_client.py`, `pipeline.py` and the
    edge-agent `llm_router.py` all resolve theirs through the store. The store is stdlib-only and
    lives outside `src/extraction/` on purpose, so the edge-agent router can read a prompt without
    importing LangChain. Notes:
    - `CATALOG` declares, per prompt id, the `parts` the code looks up and the `{placeholder}`
      fields it formats. Both are validated at load, so a stray brace fails at startup instead of
      raising `KeyError` mid-capture; write `{{` for a literal brace. Adding a prompt or a
      placeholder means updating `CATALOG` and the JSON file together.
    - **Fail-fast is deliberate, and asymmetric with the page catalog.** A corrupt prompt is worse
      than a missing file: the pipeline would keep running and emit wrong fields that look right.
      `src/edge-agent/assets/templates/bper/prompts.json` does the opposite and degrades to an empty
      spec, because a missed page detection is visible to the operator. Keep that asymmetry.
    - Candidate directories are tried in order and the first that *loads* wins, so a damaged
      editable copy next to the exe falls back to the bundled one. `bootstrap._ensure_files()`
      re-seeds `prompts/` from the bundle only when it is missing or empty, never overwriting
      hand-edited files. `catalog_source()` reports which copy is live; it is logged by
      `LocalExtractionClient.__init__()` and by the CLI.
    - There is deliberately no reload: consumers bind their prompts to module constants at import,
      so a partial reload would update some and not others.
    - `llm_router.py` imports the store *lazily* (inside `_load_prompt_templates()`) so an unreadable
      catalog raises inside `_init_router()`'s handler, disabling only the router, instead of
      failing the `ui.main_window` import chain and taking the app down. This is **not** about the
      bootstrap order of constraint 3: `llm_router` is only reachable via `ui.main_window`, which is
      already imported after `run_preflight()`.
15. **Edge-agent shows business data only** -- the UI presents the 45 canonical fields, one row per
    consolidated practice. Confidence, status, cost, tokens, latency and field provenance go to
    `edge-agent.log` via `_log_extraction()`, never back into a tab. Notes:
    - **One row = one practice.** The router recognises 9 screen variants. Field metadata names
      five source pages; `PAGE_SHEET_ORDER` defines four export groups for the 45 columns. The
      13 Scheda Privati fields have `page_key=scheda_privati` and `export_group_key=note_da_richiesta`;
      `resolve_field_export_group_key()` owns this layout mapping. A scrolled table or an open tooltip
      carries 1-6 useful fields. Tagged live captures follow the opened PEF practice number.
      Search/list/scroll does not open a file. A detail after the list (or after capture resumes)
      verifies the selected file before attaching anonymous notes. Distinct practice numbers
      remain separate even with the same NDG. Old archives keep their NDG grouping.
      Persist the acquisition context and its already verified PEF number with the pixels
      before dispatch. A context can bind to one practice only. A conflicting number closes
      the context and requires a fresh capture. Delayed results and replay use the original
      capture metadata regardless of the currently displayed window.
      Both paths use `pick_best()` for field values, except the subject rows: `ndg_i`,
      `denominazione_i` and `ruolo_i` are merged per subject, matched by normalized subject NDG
      (or by the same name when the NDG is new, a misread), never by row number, and within one
      subject each cell uses `pick_best()`, so an exported row never mixes two people (ADR 0053). Verified list readings of `stato` and `fase` follow acquisition order because those values can change during a session.
      A PEF practice is one row across every session that read it (`consolidate_practice()`): within a
      session `pick_best()` chooses, across sessions the most recent reading of a field wins (ADR 0056).
    - **Operator corrections are a durable overlay.** `consolidate(results, corrections)`
      applies edits keyed by `pef:<practice number>` (legacy records use the normalized NDG) after the frame merge (the operator wins and a later
      frame cannot undo it; `pick_best()` stays the frame-merge rule, applied per subject for the subject rows). `LocalExtractionClient`
      owns them, the shared column labels and the export paths of both tabs: `export_practice()` for a PEF
      practice (one versioned `pratica-N_vK.xlsx`, refused while the practice is incomplete: there is no
      partial export, not even from `--recovery-export`, ADR 0058) and `export_workbook()` for rows without a PEF number, refused while readings are
      pending or to review. A reading to review closes only with a later successful capture of its view, or in
      Coda with a reason signed by the operator: `exclude_reading()` for an unattributed, conflicting, failed or
      timed-out reading (a failed one is saved with its exclusion and never re-read), `accept_reading()` for an
      incomplete one, whose read fields count and whose view counts as captured (ADR 0059). Corrections of a
      PEF practice are ledger entries: the latest wins across sessions. The NDG and records without one are not correctable. The GUI commits accepted captures, results, edits, drafts and navigation decisions to an encrypted local recovery store with a transactional replica. Successful extraction replaces the saved pixels. Resume pending slots with their original sequence numbers. See [ADR 0039](docs/adr/0039-recupero-sessioni.md).
    - **Ledger, versions and operator (ADR 0057).** Every grab `gN`, correction, session exclusion,
      version `vN` with its outcome and file SHA-256, restore and unregistered copy is an entry
      `practice/<N>/<index>` of an append-only, hash-chained ledger in the encrypted store: `RecoveryStore.commit()`
      inserts these keys with a plain `INSERT` and refuses to delete them. The operator's name is asked at every
      launch (`operator_dialog.ask_operator_name()`, after the `ui.main_window` import and before the store opens),
      at every capture after the first and on a second launch; it signs every entry. Once a client was given a
      name, a withdrawn one (`operator_missing`) refuses every signed action with `OperatorRequired` and the window
      locks its pages until «Cambia operatore» gives a name; a client never given one still signs "non registrato".
      Each version entry seals the view and reading decisions recorded when it was reserved
      (`ExportEvent.decisions`), and the Versioni sheet reads them from there (ADR 0060). Logs carry operator,
      practice, versions and field keys, never values, reasons or NDGs.
    - **`normalize_ndg()` is not `norm_number_str()`.** The latter is a *quantity* normalizer: it
      turns `12.345` into `12.35` (splitting one practice across two rows) and `12345/A` into
      `12345.00` (merging two distinct practices). An NDG is an identifier.
      `normalize_ndg()` lives in `src/extraction/normalization.py` and is shared by consolidation,
      `classify_field()` for `ndg`/`ndg_1..4`, and `dataset_mismatch_guard()` (ADR 0017).
    - **In xlsx, neutralize formulas with `cell.data_type = "s"`, never `escape_csv_formula()`.**
      The apostrophe is the CSV convention and stays visible in a spreadsheet cell, and the function
      also prefixes `-` and `+`, which would corrupt every negative amount.
    - Column order pins `ndg` and `denominazione` first: the canonical sort orders display names by
      codepoint, which would put `Creazione` first and NDG sixth, so the frozen panes would anchor
      two arbitrary columns.

## Code Conventions

- **Commit authorship (hard rule):** commits are authored by the human developer only. NEVER
  credit any AI assistant in a commit -- no `Co-Authored-By:` trailer, no
  "Generated with" line, no AI mention anywhere in subject, body, or footer. This overrides
  any default tooling behavior that appends such trailers.
- **Type annotations:** every function has full annotations on parameters and return type, e.g.
  `def normalize_image(img: Image.Image, long_side: int = 1800) -> Image.Image: ...`
- **Naming:** constants `UPPER_SNAKE_CASE` (`FIELD_KEYS`, `CONTENT_CROP`); private helpers
  `_leading_underscore` (`_find_column()`, `_aggregate_meta()`); Pydantic models `PascalCase`
  (`ExtractionResponse`, `AnchorResponse`) with legacy `UPPER_SNAKE_CASE` aliases
  (`RESPONSE_SCHEMA`, `ANCHOR_SCHEMA` in `schemas.py`) kept for backward compat.
- **Section markers:** code sections are delimited with `# ============================================================`.
- **Language policy:**
  - *English* for code, identifiers, imports, commit messages, comments.
  - *Italian* for VLM prompts (the extraction context requires it), field keys (banking domain terms
    like `professione_principale`), PyQt6/Tkinter UI strings, and CSV column headers.
  - Do not translate Italian field keys -- they must match the banking domain schema.

## BPER Domain

The extractor targets **9 BPER banking screens** (the screenshots of the reference practice `data/dataset/pratiche/51350695`; the page catalog names them `screen 1` ... `screen 9`, and `tools/reference_screens.py` maps each label to its page), each a
different page of the BPER credit-management application.

**Extracted fields** -- 45 entries in `FIELD_KEYS` (`src/extraction/fields.py`):

| Group | Fields |
|---|---|
| Header identifiers | `ndg`, `denominazione` |
| Practice metadata | `tipo`, `stato`, `fase`, `creazione`, `evidenze` |
| Credit data | `filiale_relazione`, `n_fido`, `rapporto`, `descrizione`, `scadenza`, `importo_euro`, `tipo_op` |
| Notes & tooltips | `note_della_richiesta`, `tooltip_descrizione_bmb`, `tooltip_evidenze_b`, `tooltip_descrizione_m_consap`, `tooltip_descrizione_consap_dr_bis`, `tooltip_descrizione_ipoteca` |
| Soggetti (screen 4) | `ndg_1/2/3/4`, `denominazione_1/2/3/4`, `ruolo_1/2/3/4` |
| Scheda Privati (separate application) | `dal`, `datore_di_lavoro_anagrafica`, `di_cui_percepiscono_reddito`, `importo_totale_annuo_nucleo`, `note_scheda_privati`, `nr_altri_componenti_nucleo`, `numero_mensilita`, `professione_principale`, `rating_ufficiale`, `retribuzione_annua_netta`, `score_cgs`, `tipo_contratto`, `ultima_validazione_scheda` |

**Crop regions** (relative coords, `src/extraction/config.py`):
- `CONTENT_CROP = (0.18, 0.12, 0.98, 0.98)` -- full content area (main pass); applied only on the file path (`extract_from_screen()`) and only when the image matches the calibration family in BOTH aspect (within 5% of 848/679) and size (long side 800-900px) -- aspect alone is not identity: 1280x1024 sits 0.09% from the calibrated aspect (`select_content_crop()`, ADR 0010). The live path (`extract_from_image()`) never crops, and off calibration the anchor pass reads the whole image and retry tables may only fill, never replace
- `HEADER_IN_CONTENT = (0.00, 0.00, 1.00, 0.22)` -- header strip (anchor pass)
- Per-area retry crops in `RETRY_AREAS`; field-to-area mapping in `AREA_TO_FIELDS`, including
  `creazione` in HEADER. `UNRETRIED_FIELDS` explicitly excludes only the five tooltip fields.

## Data & Evaluation

**Ground truth of the CLI** (`resolve_ground_truth()`, ADR 0032): a `dati.csv` in `INPUT_DIR`, else the folder's rows of `data/dataset/valori.csv` (`Schermata` as `<id>/<page>-<NN>`, `Campo`, `Valore`, keyed by file stem like `elenco-01`). A `dati.csv` uses three columns: `Fotogramma` (screen ID),
`Denominazione da attribuire` (field name), `Valore rilevato` (expected value). `load_ground_truth()`
in `src/extraction/evaluation.py` auto-detects alternative column names (`Screenshot`/`Screen`,
`Campo`/`Field`, `Valore`/`Value`) via `_find_column()`.

**Tracked data under `data/`:** `data/` is versioned in git (except `*.safetensors` model weights
> 1 GB). `python main.py` reads `data/dataset/pratiche/51350695` with its rows of `data/dataset/valori.csv` and raises
`FileNotFoundError` if `INPUT_DIR` has neither a `dati.csv` nor a `valori.csv` two levels up (nor a `pratiche.xlsx` beside it)
(`src/extraction/cli.py::main`). The delivered `dati.csv` of the reference practice, keyed `screen 1..9`,
is in `tools/reference/` with the page of each screen in `fotogrammi.json`. The
Tkinter GUI and the edge-agent work without a CSV (evaluation is optional there).
Do not restore the older `dati.csv` from commit `e8c677c`: it describes 5 older screenshots of the
old PEF UI (practice TICCHI/CABRAS, ~2150px wide), not the current 9 "Nuova PEF 3.0" screens
(practice 51350695). The first real-provider baseline (`gemini-3.8-flash`, 3 runs, 93.5-94.8%,
~$0.04/screen) and the proposed acceptance threshold were recorded in
`.tritech/codebase-xray/baselines/2026-09-29-gemini-3.8-flash/`, removed from the working tree by
`d9462a4`; read them from history (`git show d939ea5:<path>`).

**Field classification** -- `classify_field()` labels each extracted field as one of:
- **OK** -- matches ground truth
- **WRONG** -- does not match
- **MISSING** -- ground truth has a value, extraction returned null
- **HALLUCINATED** -- ground truth is null, extraction produced a value
- **OK_NULL** -- both null (correct)

Metrics are reported in two variants: **RAW** (all screens) and **FILTERED** (excludes screens where
`dataset_mismatch_guard()` detected an NDG/DENOMINAZIONE mismatch).

## Project Structure

### Entry points and `src/` layout

All Python packages and shared source modules live under `src/` (`src/extraction/`,
`src/edge-agent/`, `src/training/`, `src/prompt_store.py`), while thin entry points and launchers
stay at the repository root:

| File | Purpose |
|---|---|
| `main.py` | Adds `src/` to `sys.path`. `python main.py --gui` enters the desktop bootstrap before importing extraction. Batch and Python import paths load `.env` and re-export the extraction API. |
| `gui_app.py` | Tkinter GUI: adds `src/` to `sys.path`, loads `.env` before importing `extraction`, initializes matching provider/model menus, uploads screenshots, processes, displays and exports CSV/JSON via the shared batch runner. |
| `src/gui_run.py` | Tk-free half of the Tkinter GUI: the immutable run snapshot taken on the Tk thread before the worker starts, and the per-run output directory written with temporary files and `os.replace`. |
| `src/edge-agent/edge_agent.py` | PyQt6 entry point: loads `.env`, creates `AgentConfig`, launches `MainWindow`. `--debug` adds the Debug LLM tab (`ui/debug_tab.py`), but the router traffic only reaches it when `config.ini` also has `[debug] show_llm_tab = true`, which gates the `llm_debug` signal. Both are required. |
| `run_edge_agent.bat` | Windows launcher: bootstraps/self-heals `.venv` (Python 3.13, then 3.12), installs `requirements.txt`, starts `src\edge-agent\edge_agent.py`. |
| `src/prompt_store.py` | Prompt catalog loader shared by `src/extraction/` and the edge-agent router. Stdlib-only and deliberately outside `src/extraction/`, so reading a prompt does not import LangChain. `CATALOG`, `get_text()`, `get_part()`, `catalog_source()`. |

### `src/extraction/` package (core engine)

Flat package, no sub-packages, one module per concern. Grouped by role:

- **Domain vocabulary** -- `fields.py` (`FIELD_KEYS`, 45 fields; `CSV_TO_SCHEMA`),
  `field_definitions.py` (field → display-name / source page / export group), `page_definitions.py`
  (five source-page names, four export groups), `canonical_mapping.py`
  (`build_canonical_field_entries()` for client-facing output).
- **Configuration** -- `config.py`: env-var snapshot, crop constants, pricing,
  `AREA_TO_FIELDS`/`UNRETRIED_FIELDS`.
- **Pipeline** -- `pipeline.py` (`ExtractionPipeline`), `vlm_client.py` (the single VLM call path,
  `call_vlm_with_retry()`, `estimate_cost_usd()`), `llm_factory.py` (`create_chat_model()`),
  `model_adapters.py` (one adapter per model family, `adapter_for()`),
  `schemas.py` (Pydantic models), `prompts.py` (constants resolved from `prompt_store`).
- **Support** -- `normalization.py` (`normalize_ndg()`, `classify_field()`, `pick_best()`,
  `dataset_mismatch_guard()`), `imaging.py` (`normalize_image()`, `crop_relative()`,
  `save_debug_crop()`).
- **Batch & reporting** -- `cli.py` (`BatchRunner`, `run_extraction_batch()`, `main()`),
  `evaluation.py` (`eval_outputs()`, `print_cost_summary()`, `load_ground_truth()`).
- `__init__.py` re-exports the public API for backward compatibility.

### `src/edge-agent/` package (live capture)

Flat modules plus two sub-packages: `ui/` (one module per PyQt6 tab, plus `main_window.py` and the
`overlay.py` capture border) and `workers/capture/` (`BaseCaptureWorker` with one subclass per
capture mode). `assets/templates/bper/` holds the page catalog (`prompts.json`) and the page prototypes
(`bper_page_prototypes.json`), no screenshot: the app loads the prototypes and never computes them
(ADR 0030). `tools/build_prototypes.py` builds them offline; a rebuild changes recognition and must
pass the slow tests of `test_page_classifier.py`.

The capture chain, in order: `bper_capture_worker.py` grabs → `frame_normalize.py` reframes →
`image_ops.py` preprocesses → `llm_router.py` / `page_classifier.py` identify the page →
`stability.py` gates it → `page_registry.py` names it → `local_extraction_client.py` queues it onto
`extraction_pool.py`. Results reach `ui/data_table_tab.py`, where `practice_consolidation.py` groups
frames by selected PEF number (legacy frames by normalized NDG), merging with `pick_best()` (subject rows per subject, ADR 0053), and `excel_export.py` writes the workbook
(two-level header, one row per practice).

Called out individually, because the filename alone does not tell you:

- `app_paths.py` -- every path in the app resolves through here, and it answers differently from
  source and from a PyInstaller bundle (`env_file()`, `templates_dir()`, `prompts_dir()`,
  `models_dir()`, `ocria_rec_dir()`, `lilt_dir()`, `det_model_path()`).
- `offline_extraction.py` -- local CPU `OfflineExtractionPipeline` implementing `ImageReader`:
  `PP-OCRv6_det_small.onnx` line boxes + LlamaIndex OCRia-nano-1 (`models/ocria-nano-rec/rec_latin.onnx`)
  + `models/lilt/` + `training.evaluation.decode_fields()` + PEF practice-number extraction and
  `validate_offline_models()` integrity gate (ADR 0041).
- `env_key.py` -- stdlib-only `.env` key helper (legacy utility, no longer called by the offline
  edge-agent bootstrap or `build_exe.bat`).
- `error_report.py` -- stdlib-only `install_excepthook()`: an exception that escapes a Qt slot is
  logged and shown. The recovery store also protects accepted work if the process terminates. Installed first thing in `main()`.
- `bootstrap.py` -- `run_preflight()` creates/loads the local `.env` and verifies offline model
  readiness (DINOv3, OCRia-nano, LiLT and `PP-OCRv6_det_small.onnx`), failing
  closed without network calls or API-key prompts. Must run *before* `ui.main_window` is
  imported (Constraint 3).
- `frame_normalize.py` -- reframes a full-monitor grab onto the app window (Constraint 13).
- `header_signature.py` -- OCR-free fingerprint of the practice identity strip, computed on the raw normalized frame: "same" keeps a capture context, "different" only refuses an attachment (ADR 0048).
- `page_classifier.py` -- the shipped prototypes record their `embedding_geometry()`; the app refuses
  prototypes of another geometry (changed ROI, resize, model or scoring rule) instead of silently
  mismatching them, and `tools/build_prototypes.py` must rebuild them.
- `config.py` -- `AgentConfig` reads `config.ini`, **not** env vars; enforces `router_mode = "ml"`
  and `resolve_llm_settings()` always returns `("", "", "")` (ADR 0041).
- `local_extraction_client.py` -- `ingest_frame()` enqueues and returns immediately; extraction runs
  on the daemon pool, not on the capture thread.
- `default_capture_worker.py` -- generic remote-upload mode is disabled (ADR 0041); emits an error
  and stops without making HTTP requests (Constraint 11).

### `src/training/` package (offline OCR + LiLT training and evaluation)

Offline package for building the token-classification dataset and training/evaluating LiLT.
The [HD emulator corpus](src/training/README.md) is the source of the current datasets,
calibration and held-out evaluation.

- `schema.py` -- reads `FIELD_KEYS` and `CSV_TO_SCHEMA` from `src/extraction/fields.py` via AST without
  importing the VLM runtime; maps the 45 fields onto 36 semantic roles plus `O`.
- `alignment.py` -- aligns reviewed field values to RapidOCR word boxes (`align_screen()`), orders
  multi-line table cells by local visual lines (`_order_cell_indices()`), and scopes unresolved
  field uncertainty boxes to their candidate region. It reads the kind of a page from its name
  (`elenco_dx`, `gestionefidi_tooltip`, ...).
- `dataset.py` -- reads the archive (`read_archive()`: refuses a changed image, an unknown role, screen or
  field, an outcome that disagrees with its value), turns page and variant into the name the aligner reads
  (`alignment_name()`), applies role supervision (`apply_supervision()`), audits practice/NDG/image isolation
  across splits (`audit_splits()`, refused outright) and seals the bundle (`build_dataset()`, `seal_dataset()`).
  The role of a practice in `pratiche.csv` is its split (ADR 0027): `addestramento` is `train`, `controllo` is
  `val`, `test` is `test`; the test practices are read only with `include_test` (an explicit opt-in; OCR on them is allowed, ADR 0035), and their values never choose or tune a model: they are measured once, on a frozen candidate.
  `INSTITUTIONAL_NDGS` lists the NDGs of institutions, today the Fondo di garanzia per la prima casa
  (`11153238`): it is a guarantor in a large share of the practices, so it is not an identity in any check
  (ADR 0024). A new institution goes in that list, without moving a practice.
- `model.py` -- normalizes word boxes to `0..1000`, builds 512-subword chunks without splitting the
  `FIDI` table block from its header (`encode_chunks()`), augments training copies with geometry and digit
  jitter (`_augment()`) and with other framings of the page, cropped or taller (`_reframe()`), because LiLT reads
  positions relative to the whole image and the training screens are nearly all framed alike. Trains
  `LiltForTokenClassification` selecting checkpoints on validation whole-field accuracy (`train_model()`,
  `score_predictions()`): the test stays out unless `final_test` asks for it. Runs CPU/GPU inference (`predict()`).
  `validate_reviewed_dataset()` accepts only a dataset of the archive's version whose manifest agrees with its
  examples and its content digest.
- `evaluation.py` -- reconstructs the 45 fields from predicted word roles (`decode_fields()`, which
  reads the FIDI cells of the topmost table row by column under the table header, ADR 0023 and 0026, reads
  the Soggetti table by column and keeps the Elenco roles in their columns, ADR 0028, and reads the header from
  the line `NDG: number - name`, ADR 0025) and
  reports strict whole-field accuracy, content availability, and word-level F1
  (`evaluate_predictions()`, `word_metrics()`); `evaluate_field_values()` scores field-level
  extractors (per screen `{"fields": ..., "abstained": [...]}`) with the same records, comparators
  and summaries, and both report `complete` when every screen has an outcome.
- `modal_train.py` -- bounded GPU entrypoint on Modal that writes an immutable run and downloads the
  CPU-loadable model (`cpu_model/`, or leaves it on the volume with `--no-download-weights`). `--final-test`
  reaches `train_model()`.
- `ocr_runner.py` -- resumable stage A OCR runs (`run_ocr()`, configurations `A0`..`A4`, CPU
  profiles `pc4`/`vdi2`) over the screens of the archive (`load_screens()`): per-screen results, `cache.json`
  only when every screen succeeded, model hashes in the manifest; `report()` builds the derived dataset and
  train/validation-only selection metrics (`ocr_selection_metrics()`). Runs in the separate `.venv-ocr`
  (`requirements-ocr.txt`); RapidOCR is imported only inside the engine factory, so the suite fakes the engine.
  `merge_runs()` joins complete runs over disjoint parts of the screen set into one complete run,
  refusing partial or edited shards, gaps, duplicates and mixed configurations or engine builds.
- `modal_ocr.py` -- reads stage A configurations on Modal CPU containers (4 cores, the
  `requirements-ocr.txt` pins and the local model files) as ordinary `run_ocr()` shards, merges
  them locally with `merge_runs()`, and runs an optional same-host cost panel. Sends the
  screenshots of the archive to Modal; the values stay local.

### Data files

| File | Purpose |
|---|---|
| `data/README.md` | Map of `data/dataset`: layout, naming, tables, outcomes and roles |
| `data/dataset/` | The clean practice archive (ADR 0032): `pratiche/<id>/<page>-<NN>.png` (240 in-scope screenshots of 33 practices), `valori.csv` (the corrected truth, 2,051 values by screen and field), `schermate.csv` (page, variant, SHA-256, size) and `pratiche.csv` (role: training, control, test). Built by `tools/build_dataset_archive.py`; read `data/README.md` |
| `tools/reference/` | `dati.csv` and `fotogrammi.json` of the reference practice (`screen 1..9`), read by the simulator and the page-catalog tests |
| `prompts/*.json` | LLM prompt catalog: one file per prompt, loaded at startup by `src/prompt_store.py` |
| `src/edge-agent/assets/templates/bper/prompts.json` | Page catalog (names, order, template, hints) for the router and `page_registry.py` -- not a prompt file |

### Documentation

| Path | Purpose |
|---|---|
| `docs/how-it-works.md` | The pipeline mechanics extracted from this file: multi-pass stages, three run modes, edge-agent capture flow. In English, like this file, because it is the same document split for size |
| `docs/` | Narrative codebase guide in Italian (start at `docs/INDEX.md`) |
| `docs/adr/` | Architecture Decision Records in Italian, one decision per file, numbered and immutable once accepted (start at `docs/adr/README.md`). A decision that changes behaviour gets an ADR *and* a test; the ADR explains why, the test keeps it true |
| `src/training/README.md` | Commands for capturing the HD emulator corpus, building datasets, and training and evaluating the models |
| `.tritech/` | Local tool state, ignored by git: the `codebase-map` plugin's map (`/codebase-map:analyze`) and the emulator's SQLite databases under `.tritech/local/`. Regenerate it, do not hand-edit. The former `.codebase-xray/` analyses were removed from the working tree and survive in git history (last at `fdf7dc4`) |

## Dependencies

Application dependencies are in the root `requirements.txt`. The offline RapidOCR environment uses the separate pins in `requirements-ocr.txt`. Model artifacts and provenance are described in `models/README.md`.

**Extraction pipeline:**
```
langchain-core          # LangChain core abstractions (BaseChatModel, messages)
langchain-openai        # LangChain OpenAI ChatModel
langchain-google-genai  # LangChain Gemini ChatModel (required if LLM_PROVIDER=gemini)
Pillow>=10.0.0          # Image processing (PIL)
pandas                  # CSV/data handling
python-dotenv           # .env loading before extraction imports (CLI, Tkinter and edge-agent)
openpyxl>=3.1.2         # Excel export (src/edge-agent/excel_export.py)
```

**Edge-agent (PyQt6 live capture):**
```
PyQt6>=6.5.0            # Desktop UI framework
mss>=9.0.0             # Fast screenshot capture
pyscreenshot>=3.1      # Screenshot fallback (Linux-only env marker)
imagehash>=4.3.0       # pHash for frame dedup
torch, torchvision, timm  # DINOv3 ViT-S/16 offline router (src/edge-agent/dinov3_router.py)
openai>=1.51.0         # SDK for the page router in `llm` mode; endpoint and model come from
                       # config.ini [llm], so it also talks to non-OpenAI providers
requests>=2.31.0       # Remote upload in DefaultCaptureWorker (generic mode only)
```

**Build tooling** (in `requirements.txt`, imported by no module):
```
pyinstaller>=6.10,<7    # portable package build only (build_exe.bat); the dist layout depends on the major
```

## Missing Infrastructure

Not yet implemented:
- Packaging metadata and dependency locking -- `pyproject.toml` configures pytest only; dependencies remain in `requirements.txt` with loose bounds
- Provider and GUI validation -- the suite covers core post-processing, field/retry vocabulary, NDG evaluation and the edge-agent contracts; real-provider accuracy and a live banking GUI session still require separate validation
- CI/CD -- no pipeline configured
- Docker -- no containerization

## Only drive D (the owner's absolute rule)

- Work only on drive D: the repository, scratch and temporary files, logs, caches, virtual environments,
  downloads, test and measurement outputs. Never create, build or leave a file on drive C.
- When a tool would write to C (its temporary directory, cache or state), point it at D first, for example
  with `TMP`/`TEMP` or the tool's own setting. A tool, plugin or workflow that can only write to C is not used
  for this project: say so to the owner instead.
- Files already put on C by work on this project are deleted, after looking at them. Credentials and
  configuration the owner set up there (for example Modal's) stay.
- This holds for every agent and every subagent, as the rule on compiling does.

## Nothing is compiled on this machine (the owner's absolute rule)

- Never compile, build, lint or run a test that needs a build on this machine: no `cargo`, `tauri`, `tsc`, `vite build`,
  bundler or compiler; no npm, batch or shell script that calls them (`npm run build`, `npm test` when it builds first,
  `npm run verify`); and no `npm install` or `npm ci` that runs a dependency's `prepare` script (a dependency taken from
  git compiles itself). `cargo fmt` stays allowed where a project already allows it.
- Everything is compiled, linted and tested by GitHub Actions: push to `develop` and read the run (`gh run watch`,
  `gh run view --log-failed`). A program needed here is taken from a release or a workflow artifact (`gh run download`),
  never built here.
- The one exception is an explicit request of the owner, in that very request, to build or test locally. An earlier
  approval, a plan, a skill or another agent's brief does not count. This holds for every agent and every subagent: a plan
  or a brief that says to build locally is wrong on that point; write the code and the tests, do not run them, and say they
  wait for CI.

## Markdown documentation

Do not add, run, or require automated checks of the repository's Markdown documentation, including its formatting, links, contents, and consistency with code. Review documentation changes by reading them. Test executable behavior, including Markdown input or output where the product supports it.
