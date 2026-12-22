// Dipakai semua halaman: tema, menu akun, konfirmasi, dan pemuatan ulang saat ada proses.
const THEME_KEY = "aibox-tampilan";

function readTheme() {
  try {
    return localStorage.getItem(THEME_KEY) || "light";
  } catch {
    return "light";
  }
}

document.documentElement.dataset.theme = readTheme();

function toggleTheme() {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try {
    localStorage.setItem(THEME_KEY, next);
  } catch {
    // Penyimpanan browser dimatikan: tema tetap berganti untuk halaman ini.
  }
}

document.addEventListener("click", (event) => {
  if (event.target.closest("[data-toggle-theme]")) toggleTheme();
  const menu = document.querySelector(".account[open]");
  if (menu && !menu.contains(event.target)) menu.open = false;
});

document.addEventListener("keydown", (event) => {
  const menu = document.querySelector(".account[open]");
  if (event.key !== "Escape" || !menu) return;
  menu.open = false;
  menu.querySelector("summary").focus();
});

document.addEventListener("change", (event) => {
  if (event.target.matches("[data-auto-submit]")) event.target.form.submit();
});

// data-confirm di tombol: selalu ditanyakan. data-confirm-checked di kotak centang: hanya bila dicentang.
document.addEventListener("submit", (event) => {
  const checked = event.target.querySelector("[data-confirm-checked]:checked");
  const message = event.submitter?.dataset.confirm || checked?.dataset.confirmChecked;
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
