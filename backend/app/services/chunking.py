"""
Splits transcript text into overlapping word-based chunks.
Target: 400–600 words per chunk, 60-word overlap.
"""
from dataclasses import dataclass

from ..utils.text import clean_whitespace, estimate_tokens

TARGET_WORDS = 500
OVERLAP_WORDS = 60


@dataclass
class Chunk:
    chunk_index: int
    content: str
    token_estimate: int
    speaker: str | None = None
    section: str | None = None


def chunk_transcript(text: str, target_words: int = TARGET_WORDS, overlap_words: int = OVERLAP_WORDS) -> list[Chunk]:
    """
    Split text into overlapping chunks preserving approximate word boundaries.
    Returns a list of Chunk objects with sequential indices.
    """
    text = clean_whitespace(text)
    words = text.split()
    if not words:
        return []

    chunks: list[Chunk] = []
    start = 0
    idx = 0

    while start < len(words):
        end = min(start + target_words, len(words))
        chunk_words = words[start:end]
        content = " ".join(chunk_words).strip()

        if content:
            chunks.append(
                Chunk(
                    chunk_index=idx,
                    content=content,
                    token_estimate=estimate_tokens(content),
                )
            )
            idx += 1

        if end >= len(words):
            break

        start = end - overlap_words

    return chunks
