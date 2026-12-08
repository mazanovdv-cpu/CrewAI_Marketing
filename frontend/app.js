const messagesEl = document.querySelector("#messages");
const logsEl = document.querySelector("#logs");
const resultEl = document.querySelector("#result");
const statusEl = document.querySelector("#status");
const form = document.querySelector("#composer");
const draft = document.querySelector("#draft");
const send = document.querySelector("#send");
const reset = document.querySelector("#reset");
const save = document.querySelector("#save");

function escapeHtml(value) {
  return value.replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[char]));
}

function inline(text) {
  return escapeHtml(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
}

function renderMarkdown(source) {
  const lines = source.replace(/\r\n/g, "\n").split("\n");
  const html = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (line.trim().startsWith("|")) {
      const rows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        const cells = lines[i].trim().replace(/^\|/, "").replace(/\|$/, "").split("|");
        rows.push(cells.map((cell) => cell.trim()));
        i += 1;
      }
      const body = rows.filter((row) => !row.every((cell) => /^:?-+:?$/.test(cell)));
      if (body.length) {
        const head = body[0].map((cell) => `<th>${inline(cell)}</th>`).join("");
        const rest = body.slice(1).map((row) => `<tr>${row.map((cell) => `<td>${inline(cell)}</td>`).join("")}</tr>`).join("");
        html.push(`<table><thead><tr>${head}</tr></thead><tbody>${rest}</tbody></table>`);
      }
      continue;
    }
    if (line.startsWith("### ")) {
      html.push(`<h3>${inline(line.slice(4))}</h3>`);
    } else if (line.startsWith("## ")) {
      html.push(`<h2>${inline(line.slice(3))}</h2>`);
    } else if (line.startsWith("# ")) {
      html.push(`<h2>${inline(line.slice(2))}</h2>`);
    } else if (line.trim()) {
      html.push(`<p>${inline(line)}</p>`);
    }
    i += 1;
  }
  return html.join("");
}

function addBubble(role, text) {
  const node = document.createElement("div");
  node.className = `bubble ${role}`;
  node.textContent = text;
  messagesEl.appendChild(node);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function addLog(message, isError) {
  const item = document.createElement("li");
  const time = document.createElement("time");
  time.textContent = new Date().toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  item.appendChild(time);
  const text = document.createElement("span");
  text.textContent = message;
  if (isError) text.className = "error";
  item.appendChild(text);
  logsEl.appendChild(item);
  logsEl.scrollTop = logsEl.scrollHeight;
}

function showResult(content) {
  if (!content) {
    resultEl.className = "result empty";
    resultEl.textContent = "Пока пусто. План появится здесь после ответа команды.";
    save.disabled = true;
    return;
  }
  resultEl.className = "result";
  resultEl.innerHTML = renderMarkdown(content);
  save.disabled = false;
}

function resultDocument() {
  return `<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <title>Контент-план</title>
  <style>
    body { margin: 32px auto; max-width: 820px; color: #1d1a16; background: #fffdf8; font-family: Palatino, Georgia, serif; line-height: 1.5; }
    h2 { font-size: 28px; font-weight: 600; margin: 28px 0 8px; }
    h3 { font-size: 22px; font-weight: 600; margin: 18px 0 8px; }
    p { margin: 0 0 12px; }
    table { width: 100%; border-collapse: collapse; margin: 12px 0 20px; font-family: "Segoe UI", sans-serif; font-size: 15px; }
    th, td { border-bottom: 1px solid #ddd4c4; text-align: left; padding: 8px 10px; vertical-align: top; }
    th { color: #0f5c4c; font-weight: 600; }
  </style>
</head>
<body>
${resultEl.innerHTML}
</body>
</html>`;
}

function saveResult() {
  if (save.disabled || resultEl.classList.contains("empty")) return;
  const stamp = new Date().toISOString().slice(0, 10);
  const blob = new Blob([resultDocument()], { type: "text/html;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `kontent-plan-${stamp}.html`;
  link.click();
  URL.revokeObjectURL(url);
}

function setBusy(busy) {
  send.disabled = busy;
  draft.disabled = busy;
  reset.disabled = busy;
  statusEl.textContent = busy ? "Агенты работают" : "Ждёт задачу";
}

function parseEvent(block) {
  let event = "message";
  const data = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) data.push(line.slice(5).trim());
  }
  if (!data.length || event === "ping") return;
  let payload = {};
  try {
    payload = JSON.parse(data.join("\n"));
  } catch (_error) {
    return;
  }
  if (event === "log") addLog(payload.message || "");
  if (event === "result") {
    addBubble("assistant", payload.reply || "Готово.");
    showResult(payload.content || "");
  }
  if (event === "error") addLog(payload.message || "Ошибка", true);
}

async function readSse(response) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() || "";
    for (const chunk of chunks) {
      if (chunk.trim()) parseEvent(chunk);
    }
  }
  if (buffer.trim()) parseEvent(buffer);
}

async function loadState() {
  const response = await fetch("/api/state");
  if (!response.ok) return;
  const state = await response.json();
  messagesEl.replaceChildren();
  for (const message of state.messages || []) {
    addBubble(message.role === "user" ? "user" : "assistant", message.content);
  }
  showResult(state.result || "");
  setBusy(Boolean(state.running));
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = draft.value.trim();
  if (!message || send.disabled) return;
  draft.value = "";
  addBubble("user", message);
  logsEl.replaceChildren();
  setBusy(true);
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
    if (!response.ok || !response.body) {
      addLog("Не удалось открыть поток ответа.", true);
      return;
    }
    await readSse(response);
  } catch (_error) {
    addLog("Соединение прервалось.", true);
  } finally {
    setBusy(false);
  }
});

save.addEventListener("click", saveResult);

reset.addEventListener("click", async () => {
  const response = await fetch("/api/reset", { method: "POST" });
  if (!response.ok) {
    addLog("Диалог сейчас нельзя очистить.", true);
    return;
  }
  messagesEl.replaceChildren();
  logsEl.replaceChildren();
  showResult("");
});

loadState();
