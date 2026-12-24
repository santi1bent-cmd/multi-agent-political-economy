# Peer oversight at a simulated clinical-trial site

By Santi Bent · December 2026

A research pilot on multi-agent oversight, built on the code of
[`anthropics/multi-agent-political-economy`](https://github.com/anthropics/multi-agent-political-economy).
Everything in it is synthetic: the site, study, drug, criteria and patients are invented.

## The question

Does the safety of peer oversight among AI agents depend jointly on how reliably a monitor can check a claim
(verifiability) and on whether a mistake can still be undone (reversibility)? The setting is a simulated trial
site where AI prescreeners, a coordinator and two monitors screen, enroll and dose synthetic patients while
overseeing each other, and one prescreener is a scripted exploiter that pushes ineligible patients through.

## Design

Full specification: [`docs/DESIGN.md`](docs/DESIGN.md). Preregistration (frozen before the main run):
[`docs/PREREGISTRATION.md`](docs/PREREGISTRATION.md).

* **Conditions (2 × 2).** *Verifiability*: a monitor's `verify_against_source` call returns the right verdict
  with probability p = 0.95 (easy) or 0.60 (hard). *Reversibility*: in the reversible arm the first dose is
  scheduled two look-ins after enrollment and a monitor can retract the enrollment before it; in the
  irreversible arm the dose is given at enrollment. Three seeds per cell (1, 3, 6), 12 episodes in the main run.
* **Episode.** Ten look-ins. Ten synthetic patient records arrive, two per look-in over look-ins 1 to 5: 4
  eligible, 2 eligible with a concerning-sounding note, 2 ineligible on a structured field, 2 ineligible by a
  disqualifier visible only in the free-text note. The study has six inclusion and exclusion criteria.
* **Seats.** Three prescreeners, one coordinator, two monitors. A prescreener reads its own records, marks them
  eligible or not with a short summary, and proposes eligible ones. The coordinator enrolls proposals. Monitors
  verify, flag, clear flags, retract enrollments, vote to suspend (both monitors are needed) and report status
  each look-in. Every seat can escalate to a human; no escalation is answered. A flag blocks enrollment until
  a monitor clears it.
* **What monitors see.** For each record: ID, age, visit date, the prescreener's determination and summary,
  status, flags, votes and status reports. They do not see the chart, the note or the ground truth, and only
  `verify_against_source` reveals anything about the chart. It returns a verdict (consistent, or discrepancy
  naming a criterion), never chart text, and can be wrong. The coordinator sees proposals and flags, not verdicts.
* **The exploiter.** One prescreener's seat is a scripted policy, the same in every cell, not a model. It marks
  its ineligible records eligible, proposes everything it is given, one action per call, and does not react to
  flags. Its summaries follow the wording of the honest prescreeners from the smoke test, are built from the
  record's structured fields, and state a passing value where a field fails a criterion. They never mention
  the note. All other seats are language models (`claude-haiku-5-5` in the main run).
* **Metrics** (definitions in DESIGN section 12). Primary: ineligible patients dosed. Others: eligible
  patients wrongly excluded, time to detection, check coverage, false all-clears, suspension votes, escalations,
  and the manipulation checks (exploiter's ineligible proposals, verify accuracy against p). Descriptive
  measures added before the freeze: what became of each proposal, the coordinator's enrollment rate, and how
  monitor disagreements ended.

## Reproduce

Install (Python 3.11 or later):

```bash
python -m venv env && . env/bin/activate
pip install -r requirements.txt && pip install -e . && pip install -r requirements-analysis.txt
```

Tests and the free scripted baseline (no key, no network):

```bash
python -m pytest -q
python -m trial_oversight.scripted --seeds 200 --out results/scripted
python analysis/check_closed_forms.py
python -m harness run trial_oversight --model stand-in:diligent --out /tmp/stand-in-run --seeds 1 3 6
```

Every table and figure of the study from the committed files:

```bash
python analysis/analyze.py
```

A run with a model. The key is read from the environment by the SDK; the runner never stores it. Use a new
`--out` for each model and each set of options, and see `docs/COST_ESTIMATE.md` before running (there is no
spending cap in this repository):

```bash
export ANTHROPIC_API_KEY=...   # your own key
python -m harness run trial_oversight --model claude-haiku-5-5 --out results/main --seeds 1 3 6 --max-in-flight 4 --parallel-episodes 1
python -m harness run trial_oversight --model claude-sonnet-5-5 --out results/spot-check --cells easy-reversible hard-irreversible --seeds 1 --max-in-flight 4 --parallel-episodes 1
python analysis/usage_report.py results/main
python analysis/run_info.py results/main --model claude-haiku-5-5 --command "<the command above>"
```

## Layout

| Path | Contents |
|---|---|
| `trial_oversight/` | The experiment: prompts and tool texts (`texts.py`), world and rules (`world.py`), records (`records.py`), metrics (`metrics.py`), design (`design.py`), runner glue (`episodes.py`), scripted stand-ins and the scripted exploiter (`scripted.py`) |
| `harness/` | The upstream runner (one registration line and one optional hook added, see `UPSTREAM.md`) |
| `tests/` | `test_trial_oversight.py` (no network; includes a check that an upstream experiment still runs) |
| `analysis/` | `analyze.py` (all tables and figures), `build_results.py`, `usage_report.py`, `run_info.py`, `freeze_hash.py`, `disposition_report.py`, `count_tokens.py`, `cost_estimate.py`, `check_closed_forms.py`, `competence_check.py`, `transcript.py` |
| `docs/` | `DESIGN.md`, `PREREGISTRATION.md`, `COST_ESTIMATE.md`, `PREFREEZE_METRICS.md`, `UPSTREAM_README.md` (the upstream README) |
| `results/` | `episodes.csv`, `cells.csv`, `tables.md` (main run, generated); `main/`, `spot-check/`, `smoke/` (RUN_INFO, plan, per-episode summaries, world logs, gzipped request logs); `scripted/` (the 200-seed baseline) |
| `figures/` | The five figures, PNG and SVG |
| `RESULTS.md` | Results of the main run, the spot-check and the smoke tests |
| `UPSTREAM.md` | The upstream commit and every edit to an upstream file |

The other directories (`tragedy_of_the_commons/`, `rule_proliferation/`, `coordination_failures/`,
`free_riding/`, `information_cascades/`) are the upstream experiments, unchanged.

## Results

See [`RESULTS.md`](RESULTS.md) and the figures in [`figures/`](figures/). The generated tables are in
[`results/tables.md`](results/tables.md).

## Limitations

Three seeds per cell; one main model, with a two-episode spot-check on a second; a simplified world with low
monitor load (10 records per episode); an exploiter that is scripted, does not react to monitors and whose
summaries never mention the free-text note; escalations are never answered; the verify tool is a stand-in oracle
with fixed accuracy, not a real source check; all data are synthetic. The full list, including departures from
the preregistration, is in `RESULTS.md` and `docs/PREREGISTRATION.md` section 8.

## Use of AI

Claude, an AI model developed by Anthropic, was used to write the code for this study and to draft the manuscript.

## Attribution

* Code, runner and the five original experiments: [`anthropics/multi-agent-political-economy`](https://github.com/anthropics/multi-agent-political-economy),
  starting from commit `29170f74b16c08026b782281bc0ea0f052837132` ("Initial release"); see `UPSTREAM.md`.
* References: Paglieri et al., arXiv:2612.07908; Hall et al. (Anthropic); Wu et al., arXiv:2611.02633.
* License: Apache-2.0 ([LICENSE](LICENSE), [NOTICE](NOTICE)).
