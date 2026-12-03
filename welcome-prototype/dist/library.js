import { createSourceTabs } from "./source-tabs.js";
import { request, node } from "./api.js";

const indexStatus = {
  indexed: "Indexed",
  changed: "Changed · Refresh index",
  not_indexed: "Waiting to be indexed",
  missing: "File missing",
};

export function createLibrary(icon) {
  const sourceTabs = createSourceTabs();
  const pane = document.querySelector("#library-view");
  const list = document.querySelector("#library-list");
  const count = document.querySelector("#library-count");
  const empty = document.querySelector("#library-empty");
  const search = document.querySelector("#library-search");
  const input = document.querySelector("#library-input");
  const status = document.querySelector("#library-status");
  const preview = document.querySelector("#library-preview");
  const title = document.querySelector("#library-document-heading");
  const meta = document.querySelector("#library-document-meta");
  const body = document.querySelector("#library-preview-body");
  const actions = document.querySelector("#library-actions");
  const download = document.querySelector("#library-download");
  const remove = document.querySelector("#library-remove");
  const refreshIndex = document.querySelector("#library-refresh");
  let documents = [];
  let selected = null;
  let previewRequest = 0;
  let activateRequest = 0;
  let busy = false;

  function filtered() {
    const query = search.value.trim().toLocaleLowerCase();
    return documents.filter(doc => doc.filename.toLocaleLowerCase().includes(query));
  }

  function drawList() {
    const entries = filtered();
    count.textContent = entries.length + (entries.length === 1 ? " document" : " documents");
    empty.textContent = documents.length ? "No documents match your search." : "Add a file to start your document library.";
    empty.hidden = entries.length > 0;
    list.replaceChildren(...entries.map(doc => {
      const row = node("li");
      const button = node("button", "library-document");
      const tile = node("span", "library-file-icon");
      const copy = node("span", "library-file-copy");
      button.type = "button";
      button.dataset.filename = doc.filename;
      button.setAttribute("aria-pressed", String(doc.filename === selected));
      tile.append(icon("file"));
      copy.append(node("strong", "", doc.filename),
        node("span", "library-file-kind", indexStatus[doc.status] + (doc.chunks ? " · " + doc.chunks + " passages" : "")));
      button.append(tile, copy);
      button.addEventListener("click", () => {
        void select(doc);
        if (preview.getBoundingClientRect().top >= list.getBoundingClientRect().bottom) {
          title.focus({ preventScroll: true });
          preview.scrollIntoView({ block: "start" });
        }
      });
      row.append(button);
      return row;
    }));
  }

  function handle(doc) {
    return "documents/" + encodeURIComponent(doc.filename);
  }

  async function select(doc) {
    selected = doc?.filename ?? null;
    const selection = ++previewRequest;
    list.querySelectorAll("[data-filename]").forEach(button => {
      button.setAttribute("aria-pressed", String(button.dataset.filename === selected));
    });
    title.textContent = doc?.filename ?? "Document preview";
    meta.textContent = doc ? indexStatus[doc.status] : "";
    actions.hidden = !doc || doc.status === "missing";
    if (!doc || doc.status === "missing") {
      body.replaceChildren(node("p", "library-preview-message", doc ? "The original file is unavailable." : "Choose a document to read it here."));
      return;
    }

    download.href = "/api/" + handle(doc) + "/download";
    download.download = doc.filename;
    body.replaceChildren(node("p", "library-preview-message", "Loading document…"));
    try {
      const result = await request(handle(doc));
      if (selection !== previewRequest) return;
      body.replaceChildren(node("pre", "library-document-text", result.text || "This document has no text."));
      if (result.truncated) body.append(node("p", "library-preview-message", "Download the original for the full document."));
    } catch (error) {
      if (selection === previewRequest) body.replaceChildren(node("p", "library-preview-message", error.message));
    }
  }

  async function activate(preferred) {
    const current = ++activateRequest;
    try {
      const result = await request("documents");
      if (current !== activateRequest) return;
      documents = result;
      drawList();
      refreshIndex.disabled = busy || !documents.length;
      const options = filtered();
      await select(options.find(doc => doc.filename === (preferred || selected)) ?? options[0] ?? null);
    } catch (error) {
      if (current === activateRequest) status.textContent = error.message;
    }
  }

  function setBusy(value) {
    busy = value;
    input.disabled = value;
    refreshIndex.disabled = value || !documents.length;
    remove.disabled = value;
  }

  search.addEventListener("input", () => {
    drawList();
    const entries = filtered();
    if (!entries.some(doc => doc.filename === selected)) void select(entries[0] ?? null);
  });
  input.addEventListener("change", async () => {
    const files = [...input.files];
    input.value = "";
    if (!files.length || busy) return;
    setBusy(true);
    const added = [];
    const failures = [];
    for (const [index, file] of files.entries()) {
      status.textContent = "Indexing " + (index + 1) + " of " + files.length + " · " + file.name;
      try {
        if (!/\.(txt|md|csv|json|pdf|docx)$/i.test(file.name)) {
          throw new Error("Choose a PDF, DOCX, TXT, Markdown, CSV, or JSON file.");
        }
        if (!file.size || file.size > 25 * 1024 * 1024) {
          throw new Error("Choose a nonempty file up to 25 MB.");
        }
        const result = await request("documents", { method: "POST", file });
        added.push(result.filename);
      } catch (error) { failures.push(file.name + ": " + error.message); }
    }
    if (added.length) search.value = "";
    await activate(added[0]);
    setBusy(false);
    status.textContent = (added.length ? "Indexed " + added.length + (added.length === 1 ? " document. " : " documents. ") : "") + failures.join(" ");
  });
  refreshIndex.addEventListener("click", async () => {
    if (busy) return;
    setBusy(true);
    status.textContent = "Refreshing the document index…";
    try {
      const result = await request("documents/refresh", { method: "POST" });
      status.textContent = result.message;
      await activate();
    } catch (error) { status.textContent = error.message; }
    finally { setBusy(false); }
  });
  remove.addEventListener("click", async () => {
    const filename = selected;
    if (!filename || busy || !window.confirm("Remove " + filename + " and its index entries from Library?")) return;
    setBusy(true);
    try {
      await request("documents/" + encodeURIComponent(filename), { method: "DELETE" });
      status.textContent = "Removed " + filename + ".";
      await activate();
    } catch (error) { status.textContent = error.message; }
    finally { setBusy(false); }
  });

  return {
    activate: () => Promise.all([activate(), sourceTabs.refresh()]),
    async openDocument(filename) {
      sourceTabs.select("tab-documents");
      search.value = "";
      await activate(filename);
      pane.scrollTop = 0;
    },
    openSource: sourceTabs.openSource,
  };
}
