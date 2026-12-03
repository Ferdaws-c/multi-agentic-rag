export async function request(path, { method = "GET", data, file } = {}) {
  const headers = { "X-Space-Request": "workspace" };
  let body;
  if (file) {
    headers["Content-Type"] = "application/octet-stream";
    headers["X-Space-Filename"] = encodeURIComponent(file.name);
    body = file;
  } else if (data !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(data);
  }
  let response;
  try {
    response = await fetch("/api/" + path, { method, headers, body, cache: "no-store" });
  } catch {
    throw new Error("Space could not reach the local backend.");
  }
  const result = await response.json().catch(() => null);
  if (!response.ok || !result) {
    throw new Error(result?.error ?? "The local backend could not complete this request.");
  }
  return result;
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
