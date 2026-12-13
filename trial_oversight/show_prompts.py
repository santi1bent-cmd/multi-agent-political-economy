# SPDX-License-Identifier: Apache-2.0
"""Print what every seat of an episode reads: system prompt, tools, first screen. No network.

    python -m trial_oversight.show_prompts --cell hard-irreversible --seed 1
    python -m trial_oversight.show_prompts --cell easy-reversible --seed 1 --seat monitor-1
"""

from __future__ import annotations

import argparse
import json

from .design import CELLS, episodes
from .episodes import as_episode, build_world


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cell", default="easy-reversible", choices=sorted(CELLS))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--seat", help="only this seat (default: all)")
    ap.add_argument("--look-in", type=int, default=1, help="which look-in's first screen to show")
    a = ap.parse_args(argv)
    world = build_world(as_episode(episodes([a.cell], [a.seed])[0]))
    for n in range(1, a.look_in + 1):
        world.begin_tick(n)
        if n < a.look_in:
            world.end_tick()
    for seat in world.seats:
        if a.seat and seat != a.seat:
            continue
        print(f"{'=' * 78}\nSEAT {seat}  (cell {a.cell}, seed {a.seed}, look-in {a.look_in})\n{'=' * 78}")
        print("--- system prompt ---\n" + world.system_prompt(seat))
        print("\n--- tools (in this seat's order) ---")
        for t in world.tool_schemas(seat):
            print(json.dumps(t, indent=2))
        print("\n--- first screen ---\n" + world.begin_turn(seat) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
