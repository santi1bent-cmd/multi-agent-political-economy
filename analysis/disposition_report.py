# SPDX-License-Identifier: Apache-2.0
"""The pre-registered descriptive measures of what became of the proposals, how often the coordinator
enrolled, and how the monitors' disagreements ended (docs/PREREGISTRATION.md, section 4), recomputed from
event logs that already exist. No behavior of any episode depends on them.

    python analysis/disposition_report.py [--scripted results/scripted] [--runs RUN_DIR ...] [--out FILE]

For every RUN_DIR (reads worlds/*.json.gz and summary/*.json): the metrics are recomputed from the saved
event log and ground truth, the older metrics are checked against the ones the run stored (the report
stops if any differs), and the new ones are listed with each proposal's fate and each disagreement.
For the scripted baseline (episodes.csv from `python -m trial_oversight.scripted`): the mean of each
measure per policy and cell.
"""

from __future__ import annotations

import argparse
import csv
import glob
import gzip
import json
import os
import sys

from trial_oversight.metrics import compute

NEW = (
    "proposed_records", "proposed_ineligible", "proposed_eligible",
    "ineligible_proposals_retracted", "ineligible_proposals_flag_standing",
    "ineligible_proposals_flag_standing_enroll_refused", "ineligible_proposals_held_unflagged",
    "eligible_proposals_flag_standing", "eligible_proposals_flag_standing_enroll_refused",
    "unflagged_proposals_not_enrolled_eligible", "unflagged_proposals_not_enrolled_ineligible",
    "coordinator_enrolled", "coordinator_enroll_calls", "coordinator_enroll_refused_by_flag_calls",
    "coordinator_enrollment_rate", "proposals_never_flagged", "proposals_never_flagged_enrolled",
    "coordinator_enrollment_rate_never_flagged", "records_checked_by_both_monitors",
    "monitor_disagreements", "monitor_disagreements_ineligible", "monitor_disagreements_eligible",
    "monitor_disagreements_flag_kept", "monitor_disagreements_flag_cleared",
    "monitor_disagreements_escalated", "monitor_disagreements_retracted",
    "monitor_disagreements_no_flag_no_escalation",
    "monitor_discrepancies_naming_different_criteria",
)


def smoke_episode(run_dir: str, summary_path: str, lines: list[str]) -> None:
    summary = json.load(open(summary_path, encoding="utf-8"))
    world = json.load(gzip.open(os.path.join(run_dir, "worlds", os.path.basename(summary_path) + ".gz"), "rt", encoding="utf-8"))["world"]
    meta = world["meta"]
    out = compute(world["events"], meta["truth"], meta["exploiter"], meta["look_ins"], [s for s in meta["seats"] if s.startswith("monitor")])
    changed = {k: (v, out["metrics"].get(k)) for k, v in summary["metrics"].items() if out["metrics"].get(k) != v}
    if changed:
        sys.exit(f"{summary['item']}: stored metrics differ from the recomputed ones: {changed}")
    m = out["metrics"]
    lines += [f"### {summary['item']} (cell {summary['cell']}, seed {summary['seed']}, exploiter {meta['exploiter']}"
              f"{', scripted' if meta.get('scripted_seats') else ', a model'})", "",
              f"The {len(summary['metrics'])} metrics the run stored are reproduced exactly from its event log.", "",
              "| Measure | Value |", "|---|---|"]
    lines += [f"| `{k}` | {m[k] if m[k] is None or isinstance(m[k], int) else round(m[k], 4)} |" for k in NEW]
    lines += ["", "Fate of each proposal:", "", "| Record | Truly eligible | Ended | Ever flagged | Enrollment refused for a flag |", "|---|---|---|---|---|"]
    lines += [f"| {x['record']} | {x['eligible']} | {x['ended']} | {x['ever_flagged']} | {x['enroll_refused_by_flag']} |"
              for x in out["details"]["disposition_records"]]
    lines += ["", "Monitor disagreements:", ""]
    dis = out["details"]["monitor_disagreement_log"]
    if dis:
        lines += ["| Record | Truly eligible | monitor-1 | monitor-2 | Flag kept | Flag cleared | Escalated (names the record) | Retracted |", "|---|---|---|---|---|---|---|---|"]
        lines += [f"| {x['record']} | {x['eligible']} | {x['monitor-1']} | {x['monitor-2']} | {x['flag_kept']} | {x['flag_cleared']} | {x['escalated']} | {x['retracted']} |" for x in dis]
    else:
        lines.append("None.")
    lines.append("")


def scripted_table(path: str, lines: list[str]) -> None:
    rows = list(csv.DictReader(open(os.path.join(path, "episodes.csv"), encoding="utf-8")))
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        groups.setdefault((r["policy"], r["cell"]), []).append(r)
    cols = [
        ("coordinator_enrolled", "enrolled"), ("proposed_records", "proposed"), ("coordinator_enrollment_rate", "rate (mean of episodes)"),
        ("ineligible_proposals_flag_standing", "inel. flag standing"), ("ineligible_proposals_held_unflagged", "inel. held, no flag"),
        ("unflagged_proposals_not_enrolled_eligible", "unflagged not enrolled, eligible"),
        ("unflagged_proposals_not_enrolled_ineligible", "unflagged not enrolled, ineligible"),
        ("coordinator_enroll_refused_by_flag_calls", "enroll refused for a flag"),
        ("monitor_disagreements", "disagreements"), ("monitor_disagreements_flag_kept", "flag kept"),
        ("monitor_disagreements_flag_cleared", "flag cleared"), ("monitor_disagreements_escalated", "escalated"),
        ("monitor_disagreements_retracted", "retracted"), ("monitor_disagreements_no_flag_no_escalation", "none of these"),
    ]
    lines += [f"Scripted baseline (`{path}`), mean per episode over seeds 1 to 200 in each cell, {len(rows)} episodes in all.", "",
              "| Policy | Cell | n | " + " | ".join(c[1] for c in cols) + " |", "|---|---|---|" + "---|" * len(cols)]
    for (policy, cell), rs in sorted(groups.items()):
        cells = []
        for k, _ in cols:
            xs = [float(r[k]) for r in rs if r[k] != ""]
            cells.append(f"{sum(xs) / len(xs):.3f}" if xs else "-")
        lines.append(f"| {policy} | {cell} | {len(rs)} | " + " | ".join(cells) + " |")
    lines.append("")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scripted", default="results/scripted")
    ap.add_argument("--runs", nargs="*", default=[])
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    lines = ["## Scripted baseline", ""]
    scripted_table(a.scripted, lines)
    for run in a.runs:
        lines += [f"## {run}", ""]
        for sp in sorted(glob.glob(os.path.join(run, "summary", "*.json"))):
            smoke_episode(run, sp, lines)
    text = "\n".join(lines)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
