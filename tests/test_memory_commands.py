"""Tests for structured memory and command parser."""

from __future__ import annotations

from pathlib import Path

from kaguya.commands.command_parser import CommandKind, parse_command
from kaguya.memory.inventory import render_inventory, render_search_results
from kaguya.memory.store import MemoryStore


def test_parse_inventory_command() -> None:
    command = parse_command("liste tes connaissances")
    assert command is not None
    assert command.kind == CommandKind.INVENTORY


def test_parse_search_command_with_apostrophe() -> None:
    command = parse_command("qu’est-ce que tu sais sur RTX 4070 ?")
    assert command is not None
    assert command.kind == CommandKind.SEARCH
    assert command.argument == "RTX 4070"


def test_memory_inventory_and_search_rendering(tmp_path: Path) -> None:
    db_path = tmp_path / "memory.sqlite3"
    store = MemoryStore(db_path=db_path)
    store.ensure_schema()

    store.add_fact(
        title="Projet Kaguya",
        content="Kaguya V2 est une assistante locale.",
        tags=["project", "assistant"],
        importance=7,
    )
    store.add_knowledge_item(
        title="GPU cible",
        content="La machine de dev utilise une RTX 4070.",
        tags="gpu, nvidia",
        importance=6,
    )
    store.upsert_preference(
        key="langue",
        value="francais",
        tags="ui",
        importance=5,
    )

    inventory_text = render_inventory(store)
    assert "Projet Kaguya" in inventory_text
    assert "GPU cible" in inventory_text

    search_text = render_search_results(store, "RTX 4070")
    assert "RTX 4070" in search_text
    assert "GPU cible" in search_text
