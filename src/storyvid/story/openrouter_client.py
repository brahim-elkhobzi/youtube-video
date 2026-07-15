from __future__ import annotations

from openai import OpenAI

from storyvid.settings import settings

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


def get_client() -> OpenAI:
    if not settings.openrouter_api_key:
        raise RuntimeError("OPENROUTER_API_KEY is not set in .env")
    return OpenAI(base_url=OPENROUTER_BASE_URL, api_key=settings.openrouter_api_key)


def chat_json(system_prompt: str, user_prompt: str, model: str | None = None) -> str:
    """Call OpenRouter chat completions, requesting a raw JSON string response."""
    client = get_client()
    response = client.chat.completions.create(
        model=model or settings.openrouter_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.9,
        max_tokens=4096,
    )
    content = response.choices[0].message.content
    if not content:
        raise RuntimeError("OpenRouter returned an empty response")
    return content
