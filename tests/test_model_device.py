"""An explicit CPU request cannot reuse a cached, incompatible GPU variant."""
import os
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import sdk_utils


class DeviceSelectionTests(unittest.TestCase):
    def variant(self, device):
        return SimpleNamespace(id=device, info=SimpleNamespace(
            runtime=SimpleNamespace(device_type=device, execution_provider=
                "CPUExecutionProvider" if device == "CPU" else "CUDAExecutionProvider")))

    def manager(self, model, registered=False):
        return SimpleNamespace(catalog=SimpleNamespace(get_model=Mock(return_value=model)),
            discover_eps=Mock(return_value=[SimpleNamespace(name="CUDAExecutionProvider", is_registered=registered)]))

    def test_cpu_selection_uses_sdk_variant_even_when_gpu_is_cached(self):
        cpu, gpu = self.variant("CPU"), self.variant("GPU")
        model = SimpleNamespace(id=gpu.id, variants=[gpu, cpu], select_variant=Mock(), is_cached=True)
        manager = self.manager(model)
        with patch.dict(os.environ, {"RAG_MODEL_DEVICE": "cpu"}):
            self.assertIs(sdk_utils.select_model(manager, "embedding"), model)
        model.select_variant.assert_called_once_with(cpu)
        manager.discover_eps.assert_not_called()

    def test_auto_preserves_existing_platform_selection(self):
        cpu, gpu = self.variant("CPU"), self.variant("GPU")
        model = SimpleNamespace(id=gpu.id, variants=[gpu, cpu], select_variant=Mock())
        manager = self.manager(model, registered=True)
        with patch.dict(os.environ, {"RAG_MODEL_DEVICE": "auto"}):
            self.assertIs(sdk_utils.select_model(manager, "chat"), model)
        model.select_variant.assert_not_called()

    def test_auto_falls_back_to_cpu_when_cached_gpu_provider_is_unregistered(self):
        cpu, gpu = self.variant("CPU"), self.variant("GPU")
        model = SimpleNamespace(id=gpu.id, variants=[gpu, cpu], select_variant=Mock(), is_cached=True)
        manager = self.manager(model)
        with patch.dict(os.environ, {"RAG_MODEL_DEVICE": "auto"}):
            self.assertIs(sdk_utils.select_model(manager, "embedding"), model)
        model.select_variant.assert_called_once_with(cpu)
        manager.discover_eps.assert_called_once()

    def test_registration_failure_cannot_leave_gpu_selected(self):
        cpu, gpu = self.variant("CPU"), self.variant("GPU")
        model = SimpleNamespace(id=gpu.id, variants=[gpu, cpu], select_variant=Mock())
        manager = self.manager(model)
        manager.discover_eps.side_effect = RuntimeError("Native provider inventory unavailable")
        with patch.dict(os.environ, {"RAG_MODEL_DEVICE": "auto"}):
            sdk_utils.select_model(manager, "embedding")
        model.select_variant.assert_called_once_with(cpu)

    def test_no_registered_provider_or_cpu_gives_actionable_setup_error(self):
        gpu = self.variant("GPU")
        model = SimpleNamespace(id=gpu.id, variants=[gpu], select_variant=Mock())
        with patch.dict(os.environ, {"RAG_MODEL_DEVICE": "auto"}):
            with self.assertRaisesRegex(sdk_utils.ModelSetupError, "No compatible.*WINDOWS_SETUP"):
                sdk_utils.select_model(self.manager(model), "embedding")
        model.select_variant.assert_not_called()

    def test_missing_cpu_variant_is_disclosed_instead_of_silently_using_gpu(self):
        model = SimpleNamespace(variants=[self.variant("GPU")], select_variant=Mock())
        manager = SimpleNamespace(catalog=SimpleNamespace(get_model=Mock(return_value=model)))
        with patch.dict(os.environ, {"RAG_MODEL_DEVICE": "cpu"}):
            with self.assertRaisesRegex(RuntimeError, "No CPU variant"):
                sdk_utils.select_model(manager, "embedding")
        model.select_variant.assert_not_called()

    def test_invalid_device_is_rejected_before_model_discovery(self):
        manager = SimpleNamespace(catalog=SimpleNamespace(get_model=Mock()))
        with patch.dict(os.environ, {"RAG_MODEL_DEVICE": "invalid"}):
            with self.assertRaises(ValueError):
                sdk_utils.select_model(manager, "chat")
        manager.catalog.get_model.assert_not_called()

    def test_explicit_gpu_never_silently_selects_cpu(self):
        cpu,gpu=self.variant('CPU'),self.variant('GPU')
        model=SimpleNamespace(id=gpu.id,variants=[gpu,cpu],select_variant=Mock())
        with patch.dict(os.environ,{'RAG_MODEL_DEVICE':'gpu'}):
            with self.assertRaisesRegex(sdk_utils.ModelSetupError,'registered GPU'):
                sdk_utils.select_model(self.manager(model),'embedding')
            self.assertIs(sdk_utils.select_model(self.manager(model,registered=True),'embedding'),model)

    def test_sdk_can_initialize_for_storage_without_registering_providers_then_register_once(self):
        manager=self.manager(SimpleNamespace())
        manager.download_and_register_eps=Mock(return_value=SimpleNamespace(success=True))
        facade=SimpleNamespace(instance=None)
        facade.initialize=Mock(side_effect=lambda _config:setattr(facade,'instance',manager))
        with patch.object(sdk_utils,'FoundryLocalManager',facade),patch.object(sdk_utils,'_provider_manager',None), \
             patch.object(sdk_utils,'_prepare_windows_cuda') as prepare,patch.object(sdk_utils,'_free_disk_mb',return_value=5000), \
             patch.dict(os.environ,{'RAG_MODEL_DEVICE':'auto'}):
            self.assertIs(sdk_utils.init_sdk(register_providers=False),manager)
            manager.download_and_register_eps.assert_not_called()
            sdk_utils.init_sdk()
            sdk_utils.init_sdk()
            manager.download_and_register_eps.assert_called_once_with(['CUDAExecutionProvider'])
            prepare.assert_called_once_with(manager)
            facade.initialize.assert_called_once()

    def test_windows_cuda_uses_process_path_and_retains_dll_handles_once(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            cache=Path(directory)/'ep/cuda-ep'
            cache.mkdir(parents=True)
            handle=object()
            fake_os=SimpleNamespace(name='nt',pathsep=';',environ={'PATH':'original'},
                                    add_dll_directory=Mock(return_value=handle))
            manager=SimpleNamespace(config=SimpleNamespace(app_data_dir=directory))
            with patch.object(sdk_utils,'os',fake_os),patch.object(sdk_utils,'_dll_directory_handles',{}):
                sdk_utils._prepare_windows_cuda(manager)
                sdk_utils._prepare_windows_cuda(manager)
                fake_os.add_dll_directory.assert_called_once_with(str(cache.resolve()))
                self.assertEqual(fake_os.environ['PATH'],str(cache.resolve())+';original')
                self.assertIn(handle,sdk_utils._dll_directory_handles.values())
