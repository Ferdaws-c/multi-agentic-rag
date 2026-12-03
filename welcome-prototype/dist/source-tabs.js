import { request, node, downloadJson } from "./api.js";

function sourcePath(id) {
  return "sources/" + encodeURIComponent(id);
}

function safeWebLink(raw) {
  try {
    const url = new URL(raw);
    if (url.protocol === "https:") return url.href;
  } catch { /* Unavailable links remain text. */ }
  return null;
}

function createTable(result) {
  const wrap = node("div", "source-table-wrap");
  wrap.tabIndex = 0;
  wrap.setAttribute("aria-label", "Query result");
  const table = node("table", "source-table");
  const head = node("thead");
  const header = node("tr");
  header.append(...result.columns.map(column => {
    const cell = node("th", "", column);
    cell.scope = "col";
    return cell;
  }));
  head.append(header);
  const body = node("tbody");
  body.append(...result.rows.map(values => {
    const row = node("tr");
    row.append(...values.map(value => node("td", "", value === null ? "NULL" : String(value))));
    return row;
  }));
  table.append(head, body);
  wrap.append(table);
  return wrap;
}

export function createSourceTabs() {
  const tabs = [...document.querySelectorAll(".source-tabs [role='tab']")];
  const databaseCards = document.querySelector("#database-cards");
  const webCards = document.querySelector("#web-saved");
  const databaseStatus = document.querySelector("#database-status");
  const webStatus = document.querySelector("#web-status");
  const databaseInput = document.querySelector("#database-input");
  const exampleButton = document.querySelector("#database-sample");
  const webForm = document.querySelector("#web-add");
  let sources = [];
  let sourcesRequest = 0;
  let mcpConfig = null;

  function select(id) {
    for (const tab of tabs) {
      const selected = tab.id === id;
      tab.setAttribute("aria-selected", String(selected));
      tab.tabIndex = selected ? 0 : -1;
      document.getElementById(tab.getAttribute("aria-controls")).hidden = !selected;
    }
    if (id === "tab-mcp") void loadMcp();
  }

  for (const [index, tab] of tabs.entries()) {
    tab.addEventListener("click", () => select(tab.id));
    tab.addEventListener("keydown", event => {
      const offsets = { ArrowLeft: (index + tabs.length - 1) % tabs.length, ArrowRight: (index + 1) % tabs.length, Home: 0, End: tabs.length - 1 };
      if (!Object.hasOwn(offsets, event.key)) return;
      event.preventDefault();
      const next = tabs[offsets[event.key]];
      select(next.id);
      next.focus();
    });
  }

  function sourceCard(source) {
    const isDatabase = source.kind === "database";
    const card = node("article", "source-card");
    card.dataset.id = source.id;
    const heading = node("div", "source-item-top");
    const info = node("div");
    const date = source.fetched_at ? new Date(source.fetched_at).toLocaleString() : "";
    info.append(node("h3", "", source.name), node("p", "", isDatabase ? "SQLite · Read-only" : (date ? "Saved " + date : "Saved snapshot")));
    const toggle = node("label", "agentic-toggle");
    const enabled = node("input");
    enabled.type = "checkbox";
    enabled.checked = Boolean(source.enabled);
    toggle.append(enabled, "Use in answers");
    const note = node("p", "library-status");
    note.setAttribute("role", "status");
    const details = node("details", "source-disclosure");
    const detail = node("div", "live-source-details");
    details.append(node("summary", "", isDatabase ? "Tables & SQL" : "Saved text"));
    details.append(detail);

    enabled.addEventListener("change", async () => {
      enabled.disabled = true;
      try {
        await request(sourcePath(source.id), { method: "PATCH", data: { enabled: enabled.checked } });
        source.enabled = enabled.checked;
        const queryButton = detail.querySelector('button[type="submit"]');
        if (queryButton) queryButton.disabled = !source.enabled;
        note.textContent = source.enabled ? "Included in answers." : "Excluded from answers.";
      } catch (error) {
        enabled.checked = Boolean(source.enabled);
        note.textContent = error.message;
      } finally { enabled.disabled = false; }
    });

    const actions = node("div", "library-preview-actions");
    if (!isDatabase) {
      const url = safeWebLink(source.resolved_url || source.url);
      if (url) {
        const link = node("a", "library-action", "Open original");
        link.href = url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        actions.append(link);
      }
      const refreshButton = node("button", "library-action", "Refresh page");
      refreshButton.type = "button";
      refreshButton.addEventListener("click", async () => {
        refreshButton.disabled = true;
        note.textContent = "Refreshing saved page…";
        try {
          await request(sourcePath(source.id) + "/refresh", { method: "POST" });
          await refresh();
          await reveal(source.id);
        } catch (error) { note.textContent = error.message; }
        finally { refreshButton.disabled = false; }
      });
      actions.append(refreshButton);
    }
    const remove = node("button", "library-action library-remove", "Remove");
    remove.type = "button";
    remove.addEventListener("click", async () => {
      if (!window.confirm("Remove " + source.name + " from Library?")) return;
      remove.disabled = true;
      try {
        await request(sourcePath(source.id), { method: "DELETE" });
        await refresh();
      } catch (error) { note.textContent = error.message; }
      finally { remove.disabled = false; }
    });
    actions.append(remove);

    details.addEventListener("toggle", async () => {
      if (!details.open || detail.dataset.loaded) return;
      detail.dataset.loaded = "loading";
      detail.textContent = "Loading…";
      try {
        const record = await request(sourcePath(source.id));
        if (isDatabase) renderDatabase(detail, record, source);
        else detail.replaceChildren(node("pre", "library-document-text saved-web-text", record.content || "No saved text."));
        detail.dataset.loaded = "yes";
      } catch (error) {
        detail.textContent = error.message;
        delete detail.dataset.loaded;
      }
    });
    heading.append(info, toggle);
    card.append(heading, actions, details, note);
    return card;
  }

  function renderDatabase(container, record, source) {
    const tables = record.schema?.tables ?? [];
    const summary = node("ul", "schema-list");
    for (const table of tables) {
      const row = node("li");
      row.append(node("strong", "", table.table), node("span", "", table.columns.map(c => c.name).join(", ")));
      summary.append(row);
    }
    const form = node("form", "source-query");
    const label = node("label", "source-field", "Read-only SQL");
    const sql = node("textarea", "source-code");
    const table = tables[0]?.table;
    sql.rows = 3;
    sql.maxLength = 5000;
    sql.required = true;
    sql.value = table ? 'SELECT * FROM "' + table.replaceAll('"', '""') + '" LIMIT 20;' : "";
    label.append(sql);
    const run = node("button", "library-primary", "Run query");
    run.type = "submit";
    run.disabled = !source.enabled;
    const output = node("div", "sql-output");
    output.setAttribute("aria-live", "polite");
    form.append(label, run);
    form.addEventListener("submit", async event => {
      event.preventDefault();
      run.disabled = true;
      output.textContent = "Running read-only query…";
      try {
        const result = await request(sourcePath(record.id) + "/query", { method: "POST", data: { sql: sql.value } });
        const count = result.rows.length + (result.rows.length === 1 ? " row" : " rows");
        output.replaceChildren(node("p", "", result.truncated ? count + " · Result shortened" : count), createTable(result));
      } catch (error) { output.textContent = error.message; }
      finally { run.disabled = !source.enabled; }
    });
    container.replaceChildren(summary, form, output);
  }

  async function refresh() {
    const current = ++sourcesRequest;
    try {
      const result = await request("sources");
      if (current !== sourcesRequest) return;
      sources = result;
      const databases = sources.filter(source => source.kind === "database");
      const pages = sources.filter(source => source.kind === "web");
      databaseCards.replaceChildren(...databases.map(sourceCard));
      webCards.replaceChildren(...pages.map(sourceCard));
      document.querySelector("#database-empty").hidden = databases.length > 0;
      document.querySelector("#web-empty").hidden = pages.length > 0;
    } catch (error) {
      if (current === sourcesRequest) databaseStatus.textContent = webStatus.textContent = error.message;
    }
  }

  async function reveal(id) {
    const source = sources.find(source => source.id === id);
    if (!source) return;
    select(source.kind === "database" ? "tab-databases" : "tab-web");
    const card = [ ...document.querySelectorAll("[data-id]") ].find(card => card.dataset.id === id);
    if (card) {
      card.querySelector("details").open = true;
      card.scrollIntoView({ block: "nearest" });
    }
  }

  document.querySelector("#database-add").addEventListener("click", () => databaseInput.click());
  databaseInput.addEventListener("change", async () => {
    const file = databaseInput.files[0];
    databaseInput.value = "";
    if (!file) return;
    databaseStatus.textContent = "Opening a read-only copy…";
    try {
      const result = await request("sources/database", { method: "POST", file });
      databaseStatus.textContent = "Database connected.";
      await refresh();
      await reveal(result.id);
    } catch (error) { databaseStatus.textContent = error.message; }
  });
  exampleButton.addEventListener("click", async () => {
    exampleButton.disabled = true;
    try {
      const result = await request("sources/example", { method: "POST" });
      databaseStatus.textContent = "Example database ready.";
      await refresh();
      await reveal(result.id);
    } catch (error) { databaseStatus.textContent = error.message; }
    finally { exampleButton.disabled = false; }
  });
  webForm.addEventListener("submit", async event => {
    event.preventDefault();
    const field = webForm.elements.namedItem("url");
    const button = webForm.querySelector('button[type="submit"]');
    button.disabled = true;
    webStatus.textContent = "Saving page text…";
    try {
      const result = await request("sources/web", { method: "POST", data: { url: field.value.trim() } });
      field.value = "";
      webStatus.textContent = "Page saved.";
      await refresh();
      await reveal(result.id);
    } catch (error) { webStatus.textContent = error.message; }
    finally { button.disabled = false; }
  });

  async function loadMcp() {
    if (mcpConfig) return;
    const view = document.querySelector("#mcp-config");
    try {
      mcpConfig = await request("mcp");
      view.textContent = JSON.stringify(mcpConfig, null, 2);
      document.querySelector("#mcp-download").disabled = false;
    } catch (error) { view.textContent = error.message; }
  }

  document.querySelector("#mcp-download").addEventListener("click", () => {
    if (mcpConfig) downloadJson(mcpConfig, "space-mcp.json");
  });

  return { select, refresh, openSource: async id => { await refresh(); await reveal(id); } };
}
