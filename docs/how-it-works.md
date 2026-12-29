# How it works

One short part for each piece, added when the piece is built.

## 1. Project setup

**What it does:** keeps broken code out of `main`, or at least makes it visible at once.

**The flow**

1. `uv sync` installs the exact tool versions from `uv.lock`, so the laptop and CI match.
2. On `git commit`, pre-commit runs ruff and mypy. If one fails, the commit is stopped.
3. On `git push`, GitHub Actions runs the same checks and pytest on a clean Linux machine.

| Check | Question it answers |
|---|---|
| ruff check | Any likely bugs, unused code or missing type hints? |
| ruff format | Is the code laid out the same way everywhere? |
| mypy | Do the types fit together, such as text where text is expected? |
| pytest | Does the code do what we said it does? |

**Why this way:** checks done by hand get forgotten. The pre-commit hooks use the tools in `uv.lock` instead of their own copies, so there is one version of each tool.

**What can go wrong**

- pre-commit works only after `uv run pre-commit install` on that computer, and `git commit --no-verify` skips it. CI still catches the problem.
- CI runs after the push, so it reports a problem on `main` but does not block it.
- Green checks do not mean the agent is good. Real model runs happen on Kaggle, not in CI.
