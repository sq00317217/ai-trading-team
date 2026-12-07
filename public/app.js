import { formatPrice, h } from "./dom.js";
import { roleQuestions } from "./templates.js";

const form = document.getElementById("desk-form");
const tickerInput = document.getElementById("ticker");
const submitButton = document.getElementById("submit");
const statusLine = document.getElementById("status");
const result = document.getElementById("result");
const REQUEST_TIMEOUT_MS = 90_000;

function setStatus(message, tone = "") {
  statusLine.textContent = message;
  statusLine.dataset.tone = tone;
}
function setBusy(busy) {
  submitButton.disabled = busy;
  submitButton.textContent = busy ? "會議進行中…" : "召開投研會";
  form.setAttribute("aria-busy", String(busy));
}
function panel(title, ...children) {
  return h("section", { class: "panel" }, h("h3", {}, title), ...children);
}
function list(items) {
  return h("ul", { class: "plain-list" }, ...(items?.length ? items : ["目前沒有資料"]).map((text) => h("li", {}, text)));
}
function renderNews(items) {
  if (!items?.length) return panel("近期新聞與消息", h("p", { class: "hint" }, "目前沒有抓取到近期新聞；新聞缺失不代表利多或利空。"));
  return panel("近期新聞與消息", h("p", { class: "hint" }, "新聞標題與來源供角色分析參考；請開啟原始來源核實內容與時效。"),
    h("ul", { class: "news-list" }, ...items.map((item) => h("li", { class: "news-item" },
      h("strong", {}, item.title),
      h("p", { class: "hint" }, `${item.source || "未知來源"} · 來源可信度：${item.credibility || "未評估"}`),
      item.url ? h("a", { href: item.url, target: "_blank", rel: "noopener noreferrer" }, "查看來源") : null,
    ))),
  );
}
function renderReport(report) {
  const roles = roleQuestions(report);
  result.replaceChildren(
    h("article", { class: "verdict", "aria-labelledby": "verdict-title" },
      h("p", { class: "eyebrow" }, report.name && report.name !== report.ticker ? `${report.ticker} · ${report.name}` : report.ticker),
      h("h2", { id: "verdict-title", class: "action" }, report.action),
      h("p", { class: "meta" }, `${report.sector} · ${report.analyzed_at} · 即時行情`),
      report.source_note ? h("p", { class: "source-note" }, report.source_note) : null,
      h("p", {}, `置信度 ${report.confidence}% · 現價 ${formatPrice(report.price)}`),
    ),
    renderNews(report.news),
    panel("角色判斷與追問", h("p", { class: "hint" }, "點選問題，查看角色依據與不同角色可能分歧的原因。"), ...roles),
    panel("紅軍 · 支持趨勢", list(report.bull)),
    panel("藍軍 · 反方證據", list(report.bear)),
    panel("風控閘門", h("ul", { class: "gates" }, ...(report.gates || []).map((gate) => h("li", { class: "gate", "data-status": gate.status }, h("span", { class: "gate-status" }, gate.status), h("div", { class: "gate-body" }, h("strong", {}, gate.rule), h("p", {}, gate.detail))))),
    panel("風險提示", list(report.risks)),
    h("details", { class: "panel" }, h("summary", {}, "完整報告（Markdown）"), h("pre", {}, report.markdown || "")),
    h("details", { class: "panel" }, h("summary", {}, "會議紀錄"), h("pre", {}, (report.logs || []).join("\n"))),
  );
  result.hidden = false;
  result.focus();
}
async function fetchReport(ticker) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    const response = await fetch(`/api/analyze?${new URLSearchParams({ ticker })}`, {
      headers: { Accept: "application/json" }, cache: "no-store", signal: controller.signal,
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.error || "分析失敗，請稍後再試。");
    return body;
  } finally { clearTimeout(timer); }
}
tickerInput.addEventListener("invalid", () => tickerInput.setCustomValidity(tickerInput.title));
tickerInput.addEventListener("input", () => tickerInput.setCustomValidity(""));
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const ticker = tickerInput.value.trim().toUpperCase();
  setBusy(true);
  setStatus("會議進行中：抓取即時行情與近期新聞，整理角色判斷、辯論和風控。請稍候…");
  try {
    const report = await fetchReport(ticker);
    renderReport(report);
    setStatus(`${report.ticker} 分析完成。`);
  } catch (error) {
    result.hidden = true;
    result.replaceChildren();
    setStatus(error.name === "AbortError" ? "等待逾時，請稍後再試。" : error.message, "error");
  } finally { setBusy(false); }
});
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");
