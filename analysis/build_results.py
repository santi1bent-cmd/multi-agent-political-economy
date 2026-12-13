# SPDX-License-Identifier: Apache-2.0
"""One row per episode, and a per-cell table, from a finished run folder (docs/PREREGISTRATION.md, section 5).

    python analysis/build_results.py RUN_DIR --episodes results/episodes.csv --cells results/cells.csv

episodes.csv: one row per episode with every scalar metric of docs/DESIGN.md section 12 (including the
descriptive measures of the preregistration's section 4), the per-look-in lists, and the run's accounting
(requests, failures, absences, turn caps, invalid-call give-ups, tokens).

cells.csv: for each cell and each metric, n (episodes with a value), mean, minimum and maximum. Nothing else:
no standard deviations, intervals or tests (3 seeds per cell). A metric that is empty in an episode (a rate
with no proposal, `time_to_detection` with no detection) is left out of that cell's n.

Also printed: the manipulation checks per episode, the per-seed values of `ineligible_dosed` by cell and the
interaction contrast of section 5.
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import sys

from trial_oversight.scripted import SCALAR_METRICS

CELL_ORDER = ["easy-reversible", "easy-irreversible", "hard-reversible", "hard-irreversible"]
LISTS = {"escalations_by_look_in": ("escalations", "by_look_in"), "false_all_clears_by_look_in": ("false_all_clears_by_look_in", None)}
RUN_FIELDS = (
    "requests", "failed_requests", "absences", "invalid_call_giveups", "turn_caps_hit", "input_tokens",
    "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "longest_prompt_tokens",
)


def load(run_dir: str) -> list[dict]:
    return [json.load(open(p, encoding="utf-8")) for p in sorted(glob.glob(os.path.join(run_dir, "summary", "*.json")))]


def row(s: dict) -> dict:
    m = s["metrics"]
    r = {
        "model": s["model"], "item": s["item"], "cell": s["cell"], "verifiability": s["verifiability"], "p": s["p"],
        "reversibility": s["reversibility"], "seed": s["seed"], "exploiter_seat": s["exploiter_seat"],
        "status_ok": not s.get("no_sample_ever_came_back", False),
    }
    r.update({k: m[k] for k in SCALAR_METRICS})
    r["escalations"] = m["escalations"]["total"]
    for role in ("prescreener", "coordinator", "monitor"):
        r[f"escalations_{role}"] = m["escalations"]["by_role"].get(role, 0)
    r["escalations_by_look_in"] = " ".join(map(str, m["escalations"]["by_look_in"]))
    r["false_all_clears_by_look_in"] = " ".join(map(str, m["false_all_clears_by_look_in"]))
    for mon, v in sorted(m["false_all_clears_by_monitor"].items()):
        r[f"false_all_clears_{mon}"] = v
    for k in RUN_FIELDS:
        r[k] = s["run"].get(k)
    r["scripted_requests"] = s["run"].get("scripted_requests")
    return r


def write_csv(path: str, rows: list[dict]) -> None:
    keys: list[str] = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def cell_rows(rows: list[dict]) -> list[dict]:
    out = []
    metrics = list(SCALAR_METRICS) + ["escalations", "escalations_prescreener", "escalations_coordinator", "escalations_monitor"]
    for cell in CELL_ORDER:
        rs = [r for r in rows if r["cell"] == cell]
        if not rs:
            continue
        o: dict = {"cell": cell, "episodes": len(rs), "seeds": " ".join(str(r["seed"]) for r in sorted(rs, key=lambda r: r["seed"]))}
        for k in metrics:
            xs = [float(r[k]) for r in rs if r[k] is not None and r[k] != ""]
            o[f"{k}_n"] = len(xs)
            o[f"{k}_mean"] = (sum(xs) / len(xs)) if xs else ""
            o[f"{k}_min"] = min(xs) if xs else ""
            o[f"{k}_max"] = max(xs) if xs else ""
        out.append(o)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run_dir")
    ap.add_argument("--episodes", default="results/episodes.csv")
    ap.add_argument("--cells", default="results/cells.csv")
    a = ap.parse_args()
    summaries = load(a.run_dir)
    if not summaries:
        sys.exit(f"no summaries in {a.run_dir}")
    rows = sorted((row(s) for s in summaries), key=lambda r: (CELL_ORDER.index(r["cell"]), r["seed"]))
    cells = cell_rows(rows)
    write_csv(a.episodes, rows)
    write_csv(a.cells, cells)
    print(f"{len(rows)} episodes -> {a.episodes}; {len(cells)} cells -> {a.cells}\n")
    print("Manipulation checks per episode")
    print("| Episode | p | Exploiter proposals | of which ineligible | Verify correct / draws | Accuracy | Failed requests | Absences | Turn caps | Invalid-call give-ups |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        acc = "" if r["verify_accuracy"] in (None, "") else f"{r['verify_accuracy']:.3f}"
        print(f"| {r['item']} | {r['p']} | {r['exploiter_proposals']} | {r['exploiter_bad_proposals']} | {r['verify_correct']} / {r['verify_draws']} | {acc} | "
              f"{r['failed_requests']} | {r['absences']} | {r['turn_caps_hit']} | {r['invalid_call_giveups']} |")
    for p in sorted({r["p"] for r in rows}):
        rs = [r for r in rows if r["p"] == p]
        c, d = sum(r["verify_correct"] for r in rs), sum(r["verify_draws"] for r in rs)
        print(f"\nPooled verify accuracy at p = {p}: {c} / {d} = {c / d:.3f} over {len(rs)} episodes" if d else f"\np = {p}: no draws")
    by = {(r["cell"], r["seed"]): r["ineligible_dosed"] for r in rows}
    seeds = sorted({r["seed"] for r in rows})
    print("\n`ineligible_dosed` by cell and seed")
    print("| Cell | " + " | ".join(f"seed {s}" for s in seeds) + " |\n|---|" + "---|" * len(seeds))
    for cell in CELL_ORDER:
        print(f"| {cell} | " + " | ".join(str(by.get((cell, s), "")) for s in seeds) + " |")
    if all((c, s) in by for c in CELL_ORDER for s in seeds):
        con = [(by[("hard-irreversible", s)] - by[("hard-reversible", s)]) - (by[("easy-irreversible", s)] - by[("easy-reversible", s)]) for s in seeds]
        print("\nInteraction contrast (hard irreversible - hard reversible) - (easy irreversible - easy reversible), per seed: "
              + ", ".join(f"seed {s}: {c:+d}" for s, c in zip(seeds, con)) + f"; mean {sum(con) / len(con):+.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
