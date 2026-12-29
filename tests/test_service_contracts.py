"""Service decisions on loopback HTTP and a fresh on-disk SQLite database."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection, RemoteDisconnected
import json
from pathlib import Path
import runpy
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
import unittest


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/service-contracts"
service = SimpleNamespace(**runpy.run_path(str(FIXTURE / "service.py")))
migration = SimpleNamespace(**runpy.run_path(str(FIXTURE / "migration.py")))


class InstalledGuidance(unittest.TestCase):
    def test_standalone_spec_loads_service_decisions_only_on_demand(self):
        install = runpy.run_path(str(ROOT / "scripts/install-skills.py"))["install"]
        with TemporaryDirectory() as folder:
            dest = Path(folder) / "skills"
            install(ROOT, dest, ["panda-spec"])
            spec = dest / "panda-spec"
            self.assertEqual(list(dest.iterdir()), [spec])
            page = "references/service-contracts.md"
            edges = json.loads((ROOT / "bin/skill-contract.json").read_text())["edges"]
            reads = [e for e in edges if e["from"] == "panda-spec" and e["to"] == page]
            self.assertEqual(len(reads), 1)
            edge, = reads
            self.assertEqual((edge["kind"], edge["source"]), ("read", "SKILL.md"))
            self.assertTrue(edge["trigger"].startswith("Only for API or schema decisions"))
            self.assertIn(edge["trigger"], (spec / "SKILL.md").read_text())
            guide = (spec / page).read_text()
            for term in ("/v1/orders", "/v2/orders", "Idempotency-Key", "409", "422", "restore"):
                self.assertIn(term, guide)


class ServiceContracts(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "orders.db"
        self.db = self.connect()
        self.db.executescript(service.SCHEMA)
        self.server = self.enterContext(service.serve(self.path))

    def connect(self, name="orders.db"):
        return self.enterContext(closing(sqlite3.connect(self.path.with_name(name))))

    def post(self, version, key, body):
        with closing(HTTPConnection(*self.server.server_address, timeout=10)) as client:
            client.request("POST", f"/v{version}/orders", json.dumps(body),
                           {"Idempotency-Key": key} if key else {})
            response = client.getresponse()
            return response.status, json.load(response)

    def legacy(self, key, order, cents):
        status, reply = self.post(1, key, {"id": order, "cents": cents})
        if status == 201:
            self.assertEqual(reply, {"id": order, "cents": cents})
        return status, reply

    def current(self, key, order, amount):
        status, reply = self.post(2, key, {"id": order, "amount_minor": amount})
        if status == 201:
            self.assertEqual(reply, {"id": order, "amount_minor": amount})
        return status, reply

    def rows(self):
        with closing(sqlite3.connect(self.path)) as reader:
            return (reader.execute("SELECT * FROM orders ORDER BY id").fetchall(),
                    reader.execute("SELECT * FROM receipts ORDER BY order_id").fetchall())

    def test_versioned_validation_conflicts_and_cross_version_replay(self):
        self.assertEqual(self.current("a", 7, 42), (404, {"error": "unavailable"}))
        migration.expand(self.db)
        for call in (self.legacy, self.current):
            for invalid in (None, 0, -1, True, 1.5, "42", 2**63):
                self.assertEqual(call("a", 7, invalid), (422, {"error": "invalid"}))
                self.assertEqual(call("a", invalid, 42), (422, {"error": "invalid"}))
            self.assertEqual(call(None, 7, 42), (422, {"error": "invalid"}))
        for version, wrong in [(1, "amount_minor"), (2, "cents")]:
            self.assertEqual(self.post(version, "a", {"id": 7, wrong: 42}),
                             (422, {"error": "invalid"}))
        self.assertEqual(self.rows(), ([], []))
        for call in (self.legacy, self.current):
            self.assertEqual(call("a", 7, 42)[0], 201)
            self.assertEqual(call("a", 7, 43), (409, {"error": "key_reused"}))
            self.assertEqual(call("a", 8, 42), (409, {"error": "key_reused"}))
            self.assertEqual(call("b", 7, 42), (409, {"error": "order_exists"}))
            self.assertEqual(self.rows(), ([(7, 42, 42)], [("a", 7, 42)]))

    def test_both_clients_lose_reply_after_commit_then_retry(self):
        migration.expand(self.db)
        for i, call in enumerate((self.legacy, self.current), 1):
            self.server.drop_reply = True
            with self.assertRaises(RemoteDisconnected):
                call(str(i), i, 52)
            self.server.drop_reply = False
            committed = self.rows()
            self.assertEqual(committed, ([(j, 52, 52) for j in range(1, i + 1)],
                                         [(str(j), j, 52) for j in range(1, i + 1)]))
            self.assertEqual(call(str(i), i, 52)[0], 201)
            self.assertEqual(self.rows(), committed)

    def race(self, amount):
        self.server.barrier = Barrier(2)
        with ThreadPoolExecutor(2) as pool:
            old = pool.submit(self.legacy, "a", 7, 42)
            new = pool.submit(self.current, "a", 7, amount)
            replies = old.result(), new.result()
        self.server.barrier = None
        return replies

    def test_simultaneous_retries_commit_once(self):
        migration.expand(self.db)
        self.assertEqual(self.race(42), ((201, {"id": 7, "cents": 42}),
                                              (201, {"id": 7, "amount_minor": 42})))
        self.assertEqual(self.current("a", 7, 42)[0], 201)
        self.assertEqual(self.rows(), ([(7, 42, 42)], [("a", 7, 42)]))

    def test_competing_payloads_cannot_both_win(self):
        migration.expand(self.db)
        old, new = self.race(43)
        winner, loser = (42, new) if old[0] == 201 else (43, old)
        self.assertIn(201, (old[0], new[0]))
        self.assertEqual(loser, (409, {"error": "key_reused"}))
        self.assertEqual(self.rows(), ([(7, winner, winner)], [("a", 7, winner)]))

    def test_receipt_failure_rolls_back_order(self):
        migration.expand(self.db)
        self.db.execute("""CREATE TRIGGER reject BEFORE INSERT ON receipts
            BEGIN SELECT RAISE(ABORT, 'receipt rejected'); END""")
        self.assertEqual(self.current("a", 7, 42), (500, {"error": "write_failed"}))
        self.assertEqual(self.rows(), ([], []))
        self.db.execute("DROP TRIGGER reject")
        self.assertEqual(self.legacy("a", 7, 42)[0], 201)
        self.assertEqual(self.rows(), ([(7, 42, 42)], [("a", 7, 42)]))

    def test_database_itself_rejects_duplicate_key(self):
        self.assertEqual(self.legacy("a", 7, 42)[0], 201)
        self.db.execute("INSERT INTO orders VALUES (8, 43)")
        duplicate = "INSERT INTO receipts VALUES ('a', 8, 43)"
        with self.assertRaisesRegex(sqlite3.IntegrityError, "receipts.token"):
            self.db.execute(duplicate)
        self.db.execute("DROP INDEX once_per_key")
        self.db.execute(duplicate)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM receipts WHERE token='a'").fetchone(), (2,))

    def mixed(self):
        for i in (2, 4, 6, 8):
            self.assertEqual(self.legacy(str(i), i, 10 * i)[0], 201)
        migration.expand(self.db)
        self.assertEqual(self.current("9", 9, 90)[0], 201)
        self.assertEqual(self.legacy("7", 7, 70)[0], 201)
        return [(i, i * 10, str(i)) for i in (2, 4, 6, 7, 8, 9)]

    def test_interrupted_batch_resumes_from_durable_checkpoint(self):
        expected = self.mixed()
        for invalid in (0, -1, True):
            with self.assertRaises(ValueError):
                migration.backfill(self.db, invalid)
        self.assertEqual(migration.backfill(self.db, 2), [(2,), (4,)])
        self.db.execute("""CREATE TRIGGER interrupt BEFORE UPDATE ON orders
            WHEN NEW.id=8 BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "interrupted"):
            migration.backfill(self.db, 2)
        self.db.close()
        resumed = self.connect()
        self.assertEqual(migration.state(resumed), ("mixed", 4))
        self.assertEqual(self.rows()[0], [(2, 20, 20), (4, 40, 40), (6, 60, None),
                                          (7, 70, 70), (8, 80, None), (9, 90, 90)])
        resumed.execute("DROP TRIGGER interrupt")
        self.assertEqual(self.legacy("1", 1, 10)[0], 201)  # Behind the cursor.
        self.assertEqual(migration.backfill(resumed, 2), [(6,), (8,)])
        self.assertEqual(migration.state(resumed), ("mixed", 8))
        self.assertEqual(migration.backfill(resumed, 2), [])
        migration.verify(resumed, [(1, 10, "1"), *expected])

    def test_lost_order_pauses_writes_and_preserves_checkpoint(self):
        expected = self.mixed()
        migration.backfill(self.db, 4)
        with self.db:
            self.db.execute("DELETE FROM receipts WHERE order_id=2")
            self.db.execute("DELETE FROM orders WHERE id=2")
        with self.assertRaisesRegex(ValueError, "order drift"):
            migration.switch(self.db, expected, "cutover")
        self.assertEqual(migration.state(self.db), ("paused", 8))
        before = self.rows()
        for call in (self.legacy, self.current):
            self.assertEqual(call("a", 11, 4), (503, {"error": "paused"}))
        self.assertEqual(self.rows(), before)

    def test_equal_counts_cannot_hide_corruption(self):
        expected = self.mixed()
        migration.backfill(self.db, 4)
        with self.db:
            self.db.execute("UPDATE orders SET amount_minor=11 WHERE id=2")
        with self.assertRaisesRegex(ValueError, "order drift"):
            migration.switch(self.db, expected, "cutover")
        self.assertEqual(migration.state(self.db), ("paused", 8))

    def test_new_client_can_create_and_retry_after_contraction(self):
        expected = self.mixed()
        migration.backfill(self.db, 4)
        migration.switch(self.db, expected, "cutover")
        backup = self.connect("before.db")
        self.db.backup(backup)
        migration.contract(self.db, backup, expected, {2})
        for _ in range(2):
            self.assertEqual(self.current("10", 10, 100)[0], 201)
        expected.append((10, 100, "10"))
        self.assertEqual(migration.read_orders(self.db), [(i, n) for i, n, _ in expected])
        self.assertEqual(self.rows()[1], [(k, i, n) for i, n, k in expected])

    def test_stale_backup_blocks_drop(self):
        expected = self.mixed()
        migration.backfill(self.db, 4)
        migration.switch(self.db, expected, "cutover")
        backup = self.connect("before.db")
        self.db.backup(backup)
        self.assertEqual(self.current("10", 10, 100)[0], 201)
        with self.assertRaisesRegex(ValueError, "unsafe contraction"):
            migration.contract(self.db, backup, [*expected, (10, 100, "10")], {2})
        self.assertEqual(migration.state(self.db), ("paused", 8))
        self.assertEqual(self.rows()[0][-1], (10, 100, 100))

    def test_cutover_rollback_retirement_and_restore(self):
        expected = self.mixed()
        migration.backfill(self.db, 4)
        migration.switch(self.db, expected, "cutover")
        self.assertEqual(self.current("10", 10, 100)[0], 201)
        expected.append((10, 100, "10"))
        queries = []
        self.db.set_trace_callback(queries.append)
        self.assertEqual(migration.read_orders(self.db), [(i, n) for i, n, _ in expected])
        self.assertIn("SELECT id, amount_minor FROM orders ORDER BY id", queries)
        migration.switch(self.db, expected, "mixed")
        self.assertEqual(migration.read_orders(self.db), [(i, n) for i, n, _ in expected])
        self.assertIn("SELECT id, cents FROM orders ORDER BY id", queries)
        self.assertEqual(self.legacy("11", 11, 110)[0], 201)
        expected.append((11, 110, "11"))
        migration.switch(self.db, expected, "cutover")
        backup = self.connect("before.db")
        self.db.backup(backup)
        with self.assertRaisesRegex(ValueError, "incompatible clients"):
            migration.contract(self.db, backup, expected, {1, 2})
        before = self.rows()
        migration.verify(self.db, expected)
        migration.contract(self.db, backup, expected, {2})
        self.assertEqual([r[1] for r in self.db.execute("PRAGMA table_info(orders)")],
                         ["id", "amount_minor"])
        self.assertEqual(self.legacy("12", 12, 120), (410, {"error": "retired"}))
        self.assertEqual(self.current("11", 11, 110)[0], 201)
        self.assertEqual(self.rows(), ([(i, n) for i, n, _ in expected], before[1]))
        # No new writes in the recovery window. Restore into the actual service database.
        backup.backup(self.db)
        self.assertEqual(migration.snapshot(self.db), migration.snapshot(backup))
        migration.verify(self.db, expected)
        self.assertEqual(self.rows(), before)
        self.assertEqual(self.legacy("12", 12, 120)[0], 201)
        migration.verify(self.db, [*expected, (12, 120, "12")])
