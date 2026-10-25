"""Transport settings and cancellation lifetimes through the public SDK API."""
from contextlib import ExitStack, contextmanager
import json
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from cancellable_chat import CancellableChatClient
from chat_jobs import ChatJob, ChatCancelled


class Managed:
    def __enter__(self):
        return self
    def __exit__(self, *_):
        pass


class Request(Managed):
    def __init__(self):
        self.payload = None
        self.cancel = Mock()
    def add_item(self, item):
        self.payload = json.loads(item.text)


class Response(Managed):
    def get_item(self, index):
        return SimpleNamespace(text=json.dumps({"choices": [{"message": {"content": "supported"}}]}))


class Session(Managed):
    def __init__(self, model):
        self.model = model
    def process_request(self, request):
        return Response()
    def set_streaming(self, enabled):
        pass
    def process_streaming_request(self, request):
        class Stream(Managed):
            def __iter__(self):
                yield SimpleNamespace(text=json.dumps({"id": "chunk", "object": "chat.completion.chunk",
                    "created": 0, "model": "test", "choices": [{"index": 0, "delta": {"content": "supported"}, "finish_reason": None}]}))
        return Stream()


class CancellableChatTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.request = Request()
        self.stack.enter_context(patch("foundry_local_sdk.request.Request", return_value=self.request))
        self.stack.enter_context(patch("foundry_local_sdk.session.ChatSession", Session))
        self.stack.enter_context(patch("foundry_local_sdk.items.TextItem", side_effect=lambda text, kind: SimpleNamespace(text=text)))
        self.base = SimpleNamespace(model_id="test-model", settings=SimpleNamespace(
            temperature=0., max_tokens=256, random_seed=0,
            response_format={"type": "lark_grammar", "lark_grammar": "start: %json {}\n"}))
        self.job = ChatJob("session", "model", "question", lambda _: None, Mock())
        self.client = CancellableChatClient(object(), self.base, self.job)

    def test_complete_preserves_grammar_settings_and_system_user_roles(self):
        messages = [{"role": "system", "content": "trusted"}, {"role": "user", "content": "untrusted"}]
        result = self.client.complete_chat(messages)
        self.assertEqual(result["choices"][0]["message"]["content"], "supported")
        self.assertEqual(self.request.payload["messages"], messages)
        self.assertEqual(self.request.payload["response_format"], self.base.settings.response_format)
        self.assertEqual(self.request.payload["max_tokens"], 256)
        self.assertEqual(self.request.payload["metadata"], {"random_seed": "0"})
        self.assertIs(self.client.settings, self.base.settings)
        self.assertIsNone(self.job._native_cancel)

    def test_streaming_yields_writer_chunks_and_cleans_registration(self):
        chunks = list(self.client.complete_streaming_chat([{"role": "user", "content": "question"}]))
        self.assertEqual(chunks[0].choices[0].delta.content, "supported")
        self.assertTrue(self.request.payload["stream"])
        self.assertIsNone(self.job._native_cancel)

    def test_already_stopped_job_does_not_start_an_sdk_request(self):
        self.job.done.set()
        self.job.cancel()
        with patch("foundry_local_sdk.session.ChatSession") as session:
            with self.assertRaises(ChatCancelled):
                self.client.complete_chat([{"role": "user", "content": "question"}])
            session.assert_not_called()

    def test_stop_reaches_active_request_and_no_response_escapes(self):
        started, cancelled = Event(), Event()
        self.request.cancel.side_effect = cancelled.set
        class BlockingSession(Session):
            def process_request(self, request):
                started.set()
                cancelled.wait(2)
                return Response()
        self.stack.enter_context(patch("foundry_local_sdk.session.ChatSession", BlockingSession))
        self.job._work = lambda _: self.client.complete_chat([{"role": "user", "content": "question"}])
        self.job.start()
        self.assertTrue(started.wait(1))
        self.job.cancel()
        self.assertTrue(cancelled.wait(1))
        self.assertTrue(self.job.done.wait(1))
        self.assertEqual(self.job.snapshot().state, "cancelled")
        self.assertIsNone(self.job.snapshot().result)
        self.assertIsNone(self.job._native_cancel)


if __name__ == "__main__":
    unittest.main()
