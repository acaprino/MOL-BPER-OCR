# Spec: per-practice complete export, versioning of exports and OCR grabs (owner request 2026-12-11)

Owner's words (Italian): "ogni pratica deve essere esportata come export di un unico excel completo";
"ogni export deve avere l'export version"; "in modo che sia possibile intra-versionare gli export o i grab
delle pratiche tramite OCR, con log e history version e versioning interno". He also approved points 1-4 below.

Scope: the PyQt edge-agent (src/edge-agent), offline, encrypted recovery store (ADR 0039). Not the CLI/Tkinter batch.

## A. One complete Excel per practice, consolidated across sessions
- The ordinary export unit becomes the PEF practice (pef:<number>), not the session. One .xlsx per practice,
  proposed name `pratica-<number>_v<N>.xlsx` (sanitized), one data row (same 45 columns, two-level header,
  same cell typing rules, constraint 15).
- The row consolidates every session (job) of the store in which readings were attributed to that practice,
  with the existing merge rules (pick_best; subject rows per subject, ADR 0053; verified list readings of
  stato/fase follow acquisition order, across sessions by capture time / session order). Review exclusions
  (job, seq) stay honored. Legacy NDG-keyed sessions are out of the per-practice export (state how they are
  still exportable, e.g. per session as today).
- Operator corrections: a correction made for pef:N in any session applies to the practice everywhere; when two
  sessions hold different corrections for the same field, the most recent wins (corrections need a timestamp;
  legacy corrections without one are ordered by session ordinal). Drafts stay per editor as today.
- Identity across sessions: the same PEF number read with a different NDG in another session is an identity
  conflict: the practice cannot be exported until resolved (reuse the existing conflict/review path, e.g. exclude
  the reading with a reason).
- "Completo": the ordinary export of a practice is refused (with an Italian message listing what is missing)
  while the practice has pending/in-flight or to-be-verified readings in any session, or a mandatory view that
  is neither captured nor declared "Vista non disponibile"/non applicable in any session (navigation decisions
  are unioned across sessions, latest decision per view wins). This supersedes the "operator may proceed"
  part of ADR 0052 for the ordinary export. The emergency export (recovery_export.py, agent closed) still works
  for crash recovery: one file per practice, marked PARZIALE with the "Stato export" sheet (ADR 0055), and it is
  still a versioned export (kind = emergency/partial).
- Per-session workbook export: decide whether to keep it (e.g. as an operator overview not used for delivery)
  or remove it; justify. The close warning / "unexported" logic must follow practices, not sessions.

## B. Export versioning (per practice)
- Every export of a practice (ordinary or emergency) creates a new monotonic export version N (1, 2, ...) for
  that practice, persisted in the encrypted store in a practice-level, append-only history (not per session),
  committed atomically with the decision to write the file (define the order: reserve version, write file
  atomically, then commit the history entry; a failed write must not leave a version that points at no file, or
  must record it as failed — choose and justify).
- History entry: version, UTC timestamp, kind (completo / parziale-emergenza), proposed file name, content
  fingerprint (sha256 of the canonical row + labels), "identico alla vM" when the fingerprint equals an earlier
  version, sessions included (ordinal labels with dates), grab versions included, and the list of fields whose
  value changed vs the previous version (field keys; values are business data and stay only in the encrypted
  store and in the workbook, never in the log).
- The workbook carries its export version: in the file name, in workbook properties, and in a sheet "Versioni"
  listing the history up to this version (version, date, kind, changed fields, sessions) and the grabs included.

## C. Grab versioning (per practice, OCR captures)
- Every OCR reading (grab) attributed to a practice gets a per-practice grab version g1, g2, ... across sessions,
  assigned deterministically when the reading is published/attributed, persisted, stable across restarts and
  across re-attribution decisions (a reading excluded later keeps its number, history shows it as excluded).
- Grab history entry: grab version, UTC capture time, session ordinal, capture sequence, page/view, outcome
  (letto, incompleto, escluso, conflitto, ...), and the export versions that included it.

## D. Log and history
- edge-agent.log gets one line per grab version assignment and per export version (practice number, versions,
  counts, fingerprint, kind; no field values, constraint 15 keeps business data out of logs? — check what
  _log_extraction already logs and stay consistent).
- UI: a read-only "Storico versioni" view per practice (Dati estratti), showing export versions and grab versions.
  Italian strings.

## E. Earlier approved points
1. Cross-session practice index: when a PEF number is verified, the agent knows the other sessions that hold it;
   the navigation/guide shows "Pratica N presente anche in Sessione X (data)" (with A, coverage and data are
   already per practice across sessions).
2. Startup defaults to "Nuova sessione" (or asks); session labels include the date.
3. Dati estratti: the explicit session selection resets when a capture starts / the capture session changes;
   a banner warns when the displayed session differs from the capture session.
4. Workbook identity: sessions (ordinal + date) and capture dates are written in the workbook (Versioni sheet /
   properties); emergency export files are named by practice and version.

## Rules
AGENTS.md applies: TDD (test first, watch it fail), behavioral tests, no mocks of code under test, full type
annotations, English code, Italian UI/docs/ADRs, surgical changes, constraints 3, 11, 12, 15. New ADRs: 0056
(export per pratica completo tra sessioni), 0057 (versioni di export e di acquisizione). Accepted ADRs are
immutable: supersede by reference. Recovery store: transactional with its replica; new keys must be covered by
recovery, the history snapshots and the emergency export.

## F. Operator identity and data changes (owner, later messages: "con cambio di dati, nome operatore, ecc ecc";
## "nella gui occorre inserire sempre all'avvio il nome dell'operatore")
- At every start of the edge-agent GUI the operator must enter their name (mandatory, non-blank, trimmed; asked
  every launch, never silently reused; previous names may be offered as completions but require an explicit
  choice). Shown in the main window header. Without a name the app does not start capturing/exporting (cancel =
  quit). Order: theme -> preflight -> operator dialog -> MainWindow (constraint 3 stays true).
- The operator name is recorded with: every grab version, every correction (plus UTC time, field, old value,
  new value), every navigation decision / review exclusion, every export version, and in the session record.
- History "cambio di dati": each export version lists the changed fields with old -> new value vs the previous
  version; each correction is a history event with old -> new and operator. Values live only in the encrypted
  store, the UI history view and the workbook "Versioni" sheet; the plain-text edge-agent.log gets operator,
  practice, versions, field KEYS and counts, never values (bank data in a plain log is a leak).
- The emergency export (agent closed, CLI) requires the operator name as an argument (e.g. --operatore).
- Legacy records without operator show "non registrato".
