"""
OpenAI embeddings wrapper.
Batches inputs to stay within API limits.
Designed so tests can inject a mock via dependency injection or monkeypatching.
"""
import logging

from openai import AsyncOpenAI, AuthenticationError, RateLimitError

from ..config import get_settings

logger = logging.getLogger(__name__)

BATCH_SIZE = 100  # openai allows up to 2048 inputs; 100 is safe for large texts


def _get_client() -> AsyncOpenAI:
    settings = get_settings()
    return AsyncOpenAI(api_key=settings.openai_api_key)


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Embed a list of strings. Returns a list of float vectors in the same order.
    Batches calls to stay within API limits.
    """
    if not texts:
        return []

    settings = get_settings()
    client = _get_client()
    model = settings.openai_embedding_model

    all_embeddings: list[list[float]] = []

    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i : i + BATCH_SIZE]
        # Replace newlines — recommended by OpenAI for embeddings
        batch = [t.replace("\n", " ") for t in batch]
        try:
            response = await client.embeddings.create(input=batch, model=model)
        except AuthenticationError as exc:
            raise RuntimeError(
                "OpenAI authentication failed. Check that OPENAI_API_KEY is set correctly."
            ) from exc
        except RateLimitError as exc:
            raise RuntimeError(
                "OpenAI quota exceeded or rate limit hit. "
                "Add credits at https://platform.openai.com/settings/billing and retry."
            ) from exc
        batch_embeddings = [item.embedding for item in sorted(response.data, key=lambda x: x.index)]
        all_embeddings.extend(batch_embeddings)
        logger.debug("Embedded batch %d-%d (%d items)", i, i + len(batch), len(batch))

    return all_embeddings
