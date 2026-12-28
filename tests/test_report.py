"""Le rapport remplace uniquement la zone balisée du README."""

from pipelines.report import END, START, update_readme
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
