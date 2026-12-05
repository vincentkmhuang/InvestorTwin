const ModelBuilderUI = (() => {
  const METHODS = [
    'Historical PE',
    'Forward PE',
    'PB / ROE',
    'DCF',
    'EV/EBITDA',
    'EV/Sales',
    'Dividend Discount',
    'NAV'
  ];

  let currentOutline = null;
  let onApprovedCallback = null;

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function setStatus(msg, isError) {
    const box = document.getElementById('mbStatusMessage');
    if (!box) return;
    box.textContent = msg || '';
    box.className = 'mr-status' + (isError ? ' mr-status-error' : '');
    box.style.display = msg ? 'block' : 'none';
  }

  function fillMethodSelect(selectEl, defaultVal) {
    selectEl.innerHTML = '';
    METHODS.forEach(m => {
      const opt = document.createElement('option');
      opt.value = m;
      opt.textContent = m;
      if (m === defaultVal) opt.selected = true;
      selectEl.appendChild(opt);
    });
  }

  function populateResearchCardsSelect(cardIds) {
    const sel = document.getElementById('mbCardSelect');
    if (!sel) return;
    const prev = sel.value;
    sel.innerHTML = '';
    const opt0 = document.createElement('option');
    opt0.value = '';
    opt0.textContent = '（可選：掛接既有研究卡）';
    sel.appendChild(opt0);
    (cardIds || []).forEach(id => {
      const opt = document.createElement('option');
      opt.value = id;
      const title = (typeof WorkflowEngine !== 'undefined' && WorkflowEngine.cardTitle)
        ? WorkflowEngine.cardTitle(id)
        : id;
      opt.textContent = `${title} (${id})`;
      sel.appendChild(opt);
    });
    if (prev) sel.value = prev;
  }

  async function handleAuditAllCases() {
    const box = document.getElementById('mbAuditAllResult');
    if (!box) return;
    box.style.display = 'block';
    box.innerHTML = '<p class="muted">正在執行 10 條獨立模型稽核（model-audit）...</p>';
    try {
      const res = await fetch('/api/model-builder/audit-cases');
      const data = await res.json();
      if (!res.ok || !data.ok) {
        box.innerHTML = `<p class="mr-status mr-status-error">${data.message || '稽核執行失敗'}</p>`;
        return;
      }
      box.innerHTML = '';
      const reports = data.reports || [];
      if (!reports.length) {
        box.appendChild(el('p', 'muted', '目前沒有 Investment Case 可稽核。'));
        return;
      }
      reports.forEach(r => {
        const card = el('div', 'mr-draft-card');
        const head = el('div', 'mr-draft-head');
        head.appendChild(el('strong', '', `${r.title || r.caseId} (${r.caseId})`));
        const cls = r.criticalCount > 0 ? 'reva8-risk-badge reva8-risk-high' : (r.warnCount > 0 ? 'reva8-risk-badge reva8-risk-medium' : 'brief-badge brief-badge-verified');
        head.appendChild(el('span', cls, `${r.status}｜${r.criticalCount} CRITICAL / ${r.warnCount} WARN`));
        card.appendChild(head);
        if ((r.findings || []).length) {
          const ul = document.createElement('ul');
          ul.style.margin = '4px 0 0';
          r.findings.forEach(f => {
            const li = el('li', '', `[${f.severity}] ${f.rule}：${f.message}`);
            li.style.cursor = 'default';
            li.style.fontSize = '12px';
            ul.appendChild(li);
          });
          card.appendChild(ul);
        }
        box.appendChild(card);
      });
    } catch (err) {
      box.innerHTML = `<p class="mr-status mr-status-error">無法連線稽核 API：${err?.message || err}</p>`;
    }
  }

  function renderOutlineConfirm(outline) {
    currentOutline = outline;
    const panel = document.getElementById('mbOutlinePanel');
    if (!panel) return;
    if (!outline) {
      panel.style.display = 'none';
      panel.innerHTML = '';
      return;
    }
    panel.style.display = 'block';
    panel.innerHTML = '';
    panel.appendChild(el('h3', 'mr-subheading', 'Checkpoint 1｜確認估值檔案設定（valuationProfile）後才展開蒐證與計算'));
    const info = `個案 ID：${outline.caseId}｜公司：${outline.company?.name} (${outline.company?.ticker})｜主／輔／交叉：${outline.valuationProfile?.primaryMethod} / ${outline.valuationProfile?.secondaryMethod} / ${outline.valuationProfile?.crossCheckMethod}｜安全邊際：${Math.round((outline.marginOfSafety || 0.2) * 100)}%｜掛接 Thesis：${outline.thesisId || '無'}`;
    panel.appendChild(el('p', 'mr-draft-conclusion', info));

    const actions = el('div', 'mr-actions');
    const runBtn = el('button', 'mr-btn-primary', '步驟 2：核准大綱並執行確定性建模與稽核（僅寫入本機草稿）');
    runBtn.type = 'button';
    runBtn.onclick = handleRunModel;
    const clearBtn = el('button', 'mr-btn-secondary', '取消大綱');
    clearBtn.type = 'button';
    clearBtn.onclick = () => renderOutlineConfirm(null);
    actions.appendChild(runBtn);
    actions.appendChild(clearBtn);
    panel.appendChild(actions);
  }

  async function handleGenerateOutline() {
    const company = String(document.getElementById('mbCompanyInput')?.value || '').trim();
    const ticker = String(document.getElementById('mbTickerInput')?.value || '').trim();
    const cardId = String(document.getElementById('mbCardSelect')?.value || '').trim();
    const primaryMethod = document.getElementById('mbPrimarySelect')?.value || 'Historical PE';
    const secondaryMethod = document.getElementById('mbSecondarySelect')?.value || 'Forward PE';
    const crossMethod = document.getElementById('mbCrossSelect')?.value || 'DCF';
    const mosPct = Number(document.getElementById('mbMosInput')?.value || 20);
    if (!company && !ticker) {
      setStatus('請輸入公司名稱與股票代號（例如：台達電 / 2308）。', true);
      return;
    }
    setStatus('正在產生 Checkpoint 1 估值建模大綱...', false);
    try {
      const res = await fetch('/api/model-builder/outline', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          company,
          ticker,
          cardId,
          primaryMethod,
          secondaryMethod,
          crossMethod,
          marginOfSafety: Math.max(0, Math.min(0.75, mosPct / 100))
        })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        setStatus(data.message || '產生大綱失敗。', true);
        return;
      }
      renderOutlineConfirm(data.outline);
      setStatus('Checkpoint 1 大綱已就緒，請確認後點擊步驟 2 執行建模。', false);
    } catch (err) {
      setStatus('連線失敗：' + (err?.message || String(err)), true);
    }
  }

  async function handleRunModel() {
    if (!currentOutline) return;
    setStatus('正在查詢公開一手財報並由確定性引擎計算估值、敏感度與 model-audit（約 30–90 秒）...', false);
    try {
      const res = await fetch('/api/model-builder/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ outline: currentOutline })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        setStatus(data.message || '建模失敗，請確認本機 Gemini API Key。', true);
        return;
      }
      renderOutlineConfirm(null);
      setStatus(`估值草稿已產出：${data.result?.draftDir}（稽核：${data.result?.auditStatus}，尚未寫入正式個案）。`, false);
      await loadDrafts();
    } catch (err) {
      setStatus('執行失敗：' + (err?.message || String(err)), true);
    }
  }

  async function handleExportXlsx(draftId) {
    setStatus(`正在為 ${draftId} 匯出動態公式 .xlsx 試算表（零外部套件）...`, false);
    try {
      const res = await fetch('/api/model-builder/export-xlsx', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ draftId })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        setStatus(data.message || '匯出 .xlsx 失敗。', true);
        return;
      }
      setStatus(`已匯出本機試算表：${data.export?.xlsxPath}，正在觸發下載...`, false);
      await loadDrafts();
      window.location.href = `/api/model-builder/download-xlsx?draftId=${encodeURIComponent(draftId)}`;
    } catch (err) {
      setStatus('匯出失敗：' + (err?.message || String(err)), true);
    }
  }

  async function handleApproveDraft(draftId, applyThesis) {
    setStatus(`正在將估值草稿 ${draftId} 正式合併入庫至 data/investment-cases.json...`, false);
    try {
      const res = await fetch('/api/model-builder/approve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ draftId, applyThesis: Boolean(applyThesis) })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        setStatus(data.message || '入庫被拒（請檢查是否有 CRITICAL 模型稽核錯誤）。', true);
        return;
      }
      const caseId = data.approval?.caseId;
      setStatus(`已正式入庫 Investment Case：${caseId}。`, false);
      await loadDrafts();
      if (typeof onApprovedCallback === 'function') {
        await onApprovedCallback(caseId);
      }
    } catch (err) {
      setStatus('入庫失敗：' + (err?.message || String(err)), true);
    }
  }

  async function loadDrafts() {
    const listEl = document.getElementById('mbDraftList');
    if (!listEl) return;
    listEl.innerHTML = '<p class="muted">載入本機估值草稿中...</p>';
    try {
      const res = await fetch('/api/model-builder/drafts');
      if (!res.ok) {
        listEl.innerHTML = '<p class="muted">（尚未啟動本機 API 伺服器，暫無法讀取草稿）</p>';
        return;
      }
      const data = await res.json();
      const drafts = data.drafts || [];
      listEl.innerHTML = '';
      if (!drafts.length) {
        listEl.appendChild(el('p', 'muted', '目前 research/_model_drafts/ 沒有估值草稿。'));
        return;
      }
      drafts.forEach(d => {
        const card = el('div', 'mr-draft-card');
        const head = el('div', 'mr-draft-head');
        head.appendChild(el('strong', '', `${d.title} (${d.draftId})`));
        const badges = el('span', '');
        const auditCls = d.criticalCount > 0 ? 'reva8-risk-badge reva8-risk-high' : (d.warnCount > 0 ? 'reva8-risk-badge reva8-risk-medium' : 'brief-badge brief-badge-verified');
        badges.appendChild(el('span', auditCls, `${d.auditStatus} (${d.criticalCount}C/${d.warnCount}W)`));
        if (d.approved) {
          badges.appendChild(document.createTextNode(' '));
          badges.appendChild(el('span', 'brief-badge brief-badge-verified', '已入庫'));
        }
        head.appendChild(badges);
        card.appendChild(head);

        const meta = `個案 ID：${d.caseId}｜主方法：${d.primaryMethod || '--'}｜Base：${d.base ?? '--'}｜安全邊際線 buyUnder：${d.buyUnder ?? '--'}｜參考市價：${d.currentPrice ?? '--'}`;
        card.appendChild(el('p', 'muted mr-draft-meta', meta));

        const details = document.createElement('details');
        details.className = 'mr-draft-preview';
        const summary = document.createElement('summary');
        summary.textContent = '展開審閱估值與稽核報告（valuation-brief.md）';
        details.appendChild(summary);
        details.appendChild(el('pre', 'mr-brief-pre', d.briefPreview || '（無內容）'));
        card.appendChild(details);

        const actions = el('div', 'mr-actions');
        const xlsxBtn = el('button', 'mr-btn-secondary', d.xlsxFile ? '重新匯出並下載 .xlsx 試算表' : '匯出本機動態公式 .xlsx 試算表');
        xlsxBtn.type = 'button';
        xlsxBtn.onclick = () => handleExportXlsx(d.draftId);
        actions.appendChild(xlsxBtn);

        let thesisChk = null;
        if (d.thesisId) {
          const lbl = el('label', 'mr-inline-check');
          thesisChk = document.createElement('input');
          thesisChk.type = 'checkbox';
          thesisChk.checked = false;
          lbl.appendChild(thesisChk);
          lbl.appendChild(document.createTextNode(` 掛接 Thesis.linkedDecision (${d.thesisId})`));
          actions.appendChild(lbl);
        }

        const approveBtn = el('button', 'mr-btn-primary', d.criticalCount > 0 ? '含 CRITICAL 稽核錯誤（已阻擋入庫）' : (d.approved ? '再次合併更新至正式個案' : '核准入庫 Investment Case（Human Gate）'));
        approveBtn.type = 'button';
        approveBtn.disabled = d.criticalCount > 0;
        approveBtn.onclick = () => handleApproveDraft(d.draftId, thesisChk ? thesisChk.checked : false);
        actions.appendChild(approveBtn);

        card.appendChild(actions);
        listEl.appendChild(card);
      });
    } catch (_) {
      listEl.innerHTML = '<p class="muted">無法連線至 Model Builder API。</p>';
    }
  }

  async function init(options) {
    onApprovedCallback = options?.onApproved || null;
    const container = document.getElementById('modelBuilderWorkflowRoot');
    if (!container) return;
    container.innerHTML = '';

    const auditBar = el('div', 'mr-draft-header-bar');
    auditBar.appendChild(el('span', 'muted', '所有估值公式由確定性 Python 引擎計算，並強制通過 10 條獨立 model-audit 稽核。'));
    const auditBtn = el('button', 'mr-btn-secondary', '一鍵稽核全體現有 Investment Cases');
    auditBtn.type = 'button';
    auditBtn.onclick = handleAuditAllCases;
    auditBar.appendChild(auditBtn);
    container.appendChild(auditBar);

    const auditAllRes = el('div', '');
    auditAllRes.id = 'mbAuditAllResult';
    auditAllRes.style.display = 'none';
    container.appendChild(auditAllRes);

    const grid = el('div', 'mr-grid');
    grid.innerHTML = `
      <label>公司名稱<input id="mbCompanyInput" type="text" placeholder="例如：台達電"></label>
      <label>股票代號<input id="mbTickerInput" type="text" placeholder="例如：2308"></label>
      <label>掛接既有研究卡<select id="mbCardSelect"></select></label>
      <label>安全邊際（%）<input id="mbMosInput" type="number" min="0" max="75" step="5" value="20"></label>
      <label>主估值法（Primary）<select id="mbPrimarySelect"></select></label>
      <label>輔估值法（Secondary）<select id="mbSecondarySelect"></select></label>
      <label>交叉檢核法（Cross-check）<select id="mbCrossSelect"></select></label>
    `;
    container.appendChild(grid);
    fillMethodSelect(grid.querySelector('#mbPrimarySelect'), 'Historical PE');
    fillMethodSelect(grid.querySelector('#mbSecondarySelect'), 'Forward PE');
    fillMethodSelect(grid.querySelector('#mbCrossSelect'), 'DCF');

    const topActions = el('div', 'mr-actions');
    const outlineBtn = el('button', 'mr-btn-primary', '步驟 1：產生估值建模大綱（Checkpoint 1）');
    outlineBtn.type = 'button';
    outlineBtn.onclick = handleGenerateOutline;
    topActions.appendChild(outlineBtn);
    container.appendChild(topActions);

    const statusBox = el('div', 'mr-status');
    statusBox.id = 'mbStatusMessage';
    statusBox.style.display = 'none';
    container.appendChild(statusBox);

    const outlinePanel = el('div', 'mr-outline-panel');
    outlinePanel.id = 'mbOutlinePanel';
    outlinePanel.style.display = 'none';
    container.appendChild(outlinePanel);

    const draftSec = el('div', 'mr-drafts-section');
    const draftHdr = el('div', 'mr-draft-header-bar');
    draftHdr.appendChild(el('h3', 'mr-subheading', 'Checkpoint 2｜本機估值草稿與 .xlsx 匯出區（research/_model_drafts/）'));
    const refBtn = el('button', 'mr-btn-secondary', '重新整理草稿');
    refBtn.type = 'button';
    refBtn.onclick = loadDrafts;
    draftHdr.appendChild(refBtn);
    draftSec.appendChild(draftHdr);

    const draftList = el('div', 'mr-draft-list');
    draftList.id = 'mbDraftList';
    draftSec.appendChild(draftList);
    container.appendChild(draftSec);

    populateResearchCardsSelect(options?.cardIds || []);
    await loadDrafts();
  }

  return { init, populateResearchCardsSelect, loadDrafts };
})();
