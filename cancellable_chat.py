"""Cancellable Foundry chat using public ChatSession and Request APIs.

The same OpenAI JSON transport preserves the existing role grammars/settings.
The active Request is registered with a background chat job for Stop support.
"""
import json


class CancellableChatClient:
    def __init__(self, model, client, job):
        self.model, self.job = model, job
        self.model_id, self.settings = client.model_id, client.settings

    def _payload(self, messages, stream=False, tools=None):
        self.job.check_cancelled()
        if not messages or any(not isinstance(m, dict) or "role" not in m for m in messages):
            raise ValueError("Chat messages must contain roles.")
        payload = {"model": self.model_id, "messages": messages}
        for name in ("frequency_penalty", "max_tokens", "n", "presence_penalty", "temperature",
                     "top_p", "response_format", "tool_choice"):
            value = getattr(self.settings, name, None)
            if value is not None:
                payload[name] = value
        metadata = {name: str(getattr(self.settings, name)) for name in ("top_k", "random_seed")
                    if getattr(self.settings, name, None) is not None}
        if metadata:
            payload["metadata"] = metadata
        if stream:
            payload["stream"] = True
        if tools:
            payload["tools"] = tools
        return json.dumps(payload)

    def complete_chat(self, messages, tools=None):
        from foundry_local_sdk.items import TextItem, TextItemType
        from foundry_local_sdk.request import Request
        from foundry_local_sdk.session import ChatSession
        payload = self._payload(messages, tools=tools)
        with ChatSession(self.model) as session, Request() as request:
            request.add_item(TextItem(payload, TextItemType.OPENAI_JSON))
            with self.job.native_request(request.cancel):
                with session.process_request(request) as response:
                    result = json.loads(response.get_item(0).text)
            self.job.check_cancelled()
            return result

    def complete_streaming_chat(self, messages, tools=None):
        from foundry_local_sdk.items import TextItem, TextItemType
        from foundry_local_sdk.request import Request
        from foundry_local_sdk.session import ChatSession
        from openai.types.chat import ChatCompletionChunk
        payload = self._payload(messages, stream=True, tools=tools)
        with ChatSession(self.model) as session, Request() as request:
            session.set_streaming(True)
            request.add_item(TextItem(payload, TextItemType.OPENAI_JSON))
            with self.job.native_request(request.cancel):
                with session.process_streaming_request(request) as response:
                    for item in response:
                        self.job.check_cancelled()
                        raw = json.loads(item.text)
                        for choice in raw.get("choices", []):
                            if "message" in choice and "delta" not in choice:
                                choice["delta"] = choice.pop("message")
                        yield ChatCompletionChunk.model_validate(raw)
            self.job.check_cancelled()
