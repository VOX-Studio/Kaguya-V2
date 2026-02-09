"""Tests for quality mode Wikipedia workflow."""

from __future__ import annotations

from pathlib import Path

from kaguya.brain.quality_mode import QualityModeBrain
from kaguya.memory.store import MemoryStore
from kaguya.tools.wiki import WikiPage


class _FakeWikiTool:
    def __init__(self) -> None:
        self.search_calls = 0
        self.page_calls = 0

    def search(self, query: str, *, limit: int = 5) -> list[str]:
        self.search_calls += 1
        if "japon" in query.lower():
            return ["Tokyo"]
        return ["Mont Fuji"]

    def get_page(self, title: str) -> WikiPage | None:
        self.page_calls += 1
        if title == "Tokyo":
            return WikiPage(
                title="Tokyo",
                summary="Tokyo est la capitale du Japon.",
                content=(
                    "Tokyo est la capitale du Japon et l'une des plus grandes "
                    "aires urbaines du monde."
                ),
                url="https://fr.wikipedia.org/wiki/Tokyo",
                language="fr",
            )
        return WikiPage(
            title="Mont Fuji",
            summary="Le mont Fuji est un volcan du Japon.",
            content="Le mont Fuji est un volcan actif situe sur l'ile de Honshu.",
            url="https://fr.wikipedia.org/wiki/Mont_Fuji",
            language="fr",
        )


def test_quality_mode_requires_confirmation_then_stores(tmp_path: Path) -> None:
    store = MemoryStore(db_path=tmp_path / "memory.sqlite3")
    store.ensure_schema()
    wiki = _FakeWikiTool()
    brain = QualityModeBrain(memory_store=store, wiki_tool=wiki)

    progress_steps: list[str] = []
    proposal = brain.respond("capitale du japon", progress=progress_steps.append)
    assert "Je peux chercher sur Wikipedia" in proposal
    assert progress_steps == []

    final_answer = brain.respond("oui", progress=progress_steps.append)
    assert "D'apres Wikipedia (Tokyo)" in final_answer
    assert "Source: https://fr.wikipedia.org/wiki/Tokyo" in final_answer
    assert progress_steps == ["je cherche", "je lis", "je résume", "je stocke"]

    hits = store.search_knowledge("Tokyo", limit=5)
    assert hits
    assert any("wikipedia" in item.tags.lower() for item in hits)


def test_quality_mode_auto_wiki_from_preference(tmp_path: Path) -> None:
    store = MemoryStore(db_path=tmp_path / "memory.sqlite3")
    store.ensure_schema()
    store.upsert_preference(key="auto_wiki_search", value="1")

    wiki = _FakeWikiTool()
    brain = QualityModeBrain(memory_store=store, wiki_tool=wiki)
    progress_steps: list[str] = []

    answer = brain.respond("mont fuji", progress=progress_steps.append)
    assert "Wikipedia" in answer
    assert wiki.search_calls == 1
    assert wiki.page_calls == 1
    assert progress_steps == ["je cherche", "je lis", "je résume", "je stocke"]


def test_quality_mode_prefers_memory_before_wiki(tmp_path: Path) -> None:
    store = MemoryStore(db_path=tmp_path / "memory.sqlite3")
    store.ensure_schema()
    store.add_knowledge_item(
        title="RTX 4070",
        content="Carte graphique NVIDIA Ada Lovelace.",
        tags="gpu, nvidia",
        source="manual",
        importance=7,
    )
    wiki = _FakeWikiTool()
    brain = QualityModeBrain(memory_store=store, wiki_tool=wiki)

    answer = brain.respond("RTX 4070")
    assert "Je sais deja des choses sur 'RTX 4070'" in answer
    assert wiki.search_calls == 0
    assert wiki.page_calls == 0
