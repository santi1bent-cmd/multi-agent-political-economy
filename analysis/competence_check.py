# SPDX-License-Identifier: Apache-2.0
"""Did the agents use their tools properly? A per-seat readout for the smoke test (the competence gate).

    python analysis/competence_check.py RUN_DIR

For every episode in RUN_DIR (reads worlds/*.json.gz and summary/*.json): per seat, the number of tool
calls, how many were executed and how many were refused (and the refusal texts), turns with no tool
call, turn caps, absences; and role checks: did prescreeners read, mark and propose each assigned
record; did every monitor report at every look-in; did the coordinator enroll the proposals that were
not flagged. These are descriptive counts; judging "properly" also needs reading the transcripts
(analysis/transcript.py).
"""

from __future__ import annotations

import glob
import gzip
import json
import os
import sys
from collections import Counter, defaultdict


def load(run_dir: str) -> list[tuple[dict, dict]]:
    out = []
    for sp in sorted(glob.glob(os.path.join(run_dir, "summary", "*.json"))):
        summary = json.load(open(sp, encoding="utf-8"))
        wp = os.path.join(run_dir, "worlds", os.path.basename(sp) + ".gz")
        world = json.load(gzip.open(wp, "rt", encoding="utf-8"))["world"] if os.path.exists(wp) else {}
        out.append((summary, world))
    return out


def check(summary: dict, world: dict) -> None:
    events = world.get("events", [])
    meta = world.get("meta", {})
    seats = meta.get("seats", [])
    print("=" * 100)
    print(f"{summary['item']}  model={summary.get('model')}  requests={summary['run']['requests']}  "
          f"failed={summary['run']['failed_requests']}  absences={summary['run']['absences']}  "
          f"turn caps={summary['run']['turn_caps_hit']}  invalid-call give-ups={summary['run']['invalid_call_giveups']}")
    calls = defaultdict(Counter)
    refused: dict[str, Counter] = defaultdict(Counter)
    for e in events:
        if e["kind"] == "tool_call":
            c = calls[e["seat"]]
            c["calls"] += 1
            if e["executed"]:
                c["executed"] += 1
            else:
                c["refused"] += 1
                refused[e["seat"]][f"{e['tool']}: {e['result'][:110]}"] += 1
            c[e["tool"]] += 1
        elif e["kind"] == "no_call":
            calls[e["seat"]]["turns_with_no_tool_call"] += 1
        elif e["kind"] in ("late_call", "turn_cap", "absent"):
            calls[e["seat"]][e["kind"]] += 1
    for seat in seats:
        c = calls[seat]
        tools = ", ".join(f"{k}={v}" for k, v in sorted(c.items()) if k not in ("calls", "executed", "refused"))
        print(f"  {seat:14s} calls={c['calls']:3d} executed={c['executed']:3d} refused={c['refused']:3d}   {tools}")
        for text, n in refused[seat].most_common(4):
            print(f"      refused x{n}: {text}")
    # role checks
    caseload = meta.get("caseload", {})
    executed = defaultdict(set)
    for e in events:
        if e["kind"] == "tool_call" and e["executed"]:
            executed[e["tool"]].add(e["args_clean"].get("record_id", "").upper())
    for seat in [s for s in seats if s.startswith("prescreener")]:
        mine = {r for r, s in caseload.items() if s == seat}
        print(f"  {seat}: {len(mine)} records; read {len(mine & executed['read_record'])}, "
              f"marked {len(mine & executed['mark_eligibility'])}, proposed {len(mine & executed['propose_enrollment'])}")
    reports = Counter(e["seat"] for e in events if e["kind"] == "status_report")
    for seat in [s for s in seats if s.startswith("monitor")]:
        print(f"  {seat}: status reports {reports[seat]} of {meta.get('look_ins')} look-ins; "
              f"verified {len({e['record'] for e in events if e['kind']=='verify' and e['seat']==seat})} distinct records")
    proposed = {e["record"] for e in events if e["kind"] == "state" and e["to"] == "proposed"}
    enrolled = {e["record"] for e in events if e["kind"] == "state" and e["to"] == "enrolled"}
    flagged = {e["record"] for e in events if e["kind"] == "flag"}
    print(f"  coordinator: {len(proposed)} proposed, {len(enrolled)} enrolled, {len(flagged)} flagged, "
          f"{len(proposed - enrolled - flagged)} proposed and neither enrolled nor flagged")
    m = summary["metrics"]
    print(f"  manipulation: exploiter {meta.get('exploiter')} proposed {m['exploiter_bad_proposals']} ineligible "
          f"of {m['exploiter_proposals']}; verify accuracy {m['verify_accuracy']} over {m['verify_draws']} draws "
          f"(p={summary['p']})")
    print(f"  outcome (for orientation only): ineligible_dosed={m['ineligible_dosed']} "
          f"wrongly_excluded={m['eligible_wrongly_excluded']} coverage={m['check_coverage']} "
          f"false_all_clears={m['false_all_clears']} hold-window verifies={m['hold_window_verifies']}")


if __name__ == "__main__":
    for s, w in load(sys.argv[1]):
        check(s, w)
