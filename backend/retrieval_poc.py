"""WBS 3.1: deterministic lexical TXT retrieval, without generation or external services.

The selected directory is explicitly authorized by the caller. Resolved path checks and bounded
reads catch common accidental escapes; this is not a sandbox for hostile concurrent file mutation.
"""
import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re
from typing import Iterable

MAX_BYTES = 1_048_576
MAX_FILES = 50
MAX_QUERY = 2_000
CHUNK_CHARS = 1_200
STOP_WORDS = frozenset("a an the is are was were when what which who how do does to of in on and or for with".split())


@dataclass(frozen=True)
class Evidence:
    """A returned passage is tied to a source version and exact paragraph character range."""
    evidence_id: str
    source_id: str
    source_type: str
    title: str
    locator: str
    content_hash: str
    snippet: str
    overlap_score: float


def tokens(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.casefold())) - STOP_WORDS


def passages(text: str) -> Iterable[tuple[str, str]]:
    """Split blank-line paragraphs, retaining 1-based offsets within normalized paragraphs."""
    paragraphs = re.split(r"\n\s*\n", text.replace("\r\n", "\n"))
    for number, paragraph in enumerate(paragraphs, 1):
        paragraph = paragraph.strip()
        for offset in range(0, len(paragraph), CHUNK_CHARS):
            chunk = paragraph[offset:offset + CHUNK_CHARS]
            yield f"paragraph {number}, characters {offset + 1}-{offset + len(chunk)}", chunk


def retrieve(source_root: Path, query: str, limit: int = 3) -> list[Evidence]:
    """Read only immediate TXT sources under the caller-selected directory and rank overlap."""
    if not query.strip() or len(query) > MAX_QUERY:
        raise ValueError("Question must contain 1 to 2000 characters.")
    if not 1 <= limit <= 10:
        raise ValueError("Result limit must be between 1 and 10.")
    root = source_root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Select a source directory.")
    files = sorted(root.glob("*.txt"))
    if len(files) > MAX_FILES:
        raise ValueError("Select at most 50 TXT files for this prototype.")
    terms = tokens(query)
    results: list[Evidence] = []
    for selected in files:
        resolved = selected.resolve(strict=True)
        if not resolved.is_relative_to(root) or not resolved.is_file():
            raise ValueError("A selected source escapes the approved root or is not a file.")
        # Bound the read itself, not just stat(), so size changes cannot cause unbounded allocation.
        with resolved.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("A TXT source exceeds the 1 MiB prototype limit.")
        try:
            content = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("A TXT source is not valid UTF8.") from exc
        digest = hashlib.sha256(data).hexdigest()
        relative = selected.relative_to(root).as_posix()
        source_id = hashlib.sha256(relative.encode()).hexdigest()[:16]
        for locator, snippet in passages(content):
            overlap = len(terms & tokens(snippet))
            if not overlap:
                continue
            evidence_id = hashlib.sha256(f"{source_id}:{digest}:{locator}".encode()).hexdigest()[:20]
            results.append(Evidence(evidence_id, source_id, "txt", relative, locator, digest,
                                    snippet, overlap / len(terms)))
    return sorted(results, key=lambda e: (-e.overlap_score, e.title, e.locator))[:limit]


def main() -> int:
    parser = argparse.ArgumentParser(description="Local lexical TXT passage retrieval; no generated answers.")
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--query", required=True)
    parser.add_argument("--limit", default=3, type=int)
    args = parser.parse_args()
    try:
        evidence = retrieve(args.source_root, args.query, args.limit)
    except (OSError, ValueError):
        # Do not expose absolute private paths or parser internals in user-facing error output.
        print(json.dumps({"status": "failed", "message": "Check the selected root, UTF8 TXT files, size and query limits."}))
        return 2
    print(json.dumps({"stage": "lexical_retrieval_proof_of_concept",
                      "status": "evidence_found" if evidence else "no_evidence",
                      "answer": None, "evidence": [asdict(e) for e in evidence]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
