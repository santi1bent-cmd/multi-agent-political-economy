# Cost estimate for the model runs

Status: **proposed, not yet approved. No model call has been made.** Every number below comes from
scripted (stand-in) runs and the price list; nothing was measured on a model.

Reproduce: `PYTHONPATH=. python analysis/cost_estimate.py` (no network, no key).

## What the estimate is built from

**Requests.** The `diligent` stand-in plays the 12 model-run episodes (seeds 1, 3, 6 in the four
cells). Each tool call is one request (one tool call per reply; harness setting). Result: **116
requests per episode**, the same in all four cells:

| Seat | Requests per episode |
|---|---|
| prescreener-1, -2, -3 | 19.3, 19.7, 20.0 |
| coordinator-1 | 15 |
| monitor-1, monitor-2 | 21 each |

A model will not follow this script exactly: it may read a record twice, write text before acting, or
re-check. The estimate brackets this with a multiplier on the request count (1.0 to 2.0).

**Prompt length.** Each request carries the seat's whole conversation so far (system prompt, tools,
every screen and tool result, its own earlier replies). Measured in characters on the stand-in runs:
fixed part (system prompt plus tool definitions) about 2.6 to 2.8K characters for the coordinator, 3.7
to 4.2K for a prescreener, 4.7 to 4.9K for a monitor; mean whole prompt 10.6K characters, longest 31.6K.
Characters are converted to tokens at 4.0 per token (low case) or 3.0 (high case). **Token counts
were not measured with a tokenizer** (the token-counting endpoint needs a key; see "Not covered").

**What the stand-ins cannot show: reply length.** Output tokens per request depend on how much a model
thinks (the harness requests adaptive thinking and keeps thinking blocks in the conversation, so they
are billed as output once and then sit in every later prompt of that seat). Assumed 300 output tokens
per request (low) or 2,000 (high).

**Prices** (USD per million tokens, from the model pricing table at
https://platform.claude.com/docs/en/about-claude/pricing, read on the date of this estimate):

| Model | Input | Output | 5-minute cache write | Cache read |
|---|---|---|---|---|
| `claude-sonnet-5-5` | $2 | $10 | $2.50 | $0.10 |
| `claude-haiku-5-5`, prompt up to 100,000 tokens | $0.10 | $0.50 | $0.125 | $0.01 |
| `claude-haiku-5-5`, prompt over 100,000 tokens | $0.50 | $2.50 | $0.625 | $0.05 |

Haiku 5.5's higher prices apply per request when that request's prompt (cache reads and writes
included) exceeds 100,000 tokens. **Longest prompt in these estimates: about 14K tokens (low), about
97K tokens (high; close to the threshold only because the high case assumes 2,000 thinking tokens on
twice as many requests).** The estimator switches to the higher Haiku price for any request over the
line; the high case does not reach it. The real longest prompt will be read from the run accounting
(`longest_prompt_tokens` in each summary).

**Caching.** The harness sets `cache_control: ephemeral` on every request. A request is charged cache
reads for the part of its prompt that the seat's previous request already wrote, and cache writes for
the rest (new screen, results, last reply). This assumes a seat's consecutive requests are less than
five minutes apart, and that the prompt is long enough to be cached (the minimum cacheable length per
model was not looked up; Haiku's may be higher than Sonnet's, in which case Haiku costs more than
shown, but Haiku is cheap enough that this changes little). The "ceiling" case drops caching altogether.

## Estimates

| Case | Assumptions | Sonnet 5.5, per episode | Haiku 5.5, per episode |
|---|---|---|---|
| Low | 116 requests, 300 output tokens each, 4.0 characters per token, caching works | $0.56 | $0.03 |
| High | 232 requests (2x), 2,000 output tokens each, 3.0 characters per token, caching works | $6.79 | $0.39 |
| Ceiling | as High, no caching at all (bound, not an estimate) | $24.05 | $1.20 |

Totals (the model run is 12 episodes per model: 2 x 2 x 3; the smoke test is three episodes: Sonnet
easy+reversible, Sonnet hard+irreversible, Haiku easy+reversible):

| | Low | High | Ceiling |
|---|---|---|---|
| Smoke test (2 Sonnet + 1 Haiku episode) | $1.15 | $13.96 | $49.30 |
| 12 episodes, Sonnet 5.5 | $6.73 | $81.48 | $288.56 |
| 12 episodes, Haiku 5.5 | $0.37 | $4.63 | $14.43 |
| **Everything** (smoke test + both models) | **$8.26** | **$100.07** | $352.28 |

The spread is almost entirely the assumption about thinking length. The smoke test measures it, and I
would redo this estimate from the smoke test's real usage before the 12 episodes (Step 5 is a
separate checkpoint in any case).

## Proposed hard spending limit

- **Total: $130 for everything** (smoke test, both 12-episode runs, and reruns after documented bug
  fixes), about 1.3 times the High case. The Ceiling case is not planned for.
- Enforcement outside my own code: **a spend limit set by you on the workspace or key** in the
  Anthropic Console, at $130. This is the only limit that cannot be exceeded by a bug in this repository.
- Enforcement inside the run: runs go one model at a time. After each, I read the real usage from the
  run accounting and total it; if the running total passes the cap I stop before starting the next run.
  Within a run the harness has no spending cap (it has a per-episode deadline), so the limit within a
  run is the Console limit.
- Stages: smoke test up to $20 (High case $14); after reading its usage I re-estimate and ask before
  anything else. The 12 Sonnet episodes up to $100 (High case $81); Haiku up to $10 (High case $5).

## Not covered

- Token counts come from character counts, not a tokenizer. The count endpoint is free but needs the
  key, which I do not have; I can use it on one dumped first request per seat if you approve that call.
- A failed episode that must be rerun in full adds its cost again; the cap includes that.
- Taxes, the data-residency multiplier (not used) and any account-level discounts are not included.
