"""Real-model library upload, unchanged-file reuse and rename on disposable sources.

Only workspace paths are redirected. Embeddings and semantic retrieval use the
actual SDK. This component check is separate from browser and mocked CI checks.
"""
import argparse
from contextlib import ExitStack
from io import BytesIO
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
import time
import traceback
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from docx import Document
from streamlit.runtime.uploaded_file_manager import UploadedFile, UploadedFileRec
from streamlit.proto.Common_pb2 import FileURLs
import ingest
import library_files
import rag_core
from embedding_index import index_state
from sdk_utils import init_sdk, load_model, unload_all_models


class CountingClient:
    """Forward exact model identity and count actual embedding calls."""
    def __init__(self, client):
        self.client = client
        self.model_id = client.model_id
        self.calls = 0

    def generate_embeddings(self, *args, **kwargs):
        self.calls += 1
        return self.client.generate_embeddings(*args, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = dict(platform=platform.platform(), python=platform.python_version(),
                  requested_device=os.environ.get('RAG_MODEL_DEVICE', 'auto'),
                  model_responses_mocked=False, user_data_modified=False)
    manager = None
    try:
        manager = init_sdk()
        model = load_model(manager, ingest.EMBEDDING_MODEL, 'embedding model')
        client = CountingClient(model.get_embedding_client())
        report['embedding_model_id'] = model.id
        with tempfile.TemporaryDirectory(prefix='Space workflow check ') as folder, ExitStack() as stack:
            workspace = Path(folder)
            sources = workspace / 'source_documents'
            db = workspace / 'knowledge_base.db'
            for module, key, value in [(ingest, 'DOCUMENTS_DIR', sources), (ingest, 'DB_FILE', db), (rag_core, 'DB_FILE', db)]:
                stack.enter_context(patch.object(module, key, value))
            document = Document()
            document.add_heading('Synthetic library upload', 1)
            document.add_paragraph('The product warranty lasts three years. The project code is MAPLE-27.')
            buffer = BytesIO()
            document.save(buffer)
            data = buffer.getvalue()
            upload = UploadedFile(UploadedFileRec('synthetic', 'library-check.docx',
                'application/vnd.openxmlformats-officedocument.wordprocessingml.document', data), FileURLs())
            started = time.perf_counter()
            first = library_files.save_upload(upload, lambda: client)
            report['initial_upload_seconds'] = time.perf_counter() - started
            assert first['status'] == 'ok', first
            calls = client.calls
            path = sources / upload.name
            mtime = path.stat().st_mtime_ns
            index_hash = hashlib.sha256(db.read_bytes()).hexdigest()
            again = library_files.save_upload(upload, lambda: client)
            assert again['status'] == 'ok', again
            assert client.calls == calls
            assert path.stat().st_mtime_ns == mtime
            assert hashlib.sha256(db.read_bytes()).hexdigest() == index_hash
            renamed = library_files.rename_file(upload.name, 'Library guide.docx')
            metadata, files = index_state(db)
            assert files == {renamed}
            assert metadata['model_id'] == client.model_id
            assert (sources / renamed).read_bytes() == data and not path.exists()
            found = rag_core.get_top_chunks('What is the project code?', client,
                                            document_filter=[renamed], allow_overview=False)
            assert any('MAPLE-27' in item['content'] for item in found), found
            report.update(status='Pass', first_embedding_calls=calls,
                unchanged_reupload_embedding_calls=0, unchanged_source_mtime=True,
                unchanged_index_bytes=True, renamed=renamed, source_bytes_preserved=True,
                index_metadata=metadata, semantic_query_found='MAPLE-27')
    except Exception as exc:
        traceback.print_exc()
        report.update(status='Fail', error=f'{type(exc).__name__}: {exc}')
    finally:
        unload_all_models()
        if manager is not None:
            manager.close()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
    return 0 if report['status'] == 'Pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
