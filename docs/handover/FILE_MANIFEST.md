# File manifest and source handover

## Snapshot identity

Git HEAD: `170920a0483a740800071daca72c9f6aa5f477ed`. The inspected working content includes uncommitted/untracked additions and differs from HEAD. Source snapshot identity (SHA-256 of the canonical sorted file-to-hash mapping): `941305612048bccee3382b98b94ca89c713b227014c03e65c410137ea7be331b`.

The source archive preserves the following 67 current source/config/test/sample/documentation files. No application byte was changed in this preserved snapshot during final regression verification. Markdown reports and raw evidence are packaged separately under handover/. The PDF and package hashes are in the accompanying checksums.sha256 file; an artifact cannot contain its own final checksum without a circular dependency.

## Included source files

| Relative source path | Bytes | SHA-256 |
|---|---|---|
| .gitignore | 1358 | 8715a623d622c2ca9127c164c046d3eb5a3dda3d34b5cda634756aa73b2a100b |
| .streamlit/config.toml | 262 | 36e12fff0c67fe60e5844cc027b3b2541ef3cd5556f643eced2def67d6707984 |
| DEMO_SCRIPT.md | 4830 | 945054e00cc3178f89a7c4250f7bd0fcde0007b61cd719d5791022b3ad8fc736 |
| DOCUMENTATION.md | 5046 | 9effb0a9c025e2ada2e806e9b1cc57850937cccedac4e098133c9b4e8bc1e33c |
| LOCAL_SETUP.md | 6332 | 78418868fb34002f383ede99426a1f69639426d79af545481fc250e9d4e8fc4f |
| PROJECT_REPORT.md | 6296 | e40a1b1811f844f3f81b614d8a62fd24da48c2337ea3ea5cd3071aa87807d121 |
| README.md | 14977 | 055659cb53f2765cc98a59d3713226618e6661b2c6a9425ba8235e9947966314 |
| agent_roles.py | 46884 | 7130b6027d0f1938f6ceb9f895b17a1ceec82273b2d59783dc4bdd00b46eaac4 |
| agent_sql_validation.py | 4600 | 1f1420dacc7ff96d00c5719f3c001168f4a3561fd477a860d9074f9332018c49 |
| agentic_evaluation.py | 22407 | 1333433e159eb95090cc9bfdfcddce3fff3478b52a8cfdc6e5732eb745b9dabb |
| app.py | 48117 | 5aaddd0a984c3abcc1375816cf46092553c763902a1ba92ef2ce963862a0f7bf |
| app_styles.py | 29178 | 6af8fedec1c362564a6350e45d0871e7d1ffd813687a3ce9f6a2ccbb64379d84 |
| cancellable_chat.py | 3261 | dd9c37aa59261f220783c8894d80a5c7a4288a51d41e101996ea448ab603c041 |
| chat_history.py | 9165 | 8cca431f4da8bdad7427d7f05b3d4e3aa60c508edf04397c560e01f41def5984 |
| chat_jobs.py | 3486 | e2f766882f8415e0d7068dac6afb4fc949ae0a7f303e5845199052804785755e |
| chat_uploads.py | 1976 | 5b700676e2dadbd4492fe52f49be2e6eb2396f6a00f862ab8d3bf867d4a04ef7 |
| connections_ui.py | 12504 | 8c40c01cdf8079f73c3889610ee04b131bbc9406ac0ea19fa7302d29922ae77b |
| database_evidence.py | 9544 | e9154127d136cba63402e261825b07cdf377581d41844e2f59ab326b15180754 |
| docs/CONNECTED_RESEARCH.md | 19571 | 129225292420475b8f3491e539e49e933e1afc49b4ab57b108edba450c464490 |
| docs/TEACHER_DEMO.md | 12237 | 79fdaca336808b790a499c2638306bb87360b4e066a9b4803e1c22a6145dd8d0 |
| docs/TEACHER_REQUIREMENTS.md | 8467 | 181b56c54a7bc75a878b9a122df45e37bc9e2a0a53f4b4b4e1b86129052f7053 |
| docs/VALIDATION.md | 4235 | 2f7bb0caaa4f61dee7145486b3c31c70574fce3db44eaf1fbc2caa8542685958 |
| feature_grounding.py | 2055 | 98634e13fdc026deb8a9d2ddda4731cf7235eae00119dfa878b003065dcd9a95 |
| ingest.py | 26622 | f24aab3edadb3c29228029f3195961c436a2b1ad251ac9d9c5319c5de64a9073 |
| model_compat.py | 7033 | 19bc979a675d433155482b89fd75faa611edfb2bf3fba7a427112d96cf529be1 |
| rag_core.py | 50411 | d63db8267e1263565c16648a4059e6678a0a14462d92ed04570234bb0b32e094 |
| requirements-local.lock.txt | 1061 | 62a09299cd4c6c9aafc4bb4077d674ac875dff85b3c64f2602729d5b6c4d768f |
| requirements.txt | 129 | 90bb848b5155a4e41d808e84c136775f0680294ff6140152c194fbfed413e355 |
| research_workflow.py | 51627 | 10489a0887bbd87da332078e2a8eff299e0eafa6e37a85f06158fb9cce6c5b4b |
| sdk_utils.py | 13247 | 5cc6b7bc98f32794fee465c9faf164a9fc256d544efc9848d6393efabec07d0b |
| source_connections.py | 23226 | 659d8229e5d5ccb98555f5b4437256070416a0e21b86d3b241a95cba29a09673 |
| source_documents/faq.txt | 1755 | fd307bb84c4ff2c6313c1dd51acfcbab377adbfc7e7ce8952ae39f6c84e2c047 |
| source_documents/setup_guide.txt | 2057 | cbef08eae6fda673ff121edbb16af2b81dca1cdc8ce7c053d3c9d59d7931bef0 |
| source_documents/specifications.txt | 1621 | a4c6d092dbc2222869be37ed62e669733d69baeb7a36dc08f09fe75243f64f9b |
| source_documents/troubleshooting.txt | 2353 | 4b69d91aef2d1035a14381771616c126f53b3519afa8191efe7a659ab6787d7c |
| source_documents/warranty.txt | 1776 | 704080fbd17c7f1e42eae16ab6ad2049f1f65f832b1151830dd5a1cf643e0f90 |
| space_mcp.py | 21651 | 2182e17dd44678e7f9c8eeede85e6d2184eb3511b9214a4a67dfea0d9d82aaff |
| start.command | 221 | 7b975ed309d3766218f041fff4f9db1f62e91888c0769b62507fc99f5df9d782 |
| test_suite.py | 12066 | 0c3a7b381d779bd07766dc422732bf1ebb9359db40c0df72b2b78ec0956209f1 |
| tests/test_agent_roles.py | 52973 | b8469bca481c43063d121e4965ce16ef6f20a80d356e126aad512b2c14ffb362 |
| tests/test_agent_sql_validation.py | 5791 | 3d185851fdf96692aa6b4f3be33709fc3c0a53ab88a828f7116a3c713102e6aa |
| tests/test_agentic_evaluation.py | 10128 | a5964f157067698e22b027a18f5fc7fbd855f75ae3dfbe003c5f700d01e671c4 |
| tests/test_agentic_workflow.py | 15133 | 31e123fbfc9d8a72abb8ced0ec2297e6e90a08d8b89c076c48ebc57e0575288d |
| tests/test_agentic_workflow_edges.py | 13122 | 9fbb2d005ea1e38e44e2a5731ab52526ce4c56b435f87f9ee173f0ace167e11f |
| tests/test_app.py | 43647 | dc08946bc45f56509f970c91b8121a6a794005088af249334f8d346043c4159c |
| tests/test_cancellable_chat.py | 4728 | 34d9b4ae3ca5cd0a68991490422121531b63fa270c6ee3e191cd5c5d791a2a98 |
| tests/test_chat_history.py | 6756 | 1603336639f8a12ba2701c3300e32e7c405840f4c0ce15e938dd143ffc6a9c13 |
| tests/test_chat_jobs.py | 4621 | 6a7624b160bc1a2e5720339767c7284bbdb5a6e31889ae60339a82a65aea5960 |
| tests/test_chat_uploads.py | 3079 | 26ad0390e6159216d0bfe6cabf8e6000a01d57e8220f23f2af5e91a404994b71 |
| tests/test_connections.py | 9330 | dc840a12ad4ed88834641f7854d708b9237569416571b3080e2a135fe1ba3354 |
| tests/test_database_aggregate.py | 11639 | ee09933f1170febc1e105a8fe2799edc48d59ee15010bc2c3468bc4a7a80e556 |
| tests/test_database_evidence.py | 4319 | d13ce8d4e875b241d0defb1bff98a627f1888abe3dd3e6e29f16f394de0a5ed5 |
| tests/test_database_source_scope.py | 3095 | bc223b46e58522695abcc35206961df28137c9680e6a80cc3867d02e7e7cbed3 |
| tests/test_evaluation.py | 6351 | b36d436ad722d38237261aa111735331ec38ac2672974abbdc726b577588fdac |
| tests/test_evidence_provenance.py | 7258 | 99ebe27a1617e0b68500ca9dead7fd3b6f13d6274484776cdb80b420159d92d5 |
| tests/test_ingest.py | 14579 | ef52b42a76e9b3f3cce521020473fe715e0eda5c5dae0d428e6357bacd20aed9 |
| tests/test_mcp_semantic.py | 13717 | 6e54eea5cce09a3ade5034ea39895c92e9c7162195a2ed06b456540d43eb6cbd |
| tests/test_model_compat.py | 6985 | f8df3204f31850f75d375b8d72f663120ec567005009b6e1506628789d18dcd7 |
| tests/test_named_web_scope.py | 9878 | 35db401050a00fd9d92bb7d0429a22b8d2fe75bf0a1162a759cbf1682ed41c8c |
| tests/test_natural_source_routing.py | 9449 | 05443666f987eab9e7332cd5547ec7b7045b6094ba5cd861968de95aa6a50dda |
| tests/test_rag_core.py | 31843 | 5dfe429f16a20c57c42e41db19ea8630041020b0f205f7a5d1b9225d4e704663 |
| tests/test_research.py | 9272 | f144edaac2fc94c90c5cfa4b4d3738c92ecf49253deec60733de7ba0e0b1f16d |
| tests/test_retrieval_query_normalization.py | 12250 | 3ce8dbf481cc91ab989413862e0295754d1387586b1beafe57b8ce32cbfac48e |
| tests/test_sdk_utils.py | 7676 | 102c7f2c60889c5188fa054562ad24832f8ca437617e14cee6dbec36d5c91aa9 |
| tests/test_smollm3_integration.py | 4991 | ca5ba0fbe10021639e9bcf8076126cb876a8147d9c7589f0ef3f374748d0adce |
| tests/test_web_source_scope.py | 9153 | 11352468edca67d98b23a924f90981a74dfb0f9509d5f1147f5023c98cf591fb |
| web_sources.py | 7103 | a47ddf1ccd345264fc9ce59bcb3735a783e8c5c695007eee0ae87a58624d335d |

## Packaging decisions

Included: current Python source, tests, dependency manifests/local lock, Mac launcher, nonsecret Streamlit theme/configuration, public synthetic sample TXT documents, current/legacy top-level docs, handover Markdown, diagrams and evidence. Legacy docs are retained as provenance and may contain claims superseded by this report.

Excluded: chat_history.db, knowledge_base.db, connected_sources/ and private operational datasets; .venv, native binaries, model weights, caches, scratch logs, unrelated design images and raw .git objects. Initial/final source manifests and a sanitized commit log preserve version evidence. Database schemas and example fixtures are in ingest.py, chat_history.py and source_connections.example_database; no real data is required to recreate them.

No compiled application executable exists to hand over. Rebuild the derived index and acquire model artifacts using section 08. Full historical Git blobs are withheld because the history references private source documents; the local authorized repository remains the history source. A reviewed project license and exact model licensing/identity remain open.
