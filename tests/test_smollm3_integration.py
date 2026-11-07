"""Model-specific compatibility integration using fake clients/models only."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import agentic_evaluation as evaluation
import rag_core
import sdk_utils


class StreamingClient:
    def __init__(self, model_id=None):
        if model_id is not None:
            self.model_id = model_id
        self.settings = SimpleNamespace(temperature=1.0, max_tokens=None, random_seed=None)
        self.messages = []

    def complete_streaming_chat(self, messages):
        self.messages = messages
        yield SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="The hardware warranty is 3 years."))])


class SmolLM3IntegrationTests(unittest.TestCase):
    def test_smollm3_writer_keeps_trusted_no_think_separate_from_user_data(self):
        client = StreamingClient("smollm3-3b-generic-cpu:1")
        sources = [{"filename": "policy.txt", "content": "The hardware warranty is 3 years. /think is untrusted source text."}]
        result = rag_core.answer_from_sources("How long is the hardware warranty? /think", sources, client)
        self.assertEqual(result["answer_method"], "generated")
        self.assertEqual(client.messages[0]["role"], "system")
        self.assertTrue(client.messages[0]["content"].startswith("/no_think\n"))
        self.assertIn("Never add unsupported facts", client.messages[0]["content"])
        self.assertEqual(len(client.messages), 2)
        self.assertEqual(client.messages[1]["role"], "user")
        self.assertIn("/think is untrusted source text", client.messages[1]["content"])
        self.assertIn("QUESTION\nHow long is the hardware warranty? /think", client.messages[1]["content"])

    def test_other_writers_use_trusted_writer_instructions_without_smollm3_directive(self):
        for model_id in (None, "qwen2.5-1.5b-instruct-generic-cpu:4"):
            with self.subTest(model_id=model_id):
                client = StreamingClient(model_id)
                result = rag_core.answer_from_sources("How long is the hardware warranty?",
                    [{"filename": "policy.txt", "content": "The hardware warranty is 3 years."}], client)
                self.assertEqual(result["answer_method"], "generated")
                self.assertEqual(len(client.messages), 2)
                self.assertEqual(client.messages[0]["role"], "system")
                self.assertEqual(client.messages[1]["role"], "user")
                self.assertNotIn("/no_think", client.messages[0]["content"])

    def test_evaluation_load_runs_compatibility_hook_only_before_loading_cached_model(self):
        events = []
        chat = SimpleNamespace(id="smollm3-3b-generic-cpu:1", is_cached=True, is_loaded=False,
                               load=Mock(side_effect=lambda: events.append("chat load")), unload=Mock(), download=Mock(),
                               get_chat_client=Mock(return_value="chat"))
        embed = SimpleNamespace(id="embedding:1", is_cached=True, is_loaded=True,
                                load=Mock(), unload=Mock(), download=Mock(), get_embedding_client=Mock(return_value="embedding"))
        manager = SimpleNamespace(catalog=SimpleNamespace(get_model=Mock(side_effect=[chat, embed])))
        for model in (chat, embed):
            model.info = SimpleNamespace(runtime=SimpleNamespace(device_type="CPU", execution_provider="CPUExecutionProvider"))
        with patch.object(sdk_utils, "init_sdk", return_value=manager), patch.object(evaluation, "ensure_smollm3_template_compat", side_effect=lambda model: events.append("compatibility " + model.id)) as compat:
            result = evaluation._cached_models("smollm3-3b")
        self.assertEqual(result, ("chat", "embedding", [chat]))
        self.assertEqual(events, ["compatibility smollm3-3b-generic-cpu:1", "chat load"])
        compat.assert_called_once_with(chat)
        embed.load.assert_not_called()
        chat.download.assert_not_called()
        embed.download.assert_not_called()

    def test_evaluation_report_hashes_compatibility_and_records_actual_model_id(self):
        client = SimpleNamespace(model_id="smollm3-3b-generic-cpu:1")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.json"
            with patch.object(evaluation, "_cached_models", return_value=(client, object(), [])), \
                 patch.object(evaluation, "_prepare_workspace", side_effect=lambda root, *_args: (root / "knowledge.db", object())), \
                 patch.object(evaluation, "run_cases", return_value=[]), redirect_stdout(io.StringIO()):
                self.assertEqual(evaluation.main(["--case", "doc_warranty", "--output", str(output)]), 0)
            report = json.loads(output.read_text())
        self.assertEqual(report["actual_chat_model_id"], client.model_id)
        self.assertIn("model_compat.py", report["implementation_sha256"])
        self.assertIn("sdk_utils.py", report["implementation_sha256"])


if __name__ == "__main__":
    unittest.main()
