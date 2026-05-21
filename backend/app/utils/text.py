import re


def clean_whitespace(text: str) -> str:
    """Collapse runs of whitespace/newlines into single spaces, strip edges."""
    text = re.sub(r"\r\n", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def word_count(text: str) -> int:
    return len(text.split())


def estimate_tokens(text: str) -> int:
    """Rough token estimate: words * 1.3."""
    return int(word_count(text) * 1.3)
