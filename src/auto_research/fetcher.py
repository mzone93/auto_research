from __future__ import annotations

import re
import urllib.error
import urllib.request
from html.parser import HTMLParser
from html import unescape

from .models import Candidate


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip = False
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip = True

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip = False
        if tag in {"p", "br", "div", "h1", "h2", "h3", "li"}:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            text = data.strip()
            if text:
                self._parts.append(text)

    @property
    def text(self) -> str:
        return normalize_text(" ".join(self._parts))


def normalize_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def fetch_url_text(url: str, timeout: int = 20) -> str:
    html = fetch_url_html(url, timeout=timeout)
    return extract_text_from_html(html)


def fetch_url_html(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
            )
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            charset = resp.headers.get_content_charset() or "utf-8"
            return resp.read().decode(charset, errors="ignore")
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Failed to fetch {url}: {exc}") from exc


def extract_text_from_html(html: str) -> str:
    parser = TextExtractor()
    parser.feed(html)
    return parser.text


def extract_title_from_html(html: str) -> str:
    patterns = [
        r"<meta[^>]+property=[\"']og:title[\"'][^>]+content=[\"']([^\"']+)[\"']",
        r"<meta[^>]+content=[\"']([^\"']+)[\"'][^>]+property=[\"']og:title[\"']",
        r"<title[^>]*>(.*?)</title>",
    ]
    for pattern in patterns:
        match = re.search(pattern, html, flags=re.IGNORECASE | re.DOTALL)
        if match:
            title = re.sub(r"\s+", " ", match.group(1)).strip()
            return unescape(title)
    return ""


def candidate_from_url(url: str, timeout: int = 20) -> Candidate:
    try:
        html = fetch_url_html(url, timeout=timeout)
        title = extract_title_from_html(html) or url
        content = extract_text_from_html(html)
    except RuntimeError as exc:
        title = url
        content = f"FETCH_ERROR: {exc}"

    source = infer_source(url, content)
    return Candidate(
        title=title,
        source=source,
        type="article",
        url=url,
        content=content,
    )


def infer_source(url: str, content: str) -> str:
    if "mp.weixin.qq.com" in url:
        return "微信公众号"
    if "arxiv.org" in url:
        return "arXiv"
    if "openreview.net" in url:
        return "OpenReview"
    return ""


def hydrate_candidates(candidates: list[Candidate], fetch_missing: bool = False) -> list[Candidate]:
    if not fetch_missing:
        return candidates

    hydrated: list[Candidate] = []
    for candidate in candidates:
        if not candidate.content and candidate.url:
            try:
                html = fetch_url_html(candidate.url)
                candidate.content = extract_text_from_html(html)
                if not candidate.title:
                    candidate.title = extract_title_from_html(html) or candidate.url
            except RuntimeError as exc:
                candidate.content = f"FETCH_ERROR: {exc}"
        hydrated.append(candidate)
    return hydrated
