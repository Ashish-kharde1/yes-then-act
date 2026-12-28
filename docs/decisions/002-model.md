# 002: Models for the agent and the simulated customer

Date: 29 December 2026

**Problem:** every test run needs two models, one to play the agent and one to play the customer. Both must be free, fit on Kaggle's two T4 GPUs, and stay the same for the whole project, or the scores cannot be compared.

**How they were compared:** the same 5 practice tasks (50, 57, 73, 75, 80), tau-bench's own agent, one try each. Every chat was read, because 5 tasks are too few to choose by score.

| Agent | Customer | Solved | Time for 5 tasks | What the chats showed |
|---|---|---|---|---|
| Qwen3-14B | Qwen3-14B | 3/5 | 4.2 min | Agent got stuck on order ids without `#`, and once never checked who the customer was |
| gpt-oss-20b, low | gpt-oss-20b, low | 3/5 | 3.5 min | Better agent, but the customer invented facts in 3 of 5 chats |
| gpt-oss-20b, low | gpt-oss-20b, medium | 4/5 | 15.0 min | Customer repeated itself, showed its thinking, and spoke as the agent in 2 chats |
| gpt-oss-20b, low | Qwen3-14B | 2/5 | 5.7 min | Customer stayed in its role, invented details in 2 of 5 chats, and never ended task 50 |

"Low" and "medium" are reasoning levels. Tasks 50 and 57 expect no change in the shop database, so an agent that does nothing also passes them.

**Choice**

| Role | Model | Server | Settings |
|---|---|---|---|
| Agent | gpt-oss-20b (MXFP4, GGUF) | llama.cpp b13735 | reasoning low, temperature 0 |
| Customer | Qwen3-14B-AWQ | vLLM 0.32.0 | thinking off, temperature 0.7, top_p 0.8, top_k 20 |

Exact model versions are in `notebooks/01_kaggle_smoke.ipynb`.

**Reason**

- **Agent:** gpt-oss-20b made better tool calls and checked the customer's identity more often. It is also on Groq, so the live demo can use the same model.
- **Customer:** Qwen3-14B stayed in its role in every chat. The pair with the lowest score was chosen on purpose, because a customer that swaps roles makes every score meaningless.
- **Cost:** without the endless chat, a task took about 40 seconds. At that speed the 45 practice tasks need about 30 minutes, and the final exam (29 tasks, 3 tries, 2 agents) about 2 hours. Kaggle gives 30 GPU hours a week. Harder tasks may take longer.

**Known problems**

- The customer still invents details, such as a gift card number in task 75. These failures get their own label, and both agents face the same customer.
- In task 50 the customer kept arguing after it was transferred, until the message limit. Our own agent will end the chat after a transfer, with the same rule for the plain and the improved agent.
- The customer uses some randomness, so runs differ. The final exam uses 3 tries per task.

**Change this if:** customer mistakes cause so many failures in the baseline that agent mistakes cannot be measured. Then every earlier run must be repeated with the new model.
