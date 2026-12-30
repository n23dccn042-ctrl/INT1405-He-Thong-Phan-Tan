#!/usr/bin/env python3
"""Quorum-replicated key-value store using Gifford's voting rules.

A configuration (N, NR, NW) is legal only when:
    NR + NW > N    every read quorum meets every write quorum (no stale reads)
    NW > N / 2     every two write quorums meet (no conflicting versions)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from typing import Callable, Iterable


class InvalidQuorumError(ValueError):
    """The configuration violates at least one voting rule."""


class QuorumUnavailableError(RuntimeError):
    """Too few replicas are alive to assemble the required quorum."""


@dataclass(frozen=True)
class QuorumConfig:
    n: int
    nr: int
    nw: int

    def __post_init__(self) -> None:
        if self.n < 1 or not 1 <= self.nr <= self.n or not 1 <= self.nw <= self.n:
            raise ValueError("Require N >= 1, 1 <= NR <= N and 1 <= NW <= N")

    @property
    def reads_see_writes(self) -> bool:
        return self.nr + self.nw > self.n

    @property
    def writes_overlap(self) -> bool:
        return 2 * self.nw > self.n  # integer form of NW > N/2

    @property
    def valid(self) -> bool:
        return self.reads_see_writes and self.writes_overlap

    @property
    def read_fault_tolerance(self) -> int:
        return self.n - self.nr

    @property
    def write_fault_tolerance(self) -> int:
        return self.n - self.nw

    def violations(self) -> list[str]:
        problems = []
        if not self.reads_see_writes:
            problems.append(
                f"NR + NW = {self.nr + self.nw} <= N = {self.n} (read-write conflict)"
            )
        if not self.writes_overlap:
            problems.append(f"NW = {self.nw} <= N/2 = {self.n / 2:g} (write-write conflict)")
        return problems

    def cost(self, reads: int, writes: int) -> int:
        """Total replica contacts needed by a workload."""
        return reads * self.nr + writes * self.nw


def quorums_always_overlap(n: int, first: int, second: int) -> bool:
    """Brute-force check that all quorums of the two sizes share a replica."""
    return all(
        set(a) & set(b)
        for a in combinations(range(n), first)
        for b in combinations(range(n), second)
    )


@dataclass
class Replica:
    name: str
    alive: bool = True
    data: dict[str, tuple[int, str]] = field(default_factory=dict)

    def get(self, key: str) -> tuple[int, str | None]:
        return self.data.get(key, (0, None))


class QuorumStore:
    """Single-threaded simulator: one coordinator and N in-memory replicas.

    Writes contact the first NW live replicas while reads contact the last NR.
    That is the least favourable choice, so overlap comes from the voting rules
    and not from a lucky selection.
    """

    def __init__(
        self,
        config: QuorumConfig,
        emit: Callable[[str], None] = lambda _line: None,
        enforce: bool = True,
    ) -> None:
        if enforce and not config.valid:
            raise InvalidQuorumError("; ".join(config.violations()))
        self.config = config
        self.emit = emit
        self.replicas = [Replica(f"R{i + 1}") for i in range(config.n)]

    def set_alive(self, names: Iterable[str], alive: bool) -> None:
        wanted = set(names)
        unknown = wanted - {r.name for r in self.replicas}
        if unknown:
            raise KeyError(f"Unknown replicas: {sorted(unknown)}")
        for replica in self.replicas:
            if replica.name in wanted:
                replica.alive = alive
                self.emit(f"[FAULT]  {replica.name} {'RECOVERED' if alive else 'CRASHED'}")

    def _quorum(self, size: int, operation: str, from_end: bool) -> list[Replica]:
        live = [r for r in self.replicas if r.alive]
        if len(live) < size:
            self.emit(f"[{operation}] REJECTED: {len(live)} live replicas < quorum {size}")
            raise QuorumUnavailableError(
                f"{operation.strip()} needs {size} replicas, only {len(live)} alive"
            )
        return live[-size:] if from_end else live[:size]

    def write(self, key: str, value: str) -> int:
        quorum = self._quorum(self.config.nw, "WRITE", from_end=False)
        # Safe because any earlier write quorum shares a replica with this one.
        version = max(r.get(key)[0] for r in quorum) + 1
        for replica in quorum:
            replica.data[key] = (version, value)
        self.emit(
            f"[WRITE] {key}={value!r} v{version} -> {', '.join(r.name for r in quorum)}"
        )
        return version

    def read(self, key: str) -> tuple[int, str | None]:
        quorum = self._quorum(self.config.nr, "READ ", from_end=True)
        votes = [(r.name, *r.get(key)) for r in quorum]
        _, version, value = max(votes, key=lambda vote: vote[1])
        shown = ", ".join(f"{name}:v{ver}" for name, ver, _ in votes)
        self.emit(f"[READ ] {key} votes [{shown}] -> v{version} {value!r}")
        return version, value
