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
    # wait until the running window confirms it read the path; closing earlier can drop the data on Windows
    s.waitForReadyRead(timeout_ms)
    s.disconnectFromServer()
    if s.state() != QLocalSocket.UnconnectedState:
        s.waitForDisconnected(timeout_ms)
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
            sock.setProperty("buf", b"")
            sock.readyRead.connect(lambda s=sock: self._read(s))
            sock.disconnected.connect(lambda s=sock: self._closed(s))
            if sock.bytesAvailable():
                self._read(sock)

    def _read(self, sock):
        buf = (sock.property("buf") or b"") + bytes(sock.readAll())
        *lines, rest = buf.split(b"\n")
        sock.setProperty("buf", rest)
        for line in lines:
            text = line.decode("utf-8", "replace").strip()
            if text:
                if sock.state() == QLocalSocket.ConnectedState:
                    sock.write(b"ok\n")          # acknowledge, so the sender may close
                    sock.flush()
                self.fileReceived.emit(text)

    def _closed(self, sock):
        try:
            if sock.property("done"):
                return
        except RuntimeError:                      # socket already deleted (application closing)
            return
        sock.setProperty("done", True)
        self._read(sock)
        rest = (sock.property("buf") or b"").decode("utf-8", "replace").strip()
        if rest:                                  # last line without a newline
            self.fileReceived.emit(rest)
        sock.setProperty("buf", b"")
        sock.deleteLater()
