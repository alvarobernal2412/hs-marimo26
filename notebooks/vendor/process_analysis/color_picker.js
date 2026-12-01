const presets = [
  ["Blue", "#537ba8"], ["Teal", "#408b8b"], ["Green", "#638b59"],
  ["Olive", "#96964c"], ["Gold", "#c5a04e"], ["Orange", "#cd8850"],
  ["Coral", "#c57268"], ["Rose", "#b96888"], ["Purple", "#936eae"],
  ["Indigo", "#747bb4"], ["Brown", "#99785e"], ["Slate", "#74828e"],
];

function render({ model, el }) {
  const root = document.createElement("div");
  root.className = "pa-color-picker";
  root.innerHTML = `
    <div class="pa-color-presets" role="group" aria-label="Suggested colors"></div>
    <label class="pa-color-custom">
      <input type="color" aria-label="Choose a custom color">
      <span>Choose any color…</span>
      <output aria-label="Current color"></output>
    </label>
    <details class="pa-color-exact">
      <summary>Enter a hex code</summary>
      <label>Hex color <input type="text" placeholder="#RRGGBB" maxlength="7"
        spellcheck="false" autocomplete="off" aria-label="Hex color"></label>
      <p role="status" aria-live="polite"></p>
    </details>
    <button type="button" class="pa-color-reset">Restore automatic color</button>
  `;
  const palette = root.querySelector(".pa-color-presets");
  const picker = root.querySelector('input[type="color"]');
  const hex = root.querySelector('input[type="text"]');
  const preview = root.querySelector("output");
  const message = root.querySelector('[role="status"]');
  const reset = root.querySelector(".pa-color-reset");

  function sync() {
    const color = model.get("color").toLowerCase();
    picker.value = color;
    hex.value = color;
    hex.removeAttribute("aria-invalid");
    message.textContent = "";
    preview.value = color;
    for (const button of palette.children) {
      const selected = button.dataset.color === color;
      button.setAttribute("aria-pressed", String(selected));
      button.textContent = selected ? "✓" : "";
    }
    reset.disabled = color === model.get("default_color").toLowerCase();
  }

  function apply(color) {
    model.set("color", color.toLowerCase());
    model.save_changes();
    sync();
  }

  for (const [name, color] of presets) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "pa-color-swatch";
    button.dataset.color = color;
    button.style.backgroundColor = color;
    button.title = name;
    button.setAttribute("aria-label", name);
    button.addEventListener("click", () => apply(color));
    palette.append(button);
  }

  // Preview locally while dragging; update the chart on the final selection.
  picker.addEventListener("input", () => { preview.value = picker.value; });
  picker.addEventListener("change", () => apply(picker.value));
  function applyHex() {
    const value = hex.value.trim();
    if (/^#[0-9a-f]{6}$/i.test(value)) {
      apply(value);
    } else {
      hex.setAttribute("aria-invalid", "true");
      message.textContent = "Use six hex digits, e.g. #537ba8. Your current color is kept.";
    }
  }
  hex.addEventListener("change", applyHex);
  hex.addEventListener("keydown", (event) => {
    if (event.key === "Enter") { event.preventDefault(); applyHex(); }
  });
  reset.addEventListener("click", () => apply(model.get("default_color")));
  model.on("change:color", sync);
  sync();
  el.append(root);
  return () => { model.off("change:color", sync); root.remove(); };
}

export default { render };
