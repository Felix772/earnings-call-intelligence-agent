const els = {
  ticker: document.querySelector("#tickerInput"),
  provider: document.querySelector("#providerSelect"),
  period: document.querySelector("#periodSelect"),
  limit: document.querySelector("#limitInput"),
  sync: document.querySelector("#syncButton"),
  refresh: document.querySelector("#refreshButton"),
  recommend: document.querySelector("#recommendButton"),
  status: document.querySelector("#statusPill"),
  message: document.querySelector("#message"),
  dataMeta: document.querySelector("#dataMeta"),
  dataTable: document.querySelector("#dataTable"),
  dataBody: document.querySelector("#dataTable tbody"),
  emptyData: document.querySelector("#emptyData"),
  recEmpty: document.querySelector("#emptyRecommendation"),
  recResult: document.querySelector("#recommendationResult"),
  rating: document.querySelector("#ratingBadge"),
  score: document.querySelector("#scoreValue"),
  confidence: document.querySelector("#confidenceValue"),
  summary: document.querySelector("#summaryText"),
  positives: document.querySelector("#positiveList"),
  negatives: document.querySelector("#negativeList"),
  risks: document.querySelector("#riskList"),
  chart: document.querySelector("#trendChart"),
  chartMeta: document.querySelector("#chartMeta"),
};

function ticker() {
  return els.ticker.value.trim().toUpperCase();
}

function limit() {
  return Number.parseInt(els.limit.value, 10) || 5;
}

function setBusy(isBusy) {
  [els.sync, els.refresh, els.recommend].forEach((button) => {
    button.disabled = isBusy;
  });
}

function setStatus(kind, text) {
  els.status.className = `status-pill ${kind}`;
  els.status.textContent = text;
  els.message.className = `message ${kind}`;
  els.message.textContent = text;
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = body.detail || `Request failed with status ${response.status}`;
    throw new Error(Array.isArray(detail) ? detail.map((item) => item.msg).join("; ") : detail);
  }
  return body;
}

function formatMoney(value) {
  if (value === null || value === undefined) return "-";
  const abs = Math.abs(value);
  if (abs >= 1_000_000_000) return `$${(value / 1_000_000_000).toFixed(1)}B`;
  if (abs >= 1_000_000) return `$${(value / 1_000_000).toFixed(1)}M`;
  return `$${Math.round(value).toLocaleString()}`;
}

function formatPercent(value) {
  if (value === null || value === undefined) return "-";
  return `${(value * 100).toFixed(1)}%`;
}

function formatNumber(value) {
  if (value === null || value === undefined) return "-";
  return Number(value).toFixed(2);
}

function periodLabel(item) {
  return item.period === "quarter" ? `${item.fiscal_year} Q${item.fiscal_quarter}` : `${item.fiscal_year}`;
}

function renderImportantData(data) {
  els.dataBody.innerHTML = "";
  els.dataMeta.textContent = `${data.symbol} ${data.period}`;

  if (!data.items.length) {
    els.emptyData.hidden = true;
    els.dataTable.hidden = true;
    renderChart([]);
    return;
  }

  els.emptyData.hidden = true;
  els.dataTable.hidden = false;

  for (const item of data.items) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${periodLabel(item)}</td>
      <td>${formatMoney(item.revenue)}</td>
      <td>${formatPercent(item.revenue_growth)}</td>
      <td>${formatMoney(item.net_income)}</td>
      <td>${formatNumber(item.eps)}</td>
      <td>${formatMoney(item.free_cash_flow)}</td>
      <td>${formatPercent(item.net_margin)}</td>
      <td>${formatPercent(item.roe)}</td>
      <td>${formatMoney(item.debt)}</td>
      <td>${formatNumber(item.current_ratio)}</td>
    `;
    els.dataBody.appendChild(row);
  }

  renderChart(data.items);
}

function renderList(node, items, fallback) {
  node.innerHTML = "";
  const values = items && items.length ? items : [fallback];
  for (const item of values) {
    const li = document.createElement("li");
    li.textContent = item;
    node.appendChild(li);
  }
}

function renderRecommendation(data) {
  els.recEmpty.hidden = true;
  els.recResult.hidden = false;
  els.rating.textContent = data.rating.toUpperCase();
  els.rating.className = `rating ${data.rating}`;
  els.score.textContent = `${data.score.toFixed(1)}/100`;
  els.confidence.textContent = `Confidence ${data.confidence.toFixed(2)}`;
  els.summary.textContent = data.summary;
  renderList(els.positives, data.positive_factors, "No positive factor available.");
  renderList(els.negatives, data.negative_factors, "No negative factor available.");
  renderList(
    els.risks,
    [...(data.risk_flags || []), ...(data.data_gaps || []).slice(0, 6)],
    "No risk flag or data gap available."
  );
}

function renderChart(items) {
  const points = items
    .filter((item) => item.revenue !== null && item.revenue !== undefined)
    .slice()
    .reverse();

  els.chartMeta.textContent = points.length ? `${points.length} points` : "";
  if (points.length < 2) {
    els.chart.className = "chart empty-chart";
    els.chart.textContent = "No trend data.";
    return;
  }

  els.chart.className = "chart";
  const width = 980;
  const height = 230;
  const padX = 44;
  const padY = 28;
  const values = points.map((item) => item.revenue);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const coords = points.map((item, index) => {
    const x = padX + (index * (width - padX * 2)) / (points.length - 1);
    const y = height - padY - ((item.revenue - min) / range) * (height - padY * 2);
    return { x, y, label: periodLabel(item), value: item.revenue };
  });
  const polyline = coords.map((point) => `${point.x},${point.y}`).join(" ");
  const dots = coords
    .map(
      (point) =>
        `<circle class="trend-dot" cx="${point.x}" cy="${point.y}" r="4"><title>${point.label}: ${formatMoney(point.value)}</title></circle>`
    )
    .join("");
  const labels = coords
    .map(
      (point, index) =>
        index === 0 || index === coords.length - 1
          ? `<text class="axis-label" x="${point.x}" y="${height - 6}" text-anchor="middle">${point.label}</text>`
          : ""
    )
    .join("");

  els.chart.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Revenue trend chart">
      <line x1="${padX}" y1="${height - padY}" x2="${width - padX}" y2="${height - padY}" stroke="#d9e0ea" />
      <line x1="${padX}" y1="${padY}" x2="${padX}" y2="${height - padY}" stroke="#d9e0ea" />
      <polyline class="trend-line" points="${polyline}" />
      ${dots}
      ${labels}
      <text class="axis-label" x="${padX}" y="${padY - 8}" text-anchor="start">${formatMoney(max)}</text>
      <text class="axis-label" x="${padX}" y="${height - padY + 16}" text-anchor="start">${formatMoney(min)}</text>
    </svg>
  `;
}

async function loadImportantData() {
  const symbol = ticker();
  if (!symbol) {
    setStatus("error", "Ticker is required.");
    return null;
  }
  const params = new URLSearchParams({
    period: els.period.value,
    limit: String(limit()),
  });
  const data = await requestJson(`/companies/${encodeURIComponent(symbol)}/important-data?${params}`);
  renderImportantData(data);
  return data;
}

async function loadRecommendation() {
  const symbol = ticker();
  if (!symbol) {
    setStatus("error", "Ticker is required.");
    return null;
  }
  const data = await requestJson(`/recommendations/${encodeURIComponent(symbol)}`, {
    method: "POST",
    body: JSON.stringify({ period: els.period.value, limit: limit() }),
  });
  renderRecommendation(data);
  return data;
}

async function syncAndLoad() {
  const symbol = ticker();
  if (!symbol) {
    setStatus("error", "Ticker is required.");
    return;
  }
  setBusy(true);
  setStatus("loading", `Syncing ${symbol}...`);
  try {
    const result = await requestJson(`/companies/${encodeURIComponent(symbol)}/sync`, {
      method: "POST",
      body: JSON.stringify({
        provider: els.provider.value,
        period: "both",
        limit: limit(),
        price_limit: 120,
      }),
    });
    await loadImportantData();
    await loadRecommendation();
    setStatus("success", `Synced ${symbol} via ${result.provider}.`);
  } catch (error) {
    setStatus("error", error.message);
  } finally {
    setBusy(false);
  }
}

async function refreshOnly() {
  setBusy(true);
  setStatus("loading", "Loading data...");
  try {
    await loadImportantData();
    setStatus("success", "Data loaded.");
  } catch (error) {
    setStatus("error", error.message);
  } finally {
    setBusy(false);
  }
}

async function recommendOnly() {
  setBusy(true);
  setStatus("loading", "Scoring...");
  try {
    await loadRecommendation();
    setStatus("success", "Recommendation loaded.");
  } catch (error) {
    setStatus("error", error.message);
  } finally {
    setBusy(false);
  }
}

els.sync.addEventListener("click", syncAndLoad);
els.refresh.addEventListener("click", refreshOnly);
els.recommend.addEventListener("click", recommendOnly);
els.ticker.addEventListener("keydown", (event) => {
  if (event.key === "Enter") syncAndLoad();
});
