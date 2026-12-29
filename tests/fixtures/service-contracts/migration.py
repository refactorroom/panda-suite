"""Offline schema transitions for the disposable orders fixture."""

from contextlib import closing
import sqlite3


def state(db):
    return db.execute("SELECT phase, checkpoint FROM rollout").fetchone()


def expand(db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if state(db)[0] != "legacy":
            raise ValueError("expected legacy")
        db.execute("ALTER TABLE orders ADD COLUMN amount_minor INTEGER CHECK(amount_minor > 0)")
        db.execute("UPDATE rollout SET phase='mixed'")


def backfill(db, limit):
    if type(limit) is not int or limit <= 0:
        raise ValueError("positive batch size required")
    with db:
        db.execute("BEGIN IMMEDIATE")
        phase, cursor = state(db)
        if phase != "mixed":
            raise ValueError("expected mixed")
        batch = db.execute(
            "SELECT id FROM orders WHERE id>? AND amount_minor IS NULL ORDER BY id LIMIT ?",
            (cursor, limit),
        ).fetchall()
        if batch:
            db.executemany("UPDATE orders SET amount_minor=cents WHERE id=?", batch)
            db.execute("UPDATE rollout SET checkpoint=?", batch[-1])
    return batch


def verify(db, expected):
    # Independent manifest includes the request identities, even if both tables lose a row.
    rows = db.execute("SELECT id, cents, amount_minor FROM orders ORDER BY id").fetchall()
    receipts = db.execute("SELECT order_id, amount, token FROM receipts ORDER BY order_id").fetchall()
    if receipts != expected or rows != [(i, n, n) for i, n, _ in expected]:
        raise ValueError("order drift")


def switch(db, expected, target):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if (state(db)[0], target) not in {("mixed", "cutover"), ("cutover", "mixed")}:
            raise ValueError("invalid transition")
        try:
            verify(db, expected)
        except ValueError:
            db.execute("UPDATE rollout SET phase='paused'")
        else:
            db.execute("UPDATE rollout SET phase=?", (target,))
            return
    raise ValueError("order drift")


def read_orders(db):
    field = "amount_minor" if state(db)[0] in ("cutover", "contracted") else "cents"
    return db.execute(f"SELECT id, {field} FROM orders ORDER BY id").fetchall()


def snapshot(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("failed integrity check")
    return list(db.iterdump())


def contract(db, backup, expected, active_versions):
    if active_versions != {2}:
        raise ValueError("incompatible clients")
    with db:
        db.execute("BEGIN IMMEDIATE")
        if state(db)[0] != "cutover":
            raise ValueError("expected cutover")
        try:
            verify(db, expected)
            with closing(sqlite3.connect(":memory:")) as rehearsal:
                backup.backup(rehearsal)
                if snapshot(rehearsal) != snapshot(db):
                    raise ValueError("stale backup")
        except (ValueError, sqlite3.DatabaseError):
            db.execute("UPDATE rollout SET phase='paused'")
        else:
            db.execute("ALTER TABLE orders DROP COLUMN cents")
            db.execute("UPDATE rollout SET phase='contracted'")
            return
    raise ValueError("unsafe contraction")
