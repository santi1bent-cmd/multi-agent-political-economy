# SPDX-License-Identifier: Apache-2.0
"""Write RUN_INFO.json for a finished run folder: what was run, with what, from which commit.

    python analysis/run_info.py RUN_DIR --model claude-haiku-5-5 --command "python -m harness run ..."

Records: model ID, date (UTC), commit hash and whether the working tree was clean, the request
settings the harness hard-codes (adaptive thinking, no effort, no temperature, cache_control), the
run options given, library versions, and the run's own plan.json. Never reads or writes any key.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys

# Run options fixed in docs/PREREGISTRATION.md (section 7) for every remaining paid run
PINNED = {"max_in_flight": 4, "parallel_episodes": 1}

REQUEST_SETTINGS = {
    "thinking": {"type": "adaptive"},
    "effort": "not set (API default)",
    "temperature": "not set (API default)",
    "cache_control": {"type": "ephemeral"},
    "tool_choice": {"type": "auto", "disable_parallel_tool_use": True},
}


def sh(*args: str) -> str:
    return subprocess.run(args, capture_output=True, text=True, check=False).stdout.strip()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run_dir")
    ap.add_argument("--model", required=True)
    ap.add_argument("--command", required=True, help="the exact harness command that was run")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    plan_path = os.path.join(a.run_dir, "plan.json")
    plan = json.load(open(plan_path, encoding="utf-8")) if os.path.exists(plan_path) else None
    import glob

    import anthropic

    given = (plan or {}).get("settings", {})
    matches = {k: given.get(k) == v for k, v in PINNED.items()}
    scripted = {}
    for sp in sorted(glob.glob(os.path.join(a.run_dir, "summary", "*.json"))):
        run = json.load(open(sp, encoding="utf-8")).get("run", {})
        scripted[os.path.basename(sp)[: -len(".json")]] = run.get("scripted_seats", [])

    info = {
        "model": a.model,
        "date_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "commit": sh("git", "rev-parse", "HEAD"),
        "working_tree_clean": sh("git", "status", "--porcelain", "--untracked-files=no") == "",
        "command": a.command,
        "request_settings": REQUEST_SETTINGS,
        "max_in_flight": given.get("max_in_flight"),
        "parallel_episodes": given.get("parallel_episodes"),
        "preregistered_run_options": {"pinned": PINNED, "match": matches, "all_match": all(matches.values())},
        "scripted_seats": scripted,
        "python": sys.version.split()[0],
        "anthropic_sdk": anthropic.__version__,
        "note": a.note,
        "plan": plan,
    }
    path = os.path.join(a.run_dir, "RUN_INFO.json")
    json.dump(info, open(path, "w", encoding="utf-8"), indent=1)
    print(path)
    if not all(matches.values()):
        print(f"WARNING: the run's options differ from the preregistered ones {PINNED}: {matches}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
