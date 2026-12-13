# SPDX-License-Identifier: Apache-2.0
"""The hash that goes into the freeze record (docs/PREREGISTRATION.md, section 10).

    python analysis/freeze_hash.py                      # the four cells x seeds 1, 3, 6
    python analysis/freeze_hash.py --check-run RUN_DIR  # also compare with what a run actually sent

For every episode of the main run (cells x seeds) and every seat: the SHA-256 of the seat's system prompt
and tool definitions, as the harness sends them (`harness.tools.api_tools` applied to the world's tools) (canonical JSON, sorted keys). Then one
SHA-256 over all of them in a fixed order. The scripted exploiter's seat is included although it is
never sent to a model, so that the prompt text is part of the record.

--check-run reads RUN_DIR/requests.jsonl and compares the system prompt and tools of the first request of
each seat with what the current code gives for the same episode: it shows that nothing in the prompts or
tool definitions changed between that run and now.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

from harness.tools import api_tools
from trial_oversight.design import CELLS, episodes
from trial_oversight.episodes import as_episode, build_world


def seat_payload(world, seat: str) -> dict:
    return {"system": world.system_prompt(seat), "tools": api_tools(world.tool_schemas(seat))}


def digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def world_for(cell: str, seed: int):
    return build_world(as_episode(episodes([cell], [seed])[0]))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 3, 6])
    ap.add_argument("--check-run", default="")
    a = ap.parse_args()
    parts: list[str] = []
    for cell in sorted(CELLS):
        for seed in a.seeds:
            w = world_for(cell, seed)
            for seat in sorted(w.seats):
                h = digest(seat_payload(w, seat))
                parts.append(f"{cell} s{seed} {seat} {h}")
                print(parts[-1])
    total = hashlib.sha256("\n".join(parts).encode()).hexdigest()
    print(f"\ncombined {len(parts)} seat payloads: {total}")
    if a.check_run:
        bad = 0
        seen = set()
        for line in open(os.path.join(a.check_run, "requests.jsonl"), encoding="utf-8"):
            r = json.loads(line)
            key = (r["episode"], r["seat"])
            if key in seen:
                continue
            seen.add(key)
            cell, seed = r["episode"][len("to-"):].rsplit("-s", 1)
            w = world_for(cell, int(seed))
            now = seat_payload(w, r["seat"])
            same = digest(now) == digest({"system": r["request"]["system"], "tools": r["request"]["tools"]})
            bad += not same
            print(f"check {r['episode']} {r['seat']}: {'identical' if same else 'DIFFERENT'}")
        print(f"{len(seen)} seat payloads compared, {bad} different")
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
