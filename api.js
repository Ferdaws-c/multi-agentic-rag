// Browser-only sample data for the public Space preview. Nothing is uploaded.
const examples = new Map([
  ["How long is the hardware warranty?", {
    filename: "warranty.txt",
    section: "Hardware warranty",
    content: "The sample SmartHome Hub has a three-year limited hardware warranty from the date of purchase.",
  }],
  ["What power adapter does the hub use?", {
    filename: "specifications.txt",
    section: "Power adapter",
    content: "The sample SmartHome Hub uses a 12 V DC, 2 A power adapter.",
  }],
  ["Can I use the hub without internet?", {
    filename: "faq.txt",
    section: "Offline use",
    content: "Yes. Local automation, schedules, and device controls work offline. Remote access and firmware updates require internet.",
  }],
]);

const documents = Array.from(examples.values(), ({ filename, section, content }) =>
  ({ filename, status: "indexed", chunks: 1, text: section + "\n\n" + content }));
const chats = new Map();
let nextId = 0;

function listChats() {
  return Array.from(chats.values(), ({ id, name }) => ({ id, name })).reverse();
}

export async function request(path, { method = "GET", data } = {}) {
  const [resource, key, action] = path.split("/").map(decodeURIComponent);
  if (method === "GET") {
    if (path === "state") {
      return { chats: listChats(), documents, settings: { answer_mode: "grounded" } };
    }
    if (path === "chats") return listChats();
    if (path === "documents") return documents;
    if (path === "sources") return [];
    if (path === "mcp") throw new Error("Run Space locally to export the MCP configuration.");
    if (resource === "documents" && !action) {
      const document = documents.find(item => item.filename === key);
      if (document) return document;
    }
    if (resource === "chats" && !action && chats.has(key)) return chats.get(key);
  }
  if (method === "POST" && path === "chats") {
    const id = String(++nextId);
    chats.set(id, { id, name: "Sample chat", messages: [] });
    return { id };
  }
  if (method === "DELETE" && resource === "chats" && !action && chats.has(key)) {
    chats.delete(key);
    return {};
  }
  if (method === "POST" && resource === "chats" && action === "reply" && chats.has(key)) {
    const chat = chats.get(key);
    const question = data.question;
    const example = examples.get(question);
    const source = example && (!data.document || example.filename === data.document) ? example : null;
    if (!chat.messages.length) chat.name = question.slice(0, 60);
    chat.messages.push({ role: "user", content: question }, {
      role: "assistant",
      content: source?.content || "Try one of the three sample questions using All documents. Run Space locally to ask your own questions.",
      sources: source ? [source] : [],
    });
    return {};
  }
  throw new Error("This feature requires the local Space app.");
}

export function node(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

export function downloadJson(data, filename) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
  const link = node("a");
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
