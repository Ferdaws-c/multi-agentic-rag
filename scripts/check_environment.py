"""Check installed dependencies without loading models or accessing the network."""
from importlib import import_module, metadata
import json
import platform
import sqlite3
import sys


def check_environment():
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError("Use Python 3.12 for this tested project environment.")
    installed = {}
    for name in ("foundry-local-sdk", "foundry-local-sdk-winml"):
        try:
            installed[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            pass
    if set(installed) != {"foundry-local-sdk"}:
        raise RuntimeError("This project requires only foundry-local-sdk==2.2.1. "
                           "Create a clean environment; do not combine standard and WinML SDKs.")
    if installed["foundry-local-sdk"] != "2.2.1":
        raise RuntimeError("Install the project's pinned Foundry Local SDK 2.2.1.")
    packages = {
        "foundry_local_sdk": "foundry-local-sdk", "streamlit": "streamlit",
        "mcp": "mcp", "pypdf": "pypdf", "docx": "python-docx",
        "psutil": "psutil", "truststore": "truststore",
    }
    for module, distribution in packages.items():
        import_module(module)
        installed[distribution] = metadata.version(distribution)
    from foundry_local_sdk import Configuration, FoundryLocalManager
    from mcp import Client
    from mcp.server.mcpserver import MCPServer
    assert all((Configuration, FoundryLocalManager, Client, MCPServer))
    connection = sqlite3.connect(":memory:")
    try:
        assert connection.execute("SELECT 1").fetchone() == (1,)
    finally:
        connection.close()
    return {"python": platform.python_version(), "os": platform.system(),
            "architecture": platform.machine(), "packages": installed,
            "sqlite": sqlite3.sqlite_version,
            "scope": "Real package imports and SQLite; no model load or download."}


if __name__ == "__main__":
    print(json.dumps(check_environment(), indent=2))
