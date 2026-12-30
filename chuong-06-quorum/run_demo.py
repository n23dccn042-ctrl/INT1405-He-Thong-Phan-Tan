#!/usr/bin/env python3
"""Run the quorum scenarios, print the trace and optionally save it."""

from __future__ import annotations

import argparse
from pathlib import Path

from quorum_kv import (
    InvalidQuorumError,
    QuorumConfig,
    QuorumStore,
    QuorumUnavailableError,
)

CONFIGS = [
    ("Read-heavy (ROWA)", 5, 1, 5),
    ("Read-leaning", 5, 2, 4),
    ("Balanced / write-optimal", 5, 3, 3),
    ("Write-heavy, NW too small", 5, 5, 1),
    ("Stale-read risk", 5, 2, 3),
    ("Both rules broken", 5, 2, 2),
]


def check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(f"Scenario failed: {message}")


def run_demo() -> str:
    out: list[str] = []
    emit = out.append

    emit("=== 1. Gifford validator (N = 5) ===")
    emit(f"{'Configuration':<27}{'NR':>3}{'NW':>4}  {'Verdict':<8} Detail")
    for label, n, nr, nw in CONFIGS:
        config = QuorumConfig(n, nr, nw)
        detail = "; ".join(config.violations()) or (
            f"tolerates {config.read_fault_tolerance} crash(es) for reads, "
            f"{config.write_fault_tolerance} for writes"
        )
        emit(f"{label:<27}{nr:>3}{nw:>4}  {'VALID' if config.valid else 'INVALID':<8} {detail}")

    emit("\n=== 2. Read-heavy: NR=1, NW=5 ===")
    store = QuorumStore(QuorumConfig(5, 1, 5), emit)
    store.write("course", "INT1405")
    check(store.read("course") == (1, "INT1405"), "read-heavy read")
    store.set_alive(["R1"], False)
    try:
        store.write("course", "blocked")
    except QuorumUnavailableError as error:
        emit(f"[CHECK] One crash blocks writes: {error}")
    else:
        raise RuntimeError("write must be rejected")
    check(store.read("course") == (1, "INT1405"), "read survives crash")
    emit("[CHECK] PASS: reads still work and the rejected write left no trace")

    emit("\n=== 3. Balanced: NR=3, NW=3, with crashes and recovery ===")
    store = QuorumStore(QuorumConfig(5, 3, 3), emit)
    store.write("x", "old")
    store.set_alive(["R1", "R2"], False)
    store.write("x", "new")
    check(store.read("x") == (2, "new"), "read with two crashes")
    store.set_alive(["R1", "R2"], True)
    store.set_alive(["R4", "R5"], False)
    check(store.read("x") == (2, "new"), "stale replicas are outvoted")
    emit("[CHECK] PASS: recovered R1, R2 are stale but the highest version wins")
    store.set_alive(["R3"], False)
    try:
        store.read("x")
    except QuorumUnavailableError as error:
        emit(f"[CHECK] Three crashes stop the service: {error}")
    else:
        raise RuntimeError("read must be rejected")

    emit("\n=== 4. Why the rules matter (validation deliberately disabled) ===")
    try:
        QuorumStore(QuorumConfig(5, 2, 3))
    except InvalidQuorumError as error:
        emit(f"[CHECK] Normally refused: {error}")
    unsafe = QuorumStore(QuorumConfig(5, 2, 3), emit, enforce=False)
    unsafe.write("x", "fresh")
    check(unsafe.read("x") == (0, None), "stale read demonstrated")
    emit("[ANOMALY] NR + NW = N: the read missed a completed write")

    unsafe = QuorumStore(QuorumConfig(5, 4, 2), emit, enforce=False)
    unsafe.write("x", "from client A")
    unsafe.set_alive(["R1", "R2"], False)
    unsafe.write("x", "from client B")
    unsafe.set_alive(["R1", "R2"], True)
    versions = {r.data["x"] for r in unsafe.replicas if "x" in r.data}
    check(versions == {(1, "from client A"), (1, "from client B")}, "conflict demonstrated")
    emit("[ANOMALY] NW <= N/2: two different values both have version 1")

    emit("\n=== 5. Workload cost in replica contacts (100 operations) ===")
    workloads = [("95% read", 95, 5), ("50/50", 50, 50), ("95% write", 5, 95)]
    valid = [(nr, nw) for _, _, nr, nw in CONFIGS if QuorumConfig(5, nr, nw).valid]
    emit(f"{'Workload':<12}" + "".join(f"{f'NR={r},NW={w}':>12}" for r, w in valid) + "  Best")
    for label, reads, writes in workloads:
        costs = [QuorumConfig(5, nr, nw).cost(reads, writes) for nr, nw in valid]
        best = [f"NR={r},NW={w}" for (r, w), c in zip(valid, costs) if c == min(costs)]
        winner = "tie" if len(best) > 1 else best[0]
        emit(f"{label:<12}" + "".join(f"{c:>12}" for c in costs) + f"  {winner}")
    emit("\nAll scenarios passed.")
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="also save the trace to this file")
    args = parser.parse_args()
    trace = run_demo()
    print(trace, end="")
    if args.output:
        args.output.write_text(trace, encoding="utf-8")


if __name__ == "__main__":
    main()
