#!/usr/bin/env python3
"""Measure the avoided WAN delay and prove the server rejects tampered requests."""

from __future__ import annotations

import argparse
import http.client
import json
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import server

GOOD = {"name": "Ada", "email": "ada@example.com", "password": "password1"}
BAD = {"name": "A", "email": "wrong", "password": "short"}


class QuietHandler(server.LabRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


def post(port: int, data: object) -> tuple[int, dict, float]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    started = time.perf_counter()
    try:
        connection.request("POST", "/api/register", json.dumps(data), {"Content-Type": "application/json"})
        response = connection.getresponse()
        return response.status, json.loads(response.read()), (time.perf_counter() - started) * 1000
    finally:
        connection.close()


def simulate(port: int, local_validation: bool, attempts: list[dict]) -> tuple[int, float]:
    """Submit each attempt; return (HTTP requests, total wait in ms)."""
    requests, started = 0, time.perf_counter()
    for data in attempts:
        # Python stand-in for the identical JavaScript rules in public/index.html.
        if local_validation and server.validate_registration(data):
            continue
        post(port, data)
        requests += 1
    return requests, (time.perf_counter() - started) * 1000


def run(delay_ms: int) -> str:
    server.WAN_DELAY_MS = delay_ms
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    port = httpd.server_address[1]
    lines = [f"Simulated WAN delay: {delay_ms} ms", "", "=== 3 faulty submissions, then 1 valid ==="]
    try:
        attempts = [BAD, BAD, BAD, GOOD]
        slow_requests, slow = simulate(port, False, attempts)
        fast_requests, fast = simulate(port, True, attempts)
        lines.append(f"{'Mode':<18}{'Requests':>9}{'Total wait':>14}")
        lines.append(f"{'Server-only':<18}{slow_requests:>9}{slow:>11.0f} ms")
        lines.append(f"{'Local + server':<18}{fast_requests:>9}{fast:>11.0f} ms")
        lines.append(f"Saved: {slow - fast:.0f} ms and {slow_requests - fast_requests} round trips")
        if (slow_requests, fast_requests) != (4, 1) or slow <= fast:
            raise RuntimeError("Unexpected measurement")

        lines += ["", "=== Tampered client: browser checks bypassed, sent straight to the API ==="]
        cases = [
            ("All fields invalid", BAD, 422),
            ("Missing fields", {}, 422),
            ("Wrong JSON types", {"name": ["Ada"], "email": 1, "password": None}, 422),
            ("Not a JSON object", [GOOD], 400),
            ("Valid data", GOOD, 201),
        ]
        for label, data, expected in cases:
            status, _, _ = post(port, data)
            lines.append(f"{label:<20} -> HTTP {status}")
            if status != expected:
                raise RuntimeError(f"{label}: expected {expected}, got {status}")
    finally:
        httpd.shutdown()
        httpd.server_close()
    return "\n".join(lines + ["", "All checks passed."]) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delay", type=int, default=1200, help="simulated WAN delay in ms")
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    trace = run(options.delay)
    print(trace, end="")
    if options.output:
        options.output.write_text(trace, encoding="utf-8")
