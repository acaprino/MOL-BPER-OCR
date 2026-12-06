"""Read-only map of the configured screens and the live visits observed by the router."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from PyQt6 import QtCore, QtGui, QtWidgets

import theme
from page_registry import PageDef
from screen_workflow import WorkflowDefinition, WorkflowLocation

from .widgets import Card, CollapsiblePanel, VIEW_STATUS_LABELS


_CAPTURE_STATUS = {
    "recognizing": "Riconoscimento in corso",
    "unrecognized": "Vista non riconosciuta",
    "paused": "Cattura in pausa",
    "error": "Cattura non disponibile",
}
_STATE_LABEL = {"captured": "Acquisita", "unavailable": "Non applicabile", "optional": "Se presente"}


def _label(text: str, parent: QtWidgets.QWidget, *, muted: bool = False) -> QtWidgets.QLabel:
    label = QtWidgets.QLabel(text, parent)
    label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
    label.setProperty("muted", muted)
    label.setWordWrap(True)
    return label


def _font(pixels: int, bold: bool = False) -> QtGui.QFont:
    font = QtWidgets.QApplication.font()
    font.setPixelSize(pixels)
    font.setWeight(QtGui.QFont.Weight.DemiBold if bold else QtGui.QFont.Weight.Normal)
    return font


class _ProcessCanvas(QtWidgets.QGraphicsView):
    def __init__(self, parent: QtWidgets.QWidget) -> None:
        super().__init__(parent)
        self._catalog: tuple[WorkflowDefinition, tuple[PageDef, ...]] | None = None
        self._groups: list[tuple[str, list[list[tuple[str, bool]]]]] = []
        self._transitions: list[tuple[str, str, bool]] = []
        self._current: str | None = None
        self._current_status = ""
        self._states: dict[str, str] = {}
        self.setScene(QtWidgets.QGraphicsScene(self))
        self.setAccessibleName("Schermate configurate del processo")
        self.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignTop)
        self.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        theme.notifier().changed.connect(self._draw)

    def update_map(self, progress: dict[str, Any]) -> None:
        catalog = progress.get("map_catalog", self._catalog)
        current = progress.get("current_page")
        current_status = VIEW_STATUS_LABELS.get(progress.get("status"), "") if current else ""
        states = {name: key for key in _STATE_LABEL for name in progress.get(key, ())}
        if (catalog, current, current_status, states) == (self._catalog, self._current, self._current_status, self._states):
            return
        if catalog != self._catalog:
            self._catalog = catalog
            self._groups.clear()
            self._transitions.clear()
            if catalog:
                workflow, pages = catalog
                names = {page.template.casefold(): page.name for page in pages if page.template}
                for application in workflow.applications:
                    by_location: dict[WorkflowLocation, list[tuple[str, bool]]] = {}
                    for step in application.steps:
                        name = names.get(step.prototype_key.casefold())
                        if name:
                            by_location.setdefault(step.location, []).append((name, step.optional))
                    self._groups.append((application.name, list(by_location.values())))
                links = {(source.casefold(), target.casefold()) for source, target in workflow.transitions}
                for source, target in sorted(links):
                    both_ways = (target, source) in links
                    if source in names and target in names and (not both_ways or source < target):
                        self._transitions.append((names[source], names[target], both_ways))
                self.setAccessibleDescription(". ".join(
                    f"{source} {'↔' if both_ways else '→'} {target}"
                    for source, target, both_ways in self._transitions
                ))
        self._current, self._current_status, self._states = current, current_status, states
        self._draw()

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        super().resizeEvent(event)
        self._draw()

    def drawBackground(self, painter: QtGui.QPainter, rect: QtCore.QRectF) -> None:
        tokens = theme.current_tokens()
        painter.fillRect(rect, QtGui.QColor(tokens.background))
        dots = QtGui.QColor(tokens.input_border)
        dots.setAlpha(42)
        dot_pen = QtGui.QPen(QtGui.QBrush(dots), 1.6)
        dot_pen.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
        painter.setPen(dot_pen)
        spacing = 18
        left, top = int(rect.left()) // spacing, int(rect.top()) // spacing
        right, bottom = int(rect.right()) // spacing + 1, int(rect.bottom()) // spacing + 1
        painter.drawPoints(QtGui.QPolygonF([
            QtCore.QPointF(x * spacing, y * spacing) for x in range(left, right) for y in range(top, bottom)
        ]))

    def _text(self, x: float, y: float, text: str, width: float, color: str, font: QtGui.QFont) -> None:
        available = max(0, round(width))
        label = self.scene().addSimpleText(
            QtGui.QFontMetrics(font).elidedText(text, QtCore.Qt.TextElideMode.ElideRight, available), font,
        )
        label.setPos(x, y)
        label.setBrush(QtGui.QBrush(QtGui.QColor(color)))
        label.setToolTip(text)

    def _node(self, x: float, y: float, width: float, name: str, title: str, optional: bool) -> None:
        tokens = theme.current_tokens()
        active = name == self._current
        state = self._states.get(name)
        subtitle = _STATE_LABEL.get(state, "Se presente" if optional else "Da acquisire")
        radius = 9
        outline = QtGui.QPainterPath()
        outline.addRoundedRect(QtCore.QRectF(x, y, width, 47), radius, radius)
        border = QtGui.QColor(tokens.primary if active else tokens.border)
        surface = QtGui.QColor(tokens.selection_bg if active else tokens.surface)
        card = self.scene().addPath(outline, QtGui.QPen(QtGui.QBrush(border), 2 if active else 1),
                                    QtGui.QBrush(surface))
        card.setToolTip(name)
        marker = QtGui.QColor(tokens.primary if active or state == "captured" else tokens.input_border)
        fill = QtGui.QBrush(marker) if active or state == "captured" else QtGui.QBrush()
        self.scene().addEllipse(x + 11, y + 13, 7, 7, QtGui.QPen(QtGui.QBrush(marker), 1.3), fill)
        self._text(x + 27, y + 6, title, width - 36, tokens.text, _font(13, True))
        caption = f"Ora · {self._current_status or subtitle}" if active else subtitle
        self._text(x + 27, y + 26, caption, width - 36, tokens.text if active else tokens.text_muted, _font(11))

    def _draw_transitions(self, nodes: dict[str, QtCore.QRectF]) -> None:
        scene = self.scene()
        tokens = theme.current_tokens()
        for index, (source, target, both_ways) in enumerate(self._transitions):
            start_rect, end_rect = nodes[source], nodes[target]
            offset = 9 + 5 * (index % 4)
            if start_rect.left() == end_rect.left():
                start_x, end_x = start_rect.left(), end_rect.left()
                rail = start_x - offset
            elif start_rect.left() < end_rect.left():
                start_x, end_x = start_rect.right(), end_rect.left()
                rail = start_x + offset
            else:
                start_x, end_x = start_rect.left(), end_rect.right()
                rail = end_x + offset
            start_y, end_y = start_rect.center().y(), end_rect.center().y()
            path = QtGui.QPainterPath(QtCore.QPointF(start_x, start_y))
            path.lineTo(rail, start_y)
            path.lineTo(rail, end_y)
            path.lineTo(end_x, end_y)
            endpoints = [(end_x, end_y), (start_x, start_y)] if both_ways else [(end_x, end_y)]
            for x, y in endpoints:
                shoulder = x + (6 if rail > x else -6)
                path.moveTo(shoulder, y - 4)
                path.lineTo(x, y)
                path.lineTo(shoulder, y + 4)
            active = self._current == source or (both_ways and self._current == target)
            color = QtGui.QColor(tokens.primary if active else tokens.text_muted)
            item = scene.addPath(path, QtGui.QPen(color, 1.8 if active else 1.1))
            item.setZValue(-1)
            item.setToolTip(f"{source} {'↔' if both_ways else '→'} {target}")

    def _draw(self) -> None:
        scene = self.scene()
        scene.clear()
        tokens = theme.current_tokens()
        width = max(180, self.maximumViewportSize().width() - self.verticalScrollBar().sizeHint().width())
        columns = 2 if width >= 480 else 1
        column_width = (width - 30) / columns
        top = 18
        nodes: dict[str, QtCore.QRectF] = {}
        for application, groups in self._groups:
            self._text(18, top, application, width - 36, tokens.text, _font(16, True))
            top += 36
            if not groups:
                continue
            per_column = (len(groups) + columns - 1) // columns
            bottoms = [top]
            for index in range(0, len(groups), per_column):
                x = 32 + column_width * (index // per_column)
                y = top + 8
                for items in groups[index:index + per_column]:
                    if len(items) > 1:
                        group_title = items[0][0].split(" - ", 1)[0]
                        self._text(x, y, group_title, column_width - 32, tokens.text_muted, _font(12, True))
                        y += 23
                    for position, (name, optional) in enumerate(items):
                        title = name
                        if len(items) > 1:
                            title = name.partition(" - ")[2] or ("Vista principale" if position == 0 else name)
                        node_width = column_width - 32
                        self._node(x, y, node_width, name, title, optional)
                        nodes[name] = QtCore.QRectF(x, y, node_width, 47)
                        y += 58
                    y += 11
                bottoms.append(y)
            top = max(bottoms) + 10
        self._draw_transitions(nodes)
        if not any(groups for _, groups in self._groups):
            message = "La mappa si popola all’avvio della cattura." if self._catalog is None else "Nessuna vista configurata."
            self._text(18, 19, message, width - 34, tokens.text_muted, _font(13))
        scene.setSceneRect(0, 0, width, max(top, 65))
        if self._current in nodes:
            self.ensureVisible(nodes[self._current], 0, 24)
        self.viewport().update()


class ProcessMap(QtWidgets.QWidget):
    def __init__(self, parent: QtWidgets.QWidget | None = None, *, debug: bool = False) -> None:
        super().__init__(parent)
        self._debug = debug
        self._job_id: str | None = None
        self._last_page: str | None = None
        self._last_entry: QtWidgets.QTreeWidgetItem | None = None
        self._entries_by_visit: dict[int, QtWidgets.QTreeWidgetItem] = {}
        self._running = False
        self._progress: dict[str, Any] = {}

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 20)
        layout.setSpacing(14)
        title = _label("Mappa del processo", self)
        title.setFont(_font(26, True))
        layout.addWidget(title)

        banner = Card(parent=self)
        banner.content.setSpacing(5)
        caption = _label("Schermata sul monitor", banner, muted=True)
        caption.setFont(_font(12, True))
        self._current = _label("In attesa della cattura", banner)
        self._current.setObjectName("processCurrent")
        self._current.setFont(_font(22, True))
        self._context = _label("", banner, muted=True)
        self._context.setObjectName("processContext")
        self._context.setMinimumHeight(18)
        for label in (caption, self._current, self._context):
            banner.content.addWidget(label)
        layout.addWidget(banner)

        panes = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal, self)
        panes.setChildrenCollapsible(False)
        panes.setHandleWidth(12)
        self._canvas = _ProcessCanvas(panes)
        timeline = Card("Cronologia", panes)
        timeline.setMinimumWidth(210)
        self._visits = QtWidgets.QTreeWidget(timeline)
        self._visits.setObjectName("processVisits")
        self._visits.setAccessibleName("Cronologia delle schermate osservate")
        self._visits.setHeaderLabels(["Ora", "Schermata"])
        self._visits.setRootIsDecorated(False)
        self._visits.setIndentation(0)
        self._visits.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self._visits.setAlternatingRowColors(True)
        self._visits.setUniformRowHeights(True)
        self._visits.setTextElideMode(QtCore.Qt.TextElideMode.ElideMiddle)
        self._visits.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._visits.header().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.Fixed)
        self._visits.setColumnWidth(0, 76)
        self._empty = _label("Le schermate osservate compariranno qui.", timeline, muted=True)
        timeline.content.addWidget(self._empty)
        timeline.content.addWidget(self._visits, 1)
        if debug:
            self._details = _label("", timeline)
            self._details.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
            panel = CollapsiblePanel("Diagnostica", self._details, timeline)
            panel.toggle_button.setToolTip("Mostra o nascondi i dettagli della schermata selezionata")
            timeline.content.addWidget(panel)
            self._visits.currentItemChanged.connect(self._show_diagnostics)
            self._show_diagnostics(None, None)
        panes.addWidget(self._canvas)
        panes.addWidget(timeline)
        panes.setSizes([650, 310])
        panes.setStretchFactor(0, 3)
        panes.setStretchFactor(1, 2)
        layout.addWidget(panes, 1)

    def set_running(self, running: bool) -> None:
        self._running = running
        self._show_current(None, "Riconoscimento in corso" if running else "Cattura terminata", None)
        self._canvas.update_map({**self._progress, "current_page": None})
        self._last_entry = None
        self._entries_by_visit.clear()

    def show_progress(self, job_id: str, progress: dict[str, Any]) -> None:
        if job_id != self._job_id:
            self._job_id = job_id
            self._last_page = None
            self._last_entry = None
            self._entries_by_visit.clear()
            self._visits.clear()
            self._empty.show()
        self._progress = progress
        if not self._running:
            return
        page = progress.get("current_page")
        status = progress.get("status", "recognizing")
        practice = progress.get("screen_practice_number")
        details = [VIEW_STATUS_LABELS.get(status, "")]
        if page and progress.get("practice_number") and not practice and not progress.get("browsing"):
            details.append("Pratica della schermata da verificare")
        if practice and progress.get("practice_status"):
            details.append(f"Stato PEF {progress['practice_status']}")
        if practice and progress.get("practice_phase"):
            details.append(f"Fase {progress['practice_phase']}")
        if progress.get("manual_route"):
            details.append("Vista impostata manualmente")
        self._show_current(page, _CAPTURE_STATUS.get(status, "Riconoscimento in corso"), practice, " · ".join(filter(None, details)))
        self._canvas.update_map(progress)
        if page or status in ("unrecognized", "paused", "error"):
            self._record_visit(page or _CAPTURE_STATUS[status], practice, progress)

    def _show_current(self, page: str | None, fallback: str, practice: str | None, detail: str = "") -> None:
        if page:
            self._last_page = page
        self._current.setText(page or fallback)
        context = [f"Pratica {practice}"] if practice and page else []
        if page and detail:
            context.append(detail)
        if not page and self._last_page:
            context.append(f"Ultima vista rilevata · {self._last_page}")
        self._context.setText(" · ".join(context))

    def _record_visit(self, title: str, practice: str | None, progress: dict[str, Any]) -> None:
        role = QtCore.Qt.ItemDataRole.UserRole
        last_entry = self._last_entry
        visit = progress.get("visit_id")
        if visit is not None:
            entry = self._entries_by_visit.get(visit)
        else:
            entry = last_entry
            if entry is not None:
                previous_practice = entry.data(1, role)
                if (entry.data(0, role) is not None or entry.text(1) != title or (
                    previous_practice and (progress.get("new_selection") or (practice and practice != previous_practice))
                )):
                    entry = None
        following = self._visits.currentItem() in (None, last_entry)
        if entry is None:
            observed_at = progress.get("observed_at")
            clock = datetime.now() if observed_at is None else datetime.fromtimestamp(observed_at)
            entry = QtWidgets.QTreeWidgetItem([clock.strftime("%H:%M:%S"), title])
            entry.setData(0, role, visit)
            entry.setSizeHint(0, QtCore.QSize(0, 32))
            self._visits.addTopLevelItem(entry)
            self._empty.hide()
            if visit is not None:
                self._entries_by_visit[visit] = entry
        self._last_entry = entry
        if following:
            self._visits.setCurrentItem(entry)
            self._visits.scrollToItem(entry)
        entry.setText(1, title)
        if visit is None:
            practice = practice or entry.data(1, role)
        entry.setData(1, role, practice)
        entry.setToolTip(1, f"{title}\nPratica {practice}" if practice else title)
        if self._debug:
            entry.setData(0, role + 1, self._diagnostics(progress, practice))
            if entry is self._visits.currentItem():
                self._show_diagnostics(entry, None)

    def _show_diagnostics(self, item: QtWidgets.QTreeWidgetItem | None,
                          previous: QtWidgets.QTreeWidgetItem | None) -> None:
        details = item.data(0, QtCore.Qt.ItemDataRole.UserRole + 1) if item else None
        self._details.setText(details or "Seleziona un passaggio nella cronologia.")

    def _diagnostics(self, progress: dict[str, Any], practice: str | None) -> str:
        route = progress.get("route_result")
        details = [f"Pratica {practice}"] if practice else []
        if progress.get("manual_route"):
            details.append("Vista selezionata manualmente")
        elif route is not None:
            details.append(f"Esito router · {route.page_type or 'nessuna vista assegnata'}")
            details.append(f"Punteggio · {route.confidence:.3f}")
            if route.margin is not None:
                details.append(f"Margine · {route.margin:.3f}")
            if route.runner_up:
                details.append(f"Secondo candidato · {route.runner_up}")
            if route.reason:
                details.append(f"Scarto · {route.reason}")
        return "\n".join(details) or "Nessun esito del router per questo passaggio."
