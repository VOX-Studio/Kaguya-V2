"""Tests for French TTS text normalization."""

from __future__ import annotations

import pytest

from kaguya.voice.text_normalizer_fr import normalize

READABLE_CASES: list[tuple[str, str]] = [
    ("0", "zéro"),
    ("1", "un"),
    ("2", "deux"),
    ("3", "trois"),
    ("4", "quatre"),
    ("5", "cinq"),
    ("6", "six"),
    ("7", "sept"),
    ("8", "huit"),
    ("9", "neuf"),
    ("10", "dix"),
    ("11", "onze"),
    ("12", "douze"),
    ("13", "treize"),
    ("14", "quatorze"),
    ("15", "quinze"),
    ("16", "seize"),
    ("17", "dix-sept"),
    ("18", "dix-huit"),
    ("19", "dix-neuf"),
    ("20", "vingt"),
    ("21", "vingt et un"),
    ("22", "vingt-deux"),
    ("23", "vingt-trois"),
    ("24", "vingt-quatre"),
    ("25", "vingt-cinq"),
    ("26", "vingt-six"),
    ("27", "vingt-sept"),
    ("28", "vingt-huit"),
    ("29", "vingt-neuf"),
    ("30", "trente"),
    ("31", "trente et un"),
    ("32", "trente-deux"),
    ("40", "quarante"),
    ("41", "quarante et un"),
    ("50", "cinquante"),
    ("51", "cinquante et un"),
    ("60", "soixante"),
    ("61", "soixante et un"),
    ("70", "soixante-dix"),
    ("71", "soixante et onze"),
    ("72", "soixante-douze"),
    ("79", "soixante-dix-neuf"),
    ("80", "quatre-vingts"),
    ("81", "quatre-vingt-un"),
    ("90", "quatre-vingt-dix"),
    ("91", "quatre-vingt-onze"),
    ("99", "quatre-vingt-dix-neuf"),
    ("100", "cent"),
    ("101", "cent un"),
    ("110", "cent dix"),
    ("111", "cent onze"),
    ("121", "cent vingt et un"),
    ("199", "cent quatre-vingt-dix-neuf"),
    ("200", "deux cents"),
    ("201", "deux cent un"),
    ("301", "trois cent un"),
    ("999", "neuf cent quatre-vingt-dix-neuf"),
    ("1000", "mille"),
    ("1001", "mille un"),
    ("1010", "mille dix"),
    ("1119", "mille cent dix-neuf"),
    ("2026", "deux mille vingt-six"),
    ("9999", "neuf mille neuf cent quatre-vingt-dix-neuf"),
    ("19,90 €", "dix-neuf euros quatre-vingt-dix"),
    ("1 119,90 €", "mille cent dix-neuf euros quatre-vingt-dix"),
    ("1.119,90 €", "mille cent dix-neuf euros quatre-vingt-dix"),
    ("1 €", "un euro"),
    ("2 €", "deux euros"),
    ("1 $", "un dollar"),
    ("3 $", "trois dollars"),
    ("50%", "cinquante pour cent"),
    ("12,5%", "douze virgule cinq pour cent"),
    ("20°C", "vingt degrés celsius"),
    ("1°C", "un degré celsius"),
    ("-5°C", "moins cinq degrés celsius"),
    ("22:37", "vingt-deux heures trente-sept"),
    ("01:00", "une heure zéro"),
    ("07/02/2026", "sept février deux mille vingt-six"),
    ("Budget: 1 119,90 €.", "budget: mille cent dix-neuf euros quatre-vingt-dix."),
    ("Remise 15% !", "remise quinze pour cent!"),
    (
        "Température: -3°C, ressenti 1°C.",
        "température: moins trois degrés celsius, ressenti un degré celsius.",
    ),
    ("Bonjour, 2 € !", "bonjour, deux euros!"),
    ("Prix: 12,05 $", "prix: douze dollars cinq"),
    ("1 000", "mille"),
    ("1.000", "mille"),
    ("10000", "10000"),
    ("ID 123456", "id 123456"),
    ("RTX 4070 SUPER", "rtx quatre mille soixante-dix super"),
    ("Ref ABC-1234", "ref abc-1234"),
    ("code # 987654", "code # 987654"),
]

AUTO_CASES: list[tuple[str, str]] = [
    ("RTX 4070 SUPER", "r t x quatre mille soixante-dix super"),
    ("i7-13700KF", "i sept un trois sept zéro zéro k f"),
    ("ID 123456", "i d un deux trois quatre cinq six"),
    ("code:987654", "code neuf huit sept six cinq quatre"),
    ("Ref ABC-1234", "ref a b c mille deux cent trente-quatre"),
    ("Version i7-13700KF", "version i sept un trois sept zéro zéro k f"),
    ("GPU RTX 4070 SUPER", "gpu r t x quatre mille soixante-dix super"),
    ("ID: 100000", "id un zéro zéro zéro zéro zéro"),
    ("code serial 654321", "code serial six cinq quatre trois deux un"),
    ("abc123", "abc cent vingt-trois"),
    ("abc-123-def", "abc cent vingt-trois def"),
]

CODE_CASES: list[tuple[str, str]] = [
    ("RTX 4070 SUPER", "r t x quatre zéro sept zéro super"),
    ("i7-13700KF", "i sept un trois sept zéro zéro k f"),
    ("123456", "un deux trois quatre cinq six"),
    ("100000", "un zéro zéro zéro zéro zéro"),
    ("Le code est 123456.", "le code est un deux trois quatre cinq six."),
    ("Ref ABC-1234", "ref a b c un deux trois quatre"),
    ("id 987654", "id neuf huit sept six cinq quatre"),
    ("abc123", "a b c un deux trois"),
    ("abc-123-def", "a b c un deux trois d e f"),
    ("Version v2", "version v deux"),
]


@pytest.mark.parametrize(("source", "expected"), READABLE_CASES)
def test_normalize_readable_strict(source: str, expected: str) -> None:
    assert normalize(source, mode="readable") == expected


@pytest.mark.parametrize(("source", "expected"), AUTO_CASES)
def test_normalize_auto_strict(source: str, expected: str) -> None:
    assert normalize(source, mode="auto") == expected


@pytest.mark.parametrize(("source", "expected"), CODE_CASES)
def test_normalize_code_strict(source: str, expected: str) -> None:
    assert normalize(source, mode="code") == expected


def test_invalid_mode_raises() -> None:
    with pytest.raises(ValueError):
        normalize("bonjour", mode="unsupported")  # type: ignore[arg-type]


IDEMPOTENCE_CASES: list[tuple[str, str]] = (
    [(source, "readable") for source, _ in READABLE_CASES]
    + [(source, "auto") for source, _ in AUTO_CASES]
    + [(source, "code") for source, _ in CODE_CASES]
)


@pytest.mark.parametrize(("source", "mode"), IDEMPOTENCE_CASES)
def test_normalize_idempotence(source: str, mode: str) -> None:
    normalized = normalize(source, mode=mode)  # type: ignore[arg-type]
    renormalized = normalize(normalized, mode=mode)  # type: ignore[arg-type]
    assert renormalized == normalized
