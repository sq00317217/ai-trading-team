import { formatPct, formatPrice, h } from "./dom.js";
import { analyzeOffline } from "./offline-engine.js";
import { questionTemplates } from "./templates.js";

const form = document.getElementById("desk-form");
const tickerInput = document.getElementById("ticker");
const submitButton = document.getElementById("submit");
const statusLine = document.getElementById("status");
const result = document.getElementById("result");

const REQUEST_TIMEOUT_MS = 90_000;
const SVG_NS = "http://www.w3.org/2000/svg";
const MODE_LABEL = { live: "即時行情", mock: "模擬盤" };

function signed(value) {
  return value > 0 ? `+${value}` : String(value);
}

function toneFor(action) {
  if (action === "買入") return "buy";
  if (action === "觀望") return "neutral";
  return "warn";
}

function setStatus(message, tone = "") {
  statusLine.textContent = message;
  statusLine.dataset.tone = tone;
}

function setBusy(busy) {
  submitButton.disabled = busy;
  submitButton.textContent = busy ? "會議進行中…" : "召開投研會";
  form.setAttribute("aria-busy", String(busy));
}

function metric(label, value) {
  return h("div", { class: "metric" }, h("dt", {}, label), h("dd", {}, value));
}

function gateItem(gate) {
  return h(
    "li",
    { class: "gate", "data-status": gate.status },
    h("span", { class: "gate-status" }, gate.status),
    h("div", { class: "gate-body" }, h("strong", {}, gate.rule), h("p", {}, gate.detail)),
  );
}

function plainList(items) {
  const values = items?.length ? items : ["無"];
  return h("ul", { class: "plain-list" }, ...values.map((item) => h("li", {}, item)));
}

function sparkline(points) {
  if (!points || points.length < 2) return null;
  const min = Math.min(...points);
  const span = Math.max(...points) - min || 1;
  const step = 100 / (points.length - 1);
  const coordinates = points
    .map((price, index) => `${(index * step).toFixed(2)},${(100 - ((price - min) / span) * 100).toFixed(2)}`)
    .join(" ");

  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", "0 0 100 100");
  svg.setAttribute("preserveAspectRatio", "none");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `近 ${points.length} 日收盤走勢`);
  const line = document.createElementNS(SVG_NS, "polyline");
  line.setAttribute("points", coordinates);
  line.setAttribute("class", "spark-line");
  svg.append(line);
  return svg;
}

function sparkFigure(points) {
  const chart = sparkline(points);
  if (!chart) return null;
  return h("figure", { class: "panel spark" }, chart, h("figcaption", {}, `近 ${points.length} 日收盤`));
}

function quoteItem(quote) {
  const ok = quote.status === "ok" && quote.price != null;
  return h(
    "li",
    { class: "quote", "data-status": ok ? "ok" : "off" },
    h(
      "div",
      { class: "quote-head" },
      h("strong", {}, quote.name),
      h("span", { class: "quote-price" }, ok ? formatPrice(quote.price) : "不可用"),
    ),
    ok && quote.gap_pct != null ? h("p", { class: "quote-gap" }, `與主來源差 ${formatPct(quote.gap_pct)}`) : null,
    quote.detail ? h("p", { class: "hint" }, quote.detail) : null,
    quote.url
      ? h("a", { href: quote.url, target: "_blank", rel: "noopener noreferrer", class: "quote-link" }, `開啟 ${quote.name}`)
      : null,
  );
}

function quotesPanel(report) {
  if (report.source !== "live") {
    return h(
      "section",
      { class: "panel", "aria-labelledby": "quotes-title" },
      h("h3", { id: "quotes-title" }, "多源報價核對"),
      h("p", { class: "hint" }, "模擬盤不連外部來源。切換到即時行情，會同時核對 TradingView、Google Finance、Stooq。"),
    );
  }
  if (!report.quotes?.length) return null;
  return h(
    "section",
    { class: "panel", "aria-labelledby": "quotes-title" },
    h("h3", { id: "quotes-title" }, "多源報價核對"),
    h("p", { class: "hint" }, `主來源 Yahoo：${formatPrice(report.price)}。其他來源只用來核對，不參與評分。`),
    h("ul", { class: "quotes" }, report.quotes.map(quoteItem)),
  );
}

function detailsPanel(title, ...children) {
  return h("details", { class: "panel" }, h("summary", {}, title), ...children);
}

async function copyReport(markdown) {
  try {
    await navigator.clipboard.writeText(markdown);
    setStatus("已複製報告。");
  } catch {
    setStatus("無法複製，請長按報告文字手動選取。", "error");
  }
}

function renderReport(report) {
  const tone = toneFor(report.action);
  const sourceLabel = MODE_LABEL[report.source] ?? report.source;
  const confidence = Math.min(100, Math.max(0, report.confidence));

  result.replaceChildren(
    h(
      "article",
      { class: "verdict", "data-tone": tone, "aria-labelledby": "verdict-title" },
      h("p", { class: "eyebrow" }, report.name && report.name !== report.ticker ? `${report.ticker} · ${report.name}` : report.ticker),
      h("h2", { id: "verdict-title", class: "action" }, report.action),
      h("p", { class: "meta" }, `${report.sector} · ${report.analyzed_at} · ${sourceLabel}`),
      report.source_note ? h("p", { class: "source-note" }, report.source_note) : null,
      h(
        "div",
        { class: "confidence" },
        h("span", {}, `置信度 ${report.confidence}%`),
        h("progress", { max: "100", value: String(confidence), "aria-label": "置信度" }),
      ),
    ),
    h(
      "dl",
      { class: "metrics" },
      metric("現價", formatPrice(report.price)),
      metric("置信度", `${report.confidence}%`),
      metric("進場", report.entry),
      metric("止損", report.stop),
      metric("目標", report.targets),
      metric("倉位", report.position),
      metric("持有", report.horizon),
      metric("消息可信度", report.credibility),
      metric("宏觀", `${signed(report.macro_score)}（${report.regime}）`),
      metric("資金", `${signed(report.flow_score)}（${report.phase}）`),
    ),
    sparkFigure(report.spark),
    questionTemplates(report),
    quotesPanel(report),
    h(
      "section",
      { class: "panel", "aria-labelledby": "gates-title" },
      h("h3", { id: "gates-title" }, "風控閘門"),
      h("ul", { class: "gates" }, report.gates.map(gateItem)),
    ),
    h(
      "section",
      { class: "panel", "aria-labelledby": "risks-title" },
      h("h3", { id: "risks-title" }, "風險提示"),
      plainList(report.risks),
    ),
    detailsPanel(
      "紅軍 · 藍軍辯論",
      h("h4", {}, "紅軍（多方）"),
      plainList(report.bull),
      h("h4", {}, "藍軍（空方）"),
      plainList(report.bear),
      h("p", {}, report.judge_text),
    ),
    detailsPanel(
      "三席發言",
      h("h4", {}, "諸葛 · 宏觀策略官"),
      h("p", {}, report.zhuge_text),
      h("p", {}, report.sector_impact),
      h("h4", {}, "屠夫 · 資金情緒官"),
      h("p", {}, report.butcher_text),
      h("h4", {}, "獨狼 · 個股操盤官"),
      h("p", {}, report.lone_text),
    ),
    detailsPanel(
      "完整報告（Markdown）",
      h("button", { type: "button", class: "ghost", onclick: () => copyReport(report.markdown) }, "複製報告"),
      h("pre", {}, report.markdown),
    ),
    detailsPanel("會議紀錄", h("pre", {}, report.logs.join("\n"))),
  );
  result.hidden = false;
  result.focus();
}

async function fetchReport(ticker, mode) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    const params = new URLSearchParams({ ticker, mode });
    const response = await fetch(`/api/analyze?${params}`, {
      headers: { Accept: "application/json" },
      cache: "no-store",
      signal: controller.signal,
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.error ?? "分析失敗，請稍後再試。");
    return body;
  } finally {
    clearTimeout(timer);
  }
}

async function fetchOfflineReport(ticker) {
  const { status, body } = await analyzeOffline(ticker, setStatus).catch(() => {
    throw new Error("離線引擎載入失敗。首次使用需要網路下載引擎，請連線後重試。");
  });
  if (status !== 200) throw new Error(body.error ?? "分析失敗，請稍後再試。");
  return body;
}

tickerInput.addEventListener("invalid", () => tickerInput.setCustomValidity(tickerInput.title));
tickerInput.addEventListener("input", () => tickerInput.setCustomValidity(""));

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const ticker = tickerInput.value.trim().toUpperCase();
  const mode = new FormData(form).get("mode");

  setBusy(true);
  setStatus("會議進行中：抓資料、三席發言、紅藍辯論、風控。");
  try {
    const report = mode === "mock" ? await fetchOfflineReport(ticker) : await fetchReport(ticker, mode);
    renderReport(report);
    setStatus(`${report.ticker} 報告已完成。`);
  } catch (error) {
    result.hidden = true;
    result.replaceChildren();
    const timedOut = error.name === "AbortError";
    setStatus(timedOut ? "等待逾時，請稍後再試。" : error.message, "error");
  } finally {
    setBusy(false);
  }
});

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js");
}
