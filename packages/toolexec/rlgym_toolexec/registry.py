"""Tool definitions + JSON-Schema validators for one gym."""

from __future__ import annotations

from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from rlgym_core import ToolDefinition, ToolsFile

MAX_REPORTED_ERRORS = 10


def _with_definitions(schema: dict[str, Any], definitions: dict[str, Any]) -> dict[str, Any]:
    if not definitions:
        return schema
    merged = dict(schema)
    merged["definitions"] = {**definitions, **schema.get("definitions", {})}
    return merged


def _format_errors(validator: Draft202012Validator, instance: Any) -> list[dict[str, str]]:
    errors = sorted(validator.iter_errors(instance), key=lambda e: [str(p) for p in e.absolute_path])
    formatted = []
    for error in errors[:MAX_REPORTED_ERRORS]:
        path = "/".join(str(p) for p in error.absolute_path) or "(root)"
        formatted.append({"path": path, "message": error.message})
    return formatted


class ToolRegistry:
    def __init__(self, tools: list[ToolDefinition], definitions: dict[str, Any] | None = None) -> None:
        self.definitions = definitions or {}
        self._tools = {tool.name: tool for tool in tools}
        self._input: dict[str, Draft202012Validator] = {}
        self._output: dict[str, Draft202012Validator] = {}

    @classmethod
    def from_tools_file(cls, tools_file: ToolsFile) -> ToolRegistry:
        return cls(tools_file.tools, tools_file.definitions)

    # -- lookup -----------------------------------------------------------------
    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def __iter__(self):
        return iter(self._tools.values())

    def __len__(self) -> int:
        return len(self._tools)

    def names(self) -> list[str]:
        return list(self._tools)

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    # -- schemas ----------------------------------------------------------------
    def input_schema(self, name: str) -> dict[str, Any]:
        """Self-contained input schema (shared definitions inlined) — what model adapters receive."""
        return _with_definitions(self._tools[name].input_schema, self._referenced_definitions(self._tools[name].input_schema))

    def output_schema(self, name: str) -> dict[str, Any] | None:
        schema = self._tools[name].output_schema
        return _with_definitions(schema, self.definitions) if schema is not None else None

    def _referenced_definitions(self, schema: Any) -> dict[str, Any]:
        """Transitive closure of ``#/definitions/X`` references used by ``schema``."""
        found: dict[str, Any] = {}

        def walk(node: Any) -> None:
            if isinstance(node, dict):
                ref = node.get("$ref")
                if isinstance(ref, str) and ref.startswith("#/definitions/"):
                    name = ref.split("/", 2)[2]
                    if name not in found and name in self.definitions:
                        found[name] = self.definitions[name]
                        walk(self.definitions[name])
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for item in node:
                    walk(item)

        walk(schema)
        return found

    def check_schemas(self) -> list[str]:
        """Return a list of problems with the declared schemas (empty when all are valid)."""
        problems: list[str] = []
        for tool in self._tools.values():
            for label, schema in (("input_schema", self.input_schema(tool.name)), ("output_schema", self.output_schema(tool.name))):
                if schema is None:
                    continue
                try:
                    Draft202012Validator.check_schema(schema)
                except SchemaError as exc:
                    problems.append(f"{tool.name}.{label}: {exc.message}")
            for index, example in enumerate(tool.examples):
                try:
                    errors = self.validate_input(tool.name, example.input)
                except Exception as exc:  # noqa: BLE001 - unusable schema (unknown type, dangling $ref, …)
                    reason = (str(exc).strip().splitlines() or [type(exc).__name__])[0][:300]
                    problems.append(f"{tool.name}.examples[{index}]: input_schema cannot be evaluated: {reason}")
                    continue
                if errors:
                    problems.append(f"{tool.name}.examples[{index}]: input does not match input_schema: {errors[0]['message']}")
        return problems

    # -- validation -------------------------------------------------------------
    def validate_input(self, name: str, arguments: Any) -> list[dict[str, str]]:
        validator = self._input.get(name)
        if validator is None:
            validator = self._input[name] = Draft202012Validator(_with_definitions(self._tools[name].input_schema, self.definitions))
        return _format_errors(validator, arguments)

    def validate_output(self, name: str, data: Any) -> list[dict[str, str]]:
        schema = self._tools[name].output_schema
        if schema is None:
            return []
        validator = self._output.get(name)
        if validator is None:
            validator = self._output[name] = Draft202012Validator(_with_definitions(schema, self.definitions))
        return _format_errors(validator, data)
