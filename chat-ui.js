import { request, node } from "./api.js";

function chatPath(id) {
  return "chats/" + encodeURIComponent(id);
}

function sourceLabel(source) {
  return source.filename || source.name || "Source";
}

export function createChat(icon, { openChat, openDocument, openSource }) {
  const list = document.querySelector("#chat-history");
  const composer = document.querySelector("#composer");
  const prompt = document.querySelector("#prompt");
  const send = document.querySelector("#send");
  const stop = document.querySelector("#stop-reply");
  const messages = document.querySelector("#messages");
  const empty = document.querySelector("#chat-empty");
  const scroller = document.querySelector("#chat-scroll");
  const feedback = document.querySelector("#chat-feedback");
  const progress = document.querySelector("#chat-progress");
  const settingsDialog = document.querySelector("#chat-settings-dialog");
  const style = document.querySelector("#answer-style");
  const scope = document.querySelector("#document-scope");
  const researchMode = document.querySelector("#research-mode");
  const sourceDialog = document.querySelector("#source-dialog");
  const sourceTitle = document.querySelector("#dialog-title");
  const sourceContent = document.querySelector("#dialog-content");
  const viewDocument = document.querySelector("#dialog-library-link");
  const deleteDialog = document.querySelector("#delete-chat-dialog");
  const deleteName = document.querySelector("#delete-chat-name");
  const deleteError = document.querySelector("#delete-chat-error");
  const confirmDelete = document.querySelector("#confirm-delete-chat");

  let active = null;
  let selection = 0;
  let selectedForDeletion = null;
  let chats = [];
  let records = [];
  let waiting = false;
  let sending = false;
  let pollTimer = 0;
  let renderKey = "";
  let activated = false;

  function controls() {
    send.disabled = waiting || sending || !prompt.value.trim();
    stop.hidden = !waiting;
    prompt.style.height = "auto";
    prompt.style.height = Math.max(40, Math.min(prompt.scrollHeight, 156)) + "px";
  }

  function showSources(sources) {
    sourceTitle.textContent = sources.length === 1 ? sourceLabel(sources[0]) : "Sources";
    sourceContent.replaceChildren(...sources.map(source => {
      const article = node("article", "evidence-source");
      if (sources.length > 1) article.append(node("h3", "", sourceLabel(source)));
      const location = [source.page ? "Page " + source.page : "", source.section || ""].filter(Boolean).join(" · ");
      if (location) article.append(node("p", "evidence-caption", location));
      if (source.content) article.append(node("p", "evidence-text", source.content));
      if (source.executed_sql || source.sql) article.append(node("pre", "source-code", source.executed_sql || source.sql));
      if (source.url) {
        try {
          const url = new URL(source.url);
          if (url.protocol === "https:") {
            const link = node("a", "library-action", "Open original page");
            link.href = url.href;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            article.append(link);
          }
        } catch { /* A source without a valid public URL remains readable. */ }
      }
      return article;
    }));
    const source = sources[0];
    viewDocument.hidden = !(sources.length === 1 && (source.filename || source.source_id));
    viewDocument.textContent = source.source_id ? "Open in Library" : "View full document";
    viewDocument.onclick = () => {
      sourceDialog.close();
      if (source.source_id) openSource(source.source_id);
      else openDocument(source.filename);
    };
    sourceDialog.showModal();
  }

  function messageElement(record) {
    const user = record.role === "user";
    const row = node("article", user ? "message user" : "message");
    const content = node("div", "message-content");
    if (!user) {
      const avatar = node("span", "assistant-avatar");
      const mark = node("img", "planet-mark");
      mark.src = "assets/space-planet.png";
      mark.alt = "";
      avatar.append(mark);
      row.append(avatar);
    }
    const author = node("div", user ? "visually-hidden" : "message-author", user ? "You" : "Space");
    content.append(author, node("p", "", record.content));

    const metadata = record.metadata || {};
    const sources = record.sources ?? [];
    if (sources.length) {
      const button = node("button", "source-button");
      button.type = "button";
      const label = metadata.answer_kind === "faq" ? "FAQ · " + sourceLabel(sources[0])
        : sources.length === 1 ? sourceLabel(sources[0]) : sources.length + " sources";
      button.append(icon("link"), label);
      button.addEventListener("click", () => showSources(sources));
      content.append(button);
    }
    if (metadata.research_trace?.length || metadata.warnings?.length) {
      const details = node("details", "answer-trace");
      details.append(node("summary", "", "Research details"));
      for (const step of metadata.research_trace || []) {
        const line = node("p", "", [step.agent, step.status, step.detail].filter(Boolean).join(" · "));
        details.append(line);
      }
      for (const warning of metadata.warnings || []) details.append(node("p", "", String(warning)));
      content.append(details);
    }
    row.append(content);
    return row;
  }

  function renderMessages(force = false) {
    const key = JSON.stringify(records);
    if (!force && key === renderKey) return;
    renderKey = key;
    const count = records.length;
    empty.hidden = count > 0 || sending || waiting;
    messages.hidden = !count;
    messages.replaceChildren(...records.map(messageElement));
    scroller.scrollTop = scroller.scrollHeight;
  }

  function renderHistory() {
    list.replaceChildren(...chats.map(chat => {
      const row = node("li", "chat-history-row");
      const open = node("button", "chat-history-open", chat.name);
      open.type = "button";
      open.title = chat.name;
      if (chat.id === active) open.setAttribute("aria-current", "true");
      open.addEventListener("click", () => {
        openChat();
        void selectChat(chat.id);
      });
      const remove = node("button", "chat-history-delete");
      remove.type = "button";
      remove.title = "Delete chat";
      remove.setAttribute("aria-label", "Delete chat: " + chat.name);
      remove.append(icon("trash"));
      remove.addEventListener("click", () => {
        selectedForDeletion = chat;
        deleteName.textContent = chat.name;
        deleteError.textContent = "";
        deleteDialog.showModal();
      });
      row.append(open, remove);
      return row;
    }));
  }

  async function refreshChats() {
    chats = await request("chats");
    renderHistory();
  }

  async function activate() {
    if (activated) return;
    activated = true;
    try {
      const state = await request("state");
      chats = state.chats;
      style.value = state.settings.answer_mode === "extractive" ? "extractive" : "grounded";
      setScopes(state.documents);
      renderHistory();
      feedback.textContent = "";
    } catch (error) {
      activated = false;
      feedback.textContent = error.message;
    }
  }

  function setScopes(documents) {
    const selected = scope.value;
    scope.replaceChildren(new Option("All documents", ""), ...documents
      .filter(doc => doc.status !== "missing")
      .map(doc => new Option(doc.filename, doc.filename)));
    if ([...scope.options].some(option => option.value === selected)) scope.value = selected;
  }

  function schedulePoll(id) {
    clearTimeout(pollTimer);
    pollTimer = setTimeout(() => void refreshChat(id), 650);
  }

  async function refreshChat(id) {
    const state = await request(chatPath(id)).catch(error => ({ failure: error.message }));
    if (id !== active) return;
    if (state.failure) {
      waiting = false;
      progress.hidden = true;
      feedback.textContent = state.failure;
      controls();
      return;
    }
    waiting = Boolean(state.reply);
    records = state.messages;
    feedback.textContent = state.error || "";
    progress.textContent = state.reply || "";
    progress.hidden = !waiting;
    renderMessages();
    controls();
    if (waiting) schedulePoll(id);
    else void refreshChats().catch(() => {});
  }

  function reset() {
    selection++;
    clearTimeout(pollTimer);
    active = null;
    waiting = false;
    records = [];
    feedback.textContent = "";
    progress.hidden = true;
    prompt.value = "";
    renderMessages(true);
    controls();
    renderHistory();
    prompt.focus({ preventScroll: true });
  }

  async function selectChat(id) {
    selection++;
    clearTimeout(pollTimer);
    active = id;
    waiting = false;
    records = [];
    feedback.textContent = "";
    progress.hidden = true;
    renderHistory();
    renderMessages(true);
    controls();
    await refreshChat(id);
  }

  async function sendMessage(text) {
    const question = text.trim();
    if (!question || sending || waiting) return;
    sending = true;
    feedback.textContent = "";
    controls();
    const sendingFrom = selection;
    let id = active;
    const data = { question, answer_mode: style.value, research_mode: researchMode.value, document: scope.value || null };
    try {
      if (!id) {
        id = (await request("chats", { method: "POST" })).id;
        if (selection === sendingFrom) active = id;
      }
      await request(chatPath(id) + "/reply", { method: "POST", data });
      if (active === id) {
        prompt.value = "";
        waiting = true;
        progress.textContent = "Preparing your answer…";
        progress.hidden = false;
        await refreshChat(id);
      }
      void refreshChats().catch(() => {});
    } catch (error) {
      if (selection === sendingFrom || (id && active === id)) feedback.textContent = error.message;
    } finally {
      sending = false;
      controls();
    }
  }

  composer.addEventListener("submit", event => {
    event.preventDefault();
    void sendMessage(prompt.value);
  });
  prompt.addEventListener("input", controls);
  prompt.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      void sendMessage(prompt.value);
    }
  });
  document.querySelectorAll("[data-prompt]").forEach(button => {
    button.addEventListener("click", () => void sendMessage(button.dataset.prompt));
  });
  stop.addEventListener("click", async () => {
    if (!active) return;
    try {
      await request(chatPath(active) + "/stop", { method: "POST" });
    } catch (error) { feedback.textContent = error.message; }
  });
  document.querySelector("#chat-settings").addEventListener("click", () => {
    settingsDialog.showModal();
    void request("documents").then(setScopes).catch(() => {});
  });
  confirmDelete.addEventListener("click", async () => {
    if (!selectedForDeletion) return;
    const id = selectedForDeletion.id;
    confirmDelete.disabled = true;
    try {
      await request(chatPath(id), { method: "DELETE" });
      chats = chats.filter(chat => chat.id !== id);
      if (active === id) reset();
      else renderHistory();
      deleteDialog.close();
    } catch (error) {
      deleteError.textContent = error.message;
    } finally {
      confirmDelete.disabled = false;
    }
  });

  return { activate, reset, focus: () => (records.length ? prompt : document.querySelector("#chat-heading")).focus({ preventScroll: true }) };
}
