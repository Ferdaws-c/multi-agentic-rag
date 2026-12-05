# About Space

Space is a local research workspace. Ask questions about your documents, SQLite databases, and saved web pages, then open the sources behind each answer.

[**Try the Space preview on GitHub Pages**](https://ferdaws-c.github.io/multi-agentic-rag/). Explore sample questions, citations, and the Library. The preview uses scripted answers. Follow the setup below to run the AI locally with your own files.

[Windows setup](#windows) · [macOS setup](#macos) · [Try a question](#try-your-first-question) · [Add your files](#add-your-own-sources)

![Space welcome screen with the Start chatting button](docs/about/space-welcome.png)

## Before you start

- Install **Python 3.12** using the 64-bit Windows installer or the macOS universal2 installer. The macOS instructions are for Apple silicon Macs.
- Sign in with a GitHub account that has access to the private project repository.
- Keep an internet connection and several gigabytes of free disk space for the initial dependency and model downloads. Space runs its AI models on your computer and requires no cloud API key.

[Get the Python 3.12 installers](https://www.python.org/downloads/release/python-31210/)

Open the project on GitHub, select **Code → Download ZIP**, then unzip the download. Open the extracted folder that contains `README.md` and `ingest.py`. If you already cloned the project, use that folder. [Open the Space repository](https://github.com/Ferdaws-c/multi-agentic-rag)

## Windows

1. Open the project folder in **File Explorer**. Click the address bar, type `powershell`, and press Enter. Run these commands in the PowerShell window that opens.

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-windows.lock.txt
   ```

2. Index the included sample documents and start Space. Keep PowerShell open while you use the app.

   ```powershell
   .\.venv\Scripts\python.exe ingest.py
   .\start.ps1 -Web
   ```

3. Open [Space in your browser](http://127.0.0.1:8502/), then select **Start chatting**.

If PowerShell blocks `start.ps1`, start the web app with `.\.venv\Scripts\python.exe welcome-prototype\workspace_backend.py`. For later launches, open PowerShell in the project folder and run `.\start.ps1 -Web` or the equivalent Python command.

## macOS

1. Open **Terminal**. Type `cd` followed by a space, drag the project folder from Finder into the Terminal window, and press Return. Then run these commands.

   ```sh
   python3.12 -m venv .venv
   .venv/bin/python -m pip install -r requirements-local.lock.txt
   ```

2. Index the included sample documents and start Space. Keep Terminal open while you use the app.

   ```sh
   .venv/bin/python ingest.py
   ./welcome-prototype/start.command
   ```

3. Open [Space in your browser](http://127.0.0.1:8502/), then select **Start chatting**.

If Terminal reports that the launcher cannot run, use `.venv/bin/python welcome-prototype/workspace_backend.py`. For later launches, open Terminal in the project folder and run `./welcome-prototype/start.command` or the equivalent Python command.

## Try your first question

1. Ask **Can I use the SmartHome Hub without an internet connection?** The sample documents are ready after indexing.
2. Click **FAQ · faq.txt** below the reply to see the passage behind the answer. The first question may take longer while the chat model downloads or loads.

![Research chat with a cited answer about using SmartHome Hub offline](docs/about/space-chat.png)

## Add your own sources

1. Open **Library** below **New chat**.
2. Under **Documents**, click **Add files** and choose a TXT, PDF, DOCX, Markdown, CSV, or JSON file up to 25 MB. Wait until its status says **Indexed**. You can also import a SQLite file in **Databases** or save a public HTTPS page in **Web pages**.
3. Return to **Chat** and ask about your source.

![Space Library open to the Documents tab with a sample file preview](docs/about/space-library.png)

Press **Ctrl+C** in PowerShell or Terminal to stop Space. If the browser says it cannot connect, check that the launch command is still running and that you opened port `8502`.

[Windows troubleshooting](docs/WINDOWS_SETUP.md#common-problems) · [macOS setup details](LOCAL_SETUP.md) · [Web workspace guide](welcome-prototype/README.md)
