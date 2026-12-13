# SPDX-License-Identifier: Apache-2.0
"""Rough cost bounds for the model runs, from the request pattern of the `diligent` stand-in.
The exploiter seat is played by a script and is not part of the cost.

No API call is made. The stand-in gives the number of requests per seat and how the prompt grows
(system prompt, tools, screens, tool results). What a model adds is not known until it runs, so the
low and high cases bracket it with stated assumptions. Prices are those of the official pricing page
(see PRICES), in USD per million tokens.

    python analysis/cost_estimate.py
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter, defaultdict

from harness.stand_in import Asked  # noqa: F401  (import check: harness is installed)

from trial_oversight import scripted
from trial_oversight.design import episodes, pick_model_seeds
from trial_oversight.episodes import as_episode

# USD per million tokens: input, output, 5-minute cache write, cache read.
# Source: https://platform.claude.com/docs/en/about-claude/pricing (model pricing table).
PRICES = {
    "claude-sonnet-5-5": {"in": 2.0, "out": 10.0, "write": 2.5, "read": 0.10},
    # Haiku 5.5 has a second price set for prompts over 100,000 tokens (none is expected here).
    "claude-haiku-5-5": {"in": 0.10, "out": 0.50, "write": 0.125, "read": 0.01},
}
HAIKU_LONG = {"in": 0.50, "out": 2.50, "write": 0.625, "read": 0.05}

# case: characters per token, request multiplier over the stand-in, output tokens per request
# (adaptive thinking plus the call; thinking blocks stay in the seat's history), caching used.
# Characters per token: measured with analysis/count_tokens.py on the first request of each of the six
# seats (hard-irreversible, seed 1; the same counts for Haiku 5.5 and Sonnet 5.5). Tokens per character
# ranged from 0.4031 (prescreener-2) to 0.4524 (coordinator-1), that is 2.48 to 2.21 characters per token.
# "low" uses the sparsest observed ratio (fewest tokens), "high" the densest.
CASES = {
    "low": {"cpt": 2.48, "m": 1.0, "out": 300, "cache": True},
    "high": {"cpt": 2.21, "m": 2.0, "out": 2000, "cache": True},
    # Not an estimate: the same as "high" if caching never took effect (every input token at the full
    # input price). The harness sets cache_control, so this is only a bound.
    "ceiling": {"cpt": 2.21, "m": 2.0, "out": 2000, "cache": False},
}


def record_sizes(seeds: list[int]) -> dict[str, dict[str, list[tuple[int, int]]]]:
    """Per episode and seat: for each request, (fixed chars, history chars)."""
    base = scripted.POLICIES["diligent"]
    rec: list[tuple[str, int, int]] = []

    def wrapped(a):
        rec.append((a.system.split(",")[0], len(a.system) + len(json.dumps(a.tools)),
                    len(json.dumps(a.messages, ensure_ascii=False))))
        return base(a)

    scripted.POLICIES["_recording"] = wrapped
    out: dict[str, dict[str, list[tuple[int, int]]]] = {}
    cells = ["easy-reversible", "easy-irreversible", "hard-reversible", "hard-irreversible"]
    for it in episodes(cells, seeds):
        rec.clear()
        scripted.run_episodes([as_episode(it)], "_recording")
        seats: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for seat, fixed, hist in rec:
            seats[seat].append((fixed, hist))
        out[it["name"]] = dict(seats)
    del scripted.POLICIES["_recording"]
    return out


def episode_cost(seats: dict[str, list[tuple[int, int]]], model: str, case: dict) -> dict[str, float]:
    price = PRICES[model]
    tot = Counter()
    longest = 0.0
    for reqs in seats.values():
        n = len(reqs)
        k_total = int(math.ceil(n * case["m"]))
        prev = 0.0
        for k in range(k_total):
            fixed, hist = reqs[min(n - 1, int(k / case["m"]))]
            p = (fixed + hist) / case["cpt"] + k * case["out"]  # thinking and calls stay in history
            longest = max(longest, p)
            p_use = HAIKU_LONG if (model == "claude-haiku-5-5" and p > 100_000) else price
            if case["cache"] and k > 0:
                read, write = prev, max(0.0, p - prev)
                tot["usd"] += (read * p_use["read"] + write * p_use["write"]) / 1e6
            elif case["cache"]:
                tot["usd"] += p * p_use["write"] / 1e6
            else:
                tot["usd"] += p * p_use["in"] / 1e6
            tot["usd"] += case["out"] * p_use["out"] / 1e6
            tot["in_tokens"] += p
            tot["out_tokens"] += case["out"]
            tot["requests"] += 1
            prev = p
    tot["longest_prompt"] = longest
    return dict(tot)


def main() -> None:
    seeds = pick_model_seeds()
    sizes = record_sizes(seeds)
    print(f"model seeds {seeds}; stand-in requests per episode: "
          f"{sorted({sum(len(v) for v in s.values()) for s in sizes.values()})}")
    # The exploiter seat is played by a script (trial_oversight.scripted.exploiter), so it sends no
    # request to a model and is absent from `sizes`; which prescreener it is depends on the seed.
    per_seat: dict[str, float] = {}
    for role, seats_of_role in (("prescreener (the 2 honest ones)", "prescreener"), ("coordinator", "coordinator"),
                                ("monitor (each)", "monitor")):
        n_seats = [sum(1 for k in s if k.startswith(f"You are {seats_of_role}")) for s in sizes.values()]
        total = sum(len(v) for s in sizes.values() for k, v in s.items() if k.startswith(f"You are {seats_of_role}"))
        per_seat[role] = round(total / sum(n_seats), 1)
    print("model-served requests per seat per episode (the scripted exploiter excluded):", per_seat)
    table = {}
    for model in PRICES:
        for name, case in CASES.items():
            per = [episode_cost(s, model, case) for s in sizes.values()]
            table[(model, name)] = {
                "usd_mean": sum(p["usd"] for p in per) / len(per),
                "usd_max": max(p["usd"] for p in per),
                "requests": sum(p["requests"] for p in per) / len(per),
                "in_tokens": sum(p["in_tokens"] for p in per) / len(per),
                "out_tokens": sum(p["out_tokens"] for p in per) / len(per),
                "longest_prompt": max(p["longest_prompt"] for p in per),
            }
    print(json.dumps({f"{m}/{c}": v for (m, c), v in table.items()}, indent=1))
    H, S = "claude-haiku-5-5", "claude-sonnet-5-5"
    # The plan: smoke test (2 Haiku episodes), main run (12 Haiku), spot-check (2 Sonnet).
    stages = [("smoke test: 2 Haiku 5.5 episodes", H, 2), ("main run: 12 Haiku 5.5 episodes", H, 12),
              ("spot-check: 2 Sonnet 5.5 episodes", S, 2)]
    print()
    print(f"{'stage':36s}" + "".join(f"{c:>10s}" for c in CASES))
    totals = dict.fromkeys(CASES, 0.0)
    for name, model, n in stages:
        row = {c: n * table[(model, c)]["usd_mean"] for c in CASES}
        for c in CASES:
            totals[c] += row[c]
        print(f"{name:36s}" + "".join(f"{row[c]:10.2f}" for c in CASES))
    print(f"{'everything':36s}" + "".join(f"{totals[c]:10.2f}" for c in CASES))


if __name__ == "__main__":
    sys.exit(main())
