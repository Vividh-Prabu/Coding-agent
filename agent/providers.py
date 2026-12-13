import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# Only providers that work with free-tier / zero-cost API keys
PROVIDERS = [
    {
        "name": "gemini",
        "api_key": os.getenv("GEMINI_API_KEY"),
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": "gemini-4-hydrogen",
    },
    {
        "name": "gemini-flash",
        "api_key": os.getenv("GEMINI_API_KEY"),
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": "gemini-3.8-flash",
    },
    {
        "name": "groq",
        "api_key": os.getenv("GROQ_API_KEY"),
        "base_url": "https://api.groq.com/openai/v1",
        "model": "openai/gpt-oss-120b",
    },
    {
        "name": "groq-qwen",
        "api_key": os.getenv("GROQ_API_KEY"),
        "base_url": "https://api.groq.com/openai/v1",
        "model": "qwen/qwen3-32b",
    },
]


def chat_with_fallback(messages: list, tools: list, preferred: str | None = None):
    """Calls the preferred provider first, falling back to other configured keys on error."""
    active = [p for p in PROVIDERS if p["api_key"]]
    if not active:
        raise RuntimeError(
            "No active free-tier API keys found in .env! Add GEMINI_API_KEY or GROQ_API_KEY."
        )

    if preferred:
        active.sort(key=lambda p: 0 if p["name"].startswith(preferred) else 1)

    last_error = None
    for provider in active:
        try:
            client = OpenAI(api_key=provider["api_key"], base_url=provider["base_url"])
            response = client.chat.completions.create(
                model=provider["model"],
                messages=messages,
                tools=tools,
                tool_choice="auto",
            )
            return response, provider["name"], provider["model"]
        except Exception as e:
            print(f"[Fallback] {provider['name']} ({provider['model']}) failed ({e}). Trying next...")
            last_error = e

    raise RuntimeError(f"All providers failed. Last error: {last_error}")
