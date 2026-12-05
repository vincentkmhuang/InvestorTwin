# Investor Twin — 前端設計規範（Design System V1.0）

> **治理位階**：本文件從屬於 [Investor Twin Handbook V2.0](Investor%20Twin%20Handbook%20V2.0.md)（Phase 3 UI / UX），作為後續所有介面美化的**單一視覺與版面基準**。
> **實作載體**：所有 Design Tokens 均集中定義於主樣式表 [style.css](../style.css) 的 `:root` CSS 變數區塊；各頁面與元件模組**禁止自行硬編碼色碼或私設字級**。

---

## 一、視覺基調與定位

- **風格定位**：**高可讀性、低視覺疲勞的研究工作檯（Calm Research Workbench）**——長時間閱讀晨報、財報表格、研究卡片與估值矩陣時不刺眼、不干擾邏輯判斷。
- **主題基調**：現行採**乾淨淺色工作檯**（畫布底色 `#F8FAFC`、純白內容卡片 `#FFFFFF`、細邊框 `#E2E8F0`、低對比微陰影層次；左側導覽欄採沉穩深岩灰 `#1F2937` 建立工作區錨點）。
- **未來深色主題擴充準備**：所有色彩皆透過語意變數（`--it-bg-*`、`--it-text-*`、`--it-border-*`）抽象化，未來若需深色模式，只需於 `[data-theme="dark"]` 覆寫同一組變數即可全站切換，無須重寫頁面樣式。

---

## 二、色彩與語意系統（CSS Variables）

### 1. 表面與結構色（Surface & Border）

| CSS 變數 | 預設值 | 用途 |
|---|---|---|
| `--it-bg-canvas` | `#F8FAFC` | 全站主工作區畫布底色 |
| `--it-bg-surface` | `#FFFFFF` | 主要卡片（`.box`）與表格內容底色 |
| `--it-bg-surface-subtle` | `#F1F5F9` | 表頭、次級區塊、膠囊預設底色 |
| `--it-bg-surface-tint` | `#FBFDFF` | 互動式草稿卡、觀察卡、檢查卡柔和底色 |
| `--it-bg-sidebar` | `#1F2937` | 左側主導覽欄底色 |
| `--it-bg-sidebar-item` | `#334155` | 導覽項目預設底色 |
| `--it-bg-sidebar-active` | `#475569` | 導覽項目啟用底色 |
| `--it-border-subtle` | `#E2E8F0` | 卡片外框、表格格線、分隔線（標準細邊框） |
| `--it-border-strong` | `#CBD5E1` | 輸入框邊框、次要按鈕外框、強調容器邊框 |

### 2. 文字階層色（Typography Colors）

| CSS 變數 | 預設值 | 用途 |
|---|---|---|
| `--it-text-primary` | `#0F172A` | 頁面主標題、卡片標題、關鍵數據 |
| `--it-text-body` | `#1E293B` | 正文、報告內文、表格主欄位 |
| `--it-text-secondary` | `#334155` | 次要說明、摘要、清單文字 |
| `--it-text-muted` | `#64748B` | 輔助標籤、日期 `asOf`、來源說明、角色副標 |
| `--it-text-subtle` | `#94A3B8` | 極次要標籤、側邊欄版本號 |
| `--it-text-inverse` | `#FFFFFF` | 深色按鈕與導覽欄文字 |

### 3. 品牌互動與強調色（Accent & Action）

| CSS 變數 | 預設值 | 用途 |
|---|---|---|
| `--it-accent-primary` | `#1D4ED8` | 主要連結、研究卡直達膠囊、資訊邊條 |
| `--it-accent-primary-soft` | `#EFF6FF` | 資訊提示條、連結膠囊淡底 |
| `--it-accent-primary-border` | `#BFDBFE` | 資訊提示條外框 |
| `--it-btn-primary-bg` | `#1F2937` | 主要操作按鈕底色（克制深灰，不搶內容焦點） |
| `--it-btn-primary-hover` | `#334155` | 主要操作按鈕懸停底色 |

### 4. 語意狀態色（嚴格區分「市場漲跌」與「風險／稽核／證據」）

> **重要原則**：市場漲跌色只用於行情與漲跌幅；風險／稽核／決策觸發色只用於系統判斷與燈號，兩者語意不可混用。

#### (A) 市場漲跌色（依市場慣例區分 — 決策 D-012）
> **依市場慣例原則**：台股指數與台股個股（`data-market="tw"`）採**紅漲綠跌**；美股、全球指數、匯率與大宗商品（`data-market="intl"`）採**綠漲紅跌**。

| CSS 變數 | 預設值 | 用途 |
|---|---|---|
| `--it-tw-up` / `--it-tw-up-bg` | `#B91C1C` / `#FEF2F2` | 台股上漲（紅漲） |
| `--it-tw-down` / `--it-tw-down-bg` | `#15803D` / `#F0FDF4` | 台股下跌（綠跌） |
| `--it-intl-up` / `--it-intl-up-bg` | `#15803D` / `#F0FDF4` | 美股／國際上漲（綠漲） |
| `--it-intl-down` / `--it-intl-down-bg` | `#B91C1C` / `#FEF2F2` | 美股／國際下跌（紅跌） |
| `--it-market-flat` / `--it-market-flat-bg` | `#475569` / `#F1F5F9` | 平盤／無變動 |

#### (B) 系統狀態與風險燈號色（對齊 Rev A8 🔴🟡🟢、`model-audit`、`Decision Trigger`）
| CSS 變數 | 文字色 / 淡底色 / 邊框色 | 對應語意 |
|---|---|---|
| `--it-status-positive*` | `#166534` / `#DCFCE7` / `#86EFAC` | 🟢 低風險、`PASS`、`SUPPORTED`、已核准入庫、`NO_ACTION_MONITOR` |
| `--it-status-warning*` | `#92400E` / `#FEF3C7` / `#F59E0B` | 🟡 中風險、`WARN`、`CHALLENGED`、`RE_RUN_VALUATION`、`[UNSOURCED]` |
| `--it-status-danger*` | `#991B1B` / `#FEE2E2` / `#FCA5A5` | 🔴 高風險、`CRITICAL`、`TRIGGERED`、`TRIGGER_DECISION_REVIEW` |
| `--it-status-info*` | `#1D4ED8` / `#DBEAFE` / `#93C5FD` | 資訊標記、待審核、官方來源標章 |
| `--it-status-neutral*` | `#475569` / `#F1F5F9` / `#CBD5E1` | `UNKNOWN`、`UNVERIFIED`、未啟用、平靜無變化 |

#### (C) 四級證據分離色（Handbook Ch.3 H4 專屬）
| CSS 變數 | 預設值 | 對應證據等級 |
|---|---|---|
| `--it-evidence-fact` | `#0F766E` | `[FACT]`（可驗證一手事實） |
| `--it-evidence-estimate` | `#A16207` | `[ESTIMATE]`（官方指引／外部估計） |
| `--it-evidence-inference` | `#1D4ED8` | `[INFERENCE]`（邏輯推論） |
| `--it-evidence-unknown` | `#64748B` | `[UNKNOWN]` / `[UNSOURCED]` |

---

## 三、排版階層與等寬數字規範

### 1. 字體族（Font Stack）
- `--it-font-sans`：`'Segoe UI', 'Microsoft JhengHei', 'PingFang TC', 'Noto Sans TC', system-ui, -apple-system, sans-serif`（Windows 11 繁體中文清晰渲染優先）
- `--it-font-mono`：`'Cascadia Mono', 'Consolas', ui-monospace, SFMono-Regular, monospace`（程式碼、Slug ID、版本號）

### 2. 字級與行高階層（Type Scale）

| 階層 | CSS 變數（字級 / 行高 / 字重） | 適用元件 |
|---|---|---|
| **頁面主標題** | `--it-text-page-title` (`24px` / `1.3` / `700`) | 頂部 `h1#title` |
| **模組標題** | `--it-text-section-title` (`18px` / `1.35` / `700`) | 各區塊 `.box > h2` |
| **卡片標題** | `--it-text-card-title` (`15px` / `1.4` / `650`) | 次級標題 `h3`、新聞卡／研究卡／個案標題 |
| **正文** | `--it-text-body-size` (`14px` / `1.6` / `400`) | 摘要、報告內文、表格主內文 |
| **緊湊內文** | `--it-text-sm` (`13px` / `1.5` / `400`) | 多欄數據表、按鈕、表單欄位、清單項目 |
| **輔助標籤** | `--it-text-xs` (`12px` / `1.4` / `500`) | `asOf` 日期、來源、免責聲明、徽章（Badge） |

### 3. 財務數據等寬對齊鐵律（Tabular Numerals）
- **規則**：全站所有報價、漲跌幅、本益比（P/E）、股價淨值比（P/B）、殖利率、EPS、毛利率、bps 變化、安全邊際 `buyUnder` 與損益金額，**一律套用**：
  ```css
  font-variant-numeric: tabular-nums;
  font-feature-settings: "tnum" 1;
  ```
- **套用方式**：
  - 基礎層已自動套用於所有 `table`、`th`、`td`、`input[type="number"]`、市場資訊表與估值摘要元素。
  - 後續各模組美化時，凡獨立顯示數字的 `span` / `div` / `td` 統一加上 `.it-num`（右對齊數值欄可併用 `.it-num-right`）。

---

## 四、間距、圓角與陰影層次（Spacing, Radius & Elevation）

- **間距刻度（4px 基準）**：`--it-space-1` (`4px`)、`--it-space-2` (`8px`)、`--it-space-3` (`12px`)、`--it-space-4` (`16px`)、`--it-space-5` (`20px`)、`--it-space-6` (`24px`)
- **圓角刻度**：`--it-radius-sm` (`6px`，按鈕／輸入框／小卡)、`--it-radius-md` (`8px`，子卡片／表格容器)、`--it-radius-lg` (`10px`，主卡片 `.box`)、`--it-radius-pill` (`999px`，膠囊徽章)
- **微陰影層次**：
  - `--it-shadow-card`：`0 1px 2px rgba(15, 23, 42, 0.05), 0 1px 1px rgba(15, 23, 42, 0.03)`（主卡片 `.box` 輕微浮起感，不厚重）
  - `--it-shadow-subtle`：`0 1px 1px rgba(15, 23, 42, 0.04)`（子卡片與互動按鈕）

---

## 五、跨裝置與防截斷底線（Windows 11 桌機 ＋ Tailscale 遠端／窄螢幕）

1. **防橫向爆版（Zero Horizontal Page Overflow）**
   - 全域啟用 `box-sizing: border-box;`。
   - `main` 與所有 CSS Grid / Flex 容器的直接子元素一律套用 `min-width: 0;`（避免長網址、長 `<pre>` 或寬表格把整個頁面撐開）。
2. **長文字自然換行，嚴禁硬切截斷**
   - 標題、摘要、研究結論、新聞內文與清單項目**禁止使用 `white-space: nowrap; overflow: hidden; text-overflow: ellipsis;` 硬切重要投資文字**。
   - 統一設定 `overflow-wrap: anywhere; word-break: break-word;`，確保中文長句與英文長 URL／代號皆可自然換行。
3. **多欄數據表格防擠壓規則**
   - 所有多欄表格外層必須包覆 `.it-table-wrap`（或既有 `.reva2-table-wrap`）：`width: 100%; max-width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch;`。
   - 表格儲存格維持舒適內距（桌機 `8px 10px`、窄螢幕不小於 `7px 8px`）與行高（`1.45`），表頭簡短欄位可不換行、說明欄位允許自然換行。
4. **窄螢幕響應式保留契約**
   - 完整保留既有 `@media (max-width: 900px) and (orientation: landscape)` 行動橫屏規則（確保既有版面契約與回歸測試 100% 相容）。
   - 於直屏窄螢幕（`@media (max-width: 768px)`）中，後續美化階段可安全將多欄網格退回單欄，確保 Tailscale 手機遠端瀏覽免左右滑動。

---

## 六、後續各頁面模組美化套用順序（待你確認規範後分批執行）

1. **階段 3A**：Morning Brief（統一 10 項市場表數字右對齊與 `tabular-nums`、確認漲跌色慣例、強化新聞／事件卡閱讀節奏）
2. **階段 3B**：Today Workspace & Research Queue（強化投資意義變化卡、Investor Watch、Investment Check 視覺層級與操作區分）
3. **階段 3C**：Research Cards & Knowledge Explorer（優化研究卡結論／歷史／來源排版與 AI 市場研究工作流區塊一致性）
4. **階段 3D**：Investment Cases（優化估值區間表、敏感度／稽核狀態徽章、Model Builder 與 Earnings Reviewer 操作體驗）
