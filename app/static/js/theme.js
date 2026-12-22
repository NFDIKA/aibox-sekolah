// Tema gelap/terang, konfirmasi sebelum menghapus, dan pemuatan ulang saat ada proses.
const THEME_KEY = "aibox-theme";

function readTheme() {
  try {
    return localStorage.getItem(THEME_KEY) || "dark";
  } catch {
    return "dark";
  }
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
}

applyTheme(readTheme());

document.addEventListener("click", (event) => {
  if (!event.target.closest("[data-toggle-theme]")) return;
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  applyTheme(next);
  try {
    localStorage.setItem(THEME_KEY, next);
  } catch {
    // Penyimpanan browser dimatikan: tema tetap berganti untuk halaman ini.
  }
});

document.addEventListener("submit", (event) => {
  const message = event.submitter?.dataset.confirm;
  if (message && !window.confirm(message)) event.preventDefault();
});

const REFRESH_MS = 4000;
const REFRESH_RETRY_MS = 1000;

// Menunggu sampai pengguna selesai mengetik supaya isian formulir tidak hilang.
function refreshWhenIdle() {
  const isTyping = document.activeElement?.matches("input, textarea, select");
  const hasInput = [...document.querySelectorAll("input[type=text], input[type=file], textarea")].some(
    (field) => field.value !== field.defaultValue,
  );
  if (isTyping || hasInput) setTimeout(refreshWhenIdle, REFRESH_RETRY_MS);
  else location.reload();
}

document.addEventListener("DOMContentLoaded", () => {
  if (document.querySelector("[data-auto-refresh]")) setTimeout(refreshWhenIdle, REFRESH_MS);
});
