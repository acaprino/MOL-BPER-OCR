"""«Storico versioni»: the read-only history of one PEF practice (ADR 0056, 0057)."""

from __future__ import annotations

from PyQt6 import QtCore, QtWidgets

from local_extraction_client import LocalExtractionClient
from practice_versions import history_sections


class VersionHistoryDialog(QtWidgets.QDialog):
    """Tabs Export, Acquisizioni, Correzioni, Decisioni ed esclusioni and Sessioni; nothing is editable."""

    def __init__(self, client: LocalExtractionClient, number: str, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Storico versioni · Pratica {number}")
        layout = QtWidgets.QVBoxLayout(self)
        self.tabs = QtWidgets.QTabWidget(self)
        self.tables: list[QtWidgets.QTableWidget] = []
        for section in history_sections(client.practice_history(number)):
            table = QtWidgets.QTableWidget(len(section.rows), len(section.header), self)
            table.setHorizontalHeaderLabels(section.header)
            table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
            table.verticalHeader().setVisible(False)
            for row, values in enumerate(section.rows):
                for col, value in enumerate(values):
                    item = QtWidgets.QTableWidgetItem("" if value is None else str(value))
                    item.setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled | QtCore.Qt.ItemFlag.ItemIsSelectable)
                    table.setItem(row, col, item)
            table.resizeColumnsToContents()
            table.horizontalHeader().setStretchLastSection(True)
            self.tables.append(table)
            self.tabs.addTab(table, section.title)
        layout.addWidget(self.tabs)
        close = QtWidgets.QDialogButtonBox(self)
        close.addButton("Chiudi", QtWidgets.QDialogButtonBox.ButtonRole.RejectRole)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
        self.resize(1000, 520)
