"""SQLite demo order repository, idempotent simulated refund ledger and outbox."""
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import sqlite3
from langchain_core.tools import tool

BASE = Path(__file__).resolve().parents[1] / "data"
def now():
    return datetime.now(timezone.utc).isoformat()

class Store:
    def __init__(self, directory: Path):
        self.path = directory / "support.sqlite"
        with self.transaction() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS orders (
              order_id TEXT PRIMARY KEY, customer TEXT, email TEXT, product TEXT,
              amount_pkr INTEGER CHECK(amount_pkr>0), delivered TEXT, unused INTEGER, warranty_days INTEGER);
            CREATE TABLE IF NOT EXISTS refunds (
              thread_id TEXT PRIMARY KEY, order_id TEXT NOT NULL, amount_pkr INTEGER NOT NULL,
              receipt TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS outbox (
              thread_id TEXT NOT NULL, kind TEXT NOT NULL, recipient TEXT NOT NULL,
              subject TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL,
              PRIMARY KEY(thread_id,kind));
            """)
            orders = json.loads((BASE/"orders.json").read_text(encoding="utf-8"))
            for o in orders:
                db.execute("INSERT OR IGNORE INTO orders VALUES(?,?,?,?,?,?,?,?)",
                           tuple(o[k] for k in ("order_id","customer","email","product","amount_pkr","delivered","unused","warranty_days")))

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def orders(self):
        with self.transaction() as db:
            return [dict(row) for row in db.execute("SELECT * FROM orders ORDER BY order_id")]

    def order(self, order_id):
        with self.transaction() as db:
            row = db.execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()
            return dict(row) if row else None

    def refund(self, thread_id, order_id, amount_pkr, approved, eligible):
        # Independent tool-level guard; only the trusted workflow supplies these flags.
        if approved is not True or eligible is not True:
            raise PermissionError("Explicit approval and policy eligibility required")
        order = self.order(order_id)
        if not order or amount_pkr != order["amount_pkr"]:
            raise ValueError("Refund amount must match verified order")
        receipt = "SIM-" + thread_id[:12].upper()
        with self.transaction() as db:
            db.execute("INSERT OR IGNORE INTO refunds VALUES(?,?,?,?,?)", (thread_id, order_id, amount_pkr, receipt, now()))
            row = db.execute("SELECT order_id,amount_pkr,receipt FROM refunds WHERE thread_id=?", (thread_id,)).fetchone()
            if tuple(row) != (order_id, amount_pkr, receipt):
                raise ValueError("Conflicting refund for this case")
        return receipt

    def email(self, thread_id, kind, recipient, subject, body):
        if kind not in ("clarification", "final"):
            raise ValueError("Invalid email kind")
        with self.transaction() as db:
            # Preserve first generated exact email on retries, including model retries.
            db.execute("INSERT OR IGNORE INTO outbox VALUES(?,?,?,?,?,?)", (thread_id,kind,recipient,subject,body,now()))
            row = db.execute("SELECT * FROM outbox WHERE thread_id=? AND kind=?", (thread_id,kind)).fetchone()
            return dict(row)

    def refunds(self, thread_id):
        with self.transaction() as db:
            return [dict(r) for r in db.execute("SELECT * FROM refunds WHERE thread_id=?", (thread_id,))]

    def outbox(self, thread_id):
        with self.transaction() as db:
            return [dict(r) for r in db.execute("SELECT * FROM outbox WHERE thread_id=? ORDER BY created_at,kind", (thread_id,))]

def make_tools(store):
    @tool
    def lookup_order(order_id: str) -> dict:
        """Retrieve an exact fictional order from the local SQLite store."""
        return store.order(order_id) or {}
    @tool
    def simulate_refund(thread_id: str, order_id: str, amount_pkr: int, approved: bool, eligible: bool) -> str:
        """Record a policy-eligible, explicitly approved simulated refund. No financial transfer."""
        return store.refund(thread_id, order_id, amount_pkr, approved, eligible)
    @tool
    def simulate_email(thread_id: str, kind: str, recipient: str, subject: str, body: str) -> dict:
        """Save a simulated customer email in the case-scoped local outbox; no SMTP."""
        return store.email(thread_id, kind, recipient, subject, body)
    return lookup_order, simulate_refund, simulate_email
