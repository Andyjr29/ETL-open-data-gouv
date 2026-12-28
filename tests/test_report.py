"""Le rapport remplace uniquement la zone balisée du README."""

from pipelines.report import (
    END,
    LINKS_END,
    LINKS_START,
    START,
    update_links,
    update_readme,
)
from tests.test_pipeline import warehouse  # noqa: F401


def test_report_is_idempotent(warehouse, tmp_path):  # noqa: F811
    readme = tmp_path / "README.md"
    readme.write_text(f"avant\n{START}\nancien\n{END}\naprès\n", encoding="utf-8")
    update_readme(warehouse, readme)
    first = readme.read_text(encoding="utf-8")
    update_readme(warehouse, readme)

    assert readme.read_text(encoding="utf-8") == first
    assert first.startswith("avant\n") and first.endswith("après\n")
    assert "| Nantes | Appartement | 2025 | 5 | 4 000 |" in first
    assert "ancien" not in first


def test_links_are_replaced_not_stacked(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text(f"a\n{LINKS_START}\n{LINKS_END}\nb\n", encoding="utf-8")
    update_links("https://api.example.org/", "https://portail.example.org", readme)
    update_links("https://api.example.org", "https://portail.example.org", readme)
    text = readme.read_text(encoding="utf-8")

    assert text.count("[![API]") == 1
    assert "https://api.example.org/docs" in text
    assert "url=https%3A%2F%2Fportail.example.org%2F" in text
