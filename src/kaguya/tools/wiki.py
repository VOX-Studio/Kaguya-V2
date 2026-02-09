"""Wikipedia-only lookup tool."""

from __future__ import annotations

from dataclasses import dataclass
import json
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


class WikiToolError(RuntimeError):
    """Raised when Wikipedia fetch/search fails."""


@dataclass(slots=True, frozen=True)
class WikiPage:
    """Wikipedia page payload used by quality mode."""

    title: str
    summary: str
    content: str
    url: str
    language: str


class WikipediaTool:
    """Small wrapper over Wikipedia public APIs."""

    def __init__(
        self,
        *,
        language: str = "fr",
        timeout_s: float = 8.0,
        user_agent: str = "KaguyaV2/0.1 (wikipedia-only)",
    ) -> None:
        self.language = language.strip().lower() or "fr"
        self.timeout_s = max(1.0, float(timeout_s))
        self.user_agent = user_agent

    def search(self, query: str, *, limit: int = 5) -> list[str]:
        """Return candidate page titles for a query."""
        clean_query = query.strip()
        if not clean_query:
            return []

        safe_limit = max(1, min(20, int(limit)))
        payload = self._request_json(
            path="/w/api.php",
            params={
                "action": "query",
                "format": "json",
                "list": "search",
                "srsearch": clean_query,
                "utf8": 1,
                "srlimit": safe_limit,
            },
        )
        items = payload.get("query", {}).get("search", [])
        titles: list[str] = []
        for item in items:
            title = str(item.get("title", "")).strip()
            if title:
                titles.append(title)
        return titles

    def get_page(self, title: str) -> WikiPage | None:
        """Fetch one Wikipedia page by title."""
        clean_title = title.strip()
        if not clean_title:
            return None

        payload = self._request_json(
            path="/w/api.php",
            params={
                "action": "query",
                "format": "json",
                "prop": "extracts|info",
                "inprop": "url",
                "explaintext": 1,
                "redirects": 1,
                "titles": clean_title,
            },
        )
        pages = payload.get("query", {}).get("pages", {})
        for page_data in pages.values():
            if "missing" in page_data:
                continue
            page_title = str(page_data.get("title", clean_title)).strip() or clean_title
            content = str(page_data.get("extract", "")).strip()
            if not content:
                continue
            summary = _first_paragraph(content)
            url = str(page_data.get("fullurl", "")).strip() or self.article_url(page_title)
            return WikiPage(
                title=page_title,
                summary=summary,
                content=content,
                url=url,
                language=self.language,
            )
        return None

    def article_url(self, title: str) -> str:
        """Build canonical article URL for the configured language."""
        return f"https://{self.language}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"

    def _request_json(self, *, path: str, params: dict[str, object]) -> dict[str, object]:
        query = urlencode(params, doseq=True)
        url = f"https://{self.language}.wikipedia.org{path}?{query}"
        request = Request(
            url=url,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "application/json",
            },
            method="GET",
        )
        try:
            with urlopen(request, timeout=self.timeout_s) as response:  # noqa: S310
                payload = response.read().decode("utf-8")
        except Exception as exc:  # pragma: no cover - network dependent
            raise WikiToolError(f"Wikipedia request failed: {exc}") from exc

        try:
            data = json.loads(payload)
        except json.JSONDecodeError as exc:  # pragma: no cover - invalid remote payload
            raise WikiToolError(f"Invalid Wikipedia JSON payload: {exc}") from exc
        if not isinstance(data, dict):
            raise WikiToolError("Unexpected Wikipedia response shape")
        return data


def _first_paragraph(text: str) -> str:
    for chunk in text.split("\n"):
        clean = chunk.strip()
        if clean:
            return clean
    return text.strip()
