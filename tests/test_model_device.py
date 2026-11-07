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
