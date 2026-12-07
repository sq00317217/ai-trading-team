import { h } from "./dom.js";

const ROLE_DEFINITIONS = [
  { id: "zhuge", name: "諸葛 · 宏觀策略官", question: "宏觀環境為何支持或壓抑這個趨勢？", text: (r) => `${r.zhuge_text || "宏觀判斷資料不足。"}\n${r.sector_impact || ""}` },
  { id: "butcher", name: "屠夫 · 資金情緒官", question: "近期消息與資金訊號如何影響判斷？", text: (r) => r.butcher_text || "暫無資金與消息判斷。" },
  { id: "lonewolf", name: "獨狼 · 個股操盤官", question: "個股趨勢的主要技術依據是什麼？", text: (r) => r.lone_text || "暫無個股技術判斷。" },
  { id: "debate", name: "仲裁 · 紅藍辯論", question: "多空證據為何導致目前結論？", text: (r) => `${r.judge_text || "暫無仲裁說明。"}\n風控前方向：${r.action_raw || "未知"}。` },
  { id: "risk", name: "風控閘門", question: "哪些限制改變或阻止了最終結論？", text: (r) => (r.gates || []).map((g) => `[${g.status}] ${g.rule}：${g.detail}`).join("\n") || "沒有風控資料。" },
];

export function roleQuestions(report) {
  return ROLE_DEFINITIONS.map((role) => {
    const answer = h("p", { class: "role-answer", hidden: true }, role.text(report));
    const button = h("button", { type: "button", class: "role-question", "aria-expanded": "false", "aria-controls": `role-${role.id}`,
      onclick: () => { const expanded = button.getAttribute("aria-expanded") === "true"; button.setAttribute("aria-expanded", String(!expanded)); answer.hidden = expanded; },
    }, `問 ${role.name}：${role.question}`);
    answer.id = `role-${role.id}`;
    return h("article", { class: "role-card" }, button, answer);
  });
}
