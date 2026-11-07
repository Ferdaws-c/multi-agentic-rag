# Application and connector contract draft

Version 0.1, awaiting Amer Nouman and Abdelmagied review. These are proposed endpoints, not running routes.

- GET /api/v1/health: safe status and local model availability.
- POST /api/v1/sources: selected local source, host-validated root type size.
- GET /api/v1/sources: approved IDs type title indexing state safe errors.
- POST /api/v1/questions: request_id question selected_source_ids web_enabled (false).
- POST /api/v1/questions/{id}/cancel: cancel a bounded request.
- DELETE /api/v1/sources/{id}: explicit local index removal; retention semantics need review.

Question response: contract_version request_id status answer citations warnings safe_error.
Status: answered, no_evidence, insufficient_evidence, conflicting_evidence, denied, failed.
Answer is nullable when not supported. Citations are evidence records actually retrieved.

Citation fields: evidence_id source_id source_type title locator snippet content_hash source_version
public_url (web only) retrieved_at (web only). Source locator must resolve to actual content.
Error fields: code user_message retryable. Codes: invalid_source unsupported_format limit_exceeded
denied model_unavailable parse_failed timeout cancelled internal_error. UI errors exclude private
absolute paths secrets and raw tracebacks.

Connector interface: list_authorized_sources(context); retrieve(query, selected_source_ids, limits,
policy) -> evidence[]; read_evidence(evidence_id, policy). Database tools receive fixed query names
and validated parameters, never raw model SQL. Web tools accept approved public URLs or separately
authorized public queries, never local content.

MCP mapping requires verified negotiation lifecycle and tools; local signatures alone are MCP-like.
Contract tests cover success missing/conflicting evidence invalid citation denied source missing
model parse failure timeout and cancellation. Breaking changes need ADR and affected-owner review.

## Implemented Space internal index contract - candidate PR #3

This is separate from the proposed HTTP routes above. The derived SQLite index stores one
embedding identity: exact variant ID, dimensions, index format and chunker version. Actual Foundry
clients identify their selected variant with `model_id`; wrappers must forward it. An unknown or
changed identity requires complete re-embedding from preserved sources before incremental writes.
Rows and identity metadata commit together; concurrent identity changes abort publication.
Semantic retrieval validates metadata and rows from one read snapshot. Exact-text retrieval can
remain available without comparing incompatible vectors. MCP explicitly labels such a fallback.

`ModelSetupError` and `IndexCompatibilityError` carry display-safe recovery instructions. No raw
native model exception is presented by load/embedding operations. External question/citation and
source-permission contracts are unchanged. See [the fix](../WINDOWS_EMBEDDING_FIX.md); owner review
and independent acceptance remain pending.
