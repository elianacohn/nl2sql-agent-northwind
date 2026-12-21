"""Follow-up questions keep the entities of the earlier answer. No API key needed."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.agent import Agent  # noqa: E402
from src.followup import (FOLLOWUP_NOTE, MAX_ROWS, MAX_TURNS, drifted_entities,  # noqa: E402
                          history_messages, last_result, make_turn, refers_back)
from src.tools.sql_tools import make_registry  # noqa: E402
from test_agent import DB, FakeMessage, FakeResponse, FakeToolCall  # noqa: E402

TOP_REVENUE = (
    "SELECT c.CustomerID, c.CompanyName, SUM(od.UnitPrice*od.Quantity*(1-od.Discount)) AS Revenue "
    'FROM Customers c JOIN Orders o USING (CustomerID) JOIN "Order Details" od USING (OrderID) '
    "GROUP BY c.CustomerID ORDER BY Revenue DESC LIMIT 5"
)
# The reported bug: a new ranking by number of orders instead of the same customers.
NEW_RANKING = (
    "SELECT c.CustomerID, c.CompanyName, COUNT(*) AS OrderCount FROM Customers c "
    "JOIN Orders o USING (CustomerID) GROUP BY c.CustomerID ORDER BY OrderCount DESC LIMIT 5"
)
SAME_CUSTOMERS = (
    "SELECT c.CustomerID, c.CompanyName, COUNT(*) AS OrderCount FROM Customers c "
    "JOIN Orders o USING (CustomerID) WHERE c.CustomerID IN ('BSBEV','HUNGC','RANCH','GOURL','ANATR') "
    "GROUP BY c.CustomerID"
)
FOLLOWUP = "כמה הזמנות עשה כל אחד מאותם לקוחות?"


class RecordingClient:
    """Fake client that also keeps a copy of the messages of every request."""

    def __init__(self, responses):
        self.responses, self.sent = list(responses), []
        self.chat = type("Chat", (), {"completions": self})()

    def create(self, **kwargs):
        self.sent.append(json.loads(json.dumps(kwargs["messages"], ensure_ascii=False)))
        return FakeResponse(self.responses.pop(0))


def query(call_id, sql):
    return FakeMessage(tool_calls=[FakeToolCall(call_id, "run_select_query", {"sql": sql})])


class FollowupTest(unittest.TestCase):
    def setUp(self):
        self.registry = make_registry(DB)
        result = self.registry.call("run_select_query", {"sql": TOP_REVENUE})
        steps = [{"tool": "run_select_query", "args": {"sql": TOP_REVENUE}, "result": result}]
        self.history = history_messages([make_turn("מי חמשת הלקוחות המובילים בהכנסות?", "אלה החמישה.", steps)])
        self.top = {row[0] for row in result["rows"]}

    def ask(self, responses, question=FOLLOWUP, history=None):
        client = RecordingClient(responses)
        agent = Agent(self.registry, "x", "http://x", "m", "PROMPT", client=client, guards=True)
        return agent.ask(question, history=self.history if history is None else history), client

    def test_model_receives_the_earlier_query_and_rows(self):
        _, client = self.ask([query("c1", SAME_CUSTOMERS), FakeMessage(content="הנה הנתונים.")])
        sent = client.sent[0]
        self.assertIn(FOLLOWUP_NOTE, sent[0]["content"])
        self.assertEqual({row[0] for row in last_result(sent)["rows"]}, self.top)

    def test_new_ranking_is_corrected_to_the_same_customers(self):
        result, client = self.ask([query("c1", NEW_RANKING), FakeMessage(content="הנה חמישה."),
                                   query("c2", SAME_CUSTOMERS), FakeMessage(content="הנה אותם לקוחות.")])
        self.assertIn("followup_entities_retry", result.guard_events)
        self.assertNotIn("followup_entities_flagged", result.guard_events)
        self.assertEqual({row[0] for row in result.steps[-1]["result"]["rows"]}, self.top)
        self.assertIn("BSBEV", client.sent[2][-1]["content"])

    def test_drift_that_is_not_corrected_is_flagged(self):
        result, _ = self.ask([query("c1", NEW_RANKING), FakeMessage(content="הנה חמישה."),
                              FakeMessage(content="הנה חמישה שוב.")])
        self.assertIn("followup_entities_flagged", result.guard_events)

    def test_same_customers_pass_without_a_retry(self):
        result, _ = self.ask([query("c1", SAME_CUSTOMERS), FakeMessage(content="הנה הנתונים.")])
        self.assertEqual(result.guard_events, [])
        self.assertEqual(result.requests, 2)

    def test_new_topic_is_not_forced_to_the_earlier_customers(self):
        result, _ = self.ask([query("c1", NEW_RANKING), FakeMessage(content="הנה חמישה.")],
                             question="מי חמשת הלקוחות עם הכי הרבה הזמנות?")
        self.assertEqual(result.guard_events, [])

    def test_question_without_history_sends_the_evaluated_prompt(self):
        _, client = self.ask([query("c1", NEW_RANKING), FakeMessage(content="הנה חמישה.")], history=[])
        self.assertEqual(client.sent[0], [{"role": "system", "content": "PROMPT"},
                                          {"role": "user", "content": FOLLOWUP}])


class FollowupHelpersTest(unittest.TestCase):
    def test_refers_back(self):
        for q in (FOLLOWUP, "מה המדינה של אותם לקוחות?", "כמה קנה כל אחד מהם?", "מה הטלפון שלהם?",
                  "מתי הלקוחות האלה הזמינו לאחרונה?"):
            self.assertTrue(refers_back(q), q)
        for q in ("כמה הזמנות יש?", "מי הלקוח הגדול ביותר?", "כמה לקוחות בכל מדינה?"):
            self.assertFalse(refers_back(q), q)

    def test_different_kind_of_entity_is_not_drift(self):
        previous = {"columns": ["CustomerID"], "rows": [["BSBEV"]]}
        steps = [{"tool": "run_select_query", "args": {}, "result": {"columns": ["ProductName"], "rows": [["Chai"]]}}]
        self.assertEqual(drifted_entities("אילו מוצרים הם קנו, של אותם לקוחות?", previous, steps), [])

    def test_history_is_limited(self):
        steps = [{"tool": "run_select_query", "args": {"sql": "SELECT 1"},
                  "result": {"columns": ["n"], "rows": [[i] for i in range(50)], "truncated": False}}]
        messages = history_messages([make_turn(f"q{i}", "a", steps) for i in range(MAX_TURNS + 3)])
        self.assertEqual(sum(m["role"] == "user" for m in messages), MAX_TURNS)
        self.assertEqual(len(last_result(messages)["rows"]), MAX_ROWS)
        self.assertTrue(last_result(messages)["truncated"])


if __name__ == "__main__":
    unittest.main()
