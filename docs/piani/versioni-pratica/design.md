0. FACTS CHECKED AGAINST THE CODE (they constrain the design)
- `_replay_session_locked` does not exist. `exclude_reading` (local_extraction_client.py) accepts only rows in state unassigned or conflict, writes `review_exclusion/<job>/<seq>`, sets `_operator_excluded` and never rebuilds the engine. Consequence: excluding a session from a practice is a ledger event that consolidation reads. No engine rebuild is introduced anywhere.
- `excel_export.write_workbook(records, columns, path, notice=None)` returns None. It writes a temp file, fsyncs it and calls `os.replace`, which overwrites.
- `CaptureNavigation` reopen watermarks are per-session capture sequences (`_reopened_after[(key, page)] = last_submitted`). `WorkflowStateMachine.set_available` ignores mandatory steps, so only captures and reopens move mandatory coverage. Cross-session coverage is therefore a time-ordered fold over capture and reopen events. It is not a replay of union decisions into each session's machine.
- `WorkQueue` keeps finished rows that need no review in an LRU of RECENT_LIMIT=100, so the queue alone cannot be the durable source of a grab's outcome.
- `_unresolved[job][seq]` is None for unassigned and conflict rows. The owner of such a reading is `result["_capture_practice"]`.
- The recovery CLI runs before `SingleInstanceGuard`. However, `RecoveryStore` holds an exclusive `sessions.lock`, so the GUI and the CLI never own one store at the same time. While the store is open, the in-memory ledger is authoritative.
- Client `_write` raises OSError and sets `recovery_problem` on failure. It refuses in export_only mode. Existing tests monkeypatch `RecoveryStore.put` to simulate disk failure. Single-key writes therefore stay on `put`, and new failure tests patch `RecoveryStore.commit`.
- `engine.merge()` returns only the newly assigned `{seq: number}` and absorbs the row the flow yields, which may be deferred and is not necessarily the raw frame. `_Group.absorb(row, sequence)` compares `sequence > latest` with a None sentinel, so tuple orders work unchanged.
- `PracticeEngine.to_record` applies corrections only when `group.ndg` is known, and stores the extracted value in `original_value`. The data tab reads that value.

1. DECISIONS FIXED HERE (the spec or the code decides them)
- Ordinary export is "completo" only, one file per PEF practice: `pratica-<n>_v<N>.xlsx`, one data row, the same 45 columns and two-level header.
  - The GUI never proposes or writes a partial file. This supersedes ADR 0052 "l'operatore può procedere" and ADR 0055's GUI partial name, by reference.
  - A versioned partial export exists only through the emergency CLI (kind `parziale-emergenza`).
  - When the store is broken, the GUI offers only an unversioned "copia non registrata".
- The per-session export remains, unversioned and unchanged, only for rows without a PEF number (legacy NDG sessions). A session workbook of PEF rows would be a second unversioned copy of the same practice, contradicting ADR 0056.
- An identical re-export is allowed without confirmation and is recorded as "identica alla vM".
- There is no `expected_version` argument. Exports are single-flight (`WorkbookExport`) inside a single store owner.
- Operator name:
  - It is never prefilled and offers no completions. Spec F makes completions optional, and offering them would mean opening the store before the operator is known or keeping names in plaintext config.
  - Smoke mode (`EDGE_AGENT_SMOKE=1`, documented as "evita i dialoghi") uses the fixed operator "verifica automatica".
- Merge order across sessions:
  - Readings are absorbed session by session in ordinal order, and within each session in the engine's absorption order. `pick_best` keeps the current value on ties, so the older session wins ties.
  - stato and fase follow acquisition time `(captured_at or session start, ordinal, seq)`.
  - Subject rows follow ADR 0053 through the same `_Group`.
- Corrections:
  - The latest wins. Legacy `edits/<job>["pef:N"]` entries rank `(0, ordinal)`; ledger correction events rank `(1, at, index)`. A restore event removes the key.
  - Legacy corrections of a session excluded from N are dropped. Ledger corrections are kept, because they were made on the cross-session row.
- Blockers for N:
  - readings owned by N;
  - readings with an unknown owner in a session that holds N;
  - for a conflict reading, both the capture practice and the practice read on screen.
  - A reading owned by another practice does not block N.
- Excluding a session from a practice is append-only (irreversible) until the owner decides otherwise.
- Version numbers are never reused. Gaps from a failed write or a crash are explained in the Versioni sheet and in the history.
- All new timestamps come from one hybrid monotonic UTC clock: `max(now_utc, last + 1 µs)`. On recovery it observes every stored stamp. Format: `YYYY-MM-DDTHH:MM:SS.ffffff+00:00`.

2. DATA MODEL (encrypted RecoveryStore; payloads via `json_bytes`)
- `session/<job>`
  - New v2: `{"v":2,"ordinal":int,"started":UTC,"operator":str}` (the opening operator).
  - Legacy `[ordinal, naive local ISO]` is read as local time converted to UTC, with operator None. It is never rewritten.
- P1 pending header (session_frames):
  - optional 10th element `[captured_at UTC, operator|null]`;
  - when the 10th element is present and the stamp is absent, the stamp at index 8 is written as null;
  - legacy lengths 3, 4, 6, 7, 8 and 9 are still read.
- R1 result JSON: adds `_captured_at` and `_operator`, copied from P1 before R1 replaces it.
- `edits/<job>`: shape unchanged. New `pef:` corrections no longer go into the map; existing `pef:` entries are kept verbatim as legacy. Legacy NDG keys are unchanged. Drafts are unchanged.
- `navigation/<job>`: entries gain `at` (UTC) and `operator`. Old entries without them are read with `at` = session start.
- `review_exclusion/<job>/<seq>`: gains `operator`; `at` becomes a UTC clock stamp. The old local-aware ISO still parses.
- `export/<job>`: unchanged, legacy NDG rows only.
- New `practice/<number>/<index:06d>`, append-only, index from 000000.
  - Envelope: `{"v":1,"kind":str,"at":UTC,"operator":str|null,...}`.
  - kind `grab`: `{"g":int,"job","sequence","session":ordinal,"page":str|null,"captured_at":UTC|null,"legacy":bool}`. The envelope operator is the capturing operator, null for legacy.
  - kind `correction`: `{"job","field","old","new","restore":bool}`.
  - kind `export`:
    - `{"version","type":"completo"|"parziale-emergenza","file"}`;
    - `"fingerprint":"sha256:…"`, `"identical_to":int|null`, `"previous":int|null`;
    - `"changes":[[field,old,new]]`;
    - `"row":{field:value|null}` (the 45 values written), `"labels":{field:label}`;
    - `"sessions":[[job,ordinal,started]]`, `"grabs":[g…]`, `"blockers":[str…]`.
  - kind `outcome`: `{"version","status":"scritta"|"non riuscita","error":class name|null}`.
  - kind `session_excluded`: `{"job","reason"}`.
- Load-time validation fails closed: the client refuses to open, as it does today for unknown keys. The rules:
  - the number is digits only;
  - indices are contiguous from 0;
  - known v and kind;
  - g contiguous from 1 with a unique (job, seq);
  - export versions contiguous from 1;
  - at most one outcome per reserved version, and only after its export;
  - the job of every event is a recovered session.
  - A version without an outcome reads as "esito non registrato".
- Fingerprint: sha256 over the canonical JSON `[[schema_key,label,value_text|null], …]` in export column order. Version metadata is excluded, so identical means identical business data and labels.
- Coverage for new keys:
  - recovery parses `practice/`;
  - `RecoveryStore.commit` writes main, replica and witness in one transaction;
  - history snapshots copy the whole database;
  - the emergency export reads the ledger and also writes it.

3. RESPONSIBILITIES
- `recovery_store.py`:
  - `RecoveryStore.commit(changes: Mapping[str, bytes|None]) -> None`: one BEGIN IMMEDIATE across main and replica, one revision bump on main, replica and witness; an empty mapping is a no-op. `_write`, `put` and `delete` delegate to it.
  - `publish_new_file(temporary: Path, destination: Path) -> None`: a durable publish that never overwrites. On Windows it uses MoveFileExW with MOVEFILE_WRITE_THROUGH and without REPLACE_EXISTING; error 80 or 183 becomes FileExistsError. On POSIX it uses `os.link`, then unlink, then a directory fsync. Where links are unsupported it falls back to `O_CREAT|O_EXCL` plus copy, fsync and unlink of the temp file.
- `session_frames.py`: `CaptureOrigin(captured_at: str, operator: str|None)`; `pack_pending(..., origin: CaptureOrigin|None=None)`; `pending_origin(data: bytes) -> CaptureOrigin|None`. The 9-tuples returned by `pending_metadata` and `unpack_pending` are unchanged.
- New `operator_identity.py` (stdlib only):
  - `clean_operator_name(text: str) -> str`: NFC normalization; drops Cc/Cf characters; collapses and trims whitespace; 1–80 characters; at least one letter. Otherwise ValueError("Inserisci nome e cognome dell'operatore.").
  - `display_operator(name: str|None) -> str`; `NOT_RECORDED = "non registrato"`; `SMOKE_OPERATOR = "verifica automatica"`.
- New `practice_versions.py` (pure; imports `practice_consolidation` and `extraction.fields` only):
  - `UtcClock(now=…)` with `.stamp() -> str` and `.observe(stamp: str) -> None`.
  - `SessionRef(job, ordinal, started: datetime, operator)` with `.label` = "Sessione 3 · 11/12/2026 09:14" in local time.
  - The event dataclasses `GrabEvent`, `CorrectionEvent`, `ExportEvent`, `OutcomeEvent`, `SessionExcludedEvent`, plus `encode_event` and `decode_event`, and `ledger_key(number, index)`.
  - `PracticeLedger`:
    - `.load(number, entries: Mapping[int, bytes])`, which validates;
    - `.next_index()`, `.grab_number(job, seq) -> int|None`;
    - `.plan_grabs(...)`, `.plan_correction(...)`, `.plan_export(...)`, `.plan_outcome(...)`, `.plan_session_exclusion(...)`, each returning `Planned(changes: dict[str, bytes], events)` without mutating;
    - `.apply(planned)`, `.next_version()`, `.last_written(kind=None)`, `.excluded_sessions()`, `.correction_events()`.
  - `effective_corrections(legacy: Sequence[tuple[int, Mapping[str, str|None]]], events) -> dict[str, str|None]`.
  - `row_values(record) -> dict[str, str|None]`, `practice_fingerprint(columns, values) -> str`, `field_changes(previous_row, row) -> tuple[tuple[str, str|None, str|None], ...]`.
  - `practice_file_name(number, version|None, *, partial: bool, at: datetime|None=None) -> str`: `pratica-31_v3.xlsx`, `pratica-31_v3-PARZIALE.xlsx`, `pratica-31_non-registrata_20261211-160212-PARZIALE.xlsx`.
  - `PracticeExportStatus` (below), `PracticeHistory` with entry dataclasses, and `grab_outcome(...) -> str`.
  - `version_sheet(history, version, kind, operator) -> VersionSheet`, which pre-formats every Italian row.
  - The log-line formatters.
- `practice_consolidation.py`:
  - `_Group.absorb(result, sequence: int|tuple|None=None)` (annotation only).
  - New `consolidate_practice(number: str, readings: Sequence[tuple[tuple[str,int,int], dict]], corrections: Mapping[str, str|None]) -> PracticeRecord|None`: one `_Group`, absorbed in list order with the tuple as list-state rank, NDG refreshed after each absorb; corrections go through `to_record`.
  - `PracticeRecord` gains a trailing `excluded_reason: str|None = None`.
- `capture_navigation.py`:
  - `counts_as_view_capture(row) -> bool`, extracted from `_advance` with no behavior change: page present, no `_missing_required_fields`, no `_unresolved_view`.
  - `CaptureNavigation.mandatory_view_names() -> tuple[str, ...]`.
  - `ViewEvent(order: tuple[str,int,int,int], page: str, action: "capture"|"reopen")`, where order = `(stamp, ordinal, sequence, 0 for capture or 1 for reopen)`.
  - `missing_mandatory_views(required, events) -> tuple[str, ...]`: sort, then the latest event per page wins.
- `work_queue.py`: `WorkQueue.state_of(job, sequence) -> str|None`, backed by a dict that every transition updates and that is never evicted.
- `excel_export.py`:
  - `write_workbook(records, columns, path, notice=None, *, version: VersionSheet|None=None, overwrite: bool=True) -> None`.
  - `ExportNotice` gains `details: tuple[str, ...] = ()`, printed under the counters.
  - With `version`, it writes the "Versioni" sheet and the core properties.
  - With `overwrite=False`, it publishes through `publish_new_file`.
- `local_extraction_client.py`: the single writer of all keys; the grab numbering, cross-session rows, blockers, exports, migration and logs described below.
- UI modules: presentation only. They read client APIs (guarded with `getattr` where fake clients exist) and never compute merges.

4. CLIENT PUBLIC API (LocalExtractionClient)
- `__init__(parent=None, pipeline=None, *, recovery_dir=None, export_only=False, operator: str|None=None, clock: UtcClock|None=None)`. `operator` goes through `clean_operator_name`; property `operator -> str|None`. A non-None operator logs `[OPERATORE] Mario Rossi`.
- `session_label(job) -> str`: "Sessione N · dd/mm/yyyy HH:MM" in local time.
- `practice_numbers() -> tuple[str, ...]`: numeric order; practices with at least one attributed reading.
- `practice_sessions(number) -> tuple[PracticeSession, ...]`. `PracticeSession` holds `ref: SessionRef`, `ndg: str|None`, `readings: int`, `first_capture`, `last_capture: str|None` and `excluded_reason`.
- `practice_record(number) -> PracticeRecord|None`: the cached cross-session row.
- `practice_missing_views(number) -> tuple[str, ...]`: cached; thread-safe under `_lock`; called by the worker.
- `practice_export_status(number) -> PracticeExportStatus`, with fields:
  - `number`, `pending: int`, `unresolved: int`, `missing_views: tuple[str, ...]`;
  - `identity_conflict: tuple[tuple[str, tuple[SessionRef, ...]], ...]`;
  - `draft_sessions: tuple[SessionRef, ...]`, `store_problem: bool`, `catalog_missing: bool`;
  - `next_version: int`, `file_name: str`, `identical_to: int|None`, `exported: bool`;
  - property `complete`, and `blocker_lines() -> tuple[str, ...]`.
- `practice_history(number) -> PracticeHistory`.
- `exclude_practice_session(number, job, reason) -> int` (the number of sessions still contributing). The reason is cleaned and must not be empty.
- `export_practice(number, directory, *, emergency=False) -> PracticeExportReceipt`.
  - `PracticeExportReceipt(number, version: int|None, kind, path: Path, identical_to, outcome_recorded: bool)`.
  - Raises `PracticeExportBlocked(ExportPendingError)` carrying `.status`, FileExistsError, OSError, or the write error.
- `export_unregistered_copy(number, directory) -> Path`: only when `recovery_problem` is set.
- `unexported_practices() -> tuple[str, ...]`: the current fingerprint differs from the last "scritta" completo version, or there is none.
- Unchanged signatures with narrowed scope:
  - `export_workbook` and `export_workbook_with_status` write only rows without a PEF number. With none, they raise ValueError("La sessione contiene solo pratiche PEF: esportale con Esporta pratica.").
  - `unexported_jobs()` considers legacy rows only.
  - `export_status`, `export_coverage` and the session counters are unchanged.
- `get_practices(job)` returns the session's records with each PEF row replaced by the cross-session row. When the session is excluded from N, it shows the session's own row with `excluded_reason` set and no cross-session corrections. `practices_updated` is emitted for every session holding N whenever N changes.
- `set_correction` and `clear_correction` keep their signatures. For a `pef:N` key they write a ledger correction event, with `old` = the displayed value and `new` = the cleaned text, or for a restore `restore=true` with `new` = the extracted value. On a session excluded from N they raise ValueError("La Sessione X è esclusa dalla pratica N: le sue celle non sono modificabili.").
- `record_navigation_decision` and `exclude_reading` keep their signatures and add `at` and `operator`.

5. ATOMICITY AND ORDERING (always under `_writer`: plan, commit, apply in memory, log)
- Grab numbering, in `_publish_completed` after `engine.merge`:
  - Track `_absorbed[job][number]` = ordered `(seq, row)` and `_capture_owner[job][seq]`.
  - Attributed pairs are the absorbed rows, plus review rows (failed, timed_out, unassigned, conflict, incomplete) whose owner is known, minus the pairs already numbered.
  - Sort by (ordinal, seq), then `plan_grabs` and one `_write_many`.
  - On failure, the pairs stay in `_unnumbered` and are retried at the next publish or export.
  - export_only mode defers numbering to `export_practice`.
  - A slot re-attributed to M keeps its number in N, gets a new one in M, and shows "attribuita alla pratica M" in N.
- Correction: one `_write_many` holds the ledger event and, only if the draft matched, the rewritten `edits/<job>` with the draft cleared. Then apply, recompute the row and emit. A failure leaves the in-memory state unchanged.
- Session exclusion: one commit (event), apply, recompute row, status and coverage, emit.
- `export_practice`:
  1. Under `_writer`:
     - plan unnumbered grabs of N;
     - compute the status;
     - if not complete and not emergency, raise `PracticeExportBlocked` (nothing written);
     - compute the name for `next_version`; if `directory/name` exists, raise FileExistsError (nothing written);
     - snapshot the frozen record, row, labels, fingerprint, `identical_to`, `previous` (the last "scritta" of any kind), changes, sessions, grabs (g of included readings) and blockers;
     - `_write_many(grabs + export event)` as one commit. If that fails, an ordinary export raises OSError (no file, no number consumed); an emergency export falls back to the unregistered copy;
     - apply and log the reservation.
  2. Outside the lock: write the workbook from the snapshot (not recomputed) with `overwrite=False`.
  3. Under `_writer`: commit outcome "scritta", or "non riuscita" with the error class (then re-raise the write error); log it.
     - If the outcome commit fails after a good write, return `outcome_recorded=False`. The UI says the file exists but the outcome was not recorded.
     - A crash between steps leaves "esito non registrato".
- `_write_many(changes)` mirrors `_write`: closed, store None (in-memory only, for test clients) and `recovery_problem` checks. In export_only it allows only `practice/` keys. It calls `store.commit`, requests a history snapshot, and raises OSError after `_report_recovery_failure`.

6. COMPLETENESS (non-excluded sessions only)
- Blockers:
  - pending P1 slots of the practice (header `practice == N`, or None in a session holding N);
  - unresolved readings by the owner rule in §1;
  - mandatory views missing in the fold;
  - catalog missing while the installed workflow has steps;
  - identity conflict, meaning different non-null normalized engine NDGs across sessions;
  - a draft on `pef:N`;
  - `recovery_problem`.
- Fold:
  - required = `mandatory_view_names()` of the installed workflow, matched by page name with no process filter;
  - capture events = absorbed rows of N with `counts_as_view_capture`, ordered `(captured_at or session start, ordinal, seq, 0)`;
  - reopen events = navigation decisions with `ndg == "pef:N"` and `action == "reopen"`, ordered `(at or session start, ordinal, sequence, 1)`;
  - skip and restore never affect mandatory coverage (code rule). For one session the result equals `CaptureNavigation.mandatory_coverage`.
- Italian blocker lines:
  - "Letture in sospeso: 2. Attendi la fine dell'elaborazione."
  - "Letture da verificare: 1. Risolvile nella Coda di Cattura."
  - "Viste obbligatorie da acquisire: Gestione Fidi, Soggetti."
  - "NDG diversi per la stessa pratica: 123 (Sessione 1 · 09/12/2026 09:14), 456 (Sessione 2 · 10/12/2026 11:02). Escludi la sessione errata."
  - "Modifica non confermata nella Sessione 3 · 11/12/2026 09:14."
  - "Archivio di recupero non scrivibile: la versione non può essere registrata."
  - "Catalogo delle viste non disponibile: impossibile verificare le viste obbligatorie."
  - The riepilogo variant omits the NDG values.

7. MIGRATION (first live start on an existing store; idempotent)
- Recover all keys, validating `practice/`, and let the clock observe every stamp. Publish jobs in ordinal order.
- If the store had no `practice/` keys and there are attributed pairs: call `recovery_history.create_snapshot(store.primary_path, store.replica_directory)` once. On failure, log `[MIGRAZIONE] copia storica non riuscita` and continue.
- Number per job in ordinal order, one commit per job, seq order. Frames without an origin get `legacy=true` and operator null.
- Log `[MIGRAZIONE] 4 sessioni · 3 pratiche · 57 acquisizioni numerate`.
- Never rewritten:
  - sessions without an operator, which show "non registrato";
  - corrections without a timestamp, which stay in `edits` and fold as legacy;
  - legacy NDG sessions, which get no ledger and keep `export/<job>`.
- export_only never migrates in bulk. It numbers only the practice it exports, in the reservation commit.

8. WORKBOOK
- Sheets in order:
  1. "Dati Estratti": first and active, unchanged.
  2. "Stato export": only when partial or emergency; `ExportNotice.details` holds the extra blocker lines.
  3. "Versioni".
- Versioni sections. Each has a bold title, a header and rows, every cell inert text through `_set_text`:
  - "Versioni export": Versione | Data | Tipo | File | Esito | Identica a | Campi modificati | Operatore. It covers v1 to this version; this version's outcome reads "in scrittura".
  - "Campi modificati": Versione | Campo | Valore precedente | Nuovo valore.
  - "Acquisizioni incluse": Acquisizione | Data acquisizione | Sessione | Sequenza | Vista | Esito | Operatore.
  - "Correzioni dell'operatore": Data | Sessione | Campo | Valore precedente | Nuovo valore | Operatore.
  - "Sessioni": Sessione | Avvio | Operatore | Prima acquisizione | Ultima acquisizione | Stato.
- Dates are local with an offset, e.g. "11/12/2026 16:02 (UTC+01:00)". Missing data reads "non registrato".
- Core properties:
  - title "Pratica 31 · versione 3"; identifier "pef:31:v3";
  - version and revision "3"; subject "completo" or "parziale-emergenza";
  - creator "EdgeAgent"; lastModifiedBy = the operator;
  - description e.g. "Sessioni 1, 3 · acquisizioni dal 09/12/2026 09:14 all'11/12/2026 16:02";
  - keywords "PARZIALE" when partial.
- The legacy session workbook is unchanged: data only, or data plus Stato export.

9. UI (Italian strings)
- Startup order: theme → preflight → `apply_process_priority` → import `ui.main_window` → `ui.operator_dialog.ask_operator_name(activation_signal)` → `MainWindow(config, show_debug, operator=name)`.
  - Cancel prints "[OPERATORE] avvio annullato" and returns 0 before the store is opened.
  - The dialog also appears with `--tray` and `--autostart`.
  - During the dialog, `guard.activation_requested` raises the dialog.
- `OperatorDialog`:
  - title "EdgeAgent · Operatore"; label "Chi sta lavorando su questa postazione?";
  - placeholder "Nome e cognome"; buttons "Inizia" (disabled while the name is invalid) and "Esci";
  - hint under the field when invalid: "Inserisci nome e cognome (almeno una lettera, al massimo 80 caratteri).";
  - never prefilled, no completer.
- `StatusHeader.set_operator`: "Operatore: Mario Rossi" or "Operatore: non registrato". `MainWindow(..., *, operator=None)` raises ValueError if it must build its own client without an operator.
- Capture tab:
  - the session combo defaults to "Nuova sessione"; recovered sessions are listed with their date;
  - the export button reads "Esporta pratica 31" for the guide's verified practice (`WorkbookExport.start_practice`), and "Esporta Excel" for a legacy session.
- Guide card:
  - "Pratica 31 presente anche in Sessione 1 · 09/12/2026 09:14";
  - "Per l'export completo mancano: Gestione Fidi";
  - fed by worker state keys `other_sessions` and `practice_missing`, through `getattr`.
- Dati estratti:
  - "Esporta pratica 31" for a selected PEF row; "Esporta Excel" for legacy rows; "Storico versioni";
  - a practice summary such as "Pratica 31 · ultima versione v2 (11/12/2026 16:02) · modificata dopo l'export", "… · pronta per la v3" or "… · mancano 2 viste obbligatorie", plus "presente anche in Sessione 1 · …";
  - cells of an excluded session are read-only, with the tooltip "Sessione esclusa dalla pratica 31: <motivo>".
- `set_capture_job(job|None)` resets the explicit choice. Banner: "Stai consultando la Sessione 1 · 09/12/2026 09:14. La cattura in corso scrive nella Sessione 3 · 11/12/2026 09:14." with the button "Mostra la sessione di cattura".
- Storico versioni: `VersionHistoryDialog`, title "Storico versioni · Pratica 31", read-only tabs "Export", "Acquisizioni", "Correzioni", "Decisioni ed esclusioni", "Sessioni".
  - Grab outcomes: "inclusa", "da rivedere", "in elaborazione", "non riuscita", "esclusa dall'operatore", "sostituita", "attribuita alla pratica 42", "sessione esclusa".
  - Export outcomes: "scritta", "non riuscita", "esito non registrato".
  - "identica alla v2".
- `WorkbookExport.start_practice(owner, number, log)`:
  - wait for pending edits; read the status.
  - If blocked: a dialog "Pratica non completa", text "La pratica 31 non può essere esportata come completa:" plus the bullets. For an identity conflict there is one button per session, "Escludi Sessione 2 · 10/12/2026 11:02…", which opens a reason prompt titled "Motivo dell'esclusione" asking "Perché la Sessione 2 non appartiene alla pratica 31?". With a store problem: "Salva copia non registrata…".
  - Otherwise: `QFileDialog.getExistingDirectory` titled "Cartella per pratica-31_v3.xlsx".
  - Existing file: "Nella cartella esiste già pratica-31_v3.xlsx. Scegli un'altra cartella."
  - Success: "Pratica 31 esportata come versione 3: pratica-31_v3.xlsx." plus " Il contenuto è identico alla versione 2.".
  - Failure: "Esportazione della pratica 31 non riuscita. La versione 3 resta registrata come non riuscita.\n\n{dettaglio}".
  - Outcome not recorded: "File scritto, ma l'esito della versione 3 non è stato registrato."
  - `update_practice_controls(button, summary, number)`.
- Close warning: `leave_message` labels = ["Pratica 31", …] + legacy session labels.

10. EMERGENCY CLI
- Syntax: `--recovery-export CARTELLA_NUOVA --operatore "NOME COGNOME"`, in either order.
  - A missing or invalid name prints the usage plus "Indica l'operatore con --operatore \"Nome Cognome\"." and returns 2 before the destination is created.
  - Usage: "Uso: --recovery-snapshot | --recovery-restore COPIA CARTELLA_NUOVA | --recovery-export CARTELLA_NUOVA --operatore \"NOME COGNOME\"".
- `export_recovery(source, destination, *, operator)` writes one `pratica-N_vK-PARZIALE.xlsx` per practice: emergency kind, Stato export plus Versioni. It writes the unregistered copy when the store cannot be written. Legacy sessions still produce `sessione-NNN[-PARZIALE].xlsx`.
- riepilogo.txt gains:
  - "Operatore: Mario Rossi";
  - "Pratica 31 · versione 3 · pratica-31_v3-PARZIALE.xlsx", followed by the blocker lines without NDG;
  - "versione non registrata: archivio non scrivibile" where applicable.

11. LOG (edge-agent.log; operator, practice, versions, field keys and counts only; never a field value, reason or NDG)
- [OPERATORE] Mario Rossi
- [ACQUISIZIONE] pratica 31 g7 · Sessione 3 seq 12 · vista gestione_fidi · operatore Mario Rossi
- [VERSIONE] pratica 31 v3 riservata · completo · pratica-31_v3.xlsx · acquisizioni 9 · campi modificati: stato, importo_euro · operatore Mario Rossi
- [VERSIONE] pratica 31 v3 scritta | non riuscita (PermissionError)
- [CORREZIONE] pratica 31 · campo importo_euro · ripristino=no · operatore Mario Rossi
- [ESCLUSIONE] pratica 31 · Sessione 2 esclusa · operatore Mario Rossi
- [MIGRAZIONE] …

12. ADR OUTLINES (new files; accepted ADRs 0033, 0039, 0052 and 0055 are not edited; the index records the partial supersession)

ADR 0056 — "Export per pratica completo tra sessioni"
- Contesto: one practice spans several sessions; the per-session Excel gave partial copies; ADR 0052 let the operator force an export.
- Decisione:
  - one file per PEF number, `pratica-<n>_v<N>.xlsx`, one row and 45 columns;
  - consolidation across sessions: ordinal then absorption order, `pick_best`, subjects per ADR 0053, stato and fase by acquisition time;
  - corrections across sessions, latest wins, legacy ones by ordinal;
  - review exclusions honored; identity conflict blocks until a session is excluded with a reason;
  - completo refused while blockers remain (it supersedes "l'operatore può procedere" of ADR 0052 and the GUI partial name of ADR 0055);
  - emergency CLI per practice;
  - legacy NDG sessions keep the session export;
  - close warning per practice; "Nuova sessione" at startup; dated labels; cross-session index; capture-session banner.
- Conseguenze: no forced export from the GUI; the per-session guide still asks for views captured elsewhere, but the card shows what the complete export lacks.
- Test che la tengono vera: test_practice_export.py, test_practice_across_sessions.py, test_practice_coverage.py, test_workbook_export_coverage.py, test_recovery_export.py.

ADR 0057 — "Versioni di export e di acquisizione, con l'operatore registrato"
- Decisione:
  - append-only ledger `practice/<n>/<i>` in the encrypted store;
  - versions monotonic and never reused; reserve → write without overwrite → outcome; "esito non registrato" after a crash;
  - fingerprint of row plus labels; "identica alla vM"; Versioni sheet and document properties;
  - acquisitions g1… assigned at attribution and stable across restarts and re-attribution; an excluded reading keeps its number; legacy acquisitions numbered at migration;
  - monotonic UTC clock;
  - operator mandatory at every launch: never prefilled, cancel quits, recorded on grabs, corrections, decisions, exclusions, versions and sessions, shown in the header and the history; "non registrato" for legacy;
  - log without values; read-only Storico versioni;
  - `--operatore` mandatory in the emergency CLI.
- Conseguenze: store growth; fail-closed validation; the emergency CLI now writes to the store; an unregistered copy when the store is not writable.
- Test: test_practice_versions.py, test_grab_versions.py, test_operator_identity.py, test_operator_dialog.py, test_edge_agent_startup.py, test_excel_export.py.

13. DOCS TO UPDATE (reviewed by reading, no automated checks)
- `docs/adr/README.md`: index entries for 0056 and 0057; note that 0052 and 0055 are partially superseded.
- `docs/recupero-sessioni.md`: new keys, ledger, migration, emergency CLI with `--operatore`, unregistered copy.
- `docs/navigazione-edge.md`: cross-session line, missing views for the complete export, "Nuova sessione" default, banner.
- `docs/guida-pef.md` (around line 711, "Esporta Excel"): becomes "Esporta pratica", the operator at startup, Storico versioni, the conflict exclusion.
- `docs/how-it-works.md`: edge-agent flow with the operator dialog and the practice export.
- `AGENTS.md`:
  - Constraint 15: one row = one practice across sessions; ledger and versions; the operator.
  - The testing list gains the new test files.
  - The startup order gains the operator dialog.