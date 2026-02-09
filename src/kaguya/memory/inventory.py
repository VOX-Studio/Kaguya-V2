"""Human-readable inventory/search renderers for memory commands."""

from __future__ import annotations

from kaguya.memory.store import MemoryItem, MemoryStore

TABLE_LABELS = {
    "facts": "Facts",
    "preferences": "Preferences",
    "knowledge_items": "Knowledge items",
    "session_summaries": "Session summaries",
}


def render_inventory(store: MemoryStore, limit_per_table: int = 5) -> str:
    """Render a textual inventory of known memory entries."""
    counts = store.get_counts()
    inventory = store.get_inventory(limit_per_table=limit_per_table)
    total = sum(counts.values())

    if total == 0:
        return (
            "Je n'ai pas encore de connaissances en memoire. "
            "Ajoute d'abord des faits ou preferences."
        )

    lines = ["Voici mes connaissances actuellement en memoire :"]
    for table_name in ("facts", "preferences", "knowledge_items", "session_summaries"):
        lines.append(f"{TABLE_LABELS[table_name]} ({counts.get(table_name, 0)})")
        entries = inventory.get(table_name, [])
        for entry in entries:
            lines.append(_render_item_line(entry))
    return "\n".join(lines)


def render_search_results(store: MemoryStore, query: str, limit: int = 8) -> str:
    """Render a textual search answer over memory entries."""
    clean_query = query.strip()
    if not clean_query:
        return "Precise le sujet apres 'qu'est-ce que tu sais sur ...'."

    results = store.search_knowledge(clean_query, limit=limit)
    if not results:
        return f"Je n'ai rien trouve sur '{clean_query}' dans ma memoire."

    lines = [f"Voila ce que je sais sur '{clean_query}' :"]
    for item in results:
        label = TABLE_LABELS.get(item.table_name, item.table_name)
        lines.append(f"[{label}] {_render_item_line(item)}")
    return "\n".join(lines)


def _render_item_line(item: MemoryItem) -> str:
    title = item.title.strip() or "(sans titre)"
    excerpt = _shorten(item.content, 120)
    tags_suffix = f" | tags: {item.tags}" if item.tags else ""
    return f"- {title}: {excerpt}{tags_suffix}"


def _shorten(text: str, max_len: int) -> str:
    clean = " ".join(text.split())
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 1].rstrip() + "…"
