"""Bounded SEC HTML parser retaining headings, tables and paragraph locations."""

import hashlib
import re
from dataclasses import dataclass

from bs4 import BeautifulSoup

PARSER_VERSION = "sec-html-v2"


@dataclass(frozen=True)
class Passage:
    section: str
    location: str
    text: str


def parse_html(content: bytes) -> list[Passage]:
    soup = BeautifulSoup(content, "html.parser")
    for element in soup.find_all(["script", "style", "noscript", "head", "nav"]):
        element.decompose()
    for element in soup.find_all(
        lambda tag: tag.name.lower() in {"ix:hidden", "ix:header", "xbrli:context", "xbrli:unit"}
    ):
        element.decompose()
    for element in soup.select('[hidden], [style*="display:none"], [style*="display: none"]'):
        element.decompose()
    result, section = [], "Overview"
    # SEC inline XBRL often uses nested divs instead of semantic paragraphs.
    for element in soup.find_all(["h1", "h2", "h3", "h4", "p", "div", "table"]):
        if element.find_parent("table") or (
            element.name == "div" and element.find(["div", "p", "table"])
        ):
            continue
        if element.name == "table":
            text = "\n".join(
                " | ".join(
                    c.get_text(" ", strip=True) for c in row.find_all(["th", "td"], recursive=False)
                )
                for row in element.find_all("tr")
            )
        else:
            text = re.sub(r"\s+", " ", element.get_text(" ", strip=True)).strip()
        if len(text) < 160 and re.search(r"(?i)\bForm\s+10-[KQ]\b", text):
            continue
        if len(text) < 15 and element.name != "table":
            continue
        if element.name.startswith("h") or (
            len(text) < 220 and re.match(r"(?i)^(?:part [IVX]+|item\s+\d+[A-Z]?[.\s])", text)
        ):
            section = text[:300]
        # Skip repeated table-of-contents links rather than treating them as substantive evidence.
        if (
            element.find_all("a")
            and len(element.get_text(" ", strip=True)) < 150
            and text.count(".") > 8
        ):
            continue
        result.append(Passage(section, f"paragraph-{len(result) + 1}", text))
    return result


def chunk_passages(passages: list[Passage], max_chars: int = 750) -> list[Passage]:
    # MiniLM truncates long sequences. Keep passages short, preserving section/location references.
    output = []
    for passage in passages:
        sentences = re.split(r"(?<=[.!?])\s+|\n", passage.text)
        current = ""
        for sentence in sentences:
            for offset in range(0, len(sentence), max_chars):
                part = sentence[offset : offset + max_chars]
                if len(current) + len(part) + 1 > max_chars and current:
                    output.append(Passage(passage.section, passage.location, current))
                    current = ""
                current = (current + " " + part).strip()
        if current:
            output.append(Passage(passage.section, passage.location, current))
    seen = set()
    unique = []
    for p in output:
        digest = hashlib.sha256((p.section + p.text).encode()).hexdigest()
        if digest not in seen:
            seen.add(digest)
            unique.append(p)
    return unique
