// Percakapan tutor. Semua teks dipasang lewat textContent agar tidak dibaca sebagai HTML.
const chat = document.querySelector("#chat");
const form = document.querySelector("#composer");
const questionField = form.elements.question;
const sendButton = form.querySelector("button");
const csrfToken = form.elements.csrf_token.value;

function createElement(tag, className, text) {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

function addBubble(text, owner) {
  const bubble = createElement("div", `bubble ${owner}`, text);
  chat.append(bubble);
  bubble.scrollIntoView({ block: "end" });
  return bubble;
}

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

function addDetails(bubble, reply) {
  if (!reply.sources.length && !reply.can_forward) return;
  const meta = createElement("div", "bubble-meta", "");
  for (const source of reply.sources) meta.append(createElement("span", "badge", source));
  if (reply.can_forward) {
    const button = createElement("button", "button", "Teruskan ke guru");
    button.type = "button";
    button.dataset.forward = reply.id;
    meta.append(button);
  }
  bubble.after(meta);
  meta.scrollIntoView({ block: "end" });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = questionField.value.trim();
  if (!question || sendButton.disabled) return;
  const body = new FormData(form);
  document.querySelector("#empty")?.remove();
  addBubble(question, "mine");
  const waiting = addBubble("Sedang membaca modul…", "tutor");
  questionField.value = "";
  sendButton.disabled = true;
  try {
    const reply = await post("/tutor/tanya", body);
    waiting.textContent = reply.answer;
    addDetails(waiting, reply);
  } catch (error) {
    waiting.textContent = error.message;
    questionField.value = question;
  } finally {
    sendButton.disabled = false;
    questionField.focus();
  }
});

questionField.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    form.requestSubmit();
  }
});

chat.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-forward]");
  if (!button) return;
  button.disabled = true;
  const body = new FormData();
  body.append("csrf_token", csrfToken);
  try {
    const result = await post(`/tutor/${button.dataset.forward}/teruskan`, body);
    button.replaceWith(createElement("span", "badge ok", result.message));
  } catch (error) {
    button.disabled = false;
    button.textContent = `${error.message} Coba lagi`;
  }
});

chat.lastElementChild?.scrollIntoView({ block: "end" });
