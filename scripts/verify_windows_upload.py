"""Actual Streamlit upload object, native CPU fallback and safe legacy migration.

This tests Space's chat-attachment handler, not a browser file picker. Models
and tool responses are real. Only workspace paths use temporary redirection.
"""
import argparse
from contextlib import ExitStack, closing
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import platform
import sqlite3
import sys
import tempfile
import traceback
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from docx import Document
from streamlit.runtime.uploaded_file_manager import UploadedFile, UploadedFileRec
from streamlit.proto.Common_pb2 import FileURLs
import chat_uploads
import ingest
import rag_core
from embedding_index import index_state
from sdk_utils import init_sdk, load_model, MemoryMonitor, unload_all_models


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('scratch/windows-upload.json'))
    args = parser.parse_args()
    report = {'platform': platform.platform(), 'python': platform.python_version(),
              'requested_device': os.environ.get('RAG_MODEL_DEVICE', 'auto'),
              'scope': 'Actual Streamlit UploadedFile + Space attachment handler; not a completed browser upload.',
              'model_responses_mocked': False, 'user_data_modified': False,
              'source_sha256_lf': {name: hashlib.sha256((ROOT / name).read_text(encoding='utf-8').replace('\r\n','\n').encode()).hexdigest()
                  for name in ['sdk_utils.py', 'ingest.py', 'rag_core.py', 'embedding_index.py', 'chat_uploads.py', 'space_mcp.py']}}
    try:
        manager = init_sdk()
        report['providers'] = [vars(ep) for ep in manager.discover_eps()]
        model = load_model(manager, ingest.EMBEDDING_MODEL, 'embedding model')
        report['embedding_model_id'] = model.id
        embedding = model.get_embedding_client()
        with tempfile.TemporaryDirectory(prefix='space Windows upload ') as folder, ExitStack() as stack:
            workspace = Path(folder)
            sources = workspace / 'source_documents'
            sources.mkdir()
            db = workspace / 'knowledge_base.db'
            for module, key, value in [(ingest, 'DOCUMENTS_DIR', sources), (ingest, 'DB_FILE', db), (rag_core, 'DB_FILE', db)]:
                stack.enter_context(patch.object(module, key, value))
            original = sources / 'original.txt'
            original.write_text('The hardware warranty lasts three years from purchase.', encoding='utf-8')
            original_hash = hashlib.sha256(original.read_bytes()).hexdigest()
            result = ingest.run_ingestion(embedding)
            assert result['status'] == 'ok', result
            # A pre-fix derived index has no identity marker. Preserve its sources.
            with closing(sqlite3.connect(db)) as connection, connection:
                connection.execute('DROP TABLE embedding_index_metadata')
            document = Document()
            document.add_heading('Windows Upload Verification', 1)
            document.add_paragraph('The synthetic project code is MAPLE-27. The return policy lasts 30 days.')
            contents = BytesIO()
            document.save(contents)
            data = contents.getvalue()
            record = UploadedFileRec('synthetic-upload', 'Windows_upload_check.docx',
                'application/vnd.openxmlformats-officedocument.wordprocessingml.document', data)
            upload = UploadedFile(record, FileURLs())
            names = chat_uploads.index_attachments([upload], lambda: embedding)
            assert names == ['Windows_upload_check.docx']
            metadata, files = index_state(db)
            assert metadata['model_id'] == embedding.model_id
            assert files == {'Windows_upload_check.docx', 'original.txt'}
            assert hashlib.sha256(original.read_bytes()).hexdigest() == original_hash
            assert (sources / names[0]).read_bytes() == data
            found = rag_core.get_top_chunks('synthetic project code', embedding,
                                            document_filter=names, allow_overview=False)
            assert any('MAPLE-27' in item['content'] for item in found), found
            report.update(status='Pass', upload_names=names, indexed_files=sorted(files),
                          index_metadata=metadata, original_source_preserved=True,
                          upload_bytes_preserved=True, semantic_query_found='MAPLE-27', legacy_index_rebuilt=True)
    except Exception as exc:
        traceback.print_exc()
        report.update(status='Fail', error=f'{type(exc).__name__}: {exc}')
    finally:
        MemoryMonitor.stop()
        unload_all_models()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
    return 0 if report['status'] == 'Pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
