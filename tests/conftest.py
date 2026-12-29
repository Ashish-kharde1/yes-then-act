import os

# LiteLLM downloads a price list when it is imported. Tests must work offline.
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
