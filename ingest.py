"""Read local documents and atomically build their searchable embeddings.

The public functions are shared by the Streamlit library and the CLI. A rebuild
only replaces the existing index after every selected file has been read and
embedded successfully. PDFs retain their original one-based page numbers.
"""
from __future__ import annotations

from contextlib import closing
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import threading
from functools import lru_cache

from sdk_utils import init_sdk, load_model, UNIFIED_APP_NAME, ModelSetupError
from embedding_index import EMBEDDING_MODEL, index_state, identity_matches, read_metadata, write_metadata, client_model_id

BASE_DIR = Path(__file__).parent
DOCUMENTS_DIR = BASE_DIR / "source_documents"
DB_FILE = BASE_DIR / "knowledge_base.db"
SUPPORTED_EXTENSIONS = {".txt", ".pdf", ".docx", ".md", ".csv", ".json"}
CHUNK_CHARS = 1200
OVERLAP_CHARS = 160
_INGESTION_LOCK = threading.RLock()


class DocumentReadError(ValueError):
    """A file could not provide usable searchable text."""


def _filename(value: str) -> str:
    name = str(value)
    if not name or name in {".", ".."} or Path(name).name != name or "/" in name or "\\" in name:
        raise ValueError("Use a document filename without folders.")
    if Path(name).suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError("Supported document types are TXT, PDF, DOCX, Markdown, CSV, and JSON.")
    return name


def document_hash(filepath: Path) -> str:
    filepath = Path(filepath)
    if filepath.is_symlink():
        raise DocumentReadError(f"{filepath.name}: symbolic links cannot be indexed. Upload the original document.")
    digest = hashlib.sha256()
    # O_NOFOLLOW also protects the hash read if a source is replaced by a link.
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(filepath, flags)
    with os.fdopen(descriptor, "rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_txt(filepath: Path) -> str:
    try:
        return Path(filepath).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DocumentReadError(f"{Path(filepath).name}: save this text file as UTF-8 and upload it again.") from exc


def _pdf_pages(filepath: Path) -> tuple[list[dict], list[str], int]:
    import pypdf

    try:
        reader = pypdf.PdfReader(str(filepath))
        if reader.is_encrypted and not reader.decrypt(""):
            raise DocumentReadError(f"{filepath.name}: this PDF is password protected. Upload an unlocked copy.")
        pages, empty_pages = [], []
        for number, page in enumerate(reader.pages, 1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append({"text": text, "page": number})
            else:
                empty_pages.append(number)
        if not pages:
            raise DocumentReadError(
                f"{filepath.name}: no readable text was found. This may be a scanned PDF; "
                "run OCR (text recognition) and upload the searchable PDF again."
            )
        warnings = []
        if empty_pages:
            numbers = ", ".join(str(n) for n in empty_pages[:12])
            if len(empty_pages) > 12:
                numbers += ", …"
            warnings.append(f"{filepath.name}: pages {numbers} contain no readable text and were skipped. Scanned pages need OCR.")
        return pages, warnings, len(reader.pages)
    except DocumentReadError:
        raise
    except Exception as exc:
        raise DocumentReadError(f"{filepath.name}: the PDF could not be read ({exc}).") from exc


def read_pdf(filepath: Path) -> str:
    pages, _, _ = _pdf_pages(Path(filepath))
    return "\n\n".join(page["text"] for page in pages)


def read_docx(filepath: Path) -> str:
    from docx import Document
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    try:
        document = Document(str(filepath))
        blocks = []
        for element in document.element.body:
            # Match full XML names; suffix matching can misidentify other tags.
            if element.tag == qn("w:p"):
                text = Paragraph(element, document).text.strip()
                if text:
                    blocks.append(text)
            elif element.tag == qn("w:tbl"):
                for row in Table(element, document).rows:
                    values, seen_cells = [], set()
                    for cell in row.cells:
                        # Merged cells can appear repeatedly in row.cells.
                        if cell._tc in seen_cells:
                            continue
                        seen_cells.add(cell._tc)
                        text = cell.text.strip()
                        if text:
                            values.append(text)
                    if values:
                        blocks.append(" | ".join(values))
        return "\n\n".join(blocks)
    except Exception as exc:
        raise DocumentReadError(f"{Path(filepath).name}: the Word document could not be read ({exc}).") from exc


def read_document(filepath: Path) -> str:
    filepath = Path(filepath)
    readers = {".txt": read_txt, ".md": read_txt, ".pdf": read_pdf, ".docx": read_docx,
               ".csv": read_csv, ".json": read_json}
    if filepath.suffix.lower() not in readers:
        raise DocumentReadError(f"{filepath.name}: unsupported document type. Use TXT, PDF, DOCX, Markdown, CSV, or JSON.")
    if filepath.is_symlink():
        raise DocumentReadError(f"{filepath.name}: symbolic links cannot be read. Upload the original document.")
    if not filepath.is_file():
        raise FileNotFoundError(f"Document not found: {filepath.name}")
    text = readers[filepath.suffix.lower()](filepath)
    if not text.strip():
        raise DocumentReadError(f"{filepath.name}: the document contains no readable text.")
    return text


def read_csv(filepath: Path) -> str:
    """Keep each row's values associated with its column headings."""
    try:
        with Path(filepath).open(encoding="utf-8-sig", newline="") as source:
            rows = csv.reader(source)
            headers = next(rows, [])
            if not headers or len(headers) > 100:
                raise DocumentReadError(f"{filepath.name}: CSV needs a header row with up to 100 columns.")
            blocks = []
            for number, row in enumerate(rows, 1):
                if len(row) != len(headers):
                    raise DocumentReadError(f"{filepath.name}: CSV row {number} has a different number of columns than its header.")
                blocks.append(f"Row {number}: " + "; ".join(f"{heading or 'Column ' + str(i)} = {value}" for i, (heading, value) in enumerate(zip(headers, row), 1)))
            return "\n\n".join(blocks)
    except (csv.Error, UnicodeError) as exc:
        raise DocumentReadError(f"{filepath.name}: use a valid UTF-8 CSV with column headings.") from exc


def read_json(filepath: Path) -> str:
    try:
        data = json.loads(read_txt(filepath))
        # Separate top-level records, retaining keys and original values. This is
        # evidence retrieval, not automatic spreadsheet-style computation.
        records = data if isinstance(data, list) else [data]
        return "\n\n".join(json.dumps(record, ensure_ascii=False, indent=2) for record in records)
    except (ValueError, RecursionError) as exc:
        raise DocumentReadError(f"{filepath.name}: this JSON could not be read. Check its formatting.") from exc


def init_database(conn: sqlite3.Connection) -> None:
    """Create or migrate the existing index without deleting its contents."""
    already_in_transaction = conn.in_transaction
    conn.execute("""CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT NOT NULL,
        content TEXT NOT NULL,
        embedding TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        page INTEGER,
        section TEXT,
        chunk_index INTEGER,
        file_hash TEXT
    )""")
    columns = {row[1] for row in conn.execute("PRAGMA table_info(documents)")}
    for name, kind in (("page", "INTEGER"), ("section", "TEXT"), ("chunk_index", "INTEGER"), ("file_hash", "TEXT")):
        if name not in columns:
            conn.execute(f"ALTER TABLE documents ADD COLUMN {name} {kind}")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_documents_filename ON documents(filename)")
    if not already_in_transaction:
        conn.commit()


def _clear_retrieval_cache() -> None:
    try:
        from rag_core import get_top_chunks
        clear = getattr(get_top_chunks, "clear", None)
        if clear:
            clear()
    except (ImportError, AttributeError):
        pass


def remove_document_from_db(conn: sqlite3.Connection, filename: str) -> None:
    filename = _filename(filename)
    with conn:
        conn.execute("DELETE FROM documents WHERE filename = ?", (filename,))
    _clear_retrieval_cache()


def rename_document(old_name: str, new_name: str) -> dict:
    """Rename index metadata; the caller owns renaming the source file."""
    try:
        old_name, new_name = _filename(old_name), _filename(new_name)
        if Path(old_name).suffix.lower() != Path(new_name).suffix.lower():
            raise ValueError("Keep the original document extension when renaming a file.")
        with _INGESTION_LOCK, closing(sqlite3.connect(DB_FILE, timeout=30)) as conn:
            init_database(conn)
            if old_name != new_name and conn.execute("SELECT 1 FROM documents WHERE filename = ? LIMIT 1", (new_name,)).fetchone():
                raise ValueError("A document with that name is already indexed.")
            with conn:
                cursor = conn.execute("UPDATE documents SET filename = ? WHERE filename = ?", (new_name, old_name))
            total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        _clear_retrieval_cache()
        return {"status": "ok", "total": total, "renamed": cursor.rowcount, "message": "Document renamed."}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def _is_heading(block: str) -> bool:
    return ("\n" not in block and len(block) <= 120 and len(block.split()) <= 16
            and " | " not in block and not block.endswith((".", "!", ";")))


def _sections(text: str, title: str) -> list[tuple[str | None, str]]:
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if text.splitlines()[0].strip() == title:
        text = text.partition("\n")[2].strip()
    if not text:
        return [(None, title)]
    blocks = []
    for raw_block in re.split(r"\n\s*\n", text):
        block = re.sub(r"[ \t]+", " ", raw_block).strip()
        if not block:
            continue
        first, separator, rest = block.partition("\n")
        # Plain text/PDF readers commonly put a heading directly above its body.
        if separator and _is_heading(first.strip()) and rest.strip():
            blocks.extend((first.strip(), rest.strip()))
        else:
            blocks.append(block)
    sections, heading, body = [], None, []
    for block in blocks:
        if _is_heading(block):
            if body:
                sections.append((heading, "\n\n".join(body)))
                body = []
            elif heading:
                # Consecutive standalone lines may be data; preserve the earlier one.
                body.append(heading)
            heading = block
        else:
            body.append(block)
    if body:
        sections.append((heading, "\n\n".join(body)))
    elif heading:
        sections.append((None, heading))
    return sections or [(None, text)]


def _split_long_block(block: str, limit: int) -> list[str]:
    """Prefer sentence boundaries, then words, while retaining every character."""
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"“])", block)
    units = []
    for sentence in sentences:
        if len(sentence) <= limit:
            units.append(sentence)
            continue
        remaining = sentence
        while len(remaining) > limit:
            split_at = remaining.rfind(" ", 0, limit + 1)
            if split_at < limit // 2:
                split_at = limit
            units.append(remaining[:split_at].strip())
            remaining = remaining[split_at:].lstrip()
        if remaining:
            units.append(remaining)
    return units


def _overlap(text: str, limit: int) -> str:
    last_sentence = re.split(r"(?<=[.!?])\s+", text)[-1].strip()
    if len(last_sentence) <= limit:
        return last_sentence
    tail = text[-limit:]
    return tail.partition(" ")[2].strip() if " " in tail else ""


def _chunk_section(text: str, budget: int) -> list[str]:
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]
    units = [part for block in blocks for part in _split_long_block(block, budget)]
    chunks, current = [], ""
    for unit in units:
        candidate = current + ("\n\n" if current else "") + unit
        if len(candidate) <= budget:
            current = candidate
            continue
        if current:
            chunks.append(current)
        overlap = _overlap(current, min(OVERLAP_CHARS, budget // 4))
        current = overlap + "\n\n" + unit if overlap and len(overlap) + 2 + len(unit) <= budget else unit
    if current:
        chunks.append(current)
    return chunks


def _load_documents(documents_dir: Path, target_filename: str | None = None) -> tuple[list[dict], list[dict], list[str]]:
    documents_dir = Path(documents_dir)
    if target_filename:
        paths = [documents_dir / _filename(target_filename)]
    else:
        paths = sorted(p for p in documents_dir.iterdir()
                       if (p.is_file() or p.is_symlink()) and p.suffix.lower() in SUPPORTED_EXTENSIONS)
    if not paths:
        raise FileNotFoundError("No supported documents found. Add a document in Library first.")
    all_chunks, file_info, all_warnings = [], [], []
    for filepath in paths:
        if filepath.is_symlink() or filepath.resolve().parent != documents_dir.resolve():
            raise DocumentReadError(f"{filepath.name}: symbolic links cannot be indexed. Upload the original document.")
        if not filepath.is_file():
            raise FileNotFoundError(f"Document not found: {filepath.name}")
        digest = document_hash(filepath)
        if filepath.suffix.lower() == ".pdf":
            segments, warnings, page_count = _pdf_pages(filepath)
        else:
            segments, warnings, page_count = [{"text": read_document(filepath), "page": None}], [], None
        first_line = segments[0]["text"].strip().splitlines()[0].strip()
        structured = filepath.suffix.lower() in {".csv", ".json"}
        title = first_line if not structured and len(first_line) <= 160 and not first_line.endswith(".") else filepath.stem
        file_chunks = []
        for segment in segments:
            sections = [("Structured records", segment["text"])] if structured else _sections(segment["text"], title)
            for section, body in sections:
                prefix_parts = [title]
                if section and section != title:
                    prefix_parts.append(section)
                prefix = "\n\n".join(prefix_parts)
                budget = max(400, CHUNK_CHARS - len(prefix) - 2)
                for part in _chunk_section(body, budget):
                    content = part if part == title else prefix + "\n\n" + part
                    file_chunks.append({"filename": filepath.name, "content": content,
                                        "page": segment["page"], "section": section,
                                        "chunk_index": len(file_chunks), "file_hash": digest})
        if not file_chunks:
            raise DocumentReadError(f"{filepath.name}: no searchable text could be extracted.")
        all_chunks.extend(file_chunks)
        all_warnings.extend(warnings)
        file_info.append({"filename": filepath.name, "chunks": len(file_chunks),
                          "pages": page_count,
                          "warnings": warnings, "file_hash": digest})
    return all_chunks, file_info, all_warnings


def load_and_chunk_documents(documents_dir: Path, target_filename: str = None) -> list[dict]:
    chunks, files, warnings = _load_documents(documents_dir, target_filename)
    for info in files:
        print(f"  {info['filename']}: {info['chunks']} chunks")
    for warning in warnings:
        print(f"  Warning: {warning}")
    return chunks


def generate_embeddings(chunks: list[dict], embedding_client, batch_size: int = 16, progress_callback=None) -> list[dict]:
    """Validate complete batches before any embedding is written to the index."""
    if batch_size < 1:
        raise ValueError("Embedding batch size must be positive.")
    if not chunks:
        raise ValueError("There is no readable text to index.")
    vectors, dimension = [], None
    for start in range(0, len(chunks), batch_size):
        _memory_ping()
        batch = chunks[start:start + batch_size]
        _report(progress_callback, 0.25 + 0.60 * start / len(chunks), f"Indexing passages {start + 1}–{start + len(batch)} of {len(chunks)}…")
        try:
            response = embedding_client.generate_embeddings([chunk["content"] for chunk in batch])
        except Exception as exc:
            raise ModelSetupError("The local embedding model could not index these documents. "
                                  "Restart Space and check the Windows setup guide. "
                                  "Your previous index has been kept.") from exc
        items = list(response.data)
        if len(items) != len(batch):
            raise ValueError("The embedding model returned an incomplete batch. Your previous index has been kept.")
        indices = [getattr(item, "index", None) for item in items]
        if all(index is not None for index in indices):
            if set(indices) != set(range(len(batch))):
                raise ValueError("The embedding model returned invalid passage indices.")
            items.sort(key=lambda item: item.index)
        for item in items:
            vector = [float(value) for value in item.embedding]
            if not vector or not all(math.isfinite(value) for value in vector) or not any(vector):
                raise ValueError("The embedding model returned an invalid vector. Your previous index has been kept.")
            if dimension is None:
                dimension = len(vector)
            if len(vector) != dimension:
                raise ValueError("The embedding model returned vectors with different dimensions.")
            vectors.append(vector)
    for chunk, vector in zip(chunks, vectors):
        chunk["embedding"] = vector
    _memory_ping()
    return chunks


def _insert_chunks(conn: sqlite3.Connection, chunks: list[dict]) -> None:
    conn.executemany("""INSERT INTO documents
        (filename, content, embedding, page, section, chunk_index, file_hash)
        VALUES (?, ?, ?, ?, ?, ?, ?)""",
        [(c["filename"], c["content"], json.dumps(c["embedding"], allow_nan=False),
          c.get("page"), c.get("section"), c.get("chunk_index"), c.get("file_hash")) for c in chunks])


def insert_chunks(conn: sqlite3.Connection, chunks: list[dict]) -> None:
    init_database(conn)
    with conn:
        _insert_chunks(conn, chunks)
    _clear_retrieval_cache()


def _memory_ping() -> None:
    try:
        from sdk_utils import MemoryMonitor
        MemoryMonitor.ping()
    except (ImportError, AttributeError):
        pass


def _report(callback, progress: float, label: str) -> None:
    if callback:
        try:
            callback(progress, label)
        except Exception:
            # A progress widget must not interrupt an otherwise valid indexing job.
            pass


@lru_cache(maxsize=256)
def _library_file_hash(filename, size, modified_ns, changed_ns):
    """UI-only cache; ingestion always hashes source bytes again before publishing."""
    return document_hash(Path(filename))


def get_library_status() -> list[dict]:
    """Return source-file and index state for the library without loading models."""
    indexed = {}
    if Path(DB_FILE).exists():
        try:
            with closing(sqlite3.connect(DB_FILE, timeout=10)) as conn:
                columns = {row[1] for row in conn.execute("PRAGMA table_info(documents)")}
                if columns:
                    hash_expr = "MAX(file_hash)" if "file_hash" in columns else "NULL"
                    page_expr = "COUNT(DISTINCT page)" if "page" in columns else "0"
                    for name, count, pages, indexed_at, digest in conn.execute(
                        f"SELECT filename, COUNT(*), {page_expr}, MAX(created_at), {hash_expr} FROM documents GROUP BY filename"
                    ):
                        indexed[name] = {"chunks": count, "pages": pages or None, "indexed_at": indexed_at, "file_hash": digest}
        except sqlite3.Error:
            # The library remains usable before the first index is created.
            pass
    sources = {p.name: p for p in Path(DOCUMENTS_DIR).iterdir()
               if not p.is_symlink() and p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS} if Path(DOCUMENTS_DIR).exists() else {}
    result = []
    for name in sorted(set(sources) | set(indexed), key=str.casefold):
        filepath, info = sources.get(name), indexed.get(name, {})
        state = "missing" if filepath is None else "not_indexed"
        size, modified = 0, None
        if filepath:
            stat = filepath.stat()
            size = stat.st_size
            modified = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
            if info:
                digest = _library_file_hash(str(filepath), stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
                state = "changed" if info.get("file_hash") and digest != info["file_hash"] else "indexed"
        result.append({"filename": name, "size_bytes": size, "modified_at": modified,
                       "status": state, "chunks": info.get("chunks", 0), "pages": info.get("pages"),
                       "indexed_at": info.get("indexed_at")})
    return result


def clear_knowledge_base(progress_callback=None) -> dict:
    try:
        _report(progress_callback, 0.1, "Clearing the search index…")
        with _INGESTION_LOCK, closing(sqlite3.connect(DB_FILE, timeout=30)) as conn:
            init_database(conn)
            before = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            with conn:
                conn.execute("DELETE FROM documents")
        _clear_retrieval_cache()
        _report(progress_callback, 1.0, "Search index cleared. Source files are unchanged.")
        return {"status": "ok", "deleted": before, "total": 0, "files": [], "message": "Search index cleared."}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


def run_ingestion(embedding_client, progress_callback=None, target_file=None, is_delete=False) -> dict:
    """Build before replacing, keeping the old index intact on every read/model error."""
    monitor, activity_acquired = None, False
    try:
        from sdk_utils import MemoryMonitor
        monitor = MemoryMonitor
        monitor.set_busy(True)
        activity_acquired = True
        monitor.ping()
    except (ImportError, AttributeError):
        pass
    try:
        with _INGESTION_LOCK:
            if target_file:
                target_file = _filename(target_file)
            if is_delete:
                if not target_file:
                    raise ValueError("Choose a document to remove from the index.")
                with closing(sqlite3.connect(DB_FILE, timeout=30)) as conn:
                    init_database(conn)
                    with conn:
                        deleted = conn.execute("DELETE FROM documents WHERE filename = ?", (target_file,)).rowcount
                    total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
                _clear_retrieval_cache()
                _report(progress_callback, 1.0, "Document removed from the index.")
                return {"status": "ok", "total": total, "deleted": deleted, "files": [], "message": "Document removed from the index."}

            metadata, indexed_names = index_state(DB_FILE)
            rebuild = bool(indexed_names and not identity_matches(metadata, embedding_client))
            if target_file and not rebuild and metadata and client_model_id(embedding_client) and target_file in indexed_names:
                path = Path(DOCUMENTS_DIR) / target_file
                if path.is_file() and not path.is_symlink():
                    with closing(sqlite3.connect(DB_FILE, timeout=30)) as connection:
                        hashes = {row[0] for row in connection.execute(
                            'SELECT DISTINCT file_hash FROM documents WHERE filename=?', (target_file,))}
                        total = connection.execute('SELECT COUNT(*) FROM documents').fetchone()[0]
                    if hashes == {document_hash(path)}:
                        return {'status':'ok', 'total':total, 'files':[{'filename':target_file}],
                                'warnings':[], 'unchanged':True, 'reindexed_all':False,
                                'message':'This document is already indexed with the current embedding variant.'}

            def require_rebuild_sources():
                # Do not silently discard index-only documents during a model migration.
                missing = [name for name in indexed_names if not (Path(DOCUMENTS_DIR) / _filename(name)).is_file()]
                if missing:
                    raise ValueError("The embedding variant changed, but some indexed source documents are missing. "
                                     "Restore their original files before rebuilding. The previous index has been kept.")

            if rebuild:
                require_rebuild_sources()
            effective_target = None if rebuild else target_file
            _report(progress_callback, 0.05, "Rebuilding the complete index for the current embedding variant…"
                    if rebuild else "Reading documents and preserving their sections…")
            chunks, files, warnings = _load_documents(DOCUMENTS_DIR, effective_target)
            chunks = generate_embeddings(chunks, embedding_client, progress_callback=progress_callback)
            dimensions = len(chunks[0]["embedding"])
            if effective_target and indexed_names and metadata and metadata.get("dimensions") != dimensions:
                require_rebuild_sources()
                rebuild, effective_target = True, None
                _report(progress_callback, 0.05, "Embedding dimensions changed; rebuilding the complete index…")
                chunks, files, warnings = _load_documents(DOCUMENTS_DIR, None)
                chunks = generate_embeddings(chunks, embedding_client, progress_callback=progress_callback)
                dimensions = len(chunks[0]["embedding"])
            # Refuse to publish embeddings for a file that changed during the job.
            for info in files:
                path = Path(DOCUMENTS_DIR) / info["filename"]
                if not path.is_file() or document_hash(path) != info["file_hash"]:
                    raise ValueError(f"{info['filename']} changed while indexing. Try again; the previous index is unchanged.")
            _report(progress_callback, 0.92, "Saving the search index…")
            with closing(sqlite3.connect(DB_FILE, timeout=30)) as conn:
                init_database(conn)
                with conn:
                    conn.execute("BEGIN IMMEDIATE")
                    current_names = {row[0] for row in conn.execute("SELECT DISTINCT filename FROM documents")}
                    if read_metadata(conn) != metadata or current_names != indexed_names:
                        raise ValueError("The search index changed in another process while indexing. "
                                         "Try again; the newer index has been kept.")
                    if effective_target:
                        conn.execute("DELETE FROM documents WHERE filename = ?", (effective_target,))
                    else:
                        conn.execute("DELETE FROM documents")
                    _insert_chunks(conn, chunks)
                    write_metadata(conn, embedding_client, dimensions)
                total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            _clear_retrieval_cache()
            _report(progress_callback, 1.0, f"Ready. {len(chunks)} passages indexed.")
            return {"status": "ok", "total": total, "files": files, "warnings": warnings, "reindexed_all": rebuild,
                    "message": f"Indexed {len(files)} document{'s' if len(files) != 1 else ''} into {len(chunks)} passages."}
    except Exception as exc:
        return {"status": "error", "message": str(exc)}
    finally:
        if monitor and activity_acquired:
            # Balance this operation's activity reference, including nested calls.
            monitor.set_busy(False)


def print_report(conn: sqlite3.Connection) -> None:
    total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    print(f"\nIndex ready: {total} passages in {DB_FILE}")
    for filename, count in conn.execute("SELECT filename, COUNT(*) FROM documents GROUP BY filename ORDER BY filename"):
        print(f"  {filename}: {count} passages")


def main() -> None:
    print("Local RAG — indexing local documents")
    try:
        manager = init_sdk(UNIFIED_APP_NAME)
        model = load_model(manager, EMBEDDING_MODEL, "embedding model")
    except ModelSetupError as exc:
        # The CLI, like the UI, should show recovery guidance rather than a native traceback.
        raise SystemExit(str(exc)) from None
    try:
        result = run_ingestion(model.get_embedding_client(), lambda pct, text: print(f"{pct:.0%}  {text}"))
        if result["status"] != "ok":
            raise SystemExit(result["message"])
        for warning in result.get("warnings", []):
            print(f"Warning: {warning}")
        with closing(sqlite3.connect(DB_FILE)) as conn:
            print_report(conn)
    finally:
        model.unload()


if __name__ == "__main__":
    main()
