"""
Single place where the LLM is configured. OpenRouter exposes an OpenAI-compatible API, so we use LangChain's ChatOpenAI
and simply point it at OpenRouter's base URL.
"""
import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# Same model family you used on Groq (Llama 3.3 70B), served via OpenRouter.
# Change it in .env (OPENROUTER_MODEL=...) without touching code.
DEFAULT_MODEL = "meta-llama/llama-3.3-70b-instruct"


def get_llm(temperature: float = 0.7) -> ChatOpenAI:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError(
            "OPENROUTER_API_KEY is missing. Create a key at "
            "https://openrouter.ai/settings/keys and add it to your .env file."
        )

    return ChatOpenAI(
        model=os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL),
        api_key=api_key,
        base_url=OPENROUTER_BASE_URL,
        temperature=temperature,
        timeout=90,          # seconds; OpenRouter may route to a slower provider
        max_retries=3,       # retries on 429 / 5xx with backoff
        # Optional headers OpenRouter uses for app attribution (safe to keep or delete)
        default_headers={
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "TripMate AI",
        },
    )


llm = get_llm()
