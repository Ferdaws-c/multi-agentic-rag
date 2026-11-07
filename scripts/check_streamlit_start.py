"""Start the actual PowerShell launcher on Windows; check loopback HTTP readiness.

No model is loaded and no browser session is exercised here. Native/browser
acceptance is recorded separately. Only this script's process tree is stopped.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("scratch/windows-startup.json"))
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("This check exercises the Windows PowerShell launcher.")
    result = {"scope": "Actual PowerShell launcher and HTTP readiness; no model inference or browser automation.",
              "isolated_workspace": True}
    with socket.socket() as bound:
        bound.bind(("127.0.0.1", 0))
        port = bound.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="space Windows startup ") as directory:
        workspace = Path(directory).resolve()
        assert workspace.parent == Path(tempfile.gettempdir()).resolve()
        for source in ROOT.glob("*.py"):
            shutil.copy2(source, workspace / source.name)
        shutil.copy2(ROOT / "start.ps1", workspace / "start.ps1")
        (workspace / ".streamlit").mkdir()
        shutil.copy2(ROOT / ".streamlit/config.toml", workspace / ".streamlit/config.toml")
        powershell = shutil.which("powershell.exe")
        if not powershell:
            raise RuntimeError("Windows PowerShell was not found.")
        with (workspace / "startup.log").open("w", encoding="utf-8") as log:
            process = subprocess.Popen([powershell, "-NoProfile", "-File", str(workspace / "start.ps1"),
                "-PythonExecutable", sys.executable, "-Port", str(port), "-Headless"],
                cwd=ROOT.parent, stdout=log, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise RuntimeError("Launcher exited before HTTP readiness.")
                    try:
                        with urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=1) as response:
                            health = response.read().decode()
                            if response.status == 200 and health == "ok":
                                result.update(status="Pass", http_status=200, health=health)
                                break
                    except OSError:
                        pass
                    time.sleep(.25)
                else:
                    raise RuntimeError("Streamlit did not become ready within 30 seconds.")
            except Exception as exc:
                result.update(status="Fail", error=f"{type(exc).__name__}: {exc}")
            finally:
                if process.poll() is None:
                    subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                    process.wait(timeout=10)
        if result.get("status") != "Pass":
            result["startup_log"] = (workspace / "startup.log").read_text(encoding="utf-8", errors="replace")[-4000:]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result.get("status") == "Pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
