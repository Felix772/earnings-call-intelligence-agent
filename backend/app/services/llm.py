"""
Thin wrapper around OpenAI chat completions.
Provides generate_text and generate_json with safe error handling.
"""
import json
import logging
import re

from openai import AsyncOpenAI, AuthenticationError, RateLimitError

from ..config import get_settings

logger = logging.getLogger(__name__)


def _get_client() -> AsyncOpenAI:
    settings = get_settings()
    return AsyncOpenAI(api_key=settings.openai_api_key)


async def generate_text(system_prompt: str, user_prompt: str) -> str:
    """Call the chat model and return the assistant response as a string."""
    settings = get_settings()
    client = _get_client()

    try:
        response = await client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
    except AuthenticationError as exc:
        raise RuntimeError(
            "OpenAI authentication failed. Check that OPENAI_API_KEY is set correctly."
        ) from exc
    except RateLimitError as exc:
        raise RuntimeError(
            "OpenAI quota exceeded or rate limit hit. "
            "Add credits at https://platform.openai.com/settings/billing and retry."
        ) from exc
    content = response.choices[0].message.content
    if content is None:
        raise ValueError("LLM returned empty content")
    return content.strip()


async def generate_json(system_prompt: str, user_prompt: str) -> dict:
    """
    Call the chat model and parse the response as JSON.
    Instructs the model to return only JSON and strips any markdown fences.
    """
    settings = get_settings()
    client = _get_client()

    json_system_prompt = (
        system_prompt
        + "\n\nIMPORTANT: Your entire response must be valid JSON only. "
        "Do not include markdown fences, prose, or any text outside the JSON object."
    )

    response = await client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {"role": "system", "content": json_system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.1,
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content
    if raw is None:
        raise ValueError("LLM returned empty content for JSON request")

    # Strip accidental markdown fences if model ignores the instruction
    raw = re.sub(r"^```(?:json)?\s*", "", raw.strip())
    raw = re.sub(r"\s*```$", "", raw.strip())

    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse LLM JSON response: %s\nRaw: %s", exc, raw[:500])
        raise ValueError(f"LLM did not return valid JSON: {exc}") from exc
