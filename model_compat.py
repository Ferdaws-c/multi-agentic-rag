"""Scoped compatibility helpers for the cached SmolLM3 model template.

No installed runtime is modified. The exact known template rewrite preserves
system-message hierarchy and an adjacent original allows explicit restoration.
Callers choose when to apply it; importing this module never touches the cache.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat
import tempfile


_ORIGINAL_SYSTEM = 'system_message.replace("/no_think", "").replace("/think", "").rstrip()'
_FIXED_SYSTEM = '((system_message.split("/no_think") | join("")).split("/think") | join("")).rstrip()'
_ORIGINAL_OVERRIDE = 'custom_instructions.replace("/system_override", "").rstrip()'
_FIXED_OVERRIDE = '(custom_instructions.split("/system_override") | join("")).rstrip()'
_SIGNATURES = (
    '{%- if messages[0].role == "system" -%}',
    '{%- set system_message = messages[0].content -%}',
    '{%- if "/system_override" in system_message -%}',
    'Reasoning Mode: ',
)


def is_smollm3_model(value) -> bool:
    """Recognize a trusted SDK model/client ID, never user/source text."""
    model_id = getattr(value, "model_id", None)
    if model_id is None:
        model_id = getattr(value, "id", None)
    return isinstance(model_id, str) and model_id.casefold().startswith("smollm3-")


def trusted_model_system_prefix(client) -> str:
    """SmolLM3's documented nonthinking directive belongs in a system message."""
    return "/no_think\n" if is_smollm3_model(client) else ""


def model_system_messages(client, system: str = "") -> list[dict[str, str]]:
    """Build trusted system content; ordinary models keep their existing shape.

    A writer with no existing system message receives one only for SmolLM3.
    User data must be sent separately and never passed as ``system`` here.
    """
    if not isinstance(system, str):
        raise TypeError("System instructions must be a string.")
    content = trusted_model_system_prefix(client) + system
    return [{"role": "system", "content": content}] if content else []


def compatible_smollm3_template(source: str) -> str:
    """Pure exact rewrite; unknown versions fail closed without regex mutation."""
    if not isinstance(source, str) or any(signature not in source for signature in _SIGNATURES):
        raise ValueError("Unknown SmolLM3 chat template signature; no changes were made.")
    original_counts = (source.count(_ORIGINAL_SYSTEM), source.count(_ORIGINAL_OVERRIDE))
    fixed_counts = (source.count(_FIXED_SYSTEM), source.count(_FIXED_OVERRIDE))
    if original_counts == (0, 0) and fixed_counts == (1, 1):
        return source
    if original_counts != (1, 1) or fixed_counts != (0, 0) or source.count(".replace(") != 3:
        raise ValueError("Unknown or partially modified SmolLM3 chat template; no changes were made.")
    return source.replace(_ORIGINAL_SYSTEM, _FIXED_SYSTEM).replace(_ORIGINAL_OVERRIDE, _FIXED_OVERRIDE)


def _regular_file(path: Path) -> os.stat_result:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or path.is_symlink():
        raise ValueError("Model template and backup must be ordinary files, never symlinks.")
    return info


def _model_template(model) -> Path:
    get_path = getattr(model, "get_path", None)
    if not callable(get_path):
        raise TypeError("The model must expose public get_path().")
    root = Path(get_path()).expanduser().absolute()
    # Resolve no symlinks implicitly, including a symlinked cache directory.
    for component in (root, *root.parents):
        if component.is_symlink():
            raise ValueError("Symlinked model paths are not eligible for a template rewrite.")
    if not root.is_dir():
        raise ValueError("The model path must be an existing directory.")
    path = root / "chat_template.jinja"
    _regular_file(path)
    return path


def _atomic_write(path: Path, data: bytes, mode: int, *, create_only=False) -> None:
    descriptor, temporary = tempfile.mkstemp(prefix=".space-template-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, stat.S_IMODE(mode))
        if create_only:
            # A hard link publishes the complete backup atomically and never
            # overwrites an existing entry (including an attacker-created link).
            os.link(temporary, path)
        else:
            os.replace(temporary, path)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def ensure_smollm3_template_compat(model) -> dict:
    """Reversibly fix only the known cached SmolLM3 template via public path."""
    if not is_smollm3_model(model):
        return {"changed": False, "reason": "not_smollm3"}
    path = _model_template(model)
    info = _regular_file(path)
    original = path.read_bytes()
    corrected = compatible_smollm3_template(original.decode("utf-8")).encode("utf-8")
    backup = path.with_name(path.name + ".space-original")
    if backup.exists() or backup.is_symlink():
        _regular_file(backup)
        saved = backup.read_bytes()
        if compatible_smollm3_template(saved.decode("utf-8")).encode("utf-8") != corrected or saved == corrected:
            raise ValueError("The existing original backup does not match this exact template.")
    else:
        if original == corrected:
            raise ValueError("The patched template has no original backup; no changes were made.")
        _atomic_write(backup, original, info.st_mode, create_only=True)
    changed = original != corrected
    if changed:
        # Refuse if the source changed while its backup was being prepared.
        _regular_file(path)
        if path.read_bytes() != original:
            raise ValueError("The template changed concurrently; no replacement was made.")
        _atomic_write(path, corrected, info.st_mode)
    return {"changed": changed, "path": str(path), "backup": str(backup),
            "original_sha256": hashlib.sha256(backup.read_bytes()).hexdigest(),
            "template_sha256": hashlib.sha256(corrected).hexdigest()}


def restore_smollm3_template(model) -> dict:
    """Restore the exact saved template while retaining its original backup."""
    if not is_smollm3_model(model):
        return {"changed": False, "reason": "not_smollm3"}
    path = _model_template(model)
    backup = path.with_name(path.name + ".space-original")
    info = _regular_file(path)
    _regular_file(backup)
    saved = backup.read_bytes()
    expected = compatible_smollm3_template(saved.decode("utf-8")).encode("utf-8")
    current = path.read_bytes()
    if saved == expected or current not in (saved, expected):
        raise ValueError("The current template or original backup has an unknown signature.")
    changed = current != saved
    if changed:
        _atomic_write(path, saved, info.st_mode)
    return {"changed": changed, "path": str(path), "backup": str(backup)}
