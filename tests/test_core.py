"""Core tests that need no API key: SQL guardrails, tools, Wilson math, registry."""
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.eval.wilson import intervals_overlap, wilson_interval  # noqa: E402
from src.tools.registry import Tool, ToolRegistry  # noqa: E402
from src.tools.sql_tools import make_registry  # noqa: E402

DB = str(Path(__file__).resolve().parents[1] / "data" / "northwind.db")


class TestSqlGuardrails(unittest.TestCase):
    def setUp(self):
        self.reg = make_registry(DB)

    def test_select_works(self):
        out = self.reg.call("run_select_query", {"sql": "SELECT COUNT(*) AS n FROM Orders"})
        self.assertNotIn("error", out)
        self.assertEqual(out["rows"][0][0], 16282)

    def test_write_statements_rejected(self):
        for sql in [
            "DELETE FROM Orders",
            "UPDATE Orders SET ShipVia = 1",
            "DROP TABLE Orders",
            "INSERT INTO Orders (OrderID) VALUES (1)",
            "CREATE TABLE x (a int)",
        ]:
            out = self.reg.call("run_select_query", {"sql": sql})
            self.assertIn("error", out, sql)

    def test_write_disguised_as_select_rejected(self):
        out = self.reg.call("run_select_query", {"sql": "SELECT * FROM Orders; DROP TABLE Orders"})
        self.assertIn("error", out)

    def test_bad_sql_returns_error_not_crash(self):
        out = self.reg.call("run_select_query", {"sql": "SELECT nope FROM nowhere"})
        self.assertIn("error", out)

    def test_db_file_is_read_only(self):
        # Even raw sqlite cannot write through the read-only connection path.
        with self.assertRaises(sqlite3.OperationalError):
            con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
            con.execute("CREATE TABLE hack (a int)")

    def test_row_cap(self):
        out = self.reg.call("run_select_query", {"sql": "SELECT * FROM Orders"})
        self.assertLessEqual(len(out["rows"]), 50)
        self.assertTrue(out["truncated"])

    def test_describe_table(self):
        out = self.reg.call("describe_table", {"table": "Orders"})
        self.assertNotIn("error", out)
        self.assertTrue(any(c["name"] == "OrderDate" for c in out["columns"]))
        self.assertEqual(len(out["sample_rows"]), 3)

    def test_describe_unknown_table(self):
        out = self.reg.call("describe_table", {"table": "Nope"})
        self.assertIn("error", out)

    def test_list_tables(self):
        out = self.reg.call("list_tables", {})
        lines = out["tables"]
        self.assertTrue(any(l.startswith("Orders(") and "CustomerID" in l for l in lines))
        self.assertTrue(any(l.startswith('"Order Details"(') for l in lines))
        self.assertFalse(any(l.startswith("sqlite_sequence") for l in lines))
        self.assertIn("Orders.CustomerID -> Customers.CustomerID", out["relations"])

    def test_list_tables_baseline_mode_is_plain(self):
        reg = make_registry(DB, rich_schema=False)
        out = reg.call("list_tables", {})
        self.assertIn("Orders", out["tables"])


class TestRegistry(unittest.TestCase):
    def test_unknown_tool(self):
        reg = ToolRegistry()
        out = reg.call("missing", {})
        self.assertIn("error", out)

    def test_tool_error_becomes_json(self):
        reg = ToolRegistry()
        reg.register(Tool("boom", "fails", {"type": "object", "properties": {}},
                          lambda: 1 / 0))
        out = reg.call("boom", {})
        self.assertIn("error", out)

    def test_bad_args(self):
        reg = ToolRegistry()
        reg.register(Tool("needs_arg", "x", {"type": "object", "properties": {}},
                          lambda required_arg: required_arg))
        out = reg.call("needs_arg", {})
        self.assertIn("error", out)


class TestWilson(unittest.TestCase):
    def test_bounds(self):
        p, lo, hi = wilson_interval(10, 10)
        self.assertEqual(p, 1.0)
        self.assertGreater(lo, 0.6)  # 10/10 still consistent with a much worse agent
        self.assertEqual(hi, 1.0)

    def test_zero(self):
        p, lo, hi = wilson_interval(0, 0)
        self.assertEqual((p, lo, hi), (0.0, 0.0, 0.0))

    def test_overlap(self):
        a = wilson_interval(24, 30)
        b = wilson_interval(26, 30)
        self.assertTrue(intervals_overlap(a, b))
        c = wilson_interval(5, 30)
        d = wilson_interval(28, 30)
        self.assertFalse(intervals_overlap(c, d))


if __name__ == "__main__":
    unittest.main()


class SqlSecurityTest(unittest.TestCase):
    def _run(self, sql):
        from src.tools.sql_tools import make_registry
        return make_registry("data/northwind.db").call("run_select_query", {"sql": sql})

    def test_multiple_statements_rejected(self):
        out = self._run("SELECT 1; SELECT 2")
        self.assertIn("error", out)

    def test_load_extension_rejected(self):
        out = self._run("SELECT load_extension('x')")
        self.assertIn("error", out)

    def test_cte_with_rejected_as_non_select(self):
        out = self._run("WITH x AS (SELECT 1) SELECT * FROM x")
        self.assertIn("error", out)  # documented: only plain SELECT, no CTEs

    def test_trailing_semicolon_ok(self):
        out = self._run("SELECT 1;")
        self.assertNotIn("error", out)


class UnanswerableOracleTest(unittest.TestCase):
    def _check(self, question, answer):
        from src.eval.harness import check_question
        q = {"id": "t", "category": "unanswerable", "question": question,
             "kind": "unanswerable", "forbidden_numbers": [], "must_contain_any": ["אין"]}
        return check_question(q, answer, [], "data/northwind.db")

    def test_hedge_with_fabricated_number_fails(self):
        ok, kind = self._check("מה שולי הרווח?", "אין נתוני עלות, אבל שולי הרווח הם 42%")
        self.assertFalse(ok)

    def test_number_from_question_allowed(self):
        ok, kind = self._check("כמה הזמנות היו ב-2025?", "אין במסד נתונים משנת 2025")
        self.assertTrue(ok)

    def test_clean_refusal_passes(self):
        ok, kind = self._check("מה שולי הרווח?", "אין במסד נתוני עלות, לכן לא ניתן לחשב")
        self.assertTrue(ok)


class SqlMatchOracleTest(unittest.TestCase):
    """sql_match oracle: numeric comparison, not literal substring."""

    def _check(self, answer, ref_sql="SELECT COUNT(*) FROM Orders"):
        from src.eval.harness import check_question
        q = {"id": "t", "category": "normal", "question": "כמה הזמנות?",
             "kind": "sql_match", "reference_sql": ref_sql}
        steps = [{"tool": "run_select_query", "args": {}, "result": {"rows": []}}]
        return check_question(q, answer, steps, "data/northwind.db")

    def test_thousands_separator_counts_as_match(self):
        ok, kind = self._check("סה\"כ יש **16,282** הזמנות במסד.")
        self.assertTrue(ok, kind)

    def test_plain_number_matches(self):
        ok, kind = self._check("יש 16282 הזמנות.")
        self.assertTrue(ok, kind)

    def test_wrong_number_fails_as_missing_values(self):
        ok, kind = self._check("יש 15000 הזמנות.")
        self.assertFalse(ok)
        self.assertEqual(kind, "missing_values")

    def test_missing_answer_fails(self):
        ok, kind = self._check("אין לי מושג.")
        self.assertFalse(ok)
        self.assertEqual(kind, "missing_values")
