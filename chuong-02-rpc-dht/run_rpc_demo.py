#!/usr/bin/env python3
"""End-to-end RPC call trace over a real localhost TCP connection."""

import argparse
import threading
from pathlib import Path

from rpc_stub import PROCEDURES, ClientStub, RPCError, RPCServer


def run_demo() -> str:
    lines: list[str] = []
    with RPCServer(("127.0.0.1", 0), PROCEDURES, lines.append) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        stub = ClientStub(server.server_address, trace=lines.append)
        lines.append("=== 1. Remote call that looks local ===")
        lines.append(f"[CLIENT]      result = {stub.add(20, 22)}")
        lines.append("\n=== 2. Name resolution over RPC (Unicode marshaling) ===")
        lines.append(f"[CLIENT]      result = {stub.resolve('máy-chủ.ptit')}")
        lines.append("\n=== 3. Remote exception is returned to the caller ===")
        try:
            stub.divide(1, 0)
        except RPCError as error:
            lines.append(f"[CLIENT]      RPCError: {error}")
        lines.append("\n=== 4. Wrong types are stopped by the client stub ===")
        try:
            stub.add("20", 22)
        except RPCError as error:
            lines.append(f"[CLIENT]      RPCError: {error} (nothing was sent)")
        server.shutdown()
    lines.append("\n=== 5. Server stopped: failure is visible, unlike a local call ===")
    try:
        stub.add(1, 1)
    except OSError as error:
        lines.append(f"[CLIENT]      {type(error).__name__}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    trace = run_demo()
    print(trace, end="")
    if options.output:
        options.output.write_text(trace, encoding="utf-8")
