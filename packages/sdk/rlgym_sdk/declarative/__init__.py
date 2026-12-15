"""Data-driven tools: implement a gym's tools with a table mapping instead of code.

    # tools/__init__.py of a gym package
    from rlgym_sdk.declarative import load_tools
    from . import handlers          # optional: Python functions for tools with real business logic

    TOOLS = load_tools(__file__, handlers)

See :mod:`rlgym_sdk.declarative.engine` for the binding format and
:class:`rlgym_sdk.declarative.toolkit.Toolkit` for what a handler can use.
"""

from .engine import (
    OPS,
    READ_OPS,
    WRITE_OPS,
    Arg,
    BindingError,
    Plan,
    ToolSet,
    attach,
    build_plan,
    column_for,
    is_control_parameter,
    load_tools,
    load_toolset,
    match_column,
    release_references,
    resolve_value,
)
from .fielded import FieldedError, fielded_filter_sql
from .odata import ODataError, odata_filter_sql, odata_orderby_sql
from .schema import Column, DbSchema, Table, column_kind, fingerprint, plural, read_schema, singular, snake
from .toolkit import Toolkit, format_moment, html_to_text, integrity_error, plain_word

__all__ = [
    "OPS",
    "READ_OPS",
    "WRITE_OPS",
    "Arg",
    "BindingError",
    "Column",
    "DbSchema",
    "FieldedError",
    "ODataError",
    "Plan",
    "Table",
    "ToolSet",
    "Toolkit",
    "attach",
    "build_plan",
    "column_for",
    "column_kind",
    "fielded_filter_sql",
    "fingerprint",
    "format_moment",
    "html_to_text",
    "integrity_error",
    "is_control_parameter",
    "load_tools",
    "load_toolset",
    "match_column",
    "odata_filter_sql",
    "odata_orderby_sql",
    "plain_word",
    "plural",
    "read_schema",
    "release_references",
    "resolve_value",
    "singular",
    "snake",
]
