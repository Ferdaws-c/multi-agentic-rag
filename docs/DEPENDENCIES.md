# Dependency register and handoffs

~~~mermaid
flowchart LR
 R["2.1 and 2.4 research"] --> C["3.1 contracts"]
 C --> D["4.3 sources"]
 C --> U["4.4 interface"]
 D --> CORE["4.2 local RAG"]
 CORE --> I["4.5 integrated MVP by Nov 1"]
 U --> I
 I --> QA["5.2 independent QA"]
 I --> A["4.6 agents from Nov 9"]
 I --> M["4.7 MCP and approved web"]
 A --> Q3["5.3 and 5.4 quality/security"]
 M --> Q3
 Q3 --> RC["7.1 candidate"]
 RC --> F["5.5 and 5.6 final evidence"]
 F --> PM["1.4 PM acceptance Nov 22"]
~~~

Amer defines contracts for Abdelmagied and Nouman on October 25. Nouman hands tested source adapters
and provenance to Amer; Amer supplies one runnable exact version to Hares; Hares routes reproducible
defects to owners and retests fixes. Nouman reviews boundaries and Amer independently reviews his
connectors. PM receives evidence and makes management decisions.

Exact prerequisite IDs are in plan.json and every task. Dependency acceptance is finish-to-start;
labelled mocks and preparatory cases may permit safe earlier work. Mocks never prove real integration.

External dependencies: invitation acceptance, confirmed Trello profiles, available hardware/model
artifacts, legitimate full standards access for clause-level analysis, academic format and explicitly
approved public domains. Each blocked handoff names its owner, next action and checkpoint.
