"""Actual MCP orchestration with scripted local-model decisions, no model downloads."""
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from agent_roles import EvidenceAssessment
from research_workflow import research_answer
from tests.test_research import Fixtures


class ScriptedModel:
    def __init__(self, decisions):
        self.decisions = iter(decisions)
        self.messages = []
        self.settings = SimpleNamespace(temperature=1, max_tokens=None, random_seed=None, response_format=None)

    def complete_chat(self, messages):
        self.messages.append(messages)
        value = next(self.decisions)
        if isinstance(value, Exception):
            raise value
        return {"choices": [{"message": {"content": json.dumps(value)}}]}


def plan(*tasks):
    return {"tasks": [{"specialist": specialist, "query": query, "reason": "Find the requested fact."}
                      for specialist, query in tasks], "reason": "Search relevant sources."}


def action(tool, **arguments):
    return {"tool": tool, "arguments": arguments, "reason": "Retrieve evidence for this task."}


def review(sufficient, ids=(), missing=(), followups=()):
    return {"sufficient": sufficient, "reason": "Evidence covers the requested facts." if sufficient else "More evidence is needed.",
            "missing": list(missing), "followups": list(followups), "evidence_ids": list(ids)}


class AgenticWorkflowTests(Fixtures, unittest.TestCase):
    def setUp(self):
        self.fixture()

    def test_only_named_document_hides_other_source_kinds_and_generates_answer(self):
        from tests.test_rag_core import Chat
        model = ScriptedModel([plan(("document", "hardware warranty duration")),
            action("document_search", query="hardware warranty duration", limit=1), review(True, ["E1"])])
        result = research_answer("Use only hub.txt. How long is the hardware warranty?", self.store,
                                 agent_client=model, chat_client=Chat("The hardware warranty lasts 3 years."), answer_mode="grounded")
        catalog = json.loads(model.messages[0][1]["content"].split("\n", 1)[1])["catalog"]
        self.assertEqual(catalog["documents"], ["hub.txt"])
        self.assertEqual(catalog["connections"], [])
        self.assertEqual(catalog["available_specialists"], ["document"])
        self.assertEqual(result["answer_method"], "generated")
        self.assertEqual({s["filename"] for s in result["sources"]}, {"hub.txt"})

    def test_only_named_database_hides_documents_and_web_and_generates_sql_explanation(self):
        from tests.test_rag_core import Chat
        model = ScriptedModel([plan(("database", "Count products with stock greater than 30")),
            action("database_aggregate", source_id=self.sid, table="products", aggregate="count",
                   filters=[{"column": "stock", "operator": ">", "value": 30}]), review(True, ["E1"])])
        result = research_answer("Use only inventory.sqlite. Count products with stock greater than 30. Explain the result.",
                                 self.store, agent_client=model, chat_client=Chat("There are 2 products with stock greater than 30."),
                                 answer_mode="grounded")
        catalog = json.loads(model.messages[0][1]["content"].split("\n", 1)[1])["catalog"]
        self.assertEqual(catalog["documents"], [])
        self.assertEqual(catalog["available_specialists"], ["database"])
        self.assertEqual({s["id"] for s in catalog["connections"]}, {self.sid})
        self.assertEqual(result["answer_method"], "generated")
        self.assertIn("2 products", result["answer"])

    def test_duration_evaluator_cannot_approve_exclusions_without_a_duration(self):
        from contextlib import closing
        import sqlite3
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("UPDATE documents SET content=?", ("Hardware warranty excludes accidental damage and power surges.",))
        model = ScriptedModel([plan(("document", "hardware warranty")),
            action("document_search", query="hardware warranty"), review(True, ["E1"])])
        result = research_answer("Use only hub.txt. What is the hardware warranty duration?", self.store,
                                 agent_client=model, max_rounds=1)
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertNotIn("excludes accidental damage", result["answer"])
        self.assertTrue(any(s["agent"] == "Evidence coverage check" for s in result["research_trace"]))

    def test_model_selected_readonly_sql_and_independent_roles_use_real_mcp(self):
        model = ScriptedModel([plan(("database", "Count products with stock above 30")),
            action("database_query", source_id=self.sid, sql="SELECT COUNT(*) AS stocked_products FROM products WHERE stock > ?", parameters=[30]),
            review(True, ["E1"])])
        result = research_answer("How many products have stock above 30?", self.store, agent_client=model)
        self.assertEqual(result["status"], "answered")
        self.assertIn("stocked_products = 2", result["answer"])
        self.assertEqual(result["research_mode"], "agentic")
        self.assertEqual(result["stop_reason"], "sufficient_evidence")
        self.assertEqual(len(model.messages), 3)
        self.assertEqual(len({messages[0]["content"] for messages in model.messages}), 3)
        self.assertEqual(result["sources"][0]["parameters"], [30])
        self.assertTrue(any(step.get("tool") == "database_query" and step["decision_source"] == "tool" for step in result["research_trace"]))
        json.dumps(result)

    def test_model_selected_typed_aggregate_keeps_actual_mcp_sql_receipt(self):
        model = ScriptedModel([plan(("database", "Count products with stock above 30")),
            action("database_aggregate", source_id=self.sid, table="products", aggregate="count",
                   filters=[{"column": "stock", "operator": ">", "value": 30}]),
            review(True, ["E1"])])
        result = research_answer("In the database, how many products have stock above 30?", self.store, agent_client=model)
        self.assertEqual(result["status"], "answered")
        self.assertIn("count = 2", result["answer"])
        source = result["sources"][0]
        receipt = next(step for step in result["research_trace"]
                       if step.get("tool") == "database_aggregate" and step["decision_source"] == "tool")
        self.assertEqual(source["sql"], receipt["executed_sql"])
        self.assertEqual(source["parameters"], receipt["query_parameters"])
        self.assertEqual(receipt["query_parameters"], [30])
        self.assertEqual(receipt["source_id"], self.sid)
        self.assertEqual(receipt["arguments"]["filters"], [{"column": "stock", "operator": ">", "value": 30}])

    def test_missing_evidence_follows_evaluator_source_change_in_second_round(self):
        followup = {"specialist": "web", "query": "SmartHome Hub shipping", "reason": "Shipping is missing."}
        model = ScriptedModel([plan(("document", "Quantum zebras")), action("document_search", query="Quantum zebras"),
            review(False, missing=["Shipping time"], followups=[followup]),
            action("web_search", query="SmartHome Hub shipping"), review(True, ["E1"])])
        result = research_answer("When does SmartHome Hub ship?", self.store, agent_client=model)
        self.assertEqual(result["research_rounds"], 2)
        self.assertIn("4 days", result["answer"])
        followup = json.loads(model.messages[3][1]["content"].split("\n", 1)[1])
        self.assertEqual(followup["planner_proposal"]["query"], "SmartHome Hub shipping")
        self.assertEqual(sum("Research Planner" in messages[0]["content"] for messages in model.messages), 1)
        self.assertEqual(result["source_types"], ["web"])
        self.assertEqual([step["round"] for step in result["research_trace"] if step["agent"] == "Evidence evaluator"], [1, 2])

    def test_rejected_specialist_decision_recovers_with_evaluator_selected_source(self):
        followup = {"specialist": "document", "query": "SmartHome Hub hardware warranty", "reason": "Find the warranty passage."}
        bad_sql = action("database_query", source_id=self.sid, sql="SELECT warranty_duration FROM inventory_filename")
        model = ScriptedModel([plan(("database", "SmartHome Hub warranty")), bad_sql, bad_sql,
            review(False, missing=["Hardware warranty duration"], followups=[followup]),
            action("document_search", query="SmartHome Hub hardware warranty"), review(True, ["E1"])])
        result = research_answer("How long is the product protected?", self.store, agent_client=model)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["research_rounds"], 2)
        self.assertEqual(result["agentic_status"], "degraded")
        self.assertIn("3-year", result["answer"])
        self.assertTrue(any(step["agent"] == "Database specialist" and step["status"] == "error" for step in result["research_trace"]))
        self.assertFalse(any(step.get("tool") == "database_query" and step["decision_source"] == "tool" for step in result["research_trace"]))
        self.assertTrue(any(step["agent"] == "Research coordinator" and step.get("requested_by") == "Evidence evaluator" for step in result["research_trace"]))

    def test_three_source_evidence_preserves_sql_url_and_document_provenance(self):
        model = ScriptedModel([plan(("document", "SmartHome Hub warranty"), ("database", "product count"), ("web", "SmartHome Hub shipping")),
            action("document_search", query="SmartHome Hub warranty"),
            action("database_query", source_id=self.sid, sql="SELECT COUNT(*) AS product_count FROM products"),
            action("web_search", query="SmartHome Hub shipping"), review(True, ["E1", "E2", "E3"])])
        result = research_answer("Report SmartHome Hub warranty from documents, product count from database, and shipping from web.", self.store, agent_client=model)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(set(result["source_types"]), {"document", "database", "web"})
        self.assertIn("3-year", result["answer"])
        self.assertIn("product_count = 3", result["answer"])
        self.assertIn("4 days", result["answer"])
        self.assertTrue(next(s for s in result["sources"] if s["source_type"] == "web")["url"].startswith("https://"))

    def test_optimistic_reviewer_cannot_omit_explicitly_requested_source_type(self):
        model = ScriptedModel([plan(("document", "SmartHome Hub warranty"), ("database", "product count")),
            action("document_search", query="SmartHome Hub warranty"),
            action("database_query", source_id=self.sid, sql="SELECT COUNT(*) AS product_count FROM products"),
            review(True, ["E1"])])
        # Bypass role validation deliberately to exercise the coordinator's
        # independent source-coverage guard against an optimistic reviewer.
        with patch("research_workflow.AgentRoles.evaluate", return_value=EvidenceAssessment(True, "Enough evidence.", [], [], ["E1"])):
            result = research_answer("Compare SmartHome Hub documents and database", self.store, agent_client=model, max_rounds=1)
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["sources"], [])
        self.assertEqual(result["stop_reason"], "round_limit")
        self.assertTrue(any("Coverage guard" in step["detail"] for step in result["research_trace"]))

    def test_repeated_search_stops_without_repeating_tool_or_inventing_answer(self):
        model = ScriptedModel([plan(("document", "Quantum zebras")), action("document_search", query="Quantum zebras"),
            review(False, missing=["A relevant passage"]), plan(("document", "Quantum zebras")), action("document_search", query="Quantum zebras")])
        result = research_answer("Quantum zebras", self.store, agent_client=model)
        self.assertEqual(result["stop_reason"], "no_progress")
        self.assertEqual(result["answer_method"], "none")
        self.assertEqual(sum(step.get("tool") == "document_search" and step["decision_source"] == "tool" for step in result["research_trace"]), 1)

    def test_invalid_model_output_fails_explicitly_without_classic_fallback(self):
        model = ScriptedModel([{"bad": "shape"}, {"bad": "again"}])
        with patch("research_workflow.plan_research", side_effect=AssertionError("No silent fallback")):
            result = research_answer("SmartHome Hub warranty?", self.store, agent_client=model)
        self.assertEqual(result["agentic_status"], "unavailable")
        self.assertEqual(result["stop_reason"], "agent_error")
        self.assertEqual(result["sources"], [])
        self.assertTrue(result["warnings"])

    def test_model_factory_failure_is_visible_and_scope_is_enforced(self):
        factory = Mock(side_effect=RuntimeError("Model unavailable"))
        result = research_answer("SmartHome Hub warranty?", self.store, agent_client_factory=factory)
        self.assertEqual(result["stop_reason"], "agent_unavailable")
        self.assertIn("Model unavailable", result["warnings"][0])
        model = ScriptedModel([plan(("document", "SmartHome Hub warranty")), action("document_search", query="SmartHome Hub warranty"), review(True, ["E1"])])
        result = research_answer("SmartHome Hub warranty?", self.store, agent_client=model, document_filter=["hub.txt"])
        tools = [step for step in result["research_trace"] if step.get("tool") == "document_search" and step["decision_source"] == "tool"]
        self.assertEqual(tools[0]["arguments"]["document_filter"], ["hub.txt"])
        self.assertEqual(result["sources"][0]["filename"], "hub.txt")

    def test_tool_budget_and_elapsed_budget_stop_before_more_searches(self):
        model = ScriptedModel([plan(("document", "SmartHome Hub warranty")), action("document_search", query="SmartHome Hub warranty")])
        result = research_answer("SmartHome Hub warranty?", self.store, agent_client=model, max_tool_calls=1)
        self.assertEqual(result["stop_reason"], "tool_budget")
        self.assertEqual(result["tool_calls"], 1)
        result = research_answer("SmartHome Hub warranty?", self.store, agent_client=model, time_budget_seconds=0.0000001)
        self.assertEqual(result["stop_reason"], "time_budget")
        self.assertEqual(result["tool_calls"], 0)

    def test_no_sources_and_preflight_do_not_load_ai(self):
        factory = Mock(side_effect=AssertionError("No model needed"))
        result = research_answer("hello", self.store, agent_client_factory=factory)
        self.assertEqual(result["research_rounds"], 0)
        with patch("rag_core._read_rows", return_value=[]), patch.object(self.store, "list", return_value=[]):
            result = research_answer("Explain warranty terms", self.store, agent_client_factory=factory)
        self.assertEqual(result["stop_reason"], "no_sources")
        factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
