"""Single-instance application guard using Qt local IPC sockets."""

from __future__ import annotations

import getpass
import logging
import re

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

logger = logging.getLogger(__name__)

ACTIVATE_MESSAGE = b"ACTIVATE\n"


def default_instance_key(app_name: str = "MayaKannan") -> str:
    """Build a stable, per-user IPC server name."""
    raw_user = getpass.getuser()
    safe_user = re.sub(r"[^A-Za-z0-9_-]", "_", raw_user)
    return f"{app_name}-{safe_user}-SingleInstance"


class SingleInstanceGuard(QObject):
    """Prevents multiple MayaKannan instances and forwards activation requests."""

    activation_requested = Signal()

    def __init__(self, key: str | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.key = key or default_instance_key()
        self._server: QLocalServer | None = None
        self._is_primary = False
        self._buffers: dict[QLocalSocket, bytearray] = {}

    @property
    def is_primary(self) -> bool:
        return self._is_primary

    def acquire(self, notify_existing: bool = True, timeout_ms: int = 500) -> bool:
        """Acquire primary lock. Returns False if another instance is already active."""
        probe = QLocalSocket()
        probe.connectToServer(self.key)
        if probe.waitForConnected(timeout_ms):
            if notify_existing:
                probe.write(ACTIVATE_MESSAGE)
                probe.flush()
                probe.waitForBytesWritten(timeout_ms)
            probe.disconnectFromServer()
            probe.waitForDisconnected(200)
            probe.deleteLater()
            logger.info("Detected existing instance on %s; forwarded activation.", self.key)
            self._is_primary = False
            return False
        probe.deleteLater()

        # No live listener; clean up any stale socket left by an unclean exit.
        QLocalServer.removeServer(self.key)
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not server.listen(self.key):
            logger.warning("Failed to listen on %s: %s", self.key, server.errorString())
            self._is_primary = False
            return False

        server.newConnection.connect(self._handle_new_connection)
        self._server = server
        self._is_primary = True
        return True

    def _handle_new_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            if socket is None:
                continue
            self._buffers[socket] = bytearray()
            socket.readyRead.connect(self._on_ready_read)
            socket.disconnected.connect(self._on_disconnected)
            self._consume_socket(socket)

    def _on_ready_read(self) -> None:
        sender = self.sender()
        if isinstance(sender, QLocalSocket):
            self._consume_socket(sender)

    def _on_disconnected(self) -> None:
        sender = self.sender()
        if isinstance(sender, QLocalSocket):
            self._consume_socket(sender)
            self._buffers.pop(sender, None)
            sender.deleteLater()

    def _consume_socket(self, socket: QLocalSocket) -> None:
        buf = self._buffers.get(socket)
        if buf is None:
            return
        if socket.bytesAvailable() > 0:
            buf.extend(bytes(socket.readAll()))
        text = buf.decode("utf-8", errors="ignore").strip()
        if text == "ACTIVATE":
            self._buffers.pop(socket, None)
            logger.info("Received activation request from secondary launch.")
            self.activation_requested.emit()
            if socket.state() == QLocalSocket.LocalSocketState.ConnectedState:
                socket.disconnectFromServer()

    def release(self) -> None:
        """Stop listening and remove the IPC endpoint cleanly."""
        self._buffers.clear()
        if self._server is not None:
            self._server.close()
            self._server = None
        if self._is_primary:
            QLocalServer.removeServer(self.key)
            self._is_primary = False
