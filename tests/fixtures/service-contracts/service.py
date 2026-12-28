"""Disposable, single-caller order service. Never connect it to a project database."""

from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sqlite3
from threading import Thread


SCHEMA = """
CREATE TABLE rollout (phase TEXT NOT NULL, checkpoint INTEGER NOT NULL);
INSERT INTO rollout VALUES ('legacy', 0);
CREATE TABLE orders (id INTEGER PRIMARY KEY, cents INTEGER NOT NULL CHECK(cents > 0));
CREATE TABLE receipts (
    token TEXT NOT NULL,
    order_id INTEGER NOT NULL UNIQUE REFERENCES orders(id),
    amount INTEGER NOT NULL CHECK(amount > 0)
);
CREATE UNIQUE INDEX once_per_key ON receipts(token);
"""
FIELDS = {"/v1/orders": "cents", "/v2/orders": "amount_minor"}


def create(db, field, key, body):
    if not (key and key.strip() and isinstance(body, dict) and set(body) == {"id", field}
            and all(type(v) is int and 0 < v < 2**63 for v in body.values())):
        return 422, {"error": "invalid"}
    order, amount = body["id"], body[field]
    # Serialize the receipt lookup with the insert. Reply only after COMMIT.
    with db:
        db.execute("BEGIN IMMEDIATE")
        phase, = db.execute("SELECT phase FROM rollout").fetchone()
        if phase == "paused":
            return 503, {"error": "paused"}
        if phase == "legacy" and field == "amount_minor":
            return 404, {"error": "unavailable"}
        if phase == "contracted" and field == "cents":
            return 410, {"error": "retired"}
        receipt = db.execute("SELECT order_id, amount FROM receipts WHERE token=?", (key,)).fetchone()
        if receipt:
            if receipt != (order, amount):
                return 409, {"error": "key_reused"}
            return 201, body
        if db.execute("SELECT 1 FROM orders WHERE id=?", (order,)).fetchone():
            return 409, {"error": "order_exists"}
        if phase == "legacy":
            db.execute("INSERT INTO orders(id,cents) VALUES (?,?)", (order, amount))
        elif phase == "contracted":
            db.execute("INSERT INTO orders(id,amount_minor) VALUES (?,?)", (order, amount))
        else:
            db.execute("INSERT INTO orders VALUES (?,?,?)", (order, amount, amount))
        db.execute("INSERT INTO receipts VALUES (?,?,?)", (key, order, amount))
    return 201, body


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        except (ValueError, TypeError):
            body = None
        field = FIELDS.get(self.path)
        if field is None:
            code, result = 404, {"error": "unavailable"}
        else:
            with closing(sqlite3.connect(self.server.path)) as db:
                db.execute("PRAGMA foreign_keys=ON")
                if self.server.barrier:
                    self.server.barrier.wait(timeout=5)
                try:
                    code, result = create(db, field, self.headers.get("Idempotency-Key"), body)
                except sqlite3.IntegrityError:
                    code, result = 500, {"error": "write_failed"}
            if self.server.drop_reply and code == 201:
                return
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())


@contextmanager
def serve(path):
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.path = path
        server.barrier = None
        server.drop_reply = False
        thread = Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()
