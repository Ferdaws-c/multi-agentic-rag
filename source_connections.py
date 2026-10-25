"""Managed read-only SQLite copies and saved web pages for connected research."""
from __future__ import annotations

from contextlib import closing, contextmanager
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import sqlite3
import time
import uuid

from rag_core import _tokens, _weights, _lexical_score
from web_sources import fetch_page

MAX_DATABASE_BYTES = 25 * 1024 * 1024
_SOURCE_WORDS = set("database databases sqlite sql table tables row rows record records data web webpage webpages website websites page pages source sources saved connected search list show total count number there all compare across combine both".split())


def evidence_query(question: str) -> str:
    """Separate cross-source routing instructions from the fact to look up."""
    if re.search(r"\b(?:compare|across|combine|both)\b", question, re.I):
        return " ".join(re.sub(r"\b(?:compare|across|combine|both|documents?|files?|databases?|web|websites?|pages?|sources?|saved|connected)\b", " ", question, flags=re.I).split())
    return question


def identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def search_terms(question: str) -> set[str]:
    return set(_tokens(evidence_query(question))) - _SOURCE_WORDS


def rank_sources(question: str, sources: list[dict], limit=5, *, body_phrase_tiebreak=False) -> list[dict]:
    terms = search_terms(question)
    if not terms or not sources:
        return []
    weights = _weights(terms, sources)
    query_bigrams = set()
    if body_phrase_tiebreak:
        ordered = [term for term in _tokens(evidence_query(question)) if term in terms]
        query_bigrams = set(zip(ordered, ordered[1:]))
    ranked = []
    for source in sources:
        score = _lexical_score(source, terms, weights)
        if score >= .24:
            candidate = {**source, "score": score, "lexical_score": score}
            if body_phrase_tiebreak:
                body = _tokens(source["content"])
                candidate["matched_body_bigrams"] = len(query_bigrams & set(zip(body, body[1:])))
            ranked.append(candidate)
    if body_phrase_tiebreak:
        # Equal lexical scores should favor a queried phrase in the actual body,
        # rather than a coincidental page title or catalog iteration order.
        ranked.sort(key=lambda source: (source["score"], source["matched_body_bigrams"]), reverse=True)
    else:
        ranked.sort(key=lambda source: source["score"], reverse=True)
    return ranked[:max(1, min(int(limit), 8))]


class SourceStore:
    def __init__(self, root: Path | str):
        self.root = Path(root)
        if self.root.is_symlink():
            raise ValueError("The connected source folder cannot be a symbolic link.")
        self.root.mkdir(parents=True, exist_ok=True)
        self.catalog = self.root / "sources.db"
        if self.catalog.is_symlink():
            raise ValueError("The source catalog cannot be a symbolic link.")
        with closing(sqlite3.connect(self.catalog)) as conn, conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS sources (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL,
                filename TEXT, url TEXT, resolved_url TEXT, content TEXT,
                fetched_at TEXT, enabled INTEGER NOT NULL DEFAULT 1, truncated INTEGER NOT NULL DEFAULT 0
            )""")

    def list(self, kind: str | None = None, enabled_only=False) -> list[dict]:
        with closing(sqlite3.connect(self.catalog)) as conn:
            conn.row_factory = sqlite3.Row
            rows = [dict(row) for row in conn.execute("SELECT id,kind,name,filename,url,resolved_url,fetched_at,enabled,truncated FROM sources ORDER BY name,id")]
        return [row for row in rows if (kind is None or row["kind"] == kind) and (not enabled_only or row["enabled"])]

    def get(self, source_id: str) -> dict:
        with closing(sqlite3.connect(self.catalog)) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM sources WHERE id=?", (source_id,)).fetchone()
        if not row:
            raise ValueError("This source no longer exists. Choose another source.")
        return dict(row)

    def set_enabled(self, source_id: str, enabled: bool):
        with closing(sqlite3.connect(self.catalog)) as conn, conn:
            conn.execute("UPDATE sources SET enabled=? WHERE id=?", (bool(enabled), source_id))

    def remove(self, source_id: str):
        source = self.get(source_id)
        with closing(sqlite3.connect(self.catalog)) as conn, conn:
            conn.execute("DELETE FROM sources WHERE id=?", (source_id,))
        if source["kind"] == "database":
            (self.root / f"{source['id']}.sqlite").unlink(missing_ok=True)

    def add_database(self, filename: str, data: bytes) -> str:
        name = Path(filename).name
        if not name or len(name) > 180 or not data.startswith(b"SQLite format 3\x00"):
            raise ValueError("Choose a valid SQLite database (.db, .sqlite or .sqlite3).")
        if len(data) > MAX_DATABASE_BYTES:
            raise ValueError("Choose a database smaller than 25 MB.")
        source_id = uuid.uuid4().hex
        path = self.root / f"{source_id}.sqlite"
        try:
            with path.open("xb") as destination:
                destination.write(data)
            with self._database(path) as conn:
                schema = self._schema(conn)
                if not schema:
                    raise ValueError("This database has no supported ordinary tables. Views and virtual tables are not searched.")
            with closing(sqlite3.connect(self.catalog)) as conn, conn:
                conn.execute("INSERT INTO sources(id,kind,name,filename,fetched_at) VALUES(?,?,?,?,?)",
                             (source_id, "database", name, name, datetime.now(timezone.utc).isoformat()))
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return source_id

    def add_web(self, url: str) -> str:
        snapshot = fetch_page(url)
        with closing(sqlite3.connect(self.catalog)) as conn, conn:
            existing = conn.execute("SELECT id FROM sources WHERE kind='web' AND url=?", (snapshot["url"],)).fetchone()
            source_id = existing[0] if existing else uuid.uuid4().hex
            conn.execute("""INSERT INTO sources(id,kind,name,url,resolved_url,content,fetched_at,truncated)
                VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,
                resolved_url=excluded.resolved_url,content=excluded.content,fetched_at=excluded.fetched_at,truncated=excluded.truncated""",
                (source_id, "web", snapshot["name"], snapshot["url"], snapshot["resolved_url"], snapshot["text"], snapshot["fetched_at"], snapshot["truncated"]))
        return source_id

    def refresh_web(self, source_id: str):
        source = self.get(source_id)
        if source["kind"] != "web":
            raise ValueError("Choose a web page to refresh.")
        return self.add_web(source["url"])

    @contextmanager
    def _database(self, path: Path):
        if path.is_symlink() or not path.is_file() or path.resolve().parent != self.root.resolve():
            raise ValueError("The database copy is missing or invalid. Add it again.")
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)) as conn:
            conn.execute("PRAGMA query_only=ON")
            conn.execute("PRAGMA trusted_schema=OFF")
            deadline = time.monotonic() + 2
            conn.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
            yield conn

    @staticmethod
    def _schema(conn) -> list[dict]:
        tables = conn.execute("SELECT name,sql FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name LIMIT 31").fetchall()
        result = []
        for name, statement in tables[:30]:
            if not statement or re.match(r"\s*CREATE\s+VIRTUAL\b", statement, re.I):
                continue
            columns = [{"name": row[1], "type": row[2]} for row in conn.execute(f"PRAGMA table_info({identifier(name)})").fetchall()[:32]]
            if columns:
                result.append({"table": name, "columns": columns})
        return result

    def database_schema(self, source_id: str) -> dict:
        source = self.get(source_id)
        if source["kind"] != "database":
            raise ValueError("Choose a connected database.")
        with self._database(self.root / f"{source_id}.sqlite") as conn:
            return {"name": source["name"], "tables": self._schema(conn), "limits": "Up to 30 ordinary tables and 32 columns per table."}

    @staticmethod
    def _authorize(action, arg1, arg2, _database, _trigger):
        if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_RECURSIVE):
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in {
            "count", "sum", "avg", "min", "max", "total", "abs", "round", "lower", "upper", "length",
            "coalesce", "ifnull", "nullif", "like", "glob", "substr", "substring", "trim", "date", "datetime", "strftime",
        }:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    def database_query(self, source_id: str, sql: str, parameters: list | None = None, limit=50) -> dict:
        source = self.get(source_id)
        if source["kind"] != "database" or not source["enabled"]:
            raise ValueError("Choose an enabled database source.")
        sql = str(sql).strip()
        if len(sql) > 5000 or not re.match(r"^(SELECT|WITH)\b", sql, re.I):
            raise ValueError("Only a single read-only SELECT or WITH query is allowed.")
        limit = max(1, min(int(limit), 50))
        with self._database(self.root / f"{source_id}.sqlite") as conn:
            # Authorize ordinary tables only; virtual tables and views may run
            # hidden queries and are outside this connector's scope.
            allowed = {table["table"] for table in self._schema(conn)}
            def authorize(action, arg1, arg2, database, trigger):
                if action == sqlite3.SQLITE_READ and database is not None and arg1 not in allowed:
                    return sqlite3.SQLITE_DENY
                return self._authorize(action, arg1, arg2, database, trigger)
            conn.set_authorizer(authorize)
            try:
                cursor = conn.execute(sql, parameters or [])
                columns = [item[0] for item in cursor.description or []]
                if len(columns) > 32:
                    raise ValueError("Choose up to 32 result columns.")
                rows = cursor.fetchmany(limit + 1)
            except sqlite3.Error as exc:
                raise ValueError(f"The read-only query could not run: {exc}") from exc
        def cell(value):
            if isinstance(value, bytes):
                return f"[binary value: {len(value)} bytes]"
            return value[:2000] if isinstance(value, str) else value
        clipped_cells = any(isinstance(value, str) and len(value) > 2000 for row in rows[:limit] for value in row)
        return {"source_id": source_id, "name": source["name"], "sql": sql, "columns": columns,
                "parameters": parameters or [],
                "rows": [[cell(value) for value in row] for row in rows[:limit]], "truncated": len(rows) > limit or clipped_cells,
                "queried_at": datetime.now(timezone.utc).isoformat()}

    def database_aggregate(self, source_id: str, table: str, aggregate="count", column="", filters=None) -> dict:
        """Execute a schema-validated aggregate with bound scalar conditions.

        The model selects a table, aggregate and conditions; this method builds
        SQL from those typed choices. The ordinary read-only query tool remains
        the sole executor and returns the actual SQL/parameters/result receipt.
        """
        source = self.get(source_id)
        if source["kind"] != "database" or not source["enabled"]:
            raise ValueError("Choose an enabled database source.")
        if not isinstance(aggregate, str) or aggregate not in {"count", "sum", "avg", "min", "max"}:
            raise ValueError("Choose count, sum, avg, min, or max as the aggregate.")
        if not isinstance(table, str) or not table or len(table) > 256:
            raise ValueError("Choose an exact ordinary table name of at most 256 characters.")
        if not isinstance(column, str) or len(column) > 256:
            raise ValueError("Choose an exact column name of at most 256 characters.")
        schema = self.database_schema(source_id)
        selected = next((entry for entry in schema["tables"] if entry["table"] == table), None)
        if selected is None:
            raise ValueError("Choose an ordinary table listed in this database's schema.")
        columns = {entry["name"] for entry in selected["columns"]}
        if column and column not in columns:
            raise ValueError("Choose an aggregate column listed in the selected table's schema.")
        if aggregate != "count" and not column:
            raise ValueError("A column is required for sum, avg, min, and max.")
        if filters is None:
            filters = []
        if not isinstance(filters, list) or len(filters) > 8:
            raise ValueError("Provide a list of up to eight filter conditions.")
        conditions, parameters = [], []
        operators = {"=", "!=", ">", ">=", "<", "<=", "LIKE", "IS", "IS NOT"}
        for condition in filters:
            if not isinstance(condition, dict) or set(condition) != {"column", "operator", "value"}:
                raise ValueError("Each filter needs exactly column, operator, and value.")
            name, operator, value = condition["column"], condition["operator"], condition["value"]
            if not isinstance(name, str) or name not in columns:
                raise ValueError("Choose filter columns listed in the selected table's schema.")
            if not isinstance(operator, str) or operator not in operators:
                raise ValueError("Choose a supported filter operator: =, !=, >, >=, <, <=, LIKE, IS, or IS NOT.")
            if value is not None and type(value) not in {str, int, float, bool}:
                raise ValueError("Filter values must be JSON scalar values.")
            if isinstance(value, str) and len(value) > 1000:
                raise ValueError("Filter strings must contain at most 1,000 characters.")
            if type(value) is float and not math.isfinite(value):
                raise ValueError("Filter numbers must be finite.")
            if type(value) is int and not -(2 ** 63) <= value < 2 ** 63:
                raise ValueError("Integer filter values must fit SQLite's signed 64-bit range.")
            conditions.append(f"{identifier(name)} {operator} ?")
            parameters.append(value)
        expression = identifier(column) if column else "*"
        sql = f"SELECT {aggregate.upper()}({expression}) AS {identifier(aggregate)} FROM {identifier(table)}"
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        return self.database_query(source_id, sql, parameters, limit=1)

    @staticmethod
    def _row_sources(result: dict, table: str) -> list[dict]:
        sources = []
        for number, row in enumerate(result["rows"], 1):
            content = "; ".join(f"{column} = {value}" for column, value in zip(result["columns"], row))
            sources.append({"id": f"{result['source_id']}:{table}:{number}", "source_type": "database",
                            "filename": f"{result['name']} · {table}", "section": table,
                            "content": content, "excerpt": content, "source_id": result["source_id"],
                            "sql": result["sql"], "queried_at": result["queried_at"], "truncated": result["truncated"]})
            sources[-1]["parameters"] = result["parameters"]
        return sources

    def search_databases(self, question: str, source_id="", limit=5) -> dict:
        candidates, warnings = [], []
        terms = search_terms(question)
        deadline = time.monotonic() + 8
        if not terms and not re.search(r"\b(?:database|databases|tables?|schema|columns?|sqlite)\b", question, re.I):
            return {"sources": [], "warnings": []}
        for source in self.list("database", enabled_only=True):
            if source_id and source["id"] != source_id:
                continue
            try:
                schema = self.database_schema(source["id"])
                for table in schema["tables"]:
                    if time.monotonic() > deadline:
                        warnings.append("Database search reached its time budget. Disable unused sources or use a focused SQL query.")
                        candidates.sort(key=lambda source: source.get("score", 0), reverse=True)
                        return {"sources": candidates[:max(1, min(int(limit), 8))], "warnings": warnings}
                    name = table["table"]
                    table_terms = set(_tokens(name.replace("_", " ")))
                    if re.search(r"\b(how many|count|number of)\b", question, re.I) and terms <= table_terms | {"count", "number"} and (terms & table_terms or len(schema["tables"]) == 1):
                        sql = f"SELECT COUNT(*) AS {identifier(name + '_count')} FROM {identifier(name)}"
                        rows = self._row_sources(self.database_query(source["id"], sql), name)
                        for row in rows:
                            row.update(score=1.0, lexical_score=1.0)
                        candidates.extend(rows)
                        continue
                    columns = [column["name"] for column in table["columns"]]
                    if not terms:
                        text = f"Table {name}. Columns: " + ", ".join(f"{column['name']} ({column['type'] or 'untyped'})" for column in table["columns"])
                        candidates.append({"id": f"{source['id']}:{name}:schema", "filename": f"{source['name']} · {name}",
                                           "source_type": "database", "section": "Table structure", "content": text, "excerpt": text,
                                           "source_id": source["id"], "score": 1.0, "lexical_score": 1.0})
                        continue
                    filters, parameters = [], []
                    # SQL syntax comes from fixed templates, never model output.
                    for term in sorted(terms)[:8]:
                        for column in columns:
                            filters.append(f"CAST({identifier(column)} AS TEXT) LIKE ? ESCAPE '\\'")
                            parameters.append("%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")
                    sql = f"SELECT {', '.join(map(identifier, columns))} FROM {identifier(name)}"
                    # Table-name questions can inspect a bounded set of rows.
                    if not terms <= table_terms:
                        sql += " WHERE " + " OR ".join(filters)
                    sql += " LIMIT 50"
                    result = self.database_query(source["id"], sql, parameters if " WHERE " in sql else [])
                    rows = self._row_sources(result, name)
                    # Include table names in lexical ranking, not in returned facts.
                    candidates.extend(rank_sources(question, [{**row, "section": name + " " + source["name"]} for row in rows], limit))
            except (ValueError, sqlite3.Error) as exc:
                warnings.append(f"{source['name']}: {exc}")
        candidates.sort(key=lambda source: source.get("score", 0), reverse=True)
        return {"sources": candidates[:max(1, min(int(limit), 8))], "warnings": warnings}

    def search_web(self, question: str, source_id="", limit=5, *, source_ids=None) -> dict:
        sources = []
        if source_ids is not None and (not isinstance(source_ids, (list, tuple, set, frozenset))
                                       or any(not isinstance(value, str) for value in source_ids)):
            raise ValueError("Web source scope must contain exact source IDs.")
        scope = set(source_ids) if source_ids is not None else None
        selected = [source for source in self.list("web", enabled_only=True)
                    if (not source_id or source["id"] == source_id) and (scope is None or source["id"] in scope)]
        for source in selected[:20]:
            snapshot = self.get(source["id"])
            paragraphs = re.split(r"\n\s*\n", snapshot["content"] or "")
            blocks, current = [], ""
            for paragraph in paragraphs:
                # Bound long single-line pages too.
                for offset in range(0, len(paragraph), 1400):
                    part = paragraph[offset:offset + 1400].strip()
                    if current and len(current) + len(part) > 1600:
                        blocks.append(current)
                        current = ""
                    current = (current + "\n\n" + part).strip()
            if current:
                blocks.append(current)
            for i, content in enumerate(blocks):
                sources.append({"id": f"{source['id']}:{i}", "source_type": "web", "source_id": source["id"],
                                "filename": source["name"], "section": source["name"], "content": content, "excerpt": content,
                                "url": source["resolved_url"] or source["url"], "fetched_at": source["fetched_at"], "truncated": source["truncated"]})
        warnings = ["Searched the first 20 enabled web pages. Disable unused pages to focus this search."] if len(selected) > 20 else []
        ranked = rank_sources(question, sources, limit, body_phrase_tiebreak=True)
        mode = "lexical"
        if not ranked and sources and scope is not None:
            # A named page is already identified by the trusted user scope. Read
            # its bounded snapshot when query words differ (e.g. English query,
            # Arabic page), and let the evaluator assess the actual contents.
            # A model-proposed source_id alone cannot enable this fallback.
            # Do not invent a relevance score or fall back to other websites.
            ranked = sources[:max(1, min(int(limit), 8))]
            mode = "scoped_snapshot"
        return {"sources": [{**source, "retrieval_mode": mode} for source in ranked],
                "warnings": warnings, "retrieval_mode": mode}


def example_database() -> bytes:
    """Small, explicitly labelled demo. It is added only when the user chooses it."""
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, category TEXT, stock INTEGER, price_usd REAL)")
        conn.executemany("INSERT INTO products VALUES(?,?,?,?,?)", [
            (1, "SmartHome Hub", "Hub", 24, 129.0), (2, "Motion Sensor", "Accessories", 58, 29.0),
            (3, "Smart Plug", "Accessories", 37, 19.0),
        ])
        conn.commit()
        return conn.serialize()
