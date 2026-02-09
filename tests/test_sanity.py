"""Sanity tests for Kaguya foundations."""

from __future__ import annotations

import kaguya
from kaguya import doctor


def test_import_kaguya() -> None:
    assert kaguya is not None


def test_report_has_minimal_keys() -> None:
    report = doctor.get_report()
    expected_keys = {"python", "os", "cpu", "ram", "audio", "packages"}
    assert expected_keys.issubset(report.keys())
