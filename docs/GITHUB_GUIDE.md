# Team GitHub guide

**Push your code to your own branch. Never push code directly to `main`. A pull request can be
merged into `main` only after Mohamad Amer Altesheh (M. Amer, `mhdamer06`) confirms it is ready.**

`main` is the shared, reviewed application. Your member branch is where you commit and push your work.
For the current research milestone, only research and one report are required; this workflow applies
when contributing repository files. Attach or link your report on your existing main Trello task.

## Your branch

| Developer | GitHub | Branch |
|---|---|---|
| Amer | mhdamer06 | `member/amer` |
| Abdelmagied | abodyhf | `member/abdelmagied` |
| Hares | Haris-asl | `member/hares` |
| Nouman | MNoman23 | `member/nouman` |

## From work to review

1. Clone the repository once, then switch to your assigned member branch. Check `git branch --show-current`
   before editing or committing; it must show your member branch.
2. Make the scoped change, run the applicable checks, and review your diff. Commit only intended files.
   Keep secrets, private data, local databases, models and student identifiers out of Git.
3. Push to your member branch. Pushing uploads your work for review; it does not approve or merge it.
4. In GitHub, open a pull request with **base: `main`** and **compare: your member branch**. Link the WBS
   and Trello task, describe the change, and include actual test results, limitations and handoffs.
5. Request review from **M. Amer (`mhdamer06`)** and the task's named independent reviewer where different.
   Fix requested changes on your branch and push them to the same PR.
6. Wait for passing required checks, resolved review discussions, the independent review and
   **Amer's explicit confirmation for the latest commit**. Amer records an Approve review or a clear
   ready-to-merge comment on the PR. A private message, AI claim or passing CI alone is not approval.
7. After those conditions are met, Amer coordinates the merge through the GitHub PR. Until then,
   leave the PR open or in draft. Move the task to Done only after its human acceptance criteria are met.

Example for Abdelmagied; use your own branch from the table:

```sh
git clone https://github.com/Ferdaws-c/multi-agentic-rag.git
cd multi-agentic-rag
git switch member/abdelmagied
git branch --show-current

# After editing and checking your files:
git status
git diff
git add path/to/your-changed-file
git commit -m "WBS 4.4: describe the actual change"
git push origin member/abdelmagied
```

Replace the example file path and WBS with your actual files and task. Do not run `git push origin main`,
force-push shared history, or merge locally and push to `main`. If your push is rejected or a merge
conflict appears, preserve your work and coordinate with Amer; do not bypass review.

## Amer's own changes and new commits

Amer cannot provide the independent approval for his own changes. Nouman or Abdelmagied must review
and approve them; Amer then records integration readiness before coordinating the merge.
Security-sensitive changes also need the relevant security review. Hares performs actual manual QA
when required by the delivery; Ferdaws retains scope, sprint and release approval.

If any code changes after approval or readiness confirmation, rerun applicable checks and request
fresh confirmation for the new commit. The setup PR also needs human review before it is merged.
AI assistants must never invent Amer's confirmation or merge on behalf of reviewers.

## Current enforcement limit

**Windows checks (Python 3.12)** is a mandatory CI gate. Do not merge if it fails or has not run.
The macOS compatibility job also runs the full suite without ignoring failures. CI uses scripted
models; review the separate real-Windows inference evidence as well. The November 7 API check
returned HTTP 403 for private-repository branch protection on the current plan. This limitation
does not authorize bypassing the Windows gate or the human review rules.

GitHub currently reports that the saved `main` protection settings are **not enforced** for this
private repository on its current plan. These are mandatory team rules even if GitHub displays a
push or merge button. The guide does not claim that direct pushes are technically blocked.
