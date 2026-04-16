const weekdaySelects = document.querySelectorAll("[data-weekday-select]");
const monthSelects = document.querySelectorAll("[data-month-select]");
const modeTabs = document.querySelectorAll(".tab");
const modePanels = document.querySelectorAll(".mode-panel");
const resultCard = document.getElementById("result-card");
const historyList = document.getElementById("history-list");
const serverStatus = document.getElementById("server-status");
const refreshHistoryButton = document.getElementById("refresh-history");

const forms = {
  traffic: document.getElementById("traffic-form"),
  bus: document.getElementById("bus-form"),
  metro: document.getElementById("metro-form"),
};

const numberFields = {
  traffic: ["hour", "weekday", "month", "temperature", "is_raining", "is_event"],
  bus: ["hour", "weekday", "month", "is_raining", "capacity", "vehicles"],
  metro: ["weekday", "month", "distance_km", "fare"],
};

function optionMarkup(value, label) {
  return `<option value="${value}">${label}</option>`;
}

function populateSelect(select, options) {
  select.innerHTML = options.join("");
}

function fillWeekdays(labels) {
  const options = labels.map((label, index) => optionMarkup(index, label));
  weekdaySelects.forEach((select) => populateSelect(select, options));
}

function fillMonths(labels) {
  const options = labels.map((label, index) => optionMarkup(index + 1, label));
  monthSelects.forEach((select) => populateSelect(select, options));
}

function fillChoiceSelect(id, options) {
  const select = document.getElementById(id);
  populateSelect(select, options.map((value) => optionMarkup(value, value)));
}

function applyDefaults(defaults) {
  Object.entries(defaults).forEach(([mode, values]) => {
    const form = forms[mode];
    if (!form) {
      return;
    }

    Object.entries(values).forEach(([name, value]) => {
      const field = form.elements.namedItem(name);
      if (field) {
        field.value = String(value);
      }
    });
  });
}

function setActiveMode(mode) {
  modeTabs.forEach((button) => {
    button.classList.toggle("is-active", button.dataset.mode === mode);
  });
  modePanels.forEach((panel) => {
    panel.classList.toggle("is-active", panel.dataset.panel === mode);
  });
}

function renderResult(data) {
  const title = {
    traffic: "Road Traffic Prediction",
    bus: "Bus Load Prediction",
    metro: "Metro Ridership Prediction",
  }[data.mode];

  resultCard.innerHTML = `
    <p class="result-mode">${title}</p>
    <div class="result-number">${data.prediction.toFixed(2)} <span>${data.unit}</span></div>
    <p class="result-summary">${data.summary}. Saved on the server at ${new Date(data.created_at).toLocaleString()}.</p>
  `;
}

function renderHistory(items) {
  if (!items.length) {
    historyList.innerHTML = `<p class="history-empty">No predictions saved yet. Submit a form to create the first server record.</p>`;
    return;
  }

  historyList.innerHTML = items
    .map(
      (item) => `
        <article class="history-item">
          <h3>${item.summary}</h3>
          <p class="history-value">${item.prediction.toFixed(2)} ${item.unit}</p>
          <p>${item.mode.toUpperCase()}</p>
          <p class="history-meta">${new Date(item.created_at).toLocaleString()}</p>
        </article>
      `,
    )
    .join("");
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, options);
  const payload = await response.json();
  if (!response.ok || !payload.ok) {
    throw new Error(payload.error || "Request failed.");
  }
  return payload.data || payload;
}

async function loadMetadata() {
  const data = await fetchJson("/api/metadata");
  fillWeekdays(data.weekday_labels);
  fillMonths(data.month_labels);
  fillChoiceSelect("road-type-select", data.roads);
  fillChoiceSelect("route-select", data.routes);
  fillChoiceSelect("ticket-type-select", data.ticket_types);
  applyDefaults(data.defaults);
  serverStatus.textContent = "Online";
}

async function loadHistory() {
  historyList.innerHTML = `<p class="history-empty">Refreshing prediction history...</p>`;
  const data = await fetchJson("/api/history?limit=12");
  renderHistory(data);
}

async function submitForm(mode, form) {
  const formData = new FormData(form);
  const payload = {};

  for (const [key, value] of formData.entries()) {
    payload[key] = numberFields[mode].includes(key) ? Number(value) : value;
  }

  resultCard.innerHTML = `
    <p class="result-mode">Processing</p>
    <div class="result-number">...</div>
    <p class="result-summary">Sending data to the backend model and saving the result to the server database.</p>
  `;

  const data = await fetchJson(`/api/predict/${mode}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });

  renderResult(data);
  await loadHistory();
}

modeTabs.forEach((button) => {
  button.addEventListener("click", () => setActiveMode(button.dataset.mode));
});

Object.entries(forms).forEach(([mode, form]) => {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await submitForm(mode, form);
    } catch (error) {
      resultCard.innerHTML = `
        <p class="result-mode">Request Error</p>
        <div class="result-number">!</div>
        <p class="result-summary">${error.message}</p>
      `;
    }
  });
});

refreshHistoryButton.addEventListener("click", async () => {
  try {
    await loadHistory();
  } catch (error) {
    historyList.innerHTML = `<p class="history-empty">${error.message}</p>`;
  }
});

async function bootstrap() {
  try {
    await loadMetadata();
    await loadHistory();
    setActiveMode("traffic");
  } catch (error) {
    serverStatus.textContent = "Offline";
    resultCard.innerHTML = `
      <p class="result-mode">Startup Error</p>
      <div class="result-number">!</div>
      <p class="result-summary">${error.message}</p>
    `;
    historyList.innerHTML = `<p class="history-empty">${error.message}</p>`;
  }
}

bootstrap();
