"""Quality mode orchestration with Wikipedia lookup and memory storage."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Callable

from kaguya.memory.store import MemoryItem, MemoryStore
from kaguya.tools.wiki import WikiToolError, WikipediaTool

ProgressCallback = Callable[[str], None]

_TRUE_VALUES = {"1", "true", "yes", "oui", "on"}


@dataclass(slots=True, frozen=True)
class QualityModeConfig:
    """Runtime options for quality mode behavior."""

    default_auto_wiki_search: bool = False
    memory_lookup_limit: int = 6
    wiki_search_limit: int = 5
    summary_max_chars: int = 520


class QualityModeBrain:
    """Answer strategy for `mode=quality` using memory first, then Wikipedia."""

    def __init__(
        self,
        *,
        memory_store: MemoryStore,
        wiki_tool: WikipediaTool | None = None,
        config: QualityModeConfig | None = None,
    ) -> None:
        self.memory_store = memory_store
        self.wiki_tool = wiki_tool or WikipediaTool(language="fr")
        self.config = config or QualityModeConfig()
        self._pending_wiki_query: str | None = None

    def respond(self, user_text: str, progress: ProgressCallback | None = None) -> str:
        """Return answer text for the user input."""
        text = user_text.strip()
        if not text:
            return "Je n'ai pas recu de demande."

        if self._pending_wiki_query:
            followup = self._handle_pending_confirmation(text, progress=progress)
            if followup is not None:
                return followup

        explicit_wiki_query = _extract_explicit_wiki_query(text)
        if explicit_wiki_query:
            return self._resolve_with_wikipedia(explicit_wiki_query, progress=progress)

        memory_hits = self.memory_store.search_knowledge(
            text,
            limit=self.config.memory_lookup_limit,
        )
        if memory_hits:
            return _render_memory_answer(text, memory_hits)

        if self._auto_wiki_enabled():
            return self._resolve_with_wikipedia(text, progress=progress)

        self._pending_wiki_query = text
        return "Je peux chercher sur Wikipedia. Lancer maintenant ?"

    def _handle_pending_confirmation(
        self,
        followup_text: str,
        *,
        progress: ProgressCallback | None = None,
    ) -> str | None:
        assert self._pending_wiki_query is not None
        if _is_positive_confirmation(followup_text):
            query = self._pending_wiki_query
            self._pending_wiki_query = None
            return self._resolve_with_wikipedia(query, progress=progress)
        if _is_negative_confirmation(followup_text):
            self._pending_wiki_query = None
            return "D'accord, je ne lance pas la recherche Wikipedia."
        return None

    def _auto_wiki_enabled(self) -> bool:
        value = self.memory_store.get_preference("auto_wiki_search")
        if value is None:
            return self.config.default_auto_wiki_search
        return value.strip().lower() in _TRUE_VALUES

    def _resolve_with_wikipedia(
        self,
        query: str,
        *,
        progress: ProgressCallback | None = None,
    ) -> str:
        try:
            _emit(progress, "je cherche")
            titles = self.wiki_tool.search(query, limit=self.config.wiki_search_limit)
            if not titles:
                return f"Je n'ai rien trouve sur Wikipedia pour '{query}'."

            page_title = _pick_best_title(query, titles)
            _emit(progress, "je lis")
            page = self.wiki_tool.get_page(page_title)
            if page is None:
                return f"Je n'ai pas pu lire la page Wikipedia '{page_title}'."

            _emit(progress, "je résume")
            summary = _summarize_text(page.content, max_chars=self.config.summary_max_chars)
            if not summary:
                summary = page.summary
            if not summary:
                return f"J'ai trouve '{page.title}' mais sans contenu exploitable."

            _emit(progress, "je stocke")
            content = f"{summary}\nSource: {page.url}"
            self.memory_store.add_knowledge_item(
                title=page.title,
                content=content,
                tags=[query, "wikipedia"],
                source="wikipedia",
                importance=6,
            )
            return f"D'apres Wikipedia ({page.title}) : {summary}\nSource: {page.url}"
        except WikiToolError as exc:
            return f"Recherche Wikipedia indisponible: {exc}"
        except Exception as exc:  # pragma: no cover - defensive fallback
            return f"Echec en mode quality: {exc.__class__.__name__}: {exc}"


def _emit(progress: ProgressCallback | None, text: str) -> None:
    if progress is None:
        return
    progress(text)


def _pick_best_title(query: str, titles: list[str]) -> str:
    query_norm = " ".join(query.casefold().split())
    for title in titles:
        title_norm = " ".join(title.casefold().split())
        if title_norm == query_norm:
            return title
    return titles[0]


def _render_memory_answer(query: str, hits: list[MemoryItem]) -> str:
    top = hits[0]
    lines = [
        f"Je sais deja des choses sur '{query}' en memoire.",
        f"- {top.title}: {_compact(top.content)}",
    ]
    if len(hits) > 1:
        lines.append(f"(+{len(hits) - 1} element(s) en memoire)")
    return "\n".join(lines)


def _compact(text: str, max_chars: int = 280) -> str:
    single_line = " ".join(text.split())
    if len(single_line) <= max_chars:
        return single_line
    return single_line[: max_chars - 1].rstrip() + "…"


def _summarize_text(text: str, *, max_chars: int) -> str:
    pieces: list[str] = []
    for paragraph in text.split("\n"):
        clean = " ".join(paragraph.split()).strip()
        if clean:
            pieces.append(clean)
        if len(" ".join(pieces)) >= max_chars:
            break
    joined = " ".join(pieces).strip()
    if len(joined) <= max_chars:
        return joined
    return joined[: max_chars - 1].rstrip() + "…"


def _extract_explicit_wiki_query(text: str) -> str | None:
    pattern = re.compile(
        r"^\s*(?:cherche|recherche|trouve)\s+(?:sur\s+)?wikipedia\s+(.+?)\s*[.!?]*\s*$",
        flags=re.IGNORECASE,
    )
    match = pattern.match(text)
    if not match:
        return None
    query = match.group(1).strip().strip("\"'")
    return query or None


def _is_positive_confirmation(text: str) -> bool:
    cleaned = text.strip().lower()
    return cleaned in {"oui", "ok", "go", "vas-y", "lance", "yes", "y"}


def _is_negative_confirmation(text: str) -> bool:
    cleaned = text.strip().lower()
    return cleaned in {"non", "stop", "annule", "cancel", "no", "n"}
