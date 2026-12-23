"""The policy wording and the claims manual, in numbered sections."""

import re
from functools import cache

from fastapi import HTTPException

from backend.models import Section, SectionMatch
from backend.seed import DATA

FILES = {"wording": "policy_wording.md", "manual": "claims_manual.md"}
HEADING = re.compile(r"^## (\d+)\. (.+)$", re.MULTILINE)
MAX_RESULTS = 5
MAX_LINES = 3
MIN_WORD = 3


@cache
def sections() -> list[Section]:
    """Split both documents at their numbered headings."""
    found = []
    for document, name in FILES.items():
        text = (DATA / name).read_text(encoding="utf-8")
        headings = list(HEADING.finditer(text))
        for heading, after in zip(headings, [*headings[1:], None], strict=True):
            end = after.start() if after else len(text)
            found.append(
                Section(
                    document=document,  # type: ignore[arg-type]
                    number=int(heading[1]),
                    title=heading[2],
                    text=text[heading.end() : end].strip(),
                )
            )
    return found


def section(document: str, number: int) -> Section:
    """Return one section, or a 404."""
    for each in sections():
        if (each.document, each.number) == (document, number):
            return each
    raise HTTPException(404, f"There is no section {number} in the {document}.")


def search(query: str) -> list[SectionMatch]:
    """Rank sections by how many of the query's words they contain."""
    words = {
        word
        for word in re.findall(r"[a-z0-9$]+", query.lower())
        if len(word) >= MIN_WORD
    }
    scored = []
    for each in sections():
        lines = [
            line.strip()
            for line in each.text.splitlines()
            if any(word in line.lower() for word in words)
        ]
        hits = sum(word in each.text.lower() for word in words)
        if hits:
            scored.append((hits, len(lines), each, lines))
    scored.sort(key=lambda found: found[:2], reverse=True)
    return [
        SectionMatch(
            document=each.document,
            number=each.number,
            title=each.title,
            lines=lines[:MAX_LINES],
        )
        for _, _, each, lines in scored[:MAX_RESULTS]
    ]
