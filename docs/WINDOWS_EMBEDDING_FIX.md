# Windows embedding provider fix

Follow-up: [Space workflow fixes](SPACE_WORKFLOW_FIXES.md) add working Windows GPU dependency
search paths, auto startup and actual GPU/browser evidence. The original diagnosis and test
limitations below describe the earlier PR #3 run and remain preserved.

WBS 4.2 / 4.3 / 4.5 / 5.2. Branch: `codex/fix-windows-embedding-provider`.
This follows the Windows-first candidate in PR #2. Amer reviews integration; Nouman reviews
runtime/index safety; Hares independently checks the actual UI. Ferdaws approves delivery.

## Root cause

The Windows catalog preferred the cached `qwen3-embedding-0.6b-cuda-gpu:1` model even though
`CUDAExecutionProvider` was not registered. The previous `auto` path trusted that catalog
choice. A failed optional provider registration was logged, but the GPU choice remained.
The explicit CPU launcher setting avoided the error; direct launches in auto mode still failed.

Actual machine: Windows 10 Pro build 19045, x64, Python 3.12.14, i5-11400H, approximately
16 GB RAM, RTX 3050 Laptop GPU. Installed: standard `foundry-local-sdk==2.2.1`, not WinML.
Foundry reported CUDA and WebGPU as discoverable but unregistered. Its CUDA registration
attempt returned unsuccessful after a native DLL load error 126. Having a GPU and cached
GPU weights is therefore insufficient on this configuration.

## Corrected selection and errors

- `auto` checks Foundry's actual EP registration, prefers a compatible GPU/NPU variant and
  otherwise selects the CPU variant of the **same configured alias**.
- CPU is built into this runtime and is not listed among optional discoverable EPs.
- `RAG_MODEL_DEVICE=cpu` remains an explicit CPU request; the Windows launcher's safe default
  stays CPU. Set it to `auto` before launch to use compatible registered acceleration.
- If a registered accelerator still fails to load, one CPU retry is allowed. If neither
  works, Space displays a setup/restart error rather than the native exception.
- No CPU/registered accelerator variant means a clear setup error. No other embedding model
  alias is silently substituted. Model loading and embedding generation report safe errors.

## Index compatibility and source safety

The old index did not record its embedding model. It is unsafe to assume that different
CPU/GPU quantizations produce interchangeable vectors, even with the same alias and length.
The new index stores the exact model variant ID, vector dimensions, index format and chunker.

When an upload encounters an unknown/different embedding identity, it rebuilds the complete
derived index from the original library files. The existing index is replaced only after all
files have been read, embedded and checked. Rows and metadata commit in one SQLite transaction.
A competing writer is detected before publication. Failed rebuilds preserve the previous index.
Missing indexed originals block migration with recovery instructions; they are not silently dropped.
Original source files are never deleted by a rebuild. Existing upload failure rollback remains.

Semantic queries check the identity and dimensions against the same SQLite snapshot as their
passages. An incompatible index asks for **Library > Refresh index**. MCP preserves the model ID
through its vector-checking adapter. Its existing keyword fallback remains explicitly labelled;
it never compares embeddings from a known different model.

For an older index, keep every original in `source_documents/`, restart the reviewed fix and
choose **Refresh index**, or upload a document to trigger the safe full migration. Back up an
important library before maintenance. Do not delete source files to fix a model error.

## SDK / WinML decision

No dependency changes. The standard and WinML SDK distributions are mutually exclusive.
The installed standard 2.2.1 SDK and Windows lock already support the tested CPU path.
The published WinML distribution reviewed here is 1.2.4 with a different native dependency/API
generation; it is not a drop-in replacement for this pinned 2.2.1 environment.

`discover_eps()` reports optional providers and `is_registered`; discoverability is not readiness.
`download_and_register_eps(["CUDAExecutionProvider"])` explicitly acquires/registers that EP.
Its result and subsequent registration state must be checked. Never pass an empty list intending
to do nothing: the installed SDK treats it as a request for all discoverable EPs.

Windows ML's generic CPU/DirectML support and hardware-specific GPU/NPU EP support have different
OS requirements. Microsoft's current Foundry Windows quickstart targets Windows 11 24H2; Windows
ML's hardware-specific acceleration requires build 26100+. This laptop is build 19045. This does
not establish that all WinML CPU/DirectML use is impossible on Windows 10. WinML has not been
validated here and was not installed. A future migration needs its own environment, OS/driver
checks, package compatibility and native acceptance tests. Do not mix SDK variants to repair CUDA.

Primary references, reviewed 7 November 2026:

- [Microsoft Python SDK: variants and EP management](https://github.com/microsoft/foundry-local/blob/main/sdk/python/README.md)
- [WinML package and exclusive installation policy](https://pypi.org/project/foundry-local-sdk-winml/)
- [Windows ML system and EP requirements](https://learn.microsoft.com/en-us/windows/ai/new-windows-ml/overview)
- [Current Foundry Windows quickstart](https://learn.microsoft.com/en-us/windows/ai/foundry-local/get-started)
- Installed 2.2.1 SDK source: `foundry_local_manager.py`, `imodel.py`, `model_info.py` and `openai/embedding_client.py`.

## Verification

See [the fix evidence](evidence/windows-embedding-fix/README.md). Scripted regression tests
and native downloaded-model checks are recorded separately. No failing assertion was removed.
The actual native checks use disposable synthetic sources and the already downloaded model.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/audit_plan.py
$env:RAG_MODEL_DEVICE = 'auto'
.\.venv\Scripts\python.exe scripts/verify_native_components.py
.\.venv\Scripts\python.exe scripts/verify_windows_upload.py
```

The upload script uses Streamlit's actual `UploadedFile` type and Space's attachment handler,
then verifies DOCX indexing, legacy migration, preserved original bytes and semantic retrieval.
It is **not** a completed browser file-picker test. Browser automation was stopped after an
extension file-access limitation and a Windows URL-verification safety block. Hares must repeat
Library upload/refresh and chat attachment upload manually on the reviewed commit.

This fixes provider selection and guards embedding compatibility. It does not resolve or regrade
the previously recorded broader native-agent evaluation failures (4/7 in PR #2).
