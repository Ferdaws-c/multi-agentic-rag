"""A device fallback must not mix embedding spaces or lose original sources."""
from contextlib import ExitStack, closing
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import embedding_index as identity
import ingest
import rag_core
import sdk_utils
from tests.test_ingest import FakeEmbeddingClient
from tests.test_sdk_utils import FakeModel


class IndexIdentityTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.docs = self.root / 'source_documents'
        self.docs.mkdir()
        self.db = self.root / 'knowledge_base.db'
        for module, attribute, value in [(ingest, 'DOCUMENTS_DIR', self.docs),
                                         (ingest, 'DB_FILE', self.db), (rag_core, 'DB_FILE', self.db)]:
            self.stack.enter_context(patch.object(module, attribute, value))

    def tearDown(self):
        self.stack.close()

    def client(self, name='qwen-CPU:1', fail=False):
        client = FakeEmbeddingClient(fail=fail)
        client.model_id = name
        return client

    def seed(self, name='qwen-GPU:1'):
        (self.docs / 'original.txt').write_text('The hardware warranty lasts three years.', encoding='utf-8')
        result = ingest.run_ingestion(self.client(name))
        self.assertEqual(result['status'], 'ok', result)

    def rows(self):
        with closing(sqlite3.connect(self.db)) as connection:
            return connection.execute('SELECT filename, content, embedding FROM documents ORDER BY id').fetchall()

    def test_variant_change_rebuilds_all_sources_even_during_incremental_upload(self):
        self.seed()
        original = (self.docs / 'original.txt').read_bytes()
        (self.docs / 'upload.txt').write_text('The replacement policy is thirty days.', encoding='utf-8')
        client = self.client()
        result = ingest.run_ingestion(client, target_file='upload.txt')
        self.assertEqual(result['status'], 'ok', result)
        self.assertTrue(result['reindexed_all'])
        self.assertEqual({row[0] for row in self.rows()}, {'original.txt', 'upload.txt'})
        self.assertEqual((self.docs / 'original.txt').read_bytes(), original)
        self.assertIn('warranty', ' '.join(client.calls[0]))
        metadata, _ = identity.index_state(self.db)
        self.assertEqual((metadata['model_id'], metadata['dimensions']), ('qwen-CPU:1', 3))

    def test_legacy_index_is_rebuilt_instead_of_relabelled(self):
        self.seed()
        with closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute('DROP TABLE embedding_index_metadata')
        (self.docs / 'upload.txt').write_text('New policy fact.', encoding='utf-8')
        client = self.client()
        result = ingest.run_ingestion(client, target_file='upload.txt')
        self.assertTrue(result['reindexed_all'], result)
        self.assertTrue(any('warranty' in text for batch in client.calls for text in batch))

    def test_failed_migration_keeps_every_old_row_and_model_identity(self):
        self.seed()
        before, metadata = self.rows(), identity.index_state(self.db)[0]
        result = ingest.run_ingestion(self.client(fail=True), target_file='original.txt')
        self.assertEqual(result['status'], 'error')
        self.assertEqual(self.rows(), before)
        self.assertEqual(identity.index_state(self.db)[0], metadata)
        self.assertTrue((self.docs / 'original.txt').exists())

    def test_missing_original_blocks_migration_without_deleting_index(self):
        self.seed()
        (self.docs / 'original.txt').unlink()
        before = self.db.read_bytes()
        (self.docs / 'upload.txt').write_text('A new fact.', encoding='utf-8')
        client = self.client()
        result = ingest.run_ingestion(client, target_file='upload.txt')
        self.assertEqual(result['status'], 'error')
        self.assertIn('Restore their original files', result['message'])
        self.assertEqual(self.db.read_bytes(), before)
        self.assertFalse(client.calls)

    def test_atomic_write_failure_rolls_back_rows_and_identity(self):
        self.seed()
        before, metadata = self.rows(), identity.index_state(self.db)[0]
        with patch.object(ingest, 'write_metadata', side_effect=sqlite3.OperationalError('metadata write failed')):
            result = ingest.run_ingestion(self.client(), target_file='original.txt')
        self.assertEqual(result['status'], 'error')
        self.assertEqual(self.rows(), before)
        self.assertEqual(identity.index_state(self.db)[0], metadata)

    def test_competing_index_writer_cannot_create_mixed_model_rows(self):
        self.seed('qwen-CPU:1')
        before = self.rows()
        (self.docs / 'upload.txt').write_text('Another warranty fact.', encoding='utf-8')
        client = self.client()
        generate = client.generate_embeddings
        def competing_write(texts):
            with closing(sqlite3.connect(self.db)) as connection, connection:
                identity.write_metadata(connection, self.client('other-model:1'), 3)
            return generate(texts)
        client.generate_embeddings = competing_write
        result = ingest.run_ingestion(client, target_file='upload.txt')
        self.assertEqual(result['status'], 'error')
        self.assertIn('another process', result['message'])
        self.assertEqual(self.rows(), before)
        self.assertEqual(identity.index_state(self.db)[0]['model_id'], 'other-model:1')

    def test_same_variant_keeps_incremental_update(self):
        self.seed('qwen-CPU:1')
        (self.docs / 'upload.txt').write_text('The policy includes replacements.', encoding='utf-8')
        client = self.client()
        result = ingest.run_ingestion(client, target_file='upload.txt')
        self.assertFalse(result['reindexed_all'])
        self.assertFalse(any('warranty' in text for batch in client.calls for text in batch))

    def test_dimension_change_rebuilds_other_sources_instead_of_mixing_vectors(self):
        self.seed('qwen-CPU:1')
        (self.docs / 'upload.txt').write_text('The policy includes replacements.', encoding='utf-8')
        client = self.client()
        client.generate_embeddings = lambda texts: SimpleNamespace(data=[
            SimpleNamespace(index=i, embedding=[1., 2.]) for i, _ in enumerate(texts)])
        result = ingest.run_ingestion(client, target_file='upload.txt')
        self.assertTrue(result['reindexed_all'], result)
        self.assertEqual(identity.index_state(self.db)[0]['dimensions'], 2)
        with closing(sqlite3.connect(self.db)) as connection:
            import json
            self.assertTrue(all(len(json.loads(row[0])) == 2 for row in connection.execute('SELECT embedding FROM documents')))

    def test_query_rejects_another_variant_even_with_equal_dimensions(self):
        self.seed()
        client = self.client()
        with self.assertRaisesRegex(identity.IndexCompatibilityError, 'Refresh index'):
            rag_core.get_top_chunks('hardware warranty', client, allow_overview=False)
        self.assertFalse(client.calls)
        self.assertTrue(rag_core.get_top_chunks('hardware warranty', None, allow_overview=False))

    def test_query_rejects_changed_dimensions_in_matching_model(self):
        self.seed('qwen-CPU:1')
        client = self.client()
        client.generate_embeddings = Mock(return_value=SimpleNamespace(data=[SimpleNamespace(embedding=[1., 2.])]))
        with self.assertRaisesRegex(identity.IndexCompatibilityError, 'Refresh index'):
            rag_core.get_top_chunks('hardware warranty', client, allow_overview=False)

    def test_native_embedding_exception_is_not_exposed_to_upload_user(self):
        (self.docs / 'upload.txt').write_text('A warranty fact.', encoding='utf-8')
        client = self.client()
        client.generate_embeddings = Mock(side_effect=RuntimeError('CUDAExecutionProvider secret/native/path error'))
        result = ingest.run_ingestion(client)
        self.assertIn('Restart Space', result['message'])
        self.assertNotIn('secret/native', result['message'])


class ProviderLoadFallbackTests(unittest.TestCase):
    def tearDown(self):
        sdk_utils._tracked_models.clear()

    def test_registered_but_broken_gpu_load_retries_same_alias_on_cpu(self):
        gpu, cpu = FakeModel('qwen-GPU:1'), FakeModel('qwen-CPU:1')
        gpu.info.runtime = SimpleNamespace(device_type='GPU', execution_provider='CUDAExecutionProvider')
        gpu.load = Mock(side_effect=RuntimeError('Native DLL failure'))
        manager = SimpleNamespace()
        with patch.dict('os.environ', {'RAG_MODEL_DEVICE': 'auto'}), \
             patch.object(sdk_utils, 'select_model', side_effect=[gpu, cpu]) as select:
            self.assertIs(sdk_utils.load_model(manager, 'qwen'), cpu)
        self.assertEqual([call.args[1] for call in select.call_args_list], ['qwen', 'qwen'])
        self.assertTrue(select.call_args_list[1].kwargs['cpu_only'])
        self.assertEqual(cpu.loads, 1)
        self.assertEqual(sdk_utils._loads_in_progress, 0)

    def test_cpu_load_failure_returns_safe_setup_message(self):
        cpu = FakeModel('qwen-CPU:1')
        cpu.load = Mock(side_effect=RuntimeError('Raw native C:/private/path error'))
        with patch.dict('os.environ', {'RAG_MODEL_DEVICE': 'cpu'}), \
             patch.object(sdk_utils, 'select_model', return_value=cpu):
            with self.assertRaisesRegex(sdk_utils.ModelSetupError, 'Restart Space') as result:
                sdk_utils.load_model(SimpleNamespace(), 'qwen')
        self.assertNotIn('C:/private', str(result.exception))

    def test_ingestion_cli_displays_setup_message_without_native_exception_chain(self):
        with patch.object(ingest, 'init_sdk', side_effect=sdk_utils.ModelSetupError('Restart Space and check setup.')):
            with self.assertRaises(SystemExit) as result:
                ingest.main()
        self.assertEqual(str(result.exception), 'Restart Space and check setup.')
        self.assertTrue(result.exception.__suppress_context__)

    def test_partially_loaded_gpu_release_failure_requests_restart_safely(self):
        gpu = FakeModel('qwen-GPU:1')
        gpu.info.runtime = SimpleNamespace(device_type='GPU', execution_provider='CUDAExecutionProvider')
        def partial_load():
            gpu.is_loaded = True
            raise RuntimeError('Native initialization failed')
        gpu.load = partial_load
        gpu.unload = Mock(side_effect=RuntimeError('C:/private/native failure'))
        with patch.dict('os.environ', {'RAG_MODEL_DEVICE': 'auto'}), \
             patch.object(sdk_utils, 'select_model', return_value=gpu) as select:
            with self.assertRaisesRegex(sdk_utils.ModelSetupError, 'Restart Space') as result:
                sdk_utils.load_model(SimpleNamespace(), 'qwen')
        self.assertNotIn('C:/private', str(result.exception))
        self.assertEqual(select.call_count, 1)
        self.assertEqual(sdk_utils._loads_in_progress, 0)
