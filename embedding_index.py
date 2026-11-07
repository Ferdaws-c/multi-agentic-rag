"""Embedding identity for the derived SQLite index; source documents stay separate.

Different CPU/GPU variants can differ in quantization and output coordinates.
The same alias and vector length alone are not proof of interchangeable vectors.
"""
import json
from pathlib import Path
import sqlite3
from contextlib import closing

EMBEDDING_MODEL = "qwen3-embedding-0.6b"
INDEX_FORMAT = 1
CHUNKER = "sections-1200-160-v1"


class IndexCompatibilityError(ValueError):
    """A semantic query would mix unknown or incompatible embedding spaces."""


def client_model_id(client):
    value = getattr(client, "model_id", None)
    return value if isinstance(value, str) and value else None


def read_metadata(connection):
    table = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='embedding_index_metadata'").fetchone()
    if not table:
        return None
    row = connection.execute("SELECT payload FROM embedding_index_metadata WHERE id=1").fetchone()
    try:
        value = json.loads(row[0]) if row else None
        return value if isinstance(value, dict) else None
    except (ValueError, TypeError):
        return None


def write_metadata(connection, client, dimensions):
    connection.execute("CREATE TABLE IF NOT EXISTS embedding_index_metadata "
                       "(id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)")
    payload = {"format": INDEX_FORMAT, "model_id": client_model_id(client),
               "dimensions": dimensions, "chunker": CHUNKER}
    connection.execute("INSERT OR REPLACE INTO embedding_index_metadata(id,payload) VALUES(1,?)",
                       (json.dumps(payload),))


def identity_matches(metadata, client):
    identity = client_model_id(client)
    if identity is None:
        # Unidentified test/custom clients never gain access to a known model's index.
        return not metadata or metadata.get("model_id") is None
    return bool(metadata and metadata.get("model_id") == identity
                and metadata.get("format") == INDEX_FORMAT and metadata.get("chunker") == CHUNKER)


def index_state(path):
    if not Path(path).is_file():
        return None, set()
    with closing(sqlite3.connect(path, timeout=30)) as connection:
        exists = connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='documents'").fetchone()
        names = {row[0] for row in connection.execute("SELECT DISTINCT filename FROM documents")} if exists else set()
        return read_metadata(connection), names


def validate_query_metadata(metadata, client, dimensions=None):
    """Validate metadata read in the same SQLite snapshot as the passage rows."""
    if not identity_matches(metadata, client) or (metadata and dimensions is not None
                                                 and metadata.get("dimensions") != dimensions):
        raise IndexCompatibilityError(
            "The search index uses a different or unknown embedding variant. "
            "In Library, choose Refresh index to rebuild it with the current model. "
            "Keep the original source documents; they are not deleted by a rebuild.")
