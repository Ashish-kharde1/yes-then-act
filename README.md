# Reliable Support Agent

A customer support agent that does real tasks correctly and stops when it should not act.
It is measured on [tau-bench](https://github.com/sierra-research/tau2-bench) retail tasks: a plain agent first, then the improved one.

**Status:** setup. No results yet.

## Benchmark setup

Needs Linux or WSL, Git and [uv](https://docs.astral.sh/uv/). The version is pinned, because scores from different versions cannot be compared.

```bash
git clone https://github.com/sierra-research/tau2-bench.git ~/tau2-bench
cd ~/tau2-bench
git checkout 9daa383b5fe51615248e320759c86a9e100ba5fa
uv sync --frozen --extra knowledge
.venv/bin/tau2 check-data
```

## Design

Open `docs/diagrams/index.html` in a browser (needs internet) to see the architecture, flow, schema and API diagrams.
