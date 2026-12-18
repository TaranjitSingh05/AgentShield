"""Model client. Provider name and API key come from the environment."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol

PROVIDER_ENV = "AGENTSHIELD_MODEL_PROVIDER"
MODEL_KEY_ENV = "AGENTSHIELD_MODEL_API_KEY"
MODEL_NAME_ENV = "AGENTSHIELD_MODEL_NAME"

_DEFAULT_MODELS = {
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-latest",
}


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, Any]
    call_id: str = ""


@dataclass(frozen=True)
class ModelResponse:
    text: str = ""
    tool_calls: tuple[ToolCall, ...] = ()


class LanguageModel(Protocol):
    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ModelResponse:
        """Return the next assistant message. ``tools`` is the only tool list."""


@dataclass
class HttpLanguageModel:
    """OpenAI or Anthropic chat API, selected by ``AGENTSHIELD_MODEL_PROVIDER``."""

    provider: str
    api_key: str = field(repr=False)
    model_name: str
    timeout: float = 60.0
    _urlopen: Any = field(default=None, repr=False)

    @classmethod
    def from_env(cls) -> HttpLanguageModel:
        provider = os.environ.get(PROVIDER_ENV, "").strip().lower()
        api_key = os.environ.get(MODEL_KEY_ENV, "").strip()
        if provider not in _DEFAULT_MODELS:
            raise RuntimeError(
                f"{PROVIDER_ENV} must be one of: {', '.join(sorted(_DEFAULT_MODELS))}"
            )
        if not api_key:
            raise RuntimeError(f"{MODEL_KEY_ENV} must be set to a non-empty model API key.")
        model_name = os.environ.get(MODEL_NAME_ENV, "").strip() or _DEFAULT_MODELS[provider]
        return cls(provider=provider, api_key=api_key, model_name=model_name)

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ModelResponse:
        if self.provider == "openai":
            return self._openai(messages, tools)
        if self.provider == "anthropic":
            return self._anthropic(messages, tools)
        raise RuntimeError(f"Unsupported model provider {self.provider!r}")

    def _openai(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ModelResponse:
        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": [_openai_message(message) for message in messages],
            "tools": [_openai_tool(tool) for tool in tools],
        }
        if not payload["tools"]:
            payload.pop("tools")
        data = self._post(
            "https://api.openai.com/v1/chat/completions",
            payload,
            {"Authorization": f"Bearer {self.api_key}"},
        )
        try:
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("Model provider returned an unexpected response.") from exc
        calls: list[ToolCall] = []
        for call in message.get("tool_calls") or []:
            function = call.get("function") or {}
            name = function.get("name")
            if not isinstance(name, str) or not name:
                continue
            calls.append(
                ToolCall(
                    name=name,
                    arguments=_parse_arguments(function.get("arguments")),
                    call_id=str(call.get("id") or ""),
                )
            )
        text = message.get("content") or ""
        if not isinstance(text, str):
            text = ""
        return ModelResponse(text=text, tool_calls=tuple(calls))

    def _anthropic(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ModelResponse:
        system, converted = _anthropic_messages(messages)
        payload: dict[str, Any] = {
            "model": self.model_name,
            "max_tokens": 1024,
            "messages": converted,
            "tools": [_anthropic_tool(tool) for tool in tools],
        }
        if system:
            payload["system"] = system
        if not payload["tools"]:
            payload.pop("tools")
        data = self._post(
            "https://api.anthropic.com/v1/messages",
            payload,
            {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
            },
        )
        blocks = data.get("content")
        if not isinstance(blocks, list):
            raise RuntimeError("Model provider returned an unexpected response.")
        texts: list[str] = []
        calls: list[ToolCall] = []
        for block in blocks:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text" and isinstance(block.get("text"), str):
                texts.append(block["text"])
            elif block.get("type") == "tool_use" and isinstance(block.get("name"), str):
                arguments = block.get("input")
                calls.append(
                    ToolCall(
                        name=block["name"],
                        arguments=arguments if isinstance(arguments, dict) else {},
                        call_id=str(block.get("id") or ""),
                    )
                )
        return ModelResponse(text="".join(texts), tool_calls=tuple(calls))

    def _post(self, url: str, payload: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
        raw = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=raw,
            headers={**headers, "Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        opener = self._urlopen or urllib.request.urlopen
        try:
            with opener(request, timeout=self.timeout) as response:
                body = response.read()
        except urllib.error.HTTPError as exc:
            try:
                exc.read(4096)
            except Exception:
                pass
            raise RuntimeError("Model provider rejected the request.") from exc
        except Exception as exc:
            raise RuntimeError("Model provider is unavailable.") from exc
        try:
            parsed = json.loads(body.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise RuntimeError("Model provider returned invalid JSON.") from exc
        if not isinstance(parsed, dict):
            raise RuntimeError("Model provider returned an unexpected response.")
        return parsed


class MockLanguageModel:
    """Default model for tests. It does not read an API key or call a provider."""

    provider = "mock"

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ModelResponse:
        return ModelResponse(text="Mock summary. No model API was called.")


def model_from_env() -> LanguageModel:
    """Return the mock model unless a real provider is selected.

    An empty provider, or ``mock``, makes no network call and does not require a key.
    ``openai`` and ``anthropic`` still require ``AGENTSHIELD_MODEL_API_KEY``.
    """

    provider = os.environ.get(PROVIDER_ENV, "").strip().lower()
    if provider in {"", "mock"}:
        return MockLanguageModel()
    return HttpLanguageModel.from_env()


def _openai_tool(tool: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool["name"],
            "description": tool.get("description") or "",
            "parameters": tool.get("parameters") or {"type": "object", "properties": {}},
        },
    }


def _anthropic_tool(tool: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": tool["name"],
        "description": tool.get("description") or "",
        "input_schema": tool.get("parameters") or {"type": "object", "properties": {}},
    }


def _openai_message(message: dict[str, Any]) -> dict[str, Any]:
    role = message.get("role")
    if role == "tool":
        return {
            "role": "tool",
            "tool_call_id": message.get("tool_call_id") or "call",
            "content": message.get("content") or "",
        }
    if role == "assistant" and message.get("tool_calls"):
        calls = []
        for call in message["tool_calls"]:
            calls.append(
                {
                    "id": call.get("call_id") or call.get("id") or "call",
                    "type": "function",
                    "function": {
                        "name": call["name"],
                        "arguments": json.dumps(call.get("arguments") or {}),
                    },
                }
            )
        return {"role": "assistant", "content": message.get("content") or None, "tool_calls": calls}
    return {"role": role, "content": message.get("content") or ""}


def _anthropic_messages(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    system_parts: list[str] = []
    converted: list[dict[str, Any]] = []
    for message in messages:
        role = message.get("role")
        if role == "system":
            if message.get("content"):
                system_parts.append(str(message["content"]))
            continue
        if role == "assistant" and message.get("tool_calls"):
            content: list[dict[str, Any]] = []
            if message.get("content"):
                content.append({"type": "text", "text": message["content"]})
            for call in message["tool_calls"]:
                content.append(
                    {
                        "type": "tool_use",
                        "id": call.get("call_id") or call.get("id") or "call",
                        "name": call["name"],
                        "input": call.get("arguments") or {},
                    }
                )
            converted.append({"role": "assistant", "content": content})
            continue
        if role == "tool":
            converted.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": message.get("tool_call_id") or "call",
                            "content": message.get("content") or "",
                        }
                    ],
                }
            )
            continue
        anthropic_role = "assistant" if role == "assistant" else "user"
        converted.append({"role": anthropic_role, "content": message.get("content") or ""})
    return "\n".join(system_parts), converted


def _parse_arguments(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str) or not raw.strip():
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}
