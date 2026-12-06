# Key Price Lab — 獨立台股關鍵價位分析原型（PL-03）

> **定位**：完全獨立於 Investor Twin 主程式（埠口 `8765`）之外的台股關鍵價位觀察與驗證工具（獨立埠口 `8777`）。
> **原則**：100% 確定性數學計算、零付費資料源、零 AI 心算、嚴禁買賣建議（`Impact ≠ Recommendation`）。本機快取（`_cache/`）與個人觀察筆記（`_notes/`）均已受 `.gitignore` 保護，不上傳 GitHub。

---

## 一、如何啟動

在 PowerShell 執行：
```powershell
powershell -ExecutionPolicy Bypass -File C:\InvestorTwin\labs\key-price\start-key-price.ps1
```

啟動後即可在瀏覽器開啟：
- 本機：`http://localhost:8777/`
- Tailscale（筆電／平板／手機）：`http://<你的-tailscale-主機名>:8777/`

---

## 二、六大確定性關鍵價位與理由維度

1. **歷史成交密集區（Volume Profile，日線估算 `[ESTIMATE]`）**：計算近半年／一年最大量核心帶（VPOC）、70% 核心成交區（VAL–VAH）與前三大高量節點（HVN）。
2. **波段轉折支撐／壓力聚類（Swing Pivot Clustering）**：偵測波段局部高低點並以 ±3% 聚類，列出實際測試次數與發生日期。
3. **統計極端與均線位階（對齊 Handbook 4.4）**：日線與週線 Bollinger Bands ±2σ（含 Z-Score 與 %B）、半年線（MA120）、年線（MA240）與區間高低點。
4. **未回補跳空缺口（Unfilled Gaps ≥ 2%）**：標記尚未回補的向上／向下跳空缺口帶。
5. **突破（跌破）前高（前低）**：偵測近 15 個交易日是否站上前高（前高轉支撐）或跌破前低（前低轉壓力），並標出最近上方待突破前高與下方防守前低。
6. **突破（跌破）月線（MA20）、季線（MA60）**：精準追蹤最新一次向上突破／向下跌破月線與季線之日期、維持天數、均線斜率與乖離率。

所有候選因子會自動以 ±2.6% 進行**多重匯聚聚類（Confluence）**，收斂成最關鍵的壓力帶、現價匯聚帶與支撐帶，並逐條說明數學依據。

---

## 三、未來整合至 Investor Twin 的設計

`key_price_engine.py` 與 `data_fetcher.py` 採純標準 JSON 介面設計；未來若實戰驗證具決策價值，可直接零重工掛入 Investor Twin 的「📋 投資個案（`#cases`）」詳情頁與 `Position Playbook`。
