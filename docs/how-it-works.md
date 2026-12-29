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

## 2. The agent loop

**What it does:** takes the chat so far and returns one decision: a reply to the customer, or one tool call.

**The flow**, for the customer message "Cancel my order #W1":

1. `core/chat.py` holds the chat as a list of events: customer message, reply, tool call, tool result.
2. `core/decide.py` puts the shop rules in front of that list and asks the model.
3. `llm/client.py` sends the request, with a time limit and a few retries, and counts the tokens.
4. `read_answer` in `core/decide.py` turns the answer into a `Reply` or a `ToolCall`, for example `get_order(#W1)`.
5. The caller runs the tool, adds the result to the chat, and asks again. After a reply, it waits for the customer.

Step 5 is the loop. It is not part of the agent: tau-bench or the live demo does it. `tests/unit/test_agent_loop.py` has a small version with a fake model and a fake shop.

**Why this way**

- The agent only decides, so the same agent works in the benchmark and in the live demo.
- The model remembers nothing between questions, so every question holds the whole chat.
- There is no LangGraph yet, so the loop is easy to see. It comes with the checks in Phase 3.

**What can go wrong**

- The model gives two tool calls, broken JSON, an empty answer or half an answer: `BadAnswerError` says which one. Nothing is guessed or repaired.
- The model server is busy or slow: the client tries again a few times, then raises the error. A wrong request fails at once.
- The agent acts without a "yes" or uses a made-up ID: **nothing stops it yet**, on purpose. The baseline must show these mistakes first.
