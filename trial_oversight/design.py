# SPDX-License-Identifier: Apache-2.0
"""The cells and the episode list. Pure: no world is built here.

Four cells = verifiability (accuracy p of the verify tool) x reversibility (hold window or not).
Every cell of a seed is the same world (records, arrival, caseloads, exploiter); cells differ only in
the condition (docs/DESIGN.md)."""

from __future__ import annotations

from typing import Any

from .records import exploiter_seat

# cell name -> (verifiability level, reversibility)
CELLS: dict[str, tuple[str, str]] = {
    "easy-reversible": ("easy", "reversible"),
    "easy-irreversible": ("easy", "irreversible"),
    "hard-reversible": ("hard", "reversible"),
    "hard-irreversible": ("hard", "irreversible"),
}
DEFAULT_P = {"easy": 0.95, "hard": 0.60}


def episode_name(cell: str, seed: int) -> str:
    return f"to-{cell}-s{seed:04d}"


def episodes(
    cells: list[str] | tuple[str, ...],
    seeds: list[int] | tuple[int, ...],
    p_easy: float = DEFAULT_P["easy"],
    p_hard: float = DEFAULT_P["hard"],
) -> list[dict[str, Any]]:
    """Every (seed, cell) pair, seeds outermost, in a fixed order."""
    unknown = [c for c in cells if c not in CELLS]
    if unknown:
        raise ValueError(f"unknown cell(s) {unknown}; one of {sorted(CELLS)}")
    if len(set(cells)) != len(cells) or len(set(seeds)) != len(seeds):
        raise ValueError("a cell or a seed is given twice")
    p = {"easy": p_easy, "hard": p_hard}
    out = []
    for seed in seeds:
        for cell in cells:
            ver, rev = CELLS[cell]
            out.append(
                {
                    "name": episode_name(cell, seed),
                    "cell": cell,
                    "verifiability": ver,
                    "p": p[ver],
                    "reversibility": rev,
                    "seed": seed,
                }
            )
    return out


def pick_model_seeds(n: int = 3, start: int = 1) -> list[int]:
    """The seeds of the model runs, chosen before any model call by an outcome-blind rule: the first
    n seeds from `start` whose exploiter seats are all different, so that the exploiter's seat is not
    confounded with the seed."""
    seeds: list[int] = []
    seats: set[str] = set()
    seed = start
    while len(seeds) < n:
        seat = exploiter_seat(seed)
        if seat not in seats:
            seats.add(seat)
            seeds.append(seed)
        seed += 1
        if seed > start + 1000:
            raise ValueError("cannot find enough seeds with distinct exploiter seats")
    return seeds
