# YesThenAct

[![CI](https://github.com/Ashish-kharde1/yes-then-act/actions/workflows/ci.yml/badge.svg)](https://github.com/Ashish-kharde1/yes-then-act/actions/workflows/ci.yml)

An AI agent that completes customer requests, with safety checks and measured reliability.

It reads the shop's rules, looks up the customer's order, makes the change, and stops when it should not act. A mistake changes a real order, so the main work here is finding where a plain agent fails, fixing it, and measuring the difference.

## Results

None yet. This table will be filled only from saved runs.

| | Plain agent | This agent |
|---|---|---|
| Hidden tasks solved (29 tasks, 3 tries each) | | |
| Solved in all 3 tries | | |
| Rule-breaking actions | | |
| Trick attempts blocked | | |
| Tokens and time per task | | |

## Design

Open `docs/diagrams/index.html` in a browser (needs internet) for the architecture, flow, schema and API diagrams, made with the Excalidraw SDK. This is the planned design. So far, the plain agent works inside tau-bench. The safety checks and the live demo are not built yet.

Code is split by what it is allowed to know:

```
src/yes_then_act/
├── core/       the agent: reads the chat and decides one next step
├── llm/        sends the chat to a model, with a time limit and retries
└── adapters/   connects the agent to tau-bench, later also to the live demo
notebooks/      runs on Kaggle GPUs
tests/          unit/ for single parts, integration/ for parts working together
docs/           how each part works, and why it was chosen
```

`core/` and `llm/` must not import tau-bench or an adapter. Ruff fails if they do, so the tested agent and the demo agent stay the same.

## How it is measured

Both agents run the retail tasks of [tau-bench](https://github.com/sierra-research/tau2-bench), with the same free open model and the same settings. Only the tasks that need no paid AI judge are used, and the simulated customer also runs on a free model. These are **not official scores** and must not be compared with the tau-bench leaderboard.

## Benchmark setup

Needs Linux or WSL, Git and [uv](https://docs.astral.sh/uv/). The version is pinned, because scores from different versions cannot be compared.

```bash
git clone https://github.com/sierra-research/tau2-bench.git ~/tau2-bench
cd ~/tau2-bench
git checkout 9daa383b5fe51615248e320759c86a9e100ba5fa
uv sync --frozen --extra knowledge
.venv/bin/tau2 check-data
```

## Development

Needs [uv](https://docs.astral.sh/uv/). It installs the exact versions in `uv.lock`.

```bash
uv sync
uv run pre-commit install   # checks lint, format and types before each commit
uv run pytest
```

The tau-bench tests are skipped unless `TAU2_DATA_DIR` points to the `data` folder of the benchmark setup above, for example `TAU2_DATA_DIR=~/tau2-bench/data uv run pytest`. On Windows, also set `PYTHONUTF8=1`. CI always runs them.
