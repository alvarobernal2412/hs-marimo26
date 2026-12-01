function sameSelection(first, second) {
  return first.length === second.length && first.every((id, index) => id === second[index]);
}

function render({ model, el }) {
  const root = document.createElement("form");
  root.className = "pa-activity-picker";
  root.innerHTML = `
    <details>
      <summary>Activities <span aria-live="polite"></span></summary>
      <input type="search" aria-label="Search activities" placeholder="Search activities">
      <div class="pa-activity-actions">
        <button type="button">Select all</button>
        <button type="button">Deselect all</button>
      </div>
      <div class="pa-activity-options" role="group" aria-label="Activities"></div>
      <p role="status" hidden>No matching activities.</p>
    </details>
    <button type="submit">Submit</button>
  `;
  const count = root.querySelector("summary span");
  const search = root.querySelector('input[type="search"]');
  const [select, deselect, submit] = root.querySelectorAll("button");
  const list = root.querySelector(".pa-activity-options");
  const message = root.querySelector('[role="status"]');
  let applied = model.get("selected");
  let draft = new Set(applied);
  const targets = new Set();
  const fragment = document.createDocumentFragment();
  const options = model.get("options").map(([name, id]) => {
    const row = document.createElement("label");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = draft.has(id);
    checkbox.addEventListener("change", () => {
      targets.add(id);
      if (checkbox.checked) draft.add(id);
      else draft.delete(id);
      updateControls();
    });
    const text = document.createElement("span");
    text.textContent = name;
    row.append(checkbox, text);
    fragment.append(row);
    return { id, row, checkbox, searchText: name.toLowerCase() };
  });
  list.append(fragment);
  let matches = options;

  function updateControls() {
    count.textContent = `${draft.size} selected`;
    select.disabled = !matches.some(({ id }) => !draft.has(id));
    deselect.disabled = !matches.some(({ id }) => draft.has(id));
    submit.disabled = sameSelection([...draft], applied);
  }

  search.addEventListener("input", () => {
    const query = search.value.trim().toLowerCase();
    matches = options.filter((option) => {
      option.row.hidden = !option.searchText.includes(query);
      return !option.row.hidden;
    });
    list.hidden = matches.length === 0;
    message.hidden = matches.length !== 0;
    select.textContent = query ? "Select matches" : "Select all";
    deselect.textContent = query ? "Deselect matches" : "Deselect all";
    updateControls();
  });
  search.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.isComposing) event.preventDefault();
  });
  select.addEventListener("click", () => {
    for (const { id, checkbox } of matches) {
      targets.add(id);
      draft.add(id);
      checkbox.checked = true;
    }
    updateControls();
  });
  deselect.addEventListener("click", () => {
    for (const { id, checkbox } of matches) {
      targets.add(id);
      draft.delete(id);
      checkbox.checked = false;
    }
    updateControls();
  });
  root.addEventListener("submit", (event) => {
    event.preventDefault();
    if (submit.disabled) return;
    model.set("selection_targets", [...targets]);
    model.set("selected", [...draft]);
    model.save_changes();
  });

  function syncSelection() {
    const selected = model.get("selected");
    if (sameSelection(selected, applied)) return;
    applied = selected;
    draft = new Set(applied);
    targets.clear();
    for (const { id, checkbox } of options) checkbox.checked = draft.has(id);
    updateControls();
  }

  model.on("change:selected", syncSelection);
  updateControls();
  el.append(root);
  return () => {
    model.off("change:selected", syncSelection);
    root.remove();
  };
}

export default { render };
