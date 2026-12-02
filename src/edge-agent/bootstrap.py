"""Pre-flight di avvio solo offline per l'Edge Agent.

Eseguito da edge_agent.main() prima di creare la MainWindow:
verifica file essenziali, cache locale del classificatore di pagina (DINOv2)
e integrità dei modelli offline di lettura (OCRia-nano + LiLT + detector).
Non richiede chiavi API e non effettua alcun download di rete.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Optional

from PyQt6 import QtWidgets

import app_paths
import offline_extraction
import page_classifier
from config import AgentConfig
from page_classifier import DINOV2_WEIGHTS_FILENAME


# ============================================================
# Helpers puri (testabili senza Qt)
# ============================================================


def _torch_hub_dir() -> Path:
    home = os.environ.get("TORCH_HOME")
    if home:
        return Path(home) / "hub"
    return Path.home() / ".cache" / "torch" / "hub"


def _weights_present() -> bool:
    return (_torch_hub_dir() / "checkpoints" / DINOV2_WEIGHTS_FILENAME).exists()


def _hub_repo_present() -> bool:
    """True se torch.hub ha già in cache il codice locale del repo DINOv2."""
    try:
        return any(_torch_hub_dir().glob("facebookresearch_dinov2_*"))
    except Exception:  # noqa: BLE001
        return False


def _recognition_ready() -> bool:
    """True se pesi, repo hub e prototipi distribuiti sono pronti in locale."""
    return (
        _weights_present()
        and _hub_repo_present()
        and page_classifier.cache_is_valid(app_paths.templates_dir())
    )


def _dinov2_missing_reason() -> Optional[str]:
    """Descrive cosa manca localmente per il classificatore pagine, o None se pronto."""
    hub = _torch_hub_dir()
    if not _weights_present():
        return (
            f"Pesi DINOv2 assenti in locale ({hub / 'checkpoints' / DINOV2_WEIGHTS_FILENAME})."
        )
    if not _hub_repo_present():
        return f"Repository locale DINOv2 assente in {hub}."
    if not page_classifier.cache_is_valid(app_paths.templates_dir()):
        return (
            f"Prototipi pagine assenti o incompatibili in {app_paths.templates_dir()}."
        )
    return None


# ============================================================
# Step di pre-flight (solo offline)
# ============================================================


def _ensure_torch_home() -> None:
    """Forza modalità offline HuggingFace/Transformers e, da bundle OEM, punta TORCH_HOME ai pesi inclusi."""
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    if app_paths.is_frozen():
        cache = app_paths.torch_cache_dir()
        cache.mkdir(parents=True, exist_ok=True)
        # In un pacchetto OEM portabile i pesi DINOv2 sono accanto all'exe:
        # prevalgono su eventuali variabili TORCH_HOME di sistema della postazione.
        if (cache / "hub").is_dir():
            os.environ["TORCH_HOME"] = str(cache)
        else:
            os.environ.setdefault("TORCH_HOME", str(cache))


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
        # L'app riconosce le pagine dai prototipi distribuiti, non da immagini (ADR 0030).
        return (tdir / "prompts.json").exists() and (tdir / "bper_page_prototypes.json").exists()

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

    dinov2_problem = _dinov2_missing_reason()
    if dinov2_problem is not None:
        problems.append(dinov2_problem)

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
        "esegui `git lfs pull` e verifica la cartella `models/` e `torch-cache/`).",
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
    _ensure_torch_home()
    if not _ensure_files(parent):
        return None

    _load_local_env()
    config = AgentConfig(app_paths.config_ini())

    if os.getenv("EDGE_AGENT_SMOKE") == "1":
        return config

    if not _ensure_offline_models(parent):
        return None

    return config
