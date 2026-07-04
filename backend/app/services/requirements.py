from __future__ import annotations

import re
from dataclasses import dataclass


_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "into", "is",
    "it", "of", "on", "or", "that", "the", "to", "with", "must", "should", "can", "will",
    "user", "users", "system", "application", "app", "project", "có", "và", "của", "cho",
    "phải", "được", "trong", "với", "một", "các", "người", "dùng", "hệ", "thống", "ứng", "dụng",
    "theo", "về", "khi", "là", "này", "those", "these", "every", "each", "all", "any",
}


@dataclass(frozen=True)
class Requirement:
    code: str
    statement: str
    keywords: list[str]


def _normalize_line(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip(" -•\t")


def _keywords(text: str) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}|[À-ỹà-ỹ]{3,}", text.lower())
    unique: list[str] = []
    for word in words:
        if word not in _STOPWORDS and word not in unique:
            unique.append(word)
    return unique[:12]


def extract_requirements(text: str) -> list[Requirement]:
    """Extract reviewable requirement rows without claiming NLP certainty.

    The rule-based extractor is intentionally deterministic so this MVP works
    without a cloud model or an API key. An LLM ranking layer can be plugged in
    later, but the resulting proof links must still come from scanner evidence.
    """

    rows: list[str] = []
    for raw_line in text.splitlines():
        line = _normalize_line(raw_line)
        if not line:
            continue
        # Remove common numeric or bullet prefixes while preserving real content.
        line = re.sub(r"^(?:\d+[.)]|[A-Za-z]\.|[-*•])\s*", "", line)
        if len(line) >= 8:
            rows.append(line)

    if not rows and text.strip():
        rows = [sentence.strip() for sentence in re.split(r"[.!?]\s+", text.strip()) if len(sentence) >= 8]

    return [
        Requirement(code=f"R-{index:03d}", statement=row, keywords=_keywords(row))
        for index, row in enumerate(rows, start=1)
    ]
