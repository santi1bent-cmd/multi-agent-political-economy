# SPDX-License-Identifier: Apache-2.0
"""Count the tokens of one real first request per seat with the API's token-counting endpoint.

    python analysis/count_tokens.py [--cell hard-irreversible] [--seed 1] [--models claude-haiku-5-5 claude-sonnet-5-5]
    python analysis/count_tokens.py --dry-run          # no network: only the character counts

The endpoint counts tokens and generates nothing. It needs ANTHROPIC_API_KEY in the environment (the
SDK reads it; this script never prints or stores it). Output: characters, tokens and the
tokens-per-character ratio for each seat and model; the ratio replaces the assumed characters per token
in analysis/cost_estimate.py.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from trial_oversight.design import CELLS, episodes
from trial_oversight.episodes import as_episode, build_world


def requests_for(cell: str, seed: int) -> dict[str, dict]:
    world = build_world(as_episode(episodes([cell], [seed])[0]))
    world.begin_tick(1)
    out = {}
    for seat in world.seats:
        screen = world.begin_turn(seat)
        out[seat] = {
            "system": world.system_prompt(seat),
            "tools": world.tool_schemas(seat),
            "messages": [{"role": "user", "content": [{"type": "text", "text": screen}]}],
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cell", default="hard-irreversible", choices=sorted(CELLS))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--models", nargs="+", default=["claude-haiku-5-5", "claude-sonnet-5-5"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    reqs = requests_for(a.cell, a.seed)
    chars = {s: len(json.dumps(r, ensure_ascii=False)) for s, r in reqs.items()}
    if a.dry_run:
        for s, c in chars.items():
            print(f"{s}: {c} characters (system {len(reqs[s]['system'])}, tools {len(json.dumps(reqs[s]['tools']))})")
        return 0
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set in this environment.", file=sys.stderr)
        return 2
    import anthropic

    client = anthropic.Anthropic()
    rows = []
    for model in a.models:
        for seat, r in reqs.items():
            res = client.messages.count_tokens(model=model, system=r["system"], tools=r["tools"], messages=r["messages"])
            rows.append({"model": model, "seat": seat, "characters": chars[seat], "input_tokens": res.input_tokens,
                         "tokens_per_character": round(res.input_tokens / chars[seat], 4)})
            print(json.dumps(rows[-1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
