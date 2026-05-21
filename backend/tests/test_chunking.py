"""
Unit tests for the chunking service. No external dependencies.
"""
import pytest

from app.services.chunking import chunk_transcript


def _words(n: int) -> str:
    return " ".join(f"word{i}" for i in range(n))


def test_empty_text_returns_no_chunks():
    assert chunk_transcript("") == []


def test_whitespace_only_returns_no_chunks():
    assert chunk_transcript("   \n\n   ") == []


def test_short_text_single_chunk():
    text = _words(50)
    chunks = chunk_transcript(text)
    assert len(chunks) == 1
    assert chunks[0].chunk_index == 0
    assert chunks[0].content.strip() != ""


def test_chunk_indices_are_sequential():
    text = _words(1500)
    chunks = chunk_transcript(text)
    assert len(chunks) > 1
    for i, chunk in enumerate(chunks):
        assert chunk.chunk_index == i


def test_chunks_cover_all_words():
    text = _words(1000)
    words = set(text.split())
    all_chunk_words: set[str] = set()
    for chunk in chunk_transcript(text):
        all_chunk_words.update(chunk.content.split())
    # Every word from the original must appear in at least one chunk
    assert words.issubset(all_chunk_words)


def test_overlap_means_words_shared_between_adjacent_chunks():
    text = _words(1200)
    chunks = chunk_transcript(text)
    assert len(chunks) >= 2
    words_first = set(chunks[0].content.split())
    words_second = set(chunks[1].content.split())
    shared = words_first & words_second
    # Overlap of 60 words means there must be shared words between adjacent chunks
    assert len(shared) > 0


def test_no_empty_chunks():
    text = _words(2000)
    for chunk in chunk_transcript(text):
        assert chunk.content.strip() != ""


def test_token_estimate_positive():
    text = _words(500)
    chunks = chunk_transcript(text)
    for chunk in chunks:
        assert chunk.token_estimate > 0


def test_custom_target_words():
    text = _words(400)
    chunks = chunk_transcript(text, target_words=200, overlap_words=20)
    assert len(chunks) >= 2


def test_chunk_content_is_clean():
    text = "Hello   world\n\n\nThis   is   a   test.\n"
    chunks = chunk_transcript(text)
    for chunk in chunks:
        # No leading/trailing whitespace
        assert chunk.content == chunk.content.strip()
