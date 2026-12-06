const QueueScreenUI = (() => {
  let busy = false;
  let currentDraft = null;
  let currentError = null;

  function esc(v) {
    return String(v ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function verdictBadge(verdict) {
    if (verdict === 'ADMIT') return '<span class="it-badge it-badge-positive">建議納入佇列（ADMIT）</span>';
    if (verdict === 'REJECT') return '<span class="it-badge it-badge-danger">觸犯排除條件 · 建議略過（REJECT）</span>';
    return '<span class="it-badge it-badge-warning">邊界項目 · 需人工拍板（BORDERLINE）</span>';
  }

  function dnaBadge(status) {
    const s = String(status || 'UNKNOWN').toUpperCase();
    if (s === 'PASS') return '<span class="it-badge it-badge-positive">PASS</span>';
    if (s === 'FAIL') return '<span class="it-badge it-badge-danger">FAIL</span>';
    if (s === 'BORDERLINE') return '<span class="it-badge it-badge-warning">BORDERLINE</span>';
    return '<span class="it-badge it-badge-neutral">UNKNOWN</span>';
  }

  function render() {
    const root = document.getElementById('queueScreenRoot');
    const btn = document.getElementById('queueScreenBtn');
    if (btn) {
      btn.disabled = busy;
      btn.textContent = busy ? '快篩中…' : '🧪 DNA 入列快篩';
    }
    if (!root) return;
    if (busy) {
      root.innerHTML = '<div class="tv-review-panel qs-panel"><p class="muted">🧪 正在套用 Investor DNA 4.3／4.5 規則與公開來源進行入列前快篩（不會自動寫入佇列）…</p></div>';
      return;
    }
    if (currentError) {
      root.innerHTML = `<div class="tv-review-panel tv-review-error qs-panel">
        <p>${esc(currentError)}</p>
        <div><button type="button" id="qsDismissBtn">關閉</button></div>
      </div>`;
      const dBtn = root.querySelector('#qsDismissBtn');
      if (dBtn) dBtn.onclick = () => { currentError = null; render(); };
      return;
    }
    if (!currentDraft) {
      root.innerHTML = '';
      return;
    }

    const d = currentDraft;
    const dna = d.dnaGate || {};
    const exclHtml = dna.exclusionTriggered
      ? `<div class="tv-link-warn">⛔ 觸發 Handbook 4.5 排除紅線：${esc((dna.exclusionReasons || []).join('；') || '不符資格')}</div>`
      : '';
    const dupHtml = (d.alreadyInQueue || d.existingCard)
      ? `<div class="tv-link-warn">ℹ️ 本機已有相似項目：${d.existingCard ? `${esc(d.existingCard.title)} (${esc(d.existingCard.id)})` : esc(d.suggestedSlug)}${d.alreadyInQueue ? '（已在研究佇列中）' : ''}</div>`
      : '';

    const flags = Array.isArray(dna.candidateFlags) ? dna.candidateFlags : [];
    const flagsHtml = flags.length
      ? `<div class="qs-flag-list">${flags.map(f =>
          `<div class="qs-flag-row">
            <span class="it-badge rc-badge-ticker it-num">${esc(f.ticker || '--')}</span>
            <strong>${esc(f.name)}</strong>
            ${dnaBadge(f.dnaStatus)}
            <span class="muted">${esc(f.note)}</span>
          </div>`
        ).join('')}</div>`
      : '';

    const ev = d.evidence || {};
    const evHtml = ['FACT', 'ESTIMATE', 'INFERENCE', 'UNKNOWN'].map(cls => {
      const rows = Array.isArray(ev[cls]) ? ev[cls] : [];
      const body = rows.length ? rows.map(r => `<li>${esc(r)}</li>`).join('') : '<li class="muted">—</li>';
      return `<div class="tv-ev-col"><span class="evidence-class-${cls.toLowerCase()}">${cls}</span><ul>${body}</ul></div>`;
    }).join('');

    const sources = Array.isArray(d.sources) ? d.sources : [];
    const srcHtml = sources.length
      ? `<div class="tv-sources-block"><span class="today-meta-label">公開查核來源</span><ul class="tv-sources-list">${sources.map(s => {
          const label = esc([s.source, s.title, s.date].filter(Boolean).join(' · '));
          return s.url
            ? `<li><a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${label}</a></li>`
            : `<li>${label}</li>`;
        }).join('')}</ul></div>`
      : '';

    const questionsText = (Array.isArray(d.proposedQuestions) ? d.proposedQuestions : []).join('\n');

    root.innerHTML = `<div class="tv-review-panel qs-panel" data-queue-screen-panel="1">
      <div class="tv-review-head">
        <div class="today-card-badges">
          ${verdictBadge(d.verdict)}
          <span class="it-badge it-badge-info">${d.inputType === 'company' ? '單一公司快篩' : '產業主題快篩'}</span>
          <span class="it-badge it-badge-neutral">唯讀草稿 · 須人工確認入列</span>
        </div>
        <button type="button" id="qsDismissBtn">收合</button>
      </div>
      ${exclHtml}
      ${dupHtml}
      <p class="tv-review-summary"><strong>Investor DNA 快篩：</strong>${esc(dna.summary || '--')}</p>
      ${flagsHtml}
      <p class="tv-review-summary"><strong>結構性成長初判：</strong>${esc(d.structuralGrowthCheck || '--')}</p>
      <div class="tv-evidence-grid">${evHtml}</div>
      ${srcHtml}
      <div class="tv-inline-form">
        <div class="tv-assess-row">
          <label class="mr-block-label tv-flex-1">研究卡標題（確認入列時套用）
            <input type="text" id="qsTitleInput" value="${esc(d.suggestedTitle || d.topic)}">
          </label>
          <label class="mr-block-label">研究卡 ID（slug）
            <input type="text" id="qsSlugInput" value="${esc(d.suggestedSlug || '')}">
          </label>
        </div>
        <label class="mr-block-label">定錨核心研究問題（一行一題，入列時寫入初始研究卡）
          <textarea id="qsQuestionsInput" rows="3">${esc(questionsText)}</textarea>
        </label>
        <div class="tv-inline-actions">
          <button type="button" class="mr-btn-primary" id="qsAdmitBtn">確認加入佇列（並帶入研究問題）</button>
          <button type="button" class="mr-btn-secondary" id="qsDismissBtn2">略過／收合</button>
        </div>
      </div>
    </div>`;

    const dismiss = () => { currentDraft = null; currentError = null; render(); };
    const d1 = root.querySelector('#qsDismissBtn');
    const d2 = root.querySelector('#qsDismissBtn2');
    if (d1) d1.onclick = dismiss;
    if (d2) d2.onclick = dismiss;

    const admitBtn = root.querySelector('#qsAdmitBtn');
    if (admitBtn) {
      admitBtn.onclick = async () => {
        const title = String(root.querySelector('#qsTitleInput')?.value || '').trim();
        const rawSlug = String(root.querySelector('#qsSlugInput')?.value || '').trim().toLowerCase();
        const slug = rawSlug.replace(/[^a-z0-9\-]+/g, '-').replace(/^-+|-+$/g, '') || d.suggestedSlug;
        const questions = String(root.querySelector('#qsQuestionsInput')?.value || '')
          .split(/\r?\n/)
          .map(s => s.trim())
          .filter(Boolean);
        if (!slug || !title) {
          window.alert('請確認研究卡標題與 slug。');
          return;
        }
        admitBtn.disabled = true;
        try {
          if (typeof WorkflowEngine !== 'undefined') {
            await WorkflowEngine.ensureInQueue(slug, 'Pre-Queue DNA Screen');
          }
          // Create initial research card with anchored questions if card doesn't exist yet
          const cardExists = await fetch('research/' + encodeURIComponent(slug) + '/card.json')
            .then(r => r.ok)
            .catch(() => false);
          if (!cardExists) {
            const today = new Date().toISOString().slice(0, 10);
            const cardPayload = {
              id: slug,
              title,
              summary: d.structuralGrowthCheck || '',
              investmentThesis: '',
              questions,
              reason: 'Pre-Queue DNA Screen',
              tags: (dna.candidateFlags || []).map(f => f.name).filter(Boolean).slice(0, 4),
              related: [],
              status: 'researching',
              updated: today
            };
            await fetch('/api/research/' + encodeURIComponent(slug), {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ card: cardPayload })
            }).catch(() => {});
            if (typeof WorkflowEngine !== 'undefined' && WorkflowEngine.researchCache) {
              delete WorkflowEngine.researchCache[slug];
            }
          }
          const topicEl = document.getElementById('topic');
          if (topicEl) topicEl.value = '';
          currentDraft = null;
          currentError = null;
          render();
          if (typeof loadExplorerCardIds === 'function') await loadExplorerCardIds();
          if (typeof render === 'function' && window.render !== render) {
            await window.render();
          }
        } finally {
          admitBtn.disabled = false;
        }
      };
    }
  }

  async function runScreen() {
    if (busy) return;
    const topicEl = document.getElementById('topic');
    const topic = String(topicEl?.value || '').trim();
    if (!topic) {
      window.alert('請先在輸入框輸入欲快篩的公司名稱、代號或產業主題。');
      return;
    }
    busy = true;
    currentError = null;
    currentDraft = null;
    render();
    try {
      const res = await fetch('/api/queue-screen/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.ok) {
        currentError = data.message || data.error || 'DNA 入列快篩失敗';
      } else {
        currentDraft = data;
      }
    } catch (_) {
      currentError = '無法連線至本機伺服器（請確認 serve.ps1 已啟動）';
    } finally {
      busy = false;
      render();
    }
  }

  function init() {
    const btn = document.getElementById('queueScreenBtn');
    if (btn) btn.onclick = () => runScreen();
  }

  return { init, runScreen, render };
})();
