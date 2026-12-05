"""Package only the existing Space frontend and browser-only demo assets."""

import argparse
from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parents[1] / "welcome-prototype"


def replace_once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise ValueError(f"Space preview expected one match for {old!r}")
    return text.replace(old, new, 1)


def build(output: Path) -> None:
    output.mkdir(parents=True, exist_ok=False)
    dist = ROOT / "dist"
    for name in ("styles.css", "chat-ui.js", "library.js", "source-tabs.js", "planet.js"):
        shutil.copy2(dist / name, output / name)
    (output / "assets").mkdir()
    for name in ("instrument-serif-OFL.txt", "instrument-serif-italic.woff2", "manrope-OFL.txt",
                 "manrope.woff2", "orbit.webp", "planet-clouds.webp", "space-favicon.png", "space-planet.png"):
        shutil.copy2(dist / "assets" / name, output / "assets" / name)
    shutil.copy2(ROOT / "preview" / "preview.css", output / "preview.css")

    api = (dist / "api.js").read_text(encoding="utf-8")
    _, helpers = api.split("export function node(", 1)
    sample = (ROOT / "preview" / "sample-api.js").read_text(encoding="utf-8")
    (output / "api.js").write_text(sample + "\nexport function node(" + helpers, encoding="utf-8")
    app = (dist / "app.js").read_text(encoding="utf-8")
    app = replace_once(app, '"Local workspace"', '"Sample preview"')
    (output / "app.js").write_text(app, encoding="utf-8")

    html = (dist / "index.html").read_text(encoding="utf-8")
    substitutions = {
        '<link rel="stylesheet" href="styles.css">':
            '<link rel="stylesheet" href="styles.css">\n  <link rel="stylesheet" href="preview.css">',
        "Research with your sources": "Interactive preview",
        "Bring your documents, data, and saved web pages into one conversation. Follow the sources behind each answer.":
            "Try sample questions and follow their citations into the Space library.",
        "Start chatting</a>": 'Try sample chat</a>\n        <p class="preview-notice">This demo uses scripted answers. <a href="https://github.com/Ferdaws-c/multi-agentic-rag#before-you-start">Run Space locally</a> for AI and your own files.</p>',
        "Ask about your documents, databases, or saved web pages.": "Choose a sample question to see an answer and its source.",
        "Ask Space about your sources…": "Enter a sample question…",
        "Space can make mistakes. Check the sources.": "Scripted answers from sample documents.",
        "Manage documents, SQLite databases, and saved web pages from one place.":
            "Browse the sample documents used by the preview.",
        "PDF, DOCX, TXT, Markdown, CSV, or JSON · 25 MB per file": "Sample documents",
        "Supported files are indexed locally and stored in your Space library.": "Run Space locally to add and index your own files.",
        "Choose a SQLite file or try the SmartHome products example.": "Run Space locally to connect a SQLite database.",
        "No web pages saved yet.": "Run Space locally to save and search web pages.",
        "Import this configuration into your AI app’s MCP settings.": "The installed Space app generates the MCP configuration.",
    }
    for old, new in substitutions.items():
        html = replace_once(html, old, new)
    (output / "index.html").write_text(html, encoding="utf-8")
    (output / ".nojekyll").touch()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="A new directory for the Pages files")
    build(parser.parse_args().output)
