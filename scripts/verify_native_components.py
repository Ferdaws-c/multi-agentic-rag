"""Real cached-model ingestion, semantic retrieval, SQLite and MCP smoke check.

Uses disposable synthetic files. No model response is mocked; only workspace
paths are redirected so the user's documents and index remain untouched.
"""
import argparse
import asyncio
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import platform
import sys
import tempfile
import traceback
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from docx import Document
from mcp import Client, StdioServerParameters
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
import ingest
import rag_core
from sdk_utils import init_sdk, select_model, MemoryMonitor
from source_connections import SourceStore, example_database
from space_mcp import build_server


def write_fixtures(folder):
    text = "SmartHome Hub hardware has a 3-year warranty from purchase."
    (folder / "manual.txt").write_text(text, encoding="utf-8")
    (folder / "guide.md").write_text("# Hardware warranty\n" + text, encoding="utf-8")
    (folder / "inventory.csv").write_text("product,warranty_years\nSmartHome Hub,3\n", encoding="utf-8")
    (folder / "records.json").write_text(json.dumps({"product": "SmartHome Hub", "warranty_years": 3}), encoding="utf-8")
    document = Document()
    document.add_heading("Hardware warranty", level=1)
    document.add_paragraph(text)
    document.save(folder / "manual.docx")
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({
        NameObject("/F1"): DictionaryObject({NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})})})
    stream = DecodedStreamObject()
    stream.set_data(("BT /F1 12 Tf 40 740 Td (" + text + ") Tj ET").encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    with (folder / "manual.pdf").open("wb") as handle:
        writer.write(handle)


async def protocol_checks(workspace, store, embedding, source_id):
    async with Client(build_server(store, embedding_client=embedding)) as client:
        tools = {tool.name for tool in (await client.list_tools()).tools}
        assert {"document_search", "database_query", "list_sources"} <= tools
        document = await client.call_tool("document_search", {
            "query": "SmartHome Hub hardware warranty duration", "document_filter": ["manual.txt"]})
        assert not document.is_error
        payload = document.structured_content
        assert payload["retrieval_mode"] == "hybrid", payload
        assert any("3-year" in item["content"] for item in payload["sources"])
        count = await client.call_tool("database_query", {"source_id": source_id,
            "sql": "SELECT COUNT(*) AS count FROM products WHERE stock > ?", "parameters": [30]})
        assert not count.is_error and count.structured_content["rows"] == [[2]]
        denied = await client.call_tool("database_query", {"source_id": source_id, "sql": "DROP TABLE products"})
        assert denied.is_error
    server = StdioServerParameters(command=sys.executable,
        args=[str(ROOT / "space_mcp.py"), "--workspace", str(workspace)])
    async with Client(server, read_timeout_seconds=30) as client:
        catalog = await client.call_tool("list_sources", {})
        assert "manual.pdf" in catalog.structured_content["documents"]
        count = await client.call_tool("database_query", {"source_id": source_id,
            "sql": "SELECT COUNT(*) AS count FROM products"})
        assert not count.is_error and count.structured_content["rows"] == [[3]]
    return {"semantic_retrieval": "hybrid using real query embeddings",
            "filtered_count": 2, "write_denied": True, "external_stdio_count": 3}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("scratch/native-components.json"))
    args = parser.parse_args()
    report = {"platform": platform.platform(), "python": platform.python_version(),
              "model_responses_mocked": False, "user_data_modified": False,
              "implementation_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                  for name in ("ingest.py", "rag_core.py", "sdk_utils.py", "embedding_index.py", "space_mcp.py", "source_connections.py")}}
    model = None
    try:
        manager = init_sdk()
        model = select_model(manager, rag_core.EMBEDDING_MODEL)
        report["embedding_model_id"] = str(model.id)
        if not model.is_cached:
            raise RuntimeError("Cache the selected embedding model through ingestion/app first; this check never downloads models.")
        model.load()
        embedding = model.get_embedding_client()
        with tempfile.TemporaryDirectory(prefix="space-native-components-") as directory, ExitStack() as stack:
            workspace = Path(directory)
            sources = workspace / "source_documents"
            sources.mkdir()
            write_fixtures(sources)
            index = workspace / "knowledge_base.db"
            for module, attribute, value in ((ingest, "DOCUMENTS_DIR", sources),
                                              (ingest, "DB_FILE", index), (rag_core, "DB_FILE", index)):
                stack.enter_context(patch.object(module, attribute, value))
            result = ingest.run_ingestion(embedding)
            assert result["status"] == "ok", result
            expected = {"manual.txt", "guide.md", "inventory.csv", "records.json", "manual.docx", "manual.pdf"}
            assert {item["filename"] for item in result["files"]} == expected
            for name in expected:
                rows = rag_core._read_rows(name)
                assert rows and "warranty" in " ".join(row["content"].lower() for row in rows), name
            assert rag_core._read_rows("manual.pdf")[0]["page"] == 1
            store = SourceStore(workspace / "connected_sources")
            original = example_database()
            source_id = store.add_database("synthetic.sqlite", original)
            copied = store.root / f"{source_id}.sqlite"
            before = hashlib.sha256(copied.read_bytes()).hexdigest()
            report["protocol"] = asyncio.run(protocol_checks(workspace, store, embedding, source_id))
            assert hashlib.sha256(copied.read_bytes()).hexdigest() == before
            report["formats"] = sorted(expected)
            report["ingestion"] = {"status": result["status"], "files": len(result["files"]), "chunks": result["total"]}
            report["database_unchanged"] = True
        report["status"] = "Pass"
        code = 0
    except Exception as exc:
        traceback.print_exc()
        report.update(status="Fail", error=f"{type(exc).__name__}: {exc}")
        code = 1
    finally:
        MemoryMonitor.stop()
        if model is not None and model.is_loaded:
            model.unload()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
