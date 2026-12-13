# Upstream

This repository is a fork of [`anthropics/multi-agent-political-economy`](https://github.com/anthropics/multi-agent-political-economy)
(Apache-2.0). The code, prompts and runner (`harness/`) of the five upstream experiments are
unchanged.

| | |
|---|---|
| Upstream commit our work starts from | `29170f74b16c08026b782281bc0ea0f052837132` ("Initial release") |
| Upstream branch | `main` |
| Upstream HEAD checked | 2026-12-12 (the fork's `main` was at this commit when cloned) |

Everything after that commit is ours:

- `trial_oversight/`: the new experiment (a sixth, registered with the runner).
- `tests/`, `analysis/`, `docs/`, `results/`, `figures/`: tests, analysis, write-ups and outputs.
- `UPSTREAM.md` (this file) and one added line in `NOTICE`.

The only edits to upstream files are the two registration edits the runner requires, one added hook in
`harness/cli.py`, plus the README rewrite and `.gitignore` entries described in `docs/DESIGN.md`:

- `harness/cli.py`: `"trial_oversight"` added to the `EXPERIMENTS` tuple.
- `harness/cli.py`: an optional driver hook `client_for(seat)`. `_seat_maker` uses it when the driver
  defines it: a seat for which it returns a client is played by that client (model name recorded as
  `scripted`) and every other seat by the run's client. `_first_request` leaves such seats out of the
  seats it wakes first, so the first request is a model request. A driver without `client_for` (all five
  upstream experiments) behaves exactly as before. Used by `trial_oversight` for its scripted exploiter
  (`docs/DESIGN.md`, sections 2 and 13.3).
- `pyproject.toml`: `"trial_oversight*"` added to `[tool.setuptools.packages.find] include`.

To see exactly what differs from upstream: `git diff 29170f74b16c08026b782281bc0ea0f052837132 -- harness pyproject.toml NOTICE LICENSE`.
