import argparse
import sqlite3
import csv
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).with_name("expenses.db")
CSV_PATH = Path(__file__).with_name("expenses.csv")
MAX_AMOUNT = Decimal("1000000")
MAX_NOTE_LENGTH = 200
MAX_CATEGORY_LENGTH = 30


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with closing(get_connection()) as connection, connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                spent_on TEXT NOT NULL,
                category TEXT NOT NULL,
                amount_cents INTEGER NOT NULL,
                note TEXT NOT NULL DEFAULT ''
            )
            """
        )


def add_expense(amount_cents: int, category: str, spent_on: str, note: str) -> int:
    with closing(get_connection()) as connection, connection:
        cursor = connection.execute(
            "INSERT INTO expenses (spent_on, category, amount_cents, note) "
            "VALUES (?, ?, ?, ?)",
            (spent_on, category, amount_cents, note),
        )
        expense_id = cursor.lastrowid
        if expense_id is None:
            raise RuntimeError("The database did not return an ID for the new expense")
        return expense_id


def list_expenses(month: Optional[str]) -> list[sqlite3.Row]:
    query = "SELECT id, spent_on, category, amount_cents, note FROM expenses"
    params: tuple = ()
    if month:
        query += " WHERE substr(spent_on, 1, 7) = ?"
        params = (month,)
    query += " ORDER BY spent_on, id"
    with closing(get_connection()) as connection:
        return connection.execute(query, params).fetchall()


def summarize(month: Optional[str]) -> list[sqlite3.Row]:
    query = "SELECT category, SUM(amount_cents) AS total FROM expenses"
    params: tuple = ()
    if month:
        query += " WHERE substr(spent_on, 1, 7) = ?"
        params = (month,)
    query += " GROUP BY category ORDER BY total DESC"
    with closing(get_connection()) as connection:
        return connection.execute(query, params).fetchall()


def delete_expense(expense_id: int) -> bool:
    with closing(get_connection()) as connection, connection:
        cursor = connection.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        return cursor.rowcount > 0


def export_expenses(path: Path) -> int:
    rows = list_expenses(None)
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "date", "category", "amount", "note"])
        for row in rows:
            writer.writerow([
                row["id"],
                row["spent_on"],
                row["category"],
                format_money(row["amount_cents"]),
                row["note"],
            ])
    return len(rows)


def parse_amount(text: str) -> int:
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise argparse.ArgumentTypeError(f"'{text}' is not a valid amount")
    if not value.is_finite() or value <= 0 or value > MAX_AMOUNT:
        raise argparse.ArgumentTypeError(
            f"amount must be greater than 0 and at most {MAX_AMOUNT}"
        )
    if value != value.quantize(Decimal("0.01")):
        raise argparse.ArgumentTypeError("amount can have at most 2 decimal places")
    return int(value * 100)


def parse_date(text: str) -> str:
    try:
        return datetime.strptime(text, "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{text}' is not a date in YYYY-MM-DD format")


def parse_month(text: str) -> str:
    try:
        return datetime.strptime(text, "%Y-%m").strftime("%Y-%m")
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{text}' is not a month in YYYY-MM format")


def clean_category(text: str) -> str:
    category = text.strip().lower()
    if not category or len(category) > MAX_CATEGORY_LENGTH:
        raise argparse.ArgumentTypeError(
            f"category must be 1-{MAX_CATEGORY_LENGTH} characters"
        )
    return category


def format_money(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


def print_expenses(rows: list[sqlite3.Row]) -> None:
    if not rows:
        print("No expenses found.")
        return
    print(f"{'ID':>3}  {'Date':<10}  {'Category':<12}  {'Amount':>9}  Note")
    total = 0
    for row in rows:
        total += row["amount_cents"]
        print(
            f"{row['id']:>3}  {row['spent_on']:<10}  {row['category']:<12}  "
            f"{format_money(row['amount_cents']):>9}  {row['note']}"
        )
    print(f"Total: {format_money(total)}")


def print_summary(rows: list[sqlite3.Row]) -> None:
    if not rows:
        print("No expenses found.")
        return
    print(f"{'Category':<12}  {'Total':>9}")
    total = 0
    for row in rows:
        total += row["total"]
        print(f"{row['category']:<12}  {format_money(row['total']):>9}")
    print(f"Total: {format_money(total)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Track personal expenses in a local SQLite database."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    add = subparsers.add_parser("add", help="Add an expense")
    add.add_argument("amount", type=parse_amount, help="Amount, for example 12.50")
    add.add_argument("category", type=clean_category, help="Category, for example food")
    add.add_argument("-n", "--note", default="", help="Optional note")
    add.add_argument(
        "-d", "--date", type=parse_date, default=date.today().isoformat(),
        help="Date in YYYY-MM-DD format (default: today)",
    )

    list_cmd = subparsers.add_parser("list", help="List expenses")
    list_cmd.add_argument(
        "-m", "--month", type=parse_month, help="Only this month, format YYYY-MM"
    )

    summary = subparsers.add_parser("summary", help="Show totals by category")
    summary.add_argument(
        "-m", "--month", type=parse_month, help="Only this month, format YYYY-MM"
    )

    delete = subparsers.add_parser("delete", help="Delete an expense by ID")
    delete.add_argument("id", type=int, help="ID shown by the list command")

    subparsers.add_parser("export", help="Export all expenses to expenses.csv")

    args = parser.parse_args()
    init_db()

    if args.command == "add":
        note = args.note.strip()
        if len(note) > MAX_NOTE_LENGTH:
            parser.error(f"note must be at most {MAX_NOTE_LENGTH} characters")
        expense_id = add_expense(args.amount, args.category, args.date, note)
        print(f"Added expense {expense_id}: {format_money(args.amount)} in '{args.category}'.")
    elif args.command == "list":
        print_expenses(list_expenses(args.month))
    elif args.command == "summary":
        print_summary(summarize(args.month))
    elif args.command == "export":
        count = export_expenses(CSV_PATH)
        print(f"Exported {count} expenses to {CSV_PATH}")
    else:
        if delete_expense(args.id):
            print(f"Deleted expense {args.id}.")
        else:
            print(f"Expense {args.id} was not found.")


if __name__ == "__main__":
    main()