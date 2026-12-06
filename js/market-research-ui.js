const MarketResearchUI = (() => {
  const SKILLS = [
    { id: 'sector-value-chain', label: '產業價值鏈與 L1–L4 傳導', defaultChecked: true },
    { id: 'competitive-moat', label: '競爭格局與護城河', defaultChecked: true },
    { id: 'dna-valuation-check', label: 'Investor DNA 估值檢核', defaultChecked: true },
    { id: 'dna-candidate-filter', label: 'Investor DNA 資格篩選', defaultChecked: true },
    { id: 'company-deep-dive', label: '單公司商業模式與體質深拆（選用）', defaultChecked: false, optional: true },
    { id: 'counter-thesis-audit', label: '反方壓力測試／魔鬼代言人（選用）', defaultChecked: false, optional: true }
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
    const box = document.getElementById('mrStatusMessage');
    if (!box) return;
    box.textContent = msg || '';
    box.className = 'mr-status' + (isError ? ' mr-status-error' : '');
    box.style.display = msg ? 'block' : 'none';
  }

  function getSelectedSkills() {
    const boxes = document.querySelectorAll('#mrSkillsGroup input[type="checkbox"]:checked');
    return Array.from(boxes).map(b => b.value);
  }

  function populateExistingCardsSelect(cardIds) {
    const sel = document.getElementById('mrExistingCardSelect');
    if (!sel) return;
    const prev = sel.value;
    sel.innerHTML = '';
    const opt0 = document.createElement('option');
    opt0.value = '';
    opt0.textContent = '（新主題 — 不套用既有卡片）';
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

  function renderOutlineEditor(outline) {
    currentOutline = outline;
    const panel = document.getElementById('mrOutlinePanel');
    if (!panel) return;
    if (!outline) {
      panel.style.display = 'none';
      panel.innerHTML = '';
      return;
    }
    panel.style.display = 'block';
    panel.innerHTML = '';

    panel.appendChild(el('h3', 'mr-subheading', 'Checkpoint 1｜請審閱或微調研究大綱（核准後才蒐證）'));
    if (outline.contextNote) {
      panel.appendChild(el('p', 'muted mr-note', outline.contextNote));
    }

    const metaGrid = el('div', 'mr-grid');
    metaGrid.innerHTML = `
      <label>研究卡 ID（slug）<input id="mrOutCardId" type="text"></label>
      <label>研究卡標題<input id="mrOutTitle" type="text"></label>
      <label>掛接既有 Thesis ID（可留空）<input id="mrOutThesisId" type="text"></label>
    `;
    panel.appendChild(metaGrid);
    panel.querySelector('#mrOutCardId').value = outline.cardId || '';
    panel.querySelector('#mrOutTitle').value = outline.title || outline.topic || '';
    panel.querySelector('#mrOutThesisId').value = outline.thesisId || '';

    const qWrap = el('label', 'mr-block-label', '核心待驗證問題（每行一題）');
    const qArea = document.createElement('textarea');
    qArea.id = 'mrOutQuestions';
    qArea.rows = 4;
    qArea.value = (outline.questions || []).join('\n');
    qWrap.appendChild(qArea);
    panel.appendChild(qWrap);

    const compGrid = el('div', 'mr-grid');
    compGrid.innerHTML = `
      <label>美股／海外標竿公司（逗號分隔）<input id="mrOutUsCompanies" type="text"></label>
      <label>台股核心供應鏈公司（逗號分隔）<input id="mrOutTwCompanies" type="text"></label>
    `;
    panel.appendChild(compGrid);
    panel.querySelector('#mrOutUsCompanies').value = ((outline.companies && outline.companies.usGlobal) || []).join(', ');
    panel.querySelector('#mrOutTwCompanies').value = ((outline.companies && outline.companies.taiwan) || []).join(', ');

    const actions = el('div', 'mr-actions');
    const runBtn = el('button', 'mr-btn-primary', '步驟 2：確認大綱並執行公開蒐證（僅寫入本機草稿）');
    runBtn.type = 'button';
    runBtn.onclick = handleRunResearch;
    const cancelBtn = el('button', 'mr-btn-secondary', '清除大綱');
    cancelBtn.type = 'button';
    cancelBtn.onclick = () => renderOutlineEditor(null);
    actions.appendChild(runBtn);
    actions.appendChild(cancelBtn);
    panel.appendChild(actions);
  }

  function readEditedOutline() {
    if (!currentOutline) return null;
    const splitCsv = (val) => String(val || '').split(/[,，、]+/).map(s => s.trim()).filter(Boolean);
    const questions = String(document.getElementById('mrOutQuestions')?.value || '')
      .split(/\r?\n/).map(s => s.trim()).filter(Boolean);
    return {
      ...currentOutline,
      cardId: String(document.getElementById('mrOutCardId')?.value || '').trim() || currentOutline.cardId,
      title: String(document.getElementById('mrOutTitle')?.value || '').trim() || currentOutline.title,
      thesisId: String(document.getElementById('mrOutThesisId')?.value || '').trim() || null,
      questions,
      skills: getSelectedSkills(),
      companies: {
        usGlobal: splitCsv(document.getElementById('mrOutUsCompanies')?.value),
        taiwan: splitCsv(document.getElementById('mrOutTwCompanies')?.value)
      }
    };
  }

  async function handleGenerateOutline() {
    const topic = String(document.getElementById('mrTopicInput')?.value || '').trim();
    const cardId = String(document.getElementById('mrExistingCardSelect')?.value || '').trim();
    const skills = getSelectedSkills();
    if (!topic && !cardId) {
      setStatus('請先輸入研究主題，或選擇一張既有研究卡。', true);
      return;
    }
    setStatus('正在依 workflows/market-research/agents/research-orchestrator.md 產生 Checkpoint 1 研究大綱...', false);
    try {
      const res = await fetch('/api/market-research/outline', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic, cardId, skills })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        setStatus(data.message || '產生大綱失敗，請確認本機 Gemini API Key 設定。', true);
        return;
      }
      renderOutlineEditor(data.outline);
      setStatus('研究大綱已產生。請先人工審閱或微調後，再執行步驟 2 蒐證。', false);
    } catch (err) {
      setStatus('連線失敗：' + (err?.message || String(err)), true);
    }
  }

  async function handleRunResearch() {
    const outline = readEditedOutline();
    if (!outline) return;
    setStatus('正在執行公開來源蒐證（Gemini + Google Search Grounding），並產出本機草稿包至 research/_drafts/，請稍候約 30–90 秒...', false);
    try {
      const res = await fetch('/api/market-research/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ outline })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        setStatus(data.message || '執行公開蒐證失敗。', true);
        return;
      }
      renderOutlineEditor(null);
      setStatus(`草稿包已產出：${data.result?.draftDir || ''}（尚未寫入正式卡片，請於下方 Human Gate 審核入庫）。`, false);
      await loadDrafts();
    } catch (err) {
      setStatus('執行失敗：' + (err?.message || String(err)), true);
    }
  }

  async function handleApproveDraft(draftId, applyThesis) {
    setStatus(`正在將草稿 ${draftId} 正式合併入庫...`, false);
    try {
      const res = await fetch('/api/market-research/approve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ draftId, applyThesis: Boolean(applyThesis), addQueue: true })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        setStatus(data.message || '草稿入庫失敗。', true);
        return;
      }
      const cardId = data.approval?.cardId;
      setStatus(`已核准入庫正式研究卡：${cardId}${data.approval?.thesisUpdated ? '（並已同步更新對應 Thesis）' : ''}。`, false);
      await loadDrafts();
      if (typeof onApprovedCallback === 'function') {
        await onApprovedCallback(cardId);
      }
    } catch (err) {
      setStatus('入庫失敗：' + (err?.message || String(err)), true);
    }
  }

  async function loadDrafts() {
    const listEl = document.getElementById('mrDraftList');
    if (!listEl) return;
    listEl.innerHTML = '<p class="muted">載入本機草稿中...</p>';
    try {
      const res = await fetch('/api/market-research/drafts');
      if (!res.ok) {
        listEl.innerHTML = '<p class="muted">（尚未啟動本機 API 伺服器，暫無法讀取草稿清單）</p>';
        return;
      }
      const data = await res.json();
      const drafts = data.drafts || [];
      listEl.innerHTML = '';
      if (!drafts.length) {
        listEl.appendChild(el('p', 'muted', '目前 research/_drafts/ 沒有待審核草稿。'));
        return;
      }
      drafts.forEach(d => {
        const card = el('div', 'mr-draft-card');
        const head = el('div', 'mr-draft-head');
        head.appendChild(el('strong', '', `${d.title} (${d.draftId})`));
        const badgeText = d.approved ? '已核准入庫' : `待審核｜${d.assessment || 'UNKNOWN'}`;
        head.appendChild(el('span', d.approved ? 'brief-badge brief-badge-verified' : 'brief-badge brief-badge-official', badgeText));
        card.appendChild(head);

        const meta = `研究卡 ID：${d.cardId}｜對應 Thesis：${d.thesisId || '無'}｜asOf：${d.asOf || '--'}`;
        card.appendChild(el('p', 'muted mr-draft-meta', meta));
        if (d.conclusion) {
          card.appendChild(el('p', 'mr-draft-conclusion', d.conclusion));
        }

        const details = document.createElement('details');
        details.className = 'mr-draft-preview';
        const summary = document.createElement('summary');
        summary.textContent = '展開審閱研究報告草稿（research-brief.md）';
        details.appendChild(summary);
        const pre = el('pre', 'mr-brief-pre', d.briefPreview || '（無內容）');
        details.appendChild(pre);
        card.appendChild(details);

        const actions = el('div', 'mr-actions');
        let thesisChk = null;
        if (d.thesisId) {
          const lbl = el('label', 'mr-inline-check');
          thesisChk = document.createElement('input');
          thesisChk.type = 'checkbox';
          thesisChk.checked = false;
          lbl.appendChild(thesisChk);
          lbl.appendChild(document.createTextNode(` 同步更新 Thesis（${d.thesisId} → ${d.suggestedThesisStatus || 'active'} / ${d.suggestedConfidence || 'medium'}）`));
          actions.appendChild(lbl);
        }
        const approveBtn = el('button', 'mr-btn-primary', d.approved ? '再次合併更新至正式研究卡' : '核准並入庫正式研究卡（Human Gate）');
        approveBtn.type = 'button';
        approveBtn.onclick = () => handleApproveDraft(d.draftId, thesisChk ? thesisChk.checked : false);
        actions.appendChild(approveBtn);
        card.appendChild(actions);
        listEl.appendChild(card);
      });
    } catch (_) {
      listEl.innerHTML = '<p class="muted">無法連線至本機草稿 API。</p>';
    }
  }

  async function init(options) {
    onApprovedCallback = options?.onApproved || null;
    const container = document.getElementById('marketResearchWorkflowRoot');
    if (!container) return;

    container.innerHTML = '';
    const formRow = el('div', 'mr-form-row');
    formRow.innerHTML = `
      <input id="mrTopicInput" type="text" placeholder="輸入新產業或研究主題（例如：AI 伺服器 800V HVDC 電源）">
      <select id="mrExistingCardSelect"></select>
      <button type="button" id="mrOutlineBtn" class="mr-btn-primary">步驟 1：產生研究大綱</button>
    `;
    container.appendChild(formRow);

    const skillsWrap = el('div', 'mr-skills-group');
    skillsWrap.id = 'mrSkillsGroup';
    SKILLS.forEach(sk => {
      const lbl = el('label', sk.optional ? 'mr-skill-chip mr-skill-chip-optional' : 'mr-skill-chip');
      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.value = sk.id;
      cb.checked = sk.defaultChecked !== false;
      lbl.appendChild(cb);
      lbl.appendChild(document.createTextNode(' ' + sk.label));
      skillsWrap.appendChild(lbl);
    });
    container.appendChild(skillsWrap);

    const statusBox = el('div', 'mr-status');
    statusBox.id = 'mrStatusMessage';
    statusBox.style.display = 'none';
    container.appendChild(statusBox);

    const outlinePanel = el('div', 'mr-outline-panel');
    outlinePanel.id = 'mrOutlinePanel';
    outlinePanel.style.display = 'none';
    container.appendChild(outlinePanel);

    const draftSection = el('div', 'mr-drafts-section');
    const draftHeader = el('div', 'mr-draft-header-bar');
    draftHeader.appendChild(el('h3', 'mr-subheading', 'Checkpoint 2｜本機草稿審核區（research/_drafts/）'));
    const refreshBtn = el('button', 'mr-btn-secondary', '重新整理草稿');
    refreshBtn.type = 'button';
    refreshBtn.onclick = loadDrafts;
    draftHeader.appendChild(refreshBtn);
    draftSection.appendChild(draftHeader);

    const draftList = el('div', 'mr-draft-list');
    draftList.id = 'mrDraftList';
    draftSection.appendChild(draftList);
    container.appendChild(draftSection);

    document.getElementById('mrOutlineBtn').onclick = handleGenerateOutline;
    populateExistingCardsSelect(options?.cardIds || []);
    await loadDrafts();
  }

  return { init, populateExistingCardsSelect, loadDrafts };
})();
