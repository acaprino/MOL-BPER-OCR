# Hand-off notes from WP1-WP4 (implementer deviations, reviewer issues)

## WP1 store-and-frame-primitives (implementer report)

WP1 is in place and its tests pass. It changes only the four files the package owns. Nothing from an earlier package was in the working tree, so I built on the code as it was.

1. src/edge-agent/recovery_store.py
- New `RecoveryStore.commit(changes: Mapping[str, bytes | None]) -> None`. It seals every payload first. Then, in one BEGIN IMMEDIATE, it stores or deletes each key on main and replica and bumps the generation once on main, replica and witness.
- An empty mapping does nothing. Any failure raises RecoveryError and rolls back everything.
- `put` and `delete` now call `commit({key: payload})` and `commit({key: None})`. They are still separate methods, so existing tests can still monkeypatch `RecoveryStore.put`.
- New `publish_new_file(temporary, destination) -> None`, which never overwrites an existing file:
  - Windows: MoveFileExW with MOVEFILE_WRITE_THROUGH and no REPLACE_EXISTING. Errors 80 and 183 become FileExistsError.
  - POSIX: `os.link`, then unlink the temp file, then fsync the directory. An existing destination raises FileExistsError.
  - If links are unsupported (EPERM, ENOTSUP, EOPNOTSUPP, EXDEV), it falls back to an O_CREAT|O_EXCL copy with the temp file's mode, then fsync and unlink. If the copy fails, it removes the partial destination it created.
- The kernel32 MoveFileExW call and the directory fsync moved into `_move_on_windows(temporary, destination, flags)` and `_sync_directory(path)`. `_replace_durably` behaves as before. `recovery_history` still imports `_replace_durably` unchanged.

2. src/edge-agent/session_frames.py
- New `CaptureOrigin(captured_at: str, operator: str | None)`.
- `pack_pending(..., stamp=None, origin=None)` adds the origin as an optional 10th header element `[captured_at, operator]`. When an origin is given without a stamp, index 8 is written as null.
- `_read_header` accepts a 10-element header and still reads legacy lengths 3, 4, 6, 7, 8 and 9. It checks that captured_at is a string that parses as an ISO time with an offset, and that operator is a string or null. Otherwise it raises ValueError with an Italian message, like the module's other checks.
- New `pending_origin(data) -> CaptureOrigin | None`.
- `pending_metadata` and `unpack_pending` return the same 9-tuple as before. A malformed origin is refused by both, so recovery refuses it at load time.

Notes for WP4: a pending frame's origin is read only through `pending_origin(data)`. The 10-value unpacking of `unpack_pending` in `local_extraction_client` is unaffected.

### deviations
- test_commit_rolls_back_every_key_on_failure injects the failure while the second key is written to the replica, not while it is sealed as the design says. A real SQLite trigger in the replica aborts that insert, so no code is mocked. commit seals every payload before BEGIN IMMEDIATE, so a sealing failure would never touch the database. The trigger instead fails mid-transaction, after main holds both keys and the replica holds the first, which tests the actual rollback.
- RecoveryStore._write was removed rather than kept as a wrapper. Its body became commit(), and put and delete call commit directly. Nothing in src/ or tests/ referenced RecoveryStore._write; tests monkeypatch RecoveryStore.put only, and put still exists. The client's own LocalExtractionClient._write is a different method and is untouched.
- pack_pending checks the origin before writing it; the design required the check only when reading. A frame journaled with a time that has no offset would otherwise make recovery refuse the whole store at the next start, so the error now surfaces at capture time.
- The captured_at check accepts any ISO time with an offset, as the design says, not only +00:00. The operator check accepts any string or null, including an empty string, because clean_operator_name enforces non-blank names upstream.
- The no-link fallback also treats EOPNOTSUPP as 'links unsupported', next to EPERM, ENOTSUP and EXDEV. On Linux it equals ENOTSUP; on macOS the two differ. The fallback copy gets the temporary file's permission bits, matching what a hard link preserves.

### left_out
- The Windows branch of publish_new_file (MoveFileExW without REPLACE_EXISTING, errors 80 and 183 mapped to FileExistsError) is not exercised by any test. These tests run on Linux, here and on Modal.
- Callers of the new primitives belong to other packages: client _write_many, R1 _captured_at/_operator, migration and the ledger (WP2/WP4), and write_workbook(overwrite=False) using publish_new_file (WP3). None were touched.
- No docs or ADR changes; this package owns none.

### Review

I approve WP1. I found no blockers and nothing that must be fixed; there are three nits below.

**Tests run**
- The package tests pass: `tests/test_recovery_store.py` and `tests/test_session_frames.py`, 55 passed.
- The existing tests of the modules that import these files pass:
  - `test_session_recovery`, `test_recovery_history`, `test_recovery_export`, `test_portable_backup` and `test_local_extraction_client`: 96 passed.
  - `test_main_window`, `test_data_table_tab` and `test_edge_agent_startup`: 77 passed.

**The tests fail on the old code, for the right reason.** I ran the new tests against the HEAD versions of both source files, copied to the scratchpad. Both modules fail at import: `publish_new_file` and `CaptureOrigin` do not exist there.

**The tests catch real mistakes.** I made three deliberate defects in a scratch copy and each one turned the tests red:
- If the fallback copy is allowed to overwrite (`O_TRUNC` instead of `O_EXCL`), `test_copy_without_links_refuses_an_existing_destination` fails.
- If a capture time without a time zone is accepted, `test_malformed_origin_is_refused` and `test_a_naive_origin_is_not_journaled` fail.
- If a delete skips the replica, the existing test `test_acknowledged_generation_survives_abrupt_process_exit` fails.

**What the package was asked to do is done:**
- **Atomic commits.** `RecoveryStore.commit` seals every payload inside the try block. It then writes or deletes each key on both main and replica in a single BEGIN IMMEDIATE. The generation goes up once on main, replica and witness, and an empty mapping changes nothing. `put` and `delete` still exist and call `commit`, so existing tests that patch `RecoveryStore.put` keep working. The old `RecoveryStore._write` was removed; nothing referenced it.
- **No version overwritten.** `publish_new_file` never replaces an existing file:
  - On Windows it calls MoveFileExW with only MOVEFILE_WRITE_THROUGH.
  - On POSIX it uses a hard link, which fails with EEXIST if the name is taken. Where links are unsupported, it copies into a file created with O_CREAT|O_EXCL.
  - `_replace_durably` behaves as before. Its errors 80 and 183 already map to FileExistsError through `WinError`.
- **Operator recorded with each capture.** A pending frame header can now carry a 10th element `[captured_at, operator]`. When there is no workflow stamp, index 8 is written as null. Headers of every legacy length are still read. `pending_metadata` and `unpack_pending` still return the same 9 values.
- **Bad data refuses recovery.** Both readers refuse a malformed origin. The client's `_recover_sessions` calls `pending_metadata` on every pending frame, so a bad header stops the store from opening.

**The four deviations are sound:**
- The rollback test injects a failure with a real SQLite trigger in the replica instead of failing the sealing step. That is the stronger test, because sealing happens before the transaction starts.
- Removing `RecoveryStore._write` is safe.
- `pack_pending` also checks the origin when the frame is written. This only makes it stricter.
- EOPNOTSUPP is added to the "links unsupported" errors; it is harmless.

**Housekeeping:**
- Every new function has full type annotations, all strings are in Italian, and no line exceeds 120 characters.
- No module imports `extraction` (rule 3) and nothing touches the remote paths (rule 11).
- Only the four owned files changed, and no field values reach any log or error message.

- **nit** `src/edge-agent/session_frames.py`: `_checked_origin` accepts more than the app ever writes. It takes any ISO time with a time zone: a non-UTC offset such as +01:00, a trailing `Z`, or the compact form `20261211T150212+0100`. It also takes any operator string, including an empty or whitespace-only one. The design writes every new time in one UTC format (`YYYY-MM-DDTHH:MM:SS.ffffff+00:00`). It then sorts capture events and stato/fase readings by comparing these times as text, through ViewEvent.order = (stamp, ordinal, sequence, ...). A damaged or hand-edited frame with `+01:00` or `Z` would pass the load check but be sorted out of time order in WP4. A blank operator would show as an empty name instead of "non registrato". Suggested: Make the check strict. Parse the time and require `utcoffset() == timedelta(0)` and `captured_at == parsed.isoformat(timespec="microseconds")`. Require `operator is None or operator.strip() == operator != ""`, or `clean_operator_name(operator) == operator` once operator_identity.py exists. Alternatively, record in the hand-off to WP4 that events must be ordered by the parsed time, not by the text.
- **nit** `tests/test_recovery_store.py`: No test covers the Windows branch of `publish_new_file`, and that is the code the owner's PC runs; the suite runs on Linux on Modal. Two things there are unchecked: that the flags leave out MOVEFILE_REPLACE_EXISTING, and that errors 80 and 183 become FileExistsError. The planned "file already exists" handling for exports relies on both. Suggested: Add a test at the OS boundary only. Monkeypatch `ctypes.WinDLL` (with raising=False) with a fake kernel32 whose MoveFileExW records the flags and returns 0, and monkeypatch `ctypes.get_last_error` to return 183. Then call `recovery_store._move_on_windows(tmp, dest, recovery_store._MOVEFILE_WRITE_THROUGH)` and assert that it raises FileExistsError and that the recorded flags equal 0x8.
- **nit** `src/edge-agent/recovery_store.py`: On POSIX, `publish_new_file` can raise after the destination is already in place: `temporary.unlink()` runs after the hard link or copy has succeeded. The WP3/WP4 caller would then record the version as "non riuscita" while a complete file with that version's name exists. This is unlikely, since the agent just created the temporary file in a directory it can write to, but it is a mismatch between the history and the disk. Suggested: Remove the temporary with `missing_ok=True` and do not treat a cleanup failure as a failed publish. Alternatively, document that callers must check `destination.exists()` before recording the version as non riuscita.

## WP2 pure-practice-domain (implementer report)

I implemented the pure practice domain test-first, including lead decisions 1 and 2. All 150 package tests pass, and 535 pass together with the existing suites that use these modules. No commits.

New `operator_identity.py` (stdlib only):
- `clean_operator_name`: composed (NFC) form, control and format characters dropped, whitespace collapsed, 1–80 characters, at least one letter, otherwise `ValueError("Inserisci nome e cognome dell'operatore.")`.
- `display_operator`, `NOT_RECORDED`, `SMOKE_OPERATOR`, and a shared `clean_text`.

New `practice_versions.py` (pure):
- `UtcClock`: monotonic UTC stamps; `observe()` also accepts the old local-offset ISO times.
- `SessionRef` with the dated local label, and `PracticeSession`.
- Six event dataclasses (grab, correction, export, outcome, session_excluded, and the new session_readmitted from decision 2), with `encode_event`, `decode_event` (strict, fails closed), `ledger_key` and `parse_ledger_key`.
- `PracticeLedger`:
  - `load(number, entries, jobs=)` refuses index gaps, unknown kinds, wrong types, grab numbers out of order or duplicated, versions out of order, an outcome without its export, a second outcome, an NDG correction, an export naming an unnumbered grab, and events of unknown sessions.
  - `plan_*` methods return `Planned(number, start, events, changes)` without mutating; `apply` refuses a stale plan.
  - Queries: `next_version`, `grab_number`, `last_written(kind)`, `identical_version`, `excluded_sessions` (latest exclusion or readmission per session wins), `correction_events`, `copy`.
- `effective_corrections`: legacy entries rank by session ordinal, ledger events rank by time then index and beat all legacy ones; a restore removes the field.
- `row_values`, `practice_fingerprint` (sha256 of key, label and value in column order), `field_changes`, `practice_file_name`, `clean_reason`.
- `PracticeExportStatus` with `complete`, Italian `blocker_lines(identifiers=True|False)` and `info_lines()`. The info line for decision 1 reads "Viste dichiarate non disponibili: … (motivo registrato)".
- `grab_outcome` labels and `build_history` → `PracticeHistory`, including view decisions, reading exclusions and session exclusions or readmissions.
- `version_sheet` → `VersionSheet`: pre-formatted sections (Versioni export, Campi modificati, Acquisizioni incluse, Correzioni dell'operatore, Decisioni sulle viste, Sessioni) and `WorkbookProperties`.
- `history_sections` gives the five Storico versioni tabs, plus the log-line formatters.

`practice_consolidation.py`:
- `PracticeRecord` gains a trailing `excluded_reason=None`.
- The `_Group.absorb` rank type is widened to accept tuples.
- New `consolidate_practice(number, readings, corrections)`. A test checks that for one session it equals `PracticeEngine.records()`.

`capture_navigation.py`:
- `counts_as_view_capture` is extracted from `_advance` with identical behavior; I confirmed the characterization scenario's result on the unmodified code first.
- New `mandatory_view_names()`.
- New `ViewEvent(order, page, action, reason=None)` and the fold `missing_mandatory_views` / `declared_mandatory_views`:
  - capture and reopen supersede everything before them;
  - a skip covers a mandatory view only when it has a non-blank reason (decision 1);
  - a restore withdraws that declaration but keeps an earlier capture.

`work_queue.py`: `state_of(job, seq)` is backed by a dict that every transition updates and the 100-row limit never evicts.

### deviations
- version_sheet(history, version) takes no kind or operator arguments: both come from the reserved ExportEvent (kind = event.export_kind; lastModifiedBy = the event's operator).
- ExportEvent stores its type in the dataclass field `export_kind`; the stored JSON key is still "type". plan_export takes `kind=`.
- Decision 1 fold: ViewEvent gains `reason: str | None = None` and the actions "skip" and "restore" (order rank 1, like a reopen). A restore withdraws a declaration but keeps an earlier capture, instead of a literal 'latest event wins → missing'. This mirrors WorkflowStateMachine, where a restore on a completed step does nothing. Capture and reopen reset the view. Added declared_mandatory_views(required, events) to feed the info line.
- PracticeExportStatus gains declared_unavailable plus info_lines() (decision 1), and excluded_sessions: tuple[tuple[SessionRef, str], ...] so the blocked-export dialog can offer 'Riammetti Sessione N…' (decision 2). The NDG-free summary variant is blocker_lines(identifiers=False).
- Decision 2: new SessionReadmittedEvent (kind session_readmitted) and plan_session_readmission. load folds exclusions and readmissions latest-first and stays lenient about redundant events. Planning refuses no-op events: excluding an excluded session, or readmitting one that is not excluded.
- Added PracticeLedger.copy(). Plans never mutate, so a reservation that numbers grabs in the same commit must be planned on a copy with the grab plan applied. The client commits {**grabs.changes, **export.changes}, then applies both plans. Export grabs must refer to already numbered grabs, checked both at load and at planning.
- PracticeLedger.load takes a keyword `jobs=` (the recovered sessions) to enforce 'the job of every event is a recovered session'.
- identical_to and identical_version() only point at versions whose outcome is 'scritta'; previous is the last written version of any kind. Failed and unrecorded versions are never 'identica alla vM' targets.
- practice_versions also imports operator_identity (stdlib) and app_paths (the same sys.path bootstrap as excel_export), not only practice_consolidation and extraction.fields. PARTIAL_KEYWORD is duplicated from excel_export, which this module cannot import because it pulls in openpyxl.
- The grab column in the Versioni sheet and the history tabs is named 'Cattura' and shows sequence+1, matching the queue tab's 'Cattura N', instead of 'Sequenza'. The log line keeps the raw 'seq N' as in the design.
- The reservation log line adds ' · impronta sha256:<first 12 hex>' (spec D asks for the fingerprint in the log) and ' · identica alla vM' when applicable. No values, reasons or NDGs are logged.
- Extra public helpers, beyond the design list, for the client and UI packages: parse_ledger_key, parse_stamp, utc_text, local_text, format_local, clean_reason, history_sections (pre-formatted Storico versioni tabs), operator_log_line, MIGRATION_SNAPSHOT_FAILED, GrabSlot, ViewDecision, ReadingExclusion, and the entry types ExportEntry, GrabEntry, CorrectionEntry, DecisionEntry and SessionEntry.
- build_history signature: build_history(ledger, sessions: Sequence[PracticeSession], *, grab_outcomes={(job, seq): label}, view_decisions=[ViewDecision], reading_exclusions=[ReadingExclusion]). The client computes grab labels with grab_outcome(queue.state_of(...), number=, owner=, session_excluded=). A grab without a label reads 'non registrato'.
- VersionSheet sections may have no rows (rows == ()); WP3 decides how to render an empty section.
- WorkQueue.mark_assigned and mark_replaced update the durable state even when the row was already evicted, for example a 'browsing' list row attributed later.

### left_out
- Decision 1 is not reflected in the per-session navigation: WorkflowStateMachine.set_available (screen_workflow.py, outside this package) still ignores skips on mandatory steps. The per-session guide card and CaptureNavigation.mandatory_coverage keep listing a declared mandatory view as missing; only the cross-session fold counts it as covered. Recording a reason with a navigation decision (record_navigation_decision) and building ViewEvent and ViewDecision from navigation/<job> are WP4.
- Parsing the session/<job> record (v2 dict, or legacy [ordinal, naive local ISO] converted to UTC) is left to WP4. SessionRef only carries an aware datetime.
- Identity-conflict detection across sessions, blocker computation, grab numbering in _publish_completed, migration and every store write are client work (WP4). This package only provides the data types, plans and formatters.
- No ADR or documentation changes; they belong to WP6.

### Review

No blockers. The package meets its WP2 requirements and causes no regression in the code that uses these modules. I recommend two should-fix changes before WP4 builds on it.

Evidence:
- Package tests: 150 passed.
- Existing tests of the touched modules: 394 passed. These are test_practice_consolidation, test_selected_practice_flow, test_capture_navigation_ui, the three gherkin suites, test_queue_review, test_local_extraction_client, test_bper_capture_lifecycle, test_bper_capture_pack, test_session_recovery, test_data_table_tab, test_excel_export, test_workbook_export_coverage, test_recovery_export, test_main_window, test_capture_tab and test_practice_truth.
- The `_advance` refactor behaves exactly as before, because `_mark_seen` returns early when the page is empty. I ran the scenario of test_navigation_refactor_keeps_coverage against the HEAD version of capture_navigation.py and got the same result: ('Risultato ricerca - Colonne estese', 'Gestione Fidi e Garanzie', 'Note da Richiesta').
- Importing practice_versions or operator_identity loads only extraction.fields, extraction.normalization, extraction.field_definitions and extraction.page_definitions. No extraction.config, LangChain or openpyxl, so constraints 3 and 11 hold.
- Every function in the new and changed code is fully annotated. There are no unused imports.

Requirements checked:
- Version numbers are never reused.
- Load refuses gaps in indices and in grab and version numbers, an outcome without its export, a second outcome, an NDG correction, an export of an unnumbered grab, and an unknown session.
- Plans never change the ledger, and a stale plan is refused.
- Grab numbering is deterministic: (ordinal, sequence, job).
- Every event records its operator.
- Log lines carry no field values, reasons or NDGs.
- The Italian strings match the design. Decisions 1 and 2 are implemented as reported.
- Corrections, `consolidate_practice` and the stato/fase ordering behave as the spec asks.
- The new tests test behaviour and fail on the code before the change.

The implementer reported that decision 1 does not reach the per-session guide or `mandatory_coverage`: `WorkflowStateMachine.set_available` still ignores skips on mandatory views. It is handed to WP4. I accept that, provided the lead tracks it.

- **should_fix** `src/edge-agent/practice_versions.py`: Planning checks less than loading does. `_planned` only checks numbering and sequencing, while `decode_event` (used by `PracticeLedger.load`) also checks types and values. So the single writer can save an event that `load` refuses on the next start, and the design has the client refuse to open the whole recovery store in that case. I checked each of these: plan, apply, then load gives 'Registro delle versioni non valido':
- a GrabSlot with page '' (the client sets `result["_page_type"] = page_type` and handles an empty page itself, so this can really happen);
- a captured_at with no time zone;
- a session ordinal of 0;
- an operator of '';
- a correction value that is not text;
- an outcome error of '';
- a fingerprint without 'sha256:';
- a blank column label.
One bad input from WP4 would lock every session out until someone fixes it by hand. Suggested: Make planning as strict as loading. In `_planned`, run each event through `decode_event(encode_event(event))` before building `changes`, or call the same validators, so a bad event raises ValueError before anything is saved. Also turn a blank `GrabSlot.page` into None in `plan_grabs`. Add tests that write first: (a) a grab slot with page '' is saved as None, or refused, without saving anything; (b) a plan that `load` would refuse raises ValueError and its changes are never returned.
- **should_fix** `src/edge-agent/practice_versions.py`: Spec B asks the Versioni sheet to list the history up to this version with 'version, date, kind, changed fields, sessions'. `_EXPORT_HEADER` has no sessions column, and `version_sheet` and `history_sections` use it for 'Versioni export' and the Storico versioni 'Export' tab. So nothing shows which sessions each earlier version contained. The 'Sessioni' section lists every session of the practice with its current state, not per version. `ExportEntry.sessions` already holds the data. The gap comes from the design's header, not from the implementer. Suggested: The lead should decide. If accepted, add a 'Sessioni' column to the 'Versioni export' section and the 'Export' tab, filled from `entry.sessions` sorted by ordinal (for example 'Sessione 1 · 09/12/2026 09:14, Sessione 3 · 11/12/2026 09:14'). Add a test for it.
- **nit** `src/edge-agent/practice_versions.py`: `decode_event` promises ValueError for a wrong type, but it raises TypeError when a value cannot be hashed:
- 'kind' as a list (line 416);
- 'type' as a list (line 386);
- 'status' as a dict (line 401);
- 'field' as a list (line 381).
It also accepts `"v": true`, because True == 1. The client still fails closed, since `_recover_sessions` is wrapped in `except Exception`. But WP4 or the emergency CLI (WP6) may catch only ValueError. Suggested: Check `isinstance(value, str)` before each set or dict lookup, and require `type(payload.get("v")) is int`. Add one parametrized test that these payloads raise ValueError.
- **nit** `src/edge-agent/operator_identity.py`: `clean_text` applies NFC before removing control and format characters, so the result may not be NFC. For example, clean_operator_name('Nicolo‍̀ Bianchi') returns a decomposed 'ò': `unicodedata.is_normalized('NFC', name)` is False and it differs from clean_operator_name('Nicolò Bianchi'). The design says to normalize names to NFC. Suggested: Remove the control and format characters first, then apply NFC to the result. Add a test with a zero-width joiner between the base letter and the combining accent.
- **nit** `src/edge-agent/practice_versions.py`: `history_sections` takes column labels only from export events. A practice with corrections but no export yet shows raw keys such as 'importo_euro' in the Italian 'Correzioni' tab instead of the column label. Suggested: Let `history_sections` accept the current column labels (for example from `build_columns(client labels)`) and use them before the labels of each export.
- **nit** `src/edge-agent/practice_versions.py`: `_description` always writes the plural 'Sessioni', so a practice from one session gets the document description 'Sessioni 1 · …' instead of 'Sessione 1 · …'. Suggested: Write 'Sessione' when `entry.sessions` holds exactly one session.

## WP2 pure-practice-domain (implementer report)

Both review findings were real, and I fixed both test-first in src/edge-agent/practice_versions.py. No commits.

Finding 1 (planning checked less than loading): real.
- Evidence: a scratch script planned, applied and then reloaded each input. Every input the reviewer listed was saved by a plan and then refused by load with 'Registro delle versioni non valido'. Also refused at load: a negative capture sequence, an event time without a time zone, a blank file name, a blank blocker, an unknown field in the row, and a blank session id. A value that cannot be stored as JSON raised TypeError instead of ValueError.
- Fix: before building the changes, PracticeLedger._planned now stores each event and reads it back with the same decode_event that load uses (new helper _stored). A plan that load would refuse now raises ValueError and returns no changes. The storage TypeError becomes ValueError. Planned.events holds the events as read back, so the in-memory ledger after apply equals the ledger reloaded after a restart.
- Blank view and operator: plan_grabs now saves a blank page or a blank operator as None ('non registrato') instead of refusing them (new helper _recorded). Refusing would leave that reading unnumbered forever and block its practice's export. Both blanks really occur: the client sets _page_type to '' for an unrecognized page, and session_frames._checked_origin accepts an empty operator.
- Remaining gap: the one load-time check that planning cannot repeat is 'event of an unknown session' (the jobs= argument), because the ledger does not know the store's sessions. WP4 must commit session/<job> before, or in the same commit as, that job's first ledger event. WP4 must also treat a ValueError from planning as 'nothing written'.

Finding 2 (the Versioni sheet had no sessions per version): real.
- Spec B (owner) asks for 'version, date, kind, changed fields, sessions'. The design's _EXPORT_HEADER left out sessions.
- Fix: added a 'Sessioni' column between 'Campi modificati' and 'Operatore'. It appears both in the 'Versioni export' section of version_sheet and in the 'Export' tab of history_sections. It is filled from each version's own ExportEntry.sessions in ordinal order, for example 'Sessione 1 · 09/12/2026 09:14, Sessione 2 · 10/12/2026 11:02'.
- Rows now have 9 cells. Nothing in src reads them yet. WP3 and WP5 should take column names from SheetSection.header rather than count positions.

Tests: 15 new cases. All failed for the expected reason before the fix and pass after it.
- Load refused the blank view or operator.
- Planning raised nothing, or raised TypeError for the non-JSON value.
- header.index('Sessioni') raised ValueError because the column did not exist.

### deviations
- The Versioni export section and the Storico versioni Export tab have a 'Sessioni' column (between 'Campi modificati' and 'Operatore') that the design's §8 header leaves out. Spec B requires it. The rows now have 9 cells instead of 8.
- plan_grabs saves a blank GrabSlot.page or GrabSlot.operator as None instead of refusing it. These values are copied from stored frames, where '' really occurs, and refusing would leave the reading permanently unnumbered and block its practice's export.
- Planned.events now holds the events as decoded from their stored bytes (equal to the inputs for any valid event), so the in-memory ledger after apply matches the reloaded one.

### left_out
- Planning cannot repeat load's 'event of an unknown session' check (jobs=), because the ledger does not know the store's sessions. WP4 must commit session/<job> before, or with, the first ledger event of that job.
- WP4 must treat a ValueError raised by any plan_* call as 'nothing written'. For an outcome planned after a successful write, that means returning outcome_recorded=False.
- WP3 and WP5 should render SheetSection.header and rows generically, by column name, because the Versioni export and Export rows gained a column.

### existing_tests_changed
- tests/test_practice_versions.py: the _reserve helper gained an optional keyword sessions=(SESSION_1,), whose default keeps the old behaviour, so the new session-column tests can reserve a version with two sessions. Added imports Callable, Any and Planned. No existing assertion changed.

## WP3 versioned-workbook (implementer report)

WP3 is done. `write_workbook` in /home/user/MOL-BPER-OCR/src/edge-agent/excel_export.py now has the signature `write_workbook(records, columns, path, notice=None, *, version: Optional[VersionSheet]=None, overwrite: bool=True) -> None`. I touched only my two files; nothing was committed.

**Sheets.** "Dati Estratti" stays first, active and unchanged. "Stato export" follows when the notice is partial or the version is partial (an emergency version, whose properties carry the PARZIALE keyword). "Versioni" comes last when a version is passed.

**Versioni sheet.** The writer writes whatever sections the `VersionSheet` holds. Each section gets a bold title row, a filled and bordered header row, then its rows. Every cell goes through `_set_text`, so it is stored as inert text. A blank row separates sections, and column widths stay within the existing 12–46 range.

**Document properties.** A version sets title, identifier, version, revision, subject, creator, lastModifiedBy, description and keywords from `VersionSheet.properties`.

**ExportNotice.** It gains `details: tuple[str, ...] = ()`, printed as extra lines under the counters with a blank row before the missing-views table. It also gains `unregistered: bool = False` for Decision 4. `partial` is now true when details are present or the copy is unregistered.

**Unregistered copy (Decision 4).** Its "Stato export" title reads "Excel PARZIALE / NON REGISTRATA". A second line says the recovery archive was not writable, so the file has no version and does not appear in the practice history. Keywords stay "PARZIALE".

**No overwrite.** With `overwrite=False` the staged temporary file is published with `recovery_store.publish_new_file`. If the destination already exists the call raises FileExistsError, the existing file is untouched and no temporary file is left behind. With `True` it uses `os.replace` as before.

**Legacy calls.** A call without the new arguments writes the same content as before: same sheets, same "Stato export" layout, no new properties. The files are not byte-identical, because openpyxl stamps creation and modification times.

**Decision 1.** No code change was needed in WP3: WP2's `version_sheet()` already adds the "Decisioni sulle viste" section (Data | Sessione | Vista | Decisione | Motivo | Operatore). A new test checks that this section and its rows actually reach the file.

**How WP4 should call it:**
- **Ordinary export:** `write_workbook([record], build_columns(labels), path, None, version=version_sheet(history, N), overwrite=False)`.
- **Emergency export:** same call, plus `ExportNotice(pending, unresolved, ((number, views),), details=blocker_lines)`. "Stato export" appears even if every count is zero.
- **Unregistered copy:** `write_workbook(records, columns, path, ExportNotice(..., unregistered=True), overwrite=False)`.

**Tests.** The tests use the real ledger, `build_history` and `version_sheet`, with no mocks. I watched the 15 new tests fail first because the new arguments did not exist yet, then pass after the change. The two legacy tests passed before and after, as intended. The package's file gives 39 passed. The neighbouring files that use `excel_export` or `recovery_store` (test_practice_versions, test_selected_practice_flow, test_local_extraction_client, test_workbook_export_coverage, test_recovery_export, test_data_table_tab, test_recovery_store) give 317 passed together with the package's file.

### deviations
- The real code is `version_sheet(history, version)`, without the `kind` and `operator` arguments the design lists; I used it as it is. Kind and operator come from the export entry.
- Decision 1 needed no change in WP3: WP2's VersionSheet already carries the 'Decisioni sulle viste' section (Data | Sessione | Vista | Decisione | Motivo | Operatore). The writer writes every section it receives, and a test confirms the rows reach the file.
- 'Stato export' is also written when the version itself is partial (an emergency version, detected by properties.keywords == 'PARZIALE'), even without a partial notice. This follows design section 8 ('only when partial or emergency') and section 10 ('Stato export plus Versioni'), not the narrower WP3 work text. A file whose properties say PARZIALE therefore always has the red sheet.
- For Decision 4, ExportNotice gains `unregistered: bool = False`, which the design does not list. It makes the notice partial, titles the sheet 'Excel PARZIALE / NON REGISTRATA' and adds an Italian explanation line. Keywords stay 'PARZIALE', so existing `'PARZIALE' in keywords` checks still hold.
- Notice details are plain lines in column A between the counters and the missing-views table, with blank rows around them. Without details or the unregistered flag, the legacy row layout is unchanged (counters at rows 4–5, table header at row 7).
- Empty Versioni sections show only their title and header, with no 'Nessuna' row: Italian agreement would vary by section (for example 'Campi modificati').

### left_out
- Making the export client call the new parameters (`version=`, `overwrite=False`, `details`, `unregistered`) is WP4's job; local_extraction_client.py is untouched.
- 'NON REGISTRATA' is not added to the document keywords: Decision 4 asks only for the Stato export sheet, and the file name already says non-registrata.

### Review

WP3 can be approved: I found no blockers and no regressions, only two nits. The diff touches only `src/edge-agent/excel_export.py` and `tests/test_excel_export.py`, and it meets everything the package owns:
- **`write_workbook` signature:** `write_workbook(records, columns, path, notice=None, *, version=None, overwrite=True)`.
- **Sheet order:** "Dati Estratti" stays first and active, "Stato export" appears only when the notice is partial or the version is an emergency one, and "Versioni" comes last.
- **Inert text:** every Versioni cell goes through `_set_text` (data_type "s"), so `=1+1` and `-1.200,00` are kept as text.
- **Document properties:** they come from WP2's `WorkbookProperties`.
- **`ExportNotice`:** the new `details` and `unregistered` fields are appended after the old ones, so the positional call in `local_extraction_client.py:1027` still works. The legacy "Stato export" layout is unchanged (counters at rows 4–5, table header at row 7).
- **No overwrite:** `overwrite=False` publishes through `recovery_store.publish_new_file`. On an existing file it raises FileExistsError and leaves no temporary file.
- **Decision 1:** the "Decisioni sulle viste" section reaches the file.
- **Decision 4:** the unregistered copy's sheet is titled "Excel PARZIALE / NON REGISTRATA", with an Italian explanation line.
- **No logging:** the writer logs nothing, so no values reach the log.

The new imports (`practice_versions`, `recovery_store`) create no cycle. They add no extraction or LangChain import before preflight (constraints 3 and 11), and PyInstaller finds them through the spec's `pathex`.

Checks I ran:
- I ran the new tests against the HEAD version of `excel_export.py` in a scratch copy. 15 fail because the new arguments do not exist yet (TypeError on `version`, `overwrite`, `details`, `unregistered`). The two legacy guards pass, as the implementer reported.
- With the change in place, `tests/test_excel_export.py` gives 39 passed.
- The neighbouring files (test_practice_versions, test_selected_practice_flow, test_local_extraction_client, test_workbook_export_coverage, test_recovery_export, test_data_table_tab, test_recovery_store) give 317 passed together with the package file.
- test_main_window, test_capture_tab, test_practice_across_sessions, test_practice_coverage and test_operator_identity give 87 passed.
- I wrote and inspected a real emergency workbook. Section layout, blank separators, empty-cell positions and data types are correct.

The implementer's deviations are reasonable and match the design and the decisions: `version_sheet(history, version)` without `kind`/`operator`; an emergency version always gets "Stato export"; the `unregistered` flag; empty sections show only their title and header.

- **nit** `src/edge-agent/excel_export.py`: `partial_version` compares `version.properties.keywords` with excel_export's own `PARTIAL_KEYWORD` literal. `practice_versions.py:50` defines the same literal separately, and its comment says that module cannot import excel_export. The reverse import already exists (excel_export imports `VersionSheet`), so the duplicate breaks AGENTS.md principle 5 (single source of truth). If the two literals ever diverge, the writer silently stops detecting emergency versions. One test, `test_emergency_version_without_gaps_still_has_status_sheet`, would catch it. Suggested: Import `PARTIAL_KEYWORD` from `practice_versions` and drop the local copy (keep re-exporting the name for existing users). Or test `version.properties.subject != KIND_COMPLETE`.
- **nit** `src/edge-agent/excel_export.py`: This is in the hand-off guidance, not in the code. The report tells WP4 to make the emergency call as `ExportNotice(pending, unresolved, ((number, views),), details=blocker_lines)`. `PracticeExportStatus.blocker_lines()` already contains "Letture in sospeso: N. Attendi la fine dell'elaborazione.", "Letture da verificare: N. Risolvile nella Coda di Cattura." and "Viste obbligatorie da acquisire: …". With that call, "Stato export" would print each gap twice: once in the counters or the missing-views table, once as a detail line. It would also put GUI instructions into the delivered file. If WP4 passes only details and no `missing_views`, the table says "Nessuna" right under a line listing missing views. The design defines `details` as the *extra* blocker lines. Suggested: Tell WP4 to pass in `details` only the lines the counters and the table do not cover: catalog missing, identity conflict without NDG, unconfirmed drafts, store problem. Pending, unresolved and missing views go in the structured fields. Optionally, state in the `details` comment that they must not repeat the counters or the views.

## WP4 client-facade (implementer report)

LocalExtractionClient is now the facade for versioned, cross-session PEF practice exports (ADR 0056/0057), built on the WP1-WP3 modules.

Constructor and sessions:
- New `operator` and `clock` arguments. A blank operator raises ValueError. The operator is cleaned and logged once as [OPERATORE].
- Session records are v2 (`{"v":2, ordinal, started UTC, operator}`). Legacy `[ordinal, local iso]` records still load, with operator "non registrato".
- `session_label` reads "Sessione N · dd/mm/yyyy HH:MM".
- Every capture carries a `CaptureOrigin` (`_captured_at`, `_operator`), and pending pixels persist it.

Cross-session state:
- Readings absorbed per practice and per session; slot owners; in-flight practice per slot.
- `get_practices` shows the cross-session row. An excluded session shows its own row with `excluded_reason`.

Grab numbering:
- After each publish, grab numbers are written to `practice/<n>/<index>` as plan → one commit → apply → [ACQUISIZIONE] log.
- On first run over an old store, one verified history snapshot is taken first, and the ledger is migrated by ordinal with a [MIGRAZIONE] summary line.
- In export_only mode only the exported practice gets numbered.

New public API:
- `practice_numbers`, `practice_sessions`, `practice_record`, `practice_missing_views`, `practice_export_status`, `practice_history`, `unexported_practices`.
- `exclude_practice_session`, `readmit_practice_session` (lead decision 2: `session_readmitted` event plus a [RIAMMISSIONE] line without the reason).
- `export_practice(number, dir, emergency=False)`:
  - reserves the version (grabs plus export event in one commit), writes the file with `overwrite=False`, then records the outcome "scritta" or "non riuscita" with the error class;
  - a crash in between reads "esito non registrato";
  - an existing file is refused before reserving;
  - the complete export raises `PracticeExportBlocked(status)` while any blocker remains;
  - the emergency export writes a versioned -PARZIALE file with the blocker lines inside. If the store cannot record it, it writes an unregistered copy (version None).
- `export_unregistered_copy` (only when `recovery_problem` is set). Returns `PracticeExportReceipt`.

Blockers and coverage:
- Blockers fold across all contributing sessions: pending and unresolved readings (owned by the practice, or with no known practice in a session that holds it), missing mandatory views (WP2 fold), drafts, NDG identity conflicts, store problem, missing catalog.
- `record_navigation_decision(..., reason=)` refuses a "Vista non disponibile" on a mandatory view without a reason, and stores at/operator/reason (lead decision 1).
- Declared-unavailable views appear in `PracticeExportStatus.declared_unavailable` / `info_lines` (lead decision 4).

Corrections:
- Corrections of `pef:` rows (`set_correction`/`clear_correction`) become ledger correction events, committed in the same commit as the cleared draft. The latest one wins across sessions; a restore shows the extracted value.
- Cells of an excluded session are refused.

Legacy NDG sessions:
- They keep the unversioned per-session workbook (lead decision 3).
- The session workbook export refuses a session holding only PEF practices with ValueError("La sessione contiene solo pratiche PEF: esportale con Esporta pratica."). `unexported_jobs` and `export_status.outdated` look only at legacy rows.

Logs never carry field values, reasons or NDGs; a test checks this.

### deviations
- Process: the tests were written together with the code, and the red run was recorded afterwards against HEAD's client (see fail_before), not before implementing.
- version_sheet(history, version) has the WP2 signature, not the design's (history, version, kind, operator); the client passes the history built under the lock.
- _publish_completed now returns the tuple of sessions to announce (this one plus the other holders of the practices it touched, by ordinal) instead of a bool, so practices_updated is emitted for every session holding a touched practice.
- Grab numbering commits after the results are published, under the writer lock, before practices_updated is emitted. A reader polling get_results can see a reading a moment before its g. The test helpers therefore wait for practices_updated (DirectConnection) rather than polling results; export_practice numbers any outstanding slots in its own reservation, so exports are never affected.
- Re-attributing an already numbered reading to another practice cannot happen in the live flow (_attachable_pending requires _capture_practice in (None, number)). test_reattributed_reading_keeps_old_number therefore builds the ledger an older build would have left (a grab of 31 on a slot now owned by 42).
- A reading under review with no known practice (an unverified note after a list view) blocks every practice its session holds; one captured for a known practice blocks only that practice. Both rules are covered by tests; the design did not separate these two cases.
- record_navigation_decision also emits practices_updated for the sessions holding the practice, because a decision changes cross-session completeness.
- export_status().outdated and unexported_jobs() consider only legacy NDG rows; PEF rows are tracked by unexported_practices().
- The log line of an unregistered emergency copy is formatted inline ('[VERSIONE] pratica N copia non registrata · <file>'), because practice_versions has no formatter for it. It carries only the number and the file name.
- The capture-review Gherkin scenario gained a step to capture the other mandatory views, because the per-practice complete export requires all five.

### left_out
- UI (WP5): ui/workbook_export.py still calls export_workbook_with_status on PEF sessions. Two tests in tests/test_workbook_export_coverage.py hang on an unpatched QMessageBox.critical and one fails; they need the per-practice export dialog, the readmission UI and the mandatory-skip reason prompt.
- Offline recovery export (WP6): recovery_export.py still calls export_workbook on PEF sessions; 2 tests in tests/test_recovery_export.py fail with the 'solo pratiche PEF' ValueError.
- Docs and ADR text (ADR 0056/0057, docs/recupero-sessioni.md, AGENTS.md wording on export_workbook as the single export path) belong to the docs package and were not edited.
- The full suite was not run, because other packages were being edited concurrently; only the owned files and the client-dependent files were run.

### existing_tests_changed
- tests/test_local_extraction_client.py::test_session_labels_number_sessions_in_order_of_their_first_frame and ::test_a_start_without_frames_does_not_consume_a_session_number: the label regex is now r"Sessione 1 · \d\d/\d\d/\d{4} \d\d:\d\d", because the label now carries the date (SessionRef.label, ADR 0057).
- tests/test_local_extraction_client.py::test_complete_export_recovers_after_a_verified_retry_of_the_same_view: rewritten for export_practice. The installed catalog's five mandatory views are read with their required fields; a timed-out note blocks with PracticeExportBlocked (unresolved == 1); the verified retry then writes pratica-31_v1.xlsx with the recovered note, and 31 leaves unexported_practices. The old version exported a PEF-only session workbook, which lead decision 3 now refuses. Same behaviour, new export path; no assertion was loosened.
- tests/test_session_recovery.py::test_replay_keeps_late_results_with_the_selected_practice: the final offline export_workbook('p1') == 2 is now export_practice(n, emergency=True) for 31 and 42, asserting pratica-31_v1-PARZIALE.xlsx and pratica-42_v1-PARZIALE.xlsx. Their pages are not catalog views, so only the emergency export applies.
- tests/features/practice_capture_review.feature and tests/test_practice_capture_review_gherkin.py: the scenario 'Dopo il riavvio l'Excel ordinario contiene la nota verificata' is renamed '... l'Excel della pratica ...'. It gains the step 'E ha acquisito le altre viste obbligatorie della pratica' (Gestione Fidi, Risultato ricerca, Colonne estese; the reader was extended at the OCR boundary, and lists with pixel 0 still read as browsing). Its final step exports pratica-10031_v1.xlsx through export_practice. The two ExportPendingError checks on export_workbook_with_status are now PracticeExportBlocked on export_practice, and also assert that status.unresolved == 1.
