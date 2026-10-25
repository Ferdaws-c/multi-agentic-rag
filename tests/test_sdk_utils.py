"""Lifecycle regressions; fake models never download or initialize native code."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import sdk_utils as sdk


class FakeModel:
    def __init__(self, model_id="sample:1", cached=True):
        self.id = model_id
        self.is_cached = cached
        self.is_loaded = False
        self.loads = 0
        self.unloads = 0
        self.downloads = 0
        self.fail_unload = False
        self.info = SimpleNamespace(alias="sample", file_size_mb=800, runtime=SimpleNamespace(device_type="CPU", execution_provider="CPUExecutionProvider"))

    def load(self):
        self.loads += 1
        self.is_loaded = True

    def unload(self):
        self.unloads += 1
        if self.fail_unload:
            raise RuntimeError("device is in use")
        self.is_loaded = False

    def download(self, callback):
        self.downloads += 1
        callback(100)
        self.is_cached = True


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        sdk.MemoryMonitor.stop()
        sdk._tracked_models.clear()
        sdk._last_unload.clear()
        sdk.MemoryMonitor._busy_count = 0
        sdk.MemoryMonitor.is_busy = False
        sdk.MemoryMonitor.is_offloaded = True
        sdk.MemoryMonitor.timeout_seconds = 120
        self.memory = patch.object(sdk, "get_process_memory_mb", return_value=100.0)
        self.memory.start()

    def tearDown(self):
        sdk.MemoryMonitor.stop()
        sdk._tracked_models.clear()
        self.memory.stop()

    def manager(self, model):
        return SimpleNamespace(catalog=SimpleNamespace(get_model=lambda _name: model), config=SimpleNamespace())

    def test_cached_model_loads_once_and_actual_release_is_counted_once(self):
        model = FakeModel()
        manager = self.manager(model)
        self.assertIs(sdk.load_model(manager, "sample"), model)
        sdk.load_model(manager, "sample")
        self.assertEqual(model.loads, 1)
        first = sdk.unload_all_models()
        second = sdk.unload_all_models()
        self.assertEqual(first["unloaded_ids"], ["sample:1"])
        self.assertEqual(second["models_unloaded"], 0)
        self.assertEqual(model.unloads, 1)
        self.assertTrue(sdk.MemoryMonitor.is_offloaded)

    def test_failed_release_is_reported_and_can_be_retried(self):
        model = FakeModel()
        sdk.load_model(self.manager(model), "sample")
        model.fail_unload = True
        result = sdk.unload_all_models()
        self.assertEqual(result["models_unloaded"], 0)
        self.assertIn("device is in use", result["errors"][0])
        self.assertFalse(sdk.MemoryMonitor.is_offloaded)
        model.fail_unload = False
        self.assertEqual(sdk.unload_all_models()["models_unloaded"], 1)

    def test_nested_activity_prevents_manual_and_idle_release(self):
        model = FakeModel()
        sdk.load_model(self.manager(model), "sample")
        sdk.MemoryMonitor.set_busy(True)
        sdk.MemoryMonitor.set_busy(True)
        sdk.MemoryMonitor.set_busy(False)
        self.assertTrue(sdk.unload_all_models()["skipped_busy"])
        self.assertIsNone(sdk.MemoryMonitor._release_if_due(scheduled=True))
        self.assertTrue(model.is_loaded)
        sdk.MemoryMonitor.set_busy(False)
        self.assertEqual(sdk.unload_all_models()["models_unloaded"], 1)

    def test_new_activity_invalidates_an_old_scheduled_release(self):
        model = FakeModel()
        sdk.load_model(self.manager(model), "sample")
        revision = sdk.MemoryMonitor._activity_revision
        sdk.MemoryMonitor.ping()
        self.assertIsNone(sdk.MemoryMonitor._release_if_due(expected_revision=revision, scheduled=True))
        self.assertTrue(model.is_loaded)

    def test_keep_loaded_disables_idle_release(self):
        model = FakeModel()
        sdk.load_model(self.manager(model), "sample")
        sdk.MemoryMonitor.set_timeout(0)
        self.assertIsNone(sdk.MemoryMonitor._release_if_due(scheduled=True))
        self.assertTrue(model.is_loaded)

    def test_large_download_is_blocked_before_any_network_or_load(self):
        model = FakeModel(cached=False)
        with patch.object(sdk, "_free_disk_mb", return_value=900):
            with self.assertRaisesRegex(OSError, "Free disk space or select a cached model"):
                sdk.load_model(self.manager(model), "sample")
        self.assertEqual((model.downloads, model.loads), (0, 0))
        self.assertEqual(sdk._loads_in_progress, 0)

    def test_cached_model_still_loads_when_disk_is_low(self):
        model = FakeModel()
        with patch.object(sdk, "_free_disk_mb", return_value=10):
            sdk.load_model(self.manager(model), "sample")
        self.assertEqual(model.loads, 1)

    def test_download_callback_can_report_runtime_status(self):
        model = FakeModel(cached=False)
        callbacks = []
        def progress(_percent):
            callbacks.append(sdk.get_runtime_status()["busy"])
        with patch.object(sdk, "_free_disk_mb", return_value=2000):
            sdk.load_model(self.manager(model), "sample", progress_callback=progress)
        self.assertEqual(callbacks, [True])
        self.assertEqual(model.downloads, 1)

    def test_status_uses_tracked_models_and_does_not_initialize_sdk(self):
        model = FakeModel()
        sdk.load_model(self.manager(model), "sample")
        with patch.object(sdk.FoundryLocalManager, "initialize") as initialize:
            status = sdk.get_runtime_status()
        initialize.assert_not_called()
        self.assertEqual(status["loaded_count"], 1)
        self.assertEqual(status["loaded_models"][0]["device"], "CPU")
        self.assertEqual(status["memory_mb"], 100.0)

    def test_smollm3_template_compatibility_precedes_first_load_after_download(self):
        model = FakeModel("smollm3-3b-generic-cpu:1", cached=False)
        events = []
        original_download, original_load = model.download, model.load

        def download(callback):
            events.append("download")
            original_download(callback)

        def compatibility(active):
            self.assertIs(active, model)
            self.assertTrue(active.is_cached)
            events.append("compatibility")

        def load():
            events.append("load")
            original_load()

        model.download, model.load = download, load
        with patch.object(sdk, "_free_disk_mb", return_value=2000), patch.object(sdk, "ensure_smollm3_template_compat", side_effect=compatibility) as compat:
            sdk.load_model(self.manager(model), "smollm3-3b")
            sdk.load_model(self.manager(model), "smollm3-3b")
        self.assertEqual(events, ["download", "compatibility", "load"])
        compat.assert_called_once_with(model)

    def test_unknown_smollm3_template_fails_before_load_and_tracking(self):
        model = FakeModel("smollm3-3b-generic-cpu:1")
        with patch.object(sdk, "ensure_smollm3_template_compat", side_effect=ValueError("Unknown template")):
            with self.assertRaisesRegex(ValueError, "Unknown template"):
                sdk.load_model(self.manager(model), "smollm3-3b")
        self.assertEqual(model.loads, 0)
        self.assertEqual(sdk._loads_in_progress, 0)
        self.assertNotIn(model.id, sdk._tracked_models)

    def test_regular_model_needs_no_template_path_or_compatibility_assets(self):
        model = FakeModel("qwen2.5-1.5b-instruct-generic-cpu:4")
        self.assertFalse(hasattr(model, "get_path"))
        self.assertIs(sdk.load_model(self.manager(model), "qwen2.5-1.5b"), model)
        self.assertEqual(model.loads, 1)


if __name__ == "__main__":
    unittest.main()
