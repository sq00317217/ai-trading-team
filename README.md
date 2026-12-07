# ai-trading-team

美股投研決策輔助。輸入代碼，跑完資料、三席、紅藍辯論和風控，輸出 Markdown 報告。

不連接任何券商，沒有下單函式。

## 1. 專案結構

```text
ai-trading-team/
  main.py                          CLI
  web_server.py                    本機網頁預覽（public/ + /api/analyze）
  api/analyze.py                   Vercel Python 函式，與 web_server 共用邏輯
  public/                          手機優先的網頁決策台（HTML / JS / CSS / PWA）
  requirements.txt
  .env.example
  src/ai_trading_team/
    models.py                      dataclass
    indicators.py                  MA / RSI / MACD / ATR
    classify.py                    板塊、分數邊界
    sentiment.py                   新聞語調與來源等級
    pipeline.py                    組裝整條流程
    report.py                      Markdown
    web.py                         網頁用的輸入檢查與 JSON 回應
    data/collector.py              mock / live 入口，計算完整度
    data/mock.py                   無金鑰盤況
    data/yahoo.py                  Yahoo，以及可選的 Polygon / Finnhub / FRED
    agents/zhuge.py                諸葛
    agents/butcher.py              屠夫
    agents/lonewolf.py             獨狼
    agents/debate.py               紅軍、藍軍、仲裁
    agents/risk_guard.py           風控閘門
  tests/test_risk_guard.py
  tests/test_web.py
```

網頁決策台（`public/` + `api/analyze.py`）直接呼叫同一條 `pipeline.run`，沒有另一份 TypeScript 版本，規則只有一份。

## 2. 每個檔案做什麼

| 檔案 | 用途 |
| --- | --- |
| `main.py` | `python main.py --ticker NVDA` |
| `models.py` | K 線、指標、三席觀點、閘門、報告 |
| `indicators.py` | MA20 / 50 / 200、RSI、MACD、ATR |
| `data/collector.py` | 蒐集並計算十項資料完整度 |
| `data/mock.py` | 固定種子的模擬日線、新聞、期權、宏觀 |
| `data/yahoo.py` | 公開行情。有金鑰才會改走付費源 |
| `agents/zhuge.py` | 宏觀分數與板塊影響，不給買賣點 |
| `agents/butcher.py` | 吸籌 / 派發 / 洗盤 / 觀望，消息可信度 |
| `agents/lonewolf.py` | 方向、進場、止損、兩段目標、倉位、週期 |
| `agents/debate.py` | 多方證據、空方反駁、0–100 置信度 |
| `agents/risk_guard.py` | 8% 倉位、3–10% 止損、60% 置信、VIX、殖利率、缺資料 |
| `report.py` | 規定的十五個欄位 |
| `pipeline.py` | logging 與呼叫順序 |
| `web.py` | 網頁用的輸入檢查，呼叫 pipeline 並序列化（分析加鎖，避免會議紀錄串線） |
| `web_server.py` | 本機預覽：`python3 web_server.py --host 0.0.0.0 --port 3000` |
| `api/analyze.py` | `GET /api/analyze?ticker=NVDA&mode=live`，回傳報告 JSON |
| `public/` | 單頁決策台，無建置步驟，可加入 iPhone 主畫面 |

## 3. 安裝

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

只跑模擬盤可以不裝任何金鑰。`python-dotenv` 是唯一依賴。

## 4. 測試

```bash
python3 -m unittest tests.test_risk_guard tests.test_web -v
python3 web_server.py --port 3000
python3 main.py --ticker NVDA --mode mock
python3 main.py --ticker TSLA --mode mock
python3 main.py --ticker AAPL --output reports/AAPL.md
python3 main.py --ticker NVDA
```

最後一行會打公開行情。失敗時自動改模擬，並在報告裡寫明。

## 5. 接入真實數據

預設 live 已經在用免金鑰來源：

- 日線與現價：Yahoo chart
- VIX、十年期、13 週短債：Yahoo `^VIX`、`^TNX`、`^IRX`
- 新聞：Yahoo search
- 期權 Call/Put、未平倉、異常成交：Yahoo option chain（需要 crumb）

利率路徑是由短債和十年期推的，不是 CME FedWatch。

有金鑰時，同一支程式會自動改來源，失敗就退回 Yahoo：

| 變數 | 用途 |
| --- | --- |
| `POLYGON_API_KEY` | 調整後日 K，取代 Yahoo 日線 |
| `FINNHUB_API_KEY` | 公司新聞 |
| `FRED_API_KEY` | `DGS10` 十年期殖利率 |

不要把券商金鑰放進來。這個專案沒有下單模組，也不該加。
