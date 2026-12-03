import argparse
import csv
from pathlib import Path

import pytest

import expenses


@pytest.fixture(autouse=True)
def temp_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(expenses, "DB_PATH", tmp_path / "test.db")
    expenses.init_db()


@pytest.mark.parametrize(
    ("text", "cents"),
    [
        ("12.50", 1250),
        ("45", 4500),
        ("8.9", 890),
        ("0.01", 1),
        ("1000000", 100000000),
    ],
)
def test_parse_amount_valid(text: str, cents: int) -> None:
    assert expenses.parse_amount(text) == cents


@pytest.mark.parametrize(
    "text",
    ["abc", "", "0", "-5", "1.234", "1000000.01", "NaN", "Infinity"],
)
def test_parse_amount_invalid(text: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        expenses.parse_amount(text)


@pytest.mark.parametrize(
    ("cents", "text"),
    [(1250, "12.50"), (5, "0.05"), (100, "1.00"), (0, "0.00"), (123456, "1234.56")],
)
def test_format_money(cents: int, text: str) -> None:
    assert expenses.format_money(cents) == text


def test_parse_date_valid() -> None:
    assert expenses.parse_date("2026-12-01") == "2026-12-01"


@pytest.mark.parametrize("text", ["2026-13-01", "2026-02-30", "01.12.2026", "abc"])
def test_parse_date_invalid(text: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        expenses.parse_date(text)


def test_parse_month() -> None:
    assert expenses.parse_month("2026-12") == "2026-12"
    with pytest.raises(argparse.ArgumentTypeError):
        expenses.parse_month("2026-13")
    with pytest.raises(argparse.ArgumentTypeError):
        expenses.parse_month("12-2026")


def test_clean_category_lowercases_and_strips() -> None:
    assert expenses.clean_category("  Food ") == "food"


@pytest.mark.parametrize("text", ["", "   ", "a" * 31])
def test_clean_category_invalid(text: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        expenses.clean_category(text)


def test_add_and_list_sorted_by_date() -> None:
    expenses.add_expense(4500, "transport", "2026-12-02", "Bus")
    expenses.add_expense(1250, "food", "2026-12-01", "Lunch")

    rows = expenses.list_expenses(None)

    assert [row["spent_on"] for row in rows] == ["2026-12-01", "2026-12-02"]
    assert rows[0]["category"] == "food"
    assert rows[0]["amount_cents"] == 1250


def test_add_expense_returns_increasing_ids() -> None:
    first = expenses.add_expense(100, "food", "2026-12-01", "")
    second = expenses.add_expense(200, "food", "2026-12-01", "")
    assert second == first + 1


def test_list_filters_by_month() -> None:
    expenses.add_expense(100, "food", "2026-11-30", "")
    expenses.add_expense(200, "food", "2026-12-01", "")

    rows = expenses.list_expenses("2026-12")

    assert len(rows) == 1
    assert rows[0]["amount_cents"] == 200


def test_summarize_groups_by_category_largest_first() -> None:
    expenses.add_expense(1250, "food", "2026-12-01", "")
    expenses.add_expense(4500, "transport", "2026-12-01", "")
    expenses.add_expense(890, "food", "2026-12-02", "")

    rows = expenses.summarize(None)

    assert [(row["category"], row["total"]) for row in rows] == [
        ("transport", 4500),
        ("food", 2140),
    ]


def test_money_is_exact_in_cents() -> None:
    expenses.add_expense(expenses.parse_amount("0.10"), "food", "2026-12-01", "")
    expenses.add_expense(expenses.parse_amount("0.20"), "food", "2026-12-01", "")

    total = expenses.summarize(None)[0]["total"]

    assert total == 30
    assert expenses.format_money(total) == "0.30"


def test_delete_expense() -> None:
    expense_id = expenses.add_expense(100, "food", "2026-12-01", "")

    assert expenses.delete_expense(expense_id) is True
    assert expenses.delete_expense(expense_id) is False
    assert expenses.list_expenses(None) == []


def test_sql_in_text_is_stored_literally() -> None:
    dangerous = "x'; DROP TABLE expenses; --"
    expenses.add_expense(100, dangerous, "2026-12-01", "")

    rows = expenses.list_expenses(None)

    assert len(rows) == 1
    assert rows[0]["category"] == dangerous


def test_export_expenses_writes_csv(tmp_path: Path) -> None:
    expenses.add_expense(1250, "food", "2026-12-01", "Lunch")
    expenses.add_expense(4500, "transport", "2026-12-01", "Bus ticket")
    target = tmp_path / "out.csv"

    count = expenses.export_expenses(target)

    with open(target, newline="", encoding="utf-8") as file:
        lines = list(csv.reader(file))
    assert count == 2
    assert lines[0] == ["id", "date", "category", "amount", "note"]
    assert lines[1] == ["1", "2026-12-01", "food", "12.50", "Lunch"]
    assert lines[2] == ["2", "2026-12-01", "transport", "45.00", "Bus ticket"]


def test_list_on_empty_database() -> None:
    assert expenses.list_expenses(None) == []