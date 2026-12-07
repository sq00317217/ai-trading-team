import { formatMoney, formatPct, formatPrice, h } from "./dom.js";

const TABS = [
  { id: "entry", label: "進場指南", question: "現在能進場嗎？在哪裡進？", render: entryGuide },
  { id: "breakeven", label: "盈虧平衡點", question: "買進後要漲到多少才不虧？", render: breakevenCalc },
  { id: "stop", label: "止損位", question: "止損放哪裡？該買多少股？", render: stopCalc },
];

function toNumber(input) {
  const value = Number.parseFloat(input.value.replace(/,/g, ""));
  return Number.isFinite(value) ? value : NaN;
}

function numberField(id, label, value, hint) {
  const input = h("input", {
    id,
    type: "text",
    inputmode: "decimal",
    autocomplete: "off",
    class: "num-input",
    value: value == null ? "" : String(value),
    "aria-describedby": hint ? `${id}-hint` : null,
  });
  const field = h(
    "div",
    { class: "field" },
    h("label", { class: "field-label", for: id }, label),
    input,
    hint ? h("p", { id: `${id}-hint`, class: "hint" }, hint) : null,
  );
  return { field, input };
}

function resultRow(label, value, tone) {
  return h("div", { class: "calc-row", "data-tone": tone ?? null }, h("dt", {}, label), h("dd", {}, value));
}

function roundPrice(price) {
  return price == null ? null : Math.round(price * 100) / 100;
}

function checkState(pass) {
  if (pass == null) return { status: "缺資料", tone: "muted" };
  return pass ? { status: "符合", tone: "buy" } : { status: "未符合", tone: "warn" };
}

function compare(a, b) {
  return a == null || b == null ? null : a > b;
}

function entryGuide(report) {
  const ind = report.indicators ?? {};
  const price = report.price;
  const blocked = report.gates.some((gate) => gate.status === "攔截");
  const checks = [
    ["價格在 MA200 之上", compare(price, ind.ma200), `現價 ${formatPrice(price)} / MA200 ${formatPrice(ind.ma200)}`],
    ["MA20 高於 MA200（中期趨勢向上）", compare(ind.ma20, ind.ma200), `MA20 ${formatPrice(ind.ma20)}`],
    ["價格在 MA20 之上（短期轉強）", compare(price, ind.ma20), `距 MA20 ${ind.ma20 ? formatPct(((price - ind.ma20) / ind.ma20) * 100) : "—"}`],
    ["RSI 介於 40–70（不追高也不接刀）", ind.rsi == null ? null : ind.rsi >= 40 && ind.rsi <= 70, `RSI ${ind.rsi == null ? "—" : ind.rsi.toFixed(1)}`],
    ["MACD 柱狀為正（動能向上）", ind.macdHist == null ? null : ind.macdHist > 0, `柱狀 ${ind.macdHist == null ? "—" : ind.macdHist.toFixed(2)}`],
    ["風控閘門沒有攔截", !blocked, blocked ? "有閘門攔截" : "全部放行"],
  ];
  const passed = checks.filter(([, pass]) => pass === true).length;
  const verdict =
    report.action === "買入"
      ? `系統建議進場區間 ${report.entry}，止損 ${report.stop}。`
      : `系統結論為「${report.action}」，目前不建議進場；等下方未符合的條件轉為符合再重新分析。`;

  return h(
    "div",
    { class: "tpl-body" },
    h("p", { class: "tpl-verdict" }, verdict),
    h("p", { class: "hint" }, `進場條件符合 ${passed} / ${checks.length} 項`),
    h(
      "ul",
      { class: "checklist" },
      checks.map(([label, pass, detail]) => {
        const { status, tone } = checkState(pass);
        return h(
          "li",
          { "data-tone": tone },
          h("span", { class: "check-status" }, status),
          h("div", {}, h("strong", {}, label), h("p", {}, detail)),
        );
      }),
    ),
    h("p", { class: "hint" }, "分批進場可降低單一價位風險：例如先買計畫倉位的一半，站穩 MA20 再補另一半。"),
  );
}

function breakevenCalc(report) {
  const buy = numberField("be-price", "買入價", roundPrice(report.levels?.entry_high ?? report.price));
  const qty = numberField("be-qty", "股數", 100);
  const buyFee = numberField("be-buy-fee", "買入手續費（每筆，美元）", 1);
  const sellFee = numberField("be-sell-fee", "賣出手續費（每筆，美元）", 1);
  const rate = numberField("be-rate", "賣出另扣費率（%）", 0, "例如交易所規費、平台抽成；沒有就填 0。");
  const output = h("dl", { class: "calc-output", "aria-live": "polite" });

  function update() {
    const price = toNumber(buy.input);
    const shares = toNumber(qty.input);
    const feeIn = toNumber(buyFee.input);
    const feeOut = toNumber(sellFee.input);
    const pct = toNumber(rate.input);
    if (!(price > 0) || !(shares > 0) || !(feeIn >= 0) || !(feeOut >= 0) || !(pct >= 0 && pct < 100)) {
      output.replaceChildren(h("p", { class: "hint" }, "請輸入正數：買入價、股數大於 0，費用與費率不可為負。"));
      return;
    }
    const cost = price * shares + feeIn;
    const keep = 1 - pct / 100;
    const breakeven = (cost + feeOut) / (shares * keep);
    const rows = [
      resultRow("總成本（含買入費）", formatMoney(cost)),
      resultRow("盈虧平衡價", formatPrice(breakeven), "accent"),
      resultRow("需上漲", formatPct(((breakeven - price) / price) * 100)),
    ];
    if (report.price != null) {
      const pnl = report.price * shares * keep - feeOut - cost;
      rows.push(resultRow(`以現價 ${formatPrice(report.price)} 賣出`, formatMoney(pnl), pnl >= 0 ? "buy" : "warn"));
    }
    output.replaceChildren(...rows);
  }

  const fields = [buy, qty, buyFee, sellFee, rate];
  fields.forEach(({ input }) => input.addEventListener("input", update));
  update();
  return h(
    "div",
    { class: "tpl-body" },
    h("div", { class: "calc-fields" }, fields.map(({ field }) => field)),
    output,
    h("p", { class: "hint" }, "公式：盈虧平衡價 =（買入價 × 股數 + 買入費 + 賣出費）÷（股數 ×（1 − 費率））。"),
  );
}

function stopCandidates(report, entry) {
  const ind = report.indicators ?? {};
  const list = [];
  if (report.levels?.stop != null) list.push(["系統止損", report.levels.stop, "投研會計算的止損價"]);
  if (ind.atr != null) {
    list.push(["1.5 倍 ATR", entry - 1.5 * ind.atr, `ATR ${ind.atr.toFixed(2)}，波動正常時不易被洗出`]);
    list.push(["2 倍 ATR", entry - 2 * ind.atr, "給更大波動空間，股數要相應減少"]);
  }
  if (ind.ma20 != null && ind.ma20 < entry) list.push(["MA20 下方 1%", ind.ma20 * 0.99, "跌破短期均線即離場"]);
  list.push(["固定 8%", entry * 0.92, "不看指標的保守上限"]);
  return list.filter(([, stop]) => stop > 0 && stop < entry);
}

function stopCalc(report) {
  const entry = numberField("sl-entry", "進場價", roundPrice(report.levels?.entry_high ?? report.price));
  const capital = numberField("sl-capital", "帳戶資金（美元）", 10000);
  const risk = numberField("sl-risk", "單筆可承受虧損（帳戶 %）", 1, "常見做法是 0.5%–2%。");
  const output = h("ul", { class: "stop-list", "aria-live": "polite" });

  function update() {
    const price = toNumber(entry.input);
    const funds = toNumber(capital.input);
    const riskPct = toNumber(risk.input);
    if (!(price > 0) || !(funds > 0) || !(riskPct > 0 && riskPct <= 100)) {
      output.replaceChildren(h("li", { class: "hint" }, "請輸入正數：進場價、資金大於 0，風險 % 介於 0–100。"));
      return;
    }
    const budget = (funds * riskPct) / 100;
    const items = stopCandidates(report, price).map(([name, stop, note]) => {
      const perShare = price - stop;
      const byRisk = Math.floor(budget / perShare);
      const byCash = Math.floor(funds / price);
      const shares = Math.max(0, Math.min(byRisk, byCash));
      return h(
        "li",
        {},
        h("div", { class: "stop-head" }, h("strong", {}, name), h("span", { class: "stop-price" }, formatPrice(stop))),
        h("p", { class: "hint" }, note),
        h(
          "dl",
          { class: "calc-output compact" },
          resultRow("距進場", formatPct((-perShare / price) * 100), "warn"),
          resultRow("建議股數", `${shares} 股${byCash < byRisk ? "（受資金上限）" : ""}`),
          resultRow("觸發時虧損", formatMoney(shares * perShare)),
          resultRow("佔用資金", formatMoney(shares * price)),
        ),
      );
    });
    output.replaceChildren(...(items.length ? items : [h("li", { class: "hint" }, "沒有可用的止損參考。")]));
  }

  [entry, capital, risk].forEach(({ input }) => input.addEventListener("input", update));
  update();
  return h(
    "div",
    { class: "tpl-body" },
    h("div", { class: "calc-fields" }, [entry, capital, risk].map(({ field }) => field)),
    output,
  );
}

export function questionTemplates(report) {
  const tabs = [];
  const panels = [];

  function select(index, focus) {
    tabs.forEach((tab, i) => {
      const active = i === index;
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
      panels[i].hidden = !active;
    });
    if (focus) tabs[index].focus();
  }

  TABS.forEach((tpl, index) => {
    const tabId = `tpl-tab-${tpl.id}`;
    const panelId = `tpl-panel-${tpl.id}`;
    tabs.push(
      h(
        "button",
        {
          type: "button",
          role: "tab",
          id: tabId,
          class: "tpl-tab",
          "aria-controls": panelId,
          onclick: () => select(index, false),
        },
        tpl.label,
      ),
    );
    panels.push(
      h(
        "div",
        { role: "tabpanel", id: panelId, class: "tpl-panel", "aria-labelledby": tabId },
        h("p", { class: "tpl-question" }, `問：${tpl.question}`),
        tpl.render(report),
      ),
    );
  });

  const tablist = h(
    "div",
    {
      role: "tablist",
      class: "tpl-tabs",
      "aria-label": "提問模板",
      onkeydown: (event) => {
        const current = tabs.indexOf(document.activeElement);
        if (current < 0) return;
        const moves = { ArrowRight: 1, ArrowLeft: -1 };
        if (event.key in moves) {
          event.preventDefault();
          select((current + moves[event.key] + tabs.length) % tabs.length, true);
        }
      },
    },
    tabs,
  );

  select(0, false);
  return h(
    "section",
    { class: "panel templates", "aria-labelledby": "tpl-title" },
    h("h3", { id: "tpl-title" }, "提問模板"),
    tablist,
    panels,
  );
}
