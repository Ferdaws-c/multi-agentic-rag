# Audit tooling

runtime_verification.py creates a disposable source copy, starts its own loopback Streamlit process, checks readiness and stops that process. It assumes execution from the application root with a working .venv. Do not run it without reviewing its paths and choosing a free port.

build_pdf.py renders the maintained Markdown into the PDF using ReportLab and local Arial fonts. Run from the application root after placing the handover directory at docs/handover and creating output/pdf. It requires ReportLab and macOS font paths. The original audit used the bundled artifact Python; these dependencies are not app runtime requirements. The diagrams/architecture.png is generated from the accompanying Graphviz source.

The original draft-authoring script is excluded from the package to avoid overwriting reviewed Markdown. Edit the maintained reports directly and rebuild the PDF. Do not overwrite baseline or native-result evidence.
