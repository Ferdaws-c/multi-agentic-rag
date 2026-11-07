"""Compile agent-written SQL against an empty, disposable copy of table names.

This supplies schema feedback to an AI agent; it does not write SQL, execute the
query, or authorize access. SourceStore's read-only connection and authorizer
remain the security boundary for the actual database tool.
"""
from __future__ import annotations

from contextlib import closing
import re
import sqlite3

_SQL_QUOTED_OR_COMMENT = re.compile(
    r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|`(?:``|[^`])*`|\[[^\]]*\]|--[^\n]*|/\*[\s\S]*?\*/"
)
_LIMIT_ATOM = r"(?:\(\s*){0,2}(?:[+-]?\s*\d+|\?\d*)(?:\s*\)){0,2}"
_LIMIT_LITERALS = re.compile(
    rf"\bLIMIT\s+(?P<first>{_LIMIT_ATOM})(?:\s*,\s*(?P<second>{_LIMIT_ATOM}))?"
    r"(?=\s*(?:OFFSET\b|\)|;|$))", re.I
)
_MAX_SQLITE_INTEGER = 9223372036854775807


def validate_limit_literals(sql: str) -> None:
    """Reject overflowing literal limits before SQLite's runtime-only cast.

    EXPLAIN can compile an integer larger than SQLite's signed 64-bit range,
    although the real SELECT then fails with a datatype mismatch. Inspect only
    literal LIMIT atoms; quoted text, bindings and compound expressions are not
    evaluated or rewritten here.
    """
    masked = _SQL_QUOTED_OR_COMMENT.sub(lambda match: " " * len(match.group()), sql)
    for match in _LIMIT_LITERALS.finditer(masked):
        for atom in (match.group("first"), match.group("second")):
            if atom is None or "?" in atom:
                continue
            literal = re.sub(r"[\s()]", "", atom)
            if not 0 <= int(literal) <= _MAX_SQLITE_INTEGER:
                raise ValueError(
                    "SQL LIMIT integer literals must be between 0 and 9223372036854775807. "
                    "Omit LIMIT for aggregate counts; use the tool's limit argument (1 to 50) to bound returned rows."
                )


def _quoted_name(value, label: str) -> str:
    if not isinstance(value, str) or not value or "\x00" in value:
        raise ValueError(f"The supplied schema has an invalid {label} name.")
    return '"' + value.replace('"', '""') + '"'


def validate_query_schema(sql: str, parameters: list | None, schema: dict) -> None:
    """EXPLAIN one SELECT/WITH against at most 30 empty tables/32 columns each.

    SQLite itself resolves names, aliases, joins, CTEs, and parameter bindings.
    Only quoted identifiers from the supplied source schema are copied. Types,
    defaults, constraints, rows, file paths, and original CREATE SQL are ignored.
    A successful compile is not a claim that the query answers the user's task.
    """
    if not isinstance(sql, str) or len(sql) > 5000 or not re.match(r"^\s*(?:SELECT|WITH)\b", sql, re.I):
        raise ValueError("Schema validation requires one SELECT or WITH query of at most 5,000 characters.")
    validate_limit_literals(sql)
    if parameters is None:
        parameters = []
    if not isinstance(parameters, list) or len(parameters) > 30:
        raise ValueError("SQL parameters must be a list of at most 30 values.")
    if not isinstance(schema, dict) or not isinstance(schema.get("tables"), list) or len(schema["tables"]) > 30:
        raise ValueError("The supplied schema must contain at most 30 tables.")
    definitions = []
    for table in schema["tables"]:
        if not isinstance(table, dict):
            raise ValueError("The supplied schema contains an invalid table description.")
        table_name = _quoted_name(table.get("table"), "table")
        columns = table.get("columns")
        if not isinstance(columns, list) or not 1 <= len(columns) <= 32:
            raise ValueError("Each schema table must contain between 1 and 32 columns.")
        column_names = []
        for column in columns:
            if not isinstance(column, dict):
                raise ValueError("The supplied schema contains an invalid column description.")
            column_names.append(_quoted_name(column.get("name"), "column"))
        definitions.append(f"CREATE TABLE {table_name} ({', '.join(column_names)})")
    try:
        with closing(sqlite3.connect(":memory:")) as connection:
            for definition in definitions:
                connection.execute(definition)
            # EXPLAIN emits VM instructions. Fetching that plan does not step the
            # original query, even for recursive CTEs or expensive cross joins.
            connection.execute("EXPLAIN " + sql.strip(), parameters).fetchall()
    except (sqlite3.Error, TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"SQL does not compile against the selected database schema: {exc}") from exc
