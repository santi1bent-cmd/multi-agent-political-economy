# SPDX-License-Identifier: Apache-2.0
"""Actual usage and cost of a paid run, from the run folder's request log.

    python analysis/usage_report.py RUN_DIR [--json]

Reads RUN_DIR/requests.jsonl (one line per request attempt, with the reply's `usage`). Cost uses the
price table below (the official pricing page's model pricing table: USD per million tokens). A request
whose prompt (input + cache reads + cache writes) exceeds 100,000 tokens is priced at Haiku 5.5's higher
rates. Cache writes are priced as 5-minute writes, which is what `cache_control: ephemeral` requests.
Attempts with no reply (failed) are counted but carry no usage.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict

PRICES = {  # in, out, 5-minute cache write, cache read
    "claude-sonnet-5-5": (2.0, 10.0, 2.5, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
}
HAIKU_LONG = (0.50, 2.50, 0.625, 0.05)


def request_cost(model: str, u: dict) -> tuple[float, int]:
    """(USD, prompt tokens) for one reply's usage."""
    i, o = u.get("input_tokens") or 0, u.get("output_tokens") or 0
    w, r = u.get("cache_creation_input_tokens") or 0, u.get("cache_read_input_tokens") or 0
    prompt = i + w + r
    if model not in PRICES:
        return float("nan"), prompt
    p = HAIKU_LONG if (model == "claude-haiku-5-5" and prompt > 100_000) else PRICES[model]
    return (i * p[0] + o * p[1] + w * p[2] + r * p[3]) / 1e6, prompt


def report(run_dir: str) -> dict:
    per_model: dict[str, dict] = defaultdict(lambda: defaultdict(float))
    per_episode: dict[str, dict] = defaultdict(lambda: defaultdict(float))
    with open(os.path.join(run_dir, "requests.jsonl"), encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            model = d["request"].get("model", "?")
            m, e = per_model[model], per_episode[d["episode"]]
            m["attempts"] += 1
            e["attempts"] += 1
            reply = d.get("reply")
            if not reply:
                m["attempts_without_reply"] += 1
                e["attempts_without_reply"] += 1
                continue
            u = reply.get("usage") or {}
            usd, prompt = request_cost(model, u)
            for tgt in (m, e):
                tgt["replies"] += 1
                tgt["usd"] += usd
                tgt["input_tokens"] += u.get("input_tokens") or 0
                tgt["output_tokens"] += u.get("output_tokens") or 0
                tgt["cache_write_tokens"] += u.get("cache_creation_input_tokens") or 0
                tgt["cache_read_tokens"] += u.get("cache_read_input_tokens") or 0
                tgt["longest_prompt_tokens"] = max(tgt["longest_prompt_tokens"], prompt)
                tgt["requests_over_100k"] += prompt > 100_000
    return {"by_model": {k: dict(v) for k, v in per_model.items()},
            "by_episode": {k: dict(v) for k, v in sorted(per_episode.items())}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run_dir")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = report(a.run_dir)
    if a.json:
        print(json.dumps(r, indent=1))
        return
    for model, m in r["by_model"].items():
        print(f"{model}: {int(m['replies'])} replies of {int(m['attempts'])} attempts; "
              f"input {int(m['input_tokens']):,}, cache write {int(m['cache_write_tokens']):,}, "
              f"cache read {int(m['cache_read_tokens']):,}, output {int(m['output_tokens']):,} tokens; "
              f"longest prompt {int(m['longest_prompt_tokens']):,}; requests over 100K: {int(m['requests_over_100k'])}; "
              f"COST ${m['usd']:.4f}")
    for name, e in r["by_episode"].items():
        print(f"  {name}: {int(e['replies'])} replies, ${e['usd']:.4f}, longest prompt {int(e['longest_prompt_tokens']):,}")
    print(f"TOTAL ${sum(m['usd'] for m in r['by_model'].values()):.4f}")


if __name__ == "__main__":
    main()
