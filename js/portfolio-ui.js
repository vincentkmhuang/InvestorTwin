const PortfolioUI = (() => {
  let holdings = [];
  let updatedAt = null;
  let viewMode = 'tier'; // 'tier' | 'core' | 'satellite' | 'category'
  let editingId = null;
  let healthReport = null;
  let aiReviewReport = null;
  let aiReviewLoading = false;
  let aiReviewError = '';

  function esc(v) {
    return String(v ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function toNum(v) {
    if (v == null || v === '') return null;
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function fmtNum(v, digits = 2) {
    const n = toNum(v);
    if (n == null) return '--';
    return n.toLocaleString('en-US', {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits
    });
  }

  function fmtInt(v) {
    const n = toNum(v);
    if (n == null) return '--';
    return n.toLocaleString('en-US', { maximumFractionDigits: 2 });
  }

  function fmtSignedNum(v, digits = 0) {
    const n = toNum(v);
    if (n == null) return '--';
    const prefix = n > 0 ? '+' : '';
    return prefix + n.toLocaleString('en-US', {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits
    });
  }

  function fmtSignedPct(v) {
    const n = toNum(v);
    if (n == null) return '--';
    const prefix = n > 0 ? '+' : '';
    return prefix + (n * 100).toFixed(2) + '%';
  }

  function deltaDir(v) {
    const n = toNum(v);
    if (n == null || n === 0) return 'flat';
    return n > 0 ? 'up' : 'down';
  }

  function getCases() {
    return (typeof DataEngine !== 'undefined' && typeof DataEngine.getCases === 'function')
      ? DataEngine.getCases()
      : [];
  }

  function matchCase(item, cases) {
    if (item.caseId) {
      const byId = cases.find(c => c.id === item.caseId);
      if (byId) return byId;
    }
    const tk = String(item.ticker || '').trim().toUpperCase();
    if (!tk) return null;
    return cases.find(c => String(c?.company?.ticker || '').trim().toUpperCase() === tk) || null;
  }

  function enrichHoldings() {
    const cases = getCases();
    const enriched = holdings.map(raw => {
      const linked = matchCase(raw, cases);
      const shares = toNum(raw.shares);
      const avgCost = toNum(raw.avgCost);
      const casePrice = toNum(linked?.valuation?.currentPrice);
      const price = toNum(raw.currentPrice) ?? casePrice;
      const marketValue = (shares != null && price != null) ? shares * price : null;
      const costBasis = (shares != null && avgCost != null) ? shares * avgCost : null;
      const pnl = (marketValue != null && costBasis != null) ? (marketValue - costBasis) : null;
      const returnPct = (pnl != null && costBasis != null && costBasis > 0) ? (pnl / costBasis) : null;
      return {
        ...raw,
        tier: raw.tier === 'satellite' ? 'satellite' : 'core',
        market: raw.market === 'intl' ? 'intl' : 'tw',
        category: String(raw.category || '').trim() || '未分類',
        shares,
        avgCost,
        effectivePrice: price,
        priceFromCase: toNum(raw.currentPrice) == null && casePrice != null,
        marketValue,
        costBasis,
        pnl,
        returnPct,
        targetWeightPct: toNum(raw.targetWeightPct),
        linkedCase: linked
      };
    });

    const totalMV = enriched.reduce((sum, r) => sum + (r.marketValue || 0), 0);
    enriched.forEach(r => {
      r.weightPct = (totalMV > 0 && r.marketValue != null) ? (r.marketValue / totalMV) * 100 : null;
    });
    return { rows: enriched, totalMV, cases };
  }

  async function load() {
    try {
      const res = await fetch('/api/portfolio?t=' + Date.now());
      if (res.ok) {
        const data = await res.json();
        holdings = Array.isArray(data.items) ? data.items : [];
        updatedAt = data.updated || null;
        return holdings;
      }
    } catch (_) {}
    try {
      const fallback = await fetch('data/portfolio.json?t=' + Date.now());
      if (fallback.ok) {
        const data = await fallback.json();
        holdings = Array.isArray(data.items) ? data.items : [];
        updatedAt = data.updated || null;
        return holdings;
      }
    } catch (_) {}
    holdings = [];
    updatedAt = null;
    return holdings;
  }

  async function loadHealth() {
    try {
      const res = await fetch('/api/portfolio/health?t=' + Date.now());
      if (res.ok) {
        const data = await res.json();
        if (data && data.ok && data.health) {
          healthReport = data.health;
          return healthReport;
        }
      }
    } catch (_) {}
    return healthReport;
  }

  async function runAiReview() {
    aiReviewLoading = true;
    aiReviewError = '';
    render();
    try {
      const res = await fetch('/api/portfolio/review', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({})
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.ok || !data.review) {
        aiReviewError = data.message || '產生 AI 投組深度覆盤失敗，請確認本機 Gemini API Key。';
      } else {
        aiReviewReport = data.review;
        if (data.review.deterministicHealth) {
          healthReport = data.review.deterministicHealth;
        }
      }
    } catch (err) {
      aiReviewError = '無法連線至本機投組覆盤 API：' + (err?.message || String(err));
    } finally {
      aiReviewLoading = false;
      render();
    }
  }

  async function post(payload) {
    try {
      const res = await fetch('/api/portfolio', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        return { ok: false, message: data.message || data.error || '儲存失敗' };
      }
      holdings = Array.isArray(data.items) ? data.items : holdings;
      return { ok: true, data };
    } catch (_) {
      return { ok: false, message: '無法連線至本機伺服器（請透過 serve.ps1 開啟）' };
    }
  }

  function renderSummaryBar(rows, totalMV, cases) {
    const coreRows = rows.filter(r => r.tier === 'core');
    const satRows = rows.filter(r => r.tier === 'satellite');
    const coreMV = coreRows.reduce((s, r) => s + (r.marketValue || 0), 0);
    const satMV = satRows.reduce((s, r) => s + (r.marketValue || 0), 0);
    const corePct = totalMV > 0 ? (coreMV / totalMV) * 100 : 0;
    const satPct = totalMV > 0 ? (satMV / totalMV) * 100 : 0;

    const totalCost = rows.reduce((s, r) => s + (r.costBasis || 0), 0);
    const totalPnl = rows.reduce((s, r) => s + (r.pnl || 0), 0);
    const hasPnl = rows.some(r => r.pnl != null);
    const totalRet = (hasPnl && totalCost > 0) ? (totalPnl / totalCost) : null;
    const linkedCount = rows.filter(r => !!r.linkedCase).length;

    // Determine primary display market convention for portfolio total (default TW per Investor DNA)
    const intlCount = rows.filter(r => r.market === 'intl').length;
    const dominantMarket = (rows.length > 0 && intlCount === rows.length) ? 'intl' : 'tw';

    return `<section class="box pf-summary-box">
      <div class="section-head-row">
        <div>
          <h2>投資組合檢視（Portfolio Review）</h2>
          <p class="section-role muted">核心持股（8–10 年）與衛星持股（3–5 年）分群檢視 · 僅作紀錄與對照，不構成買賣建議</p>
        </div>
        <div class="section-head-right">
          <span class="it-badge it-badge-neutral it-num">${updatedAt ? `更新：${esc(updatedAt)}` : '本機私密紀錄（不上傳）'}</span>
          <button type="button" class="mr-btn-primary" id="pfToggleAddBtn">＋ 新增持股紀錄</button>
        </div>
      </div>

      <div class="pf-kpi-grid">
        <div class="ic-kpi-card">
          <span class="rc-kpi-label">總持股市值（估算）</span>
          <div class="ic-kpi-primary it-num">${totalMV > 0 ? esc(fmtNum(totalMV, 0)) : '--'}</div>
          <span class="rc-kpi-sub it-num">共 ${rows.length} 檔（核心 ${coreRows.length} · 衛星 ${satRows.length}）</span>
        </div>

        <div class="ic-kpi-card">
          <span class="rc-kpi-label">核心 / 衛星配置比例</span>
          <div class="pf-alloc-nums it-num">
            <span><i class="pf-dot pf-dot-core"></i>核心 <strong>${totalMV > 0 ? corePct.toFixed(1) + '%' : '--'}</strong></span>
            <span><i class="pf-dot pf-dot-sat"></i>衛星 <strong>${totalMV > 0 ? satPct.toFixed(1) + '%' : '--'}</strong></span>
          </div>
          <div class="pf-alloc-bar" aria-label="核心與衛星配置條">
            <div class="pf-alloc-core" style="width:${totalMV > 0 ? corePct.toFixed(1) : 0}%"></div>
            <div class="pf-alloc-sat" style="width:${totalMV > 0 ? satPct.toFixed(1) : 0}%"></div>
          </div>
          <span class="rc-kpi-sub">Core 8–10 年 · Satellite 3–5 年</span>
        </div>

        <div class="ic-kpi-card">
          <span class="rc-kpi-label">未實現損益與報酬率</span>
          <div class="ic-kpi-primary it-num" data-market="${dominantMarket}" data-dir="${hasPnl ? deltaDir(totalPnl) : 'flat'}">${hasPnl ? esc(fmtSignedNum(totalPnl, 0)) : '--'}</div>
          <div class="ic-kpi-row">
            <span class="it-badge it-badge-neutral it-num" data-market="${dominantMarket}" data-dir="${totalRet != null ? deltaDir(totalRet) : 'flat'}">報酬率 ${esc(fmtSignedPct(totalRet))}</span>
          </div>
          <span class="rc-kpi-sub">依市場慣例著色（台股紅漲綠跌／美股綠漲紅跌）</span>
        </div>

        <div class="ic-kpi-card">
          <span class="rc-kpi-label">投資個案覆蓋率</span>
          <div class="ic-kpi-primary it-num">${rows.length ? `${linkedCount} / ${rows.length}` : `0 / ${cases.length}`}</div>
          <span class="rc-kpi-sub">${rows.length ? '持股連結至 Investment Case' : `目前共有 ${cases.length} 筆追蹤個案可對照`}</span>
        </div>
      </div>
    </section>`;
  }

  function renderHealthSection() {
    const h = healthReport;
    const statusMap = {
      HEALTHY: { cls: 'it-badge it-badge-positive', label: 'HEALTHY｜體質穩定' },
      WATCH_WARNINGS: { cls: 'reva8-risk-badge reva8-risk-medium', label: 'WATCH｜有偏移或待檢項' },
      ACTION_NEEDED: { cls: 'reva8-risk-badge reva8-risk-high', label: 'ACTION｜高優先警示' }
    };
    const st = statusMap[h?.overallStatus] || { cls: 'it-badge it-badge-neutral', label: '待連線掃描' };
    const cnt = h?.summaryCounts || {};
    const alerts = Array.isArray(h?.alerts) ? h.alerts : [];

    const pillsHtml = h ? `<div class="pf-health-pills">
      <div class="pf-health-pill"><span class="muted">權重偏移 (±5%)</span><strong class="it-num">${cnt.driftCount ?? 0}</strong></div>
      <div class="pf-health-pill"><span class="muted">未建案持股</span><strong class="it-num">${cnt.uncoveredCount ?? 0}</strong></div>
      <div class="pf-health-pill"><span class="muted">&gt;90 天過期估值</span><strong class="it-num">${cnt.staleCasesCount ?? 0}</strong></div>
      <div class="pf-health-pill"><span class="muted">Thesis 警示</span><strong class="it-num">${cnt.thesisAlertCount ?? 0}</strong></div>
      <div class="pf-health-pill"><span class="muted">高優先風險</span><strong class="it-num">${cnt.highAlerts ?? 0}</strong></div>
      <div class="pf-health-pill"><span class="muted">低於 Buy Under</span><strong class="it-num">${cnt.belowBuyUnderCount ?? 0}</strong></div>
    </div>` : '<p class="muted">正在等待本機確定性體檢掃描（零 API 成本）...</p>';

    let alertsHtml = '';
    if (h) {
      if (!alerts.length) {
        alertsHtml = '<p class="pf-health-ok muted">目前持股與追蹤個案均無異常權重偏移、過期估值或模型稽核警示。</p>';
      } else {
        const sevCls = (s) => s === 'HIGH'
          ? 'reva8-risk-badge reva8-risk-high'
          : (s === 'MEDIUM' ? 'reva8-risk-badge reva8-risk-medium' : 'it-badge it-badge-info');
        alertsHtml = `<ul class="pf-alert-list">${alerts.slice(0, 8).map(a => `<li class="pf-alert-row">
          <div class="pf-alert-main">
            <span class="${sevCls(a.severity)}">${esc(a.severity)} · ${esc(a.code)}</span>
            <span class="pf-alert-msg">${esc(a.message)}</span>
          </div>
          ${a.caseId ? `<button type="button" class="pf-link-btn" data-pf-open-case="${esc(a.caseId)}">檢視個案 →</button>` : ''}
        </li>`).join('')}</ul>`;
      }
    }

    let aiHtml = '';
    if (aiReviewLoading) {
      aiHtml = '<div class="mr-status">正在依確定性數據執行隱性主題相關性與決策紀律覆盤（唯讀，不修改任何持股或個案）...</div>';
    } else if (aiReviewError) {
      aiHtml = `<div class="mr-status mr-status-error">${esc(aiReviewError)}</div>`;
    } else if (aiReviewReport) {
      const r = aiReviewReport;
      const risks = Array.isArray(r.hiddenConcentrationRisks) ? r.hiddenConcentrationRisks : [];
      const attrs = Array.isArray(r.decisionAttributionReviews) ? r.decisionAttributionReviews : [];
      const acts = Array.isArray(r.priorityMaintenanceActions) ? r.priorityMaintenanceActions : [];
      aiHtml = `<div class="pf-ai-review-panel" id="pfAiReviewPanel">
        <div class="dm-head">
          <strong>🧠 AI 投組深度覆盤報告（唯讀草稿 · asOf ${esc(r.asOf || '--')} · Impact ≠ Recommendation）</strong>
          <button type="button" class="mr-btn-secondary" id="pfCloseAiReviewBtn">收合</button>
        </div>
        ${r.executiveSummary ? `<div class="dm-section"><div class="today-meta-label">全投組脈絡總覽</div><p class="dm-text">${esc(r.executiveSummary)}</p></div>` : ''}
        ${risks.length ? `<div class="dm-section"><div class="today-meta-label">隱性主題與供應鏈相關性診斷</div><ul class="dm-list">${risks.map(x =>
          `<li><strong>[${esc(x.evidenceClass || 'INFERENCE')}] ${esc(x.theme || '--')}</strong>（涉及：${esc((x.exposedTickers || []).join('、') || '--')}）— ${esc(x.rationale || '--')}</li>`
        ).join('')}</ul></div>` : ''}
        ${attrs.length ? `<div class="dm-section"><div class="today-meta-label">決策紀律歸因學習（D-011 收斂）</div><ul class="dm-list">${attrs.map(x =>
          `<li><strong>${esc(x.ticker || '--')}</strong> · <em>${esc(x.verdict || '--')}</em> — ${esc(x.lesson || '--')}</li>`
        ).join('')}</ul></div>` : ''}
        ${acts.length ? `<div class="dm-section"><div class="today-meta-label">優先研究與估值維護清單（非買賣指令）</div><ul class="dm-list">${acts.map(x =>
          `<li><strong>[${esc(x.priority || 'P1')}] ${esc(x.target || '--')}</strong>：${esc(x.action || '--')}（${esc(x.why || '--')}）</li>`
        ).join('')}</ul></div>` : ''}
      </div>`;
    }

    return `<section class="box pf-health-box" data-portfolio-health="1">
      <div class="section-head-row">
        <div>
          <h3>🩺 投組健康、偏移與估值時效體檢</h3>
          <p class="section-role muted">確定性零成本即時掃描（權重偏移／集中度／未建案／&gt;90 天過期估值）＋可選 AI 隱性風險與決策歸因覆盤</p>
        </div>
        <div class="section-head-right">
          <span class="${st.cls}">${st.label}</span>
          <button type="button" class="mr-btn-secondary" id="pfRefreshHealthBtn">重新掃描</button>
          <button type="button" class="tv-btn-ai" id="pfRunAiReviewBtn"${aiReviewLoading ? ' disabled' : ''}>🧠 AI 投組深度覆盤</button>
        </div>
      </div>
      ${pillsHtml}
      ${alertsHtml}
      ${aiHtml}
    </section>`;
  }

  function renderToolbar() {
    const modes = [
      { id: 'tier', label: '核心 / 衛星分組' },
      { id: 'core', label: '僅看核心（8–10 年）' },
      { id: 'satellite', label: '僅看衛星（3–5 年）' },
      { id: 'category', label: '依產業類別分組' }
    ];
    return `<div class="pf-toolbar" role="tablist" aria-label="持股分群方式">
      ${modes.map(m =>
        `<button type="button" class="pf-tab-btn${viewMode === m.id ? ' pf-tab-active' : ''}" data-pf-mode="${m.id}">${m.label}</button>`
      ).join('')}
    </div>`;
  }

  function renderHoldingsTable(groupRows, totalMV) {
    if (!groupRows.length) {
      return '<p class="pf-empty-group muted">此分組目前尚無持股紀錄。可點選右上角「＋ 新增持股紀錄」或從下方追蹤個案帶入。</p>';
    }
    return `<div class="pf-scroll-hint muted">← 左右滑動表格檢視完整欄位（首欄與表頭固定） →</div>
    <div class="pf-table-wrap">
      <table class="pf-table">
        <colgroup>
          <col class="pf-col-asset">
          <col class="pf-col-cat">
          <col class="pf-col-shares">
          <col class="pf-col-price">
          <col class="pf-col-price">
          <col class="pf-col-mv">
          <col class="pf-col-wt">
          <col class="pf-col-pnl">
          <col class="pf-col-case">
          <col class="pf-col-act">
        </colgroup>
        <thead>
          <tr>
            <th class="pf-sticky-col">標的 / 代號</th>
            <th>類別</th>
            <th class="it-num-right">股數</th>
            <th class="it-num-right">平均成本</th>
            <th class="it-num-right">現價</th>
            <th class="it-num-right">市值</th>
            <th class="it-num-right">權重 / 目標</th>
            <th class="it-num-right">未實現損益</th>
            <th class="it-num-right">連結個案 / Base</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          ${groupRows.map(r => {
            const marketTag = r.market === 'intl' ? '美股/國際' : '台股';
            const dir = deltaDir(r.pnl);
            const wtActual = r.weightPct != null ? r.weightPct.toFixed(1) + '%' : '--';
            const wtTarget = r.targetWeightPct != null ? r.targetWeightPct.toFixed(1) + '%' : '--';
            const baseVal = toNum(r.linkedCase?.valuation?.base);
            const caseCell = r.linkedCase
              ? `<div class="pf-case-cell">
                   <strong class="it-num">${baseVal != null ? esc(fmtNum(baseVal, 2)) : '--'}</strong>
                   <button type="button" class="pf-link-btn" data-pf-open-case="${esc(r.linkedCase.id)}">估值 →</button>
                 </div>`
              : '<span class="muted">未連結</span>';
            return `<tr>
              <td class="pf-sticky-col">
                <div class="pf-asset-cell">
                  <div class="pf-asset-top">
                    <span class="it-badge rc-badge-ticker it-num">${esc(r.ticker || '--')}</span>
                    <span class="pf-market-tag">${marketTag}</span>
                  </div>
                  <div class="pf-asset-name">${esc(r.name || r.ticker || '--')}</div>
                  ${r.notes ? `<div class="pf-asset-note muted">${esc(r.notes)}</div>` : ''}
                </div>
              </td>
              <td><span class="rc-tag-pill">${esc(r.category)}</span></td>
              <td class="it-num it-num-right">${esc(fmtInt(r.shares))}</td>
              <td class="it-num it-num-right">${esc(fmtNum(r.avgCost, 2))}</td>
              <td class="it-num it-num-right">
                <div>${esc(fmtNum(r.effectivePrice, 2))}</div>
                ${r.priceFromCase ? '<small class="muted">個案價</small>' : ''}
              </td>
              <td class="it-num it-num-right"><strong>${r.marketValue != null ? esc(fmtNum(r.marketValue, 0)) : '--'}</strong></td>
              <td class="it-num it-num-right">
                <div><strong>${wtActual}</strong></div>
                <small class="muted">目標 ${wtTarget}</small>
              </td>
              <td class="it-num it-num-right" data-market="${r.market}" data-dir="${dir}">
                <div><strong>${r.pnl != null ? esc(fmtSignedNum(r.pnl, 0)) : '--'}</strong></div>
                <small>${esc(fmtSignedPct(r.returnPct))}</small>
              </td>
              <td class="it-num-right">${caseCell}</td>
              <td>
                <div class="pf-row-actions">
                  <button type="button" class="pf-act-btn" data-pf-edit="${esc(r.id)}">編輯</button>
                  <button type="button" class="pf-act-btn pf-act-del" data-pf-del="${esc(r.id)}">刪除</button>
                </div>
              </td>
            </tr>`;
          }).join('')}
        </tbody>
      </table>
    </div>`;
  }

  function renderGroupSection(opts, groupRows, totalMV) {
    const groupMV = groupRows.reduce((s, r) => s + (r.marketValue || 0), 0);
    const groupPct = totalMV > 0 ? (groupMV / totalMV) * 100 : 0;
    const groupPnl = groupRows.reduce((s, r) => s + (r.pnl || 0), 0);
    const hasPnl = groupRows.some(r => r.pnl != null);
    const intlAll = groupRows.length > 0 && groupRows.every(r => r.market === 'intl');
    const grpMarket = intlAll ? 'intl' : 'tw';

    return `<section class="box pf-group-card ${opts.accentClass || ''}" data-pf-group="${esc(opts.key)}">
      <div class="section-head-row pf-group-head">
        <div class="section-head-main">
          <h3>${esc(opts.title)}</h3>
          <span class="it-badge ${opts.badgeClass || 'it-badge-neutral'}">${esc(opts.subtitle)}</span>
        </div>
        <div class="pf-group-subtotal it-num">
          <span>${groupRows.length} 檔</span>
          <span>市值 <strong>${groupMV > 0 ? esc(fmtNum(groupMV, 0)) : '--'}</strong></span>
          <span>佔比 <strong>${totalMV > 0 ? groupPct.toFixed(1) + '%' : '--'}</strong></span>
          <span data-market="${grpMarket}" data-dir="${hasPnl ? deltaDir(groupPnl) : 'flat'}">損益 <strong>${hasPnl ? esc(fmtSignedNum(groupPnl, 0)) : '--'}</strong></span>
        </div>
      </div>
      ${renderHoldingsTable(groupRows, totalMV)}
    </section>`;
  }

  function renderGroups(rows, totalMV) {
    if (viewMode === 'core') {
      return renderGroupSection(
        { key: 'core', title: '核心持股（Core Holdings）', subtitle: '8–10 年長期複利', accentClass: 'pf-group-core', badgeClass: 'it-badge-info' },
        rows.filter(r => r.tier === 'core'),
        totalMV
      );
    }
    if (viewMode === 'satellite') {
      return renderGroupSection(
        { key: 'satellite', title: '衛星持股（Satellite Holdings）', subtitle: '3–5 年成長／主題', accentClass: 'pf-group-satellite', badgeClass: 'it-badge-warning' },
        rows.filter(r => r.tier === 'satellite'),
        totalMV
      );
    }
    if (viewMode === 'category') {
      const cats = Array.from(new Set(rows.map(r => r.category)));
      if (!cats.length) {
        return renderGroupSection(
          { key: 'empty', title: '持股明細（依類別）', subtitle: '尚無持股', accentClass: 'pf-group-core', badgeClass: 'it-badge-neutral' },
          [],
          totalMV
        );
      }
      return cats.map(cat => renderGroupSection(
        { key: 'cat-' + cat, title: cat, subtitle: '產業／類別分群', accentClass: 'pf-group-core', badgeClass: 'it-badge-neutral' },
        rows.filter(r => r.category === cat),
        totalMV
      )).join('');
    }
    // Default: Core + Satellite clearly separated
    return renderGroupSection(
      { key: 'core', title: '核心持股（Core Holdings）', subtitle: '8–10 年長期複利', accentClass: 'pf-group-core', badgeClass: 'it-badge-info' },
      rows.filter(r => r.tier === 'core'),
      totalMV
    ) + renderGroupSection(
      { key: 'satellite', title: '衛星持股（Satellite Holdings）', subtitle: '3–5 年成長／主題', accentClass: 'pf-group-satellite', badgeClass: 'it-badge-warning' },
      rows.filter(r => r.tier === 'satellite'),
      totalMV
    );
  }

  function renderEditorDrawer(cases) {
    const editing = editingId ? holdings.find(h => h.id === editingId) : null;
    const caseOptions = ['<option value="">（不連結或手動輸入）</option>']
      .concat(cases.map(c =>
        `<option value="${esc(c.id)}"${editing?.caseId === c.id ? ' selected' : ''}>${esc((c.company?.ticker ? c.company.ticker + ' ' : '') + (c.title || c.id))}</option>`
      )).join('');

    return `<details class="box rc-drawer pf-editor-drawer" id="pfEditorDrawer"${editing ? ' open' : ''}>
      <summary class="rc-drawer-summary">
        <span>${editing ? `✎ 編輯持股：${esc(editing.ticker || editing.name)}` : '＋ 新增／編輯本機持股紀錄（存於本機 data/portfolio.json）'}</span>
        <span class="it-badge it-badge-neutral">Local-only</span>
      </summary>
      <div class="rc-drawer-body">
        <div class="pf-form-grid">
          <label class="mr-block-label">從既有投資個案帶入（可選）
            <select id="pfCaseSelect">${caseOptions}</select>
          </label>
          <label class="mr-block-label">標的代號（Ticker）
            <input id="pfTicker" type="text" placeholder="例如：3324、2330、NVDA" value="${esc(editing?.ticker || '')}">
          </label>
          <label class="mr-block-label">公司名稱
            <input id="pfName" type="text" placeholder="例如：雙鴻" value="${esc(editing?.name || '')}">
          </label>
          <label class="mr-block-label">分層（Handbook 4.2）
            <select id="pfTier">
              <option value="core"${editing?.tier !== 'satellite' ? ' selected' : ''}>核心持股（Core · 8–10 年）</option>
              <option value="satellite"${editing?.tier === 'satellite' ? ' selected' : ''}>衛星持股（Satellite · 3–5 年）</option>
            </select>
          </label>
          <label class="mr-block-label">市場慣例
            <select id="pfMarket">
              <option value="tw"${editing?.market !== 'intl' ? ' selected' : ''}>台股（紅漲綠跌）</option>
              <option value="intl"${editing?.market === 'intl' ? ' selected' : ''}>美股／國際（綠漲紅跌）</option>
            </select>
          </label>
          <label class="mr-block-label">產業／類別
            <input id="pfCategory" type="text" placeholder="例如：AI 散熱、半導體" value="${esc(editing?.category || '')}">
          </label>
          <label class="mr-block-label">持有股數
            <input id="pfShares" class="it-num" type="number" step="0.01" placeholder="例如：1000" value="${editing?.shares != null ? esc(editing.shares) : ''}">
          </label>
          <label class="mr-block-label">平均成本
            <input id="pfAvgCost" class="it-num" type="number" step="0.01" placeholder="例如：650" value="${editing?.avgCost != null ? esc(editing.avgCost) : ''}">
          </label>
          <label class="mr-block-label">現價（留空則自動帶入連結個案現價）
            <input id="pfCurrentPrice" class="it-num" type="number" step="0.01" placeholder="選填" value="${editing?.currentPrice != null ? esc(editing.currentPrice) : ''}">
          </label>
          <label class="mr-block-label">目標權重 %（選填）
            <input id="pfTargetWeight" class="it-num" type="number" step="0.1" placeholder="例如：10" value="${editing?.targetWeightPct != null ? esc(editing.targetWeightPct) : ''}">
          </label>
        </div>
        <label class="mr-block-label" style="margin-top:8px">持有備註（可選）
          <input id="pfNotes" type="text" placeholder="例如：等待 2026 Q4 毛利回升驗證" value="${esc(editing?.notes || '')}">
        </label>
        <div class="mr-actions">
          <button type="button" class="mr-btn-primary" id="pfSaveBtn">${editing ? '儲存變更' : '加入持股清單'}</button>
          ${editing ? '<button type="button" class="mr-btn-secondary" id="pfCancelEditBtn">取消編輯</button>' : ''}
          <span class="muted" id="pfFormMsg"></span>
        </div>
      </div>
    </details>`;
  }

  function renderPipelineCases(rows, cases) {
    const heldCaseIds = new Set(rows.map(r => r.linkedCase?.id).filter(Boolean));
    const pipeline = cases.filter(c => !heldCaseIds.has(c.id));
    if (!pipeline.length) return '';

    return `<section class="box pf-pipeline-box">
      <div class="section-head-row">
        <div>
          <h3>追蹤中投資個案（尚未列入持股）</h3>
          <p class="section-role muted">直接對照既有 Investment Cases 目標價與 Buy Under（純檢視，非買賣指令）</p>
        </div>
        <span class="it-badge it-badge-info it-num">${pipeline.length} 筆</span>
      </div>
      <div class="pf-scroll-hint muted">← 左右滑動檢視完整欄位 →</div>
      <div class="pf-table-wrap">
        <table class="pf-table pf-pipeline-table">
          <thead>
            <tr>
              <th class="pf-sticky-col">標的 / 個案</th>
              <th>主估值方法</th>
              <th class="it-num-right">現價</th>
              <th class="it-num-right">Base 目標價</th>
              <th class="it-num-right">Buy Under</th>
              <th class="it-num-right">折溢價</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            ${pipeline.map(c => {
              const val = c.valuation || {};
              const prof = c.valuationProfile || {};
              const disc = toNum(val.currentDiscount);
              return `<tr>
                <td class="pf-sticky-col">
                  <div class="pf-asset-cell">
                    <div class="pf-asset-top">
                      <span class="it-badge rc-badge-ticker it-num">${esc(c.company?.ticker || '--')}</span>
                      <span class="pf-market-tag">${esc(c.company?.currency || '--')}</span>
                    </div>
                    <div class="pf-asset-name">${esc(c.title || c.id)}</div>
                  </div>
                </td>
                <td><span class="it-badge it-badge-neutral">${esc(prof.primaryMethod || '尚未指定')}</span></td>
                <td class="it-num it-num-right">${esc(fmtNum(val.currentPrice, 2))}</td>
                <td class="it-num it-num-right"><strong>${esc(fmtNum(val.base, 2))}</strong></td>
                <td class="it-num it-num-right">${esc(fmtNum(val.buyUnder, 2))}</td>
                <td class="it-num it-num-right">
                  <span class="it-badge ${disc == null ? 'it-badge-neutral' : (disc >= 0 ? 'it-badge-positive' : 'it-badge-warning')}">${esc(fmtSignedPct(disc))}</span>
                </td>
                <td>
                  <div class="pf-row-actions">
                    <button type="button" class="pf-link-btn" data-pf-open-case="${esc(c.id)}">檢視估值 →</button>
                    <button type="button" class="pf-act-btn" data-pf-prefill-case="${esc(c.id)}">＋ 記錄持股</button>
                  </div>
                </td>
              </tr>`;
            }).join('')}
          </tbody>
        </table>
      </div>
    </section>`;
  }

  function bindEvents(root, cases) {
    const toggleBtn = root.querySelector('#pfToggleAddBtn');
    const drawer = root.querySelector('#pfEditorDrawer');
    if (toggleBtn && drawer) {
      toggleBtn.onclick = () => {
        editingId = null;
        drawer.open = true;
        drawer.scrollIntoView({ behavior: 'smooth', block: 'start' });
      };
    }

    root.querySelectorAll('[data-pf-mode]').forEach(btn => {
      btn.onclick = () => {
        viewMode = btn.getAttribute('data-pf-mode') || 'tier';
        render(root);
      };
    });

    root.querySelectorAll('[data-pf-open-case]').forEach(btn => {
      btn.onclick = () => {
        const cid = btn.getAttribute('data-pf-open-case');
        if (cid && typeof openInvestmentCase === 'function') {
          openInvestmentCase(cid);
        }
      };
    });

    const prefillFromCase = (caseId) => {
      const c = cases.find(item => item.id === caseId);
      if (!c) return;
      const setVal = (id, v) => {
        const el = root.querySelector('#' + id);
        if (el) el.value = v ?? '';
      };
      setVal('pfCaseSelect', c.id);
      setVal('pfTicker', c.company?.ticker || '');
      setVal('pfName', c.company?.name || c.title || '');
      setVal('pfMarket', (c.company?.currency || '').toUpperCase() === 'USD' ? 'intl' : 'tw');
      if (c.valuation?.currentPrice != null) setVal('pfCurrentPrice', c.valuation.currentPrice);
      if (c.valuationProfile?.companyType) setVal('pfCategory', c.valuationProfile.companyType);
    };

    const caseSel = root.querySelector('#pfCaseSelect');
    if (caseSel) {
      caseSel.onchange = () => {
        if (caseSel.value) prefillFromCase(caseSel.value);
      };
    }

    root.querySelectorAll('[data-pf-prefill-case]').forEach(btn => {
      btn.onclick = () => {
        const cid = btn.getAttribute('data-pf-prefill-case');
        editingId = null;
        if (drawer) drawer.open = true;
        prefillFromCase(cid);
        if (drawer) drawer.scrollIntoView({ behavior: 'smooth', block: 'start' });
      };
    });

    root.querySelectorAll('[data-pf-edit]').forEach(btn => {
      btn.onclick = () => {
        editingId = btn.getAttribute('data-pf-edit');
        render(root);
        const d = root.querySelector('#pfEditorDrawer');
        if (d) {
          d.open = true;
          d.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      };
    });

    root.querySelectorAll('[data-pf-del]').forEach(btn => {
      btn.onclick = async () => {
        const id = btn.getAttribute('data-pf-del');
        if (!window.confirm('確定刪除此筆持股紀錄？')) return;
        const result = await post({ action: 'delete', id });
        if (!result.ok) {
          window.alert(result.message || '刪除失敗');
          return;
        }
        if (editingId === id) editingId = null;
        await loadHealth();
        render(root);
      };
    });

    const refreshHealthBtn = root.querySelector('#pfRefreshHealthBtn');
    if (refreshHealthBtn) {
      refreshHealthBtn.onclick = async () => {
        await loadHealth();
        render(root);
      };
    }

    const aiReviewBtn = root.querySelector('#pfRunAiReviewBtn');
    if (aiReviewBtn) {
      aiReviewBtn.onclick = () => runAiReview();
    }

    const closeAiBtn = root.querySelector('#pfCloseAiReviewBtn');
    if (closeAiBtn) {
      closeAiBtn.onclick = () => {
        aiReviewReport = null;
        aiReviewError = '';
        render(root);
      };
    }

    const cancelBtn = root.querySelector('#pfCancelEditBtn');
    if (cancelBtn) {
      cancelBtn.onclick = () => {
        editingId = null;
        render(root);
      };
    }

    const saveBtn = root.querySelector('#pfSaveBtn');
    if (saveBtn) {
      saveBtn.onclick = async () => {
        const valOf = (id) => String(root.querySelector('#' + id)?.value || '').trim();
        const msgEl = root.querySelector('#pfFormMsg');
        const ticker = valOf('pfTicker');
        const name = valOf('pfName');
        if (!ticker && !name) {
          if (msgEl) msgEl.textContent = '請至少輸入標的代號或公司名稱。';
          return;
        }
        const item = {
          id: editingId || undefined,
          ticker,
          name,
          tier: valOf('pfTier') || 'core',
          market: valOf('pfMarket') || 'tw',
          category: valOf('pfCategory'),
          shares: valOf('pfShares') === '' ? null : Number(valOf('pfShares')),
          avgCost: valOf('pfAvgCost') === '' ? null : Number(valOf('pfAvgCost')),
          currentPrice: valOf('pfCurrentPrice') === '' ? null : Number(valOf('pfCurrentPrice')),
          targetWeightPct: valOf('pfTargetWeight') === '' ? null : Number(valOf('pfTargetWeight')),
          caseId: valOf('pfCaseSelect') || null,
          notes: valOf('pfNotes')
        };
        const result = await post({ action: 'upsert', item });
        if (!result.ok) {
          if (msgEl) msgEl.textContent = result.message || '儲存失敗';
          return;
        }
        editingId = null;
        await loadHealth();
        render(root);
      };
    }
  }

  function render(container) {
    const root = container || document.getElementById('portfolioReviewRoot');
    if (!root) return;
    const { rows, totalMV, cases } = enrichHoldings();
    root.innerHTML =
      renderSummaryBar(rows, totalMV, cases) +
      renderHealthSection() +
      renderEditorDrawer(cases) +
      renderToolbar() +
      renderGroups(rows, totalMV) +
      renderPipelineCases(rows, cases);
    bindEvents(root, cases);
  }

  async function init() {
    await load();
    await loadHealth();
    render();
  }

  return { init, load, loadHealth, render };
})();
