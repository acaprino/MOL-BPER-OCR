"""Pre-flight di avvio solo offline per l'Edge Agent.

Eseguito da edge_agent.main() prima di creare la MainWindow:
verifica file essenziali e checkpoint locale del classificatore di pagina (DINOv3)
e integrità dei modelli offline di lettura (OCRia-nano + LiLT + detector).
Non richiede chiavi API e non effettua alcun download di rete.
"""

from __future__ import annotations

import os
import shutil
from typing import Optional

from PyQt6 import QtWidgets

import app_paths
import offline_extraction
from config import AgentConfig
from dinov3_router import ARTIFACT_NAME, read_router_artifact, verify_weights


# ============================================================
# Helpers puri (testabili senza Qt)
# ============================================================


def _set_offline_flags() -> None:
    """Set Hugging Face and Transformers to offline mode before loading models."""
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")


def _ensure_files(parent: Optional[QtWidgets.QWidget]) -> bool:
    """Verifica file essenziali; ricrea config.ini e asset dal bundle se mancano."""
    base = app_paths.app_dir()
    try:
        probe = base / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except Exception as exc:  # noqa: BLE001
        QtWidgets.QMessageBox.critical(
            parent,
            "Edge Agent",
            "La cartella dell'applicazione non è scrivibile:\n"
            f"{base}\n\nSpostala in una cartella normale (es. Desktop o Documenti).\n\n"
            f"Dettaglio: {exc}",
        )
        return False

    cfg = app_paths.config_ini()
    if not cfg.exists():
        default_cfg = app_paths.bundled_defaults_dir() / "config.ini"
        if default_cfg.exists():
            shutil.copyfile(default_cfg, cfg)
        else:
            QtWidgets.QMessageBox.critical(
                parent,
                "Edge Agent",
                f"File di configurazione mancante e default non trovato:\n{cfg}",
            )
            return False

    tdir = app_paths.templates_dir()

    def _assets_ok() -> bool:
        return (tdir / "prompts.json").is_file() and (tdir / ARTIFACT_NAME).is_file()

    if not _assets_ok() and app_paths.is_frozen():
        bundled = app_paths.bundled_assets_dir()
        if bundled.exists():
            try:
                shutil.copytree(bundled, app_paths.app_dir() / "assets", dirs_exist_ok=True)
            except Exception:  # noqa: BLE001
                pass

    if not _assets_ok():
        QtWidgets.QMessageBox.critical(
            parent,
            "Edge Agent",
            "Cartella degli asset incompleta:\n"
            f"{tdir}\n\nLa cartella dell'applicazione è danneggiata: "
            "ripristina il pacchetto originale.",
        )
        return False

    return True


def _load_local_env() -> None:
    """Carica il .env locale nel processo (best-effort, senza override)."""
    try:
        from dotenv import load_dotenv

        env_path = app_paths.env_file()
        if env_path.exists():
            load_dotenv(env_path, override=False)
    except Exception:  # noqa: BLE001
        pass


def _ensure_offline_models(parent: Optional[QtWidgets.QWidget]) -> bool:
    """Verifica la presenza e l'integrità dei modelli locali senza usare la rete."""
    problems: list[str] = []

    try:
        offline_extraction.validate_offline_models()
    except offline_extraction.OfflineModelsError as exc:
        problems.append(str(exc))

    try:
        verify_weights(app_paths.models_dir() / "dinov3")
        read_router_artifact(app_paths.templates_dir() / ARTIFACT_NAME)
    except ValueError as exc:
        problems.append(str(exc))

    if not problems:
        return True

    details = "\n".join(f"• {item}" for item in problems)
    QtWidgets.QMessageBox.critical(
        parent,
        "Edge Agent — Modelli offline mancanti",
        "L'Edge Agent lavora esclusivamente offline, ma alcuni modelli locali "
        "mancano o non superano la verifica di integrità:\n\n"
        f"{details}\n\n"
        "Ripristina il pacchetto completo dell'applicazione (oppure, da sorgente, "
        "esegui `git lfs pull` e verifica `models/`, incluso `models/dinov3/`).",
    )
    return False


# ============================================================
# Entry point del pre-flight
# ============================================================


def run_preflight(parent: Optional[QtWidgets.QWidget] = None) -> Optional[AgentConfig]:
    """Esegue i controlli locali di ambiente e modelli offline.

    Ritorna la AgentConfig caricata se l'agent può partire, None se un controllo
    fallisce. Non richiede chiavi API né connessione internet. In modalità smoke
    (EDGE_AGENT_SMOKE=1) salta la verifica dei modelli pesanti così il processo
    termina da solo.
    """
    _set_offline_flags()
    if not _ensure_files(parent):
        return None

    _load_local_env()
    config = AgentConfig(app_paths.config_ini())

    if os.getenv("EDGE_AGENT_SMOKE") == "1":
        return config

    if not _ensure_offline_models(parent):
        return None

    return config
