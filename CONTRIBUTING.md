# Contributing

Read AGENTS.md, your task, architecture, WBS, requirements, contracts and relevant ADRs before coding.
Use assigned member branches. The proposed foundations PR needs independent human review before main merge.
Never push code directly to main. Every merge into main requires a PR and M. Amer (mhdamer06)'s
explicit confirmation for the latest commit, in addition to independent review and passing checks.
Read the [team GitHub guide](docs/GITHUB_GUIDE.md) for the steps and branch names.
Ferdaws manages scope and acceptance and is not a programmer on this project.

Each PR explains concrete behavior WBS requirement Trello links contracts actual tests security docs
limitations and handoff. Make small scoped changes. Use commit subjects such as "WBS 4.3: validate sources".
Never commit IDs, secrets, private corpora, local databases, models or environment files.

Amer reviews integration; Nouman reviews security-sensitive changes. Nouman or Abdelmagied reviews
Amer; Amer reviews Nouman's connectors. Hares independently tests exact runnable versions.
Request at least one independent approval, passing checks and resolved discussions before merge.
Amer's own changes require Nouman or Abdelmagied's independent approval and Amer's separate
integration-readiness confirmation. Code changes after approval require fresh checks and confirmation.
Never self-approve, force-push shared history or treat AI handoff as acceptance.

Run python -m unittest discover -s tests -v and python scripts/audit_plan.py.
Add meaningful changed-behavior tests. Pin approved new dependencies and record licenses.
Add dependency/frontend scanning when those components actually exist.
If the GitHub plan cannot enforce protection, these remain manual team rules, not technical restrictions.
