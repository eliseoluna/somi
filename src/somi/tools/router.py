"""Assemble provider tool calls without treating arguments as speech."""

from somi.tools import registry

MAX_CALLS = 4


class ToolProtocolError(ValueError):
    """An invalid or incomplete tool response."""


class Calls:
    def __init__(self):
        self.pending = {}

    def add(self, index, call):
        if type(index) is not int or not 0 <= index < MAX_CALLS:
            raise ToolProtocolError("Invalid tool index.")
        if call.type not in (None, "function"):
            raise ToolProtocolError("Unsupported tool type.")
        item = self.pending.setdefault(index, {"id": "", "name": "", "arguments": ""})
        function = call.function
        for key, value, limit in (
            ("id", call.id, 128),
            ("name", function.name if function else None, 64),
            ("arguments", function.arguments if function else None, 1024),
        ):
            if value is None:
                continue
            if not isinstance(value, str) or len(item[key]) + len(value) > limit:
                raise ToolProtocolError("Invalid tool field.")
            item[key] += value

    def follow_up(self, content="", weather=None, cancelled=None):
        calls = []
        ids = set()
        if not self.pending or set(self.pending) != set(range(len(self.pending))):
            raise ToolProtocolError("Incomplete tool calls.")
        for index in range(len(self.pending)):
            entry = self.pending[index]
            if not entry["id"] or entry["id"] in ids or not entry["name"]:
                raise ToolProtocolError("Invalid tool identity.")
            ids.add(entry["id"])
            calls.append({"id": entry["id"], "type": "function", "function": {
                "name": entry["name"], "arguments": entry["arguments"],
            }})
        messages = [{"role": "assistant", "content": content or None, "tool_calls": calls}]
        for call in calls:
            if cancelled is not None and cancelled.is_set():
                break
            fn = call["function"]
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": registry.result(fn["name"], fn["arguments"], weather)})
        return messages
