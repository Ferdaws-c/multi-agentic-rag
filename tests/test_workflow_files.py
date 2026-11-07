"""Actual files/SQLite, synthetic inputs and scripted embeddings; no model downloads."""
from contextlib import ExitStack, closing
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import ingest
import library_files
import source_viewer
import storage_tools
from tests.test_ingest import FakeEmbeddingClient


class LibraryWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        self.root=Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.docs=self.root/'source_documents'
        self.docs.mkdir()
        self.db=self.root/'knowledge_base.db'
        self.stack.enter_context(patch.object(ingest,'DOCUMENTS_DIR',self.docs))
        self.stack.enter_context(patch.object(ingest,'DB_FILE',self.db))
        self.client=FakeEmbeddingClient()
        self.client.model_id='fixture-cpu:1'
        (self.docs/'warranty.txt').write_text('The hardware warranty lasts three years.',encoding='utf-8')
        self.assertEqual(ingest.run_ingestion(self.client)['status'],'ok')

    def upload(self,name,data):
        return SimpleNamespace(name=name,getvalue=lambda:data)

    def test_rename_updates_actual_file_and_index_without_duplicate_extension(self):
        original=(self.docs/'warranty.txt').read_bytes()
        name=library_files.rename_file('warranty.txt','renamed.txt')
        self.assertEqual(name,'renamed.txt')
        self.assertEqual((self.docs/name).read_bytes(),original)
        with closing(sqlite3.connect(self.db)) as connection:
            self.assertEqual(connection.execute('SELECT DISTINCT filename FROM documents').fetchall(),[('renamed.txt',)])

    def test_case_only_rename_preserves_bytes_and_actual_filename_case(self):
        library_files.rename_file('warranty.txt','WARRANTY.txt')
        self.assertIn('WARRANTY.txt',{p.name for p in self.docs.iterdir()})
        self.assertEqual((self.docs/'WARRANTY.txt').read_text(encoding='utf-8'),'The hardware warranty lasts three years.')

    def test_index_rename_failure_rolls_source_back(self):
        with patch.object(ingest,'rename_document',return_value={'status':'error','message':'Index unavailable'}):
            with self.assertRaisesRegex(ValueError,'Index unavailable'):
                library_files.rename_file('warranty.txt','new')
        self.assertTrue((self.docs/'warranty.txt').is_file())
        self.assertFalse((self.docs/'new.txt').exists())

    def test_reserved_names_and_collisions_preserve_originals(self):
        (self.docs/'taken.txt').write_bytes(b'Preserve destination')
        for name in ['CON','bad:name','../escape','taken.txt']:
            with self.subTest(name=name),self.assertRaises(ValueError):
                library_files.rename_file('warranty.txt',name)
        self.assertEqual((self.docs/'taken.txt').read_bytes(),b'Preserve destination')
        self.assertTrue((self.docs/'warranty.txt').exists())

    def test_failed_case_only_rename_restores_exact_original_case(self):
        with patch.object(ingest,'rename_document',return_value={'status':'error','message':'Index unavailable'}):
            with self.assertRaisesRegex(ValueError,'Index unavailable'):
                library_files.rename_file('warranty.txt','WARRANTY.txt')
        self.assertIn('warranty.txt',{path.name for path in self.docs.iterdir()})
        self.assertNotIn('WARRANTY.txt',{path.name for path in self.docs.iterdir()})

    def test_invalid_upload_never_starts_model(self):
        factory=Mock()
        for upload in [self.upload('empty.txt',b''),self.upload('CON.txt',b'a'),self.upload('run.exe',b'a')]:
            with self.assertRaises(ValueError):
                library_files.save_upload(upload,factory)
        factory.assert_not_called()

    def test_repeated_identical_upload_does_not_rewrite_or_reembed(self):
        path=self.docs/'warranty.txt'
        modified=path.stat().st_mtime_ns
        client=self.client
        client.calls.clear()
        result=library_files.save_upload(self.upload(path.name,path.read_bytes()),lambda:client)
        self.assertTrue(result['unchanged'])
        self.assertEqual(client.calls,[])
        self.assertEqual(path.stat().st_mtime_ns,modified)

    def test_failed_replacement_restores_source_and_index(self):
        path=self.docs/'warranty.txt'
        before=path.read_bytes()
        client=FakeEmbeddingClient(fail=True)
        client.model_id='fixture-cpu:1'
        with self.assertRaises(ValueError):
            library_files.save_upload(self.upload(path.name,b'Changed warranty.'),lambda:client,overwrite=True)
        self.assertEqual(path.read_bytes(),before)
        with closing(sqlite3.connect(self.db)) as connection:
            self.assertIn('three years',connection.execute('SELECT content FROM documents').fetchone()[0])

    def test_library_status_caches_hash_but_detects_source_change(self):
        ingest._library_file_hash.cache_clear()
        with patch.object(ingest,'document_hash',wraps=ingest.document_hash) as digest:
            ingest.get_library_status()
            ingest.get_library_status()
            self.assertEqual(digest.call_count,1)
            (self.docs/'warranty.txt').write_text('Changed content with a different size.',encoding='utf-8')
            self.assertEqual(ingest.get_library_status()[0]['status'],'changed')
            self.assertEqual(digest.call_count,2)

    def test_separate_source_route_encodes_name_and_denies_escape(self):
        self.assertEqual(source_viewer.document_url('notes & plans.txt'),'?source=notes%20%26%20plans.txt')
        self.assertEqual(source_viewer.original_path(self.docs,'warranty.txt'),(self.docs/'warranty.txt').resolve())
        for name in ['../outside.txt','C:\\secret.txt','missing.txt']:
            with self.assertRaises(ValueError):
                source_viewer.original_path(self.docs,name)


class StorageTests(unittest.TestCase):
    def test_compaction_reclaims_pages_without_removing_rows_or_originals(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'source_documents').mkdir()
            original=root/'source_documents/original.txt'
            original.write_text('Preserve original',encoding='utf-8')
            db=root/'knowledge_base.db'
            with closing(sqlite3.connect(db)) as connection,connection:
                connection.execute('CREATE TABLE evidence (body TEXT)')
                connection.executemany('INSERT INTO evidence VALUES (?)',[('x'*5000,)]*60)
                connection.execute('DELETE FROM evidence WHERE rowid>1')
            reclaimed=storage_tools.compact_databases(root,root/'chat_history.db')
            self.assertGreater(reclaimed,0)
            self.assertEqual(original.read_text(encoding='utf-8'),'Preserve original')
            with closing(sqlite3.connect(db)) as connection:
                self.assertEqual(connection.execute('SELECT COUNT(*) FROM evidence').fetchone()[0],1)

    def test_model_removal_rejects_busy_loaded_or_unknown_models(self):
        model=SimpleNamespace(id='known:1',is_loaded=True,remove_from_cache=Mock())
        manager=SimpleNamespace(catalog=SimpleNamespace(get_cached_models=Mock(return_value=[model])))
        with self.assertRaisesRegex(ValueError,'Release'):
            storage_tools.remove_download(manager,'known:1')
        with self.assertRaisesRegex(ValueError,'existing'):
            storage_tools.remove_download(manager,'not-a-model')
        model.is_loaded=False
        with patch.object(storage_tools.MemoryMonitor,'is_busy',True),self.assertRaisesRegex(ValueError,'Wait'):
            storage_tools.remove_download(manager,'known:1')
        model.remove_from_cache.assert_not_called()
        storage_tools.remove_download(manager,'known:1')
        model.remove_from_cache.assert_called_once()
