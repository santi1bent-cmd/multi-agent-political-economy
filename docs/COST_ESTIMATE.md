# Cost estimate for the model runs

Status: **estimate for the current plan; no model call has been made.** Every number below comes from
scripted (stand-in) runs and the price list; nothing was measured on a model. Each paid run is followed by
a report of its actual usage and cost, and the next run starts only on the project owner's go-ahead. No
spending cap is assumed or set in this repository.

The plan: (1) smoke test, 2 episodes on `claude-haiku-5-5` (seed 2: easy + reversible, hard +
irreversible); (2) main run, 12 episodes on `claude-haiku-5-5`; (3) spot-check, 2 episodes on
`claude-sonnet-5-5` (seed 1: easy + reversible, hard + irreversible).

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
five minutes apart, and that the prompt is long enough to be cached (this is 512 tokens for both Haiku 5.5 and Sonnet 5.5 according to the prompt-caching page, and every
request here is longer). The "ceiling" case drops caching altogether.

## Estimates

Per episode (the same request pattern in every cell):

| Case | Assumptions | Haiku 5.5 | Sonnet 5.5 |
|---|---|---|---|
| Low | 116 requests, 300 output tokens each, 4.0 characters per token, caching works | $0.03 | $0.56 |
| High | 232 requests (2x), 2,000 output tokens each, 3.0 characters per token, caching works | $0.39 | $6.79 |
| Ceiling | as High, no caching at all (a bound, not an estimate) | $1.20 | $24.05 |

By stage, for the current plan:

| Stage | Low | High | Ceiling |
|---|---|---|---|
| Smoke test: 2 Haiku 5.5 episodes | $0.06 | $0.77 | $2.40 |
| Main run: 12 Haiku 5.5 episodes | $0.37 | $4.63 | $14.43 |
| Spot-check: 2 Sonnet 5.5 episodes | $1.12 | $13.58 | $48.09 |
| **Everything** | **$1.56** | **$18.98** | $64.93 |

A failed episode that is rerun in full adds its cost again; those reruns are not in the table.

The spread is almost entirely the assumption about thinking length, which the stand-ins cannot show.
The smoke test measures it. After it, this estimate is redone from the real usage (and from real token
counts, see below) before the main run.

**Longest prompt (for Haiku 5.5's 100,000-token price line).** Low case about 14K tokens; the high case
reaches about 97K only because it assumes 2,000 thinking tokens on twice as many requests. The real
longest prompt is read from the run's usage after each run (`analysis/usage_report.py`).

## What happens after each paid run

`python analysis/usage_report.py RUN_DIR` totals the tokens by kind and the cost at the table's prices
from the run's request log (`requests.jsonl`), by model and by episode, and lists the longest prompt and
any request over 100,000 tokens. That report is given to the project owner before the next run starts.

## Token counts

The estimates convert characters to tokens at assumed ratios. `python analysis/count_tokens.py` calls
the token-counting endpoint (no text is generated) on the first request of each of the six seats and
prints characters, tokens and tokens per character for both models; those ratios replace the assumed
ones. It needs `ANTHROPIC_API_KEY` in the environment and has not been run. `--dry-run` prints character
counts without the network.

## Not covered

- Token counts are from character counts until the count above is run.
- Taxes, the data-residency multiplier (not used) and account-level discounts are not included.
