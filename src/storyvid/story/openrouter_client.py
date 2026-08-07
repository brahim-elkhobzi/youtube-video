from __future__ import annotations

import json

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


def parse_json_defensive(raw: str) -> dict:
    """Parse a chat_json response into a dict, tolerating markdown code fences or leading/
    trailing prose the model added around the JSON object despite being asked not to."""
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.startswith("json"):
            raw = raw[4:]
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(raw[start : end + 1])
        raise RuntimeError(f"Could not parse LLM JSON output: {e}") from e
