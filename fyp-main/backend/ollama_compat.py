"""Translate llama.cpp's structured-output requests for local Ollama."""

import json
from uuid import uuid4

from jsonschema import Draft202012Validator


def _json_schema(name: str, schema: dict) -> dict:
    return {"type": "json_schema", "json_schema": {"name": name, "schema": schema}}


def adapt_completion(payload: dict, model: str) -> dict:
    adapted = {**payload, "model": model}
    template = adapted.pop("chat_template_kwargs", None)
    think = adapted.pop("think", None)
    if (isinstance(template, dict) and template.get("enable_thinking") is False) or think is False:
        adapted["reasoning_effort"] = "none"
    response_format = adapted.get("response_format")
    if (isinstance(response_format, dict) and response_format.get("type") == "json_object"
            and isinstance(response_format.get("schema"), dict)):
        adapted["response_format"] = _json_schema("response", response_format["schema"])
    return adapted


def _object_schema(properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


class StructuredToolCalls:
    """Constrain tool arguments before returning OpenAI tool calls to LangMem."""

    def __init__(self, payload: dict):
        choice = payload.get("tool_choice")
        name = choice.get("function", {}).get("name") if isinstance(choice, dict) else None
        self.functions = [
            tool["function"] for tool in payload["tools"]
            if tool.get("type") == "function" and (name is None or name == tool["function"]["name"])
        ]
        options = [
            _object_schema({
                "name": {"type": "string", "const": function["name"]},
                "arguments": function["parameters"],
            })
            for function in self.functions
        ]
        items = options[0] if len(options) == 1 else {"anyOf": options}
        calls = {"type": "array", "items": items}
        if name or choice == "required":
            calls["minItems"] = 1
        if payload.get("parallel_tool_calls") is False:
            calls["maxItems"] = 1
        self.schema = _object_schema({"tool_calls": calls})

    def request(self, payload: dict) -> dict:
        adapted = payload.copy()
        for key in ("tools", "tool_choice", "parallel_tool_calls"):
            adapted.pop(key, None)
        prompt = (
            "Return a JSON object with a tool_calls array. Each entry must contain the function name "
            "and an arguments object matching its parameters. Use each tool only when its instructions apply. "
            "When no tool is needed and calls are optional, return an empty array. Keep edit plans concise.\n"
            + json.dumps(self.functions, ensure_ascii=False, separators=(",", ":"))
        )
        adapted["messages"] = [{"role": "system", "content": prompt}, *payload["messages"]]
        adapted["response_format"] = _json_schema("tool_calls", self.schema)
        return adapted

    def response(self, result: dict) -> dict:
        validator = Draft202012Validator(self.schema)
        for choice in result["choices"]:
            message = choice["message"]
            content = json.loads(message["content"])
            if not validator.is_valid(content):
                raise ValueError("The model returned invalid tool arguments.")
            calls = content["tool_calls"]
            message["content"] = ""
            if calls:
                message["tool_calls"] = [
                    {
                        "id": f"call_{uuid4().hex}",
                        "type": "function",
                        "function": {"name": call["name"], "arguments": json.dumps(call["arguments"])},
                    }
                    for call in calls
                ]
                choice["finish_reason"] = "tool_calls"
        return result
