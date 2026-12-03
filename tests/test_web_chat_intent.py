"""Web requests route casual turns before touching the customer's sources."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

from agent_roles import AgentResponseError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "welcome-prototype"))
import chat_intent
import workspace_backend


class WebIntentTests(unittest.TestCase):
    def setUp(self):
        self.workspace = workspace_backend.LocalWorkspace.__new__(workspace_backend.LocalWorkspace)
        self.workspace.sources = Mock()
        self.workspace.sources.list.return_value = [{"kind": "web"}]
        self.workspace.documents = Mock(return_value=[{"chunks": 1}])
        self.job = Mock()

    def work(self, question, messages=()):
        return self.workspace.work(self.job, question, "qwen2.5-1.5b", "grounded", "auto", None, messages)

    def test_conversation_routes_through_ai_without_search(self):
        cases = (("hi", "Hello!"), ("whats ur name", "I’m Space."), ("why", "I’m software."))
        for question, answer in cases:
            with self.subTest(question=question), \
                    patch("workspace_backend.load_model") as load, \
                    patch("workspace_backend.route_turn", return_value=chat_intent.TurnDecision("reply", answer)) as route:
                result = self.work(question, [{"role": "assistant", "content": "I don’t have feelings."}])
                route.assert_called_once()
                load.assert_called_once()
                self.assertEqual(result["answer"], answer)
                self.assertEqual(result["turn_action"], "reply")
                self.assertEqual(result["sources"], [])
                self.workspace.sources.list.assert_not_called()

    def test_greeting_with_question_reaches_research(self):
        question = "Hey, how many products have a stock over 30?"
        with patch("workspace_backend._named_web_scope", return_value=None), \
                patch("workspace_backend.load_model"), \
                patch("workspace_backend.route_turn", return_value=chat_intent.TurnDecision("search", "")), \
                patch("workspace_backend.research_answer", return_value={"timings": {}}) as search:
            self.work(question)
            self.assertEqual(search.call_args.args[0], question)
            self.assertEqual(search.call_args.kwargs["research_mode"], "agentic")

    def test_matching_faq_preserves_the_source_answer(self):
        question = "Can I use the SmartHome Hub without an internet connection?"
        passage = {"filename": "faq.txt", "content": "Yes. Local controls work offline; remote access requires internet."}
        with patch("workspace_backend._named_web_scope", return_value=None), \
                patch.object(self.workspace, "match_faq", return_value=[passage]), \
                patch("workspace_backend.route_turn", return_value=chat_intent.TurnDecision("search", "")), \
                patch("workspace_backend.load_model") as load:
            result = self.work(question)
        self.assertEqual(result["answer"], passage["content"])
        self.assertEqual(result["sources"], [passage])
        self.assertEqual(result["answer_kind"], "faq")
        load.assert_called_once()

    def test_offline_paraphrase_requires_all_features_to_work_offline(self):
        faq = {
            "filename": "faq.txt", "id": 1, "section": "Can I use the SmartHome Hub without an internet connection?",
            "content": "Yes. Automation rules, schedules, and device controls work offline. "
                       "Internet is required for remote access and firmware updates.",
        }
        cases = (
            ("If my internet goes down, will the SmartHome Hub still run my schedules and let me control devices at home?", True),
            ("Can the SmartHome Hub install firmware updates offline?", False),
            ("Does the SmartHome Hub run schedules when the Wi-Fi is down?", False),
            ("Can the SmartHome Hub handle both offline controls and remote access?", False),
        )
        with patch("workspace_backend.rag_core._read_rows", return_value=[faq]):
            for question, expected in cases:
                with self.subTest(question=question):
                    self.assertEqual(bool(self.workspace.match_faq(question, None)), expected)

    def test_assistant_identity_and_greeting_cannot_open_search(self):
        history = [{"role": "assistant", "content": "The hub supports local controls.",
                    "sources": [{"filename": "faq.txt"}]}]
        for question, answer in (
            ("hey", "Hey! How can I help?"),
            ("yo dude", "Hey there!"),
            ("whats ur name boy?", "I’m Space."),
            ("Hi, what should I call you?", "You can call me Space."),
            ("ما اسمك؟", "أنا سبيس."),
        ):
            with self.subTest(question=question):
                client = Mock()
                client.complete_chat.side_effect = [
                    {"choices": [{"message": {"content": '{"action":"follow_up","text":"Ask the Library"}'}}]},
                    {"choices": [{"message": {"content": json.dumps({"action": "reply", "text": answer})}}]},
                ]
                self.assertEqual(chat_intent.route_turn(question, history, client),
                                 chat_intent.TurnDecision("reply", answer))
                self.assertEqual(client.complete_chat.call_count, 2)
                self.assertNotIn("The hub supports local controls.", client.complete_chat.call_args.args[0][-2]["content"])

    def test_greeting_must_acknowledge_the_user(self):
        client = Mock()
        client.complete_chat.side_effect = [
            {"choices": [{"message": {"content": '{"action":"reply","text":"Please specify what information you need."}'}}]},
            {"choices": [{"message": {"content": '{"action":"reply","text":"Hello! How can I help?"}'}}]},
        ]
        self.assertEqual(chat_intent.route_turn("hey", [], client).text, "Hello! How can I help?")
        self.assertEqual(client.complete_chat.call_count, 2)

    def test_source_qualifiers_are_not_treated_as_greetings_or_identity(self):
        client = Mock()
        client.complete_chat.return_value = {"choices": [{"message": {"content":
            '{"action":"search","text":""}'}}]}
        for question in (
            "Hey, what is the product name in the FAQ?",
            "What is your name according to the uploaded PDF?",
            "Hi, does the hub work offline?",
            "Hello, what is Space according to the saved website?",
        ):
            with self.subTest(question=question):
                self.assertEqual(chat_intent.route_turn(question, [], client).action, "search")

    def test_short_followup_uses_previous_assistant_message(self):
        client = Mock()
        client.complete_chat.return_value = {"choices": [{"message": {"content":
            '{"action":"reply","text":"I’m software, so I don’t have feelings."}'}}]}
        history = [
            {"role": "user", "content": "What is your name?"},
            {"role": "assistant", "content": "Hello! You can call me Space."},
            {"role": "user", "content": "Do you love me?"},
            {"role": "assistant", "content": "I don’t have feelings."},
        ]
        decision = chat_intent.route_turn("why", history, client)
        self.assertEqual(decision.action, "reply")
        self.assertIn("software", decision.text)
        prompt = client.complete_chat.call_args.args[0][-1]["content"]
        self.assertIn("I don’t have feelings.", prompt)
        self.assertNotIn("You can call me Space.", prompt)

    def test_subjectless_question_cannot_launch_a_fresh_search(self):
        client = Mock()
        client.complete_chat.return_value = {"choices": [{"message": {"content":
            '{"action":"search","text":""}'}}]}
        with self.assertRaises(AgentResponseError):
            chat_intent.route_turn("why", [{"role":"assistant","content":"I don’t have feelings."}], client)

    def test_search_uses_original_prompt_and_followup_requires_context(self):
        client = Mock()
        client.complete_chat.return_value = {"choices": [{"message": {"content":
            '{"action":"search","text":"This must not replace the user question."}'}}]}
        self.assertEqual(chat_intent.route_turn("How does the hub work?", [], client),
                         chat_intent.TurnDecision("search", ""))
        client.complete_chat.return_value = {"choices": [{"message": {"content":
            '{"action":"follow_up","text":"Does Zone support geofencing?"}'}}]}
        with self.assertRaises(AgentResponseError):
            chat_intent.route_turn("What about geofencing?", [], client)
        history = [{"role":"assistant", "content":"Zone displays your family on a map.",
                    "sources":[{"filename":"Zone"}]}]
        follow_up = chat_intent.route_turn("What about geofencing?", history, client)
        self.assertEqual(follow_up, chat_intent.TurnDecision("follow_up", "Does Zone support geofencing?"))
