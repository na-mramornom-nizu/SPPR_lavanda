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

const preferences = document.getElementById("preferences");
if (preferences) {
  const sets = JSON.parse(document.getElementById("weight-sets").textContent);
  const sliders = [...preferences.querySelectorAll('input[type="range"]')];
  let customWeights;

  function displayWeights() {
    const key = preferences.querySelector('[name="preset"]:checked')?.value;
    if (!key) return;
    const custom = key === "custom";
    const weights = custom ? customWeights : sets[key];
    for (const slider of sliders) {
      if (weights) slider.value = weights[slider.name];
      slider.disabled = !custom;
      slider.closest(".slider").querySelector("output").value = slider.value;
    }
    document.getElementById("weight-hint").textContent = custom
      ? "Передвиньте ползунки от 0 до 5. Вес 0 отключает критерий. Хотя бы один вес должен быть больше нуля."
      : "Веса этого сценария заданы заранее. Чтобы изменить их, выберите «Пользовательский».";
  }

  preferences.addEventListener("input", event => {
    if (event.target.type === "range") {
      customWeights = Object.fromEntries(sliders.map(slider => [slider.name, slider.value]));
    }
  });
  preferences.addEventListener("change", event => {
    if (event.target.name === "preset") displayWeights();
  });
  if (preferences.querySelector('[value="custom"]:checked')) {
    customWeights = Object.fromEntries(sliders.map(slider => [slider.name, slider.value]));
  }
  displayWeights();
  window.addEventListener("pageshow", displayWeights);
}
