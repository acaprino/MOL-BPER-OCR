"""Offline emergency workbooks from the same recovered sessions used by the GUI."""

from __future__ import annotations

from pathlib import Path
from typing import TextIO

from local_extraction_client import LocalExtractionClient


def _export_session(client: LocalExtractionClient, job: str, index: int, destination: Path,
                    report: TextIO) -> None:
    """The session's counters and, for rows without a PEF number, its unversioned workbook (ADR 0056)."""
    accepted, published = client.capture_counts(job)
    pending = client.pending_capture_sequences(job)
    status = client.export_status(job)
    has_draft = client.get_cell_draft(job) is not None
    legacy = [record for record in client.get_practices(job) if not record.practice_number]
    state = "PARZIALE" if status.incomplete or has_draft else "COMPLETA"
    report.write(f"\n{client.session_label(job)} — {state}\n")
    report.write(f"Fotogrammi elaborati in ordine: {published} su {accepted}\n")
    numbers = ", ".join(str(sequence + 1) for sequence in pending)
    report.write(f"Fotogrammi da elaborare: {numbers or 'nessuno'}\n")
    report.write(f"Risultati completati dopo il primo fotogramma in attesa: "
                 f"{accepted - published - len(pending)}\n")
    report.write(f"Letture da verificare: {status.unresolved}\n")
    report.write(f"Bozza da confermare: {'presente' if has_draft else 'assente'}\n")
    if legacy:
        suffix = "-PARZIALE" if state == "PARZIALE" else ""
        workbook = destination / f"sessione-{index:03}{suffix}.xlsx"
        count = client.export_workbook(job, str(workbook), allow_pending=True)
        report.write(f"Pratiche senza numero PEF esportate: {count} ({workbook.name})\n")


def _export_practice(client: LocalExtractionClient, number: str, destination: Path, report: TextIO) -> None:
    """One emergency version of the practice, across its sessions; unregistered when the store refuses it."""
    blockers = client.practice_export_status(number).blocker_lines(identifiers=False)
    try:
        receipt = client.export_practice(number, destination, emergency=True)
    except ValueError as exc:
        report.write(f"\nPratica {number} · nessun Excel: {exc}\n")
        return
    if receipt.version is None:
        report.write(f"\nPratica {number} · versione non registrata: archivio non scrivibile · {receipt.path.name}\n")
    else:
        report.write(f"\nPratica {number} · versione {receipt.version} · {receipt.path.name}\n")
    for line in blockers:
        report.write(f"  {line}\n")


def export_recovery(source_directory: Path, destination: Path, *, operator: str) -> None:
    """Write an operator-readable report, one emergency version per PEF practice and one workbook per legacy session."""
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    report_path = destination / "riepilogo.txt"
    with report_path.open("x", encoding="utf-8-sig") as report:
        report.write("Esportazione di emergenza BPER\n"
                     f"Operatore: {operator}\n"
                     "I fotogrammi sono numerati da 1 in ordine di cattura.\n"
                     "Ogni pratica PEF ha un Excel parziale versionato con i dati di tutte le sue sessioni.\n"
                     "Ogni Excel include i dati consecutivi già elaborati e le correzioni confermate.\n"
                     "Riapri l'Edge Agent per elaborare i fotogrammi in attesa o confermare una bozza.\n")
        try:
            client = LocalExtractionClient(recovery_dir=source_directory, export_only=True, operator=operator)
            try:
                if not client.recovered_jobs:
                    report.write("\nL'archivio non contiene sessioni con fotogrammi acquisiti.\n")
                for index, job in enumerate(client.recovered_jobs, start=1):
                    _export_session(client, job, index, destination, report)
                    report.flush()
                for number in client.practice_numbers():
                    _export_practice(client, number, destination, report)
                    report.flush()
            finally:
                client.shutdown()
        except Exception as exc:
            report.write(f"\nEsportazione interrotta. {exc}\n")
            raise
        report.write("\nEsportazione di emergenza terminata.\n")
    print(f"Esportazione di emergenza terminata. Riepilogo: {report_path}")
