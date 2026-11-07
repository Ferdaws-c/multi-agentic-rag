"""Validated library writes with rollback; originals never become model-cache cleanup."""
from pathlib import Path
import re
from uuid import uuid4

import ingest


def valid_filename(name: str) -> str:
    if (not name or name != Path(name).name or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
            or name.endswith((' ', '.')) or len(name) > 180):
        raise ValueError('Use a filename without folders or Windows-reserved characters.')
    if re.fullmatch(r'CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]', name.split('.')[0].rstrip(' .'), re.I):
        raise ValueError('This filename is reserved by Windows. Choose another name.')
    return ingest._filename(name)


def prepare_upload(upload):
    name = valid_filename(Path(upload.name).name)
    data = upload.getvalue()
    if not data or len(data) > 25 * 1024 * 1024:
        raise ValueError(f'{name}: choose a nonempty file smaller than 25 MB.')
    return name, data


def save_upload(upload, embedding_factory, *, overwrite=False, progress_callback=None):
    name, data = prepare_upload(upload)
    path = ingest.DOCUMENTS_DIR / name
    if path.is_symlink() or path.resolve().parent != ingest.DOCUMENTS_DIR.resolve():
        raise ValueError('The document must be inside your library.')
    previous = path.read_bytes() if path.exists() else None
    if previous is not None and previous != data and not overwrite:
        raise ValueError(f'{name}: already exists. Enable replacement to update it.')
    client = embedding_factory()  # Validation precedes model setup and file changes.
    ingest.DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
    try:
        if previous != data:
            path.write_bytes(data)
        result = ingest.run_ingestion(client, target_file=name, progress_callback=progress_callback)
        if result['status'] != 'ok':
            raise ValueError(result.get('message', 'Indexing failed; the previous index was kept.'))
    except Exception:
        if previous is None:
            path.unlink(missing_ok=True)
        elif previous != data:
            path.write_bytes(previous)
        raise
    return result


def rename_file(old_name: str, requested_name: str) -> str:
    old_name = valid_filename(old_name)
    requested_name = requested_name.strip()
    suffix = Path(old_name).suffix
    if not requested_name:
        raise ValueError('Enter a document name.')
    new_name = requested_name if requested_name.lower().endswith(suffix.lower()) else requested_name + suffix
    new_name = valid_filename(new_name)
    if Path(new_name).suffix.lower() != suffix.lower():
        raise ValueError('Keep the original document extension.')
    source, destination = ingest.DOCUMENTS_DIR / old_name, ingest.DOCUMENTS_DIR / new_name
    if source.is_symlink() or destination.is_symlink():
        raise ValueError('The document must be inside your library.')
    if source.resolve().parent != ingest.DOCUMENTS_DIR.resolve() or destination.resolve().parent != ingest.DOCUMENTS_DIR.resolve():
        raise ValueError('The document must be inside your library.')
    if not source.is_file():
        raise ValueError('The source file is missing. Restore it before renaming.')
    if new_name == old_name:
        return new_name
    case_only = old_name.casefold() == new_name.casefold()
    if destination.exists() and not (case_only and source.samefile(destination)):
        raise ValueError('A document already uses that name.')
    with ingest._INGESTION_LOCK:
        staging = source.with_name(f'.space-rename-{uuid4().hex}') if case_only else destination
        source.rename(staging)
        moved = staging
        try:
            if case_only:
                staging.rename(destination)
                moved = destination
            result = ingest.rename_document(old_name, new_name)
            if result['status'] != 'ok':
                raise ValueError(result.get('message', 'Could not rename the index.'))
        except Exception:
            if source.exists() and not source.samefile(moved):
                raise ValueError('The original name was reused during renaming. The renamed file was kept; inspect Library before retrying.')
            if case_only:
                moved.rename(staging)
                staging.rename(source)
            else:
                moved.rename(source)
            raise
    return new_name
