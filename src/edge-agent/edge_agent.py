"""Entry point per l'applicazione Edge Agent."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import sys
import traceback
from typing import Sequence

import app_paths
from process_priority import apply_process_priority

# Da bundle windowed (console=False) sys.stdout/stderr sono None: qualunque
# print (torch.hub, tqdm, warning) manderebbe in crash chi scrive. Redirigiamo
# su un file di log accanto all'exe, utile anche per la diagnostica remota.
# Append con tetto di dimensione: "w" cancellerebbe il log del run precedente,
# che è l'unico artefatto diagnostico recuperabile da un utente remoto.
if sys.stdout is None or sys.stderr is None:
    try:
        _log_path = app_paths.app_dir() / "edge-agent.log"
        _mode = "w" if (_log_path.exists() and _log_path.stat().st_size > 1_000_000) else "a"
        _log = open(_log_path, _mode, encoding="utf-8", buffering=1)
    except Exception:
        _log = open(os.devnull, "w", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = _log
    if sys.stderr is None:
        sys.stderr = _log

# Load .env (accanto all'exe da bundle; root del repo da sorgente) così
# le opzioni locali (EDGE_AGENT_MAX_JOBS, EDGE_AGENT_MODELS_DIR, ...) sono disponibili.
try:
    from dotenv import load_dotenv
    load_dotenv(app_paths.env_file())
except Exception:
    pass


@dataclass(frozen=True)
class LaunchOptions:
    """CLI options controlling startup visibility and background capture."""

    show_debug: bool = False
    start_in_tray: bool = False
    auto_start_capture: bool = False


def parse_launch_options(argv: Sequence[str]) -> LaunchOptions:
    args = set(argv[1:])
    return LaunchOptions(
        show_debug="--debug" in args,
        start_in_tray="--tray" in args or "--minimized" in args,
        auto_start_capture="--autostart" in args,
    )


_RECOVERY_USAGE = ("Uso: --recovery-snapshot | --recovery-restore COPIA CARTELLA_NUOVA "
                   "| --recovery-export CARTELLA_NUOVA --operatore \"NOME COGNOME\"")


def _export_arguments(args: list[str]) -> tuple[str | None, str | None]:
    """(destination, operator) of --recovery-export DEST --operatore NAME, in either order."""
    destination = operator = None
    rest = list(args)
    while rest:
        flag = rest.pop(0)
        if not rest or flag not in ("--recovery-export", "--operatore"):
            return None, None
        value = rest.pop(0)
        if flag == "--recovery-export" and destination is None:
            destination = value
        elif flag == "--operatore" and operator is None:
            operator = value
        else:
            return None, None
    return destination, operator


def _recovery_command(args: list[str]) -> int:
    """Run offline administration, including in the windowed executable."""
    if "--recovery-export" in args:
        from operator_identity import clean_operator_name

        destination, typed = _export_arguments(args)
        try:
            operator = clean_operator_name(typed) if typed is not None else None
        except ValueError:
            operator = None
        if destination is None or operator is None:
            print(_RECOVERY_USAGE, file=sys.stderr)
            print('Indica l\'operatore con --operatore "Nome Cognome".', file=sys.stderr, flush=True)
            return 2
        try:
            from recovery_export import export_recovery

            export_recovery(app_paths.recovery_dir(), Path(destination), operator=operator)
        except Exception as exc:
            print(f"Operazione di recupero non riuscita. {exc}", file=sys.stderr, flush=True)
            return 1
        return 0
    try:
        if args == ["--recovery-snapshot"]:
            from recovery_history import create_snapshot

            directory = app_paths.recovery_dir()
            snapshot = create_snapshot(directory / "sessions.sqlite3", app_paths.backup_dir())
            print(f"Copia storica disponibile in {snapshot}", flush=True)
        elif args[0] == "--recovery-restore" and len(args) == 3:
            from recovery_history import restore_snapshot

            restore_snapshot(Path(args[1]), Path(args[2]))
            print(f"Sessioni ripristinate in {args[2]}", flush=True)
        else:
            print(_RECOVERY_USAGE, file=sys.stderr)
            return 2
    except Exception as exc:
        print(f"Operazione di recupero non riuscita. {exc}", file=sys.stderr, flush=True)
        return 1
    return 0


def main() -> int:
    """
    Funzione principale dell'applicazione.

    Inizializza Qt, verifica l'istanza singola (risvegliando quella esistente se già attiva),
    esegue il pre-flight, quindi avvia la MainWindow o il daemon silenzioso in system tray.

    Returns:
        Exit code restituito da QApplication.exec().
    """
    if sys.argv[1:2] and sys.argv[1].startswith("--recovery-"):
        return _recovery_command(sys.argv[1:])

    options = parse_launch_options(sys.argv)

    from PyQt6 import QtCore, QtWidgets
    import error_report
    from single_instance import SingleInstanceGuard

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    app.setApplicationName("Edge Agent")
    app.setOrganizationName("Tri-tech solutions")

    # Single-instance check before preflight/lock: relaunching while hidden in tray
    # restores the existing window instead of failing on sessions.lock.
    guard = SingleInstanceGuard(str(app_paths.recovery_dir()))
    if not guard.try_acquire():
        guard.close()
        return 0

    try:
        # Report unexpected slot exceptions without interrupting the operator.
        error_report.install_excepthook()

        # Own theme (light/dark like Windows), applied before the preflight so the
        # first-run dialog is styled too. theme.py is top-level and imports neither
        # `ui` nor `extraction` (import-order constraint, below).
        import theme
        theme.apply_theme(app)

        # Pre-flight solo offline: file locali, modelli OCRia-nano + LiLT e cache DINOv2.
        import bootstrap
        config = bootstrap.run_preflight(None)
        if config is None:
            return 1
        apply_process_priority()

        # Import the UI after preflight has configured the local environment and offline model access.
        try:
            from ui.main_window import MainWindow
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            QtWidgets.QMessageBox.critical(
                None, "Edge Agent",
                "Avvio non riuscito: i componenti dell'applicazione non sono "
                f"caricabili.\n\nDettaglio: {exc}\n\n"
                "Ripristina il pacchetto originale dell'applicazione.",
            )
            return 1

        # Who works at the workstation, at every launch, also --tray --autostart (ADR 0057).
        # Asked before the recovery store opens: leaving here changes nothing on disk.
        if os.getenv("EDGE_AGENT_SMOKE") == "1":
            from operator_identity import SMOKE_OPERATOR
            operator = SMOKE_OPERATOR
        else:
            import operator_dialog
            operator = operator_dialog.ask_operator_name(activation_signal=guard.activation_requested)
        if operator is None:
            print("[OPERATORE] avvio annullato", flush=True)
            return 0

        try:
            window = MainWindow(config, show_debug=options.show_debug, operator=operator)
        except OSError as exc:
            print(f"[RECOVERY] {exc}", file=sys.stderr)
            QtWidgets.QMessageBox.critical(
                None, "Recupero delle sessioni",
                "Impossibile aprire l'archivio di recupero delle sessioni. "
                "Se hai già aperto l'Edge Agent, usa la finestra esistente. "
                "Altrimenti verifica i permessi della cartella di recupero o contatta l'assistenza."
                f"\n\n{exc}",
            )
            return 1
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            QtWidgets.QMessageBox.critical(
                None, "Edge Agent", f"Impossibile avviare l'applicazione.\n\n{exc}",
            )
            return 1

        guard.activation_requested.connect(window.handle_relaunch)
        error_report.set_presenter(window.report_unexpected_error)
        app.commitDataRequest.connect(window.handle_session_commit)
        app.aboutToQuit.connect(window.prepare_shutdown)

        if window.tray.is_active:
            app.setQuitOnLastWindowClosed(False)
            window.quit_completed.connect(app.quit)

        start_hidden = (options.start_in_tray or config.start_in_tray) and window.tray.is_active
        if not start_hidden:
            window.show()

        if options.auto_start_capture or config.auto_start_capture:
            QtCore.QTimer.singleShot(0, window.auto_start_capture)

        # Hook per lo smoke test automatico: chiude l'app dopo pochi secondi.
        if os.getenv("EDGE_AGENT_SMOKE") == "1":
            QtCore.QTimer.singleShot(5000, app.quit)

        # Entra nel loop eventi Qt
        try:
            return app.exec()
        finally:
            window.prepare_shutdown()
    finally:
        error_report.set_presenter(None)
        guard.close()


if __name__ == "__main__":
    from multiprocessing import freeze_support

    freeze_support()
    sys.exit(main())
