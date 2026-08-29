"""Fetch real paper text from arXiv.

The original browser version passed the URL to Claude as a string and let it
reason from memory of the paper. That works for famous papers and confabulates
for everything else — and you cannot tell which happened from the output.

This module fetches the actual abstract from the arXiv API so the model is
grounded in text that exists.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

try:  # anthropic 1.x ships httpx2; 0.x ships httpx
    import httpx2 as httpx
except ModuleNotFoundError:  # pragma: no cover - depends on installed SDK line
    import httpx

ARXIV_API = "https://export.arxiv.org/api/query"
ATOM = {"a": "http://www.w3.org/2005/Atom"}

# Accepts: 1706.03762, arXiv:1706.03762v5, /abs/1706.03762, /pdf/1706.03762v2,
# and the pre-2007 style cs/0112017
_ID = re.compile(
    r"(?:arxiv\.org/(?:abs|pdf)/|arxiv:)?"
    r"(?P<id>\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})"
    r"(?:v\d+)?",
    re.IGNORECASE,
)


class ArxivError(Exception):
    """Raised when an id cannot be parsed or the paper cannot be fetched."""


class ArxivUnavailable(ArxivError):
    """arXiv could not be reached — an upstream problem, not a bad request.

    Separate from ArxivError so the caller can answer 503 (try again) rather
    than 400 (your input was wrong). Collapsing the two tells the user to fix
    an id that was never the problem.
    """


@dataclass(frozen=True)
class Paper:
    arxiv_id: str
    title: str
    abstract: str
    authors: list[str]
    published: str
    categories: list[str]

    @property
    def url(self) -> str:
        return f"https://arxiv.org/abs/{self.arxiv_id}"

    def as_prompt_context(self) -> str:
        return (
            f"Title: {self.title}\n"
            f"Authors: {', '.join(self.authors)}\n"
            f"Published: {self.published}\n"
            f"arXiv: {self.url}\n"
            f"Categories: {', '.join(self.categories)}\n\n"
            f"Abstract:\n{self.abstract}"
        )


def parse_arxiv_id(value: str) -> str:
    """Extract a bare arXiv id from a URL, an 'arXiv:' string, or a raw id."""
    m = _ID.search((value or "").strip())
    if not m:
        raise ArxivError(
            f"Could not find an arXiv id in {value!r}. "
            "Expected something like 1706.03762 or https://arxiv.org/abs/1706.03762"
        )
    return m.group("id")


def _text(entry: ET.Element, tag: str) -> str:
    node = entry.find(f"a:{tag}", ATOM)
    return " ".join(node.text.split()) if node is not None and node.text else ""


async def fetch_paper(value: str, *, timeout: float = 20.0) -> Paper:
    """Fetch one paper's metadata from the arXiv API."""
    arxiv_id = parse_arxiv_id(value)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get(
                ARXIV_API, params={"id_list": arxiv_id, "max_results": 1}
            )
    except httpx.TimeoutException as exc:
        raise ArxivUnavailable(
            f"arXiv did not respond within {timeout:g}s. It may be slow or down — "
            "try again shortly, or paste the abstract directly."
        ) from exc
    except httpx.HTTPError as exc:
        raise ArxivUnavailable(
            "Could not reach arXiv — check your network connection. "
            "You can paste the abstract directly instead."
        ) from exc
    if resp.status_code != 200:
        raise ArxivError(f"arXiv returned HTTP {resp.status_code} for {arxiv_id}")

    try:
        root = ET.fromstring(resp.text)
    except ET.ParseError as exc:
        raise ArxivError(f"arXiv returned unparseable XML for {arxiv_id}") from exc

    entry = root.find("a:entry", ATOM)
    # arXiv returns a 200 with a placeholder entry for unknown ids.
    if entry is None or not _text(entry, "title"):
        raise ArxivError(f"No paper found on arXiv with id {arxiv_id}")
    if "Error" in _text(entry, "title"):
        raise ArxivError(f"arXiv rejected id {arxiv_id}: {_text(entry, 'summary')}")

    return Paper(
        arxiv_id=arxiv_id,
        title=_text(entry, "title"),
        abstract=_text(entry, "summary"),
        authors=[
            " ".join(n.text.split())
            for n in entry.findall("a:author/a:name", ATOM)
            if n.text
        ],
        published=_text(entry, "published")[:10],
        categories=[
            c.attrib.get("term", "") for c in entry.findall("a:category", ATOM)
        ],
    )
