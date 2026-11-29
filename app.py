import os
from flask import Flask, request, jsonify, render_template
import sqlite3
import logging
from datetime import date

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE_DIR, "expenses.db")

os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs"), exist_ok=True)

logging.basicConfig(
    filename=os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "app.log"),
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/transactions", methods=["GET"])
def get_transactions():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM transactions ORDER BY date DESC"
    ).fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])

@app.route("/transactions", methods=["POST"])
def add_transaction():
    data = request.get_json(silent=True) or {}

    try:
        title = data["title"].strip()
        amount = float(data["amount"])
        category = data["category"].strip()
        t_type = data["transaction_type"]

        if not title or not category or amount <= 0:
            raise ValueError("Invalid transaction details")
        if t_type not in ["Income", "Expense"]:
            raise ValueError("Invalid transaction type")

        conn = get_db()
        cursor = conn.execute("""
            INSERT INTO transactions
            (title, amount, category, transaction_type, date)
            VALUES (?, ?, ?, ?, ?)
        """, (title, amount, category, t_type, str(date.today())))
        conn.commit()
        transaction_id = cursor.lastrowid
        conn.close()

        logging.info(f"Transaction added: {transaction_id}")
        return jsonify({"message": "Added", "id": transaction_id}), 201

    except (KeyError, ValueError, TypeError) as e:
        return jsonify({"error": str(e)}), 400
    except Exception:
        logging.exception("Transaction creation failed")
        return jsonify({"error": "Server error"}), 500

@app.route("/transactions/<int:transaction_id>", methods=["DELETE"])
def delete_transaction(transaction_id):
    conn = get_db()
    cursor = conn.execute(
        "DELETE FROM transactions WHERE id = ?", (transaction_id,)
    )
    conn.commit()
    conn.close()

    if cursor.rowcount == 0:
        return jsonify({"error": "Not found"}), 404

    logging.info(f"Deleted transaction: {transaction_id}")
    return jsonify({"message": "Deleted"})

@app.route("/summary")
def summary():
    conn = get_db()
    rows = conn.execute("""
        SELECT transaction_type, SUM(amount) AS total
        FROM transactions GROUP BY transaction_type
    """).fetchall()
    conn.close()

    totals = {r["transaction_type"]: r["total"] or 0 for r in rows}
    income = totals.get("Income", 0)
    expenses = totals.get("Expense", 0)

    return jsonify({
        "income": income,
        "expenses": expenses,
        "balance": income - expenses
    })


@app.route("/transactions/<int:transaction_id>", methods=["PUT"])
def update_transaction(transaction_id):
    data = request.get_json(silent=True) or {}

    try:
        title = data["title"].strip()
        amount = float(data["amount"])
        category = data["category"].strip()
        t_type = data["transaction_type"]

        if not title or not category or amount <= 0:
            raise ValueError("Invalid details")
        if t_type not in ["Income", "Expense"]:
            raise ValueError("Invalid transaction type")

        conn = get_db()
        cursor = conn.execute("""
            UPDATE transactions
            SET title=?, amount=?, category=?, transaction_type=?
            WHERE id=?
        """, (title, amount, category, t_type, transaction_id))
        conn.commit()
        conn.close()

        if cursor.rowcount == 0:
            return jsonify({"error": "Not found"}), 404

        return jsonify({"message": "Transaction updated"})

    except (KeyError, ValueError, TypeError) as e:
        return jsonify({"error": str(e)}), 400

    except Exception:
        logging.exception("Update failed")
        return jsonify({"error": "Server error"}), 500


if __name__ == "__main__":
    app.run(debug=True)


# Initialize database automatically
with sqlite3.connect(DB) as conn:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            transaction_type TEXT NOT NULL,
            date TEXT NOT NULL
        )
    """)
