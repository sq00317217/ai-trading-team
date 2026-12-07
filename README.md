# ai-trading-team

美股投研決策輔助。輸入股票代碼後，透過 Yahoo 公開資料來源取得行情與近期新聞，產生諸葛、屠夫、獨狼、紅藍辯論、仲裁與風控的判斷報告，並提供角色追問以了解判斷依據。

只輸出研究報告，不連接券商、不下單。需要網路。即時來源失敗時會回報錯誤，不會以模擬資料冒充即時資料。

## 本機啟動

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python3 web_server.py --port 3000
```

開啟 `http://127.0.0.1:3000`，輸入美股代碼並提交。可選 Finnhub 新聞、Polygon 日線與 FRED 殖利率金鑰，設定於 `.env`。

## 測試

```bash
python3 -m unittest tests.test_risk_guard tests.test_web -v
```

## 功能範圍

- 單一即時分析工作流；已移除模擬盤選項與離線模擬引擎入口。
- 已移除盈虧平衡點、進場計算器及止損計算器模板。
- 多源報價參考保留 TradingView、Google Finance；已移除 Stooq。
- 顯示已抓取的近期新聞和來源；新聞本身不保證完整或即時，需核對原文。
- 各角色可展開追問，閱讀對應角色現有分析與風控依據。

Yahoo 公開新聞搜尋回傳最新可用的搜尋結果，但排序與時間戳由資料來源控制。
