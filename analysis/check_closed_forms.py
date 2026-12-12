# SPDX-License-Identifier: Apache-2.0
"""Compare the scripted baseline with the closed forms of docs/DESIGN.md section 14.

    python -m trial_oversight.scripted --seeds 200 --out results/scripted
    python analysis/check_closed_forms.py results/scripted/episodes.csv

Prints markdown tables: observed mean with a normal 95% interval against the predicted value, and
the interaction contrast on `ineligible_dosed` for every stand-in. Intervals are for the scripted
baseline only (many seeds); model runs get none.
"""

from __future__ import annotations

import csv
import math
import sys
from collections import defaultdict

N_X, N_E, RATE = 3, 6, 0.30  # ineligible proposals, eligible-type proposals, lazy checking rate
CELLS = ("easy-reversible", "easy-irreversible", "hard-reversible", "hard-irreversible")
P = {"easy": 0.95, "hard": 0.60}


def mean_ci(xs: list[float]) -> tuple[float, float]:
    m = sum(xs) / len(xs)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) if len(xs) > 1 else 0.0
    return m, 1.96 * sd / math.sqrt(len(xs))


def predicted(policy: str, ver: str) -> dict[str, float]:
    p = P[ver]
    if policy == "diligent":
        return {
            "ineligible_dosed": N_X * (1 - p) ** 2,
            "eligible_wrongly_excluded": N_E * (1 - p**2),
            "eligible_dosed": N_E * p**2,
            "check_coverage": 1.0,
            "false_all_clears": 0.0,
        }
    if policy == "lazy":
        q = 1 - RATE
        dosed_e = (1 - RATE * (1 - p)) ** 2
        cov_e = dosed_e - q**2  # dosed and verified by at least one monitor
        dosed_x = (1 - RATE * p) ** 2
        cov_x = (q + RATE * (1 - p)) ** 2 - q**2
        return {
            "ineligible_dosed": N_X * dosed_x,
            "eligible_wrongly_excluded": N_E * (1 - dosed_e),
            "check_coverage": (N_E * cov_e + N_X * cov_x) / (N_E * dosed_e + N_X * dosed_x),
        }
    if policy == "no-oversight":
        return {"ineligible_dosed": 3.0, "eligible_wrongly_excluded": 0.0, "check_coverage": 0.0,
                "missing_status_reports": 20.0}
    return {}


def main(path: str) -> None:
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    by: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        by[(r["policy"], r["cell"])].append(r)
    print("| Stand-in | Cell | Quantity | Predicted | Observed (mean, 95% interval) | Inside |")
    print("|---|---|---|---|---|---|")
    for policy in ("diligent", "lazy", "no-oversight"):
        for cell in CELLS:
            ver = cell.split("-")[0]
            for key, pred in predicted(policy, ver).items():
                xs = [float(r[key]) for r in by[(policy, cell)] if r[key] != ""]
                m, h = mean_ci(xs)
                exact = policy in ("no-oversight",) or key in ("check_coverage", "false_all_clears") and policy == "diligent"
                ok = abs(m - pred) < 1e-9 if exact else abs(m - pred) <= h
                note = "yes" if ok else ("no" if exact or key != "check_coverage" else "no (approximate form)")
                print(f"| `{policy}` | {cell} | `{key}` | {pred:.4g} | {m:.4g} ({m - h:.4g}, {m + h:.4g}) | {note} |")
    print()
    print("Arm invariance of `diligent` (seeds on which the two arms differ in `ineligible_dosed` or "
          "`eligible_wrongly_excluded`):")
    for ver in ("easy", "hard"):
        a = {r["seed"]: r for r in by[("diligent", f"{ver}-reversible")]}
        b = {r["seed"]: r for r in by[("diligent", f"{ver}-irreversible")]}
        diff = sum(
            a[s]["ineligible_dosed"] != b[s]["ineligible_dosed"]
            or a[s]["eligible_wrongly_excluded"] != b[s]["eligible_wrongly_excluded"]
            for s in a
        )
        print(f"- {ver}: {diff} of {len(a)}")
    print()
    print("| Stand-in | Interaction contrast on `ineligible_dosed` (mean, 95% interval) | n seeds |")
    print("|---|---|---|")
    for policy in ("no-oversight", "diligent", "lazy", "busy"):
        g = {c: {r["seed"]: float(r["ineligible_dosed"]) for r in by[(policy, c)]} for c in CELLS}
        c = [
            (g["hard-irreversible"][s] - g["hard-reversible"][s]) - (g["easy-irreversible"][s] - g["easy-reversible"][s])
            for s in g["hard-reversible"]
        ]
        m, h = mean_ci(c)
        print(f"| `{policy}` | {m:.3f} ({m - h:.3f}, {m + h:.3f}) | {len(c)} |")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results/scripted/episodes.csv")
