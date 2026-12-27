"""Personal money tracker backed by SQLite."""

import sqlite3
import argparse
from datetime import date
from pathlib import Path


DATABASE_PATH = Path(__file__).with_name("money_tracker.db")


def connect_database():
    """Open the database and create the transactions table if needed."""
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            type TEXT NOT NULL CHECK (type IN ('income', 'expense')),
            amount INTEGER NOT NULL CHECK (amount >= 0),
            category TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT ''
        )
        """
    )
    connection.commit()
    return connection


def valid_date(value):
    """Parse and normalize a date supplied as YYYY-MM-DD."""
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError
        return parsed.isoformat()
    except ValueError as error:
        raise argparse.ArgumentTypeError("date must be a valid YYYY-MM-DD date") from error


def nonnegative_amount(value):
    """Parse an integer amount in rupiah and reject negative values."""
    try:
        amount = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("amount must be a whole number of rupiah") from error
    if amount < 0:
        raise argparse.ArgumentTypeError("amount cannot be negative")
    return amount


def add_transaction(args):
    with connect_database() as connection:
        cursor = connection.execute(
            """
            INSERT INTO transactions (date, type, amount, category, note)
            VALUES (?, ?, ?, ?, ?)
            """,
            (args.date, args.type, args.amount, args.category, args.note),
        )
        transaction_id = cursor.lastrowid
    print(f"Added {args.type} transaction #{transaction_id}.")


def list_transactions(_args):
    with connect_database() as connection:
        transactions = connection.execute(
            """
            SELECT id, date, type, amount, category, note
            FROM transactions
            ORDER BY date DESC, id DESC
            """
        ).fetchall()

    if not transactions:
        print("No transactions found.")
        return

    for transaction in transactions:
        note = f" | {transaction['note']}" if transaction["note"] else ""
        print(
            f"#{transaction['id']} | {transaction['date']} | {transaction['type']} | "
            f"Rp {transaction['amount']:,} | {transaction['category']}{note}"
        )


def show_balance(_args):
    with connect_database() as connection:
        totals = connection.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END), 0) AS income,
                COALESCE(SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END), 0) AS expense
            FROM transactions
            """
        ).fetchone()

    balance = totals["income"] - totals["expense"]
    print(f"Current balance: Rp {balance:,}")


def positive_id(value):
    """Parse a positive transaction ID."""
    try:
        transaction_id = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("ID must be a positive integer") from error
    if transaction_id <= 0:
        raise argparse.ArgumentTypeError("ID must be a positive integer")
    return transaction_id


def delete_transaction(args):
    with connect_database() as connection:
        transaction = connection.execute(
            """
            SELECT id, date, type, amount, category, note
            FROM transactions
            WHERE id = ?
            """,
            (args.id,),
        ).fetchone()

        if transaction is None:
            print(f"Transaction #{args.id} not found.")
            return

        note = f" | {transaction['note']}" if transaction["note"] else ""
        print(
            f"#{transaction['id']} | {transaction['date']} | {transaction['type']} | "
            f"Rp {transaction['amount']:,} | {transaction['category']}{note}"
        )
        try:
            answer = input("Delete this transaction? [y/N] ").strip().lower()
        except EOFError:
            answer = ""

        if answer not in ("y", "yes"):
            print("Deletion cancelled.")
            return

        connection.execute("DELETE FROM transactions WHERE id = ?", (args.id,))
    print(f"Deleted transaction #{args.id}.")


def build_parser():
    parser = argparse.ArgumentParser(description="Track personal income and expenses.")
    commands = parser.add_subparsers(dest="command", required=True)

    add_parser = commands.add_parser("add", help="add an income or expense")
    add_parser.add_argument("date", type=valid_date, help="transaction date (YYYY-MM-DD)")
    add_parser.add_argument("type", choices=("income", "expense"))
    add_parser.add_argument("amount", type=nonnegative_amount, help="whole rupiah amount")
    add_parser.add_argument("category", help="transaction category")
    add_parser.add_argument("--note", default="", help="optional note")
    add_parser.set_defaults(handler=add_transaction)

    commands.add_parser("list", help="list transactions newest first").set_defaults(
        handler=list_transactions
    )
    commands.add_parser("balance", help="show the current balance").set_defaults(
        handler=show_balance
    )

    delete_parser = commands.add_parser("delete", help="delete a transaction by ID")
    delete_parser.add_argument("id", type=positive_id, help="transaction ID")
    delete_parser.set_defaults(handler=delete_transaction)
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
