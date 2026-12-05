import os

API_KEY = os.getenv("OPENROUTER_API_KEY")

BASE_URL = os.getenv(
    "OPENROUTER_BASE_URL",
    default="https://openrouter.ai/api/v1"
)

MODEL = os.getenv(
    "OPENROUTER_MODEL",
    default="anthropic/claude-haiku-4.5"
)