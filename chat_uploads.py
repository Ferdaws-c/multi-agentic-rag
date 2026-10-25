"""Index chat attachments without overwriting existing library documents."""
from pathlib import Path

import ingest


def index_attachments(uploads, embedding_factory, progress_callback=None) -> list[str]:
    if len(uploads) > 10:
        raise ValueError("Attach up to 10 files at a time.")
    prepared = []
    for upload in uploads:
        name = Path(upload.name).name
        if not name or "\\" in name or Path(name).suffix.lower() not in ingest.SUPPORTED_EXTENSIONS:
            raise ValueError("Attach a PDF, Word, text, Markdown, CSV or JSON file.")
        data = upload.getvalue()
        if not data or len(data) > 25 * 1024 * 1024:
            raise ValueError(f"{name}: choose a nonempty file smaller than 25 MB.")
        prepared.append((name, data))
    if not prepared:
        return []
    client = embedding_factory()
    names = []
    for name, data in prepared:
        path = ingest.DOCUMENTS_DIR / name
        original = Path(name)
        suffix = 2
        if path.is_symlink():
            raise ValueError(f"{name}: upload the original file rather than a symbolic link.")
        while path.exists() and path.read_bytes() != data:
            path = ingest.DOCUMENTS_DIR / f"{original.stem}_{suffix}{original.suffix}"
            if path.is_symlink():
                raise ValueError("A conflicting library path is a symbolic link. Rename your upload.")
            suffix += 1
        created = not path.exists()
        try:
            if created:
                with path.open("xb") as target:
                    target.write(data)
            result = ingest.run_ingestion(client, target_file=path.name, progress_callback=progress_callback)
            if result["status"] != "ok":
                raise ValueError(result.get("message", f"Could not read {path.name}."))
        except Exception:
            if created:
                path.unlink(missing_ok=True)
            raise
        names.append(path.name)
    return names
