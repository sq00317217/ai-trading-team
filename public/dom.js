export function h(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value == null || value === false) continue;
    if (typeof value === "function") node.addEventListener(key.replace(/^on/, ""), value);
    else node.setAttribute(key, value === true ? "" : String(value));
  }
  const nodes = children
    .flat()
    .filter((child) => child != null && child !== false)
    .map((child) => (child instanceof Node ? child : document.createTextNode(String(child))));
  node.append(...nodes);
  return node;
}

export function formatPrice(price) {
  return price == null ? "—" : price.toFixed(2);
}

export function formatMoney(value) {
  if (value == null || !Number.isFinite(value)) return "—";
  return value.toLocaleString("zh-Hant", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function formatPct(value) {
  if (value == null || !Number.isFinite(value)) return "—";
  return `${value > 0 ? "+" : ""}${value.toFixed(2)}%`;
}
