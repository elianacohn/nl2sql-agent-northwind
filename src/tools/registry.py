"""Tool registry: each tool is a deterministic function returning JSON-serializable data.

Rules (from the project brief):
- All computation happens inside tools, not in the model.
- On failure a tool returns {"error": "<explanation>"} and never raises.
"""
from __future__ import annotations

from typing import Any, Callable


class Tool:
    def __init__(
        self,
        name: str,
        description: str,
        parameters: dict,
        func: Callable[..., Any],
        writes: bool = False,
    ):
        self.name = name
        self.description = description
        self.parameters = parameters
        self.func = func
        # A write tool changes state (records a decision, creates a ticket...).
        # The UI requires explicit user confirmation before it runs.
        self.writes = writes

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def run(self, args: dict) -> Any:
        try:
            return self.func(**args)
        except TypeError as exc:
            return {"error": f"bad arguments for {self.name}: {exc}"}
        except Exception as exc:  # noqa: BLE001 - tools must not crash the agent
            return {"error": f"{type(exc).__name__}: {exc}"}


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def schemas(self) -> list[dict]:
        return [t.schema() for t in self._tools.values()]

    def call(self, name: str, args: dict) -> Any:
        tool = self._tools.get(name)
        if tool is None:
            return {"error": f"unknown tool: {name}"}
        return tool.run(args)

    def is_write(self, name: str) -> bool:
        tool = self._tools.get(name)
        return bool(tool and tool.writes)

    def names(self) -> list[str]:
        return sorted(self._tools)
