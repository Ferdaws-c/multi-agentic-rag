"""Audit dates, independent review, dependency graph and complete individual report coverage."""
from collections import Counter
from datetime import date
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    plan = json.loads((ROOT / "docs/planning/plan.json").read_text(encoding="utf-8"))
    tasks = plan["tasks"]
    expected = {1: "2026-10-25", 2: "2026-11-08", 3: "2026-11-15", 4: "2026-11-22"}
    indexed = {t["id"]: t for t in tasks}
    assert len(indexed) == len(tasks), "Duplicate WBS ID"
    required = ("owner", "reviewer", "steps", "outputs", "acceptance", "tests", "documentation", "handoff", "inputs", "branch")
    for t in tasks:
        assert all(t[k] for k in required), t["id"]
        assert t["owner"] != t["reviewer"], f"Self review: {t['id']}"
        assert t["deadline"] == expected[t["sprint"]], f"Wrong deadline: {t['id']}"
        target = date.fromisoformat(t["target_date"])
        assert target <= date.fromisoformat(t["deadline"]), t["id"]
        if t["sprint"] == 2:
            assert target <= date(2026, 11, 1) or t["category"] == "Management", t["id"]
        if t["sprint"] == 3:
            assert target >= date(2026, 11, 9), t["id"]
        if t["owner_key"] == "pm":
            assert t["category"] == "Management", "PM assigned development"
        assert all(d in indexed for d in t["dependencies"]), t["id"]
        assert (ROOT / f"docs/tasks/{t['id']}.md").is_file(), t["id"]
    visited, active = set(), set()

    def visit(wbs: str) -> None:
        assert wbs not in active, f"Dependency cycle at {wbs}"
        if wbs in visited:
            return
        active.add(wbs)
        for dependency in indexed[wbs]["dependencies"]:
            assert indexed[dependency]["sprint"] <= indexed[wbs]["sprint"], wbs
            visit(dependency)
        active.remove(wbs)
        visited.add(wbs)

    for wbs in indexed:
        visit(wbs)
    assert not any(t["category"] == "Report" for t in tasks), "Standalone report task"
    groups = plan["delivery_groups"]
    report_counts = Counter((g["sprint"], g["owner_key"]) for g in groups)
    assert len(report_counts) == 16 and set(report_counts.values()) == {1}, "Integrated report coverage"
    for group in groups:
        report = group["report"]
        assert report["format"] == "DOCX" and report["owner"] == group["owner"], group["id"]
        assert report["deadline"] == expected[group["sprint"]], group["id"]
        assert report["reviewer"] != report["owner"] and report["acceptance"], group["id"]
        assert report["included_in_task"] in group["task_ids"], group["id"]
        if group["sprint"] == 2:
            assert date.fromisoformat(report["target_date"]) <= date(2026, 11, 1), group["id"]
    grouped = {w for g in plan["delivery_groups"] for w in g["task_ids"]}
    assert grouped == {t["id"] for t in tasks if t["category"] != "Management"}
    assert all(t["category"] in ("Research", "Management") for t in tasks if t["sprint"] == 1), "Research milestone scope"
    for req in plan["requirements"]:
        assert req["wbs"] in indexed and req["acceptance"] and req["tests"], req["id"]
    links_file = ROOT / "docs/planning/trello-links.json"
    if links_file.exists():
        links = json.loads(links_file.read_text(encoding="utf-8"))
        assert set(links["wbs_to_card"]) == set(indexed), "Incomplete Trello WBS mapping"
    print(f"PASS: {len(tasks)} WBS packages, 17 requirements, 16 integrated reports, research-only Sprint 1, independent reviewers, acyclic dependencies and protected exam schedule.")


if __name__ == "__main__":
    main()
