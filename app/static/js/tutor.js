// Percakapan tutor dan halaman modul di sebelahnya.
// Tanya jawab dirender server (tutor/_exchange.html) sehingga tulisan pengguna sudah aman dari HTML.
const chat = document.querySelector("#chat");
const form = document.querySelector("#composer");
const questionField = form.elements.question;
const sendButton = form.querySelector("button");
const csrfToken = form.elements.csrf_token.value;
const modulePanel = document.querySelector("#module");
const modulePage = modulePanel.querySelector(".module-page");

const PAGE_PARTS = ["title", "location", "text"];
const findPart = (part) => modulePanel.querySelector(`[data-module-${part}]`);
const emptyPage = readModulePage();

const SLOW_ANSWER_MS = 12000;
const hasKeyboard = window.matchMedia("(pointer: fine)");
const isNarrow = window.matchMedia("(max-width: 860px)");
let openedFrom = null;

async function post(url, body) {
  let response;
  try {
    response = await fetch(url, { method: "POST", body, headers: { Accept: "application/json" } });
  } catch {
    throw new Error("Tidak terhubung ke AI Box. Periksa koneksi WiFi sekolah.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Terjadi kesalahan. Coba lagi.");
  return data;
}

// --- Percakapan ---

function createElement(tag, className, text) {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

function addPendingExchange(question) {
  const exchange = createElement("article", "exchange", "");
  const status = createElement("p", "reading", "Sedang membaca modul…");
  exchange.append(createElement("h2", "", question), status);
  chat.append(exchange);
  showFromStart(exchange);
  return { exchange, status };
}

function showFromStart(exchange) {
  chat.scrollTop += exchange.getBoundingClientRect().top - chat.getBoundingClientRect().top;
}

function replaceExchange(pending, html) {
  const template = document.createElement("template");
  template.innerHTML = html.trim();
  const exchange = template.content.firstElementChild;
  pending.replaceWith(exchange);
  showFromStart(exchange);
  const source = exchange.querySelector(".source");
  if (source) showSource(source);
  else setModulePage(emptyPage); // jangan menampilkan kutipan milik pertanyaan sebelumnya
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = questionField.value.trim();
  if (!question || sendButton.disabled) return;
  const body = new FormData(form);
  document.querySelector("#empty")?.remove();
  const { exchange, status } = addPendingExchange(question);
  const slowNotice = setTimeout(() => {
    status.textContent = "Masih menyusun jawaban, sebentar lagi…";
  }, SLOW_ANSWER_MS);
  questionField.value = "";
  sendButton.disabled = true;
  try {
    const reply = await post("/tutor/tanya", body);
    replaceExchange(exchange, reply.html);
  } catch (error) {
    status.className = "danger";
    status.setAttribute("role", "alert");
    status.textContent = error.message;
    questionField.value ||= question;
  } finally {
    clearTimeout(slowNotice);
    sendButton.disabled = false;
    // Di HP, fokus otomatis memunculkan keyboard yang menutupi jawaban.
    if (hasKeyboard.matches) questionField.focus();
  }
});

questionField.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    form.requestSubmit();
  }
});

async function forwardQuestion(button) {
  button.disabled = true;
  const body = new FormData();
  body.append("csrf_token", csrfToken);
  try {
    const result = await post(`/tutor/${button.dataset.forward}/teruskan`, body);
    const message = createElement("span", "state ok", result.message);
    message.setAttribute("role", "status");
    button.replaceWith(message);
  } catch (error) {
    button.disabled = false;
    button.textContent = `${error.message} Coba lagi`;
  }
}

chat.addEventListener("click", (event) => {
  const forward = event.target.closest("[data-forward]");
  if (forward) forwardQuestion(forward);
  const source = event.target.closest(".source");
  if (source) {
    showSource(source);
    if (isNarrow.matches) openModule(source);
  }
});

// --- Halaman modul ---

function readModulePage() {
  return Object.fromEntries(PAGE_PARTS.map((part) => [part, findPart(part).textContent]));
}

function setModulePage(content) {
  for (const part of PAGE_PARTS) findPart(part).textContent = content[part];
  modulePage.scrollTop = 0;
}

function showSource(source) {
  chat.querySelector('.source[aria-pressed="true"]')?.setAttribute("aria-pressed", "false");
  source.setAttribute("aria-pressed", "true");
  setModulePage({ title: source.dataset.title, location: source.textContent, text: source.dataset.text });
}

// Di layar sempit, halaman modul menutupi percakapan sampai ditutup.
function openModule(source) {
  openedFrom = source;
  modulePanel.classList.add("open");
  modulePage.focus();
}

function closeModule() {
  if (!modulePanel.classList.contains("open")) return;
  modulePanel.classList.remove("open");
  openedFrom?.focus();
}

modulePanel.querySelector("[data-close-module]").addEventListener("click", closeModule);
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeModule();
});

const lastExchange = chat.querySelector(".exchange:last-child");
showFromStart(lastExchange);
const lastSource = lastExchange.querySelector(".source");
if (lastSource) showSource(lastSource);
