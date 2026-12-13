"""Single-instance wake channel using QLockFile + Qt local sockets / named pipes.

Top-level and free of `ui`/`extraction` imports so edge_agent.main() can wake an
already-running tray daemon before touching preflight or the recovery lock.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import tempfile
from typing import Optional

from PyQt6 import QtCore, QtNetwork

_WAKE_CMD = b"SHOW\n"
_ACK_REPLY = b"OK\n"
_MAX_PAYLOAD = 64
_PING_TIMEOUT_MS = 400
_CLIENT_IDLE_TIMEOUT_MS = 500
_WAKE_RETRIES = 3


def server_name_for(key: str) -> str:
    """Deterministic per-directory IPC endpoint name (case/slash normalized)."""
    normalized = os.path.normcase(os.path.abspath(key))
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
    return f"bper-edge-agent-{digest}"


class SingleInstanceGuard(QtCore.QObject):
    """Ensure one Edge Agent runs per recovery directory; wake the running one on relaunch."""

    activation_requested = QtCore.pyqtSignal()

    def __init__(self, key: str, parent: Optional[QtCore.QObject] = None) -> None:
        super().__init__(parent)
        self.server_name = server_name_for(key)
        lock_path = Path(tempfile.gettempdir()) / f"{self.server_name}.lock"
        self._lock = QtCore.QLockFile(str(lock_path))
        self._lock.setStaleLockTime(0)
        self._server: Optional[QtNetwork.QLocalServer] = None

    def try_acquire(self) -> bool:
        """Return True if this process owns the instance; False if another live instance exists."""
        if not self._lock.tryLock(0):
            # Another live process holds the lock (either running or still booting preflight).
            for _ in range(_WAKE_RETRIES):
                if self._ping_existing():
                    break
            return False

        # Lock is exclusively owned by this process: safe to clean any leftover crashed socket.
        QtNetwork.QLocalServer.removeServer(self.server_name)
        server = QtNetwork.QLocalServer(self)
        server.setSocketOptions(QtNetwork.QLocalServer.SocketOption.UserAccessOption)
        if not server.listen(self.server_name):
            server.deleteLater()
            return True
        server.newConnection.connect(self._on_new_connection)
        self._server = server
        return True

    def _ping_existing(self) -> bool:
        socket = QtNetwork.QLocalSocket()
        loop = QtCore.QEventLoop()
        buffer = bytearray()
        acked = False
        done = False

        def finish(ok: bool) -> None:
            nonlocal acked, done
            if done:
                return
            done = True
            acked = ok
            loop.quit()

        def on_connected() -> None:
            socket.write(_WAKE_CMD)
            socket.flush()

        def on_ready_read() -> None:
            remaining = _MAX_PAYLOAD - len(buffer)
            if remaining > 0:
                buffer.extend(bytes(socket.read(remaining)))
            if buffer.startswith(b"OK"):
                finish(True)
            elif len(buffer) >= _MAX_PAYLOAD or b"\n" in buffer:
                finish(False)

        socket.connected.connect(on_connected)
        socket.readyRead.connect(on_ready_read)
        socket.errorOccurred.connect(lambda _err: finish(False))
        socket.disconnected.connect(lambda: finish(acked))

        timer = QtCore.QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: finish(False))
        timer.start(_PING_TIMEOUT_MS)

        socket.connectToServer(self.server_name)
        if not done:
            loop.exec()
        timer.stop()
        socket.abort()
        socket.deleteLater()
        return acked

    def _on_new_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            client = self._server.nextPendingConnection()
            if client is None:
                continue
            self._attach_client(client)

    def _attach_client(self, client: QtNetwork.QLocalSocket) -> None:
        buffer = bytearray()
        handled = [False]
        idle_timer = QtCore.QTimer(client)
        idle_timer.setSingleShot(True)
        idle_timer.timeout.connect(client.abort)
        idle_timer.start(_CLIENT_IDLE_TIMEOUT_MS)

        def handle_read() -> None:
            if handled[0]:
                return
            remaining = _MAX_PAYLOAD - len(buffer)
            if remaining > 0:
                buffer.extend(bytes(client.read(remaining)))
            if b"\n" not in buffer and len(buffer) < _MAX_PAYLOAD:
                return
            handled[0] = True
            idle_timer.stop()
            activate = bytes(buffer).strip() == b"SHOW"
            if activate:
                client.write(_ACK_REPLY)
                client.flush()
            # The operator dialog runs a nested event loop that can delete the socket.
            client.disconnectFromServer()
            if activate:
                self.activation_requested.emit()

        client.readyRead.connect(handle_read)
        client.disconnected.connect(idle_timer.stop)
        client.disconnected.connect(client.deleteLater)
        if client.bytesAvailable() > 0:
            handle_read()

    def close(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server.deleteLater()
            self._server = None
            QtNetwork.QLocalServer.removeServer(self.server_name)
        if self._lock.isLocked():
            self._lock.unlock()
