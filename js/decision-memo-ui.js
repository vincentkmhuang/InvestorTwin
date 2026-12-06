const DecisionMemoUI = (() => {
  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function readinessBadgeInfo(status) {
    if (status === 'READY_FOR_HUMAN_DECISION') {
      return { cls: 'it-badge it-badge-positive', label: 'READY｜可進入人工決策' };
    }
    if (status === 'BLOCKED_FIX_MODEL') {
      return { cls: 'reva8-risk-badge reva8-risk-high', label: 'BLOCKED｜請先修正估值模型' };
    }
    return { cls: 'reva8-risk-badge reva8-risk-medium', label: 'NEEDS_VERIFICATION｜尚有待確認項目' };
  }

  function priceStatusLabel(code) {
    const map = {
      BELOW_BUY_UNDER: '低於安全邊際 Buy Under',
      NEAR_BUY_UNDER_10PCT: '接近 Buy Under（10% 內）',
      ABOVE_BUY_UNDER: '高於 Buy Under（安全邊際未到）',
      UNPRICED: '尚缺現價或 Buy Under'
    };
    return map[code] || code || '--';
  }

  function prefillDecisionForm(container, draftDecision, statusEl) {
    const decisionCard = container.querySelector('[data-investment-decision="1"]');
    if (!decisionCard) return;
    const drawer = decisionCard.querySelector('details.rc-form-drawer');
    if (drawer) drawer.open = true;
    const jInput = decisionCard.querySelector('[data-case-decision-text]');
    const rInput = decisionCard.querySelector('[data-case-decision-reason]');
    const sInput = decisionCard.querySelector('[data-case-decision-status]');
    if (jInput && draftDecision?.judgment) jInput.value = draftDecision.judgment;
    if (rInput && draftDecision?.reason) rInput.value = draftDecision.reason;
    if (sInput && draftDecision?.status) sInput.value = draftDecision.status;
    if (statusEl) {
      statusEl.textContent = '已將草稿帶入下方「建立／更新 Investment Decision」表單（尚未寫入，請審閱微調後再點 Save Decision 人工確認）。';
      statusEl.style.display = 'block';
    }
    if (drawer) drawer.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function prefillPlaybookForm(container, draftPlaybook, statusEl) {
    const entryInput = container.querySelector('[data-case-playbook-entry-triggers]');
    const monInput = container.querySelector('[data-case-playbook-monitoring-items]');
    const targetInput = container.querySelector('[data-case-playbook-target]');
    const initialInput = container.querySelector('[data-case-playbook-initial]');
    const drawer = entryInput ? entryInput.closest('details.rc-form-drawer') : null;
    if (drawer) drawer.open = true;
    if (targetInput && !String(targetInput.value || '').trim() && draftPlaybook?.targetPosition) {
      targetInput.value = String(draftPlaybook.targetPosition);
    }
    if (initialInput && !String(initialInput.value || '').trim() && draftPlaybook?.initialPosition) {
      initialInput.value = String(draftPlaybook.initialPosition);
    }
    if (entryInput && Array.isArray(draftPlaybook?.entryTriggers) && draftPlaybook.entryTriggers.length) {
      entryInput.value = draftPlaybook.entryTriggers.join('\n');
    }
    if (monInput && Array.isArray(draftPlaybook?.monitoringItems) && draftPlaybook.monitoringItems.length) {
      monInput.value = draftPlaybook.monitoringItems.join('\n');
    }
    if (statusEl) {
      statusEl.textContent = '已將草稿帶入下方「編輯 Position Playbook」表單（尚未寫入，請審閱微調後再點 Save Position Playbook 人工確認）。';
      statusEl.style.display = 'block';
    }
    if (drawer) drawer.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function renderMemoPanel(panel, memo, container) {
    panel.innerHTML = '';
    panel.style.display = 'block';

    const det = memo.deterministicAudit || {};
    const val = det.valuation || {};
    const audit = det.modelAudit || {};
    const stale = det.staleness || {};
    const badge = readinessBadgeInfo(det.readinessStatus);

    const head = el('div', 'dm-head');
    head.appendChild(el('strong', '', `📝 決策前總檢草稿（Pre-Decision Memo｜唯讀草稿，不自動寫入）`));
    const headRight = el('div', 'dm-head-right');
    headRight.appendChild(el('span', badge.cls, badge.label));
    const closeBtn = el('button', 'mr-btn-secondary', '收合');
    closeBtn.type = 'button';
    closeBtn.onclick = () => { panel.style.display = 'none'; };
    headRight.appendChild(closeBtn);
    head.appendChild(headRight);
    panel.appendChild(head);

    // Deterministic KPI strip
    const kpi = el('div', 'dm-kpi-strip');
    const items = [
      { k: '主估值 / Base', v: `${val.primaryMethod || '--'} · ${val.base ?? '--'}` },
      { k: '現價 / Buy Under', v: `${val.currentPrice ?? '--'} / ${val.buyUnder ?? '--'}` },
      { k: '安全邊際位階', v: priceStatusLabel(val.priceVsBuyUnderStatus) },
      { k: 'model-audit / 時效', v: `${audit.status || '--'} (${audit.criticalCount ?? 0}C/${audit.warnCount ?? 0}W) · ${stale.daysSinceUpdate != null ? stale.daysSinceUpdate + ' 天' : '--'}` }
    ];
    items.forEach(it => {
      const tile = el('div', 'dm-kpi-tile');
      tile.appendChild(el('div', 'today-meta-label', it.k));
      tile.appendChild(el('div', 'dm-kpi-val it-num', it.v));
      kpi.appendChild(tile);
    });
    panel.appendChild(kpi);

    if ((det.blockingIssues || []).length) {
      const blk = el('div', 'mr-status mr-status-error');
      blk.textContent = '阻擋項（須先修正）：' + det.blockingIssues.join('；');
      panel.appendChild(blk);
    }

    if (memo.executiveSummary) {
      const sec = el('div', 'dm-section');
      sec.appendChild(el('div', 'today-meta-label', '一頁式脈絡摘要（Executive Synthesis）'));
      sec.appendChild(el('p', 'dm-text', memo.executiveSummary));
      panel.appendChild(sec);
    }

    if ((memo.preMortemRisks || []).length) {
      const sec = el('div', 'dm-section');
      sec.appendChild(el('div', 'today-meta-label', '事前驗屍風險（Pre-Mortem：假設兩年後虧損 30% 最可能原因）'));
      const ul = el('ul', 'dm-list');
      memo.preMortemRisks.forEach(r => {
        const li = el('li', '');
        const txt = typeof r === 'string'
          ? r
          : `[${r.evidenceClass || 'INFERENCE'}] ${r.risk || '--'}（早期預警：${r.earlyWarningSignal || '--'}）`;
        li.textContent = txt;
        ul.appendChild(li);
      });
      sec.appendChild(ul);
      panel.appendChild(sec);
    }

    if ((memo.playbookAuditFindings || []).length) {
      const sec = el('div', 'dm-section');
      sec.appendChild(el('div', 'today-meta-label', 'Playbook 量化與紀律體檢'));
      const ul = el('ul', 'dm-list');
      memo.playbookAuditFindings.forEach(f => {
        ul.appendChild(el('li', '', String(f)));
      });
      sec.appendChild(ul);
      panel.appendChild(sec);
    }

    const feedback = el('div', 'mr-status');
    feedback.style.display = 'none';
    panel.appendChild(feedback);

    const actions = el('div', 'mr-actions');
    const fillDecBtn = el('button', 'mr-btn-primary', '套用草稿至下方 Decision 表單（仍需人工確認儲存）');
    fillDecBtn.type = 'button';
    fillDecBtn.onclick = () => prefillDecisionForm(container, memo.draftDecision, feedback);
    const fillPbBtn = el('button', 'mr-btn-secondary', '套用草稿至下方 Playbook 表單（仍需人工確認儲存）');
    fillPbBtn.type = 'button';
    fillPbBtn.onclick = () => prefillPlaybookForm(container, memo.draftPlaybook, feedback);
    actions.appendChild(fillDecBtn);
    actions.appendChild(fillPbBtn);
    panel.appendChild(actions);
  }

  function bindToCaseContainer(caseObj, container) {
    if (!caseObj || !container) return;
    const btn = container.querySelector('[data-case-decision-memo-btn]');
    const panel = container.querySelector('[data-case-decision-memo-panel]');
    if (!btn || !panel) return;

    btn.onclick = async () => {
      btn.disabled = true;
      panel.style.display = 'block';
      panel.innerHTML = '<div class="mr-status">正在執行確定性估值稽核、時效性檢查與決策前事前驗屍分析（唯讀，不修改任何資料）...</div>';
      try {
        const res = await fetch('/api/decision-memo/run', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ caseId: caseObj.id })
        });
        const data = await res.json();
        if (!res.ok || !data.ok || !data.memo) {
          panel.innerHTML = `<div class="mr-status mr-status-error">${data.message || '產生決策前總檢草稿失敗，請確認本機 Gemini API Key。'}</div>`;
          return;
        }
        renderMemoPanel(panel, data.memo, container);
      } catch (err) {
        panel.innerHTML = `<div class="mr-status mr-status-error">無法連線至本機決策總檢 API：${err?.message || String(err)}</div>`;
      } finally {
        btn.disabled = false;
      }
    };
  }

  return { bindToCaseContainer };
})();
