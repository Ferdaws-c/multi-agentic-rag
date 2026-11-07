"""Explicit storage maintenance for app-managed data and SDK model downloads."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3

from sdk_utils import MemoryMonitor, _lifecycle_lock, _tracked_models


def directory_bytes(root: Path) -> int:
    root = Path(root)
    if not root.is_dir() or root.is_symlink():
        return 0
    total = 0
    for folder, directories, filenames in os.walk(root, followlinks=False):
        directories[:] = [name for name in directories if not (Path(folder)/name).is_symlink()
                          and not getattr(Path(folder)/name, 'is_junction', lambda: False)()]
        for name in filenames:
            path = Path(folder)/name
            if not path.is_symlink():
                try:
                    total += path.stat().st_size
                except OSError:
                    pass
    return total


def workspace_storage(workspace: Path, history_db: Path) -> dict:
    workspace = Path(workspace)
    return {'Original documents':directory_bytes(workspace/'source_documents'),
            'Connected sources':directory_bytes(workspace/'connected_sources'),
            'Search index':(workspace/'knowledge_base.db').stat().st_size if (workspace/'knowledge_base.db').is_file() else 0,
            'Conversations':history_db.stat().st_size if history_db.is_file() else 0}


def compact_databases(workspace: Path, history_db: Path) -> int:
    """Reclaim free SQLite pages; preserve rows, original files and read-only DB copies."""
    workspace = Path(workspace).resolve()
    with _lifecycle_lock:
        if MemoryMonitor.is_busy:
            raise ValueError('Wait for indexing or research to finish before storage maintenance.')
        reclaimed = 0
        for path in [workspace/'knowledge_base.db', Path(history_db), workspace/'connected_sources/sources.db']:
            if path.is_symlink() or not path.resolve().is_relative_to(workspace):
                raise ValueError('Storage maintenance only operates inside this app workspace.')
            if path.is_file():
                before = path.stat().st_size
                with closing(sqlite3.connect(path, timeout=5)) as connection:
                    connection.execute('VACUUM')
                reclaimed += max(0, before-path.stat().st_size)
        return reclaimed


def cached_models(manager):
    return list(manager.catalog.get_cached_models())


def remove_download(manager, model_id: str):
    """The caller obtains explicit confirmation; never accepts a filesystem path."""
    with _lifecycle_lock:
        if MemoryMonitor.is_busy:
            raise ValueError('Wait for indexing or research to finish before removing a model.')
        model = next((model for model in cached_models(manager) if str(model.id) == model_id), None)
        if model is None:
            raise ValueError('Choose an existing cached model variant.')
        if model.is_loaded:
            raise ValueError('Release model memory first, then remove this download.')
        model.remove_from_cache()
        _tracked_models.pop(model_id, None)
