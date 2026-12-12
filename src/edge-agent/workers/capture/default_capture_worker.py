"""Worker di cattura generico — disabilitato in modalità solo offline."""

from __future__ import annotations

from typing import Optional

from PyQt6 import QtCore

from .base_capture_worker import BaseCaptureWorker

REMOTE_UPLOAD_DISABLED_MESSAGE = (
    "Modalità remota disabilitata: l'Edge Agent opera esclusivamente offline."
)


class DefaultCaptureWorker(BaseCaptureWorker):
    """Worker remoto legacy disabilitato: non invia mai fotogrammi in rete."""

    def __init__(self, config, job_id_getter, parent: Optional[QtCore.QObject] = None) -> None:
        super().__init__(config, job_id_getter, parent)

    def _capture_once(self) -> None:
        self.on_error(RuntimeError(REMOTE_UPLOAD_DISABLED_MESSAGE))
        self.stop()
