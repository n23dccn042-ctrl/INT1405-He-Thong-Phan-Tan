#!/usr/bin/env python3
"""Minimal RPC: shared interface, client stub, server stub, TCP transport.

Wire format: a 4-byte big-endian length followed by a UTF-8 JSON body.
"""

from __future__ import annotations

import itertools
import json
import socket
import socketserver
import struct
from typing import Any, Callable

MAX_MESSAGE = 1_000_000

# Interface shared by both stubs: procedure -> ordered parameter types.
INTERFACE: dict[str, tuple[type, ...]] = {
    "add": (int, int),
    "divide": (int, int),
    "resolve": (str,),
}


class RPCError(Exception):
    """An error reported by the remote procedure or by the protocol."""


def check_args(method: str, args: list[Any]) -> None:
    if method not in INTERFACE:
        raise RPCError(f"unknown procedure: {method}")
    expected = INTERFACE[method]
    # type() rather than isinstance(): bool must not pass as int.
    if len(args) != len(expected) or any(type(a) is not t for a, t in zip(args, expected)):
        names = ", ".join(t.__name__ for t in expected)
        raise RPCError(f"{method} expects ({names})")


def marshal(message: dict[str, Any]) -> bytes:
    body = json.dumps(message, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if len(body) > MAX_MESSAGE:
        raise RPCError("message too large")
    return struct.pack("!I", len(body)) + body


def _read_exact(sock: socket.socket, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:  # TCP is a byte stream, so one recv may be partial
        part = sock.recv(size - len(data))
        if not part:
            raise ConnectionError("peer closed the connection")
        data += part
    return bytes(data)


def unmarshal_from(sock: socket.socket) -> dict[str, Any]:
    (size,) = struct.unpack("!I", _read_exact(sock, 4))
    if size > MAX_MESSAGE:
        raise RPCError("message too large")
    message = json.loads(_read_exact(sock, size))
    if not isinstance(message, dict):
        raise RPCError("message must be an object")
    return message


class ClientStub:
    """Makes remote procedures look like local methods: stub.add(2, 3)."""

    def __init__(
        self,
        address: tuple[str, int],
        timeout: float = 2.0,
        trace: Callable[[str], None] = lambda _line: None,
    ) -> None:
        self._address = address
        self._timeout = timeout
        self._trace = trace
        self._ids = itertools.count(1)

    def __getattr__(self, method: str) -> Callable[..., Any]:
        if method not in INTERFACE:
            raise AttributeError(method)
        return lambda *args: self._call(method, list(args))

    def _call(self, method: str, args: list[Any]) -> Any:
        check_args(method, args)
        request_id = next(self._ids)
        self._trace(f"[CLIENT]      call {method}({', '.join(map(repr, args))})")
        wire = marshal({"id": request_id, "method": method, "args": args})
        self._trace(f"[CLIENT STUB] marshal -> {len(wire)} bytes: {wire[:4].hex()} | {wire[4:].decode()}")
        with socket.create_connection(self._address, timeout=self._timeout) as sock:
            sock.sendall(wire)
            reply = unmarshal_from(sock)
        self._trace(f"[CLIENT STUB] unmarshal <- {json.dumps(reply, ensure_ascii=False)}")
        if reply.get("id") != request_id:
            raise RPCError("reply does not match the request")
        if "error" in reply:
            raise RPCError(reply["error"])
        return reply["result"]


class _ServerStub(socketserver.BaseRequestHandler):
    """Unmarshals a request, calls the real procedure, marshals the reply."""

    def handle(self) -> None:
        server: RPCServer = self.server  # type: ignore[assignment]
        self.request.settimeout(5)
        request_id = None
        try:
            request = unmarshal_from(self.request)
            request_id, method, args = request.get("id"), request.get("method"), request.get("args")
            if not isinstance(method, str) or not isinstance(args, list):
                raise RPCError("malformed request")
            check_args(method, args)
            server.trace(f"[SERVER STUB] unmarshal -> dispatch {method}{tuple(args)}")
            reply = {"id": request_id, "result": server.procedures[method](*args)}
        except (OSError, struct.error):
            return  # broken connection: nobody is waiting for a reply
        except Exception as error:  # report remotely instead of killing the server
            reply = {"id": request_id, "error": f"{type(error).__name__}: {error}"}
        server.trace(f"[SERVER STUB] marshal reply {json.dumps(reply, ensure_ascii=False)}")
        self.request.sendall(marshal(reply))


class RPCServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        address: tuple[str, int],
        procedures: dict[str, Callable[..., Any]],
        trace: Callable[[str], None] = lambda _line: None,
    ) -> None:
        if set(procedures) != set(INTERFACE):
            raise ValueError("procedures must implement the whole interface")
        self.procedures = procedures
        self.trace = trace
        super().__init__(address, _ServerStub)


NAMES = {"printer1.cs.vu.nl": "192.168.1.5", "máy-chủ.ptit": "10.0.0.7"}


def _resolve(name: str) -> str:
    if name not in NAMES:
        raise LookupError(f"name not found: {name}")
    return NAMES[name]


PROCEDURES: dict[str, Callable[..., Any]] = {
    "add": lambda a, b: a + b,
    "divide": lambda a, b: a / b,
    "resolve": _resolve,
}
