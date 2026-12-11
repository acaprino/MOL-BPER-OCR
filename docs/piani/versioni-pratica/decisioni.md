# Lead decisions on the design's open questions (binding for all packages)

1. Mandatory view truly unavailable: the operator CAN declare a MANDATORY view "Vista non disponibile", but only
   with a mandatory non-empty reason (cleaned like the exclusion reasons). The decision records at (UTC clock),
   operator and reason; it satisfies that view for completeness of THAT practice (fold: latest event per page wins,
   so a later capture or a reopen supersedes it; a later "restore" removes it). It is listed in the Versioni sheet
   (section "Decisioni sulle viste": Data | Sessione | Vista | Decisione | Motivo | Operatore), in the Storico
   versioni dialog ("Decisioni ed esclusioni") and in the export status as an info line (not a blocker):
   "Viste dichiarate non disponibili: Gestione Fidi (motivo registrato)". Optional views keep today's behavior.
   This changes the design rule "skip and restore never affect mandatory coverage": now a skip WITH reason on a
   mandatory view counts as covered, a restore undoes it.
2. Session exclusion from a practice is reversible through a new append-only ledger event kind
   `session_readmitted` {job, reason}; the latest exclusion/readmission event per (practice, job) wins.
   Client API `readmit_practice_session(number, job, reason) -> int`. UI: in the Storico versioni
   "Decisioni ed esclusioni" tab and in the blocked-export dialog when a session is excluded, a button
   "Riammetti Sessione N…" with a reason prompt. Logged as [RIAMMISSIONE].
3. Legacy NDG sessions (rows without PEF number, only from builds of 26/11/2026 14:39-16:18) keep today's
   unversioned per-session export. Documented in ADR 0056 as the only unversioned export besides the
   "copia non registrata" fallback.
4. No versioned partial export from the GUI. Partial versioned = emergency CLI only. The GUI fallback when the
   store is not writable is the unregistered copy, named with "non-registrata" and marked PARZIALE/NON
   REGISTRATA in its Stato export sheet.

Environment: this is a Linux cloud container, not the owner's Windows PC; running pytest HERE is allowed
(QT_QPA_PLATFORM=offscreen python3 -m pytest <files> -q -p no:cacheprovider). Do not run the whole suite while
other packages are being edited; run your package's tests and the existing tests of the modules you touch.
Commits are made by the lead, never by you (no git commit/stash/reset/checkout).
