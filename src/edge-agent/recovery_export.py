"""Offline emergency workbooks from the same recovered sessions used by the GUI.

Numbered practices are exported per practice and versioned like the GUI exports (ADR 0056, 0057):
`pratica-<N>_v<K>.xlsx`, kind «emergenza», signed by the operator given with `--operatore`. When the
ledger cannot be written the file is still produced, marked «emergenza non registrata». Rows without
a practice number keep the unversioned session workbook.
"""

from __future__ import annotations

from pathlib import Path
from typing import TextIO

from local_extraction_client import LedgerUnavailableError, LocalExtractionClient
from operator_identity import Operator


def _export_session(client: LocalExtractionClient, job: str, index: int, destination: Path,
                    report: TextIO) -> None:
    accepted, published = client.capture_counts(job)
    pending = client.pending_capture_sequences(job)
    status = client.export_status(job)
    has_draft = client.get_cell_draft(job) is not None
    state = "PARZIALE" if status.incomplete or has_draft else "COMPLETA"
    report.write(f"\n{client.session_label(job)} — {state}\n")
    report.write(f"Fotogrammi elaborati in ordine: {published} su {accepted}\n")
    numbers = ", ".join(str(sequence + 1) for sequence in pending)
    report.write(f"Fotogrammi da elaborare: {numbers or 'nessuno'}\n")
    report.write(f"Risultati completati dopo il primo fotogramma in attesa: "
                 f"{accepted - published - len(pending)}\n")
    report.write(f"Letture da verificare: {status.unresolved}\n")
    report.write(f"Bozza da confermare: {'presente' if has_draft else 'assente'}\n")
    practices = client.numbered_practices(job)
    if practices:
        report.write(f"Pratiche numerate della sessione: {', '.join(practices)} (esportate per pratica)\n")
    if client.unnumbered_count(job):
        suffix = "-PARZIALE" if state == "PARZIALE" else ""
        workbook = destination / f"sessione-{index:03}{suffix}.xlsx"
        count = client.export_workbook(job, str(workbook))
        report.write(f"Righe senza numero pratica esportate: {count} ({workbook.name})\n")
    elif not practices:
        report.write("Nessuna pratica con dati disponibili per l'Excel.\n")


def _export_practice(client: LocalExtractionClient, practice: str, destination: Path, report: TextIO) -> None:
    status = client.practice_status(practice)
    state = "COMPLETA" if status.complete else "PARZIALE"
    report.write(f"\nPratica {practice} — {state}\n")
    report.write(f"Sessioni incluse: {', '.join(label for _, label in status.sessions) or 'nessuna'}\n")
    for _, label, reason in status.excluded:
        report.write(f"Sessione esclusa: {label} ({reason})\n")
    for line in status.blockers:
        report.write(f"{line}\n")
    if not status.sessions:
        return
    try:
        receipt = client.export_practice(practice, destination, emergency=True)
    except LedgerUnavailableError:
        receipt = client.export_practice(practice, destination, emergency=True, unregistered=True)
        report.write("Il registro non è scrivibile: file marcato «emergenza non registrata».\n")
    except ValueError as exc:
        report.write(f"{exc}\n")
        return
    version = f"v{receipt.version}" if receipt.version else "non registrata"
    outcome = "" if receipt.confirmed or not receipt.registered else " (conferma non registrata: esito ignoto)"
    report.write(f"Versione {version}: {Path(receipt.path).name}{outcome}\n")


def export_recovery(source_directory: Path, destination: Path, operator: Operator) -> None:
    """Write an operator-readable report, one workbook per practice and one per session for loose rows."""
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    report_path = destination / "riepilogo.txt"
    with report_path.open("x", encoding="utf-8-sig") as report:
        report.write("Esportazione di emergenza BPER\n"
                     f"Operatore: {operator.name} ({operator.windows_user})\n"
                     "I fotogrammi sono numerati da 1 in ordine di cattura.\n"
                     "Ogni pratica numerata ha un Excel versionato con i dati di tutte le sue sessioni.\n"
                     "Ogni Excel include i dati consecutivi già elaborati e le correzioni confermate.\n"
                     "Riapri l'Edge Agent per elaborare i fotogrammi in attesa o confermare una bozza.\n")
        try:
            client = LocalExtractionClient(recovery_dir=source_directory, export_only=True, operator=operator)
            try:
                if not client.recovered_jobs:
                    report.write("\nL'archivio non contiene sessioni con fotogrammi acquisiti.\n")
                practices: dict[str, None] = {}
                for index, job in enumerate(client.recovered_jobs, start=1):
                    _export_session(client, job, index, destination, report)
                    practices.update(dict.fromkeys(client.numbered_practices(job)))
                    report.flush()
                for practice in practices:
                    _export_practice(client, practice, destination, report)
                    report.flush()
            finally:
                client.shutdown()
        except Exception as exc:
            report.write(f"\nEsportazione interrotta. {exc}\n")
            raise
        report.write("\nEsportazione di emergenza terminata.\n")
    print(f"Esportazione di emergenza terminata. Riepilogo: {report_path}")
