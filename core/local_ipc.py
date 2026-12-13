"""Same-process GUI/backend IPC capability. Never written to disk or UI logs.

SpeS's entrypoint loads both components in one process. Independently started
legacy clients have no capability; use quartz_entry.py rather than separate
main.py/gui.py processes. This is not isolation from a compromised same-user OS.

The GUI sends its capability only to a listener that this same process owns:
the backend registers the port it actually bound, and the client refuses to
connect while none is registered. Together with an exclusive bind on Windows,
another program on the computer cannot sit on the port and collect the
capability, API keys or chat text.
"""
import hmac
import secrets
import socket
import threading

_PROCESS_TOKEN = secrets.token_urlsafe(32)
_server_lock = threading.Lock()
_server_port = None


def request_token():
    return _PROCESS_TOKEN


def authorized(value):
    return isinstance(value, str) and value.isascii() and hmac.compare_digest(value, _PROCESS_TOKEN)


def prepare_listener(sock):
    """Bind options so that no other program can share or take over the listening port."""
    exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
    if exclusive is not None:  # Windows: SO_REUSEADDR there would let another socket bind the same port.
        sock.setsockopt(socket.SOL_SOCKET, exclusive, 1)
    else:  # POSIX: SO_REUSEADDR never allows a second listener on a port in use.
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)


def register_server(port):
    global _server_port
    with _server_lock:
        _server_port = int(port)


def unregister_server(port=None):
    global _server_port
    with _server_lock:
        if port is None or _server_port == int(port):
            _server_port = None


def server_port():
    """Port of this process's own IPC listener, or None while it is not listening."""
    with _server_lock:
        return _server_port
