# expense-tracker

![Tests](https://github.com/stepan-kulakov/expense-tracker/actions/workflows/tests.yml/badge.svg)

A command-line expense tracker written in Python. Expenses are stored in a local SQLite database. You can add expenses, list them, see totals by category and delete them. It uses only the standard library.

## Features

- Add an expense with an amount, a category, an optional note and an optional date
- List all expenses or only one month
- Show totals by category, for all time or for one month
- Delete an expense by its ID
- Money is stored in cents as integers, so there are no rounding errors
- Input is validated: amount, date, month and category length
- Export all expenses to a CSV file

## Requirements

- Python 3.10 or newer
- No external libraries

## How to run (Windows, PowerShell)

```
git clone https://github.com/stepan-kulakov/expense-tracker.git
cd expense-tracker
python expenses.py add 12.50 food -n "Lunch"
```

The database file `expenses.db` is created automatically on the first run.

## Usage

```
python expenses.py add 12.50 food -n "Lunch"
python expenses.py add 45 transport -n "Bus ticket" -d 2026-12-01
python expenses.py list
python expenses.py list -m 2026-12
python expenses.py summary
python expenses.py delete 2
python expenses.py export
```

### Commands

| Command | Meaning |
|---|---|
| `add AMOUNT CATEGORY` | Add an expense. Options: `-n` note, `-d` date (YYYY-MM-DD, default today) |
| `list` | Show expenses. Option: `-m` month (YYYY-MM) |
| `summary` | Show totals by category. Option: `-m` month (YYYY-MM) |
| `delete ID` | Delete an expense by the ID shown in `list` |
| `export` | Save all expenses to `expenses.csv` |

## Example

```
> python expenses.py list
 ID  Date        Category         Amount  Note
  1  2026-12-01  food              12.50  Lunch
  2  2026-12-01  transport         45.00  Bus ticket
  3  2026-12-01  food               8.90
Total: 66.40

> python expenses.py summary
Category          Total
transport         45.00
food              21.40
Total: 66.40
```

## How it works

1. The command line is parsed with `argparse`, and every value is validated before it reaches the database.
2. Amounts are read with `Decimal` and saved as whole cents.
3. SQL queries use `?` placeholders, so user input is never inserted into SQL text directly.
4. `summary` uses `GROUP BY` and `SUM` to add up expenses by category.

## Tests

The project has automated tests written with `pytest`. They cover amount, date and category validation, money formatting, database operations (add, list, summary, delete) and CSV export. Every test runs on a temporary database, so your real data is never touched.

```
pip install -r requirements-dev.txt
pytest
```

## Project structure

| File | Purpose |
|---|---|
| `expenses.py` | The whole program: database, validation, commands |
| `.gitignore` | Keeps `expenses.db` and `__pycache__/` out of Git |
| `tests/test_expenses.py` | Automated tests |
| `requirements-dev.txt` | Test dependencies |

## What I learned

- SQLite with the `sqlite3` module and parameterized queries
- Command-line subcommands with `argparse`
- Exact money handling with `Decimal` and integer cents
- Input validation and clear error messages
- Working with Git and GitHub