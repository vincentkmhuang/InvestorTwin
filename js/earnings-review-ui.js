const EarningsReviewUI = (() => {
  let currentOutline = null;
  let currentMode = 'review'; // 'review' (post-earnings) | 'preview' (pre-earnings, D-017)
  let onApprovedCallback = null;

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function setStatus(msg, isError) {
    const box = document.getElementById('erStatusMessage');
    if (!box) return;
    box.textContent = msg || '';
    box.className = 'mr-status' + (isError ? ' mr-status-error' : '');
    box.style.display = msg ? 'block' : 'none';
  }

  function populateCasesSelect(cases) {
    const sel = document.getElementById('erCaseSelect');
    if (!sel) return;
    const prev = sel.value;
    sel.innerHTML = '';
    (cases || []).forEach(c => {
      const opt = document.createElement('option');
      opt.value = c.id;
      opt.textContent = `${c.title || c.id} (${c.id})`;
      sel.appendChild(opt);
    });
    if (prev) sel.value = prev;
  }

  function renderOutlinePanel(outline) {
    currentOutline = outline;
    const panel = document.getElementById('erOutlinePanel');
    if (!panel) return;
    if (!outline) {
      panel.style.display = 'none';
      panel.innerHTML = '';
      return;
    }
    panel.style.display = 'block';
    panel.innerHTML = '';
    panel.appendChild(el('h3', 'mr-subheading', `Checkpoint 1｜確認 ${outline.title}（${outline.period}）壓力測試大綱`));

    const meta = `對應個案：${outline.caseId}｜研究卡：${outline.cardId || '無'}｜Thesis：${outline.thesisId || '無'}`;
    panel.appendChild(el('p', 'muted mr-note', meta));

    const checks = [
      ...(outline.invalidationConditions || []).map(x => `[失效條件] ${x}`),
      ...(outline.killCriteria || []).map(x => `[Kill Criteria] ${x}`)
    ];
    if (checks.length) {
      const ul = document.createElement('ul');
      ul.style.margin = '4px 0 8px';
      checks.forEach(t => {
        const li = el('li', '', t);
        li.style.cursor = 'default';
        li.style.fontSize = '12px';
        ul.appendChild(li);
      });
      panel.appendChild(ul);
    }

    const actions = el('div', 'mr-actions');
    const runBtn = el('button', 'mr-btn-primary', '步驟 2：核准大綱並執行季報壓力測試（僅寫入本機草稿）');
    runBtn.type = 'button';
    runBtn.onclick = handleRunReview;
    const clearBtn = el('button', 'mr-btn-secondary', '清除大綱');
    clearBtn.type = 'button';
    clearBtn.onclick = () => renderOutlinePanel(null);
    actions.appendChild(runBtn);
    actions.appendChild(clearBtn);
    panel.appendChild(actions);
  }

  async function handleGenerateOutline() {
    const caseId = String(document.getElementById('erCaseSelect')?.value || '').trim();
    const period = String(document.getElementById('erPeriodInput')?.value || '').trim();
    if (!caseId || !period) {
      setStatus('請選擇 Investment Case 並填入財報季度（例如：2026Q4）。', true);
      return;
    }
    setStatus('正在載入既有 Thesis / Kill Criteria 產生 Checkpoint 1 季報覆盤大綱...', false);
    try {
      const res = await fetch('/api/earnings-review/outline', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ caseId, period })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        setStatus(data.message || '產生覆盤大綱失敗。', true);
        return;
      }
      renderOutlinePanel(data.outline);
      setStatus('Checkpoint 1 覆盤大綱已就緒；可於下方自由貼上法說逐字稿（選填），再按步驟 2 執行。', false);
    } catch (err) {
      setStatus('連線失敗：' + (err?.message || String(err)), true);
    }
  }

  async function handleRunPreview() {
    const caseId = String(document.getElementById('erCaseSelect')?.value || '').trim();
    const period = String(document.getElementById('erPeriodInput')?.value || '').trim();
    if (!caseId || !period) {
      setStatus('請選擇 Investment Case 並填入即將公布的財報季度（例如：2026Q4）。', true);
      return;
    }
    setStatus('正在鎖定既有估值基準並執行開獎前公開線索查核（約 20–60 秒，僅寫入本機前瞻草稿）...', false);
    try {
      const res = await fetch('/api/earnings-review/preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ caseId, period })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        setStatus(data.message || '產生法說事前前瞻失敗，請確認本機 Gemini API Key。', true);
        return;
      }
      setStatus(`開獎前前瞻對照卡已產出：${data.result?.draftDir}（已鎖定 ${data.result?.checklistCount || 0} 項開獎門檻，開獎後可切回「事後覆盤」逐項對答案）。`, false);
      await loadDrafts();
    } catch (err) {
      setStatus('執行失敗：' + (err?.message || String(err)), true);
    }
  }

  function applyModeUI(mode) {
    currentMode = mode === 'preview' ? 'preview' : 'review';
    const isPreview = currentMode === 'preview';
    const reviewTab = document.getElementById('erTabReview');
    const previewTab = document.getElementById('erTabPreview');
    const outlineBtn = document.getElementById('erOutlineBtn');
    const previewBtn = document.getElementById('erPreviewBtn');
    const tWrap = document.getElementById('erTranscriptWrap');
    const outlinePanel = document.getElementById('erOutlinePanel');
    if (reviewTab) reviewTab.classList.toggle('active', !isPreview);
    if (previewTab) previewTab.classList.toggle('active', isPreview);
    if (outlineBtn) outlineBtn.style.display = isPreview ? 'none' : '';
    if (previewBtn) previewBtn.style.display = isPreview ? '' : 'none';
    if (tWrap) tWrap.style.display = isPreview ? 'none' : '';
    if (isPreview && outlinePanel) {
      outlinePanel.style.display = 'none';
    }
  }

  async function handleRunReview() {
    if (!currentOutline) return;
    const transcriptText = String(document.getElementById('erTranscriptInput')?.value || '').trim();
    setStatus('正在執行公開財報查核、法說鑑識與確定性模型漂移計算（約 30–90 秒）...', false);
    try {
      const res = await fetch('/api/earnings-review/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ outline: currentOutline, transcriptText })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        setStatus(data.message || '季報覆盤失敗，請確認本機 Gemini API Key。', true);
        return;
      }
      renderOutlinePanel(null);
      setStatus(`季報覆盤草稿已產出：${data.result?.draftDir}（判定：${data.result?.assessment} / ${data.result?.decisionTrigger}）。`, false);
      await loadDrafts();
    } catch (err) {
      setStatus('執行失敗：' + (err?.message || String(err)), true);
    }
  }

  async function handleApproveDraft(draftId, applyCase) {
    setStatus(`正在核准寫入覆盤草稿 ${draftId}...`, false);
    try {
      const res = await fetch('/api/earnings-review/approve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ draftId, applyCase: Boolean(applyCase) })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        setStatus(data.message || '入庫失敗（請檢查是否有 CRITICAL 模型稽核錯誤）。', true);
        return;
      }
      setStatus(`已核准寫入研究卡證據${data.approval?.caseUpdated ? '並同步更新 Investment Case 估值實績' : ''}。`, false);
      await loadDrafts();
      if (typeof onApprovedCallback === 'function') {
        await onApprovedCallback(data.approval?.caseId);
      }
    } catch (err) {
      setStatus('入庫失敗：' + (err?.message || String(err)), true);
    }
  }

  async function loadDrafts() {
    const listEl = document.getElementById('erDraftList');
    if (!listEl) return;
    listEl.innerHTML = '<p class="muted">載入本機季報覆盤草稿中...</p>';
    try {
      const res = await fetch('/api/earnings-review/drafts');
      if (!res.ok) {
        listEl.innerHTML = '<p class="muted">（尚未啟動本機 API 伺服器，暫無法讀取覆盤草稿）</p>';
        return;
      }
      const data = await res.json();
      const drafts = data.drafts || [];
      listEl.innerHTML = '';
      if (!drafts.length) {
        listEl.appendChild(el('p', 'muted', '目前 research/_earnings_drafts/ 沒有季報覆盤草稿。'));
        return;
      }
      drafts.forEach(d => {
        const isPreview = d.kind === 'preview';
        const card = el('div', 'mr-draft-card');
        const head = el('div', 'mr-draft-head');
        head.appendChild(el('strong', '', `${d.caseId} — ${d.period} (${d.draftId})`));
        const badges = el('span', '');
        if (isPreview) {
          badges.appendChild(el('span', 'it-badge it-badge-info', `事前前瞻｜已鎖定 ${d.checklistCount || 0} 項門檻`));
        } else {
          const trigCls = d.decisionTrigger === 'TRIGGER_DECISION_REVIEW'
            ? 'reva8-risk-badge reva8-risk-high'
            : (d.decisionTrigger === 'RE_RUN_VALUATION' ? 'reva8-risk-badge reva8-risk-medium' : 'brief-badge brief-badge-verified');
          badges.appendChild(el('span', trigCls, `${d.assessment}｜${d.decisionTrigger}`));
        }
        if (d.approved) {
          badges.appendChild(document.createTextNode(' '));
          badges.appendChild(el('span', 'brief-badge brief-badge-verified', '已入庫'));
        }
        head.appendChild(badges);
        card.appendChild(head);

        if (isPreview) {
          const meta = `模式：開獎前門檻鎖定（Pre-Earnings）｜既有模型 Base：${d.baseBefore ?? '--'}｜asOf：${d.asOf || '--'}`;
          card.appendChild(el('p', 'muted mr-draft-meta', meta));
        } else {
          const driftText = (d.baseBefore != null && d.baseAfter != null)
            ? `Base：${d.baseBefore} → ${d.baseAfter} (${((d.baseDriftPct || 0) * 100).toFixed(2)}%)`
            : '模型未變動';
          const meta = `逐字稿：${d.transcriptStatus}｜觸發：${d.triggeredCount}T / ${d.warningCount}W｜${driftText}`;
          card.appendChild(el('p', 'muted mr-draft-meta', meta));
        }

        const details = document.createElement('details');
        details.className = 'mr-draft-preview';
        const summary = document.createElement('summary');
        summary.textContent = isPreview
          ? '展開審閱開獎前前瞻對照卡（earnings-preview.md）'
          : '展開審閱完整季報覆盤報告（earnings-review.md）';
        details.appendChild(summary);
        details.appendChild(el('pre', 'mr-brief-pre', d.reviewPreview || '（無內容）'));
        card.appendChild(details);

        const actions = el('div', 'mr-actions');
        if (isPreview) {
          const approveBtn = el('button', 'mr-btn-primary', d.approved ? '再次核准寫入前瞻筆記' : '核准寫入研究卡前瞻筆記（Human Gate）');
          approveBtn.type = 'button';
          approveBtn.onclick = () => handleApproveDraft(d.draftId, false);
          actions.appendChild(approveBtn);
        } else {
          const caseLbl = el('label', 'mr-inline-check');
          const caseChk = document.createElement('input');
          caseChk.type = 'checkbox';
          caseChk.checked = true;
          caseLbl.appendChild(caseChk);
          caseLbl.appendChild(document.createTextNode(' 同步更新 Investment Case 估值實績（需通過 model-audit）'));
          actions.appendChild(caseLbl);

          const approveBtn = el('button', 'mr-btn-primary', d.approved ? '再次核准同步更新' : '核准入庫覆盤證據（Human Gate）');
          approveBtn.type = 'button';
          approveBtn.onclick = () => handleApproveDraft(d.draftId, caseChk.checked);
          actions.appendChild(approveBtn);
        }

        card.appendChild(actions);
        listEl.appendChild(card);
      });
    } catch (_) {
      listEl.innerHTML = '<p class="muted">無法連線至 Earnings Review API。</p>';
    }
  }

  async function init(options) {
    onApprovedCallback = options?.onApproved || null;
    const container = document.getElementById('earningsReviewWorkflowRoot');
    if (!container) return;
    container.innerHTML = '';

    const modeTabs = el('div', 'er-mode-tabs');
    modeTabs.id = 'erModeTabs';
    modeTabs.innerHTML = `
      <button type="button" id="erTabReview" class="er-mode-tab active">📊 事後覆盤（財報公布後）</button>
      <button type="button" id="erTabPreview" class="er-mode-tab">📋 法說前瞻（財報公布前｜D-017）</button>
    `;
    container.appendChild(modeTabs);

    const formRow = el('div', 'mr-form-row');
    formRow.innerHTML = `
      <select id="erCaseSelect"></select>
      <input id="erPeriodInput" type="text" placeholder="財報季度（例如：2026Q4）" style="max-width:200px">
      <button type="button" id="erOutlineBtn" class="mr-btn-primary">步驟 1：產生季報覆盤大綱</button>
      <button type="button" id="erPreviewBtn" class="tv-btn-ai" style="display:none">📋 產生開獎前前瞻對照卡（Pre-Earnings）</button>
    `;
    container.appendChild(formRow);

    const tWrap = el('label', 'mr-block-label', '可選：貼上法說會逐字稿或簡報重點（不填則走免費公開來源查核，並誠實標註 PARTIAL / NO_TRANSCRIPT）');
    tWrap.id = 'erTranscriptWrap';
    const tArea = document.createElement('textarea');
    tArea.id = 'erTranscriptInput';
    tArea.rows = 3;
    tArea.placeholder = '（選填）貼上法說會 Q&A 原文或逐字稿，協助偵測管理層語氣轉變與閃躲問題...';
    tWrap.appendChild(tArea);
    container.appendChild(tWrap);

    const statusBox = el('div', 'mr-status');
    statusBox.id = 'erStatusMessage';
    statusBox.style.display = 'none';
    container.appendChild(statusBox);

    const outlinePanel = el('div', 'mr-outline-panel');
    outlinePanel.id = 'erOutlinePanel';
    outlinePanel.style.display = 'none';
    container.appendChild(outlinePanel);

    const draftSec = el('div', 'mr-drafts-section');
    const draftHdr = el('div', 'mr-draft-header-bar');
    draftHdr.appendChild(el('h3', 'mr-subheading', 'Checkpoint 2｜本機季報覆盤草稿審核區（research/_earnings_drafts/）'));
    const refBtn = el('button', 'mr-btn-secondary', '重新整理覆盤草稿');
    refBtn.type = 'button';
    refBtn.onclick = loadDrafts;
    draftHdr.appendChild(refBtn);
    draftSec.appendChild(draftHdr);

    const draftList = el('div', 'mr-draft-list');
    draftList.id = 'erDraftList';
    draftSec.appendChild(draftList);
    container.appendChild(draftSec);

    document.getElementById('erTabReview').onclick = () => applyModeUI('review');
    document.getElementById('erTabPreview').onclick = () => applyModeUI('preview');
    document.getElementById('erOutlineBtn').onclick = handleGenerateOutline;
    document.getElementById('erPreviewBtn').onclick = handleRunPreview;
    applyModeUI('review');
    populateCasesSelect(options?.cases || []);
    await loadDrafts();
  }

  return { init, populateCasesSelect, loadDrafts };
})();
