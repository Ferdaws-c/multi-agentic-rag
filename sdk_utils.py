"""Local model lifecycle and idle memory management.

Models are unloaded through Foundry's public API. Only models loaded by this
application are tracked; neither the host process nor other applications are
trimmed. UI caches may retain model handles and should check ``is_loaded`` before
reusing them after an idle release.
"""
from __future__ import annotations

import gc
import logging
import os
from pathlib import Path
import shutil
import threading
import time
from typing import Any

from foundry_local_sdk import Configuration, FoundryLocalManager
from model_compat import ensure_smollm3_template_compat

UNIFIED_APP_NAME = "local_rag_assistant"
_MIN_FREE_DISK_MB = 256
_LOG = logging.getLogger(__name__)
_state_lock = threading.RLock()
_lifecycle_lock = threading.RLock()
_tracked_models: dict[str, Any] = {}
_loads_in_progress = 0
_last_unload: dict[str, Any] = {}


def _cache_directory(manager=None) -> Path:
    config = getattr(manager, "config", None)
    configured = getattr(config, "model_cache_dir", None)
    if configured:
        return Path(configured).expanduser()
    app_name = getattr(config, "app_name", None) or UNIFIED_APP_NAME
    app_data_dir = getattr(config, "app_data_dir", None)
    return Path(app_data_dir).expanduser() / "cache" if app_data_dir else Path.home() / f".{app_name}" / "cache"


def _free_disk_mb(manager=None) -> float:
    directory = _cache_directory(manager)
    while not directory.exists() and directory.parent != directory:
        directory = directory.parent
    return shutil.disk_usage(directory).free / (1024 * 1024)


def _is_loaded(model) -> bool:
    try:
        return bool(model.is_loaded)
    except Exception:
        return False


def _runtime_details(model) -> dict[str, str]:
    info = getattr(model, "info", None)
    runtime = getattr(info, "runtime", None)
    device = getattr(runtime, "device_type", None)
    return {
        "id": str(getattr(model, "id", "unknown")),
        "name": str(getattr(info, "alias", None) or getattr(info, "display_name", None) or getattr(model, "id", "unknown")),
        "device": str(getattr(device, "value", device) or "Unknown"),
        "execution_provider": str(getattr(runtime, "execution_provider", None) or "Unknown"),
    }


def init_sdk(app_name: str = UNIFIED_APP_NAME) -> FoundryLocalManager:
    """Initialize Foundry once; let its catalog select the supported device.

    Registration is limited to a CUDA provider that Foundry actually discovers.
    CPU-only platforms do not emit a misleading acceleration warning.
    """
    with _lifecycle_lock:
        manager = FoundryLocalManager.instance
        if manager is None:
            config = Configuration(app_name=app_name or UNIFIED_APP_NAME)
            if hasattr(config, "disable_nonessential_telemetry"):
                config.disable_nonessential_telemetry = True
            FoundryLocalManager.initialize(config)
            manager = FoundryLocalManager.instance
            try:
                cuda = (next((ep for ep in manager.discover_eps() if ep.name == "CUDAExecutionProvider"), None)
                        if _model_device() != "cpu" else None)
                if cuda is not None and not cuda.is_registered:
                    if _free_disk_mb(manager) <= _MIN_FREE_DISK_MB:
                        _LOG.warning("Skipping CUDA provider download: less than %s MB free disk space.", _MIN_FREE_DISK_MB)
                    else:
                        result = manager.download_and_register_eps(["CUDAExecutionProvider"])
                        if not result.success:
                            _LOG.warning("CUDA provider registration did not succeed; Foundry will use an available provider.")
            except Exception as exc:
                _LOG.warning("Could not register the optional CUDA provider: %s", exc)
        return manager


def _model_device() -> str:
    device = os.environ.get("RAG_MODEL_DEVICE", "auto").strip().lower()
    if device not in {"auto", "cpu"}:
        raise ValueError("RAG_MODEL_DEVICE must be 'auto' or 'cpu'.")
    return device


def select_model(manager: FoundryLocalManager, model_name: str):
    """Use the SDK's CPU variant when explicitly requested, preserving auto elsewhere."""
    device = _model_device()
    model = manager.catalog.get_model(model_name)
    if device == "cpu":
        variants = model.variants
        cpu = next((variant for variant in variants
                    if _runtime_details(variant)["device"].upper() == "CPU"), None)
        if cpu is None:
            raise RuntimeError(f"No CPU variant is available for {model_name}.")
        model.select_variant(cpu)
    return model


def load_model(manager: FoundryLocalManager, model_name: str, model_type: str = "model", progress_callback=None):
    """Download if needed, load once, and retain a handle for safe idle release.

    A model download is rejected before it begins when the catalog's advertised
    size would leave less than 256 MB free. Existing cached models still load.
    """
    global _loads_in_progress
    with _lifecycle_lock:
        with _state_lock:
            _loads_in_progress += 1
        try:
            model = select_model(manager, model_name)
            model_id = str(model.id)
            with _state_lock:
                existing = _tracked_models.get(model_id)
            if existing is not None:
                model = existing
            details = _runtime_details(model)
            _LOG.info("Loading %s %s on %s (%s)", model_type, model_name, details["device"], details["execution_provider"])
            if not model.is_cached:
                info = getattr(model, "info", None)
                required_mb = float(getattr(info, "file_size_mb", None) or 0)
                available_mb = _free_disk_mb(manager)
                if available_mb - required_mb < _MIN_FREE_DISK_MB:
                    size = f"approximately {required_mb:,.0f} MB" if required_mb else "additional disk space"
                    raise OSError(
                        f"Cannot download {model_name}: it needs {size}, but only "
                        f"{available_mb:,.0f} MB is free. Free disk space or select a cached model; "
                        f"at least {_MIN_FREE_DISK_MB} MB must remain available."
                    )
                model.download(progress_callback if progress_callback is not None else lambda _pct: None)
            if not _is_loaded(model):
                ensure_smollm3_template_compat(model)
                model.load()
            with _state_lock:
                _tracked_models[model_id] = model
                MemoryMonitor.is_offloaded = False
                MemoryMonitor.last_query_time = time.monotonic()
            return model
        finally:
            with _state_lock:
                _loads_in_progress -= 1


def get_process_memory_mb() -> float:
    """Current process resident memory in MB; returns 0 when unavailable."""
    try:
        import psutil
        return psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
    except Exception:
        return 0.0


def _empty_unload_result(*, skipped_busy=False) -> dict:
    memory = get_process_memory_mb()
    return {
        "freed_mb": 0.0,
        "before_mb": memory,
        "after_mb": memory,
        "models_unloaded": 0,
        "unloaded_ids": [],
        "errors": [],
        "skipped_busy": skipped_busy,
    }


def _unload_locked() -> dict:
    """Called with both lifecycle and state locks; never touches Streamlit state."""
    global _last_unload
    if MemoryMonitor.is_busy or _loads_in_progress:
        return _empty_unload_result(skipped_busy=True)
    before_mb = get_process_memory_mb()
    unloaded_ids = []
    errors = []
    for model_id, model in list(_tracked_models.items()):
        try:
            if not model.is_loaded:
                continue
            model.unload()
            if model.is_loaded:
                errors.append(f"{model_id}: runtime still reports the model as loaded")
            else:
                unloaded_ids.append(model_id)
        except Exception as exc:
            errors.append(f"{model_id}: {exc}")
    gc.collect()
    after_mb = get_process_memory_mb()
    MemoryMonitor.is_offloaded = not errors and not any(_is_loaded(model) for model in _tracked_models.values())
    MemoryMonitor.last_query_time = time.monotonic()
    result = {
        "freed_mb": max(0.0, before_mb - after_mb),
        "before_mb": before_mb,
        "after_mb": after_mb,
        "models_unloaded": len(unloaded_ids),
        "unloaded_ids": unloaded_ids,
        "errors": errors,
        "skipped_busy": False,
    }
    _last_unload = result
    _LOG.info("Released %s model(s); process RSS %.1f MB -> %.1f MB", len(unloaded_ids), before_mb, after_mb)
    return dict(result)


def unload_all_models() -> dict:
    """Release this application's loaded models, unless inference is active.

    Counts only models the runtime confirms were unloaded. The reported memory
    delta is measured RSS, rather than a promise that all memory is returned to
    the OS immediately. No models are deleted from disk.
    """
    with _lifecycle_lock:
        with _state_lock:
            return _unload_locked()


def get_runtime_status() -> dict:
    """A local, side-effect-free status snapshot; never initializes the SDK."""
    with _state_lock:
        loaded = [_runtime_details(model) for model in _tracked_models.values() if _is_loaded(model)]
        try:
            free_disk = _free_disk_mb(FoundryLocalManager.instance)
        except OSError:
            free_disk = None
        return {
            "memory_mb": get_process_memory_mb(),
            "free_disk_mb": free_disk,
            "loaded_models": loaded,
            "loaded_count": len(loaded),
            "busy": MemoryMonitor.is_busy or _loads_in_progress > 0,
            "idle_timeout_seconds": MemoryMonitor.timeout_seconds,
            "last_unload": dict(_last_unload),
        }


class MemoryMonitor:
    """One process-wide idle monitor with nested activity accounting.

    Pair ``set_busy(True)`` / ``set_busy(False)`` in ``try/finally`` around model
    use. Nested ingestion and UI operations remain busy until all uses finish.
    ``ping`` cancels pending short-release timers when a new query arrives.
    """
    last_query_time = time.monotonic()
    timeout_seconds = 120
    _thread = None
    _lock = _state_lock
    _stop = threading.Event()
    _busy_count = 0
    _activity_revision = 0
    _scheduled_timer = None
    is_busy = False
    is_offloaded = True

    @classmethod
    def start(cls):
        with _state_lock:
            if cls._thread is None or not cls._thread.is_alive():
                cls._stop.clear()
                cls._thread = threading.Thread(target=cls._watchdog, name="rag-idle-memory", daemon=True)
                cls._thread.start()

    @classmethod
    def stop(cls):
        """Stop the watchdog, primarily for controlled shutdown and testing."""
        with _state_lock:
            cls._stop.set()
            cls._cancel_timer_locked()
            thread = cls._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2)
        with _state_lock:
            if cls._thread is thread and (thread is None or not thread.is_alive()):
                cls._thread = None

    @classmethod
    def _cancel_timer_locked(cls):
        if cls._scheduled_timer is not None:
            cls._scheduled_timer.cancel()
            cls._scheduled_timer = None

    @classmethod
    def ping(cls):
        with _state_lock:
            cls.last_query_time = time.monotonic()
            cls._activity_revision += 1
            cls._cancel_timer_locked()
            cls.is_offloaded = False

    @classmethod
    def set_busy(cls, busy: bool):
        with _state_lock:
            if busy:
                cls._busy_count += 1
            else:
                cls._busy_count = max(0, cls._busy_count - 1)
            cls.is_busy = cls._busy_count > 0
            cls.last_query_time = time.monotonic()
            cls._activity_revision += 1
            cls._cancel_timer_locked()
            if busy:
                cls.is_offloaded = False

    @classmethod
    def unload_now(cls) -> dict:
        return unload_all_models()

    @classmethod
    def force_unload_after(cls, delay_seconds: int):
        if delay_seconds < 0:
            raise ValueError("Release delay cannot be negative")
        with _state_lock:
            cls._cancel_timer_locked()
            revision = cls._activity_revision
            timer = threading.Timer(delay_seconds, cls._release_if_due, kwargs={"expected_revision": revision, "scheduled": True})
            timer.daemon = True
            cls._scheduled_timer = timer
            timer.start()

    @classmethod
    def set_timeout(cls, seconds: int):
        if seconds < 0:
            raise ValueError("Idle timeout cannot be negative")
        with _state_lock:
            if cls.timeout_seconds != seconds:
                cls.timeout_seconds = seconds
                cls.last_query_time = time.monotonic()
                cls._activity_revision += 1
                cls._cancel_timer_locked()

    @classmethod
    def _release_if_due(cls, expected_revision=None, scheduled=False):
        with _lifecycle_lock:
            with _state_lock:
                if cls.is_busy or _loads_in_progress or cls.is_offloaded or cls.timeout_seconds == 0:
                    return None
                if expected_revision is not None and expected_revision != cls._activity_revision:
                    return None
                if not scheduled and time.monotonic() - cls.last_query_time < cls.timeout_seconds:
                    return None
                cls._scheduled_timer = None
                return _unload_locked()

    @classmethod
    def _watchdog(cls):
        while not cls._stop.wait(1):
            try:
                cls._release_if_due()
            except Exception:
                _LOG.exception("Idle model release failed")
