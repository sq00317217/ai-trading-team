const PYODIDE_BASE = "/vendor/pyodide/";
const PY_ROOT = "/home/pyodide";

let enginePromise;

async function fetchText(url) {
  const response = await fetch(url, { cache: "no-cache" });
  if (!response.ok) throw new Error(`無法載入 ${url}（${response.status}）`);
  return response.text();
}

async function bootEngine(onProgress) {
  onProgress?.("首次使用：載入離線引擎，約需十幾秒。之後可離線使用。");
  const { loadPyodide } = await import(`${PYODIDE_BASE}pyodide.mjs`);
  const pyodide = await loadPyodide({ indexURL: PYODIDE_BASE });

  const manifest = JSON.parse(await fetchText("/py/manifest.json"));
  for (const file of manifest.files) {
    const source = await fetchText(`/py/${file}`);
    const path = `${PY_ROOT}/${file}`;
    pyodide.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
    pyodide.FS.writeFile(path, source);
  }

  pyodide.runPython(`
import sys
if "${PY_ROOT}" not in sys.path:
    sys.path.insert(0, "${PY_ROOT}")
from ai_trading_team.browser import analyze_json
`);
  return pyodide;
}

export function loadEngine(onProgress) {
  enginePromise ??= bootEngine(onProgress).catch((error) => {
    enginePromise = undefined;
    throw error;
  });
  return enginePromise;
}

export async function analyzeOffline(ticker, onProgress) {
  const pyodide = await loadEngine(onProgress);
  pyodide.globals.set("ticker", ticker);
  const raw = pyodide.runPython("analyze_json(ticker)");
  const { status, body } = JSON.parse(raw);
  return { status, body };
}
