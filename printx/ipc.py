# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Single-instance support: `printx --open file` hands the file to an already running window."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

SERVER_NAME = "sayrin-printx-v1"


def forward(path: str, timeout_ms: int = 1500) -> bool:
    """Send a file path to the running instance. Returns False if none is running."""
    s = QLocalSocket()
    s.connectToServer(SERVER_NAME)
    if not s.waitForConnected(timeout_ms):
        return False
    s.write(path.encode("utf-8") + b"\n")
    s.flush()
    s.waitForBytesWritten(timeout_ms)
    s.disconnectFromServer()
    return True


class IpcServer(QObject):
    fileReceived = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        QLocalServer.removeServer(SERVER_NAME)          # stale socket from a crash
        self.server = QLocalServer(self)
        self.ok = self.server.listen(SERVER_NAME)
        self.server.newConnection.connect(self._new)

    def _new(self):
        while self.server.hasPendingConnections():
            sock = self.server.nextPendingConnection()
            sock.readyRead.connect(lambda s=sock: self._read(s))
            sock.disconnected.connect(sock.deleteLater)

    def _read(self, sock):
        data = bytes(sock.readAll()).decode("utf-8", "replace")
        for line in data.splitlines():
            if line.strip():
                self.fileReceived.emit(line.strip())
