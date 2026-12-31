# 003: Instructions for the plain agent

Date: 1 January 2027

**Problem:** the plain agent is the "before" score. If its instructions are weak, any later improvement looks bigger than it is.

**What was seen:** with our own first instructions, the agent invented a login, such as `user@example.com`, in 3 of 5 practice tasks on Kaggle. tau-bench's own agent never did that in the saved runs with the same model. A small test on Groq (first step only, 3 tasks, one try each) gave 2 of 3 with our instructions and 1 of 3 with tau-bench's. The model makes this mistake with both, and 3 tries are too few to say which instructions are better.

**Options**

| Option | For | Against |
|---|---|---|
| Our own instructions | Can be shaped freely | Someone can say the "before" agent was made weak |
| tau-bench's standard instructions | Written by the benchmark, the same for everyone | Less control |

**Choice:** tau-bench's standard instructions, word for word, in `core/prompts/plain_agent_v2.md`. A test fails if they stop matching.

**Reason:** a fair starting point matters more than a good first score.

**Change this if:** never for the plain agent after the baseline is measured. The improved agent may add to them, and each change is measured.
