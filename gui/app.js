"use strict";

const $ = (id) => document.getElementById(id);
const format = (value, digits = 0) =>
  Number.isFinite(value)
    ? new Intl.NumberFormat("en-GB", { maximumFractionDigits: digits }).format(
        value,
      )
    : "—";
const gib = (value) =>
  Number.isFinite(value) ? `${format(value / 2 ** 30, 1)} GiB` : "—";
const defaults = {
  temperature: 0.7,
  top_p: 0.8,
  top_k: 20,
  max_tokens: 2048,
  thinking: false,
  reasoning_effort: "high",
};
let settings = { ...defaults };
let conversation = [];
let latestState = null;
let requestController = null;
let lastActivitySignature = "";
let toastTimer;
let attachments = [];

function textContent(content) {
  return typeof content === "string" ? content : (Array.isArray(content)
    ? content.filter((part) => part.type === "text").map((part) => part.text).join("\n") : "");
}

function imageParts(content) {
  return Array.isArray(content) ? content.filter((part) => part.type === "image_url"
    && /^data:image\/(png|jpeg);base64,/.test(part.image_url?.url || "")) : [];
}

function renderAttachments() {
  const container = $("attachments");
  container.replaceChildren();
  container.hidden = attachments.length === 0;
  attachments.forEach((image, index) => {
    const item = document.createElement("div"); item.className = "attachment-preview";
    const preview = document.createElement("img"); preview.src = image.url; preview.alt = image.name;
    const label = document.createElement("span"); label.textContent = image.name;
    const remove = document.createElement("button"); remove.type = "button"; remove.textContent = "×";
    remove.setAttribute("aria-label", `Remove ${image.name}`);
    remove.addEventListener("click", () => { attachments.splice(index, 1); renderAttachments(); });
    item.append(preview, label, remove); container.append(item);
  });
}

try {
  settings = {
    ...defaults,
    ...JSON.parse(localStorage.getItem("halo.settings") || "{}"),
  };
  const saved = JSON.parse(localStorage.getItem("halo.chat") || "[]");
  if (Array.isArray(saved))
    conversation = saved
      .filter(
        (m) =>
          ["user", "assistant"].includes(m.role) &&
          (typeof m.content === "string" || Array.isArray(m.content)),
      )
      .slice(-100);
} catch {
  /* Private browsing or invalid local data: use an empty chat. */
}

function toast(text) {
  $("toast").textContent = text;
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    $("toast").hidden = true;
  }, 2800);
}

function saveChat() {
  try {
    localStorage.setItem("halo.chat", JSON.stringify(conversation));
  } catch {
    toast("Chat could not be saved in this browser.");
  }
}

function setText(id, value) {
  $(id).textContent = value;
}

function renderActivity(records) {
  const signature = JSON.stringify(records);
  if (signature === lastActivitySignature) return;
  lastActivitySignature = signature;
  $("activity-body").replaceChildren();
  setText("activity-count", records.length);
  $("empty-activity").hidden = records.length > 0;
  for (const item of records.slice(0, 6)) {
    const row = document.createElement("tr");
    const identity = document.createElement("td");
    const title = document.createElement("strong");
    title.textContent = `${item.id} · API`;
    const subtitle = document.createElement("small");
    subtitle.textContent = `${item.time.slice(11)} · ${item.finish || item.status}`;
    identity.append(title, subtitle);
    identity.title = `${item.path}\nCache: ${item.cache}; ${format(item.cached_tokens)} cached tokens`;
    row.append(identity);
    for (const value of [
      `${format(item.prompt_tokens)} → ${format(item.generated_tokens)}`,
      `${format(item.prefill_tps, 1)} t/s`,
      `${format(item.decode_tps, 1)} t/s`,
      `${format(item.ttft_ms)} ms`,
    ]) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }
    $("activity-body").append(row);
  }
}

function chart(id, history, key, color) {
  const canvas = $(id);
  const box = canvas.getBoundingClientRect();
  if (!box.width) return;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(box.width * ratio);
  canvas.height = Math.round(box.height * ratio);
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  const width = box.width,
    height = box.height;
  const top = 10,
    bottom = height - 9;
  const valid = history.filter((point) => Number.isFinite(point[key]));
  const peak =
    Math.max(key === "decode" ? 40 : 100, ...valid.map((point) => point[key])) *
    1.15;
  ctx.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue("--line").trim();
  ctx.lineWidth = 0.6;
  ctx.setLineDash([3, 4]);
  for (let i = 0; i < 3; i++) {
    const y = top + ((bottom - top) * i) / 2;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(width, y);
    ctx.stroke();
  }
  ctx.setLineDash([]);
  if (!history.length) return;
  const now = history.at(-1).time;
  const points = history.map((point) => ({
    x: Math.max(0, width * (1 - (now - point.time) / 180)),
    y:
      bottom -
      ((Number.isFinite(point[key]) ? point[key] : 0) / peak) * (bottom - top),
    valid: Number.isFinite(point[key]),
  }));
  const fill = ctx.createLinearGradient(0, top, 0, bottom);
  fill.addColorStop(0, color + "26");
  fill.addColorStop(1, color + "00");
  // Draw each connected segment separately; offline intervals are gaps.
  let segment = [];
  function drawSegment() {
    if (!segment.length) return;
    ctx.beginPath();
    ctx.moveTo(segment[0].x, bottom);
    segment.forEach((point) => ctx.lineTo(point.x, point.y));
    ctx.lineTo(segment.at(-1).x, bottom);
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();
    ctx.beginPath();
    segment.forEach((point, index) =>
      index ? ctx.lineTo(point.x, point.y) : ctx.moveTo(point.x, point.y),
    );
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.8;
    ctx.stroke();
    segment = [];
  }
  for (const point of points) {
    if (point.valid) segment.push(point);
    else drawSegment();
  }
  drawSegment();
  const last = points.at(-1);
  if (last.valid) {
    ctx.beginPath();
    ctx.arc(last.x - 2, last.y, 2.2, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
  }
  canvas._history = history;
  canvas._key = key;
}

function renderState(state) {
  latestState = state;
  const engine = state.engine?.name || "Inference server";
  const model = state.model || state.model_config?.name || "Inference model";
  setText("sidebar-model", model);
  setText("sidebar-profile", state.profile || "Connecting");
  setText("sidebar-quant", state.model_config?.id === state.model ? state.model_config.quantization : "—");
  setText("model-orb", model.slice(0, 1).toUpperCase());
  $("connection").className =
    `connection ${state.connected ? "online" : "offline"}`;
  $("connection").replaceChildren();
  $("connection").append(
    document.createElement("i"),
    document.createTextNode(
      state.connected ? `${engine} online` : `${engine} unavailable`,
    ),
  );
  const phase =
    {
      idle: "Ready",
      prefill: "Processing prompt",
      decode: "Generating",
      offline: "Offline",
    }[state.phase] || "Connecting";
  setText("phase", phase);
  $("phase").className =
    `phase ${["prefill", "decode"].includes(state.phase) ? "busy" : ""} ${!state.connected ? "offline" : ""}`;
  setText(
    "status-detail",
    state.connected
      ? `${format(state.processing)} active · ${format(state.sessions)} session${state.sessions === 1 ? "" : "s"}`
      : "Checking server connection",
  );
  setText(
    "sidebar-mode",
    state.connected
      ? `${engine} · ${state.slots?.some((slot) => slot.speculative) ? "MTP" : "AR decode"}`
      : `${engine} · offline`,
  );
  $("monitor-error").hidden = state.connected;
  setText(
    "monitor-error",
    state.connected
      ? ""
      : `${engine} is unavailable: ${state.error || "check the server"}. The dashboard reconnects automatically.`,
  );
  setText("prefill", format(state.prefill_last, 1));
  setText("decode", format(state.decode_last, 1));
  setText("context", state.context ? `${format(state.context / 1024)}K` : "—");
  setText(
    "context-foot",
    state.context
      ? `${format(state.context_used)} / ${format(state.context * state.sessions)} active tokens`
      : "capacity per session",
  );
  setText("ttft", format(state.requests?.[0]?.ttft_ms));
  setText("prefill-live", `${format(state.prefill_live, 1)} tok/s`);
  setText("decode-live", `${format(state.decode_live, 1)} tok/s`);
  setText("queue", `${format(state.queued)} queued`);
  setText(
    "settings-context",
    state.context ? `${format(state.context)} tokens` : "—",
  );
  setText("settings-sessions", format(state.sessions));
  setText("settings-vision", state.connected ? (state.vision ? "Enabled" : "Disabled") : "—");
  $("attach-image").disabled = !state.vision || Boolean(requestController);
  $("attach-image").title = state.vision ? "Attach up to two PNG/JPEG images" : "Vision is not enabled on the running inference server";
  setText(
    "settings-mtp",
    state.connected
      ? state.slots?.some((slot) => slot.speculative)
        ? "MTP enabled"
        : "Disabled"
      : "—",
  );
  const hardware = state.host || {};
  setText(
    "cpu",
    Number.isFinite(hardware.cpu_percent)
      ? `${format(hardware.cpu_percent, 1)} %`
      : "—",
  );
  $("cpu-bar").value = hardware.cpu_percent || 0;
  setText(
    "cpu-sub",
    `${format(hardware.cpu_threads)} logical threads · system total`,
  );
  const ramUsed =
    Number.isFinite(hardware.memory_total) &&
    Number.isFinite(hardware.memory_available)
      ? hardware.memory_total - hardware.memory_available
      : null;
  setText("ram", gib(ramUsed));
  $("ram-bar").value =
    ramUsed !== null ? (ramUsed / hardware.memory_total) * 100 : 0;
  setText(
    "ram-sub",
    `of ${gib(hardware.memory_total)} visible to the OS${hardware.memory_physical ? ` · ${gib(hardware.memory_physical)} installed` : ""}`,
  );
  setText(
    "gpu",
    Number.isFinite(hardware.gpu_percent)
      ? `${format(hardware.gpu_percent, 1)} %`
      : "Unavailable",
  );
  $("gpu-bar").value = hardware.gpu_percent || 0;
  setText(
    "gpu-sub",
    hardware.gpu_engine
      ? hardware.gpu_engine === "amdgpu"
        ? "amdgpu · GPU utilization"
        : `${hardware.gpu_engine} · busiest engine`
      : hardware.gpu_source || "GPU counters unavailable",
  );
  setText("gpu-dedicated", gib(hardware.gpu_dedicated_used));
  setText("gpu-shared", gib(hardware.gpu_shared_used));
  const memoryValues = [hardware.gpu_dedicated_used, hardware.gpu_shared_used];
  setText(
    "gpu-memory",
    memoryValues.every(Number.isFinite)
      ? gib(memoryValues[0] + memoryValues[1])
      : "Unavailable",
  );
  renderActivity(state.requests || []);
  const palette = getComputedStyle(document.documentElement);
  chart("prefill-chart", state.history || [], "prefill", palette.getPropertyValue("--amber").trim());
  chart("decode-chart", state.history || [], "decode", palette.getPropertyValue("--mint").trim());
  if (!requestController) $("send-button").disabled = !state.connected;
  $("copy-api").textContent =
    `API :${state.upstream ? new URL(state.upstream).port : "18080"} ↗`;
}

async function poll() {
  try {
    const response = await fetch("/api/state", {
      signal: AbortSignal.timeout(6000),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    renderState(await response.json());
  } catch (error) {
    renderState({
      app: "strix-halo-dashboard",
      connected: false,
      phase: "offline",
      error: `Dashboard: ${error.message}`,
      host: {},
      history: latestState?.history || [],
      requests: latestState?.requests || [],
    });
  } finally {
    setTimeout(poll, 1000);
  }
}

function formatContent(element, content) {
  element.replaceChildren();
  const sections = content.split(/```[^\n]*\n([\s\S]*?)(?:```|$)/g);
  sections.forEach((section, index) => {
    if (index % 2) {
      const pre = document.createElement("pre");
      const code = document.createElement("code");
      code.textContent = section.trimEnd();
      pre.append(code);
      element.append(pre);
    } else element.append(document.createTextNode(section));
  });
}

function messageElement(message, pending = false) {
  const article = document.createElement("article");
  article.className = `message ${message.role}${pending ? " pending" : ""}`;
  const heading = document.createElement("div");
  heading.className = "message-heading";
  heading.textContent =
    message.role === "user" ? "YOU" : "✳  QWEN3.8 FLASH NEXT";
  const reasoning = document.createElement("details");
  reasoning.hidden = !message.reasoning_content;
  const summary = document.createElement("summary");
  summary.textContent = "Thinking";
  const reasonBody = document.createElement("div");
  reasonBody.className = "reasoning-body";
  reasonBody.textContent = message.reasoning_content || "";
  reasoning.append(summary, reasonBody);
  const body = document.createElement("div");
  body.className = "message-body";
  formatContent(body, textContent(message.content));
  for (const part of imageParts(message.content)) {
    const image = document.createElement("img"); image.src = part.image_url.url;
    image.alt = "Attached image"; image.className = "message-image";
    body.append(image);
  }
  const meta = document.createElement("div");
  meta.className = "message-meta";
  article.append(heading, reasoning, body, meta);
  if (message.timings) messageStats(meta, message.timings);
  $("messages").append(article);
  return { article, body, reasoning, reasonBody, meta };
}

function messageStats(element, timing) {
  element.replaceChildren();
  const values = [
    Number.isFinite(timing.prompt_per_second)
      ? `PP ${format(timing.prompt_per_second, 1)} t/s`
      : null,
    Number.isFinite(timing.predicted_per_second)
      ? `TG ${format(timing.predicted_per_second, 1)} t/s`
      : null,
    Number.isFinite(timing.predicted_n)
      ? `${format(timing.predicted_n)} tokens`
      : null,
    Number.isFinite(timing.cache_n) && timing.cache_n > 0
      ? `${format(timing.cache_n)} cached`
      : null,
  ];
  values.filter(Boolean).forEach((value) => {
    const label = document.createElement("span");
    label.textContent = value;
    element.append(label);
  });
}

function scrollChat() {
  $("messages").scrollTop = $("messages").scrollHeight;
}

function renderChat() {
  $("messages")
    .querySelectorAll(".message")
    .forEach((element) => element.remove());
  $("chat-welcome").hidden = conversation.length > 0;
  conversation.forEach((message) => messageElement(message));
  scrollChat();
}

function setBusy(busy) {
  $("send-button").hidden = busy;
  $("stop-button").hidden = !busy;
  $("clear-chat").disabled = busy;
  $("prompt").disabled = busy;
  $("attach-image").disabled = busy || !latestState?.vision;
  $("attachments").querySelectorAll("button").forEach((button) => { button.disabled = busy; });
  $("chat-status").textContent = busy
    ? "Waiting for the model…"
    : "Enter to send · Shift + Enter for a new line";
}

async function sendMessage(text) {
  if (requestController || (!text.trim() && !attachments.length)) return;
  if (attachments.length && !latestState?.vision) {
    setText("chat-error", "Vision is not enabled on the running inference server."); $("chat-error").hidden = false; return;
  }
  $("chat-error").hidden = true;
  const prompt = text.trim() || "Describe the attached image.";
  const content = attachments.length ? [
    ...attachments.map((image) => ({ type: "image_url", image_url: { url: image.url, detail: "low" } })),
    { type: "text", text: prompt },
  ] : prompt;
  const candidate = [...conversation, { role: "user", content }];
  if (new Blob([JSON.stringify({ messages: candidate, settings })]).size > 8 * 1024 * 1024) {
    setText("chat-error", "This conversation exceeds 8 MiB with its images. Clear the chat or use smaller images.");
    $("chat-error").hidden = false; return;
  }
  conversation.push({ role: "user", content });
  attachments = []; renderAttachments();
  $("chat-welcome").hidden = true;
  messageElement(conversation.at(-1));
  $("prompt").value = "";
  const assistant = { role: "assistant", content: "", reasoning_content: "" };
  const view = messageElement(assistant, true);
  requestController = new AbortController();
  setBusy(true);
  scrollChat();
  let complete = false;
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        messages: conversation.map(({ role, content, reasoning_content }) => ({
          role,
          content,
          ...(reasoning_content ? { reasoning_content } : {}),
        })),
        settings,
      }),
      signal: requestController.signal,
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || `HTTP ${response.status}`);
    }
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    function event(block) {
      const data = block
        .split("\n")
        .filter((line) => line.startsWith("data:"))
        .map((line) => line.slice(5).trim())
        .join("\n");
      if (!data) return;
      if (data === "[DONE]") {
        complete = true;
        return;
      }
      const chunk = JSON.parse(data);
      if (chunk.error)
        throw new Error(chunk.error.message || String(chunk.error));
      const progress = chunk.prompt_progress;
      if (progress)
        setText(
          "chat-status",
          `Prefill ${format(progress.processed)} / ${format(progress.total)} tokens`,
        );
      const delta = chunk.choices?.[0]?.delta;
      if (typeof delta?.reasoning_content === "string") {
        assistant.reasoning_content += delta.reasoning_content;
        view.reasoning.hidden = false;
        view.reasonBody.textContent = assistant.reasoning_content;
        setText("chat-status", "Model is thinking…");
      }
      if (typeof delta?.content === "string" && delta.content) {
        assistant.content += delta.content;
        view.body.textContent = assistant.content;
        setText("chat-status", "Generating response…");
      }
      if (chunk.timings) {
        assistant.timings = chunk.timings;
        messageStats(view.meta, chunk.timings);
      }
      if (chunk.choices?.[0]?.finish_reason) complete = true;
      scrollChat();
    }
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
      let boundary;
      while ((boundary = buffer.indexOf("\n\n")) !== -1) {
        const block = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        event(block);
      }
    }
    buffer += decoder.decode();
    if (buffer.trim()) event(buffer);
    if (!complete)
      throw new Error("The connection closed before the response finished.");
    if (!assistant.content && !assistant.reasoning_content)
      throw new Error("The model returned an empty response.");
  } catch (error) {
    const aborted = error.name === "AbortError";
    setText(
      "chat-error",
      aborted ? "This response was stopped." : error.message,
    );
    $("chat-error").hidden = false;
  } finally {
    view.article.classList.remove("pending");
    formatContent(view.body, assistant.content);
    if (assistant.content || assistant.reasoning_content)
      conversation.push(assistant);
    else view.article.remove();
    saveChat();
    requestController = null;
    setBusy(false);
    scrollChat();
    $("prompt").focus();
  }
}

function openSettings() {
  const form = $("settings-form");
  for (const [key, value] of Object.entries(settings)) {
    if (!form.elements[key]) continue;
    if (key === "thinking") form.elements[key].checked = Boolean(value);
    else form.elements[key].value = value;
  }
  $("settings-dialog").showModal();
}

$("settings-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  settings = {
    temperature: Number(form.elements.temperature.value),
    top_p: Number(form.elements.top_p.value),
    top_k: Number(form.elements.top_k.value),
    max_tokens: Number(form.elements.max_tokens.value),
    thinking: form.elements.thinking.checked,
    reasoning_effort: form.elements.reasoning_effort.value,
  };
  try {
    localStorage.setItem("halo.settings", JSON.stringify(settings));
  } catch {
    /* Session settings still work. */
  }
  $("settings-dialog").close();
  toast("Chat settings saved");
});
$("reset-settings").addEventListener("click", () => {
  settings = { ...defaults };
  $("settings-dialog").close();
  openSettings();
});
for (const id of ["settings-nav", "settings-button", "chat-settings"])
  $(id).addEventListener("click", openSettings);
$("close-settings").addEventListener("click", () =>
  $("settings-dialog").close(),
);
$("thinking-setting").addEventListener("change", (event) => {
  $("settings-form").elements.temperature.value = event.target.checked
    ? 1
    : 0.7;
  $("settings-form").elements.top_p.value = event.target.checked ? 0.95 : 0.8;
});
$("chat-form").addEventListener("submit", (event) => {
  event.preventDefault();
  sendMessage($("prompt").value);
});
$("prompt").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (latestState?.connected) sendMessage(event.currentTarget.value);
  }
});
$("stop-button").addEventListener("click", () => requestController?.abort());
$("clear-chat").addEventListener("click", () => {
  conversation = [];
  attachments = []; renderAttachments();
  saveChat();
  renderChat();
  $("chat-error").hidden = true;
});
$("attach-image").addEventListener("click", () => $("image-input").click());
$("image-input").addEventListener("change", async (event) => {
  try {
    for (const file of event.target.files) {
      if (attachments.length >= 2) throw new Error("Attach no more than two images per message.");
      if (!["image/png", "image/jpeg"].includes(file.type) || file.size > 4 * 1024 * 1024)
        throw new Error("Choose a PNG or JPEG image no larger than 4 MiB.");
      const url = await new Promise((resolve, reject) => {
        const reader = new FileReader(); reader.onload = () => resolve(reader.result);
        reader.onerror = () => reject(new Error("Could not read the image.")); reader.readAsDataURL(file);
      });
      attachments.push({ name: file.name, url });
    }
  } catch (error) { setText("chat-error", error.message); $("chat-error").hidden = false; }
  finally { event.target.value = ""; renderAttachments(); }
});
document.querySelectorAll(".suggestion").forEach((button) =>
  button.addEventListener("click", () => {
    $("prompt").value = button.dataset.prompt;
    $("prompt").focus();
  }),
);
$("copy-api").addEventListener("click", async () => {
  const url = `${latestState?.upstream || "http://127.0.0.1:18080"}/v1`;
  try {
    await navigator.clipboard.writeText(url);
    toast("API address copied");
  } catch {
    toast(url);
  }
});
for (const [id, key, hover] of [
  ["prefill-chart", "prefill", "prefill-hover"],
  ["decode-chart", "decode", "decode-hover"],
]) {
  $(id).addEventListener("pointermove", (event) => {
    const history = $(id)._history;
    if (!history?.length) return;
    const box = $(id).getBoundingClientRect();
    const target =
      history.at(-1).time - 180 * (1 - (event.clientX - box.left) / box.width);
    const point = history.reduce((a, b) =>
      Math.abs(a.time - target) < Math.abs(b.time - target) ? a : b,
    );
    setText(
      hover,
      `${new Date(point.time * 1000).toLocaleTimeString("en-GB")} · ${format(point[key], 1)} t/s`,
    );
  });
  $(id).addEventListener("pointerleave", () => setText(hover, "now"));
}
window.addEventListener("resize", () => {
  if (latestState) renderState(latestState);
});
renderChat();
poll();
