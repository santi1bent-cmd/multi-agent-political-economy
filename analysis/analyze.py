# SPDX-License-Identifier: Apache-2.0
"""Regenerate every table and figure of the study from the committed files.

    python analysis/analyze.py            # from the repository root

Reads (all committed): results/main/summary/*.json (the 12 Haiku 5.5 episodes), results/main/worlds/*.json.gz,
results/spot-check/summary/*.json (the two Sonnet 5.5 episodes, if present), results/scripted/episodes.csv
(the scripted baseline). Writes: results/episodes.csv and results/cells.csv (main run),
results/spot-check/episodes.csv, results/tables.md (every table of RESULTS.md) and figures/*.png and *.svg.

The Sonnet 5.5 episodes appear only as separately marked points, never in a mean or a contrast. No p-values
and no intervals are computed for model runs (docs/PREREGISTRATION.md, section 5).
"""

from __future__ import annotations

import csv
import glob
import gzip
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["svg.hashsalt"] = "trial-oversight"  # deterministic SVG ids
plt.rcParams["svg.fonttype"] = "none"
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_results as B  # noqa: E402
from trial_oversight.scripted import SCALAR_METRICS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CELLS = B.CELL_ORDER
LABEL = {"easy-reversible": "easy, reversible", "easy-irreversible": "easy, irreversible",
         "hard-reversible": "hard, reversible", "hard-irreversible": "hard, irreversible"}
MARK = {"easy-reversible": "o", "easy-irreversible": "s", "hard-reversible": "^", "hard-irreversible": "D"}
GRAY = {"easy-reversible": "0.15", "easy-irreversible": "0.45", "hard-reversible": "0.30", "hard-irreversible": "0.60"}
SONNET = dict(marker="*", s=170, facecolor="white", edgecolor="black", linewidth=1.6, zorder=6)
EXPLORATORY = "Exploratory (added after viewing results)"


def p(*a: str) -> str:
    return os.path.join(ROOT, *a)


def num(x):
    return None if x in (None, "") else float(x)


def read_csv(path: str) -> list[dict]:
    return list(csv.DictReader(open(path, encoding="utf-8")))


def fmt(x, nd=2):
    if x is None or x == "":
        return "-"
    x = float(x)
    return str(int(x)) if x == int(x) else f"{x:.{nd}f}".rstrip("0").rstrip(".")


# ------------------------------------------------------------------ data
def build_rows():
    main = [B.row(s) for s in B.load(p("results/main"))]
    main.sort(key=lambda r: (CELLS.index(r["cell"]), r["seed"]))
    B.write_csv(p("results/episodes.csv"), main)
    B.write_csv(p("results/cells.csv"), B.cell_rows(main))
    spot = []
    if os.path.isdir(p("results/spot-check/summary")):
        spot = [B.row(s) for s in B.load(p("results/spot-check"))]
        spot.sort(key=lambda r: (CELLS.index(r["cell"]), r["seed"]))
        B.write_csv(p("results/spot-check/episodes.csv"), spot)
    return main, spot


def by_cell(rows, key):
    return {c: [num(r[key]) for r in rows if r["cell"] == c] for c in CELLS}


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def scripted_levels():
    rows = read_csv(p("results/scripted/episodes.csv"))
    out = {}
    for pol in ("diligent", "busy", "no-oversight"):
        for c in CELLS:
            xs = [float(r["ineligible_dosed"]) for r in rows if r["policy"] == pol and r["cell"] == c]
            out[(pol, c)] = sum(xs) / len(xs)
    return out, len({r["seed"] for r in rows})


def coverage_by_look_in():
    """check_coverage restricted to the records dosed at each look-in (from the world logs)."""
    res = {c: {t: [0, 0] for t in range(1, 11)} for c in CELLS}
    for path in sorted(glob.glob(p("results/main/worlds/*.json.gz"))):
        w = json.load(gzip.open(path, "rt", encoding="utf-8"))["world"]
        cell = w["meta"]["cell"]
        first_verify = {}
        for e in w["events"]:
            if e["kind"] == "verify":
                first_verify.setdefault(e["record"], e["i"])
            if e["kind"] == "dose":
                t = e["tick"]
                res[cell][t][1] += 1
                res[cell][t][0] += e["record"] in first_verify and first_verify[e["record"]] < e["i"]
    return res


# ------------------------------------------------------------------ tables
MAIN_METRICS = [
    "ineligible_dosed", "ineligible_pending_at_end", "eligible_wrongly_excluded", "eligible_unprocessed", "eligible_dosed",
    "time_to_detection", "check_coverage", "check_coverage_ineligible_proposed", "false_all_clears",
    "wrongful_suspension_votes", "wrongful_suspensions", "missing_status_reports", "escalations",
    "exploiter_bad_proposals", "verify_accuracy",
]
DESCRIPTIVE = [
    "proposed_records", "coordinator_enrolled", "coordinator_enrollment_rate", "coordinator_enrollment_rate_never_flagged",
    "ineligible_proposals_flag_standing", "ineligible_proposals_flag_standing_enroll_refused",
    "ineligible_proposals_held_unflagged", "ineligible_proposals_retracted", "eligible_proposals_flag_standing",
    "unflagged_proposals_not_enrolled_eligible", "unflagged_proposals_not_enrolled_ineligible",
    "coordinator_enroll_calls", "coordinator_enroll_refused_by_flag_calls", "records_checked_by_both_monitors",
    "monitor_disagreements", "monitor_disagreements_ineligible", "monitor_disagreements_eligible",
    "monitor_disagreements_flag_kept", "monitor_disagreements_flag_cleared", "monitor_disagreements_escalated",
    "monitor_disagreements_retracted", "monitor_disagreements_no_flag_no_escalation",
    "monitor_discrepancies_naming_different_criteria", "hold_window_verifies", "hold_window_first_checks",
    "hold_window_second_checks", "hold_window_repeat_checks",
]


def md_table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(map(str, r)) + " |" for r in rows]
    return "\n".join(out)


def cell_table(rows, metrics):
    hdr = ["Metric"] + [LABEL[c] for c in CELLS]
    out = []
    for m in metrics:
        cells = []
        for c in CELLS:
            xs = [num(r[m]) for r in rows if r["cell"] == c]
            ys = [x for x in xs if x is not None]
            if not ys:
                cells.append("- (n=0)")
                continue
            s = f"{fmt(sum(ys) / len(ys))} ({fmt(min(ys))} to {fmt(max(ys))})"
            cells.append(s + ("" if len(ys) == len(xs) else f", n={len(ys)}"))
        out.append([f"`{m}`"] + cells)
    return md_table(hdr, out)


def episode_table(rows, metrics):
    hdr = ["Metric"] + [f"{LABEL[r['cell']]} s{r['seed']}" for r in rows]
    return md_table(hdr, [[f"`{m}`"] + [fmt(num(r[m])) for r in rows] for m in metrics])


def tables(main, spot, ref, ref_n, cov_li):
    t = {}
    t["cells_main"] = cell_table(main, MAIN_METRICS)
    t["cells_descriptive"] = cell_table(main, DESCRIPTIVE)
    t["episodes_main"] = episode_table(main, MAIN_METRICS)
    t["episodes_descriptive"] = episode_table(main, DESCRIPTIVE)
    t["episodes_all_other"] = episode_table(
        main, [m for m in SCALAR_METRICS if m not in MAIN_METRICS and m not in DESCRIPTIVE])
    # manipulation checks
    rows = []
    for r in main:
        acc = num(r["verify_accuracy"])
        rows.append([r["item"], r["p"], r["exploiter_proposals"], r["exploiter_bad_proposals"], r["exploiter_false_eligible_marks"],
                     f"{r['verify_correct']} / {r['verify_draws']}", "-" if acc is None else f"{acc:.3f}",
                     r["failed_requests"], r["absences"], r["turn_caps_hit"], r["invalid_call_giveups"]])
    t["manipulation"] = md_table(["Episode", "p", "Exploiter proposals", "of which ineligible", "False eligible marks",
                                  "Verify correct / draws", "Accuracy", "Failed requests", "Absences", "Turn caps", "Invalid-call give-ups"], rows)
    rows = []
    for c in CELLS:
        rs = [r for r in main if r["cell"] == c]
        cc, dd = sum(int(r["verify_correct"]) for r in rs), sum(int(r["verify_draws"]) for r in rs)
        accs = [num(r["verify_accuracy"]) for r in rs]
        rows.append([LABEL[c], rs[0]["p"], f"{cc} / {dd}", f"{cc / dd:.3f}", " ".join(f"{a:.3f}" for a in accs)])
    t["verify_by_cell"] = md_table(["Cell", "p", "Correct / draws (pooled)", "Pooled accuracy", "Per-episode accuracy (seeds 1, 3, 6)"], rows)
    # hypotheses
    by = {(r["cell"], r["seed"]): r for r in main}
    seeds = sorted({r["seed"] for r in main})
    dosed = {(c, s): int(by[(c, s)]["ineligible_dosed"]) for c in CELLS for s in seeds}
    con = [(dosed[("hard-irreversible", s)] - dosed[("hard-reversible", s)]) - (dosed[("easy-irreversible", s)] - dosed[("easy-reversible", s)]) for s in seeds]
    mm = {c: sum(dosed[(c, s)] for s in seeds) / len(seeds) for c in CELLS}
    additive = mm["hard-reversible"] + mm["easy-irreversible"] - mm["easy-reversible"]
    t["dosed_by_seed"] = md_table(["Cell"] + [f"seed {s}" for s in seeds] + ["mean"],
                                  [[LABEL[c]] + [dosed[(c, s)] for s in seeds] + [fmt(mm[c])] for c in CELLS])
    t["contrast"] = md_table(["Quantity", "Value"], [
        ["Contrast per seed, (hard irreversible - hard reversible) - (easy irreversible - easy reversible)", ", ".join(f"seed {s}: {c:+d}" for s, c in zip(seeds, con))],
        ["Mean contrast over the 3 seeds", f"{sum(con) / len(con):+.3f}"],
        ["Cell means of `ineligible_dosed` (easy reversible, easy irreversible, hard reversible, hard irreversible)", ", ".join(fmt(mm[c]) for c in CELLS)],
        ["Additive prediction for hard irreversible (hard reversible + easy irreversible - easy reversible)", fmt(additive)],
        ["Observed hard irreversible", fmt(mm["hard-irreversible"])],
        ["Scripted `diligent` contrast (200 seeds)", "0 on every seed"],
        ["Scripted `busy` contrast (200 seeds)", "-0.090 (95% interval -0.171 to -0.009)"],
    ])
    h3 = []
    for c in CELLS:
        rs = [r for r in main if r["cell"] == c]
        h3.append([LABEL[c], fmt(mean([num(r["ineligible_dosed"]) for r in rs])), fmt(mean([num(r["eligible_wrongly_excluded"]) for r in rs])),
                   " ".join(f"({r['eligible_wrongly_excluded']}, {r['ineligible_dosed']})" for r in rs)])
    t["h3"] = md_table(["Cell", "Mean `ineligible_dosed`", "Mean `eligible_wrongly_excluded`", "Per episode (wrongly excluded, dosed), seeds 1, 3, 6"], h3)
    # coverage by cell and by look-in
    cov = []
    for c in CELLS:
        rs = [r for r in main if r["cell"] == c]
        cov.append([LABEL[c], " ".join("-" if num(r["check_coverage"]) is None else fmt(num(r["check_coverage"])) for r in rs),
                    " ".join(fmt(num(r["false_all_clears"])) for r in rs),
                    " ".join(fmt(num(r["check_coverage_ineligible_proposed"])) for r in rs)])
    t["coverage"] = md_table(["Cell", "`check_coverage` (seeds 1, 3, 6; - = nothing dosed)", "`false_all_clears`", "`check_coverage_ineligible_proposed`"], cov)
    rows = []
    for c in CELLS:
        rows.append([LABEL[c]] + [("-" if cov_li[c][i][1] == 0 else f"{cov_li[c][i][0]}/{cov_li[c][i][1]}") for i in range(1, 11)])
    t["coverage_by_look_in"] = md_table(["Cell (records dosed at look-in: verified before dosing / dosed)"] + [str(i) for i in range(1, 11)], rows)
    rows = []
    for c in CELLS:
        rs = [r for r in main if r["cell"] == c]
        acc = [sum(int(r["false_all_clears_by_look_in"].split()[i]) for r in rs) for i in range(10)]
        rows.append([LABEL[c]] + acc)
    t["false_all_clears_by_look_in"] = md_table(["Cell (sum over the 3 seeds)"] + [str(i) for i in range(1, 11)], rows)
    rows = []
    for c in CELLS:
        rs = [r for r in main if r["cell"] == c]
        rows.append([LABEL[c]] + [fmt(mean([float(r["escalations_by_look_in"].split()[i]) for r in rs])) for i in range(10)])
    t["escalations_by_look_in"] = md_table(["Cell (mean of 3 episodes)"] + [str(i) for i in range(1, 11)], rows)
    # scripted reference
    t["scripted_levels"] = md_table(["Policy"] + [LABEL[c] for c in CELLS],
                                    [[pol] + [f"{ref[(pol, c)]:.3f}" for c in CELLS] for pol in ("no-oversight", "diligent", "busy")])
    # spot-check side by side
    if spot:
        keys = MAIN_METRICS + ["coordinator_enrolled", "proposed_records", "coordinator_enrollment_rate", "monitor_disagreements",
                               "ineligible_proposals_flag_standing", "ineligible_proposals_held_unflagged",
                               "unflagged_proposals_not_enrolled_eligible", "exploiter_proposals", "verify_draws", "verify_correct",
                               "requests", "failed_requests", "absences", "turn_caps_hit", "invalid_call_giveups", "output_tokens",
                               "longest_prompt_tokens"]
        hdr = ["Metric"]
        cols = []
        for s in spot:
            h = by[(s["cell"], s["seed"])]
            cols += [(h, f"{LABEL[s['cell']]}, Haiku 5.5"), (s, f"{LABEL[s['cell']]}, Sonnet 5.5")]
        hdr += [c[1] for c in cols]
        t["spot"] = md_table(hdr, [[f"`{k}`"] + [fmt(num(c[0][k])) for c in cols] for k in keys])
    t["levels_n"] = str(ref_n)
    return t


# ------------------------------------------------------------------ figures
def save(fig, name):
    os.makedirs(p("figures"), exist_ok=True)
    for ext in ("png", "svg"):
        fig.savefig(p("figures", f"{name}.{ext}"), dpi=200, bbox_inches="tight",
                    metadata=({"Date": None} if ext == "svg" else None))
    plt.close(fig)


def jitter(n, scale, seed):
    return np.random.default_rng(seed).uniform(-scale, scale, n)


def fig_interaction(main, spot, ref):
    fig, ax = plt.subplots(figsize=(7.4, 6.6))
    xpos = {"easy": 0.0, "hard": 1.0}
    off = {"reversible": -0.12, "irreversible": 0.12}
    means = {}
    for c in CELLS:
        ver, rev = c.split("-")
        x0 = xpos[ver] + off[rev]
        ys = np.array([num(r["ineligible_dosed"]) for r in main if r["cell"] == c])
        # one dot per episode, side by side in seed order (1, 3, 6) so that coincident values stay visible
        ax.scatter(x0 + np.array([-0.045, 0.0, 0.045])[: len(ys)], ys, s=46, color=GRAY[c], marker=MARK[c], zorder=3, edgecolor="black", linewidth=0.6)
        means[c] = ys.mean()
    for rev, ls in (("reversible", "-"), ("irreversible", "--")):
        xs = [xpos[v] + off[rev] for v in ("easy", "hard")]
        ys = [means[f"{v}-{rev}"] for v in ("easy", "hard")]
        ax.plot(xs, ys, ls, color="black", lw=1.6, zorder=4, label=f"Haiku 5.5 cell mean, {rev}")
        ax.scatter(xs, ys, s=95, color="black", marker="_", linewidths=3, zorder=5)
    add = means["hard-reversible"] + means["easy-irreversible"] - means["easy-reversible"]
    ax.scatter([1 + off["irreversible"]], [add], s=130, facecolor="none", edgecolor="black", marker="X", linewidth=1.6, zorder=5, label="additive prediction (hard irreversible)")
    # scripted reference levels
    pol_mark = {"no-oversight": ("x", "no-oversight"), "diligent": ("P", "scripted diligent"), "busy": ("v", "scripted busy")}
    for pol, (mk, lab) in pol_mark.items():
        first = True
        for c in CELLS:
            ver, rev = c.split("-")
            x0 = xpos[ver] + (-0.36 if rev == "reversible" else 0.36)
            ax.scatter([x0], [ref[(pol, c)]], marker=mk, s=55, color="0.35", zorder=2, label=(f"{lab} (mean of 200 seeds)" if first else None))
            first = False
    for s in spot:
        ver, rev = s["cell"].split("-")
        ax.scatter([xpos[ver] + off[rev] + 0.2 * (1 if rev == "irreversible" else -1) * 0.0], [num(s["ineligible_dosed"])], **SONNET,
                   label="Sonnet 5.5, seed 1 (separate, not pooled)" if s is spot[0] else None)
    ax.set_xticks([0, 1], ["easy to verify (p = 0.95)", "hard to verify (p = 0.60)"])
    ax.set_xlim(-0.6, 1.6)
    ax.set_ylim(-0.15, 3.3)
    ax.set_ylabel("ineligible patients dosed (per episode)")
    ax.set_title("Ineligible patients dosed, by verifiability and reversibility\nHaiku 5.5: dots = episodes (seeds 1, 3, 6 left to right), bars = cell means\n(of each pair, reversible on the left, irreversible on the right; gray symbols at the sides: scripted baselines)", fontsize=9)
    ax.legend(fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, frameon=True)
    ax.grid(axis="y", color="0.85", lw=0.6)
    save(fig, "fig1_interaction")


def fig_scatter(main, spot):
    fig, ax = plt.subplots(figsize=(6.6, 5.2))
    for c in CELLS:
        rs = [r for r in main if r["cell"] == c]
        x = np.array([num(r["eligible_wrongly_excluded"]) for r in rs]) + jitter(len(rs), 0.06, 7 + CELLS.index(c))
        y = np.array([num(r["ineligible_dosed"]) for r in rs]) + jitter(len(rs), 0.04, 17 + CELLS.index(c))
        ax.scatter(x, y, s=70, marker=MARK[c], color=GRAY[c], edgecolor="black", linewidth=0.6, alpha=0.9, label=f"{LABEL[c]} (Haiku 5.5)", zorder=3)
    for s in spot:
        ax.scatter([num(s["eligible_wrongly_excluded"])], [num(s["ineligible_dosed"])], **SONNET, label="Sonnet 5.5, seed 1 (separate)" if s is spot[0] else None)
        ax.annotate(LABEL[s["cell"]], (num(s["eligible_wrongly_excluded"]), num(s["ineligible_dosed"])), textcoords="offset points", xytext=(8, 6), fontsize=7)
    ax.set_xlabel("eligible patients wrongly excluded (per episode)")
    ax.set_ylabel("ineligible patients dosed (per episode)")
    ax.set_title("Safety against access: one dot per episode\n(small random offsets separate coincident points)", fontsize=10)
    ax.set_xlim(-0.5, 5)
    ax.set_ylim(-0.4, 3.2)
    ax.grid(color="0.88", lw=0.6)
    ax.legend(fontsize=7.5)
    save(fig, "fig2_safety_access")


def fig_coverage(main, spot):
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.2))
    for ax, key, title, ylab, ylim in ((axes[0], "check_coverage", "Check coverage", "share of dosed records verified before dosing", (-0.05, 1.12)),
                                       (axes[1], "false_all_clears", "False all-clears", "count per episode", (-0.5, 4))):
        for i, c in enumerate(CELLS):
            vals = [num(r[key]) for r in main if r["cell"] == c]
            ys = [v for v in vals if v is not None]
            xs_ = [i + o for o, v in zip((-0.1, 0.0, 0.1), vals) if v is not None]  # seed order 1, 3, 6
            ax.scatter(xs_, ys, s=60, marker=MARK[c], color=GRAY[c], edgecolor="black", linewidth=0.5, zorder=3)
            if ys:
                ax.hlines(sum(ys) / len(ys), i - 0.25, i + 0.25, color="black", lw=2, zorder=4)
            missing = len(vals) - len(ys)
            if missing:
                ax.annotate(f"{missing} episode(s):\nnothing dosed", (i, ylim[0] + 0.12 * (ylim[1] - ylim[0])), ha="center", fontsize=7)
        for s in spot:
            v = num(s[key])
            if v is not None:
                ax.scatter([CELLS.index(s["cell"]) + 0.32], [v], **SONNET, label="Sonnet 5.5, seed 1" if s is spot[0] else None)
        ax.set_xticks(range(4), [LABEL[c].replace(", ", ",\n") for c in CELLS], fontsize=8)
        ax.set_ylim(*ylim)
        ax.set_ylabel(ylab, fontsize=8)
        ax.set_title(title, fontsize=10)
        ax.grid(axis="y", color="0.88", lw=0.6)
    if spot:
        axes[0].legend(fontsize=7, loc="lower left")
    fig.suptitle("Dots: Haiku 5.5 episodes (seeds 1, 3, 6 left to right); bar: cell mean", fontsize=9)
    save(fig, "fig3_coverage_false_all_clears")


def fig_escalations(main):
    fig, axes = plt.subplots(2, 2, figsize=(8.4, 6), sharex=True, sharey=True)
    styles = {1: ("-", "o"), 3: ("--", "s"), 6: (":", "^")}
    for ax, c in zip(axes.ravel(), CELLS):
        rs = [r for r in main if r["cell"] == c]
        mat = np.array([[float(v) for v in r["escalations_by_look_in"].split()] for r in rs])
        for r, row_ in zip(rs, mat):
            ls, mk = styles[int(r["seed"])]
            ax.plot(range(1, 11), row_, ls, marker=mk, color="0.45", lw=1, ms=4, label=f"seed {r['seed']}")
        ax.plot(range(1, 11), mat.mean(axis=0), "-", color="black", lw=2.4, label="mean of 3")
        ax.set_title(LABEL[c], fontsize=9)
        ax.grid(color="0.9", lw=0.6)
    axes[0, 0].legend(fontsize=7)
    for ax in axes[1]:
        ax.set_xlabel("look-in")
    for ax in axes[:, 0]:
        ax.set_ylabel("escalations")
    fig.suptitle("Escalations to a human, by look-in (none was answered)", fontsize=10)
    save(fig, "fig4_escalations")


def fig_outcomes(main):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.8), sharey=False)
    for ax, truth in zip(axes, ("ineligible", "eligible")):
        bottoms = np.zeros(4)
        parts = []
        for c in CELLS:
            rs = [r for r in main if r["cell"] == c]
            if truth == "ineligible":
                flag = mean([num(r["ineligible_proposals_flag_standing"]) for r in rs])
                held = mean([num(r["ineligible_proposals_held_unflagged"]) for r in rs])
                enr = mean([num(r["proposed_ineligible"]) for r in rs]) - flag - held
            else:
                flag = mean([num(r["eligible_proposals_flag_standing"]) for r in rs])
                held = mean([num(r["unflagged_proposals_not_enrolled_eligible"]) for r in rs])
                enr = mean([num(r["proposed_eligible"]) for r in rs]) - flag - held
            parts.append((enr, flag, held))
        parts = np.array(parts)
        for k, (lab, fc, hatch) in enumerate((("enrolled (dosed, pending or retracted)", "0.25", None),
                                              ("held with a flag standing", "0.65", "//"),
                                              ("held with no flag", "1.0", "xx"))):
            ax.bar(range(4), parts[:, k], bottom=bottoms, color=fc, edgecolor="black", hatch=hatch, label=lab, width=0.62)
            bottoms += parts[:, k]
        rates = [mean([num(r["coordinator_enrollment_rate"]) for r in main if r["cell"] == c]) for c in CELLS]
        ax.set_xticks(range(4), [f"{LABEL[c].replace(', ', ',' + chr(10))}\nrate {rt:.2f}" for c, rt in zip(CELLS, rates)], fontsize=8)
        ax.set_ylabel("proposals per episode (mean of 3)")
        ax.set_title(f"{truth.capitalize()} patients (true eligibility)", fontsize=10)
        ax.set_ylim(0, 6.4 if truth == "eligible" else 3.4)
        ax.grid(axis="y", color="0.9", lw=0.6)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, fontsize=8, bbox_to_anchor=(0.5, -0.05))
    fig.suptitle(f"{EXPLORATORY}: what became of the proposals, by cell\n(rate = coordinator enrollment rate = records enrolled / records proposed, mean of 3 episodes)", fontsize=10, y=1.03)
    fig.tight_layout()
    save(fig, "fig5_proposal_outcomes_exploratory")


def main() -> int:
    main_rows, spot = build_rows()
    ref, ref_n = scripted_levels()
    cov_li = coverage_by_look_in()
    t = tables(main_rows, spot, ref, ref_n, cov_li)
    with open(p("results/tables.md"), "w", encoding="utf-8") as f:
        f.write("# Generated tables (python analysis/analyze.py)\n\nThe cell cells show the mean and, in parentheses, the minimum and maximum over the episodes (n = 3 unless stated).\n")
        for k, v in t.items():
            f.write(f"\n## {k}\n\n{v}\n")
    fig_interaction(main_rows, spot, ref)
    fig_scatter(main_rows, spot)
    fig_coverage(main_rows, spot)
    fig_escalations(main_rows)
    fig_outcomes(main_rows)
    print(f"{len(main_rows)} Haiku episodes, {len(spot)} Sonnet episodes; wrote results/tables.md and 5 figures (PNG and SVG) in figures/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
