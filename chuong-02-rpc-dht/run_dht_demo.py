#!/usr/bin/env python3
"""Start real DHT node processes and message a node before and after it moves."""

from __future__ import annotations

import argparse
import socket
import subprocess
import sys
import time
from pathlib import Path

from client import lookup
from mini_dht import hash_id, rpc

HERE = Path(__file__).resolve().parent


def free_ports(count: int) -> list[int]:
    sockets = [socket.socket() for _ in range(count)]
    try:
        for sock in sockets:
            sock.bind(("127.0.0.1", 0))
        return [sock.getsockname()[1] for sock in sockets]
    finally:
        for sock in sockets:
            sock.close()


def start(name: str, port: int, seeds: list[int]) -> subprocess.Popen:
    command = [sys.executable, "-u", str(HERE / "mini_dht.py"), "--name", name, "--port", str(port)]
    for seed in seeds:
        command += ["--seed", f"127.0.0.1:{seed}"]
    return subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def wait_registered(name: str, port: int, via: int) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            if lookup([("127.0.0.1", via)], name)["record"]["port"] == port:
                return
        except (OSError, RuntimeError):
            pass
        time.sleep(0.05)
    raise TimeoutError(f"{name} did not register on port {port}")


def stop(process: subprocess.Popen) -> str:
    process.terminate()
    return process.communicate(timeout=5)[0]


def run_demo() -> str:
    out: list[str] = []
    a, b, g, g_new = free_ports(4)
    nodes: dict[str, subprocess.Popen] = {}

    def send(seeds: list[int], text: str) -> None:
        found = lookup([("127.0.0.1", p) for p in seeds], "gamma")
        record = found["record"]
        reply = rpc((record["host"], record["port"]), {"action": "MESSAGE", "from": "client", "text": text})
        out.append(f"[LOOKUP] gamma via ring path {found['path']} -> {record['host']}:{record['port']}")
        if reply != {"ok": True, "delivered_to": "gamma"}:
            raise RuntimeError(f"Message was not delivered: {reply}")
        out.append(f"[CLIENT] {text!r} delivered to {reply['delivered_to']}")

    try:
        out.append("=== 1. Three node processes join the Chord ring (2^8 IDs) ===")
        for name, port, seeds in [("alpha", a, []), ("beta", b, [a]), ("gamma", g, [a, b])]:
            nodes[name] = start(name, port, seeds)
            wait_registered(name, port, via=port)
            out.append(f"[NODE]   {name:<5} id={hash_id(name):<3} port={port}")
        out.append("\n=== 2. Resolve the flat name, then send a message ===")
        send([a, b], "hello through the DHT")
        out.append("\n=== 3. gamma moves to a new address, its name is unchanged ===")
        old_log = stop(nodes.pop("gamma"))
        nodes["gamma"] = start("gamma", g_new, [a, b])
        wait_registered("gamma", g_new, via=a)
        out.append(f"[NODE]   gamma port {g} -> {g_new}")
        send([a, b], "still reachable after moving")
        out.append("\n=== 4. Bootstrap node alpha fails, the client uses beta ===")
        stop(nodes.pop("alpha"))
        send([a, b], "alpha is down, still delivered")
        new_log = stop(nodes.pop("gamma"))
        received = [x for x in (old_log + new_log).splitlines() if x.startswith("MESSAGE")]
        if len(received) != 3:
            raise RuntimeError(f"gamma received {len(received)} messages, expected 3")
        out.append("\n=== Output printed by the gamma processes ===")
        out.extend(received)
        out.append("\nAll checks passed.")
    finally:
        for process in nodes.values():
            stop(process)
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    trace = run_demo()
    print(trace, end="")
    if options.output:
        options.output.write_text(trace, encoding="utf-8")
