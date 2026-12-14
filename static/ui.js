const menuButton = document.querySelector(".menu-toggle");
const menuOpen = () => menuButton?.getAttribute("aria-expanded") === "true";

document.addEventListener("click", event => {
  const button = event.target.closest("button");
  if (button && button === menuButton) {
    menuButton.setAttribute("aria-expanded", !menuOpen());
  } else if (menuOpen()) {
    menuButton.setAttribute("aria-expanded", "false");
  }

  if (button?.hasAttribute("data-open")) {
    document.getElementById(button.dataset.open).showModal();
  }
  if (button?.hasAttribute("data-close")) button.closest("dialog").close();
  if (event.target.matches("dialog[open]")) event.target.close();

  if (button?.hasAttribute("data-reveal")) {
    const input = button.parentElement.querySelector("input");
    const visible = input.type === "password";
    input.type = visible ? "text" : "password";
    button.setAttribute("aria-pressed", visible);
    button.setAttribute("aria-label", visible ? "Скрыть пароль" : "Показать пароль");
  }
});

document.addEventListener("keydown", event => {
  if (event.key === "Escape" && menuOpen()) {
    menuButton.setAttribute("aria-expanded", "false");
    menuButton.focus();
  }
});

document.addEventListener("input", event => {
  if (event.target.type === "range") {
    event.target.closest(".slider").querySelector("output").value = event.target.value;
  }
});

document.querySelector("dialog[data-invalid]")?.showModal();

let currentRequest;
document.addEventListener("submit", async event => {
  if (!event.target.matches("[data-refresh]")) return;
  event.preventDefault();

  // Оценки всегда считает сервер. Заменяем только область подбора.
  const region = document.getElementById("selection");
  const button = event.submitter;
  const params = new URLSearchParams(new FormData(event.target));
  if (button?.name) params.set(button.name, button.value);
  const url = "?" + params;
  currentRequest?.abort();
  currentRequest = new AbortController();
  region.setAttribute("aria-busy", "true");
  try {
    const response = await fetch(url, { signal: currentRequest.signal });
    if (!response.ok) throw new Error(response.status);
    const page = new DOMParser().parseFromString(await response.text(), "text/html");
    const next = page.getElementById("selection");
    if (!next || next.dataset.source !== region.dataset.source) {
      location.assign(url);
      return;
    }
    const table = next.querySelector('[value="table"]');
    if (table && region.querySelector('[value="table"]:checked')) table.checked = true;
    region.querySelector("dialog[open]")?.close();
    region.replaceWith(next);
    history.replaceState(null, "", url);
    const focus = button?.name ? ".presets [aria-pressed=true]" : ".settings";
    next.querySelector(focus)?.focus({ preventScroll: true });
    next.querySelector("dialog[data-invalid]")?.showModal();
    const names = Array.from(next.querySelectorAll(".chosen h3"), h => h.textContent);
    document.querySelector("#announcement").textContent =
      names.length ? "Рекомендуем " + names.join(", ") : "Недостаточно кофеен для сравнения.";
  } catch (error) {
    if (error.name !== "AbortError") location.assign(url);
  }
});
