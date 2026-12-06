const InvestorWatch = {
  items: [],

  STATUSES: [
    { id: 'Pending', label: 'Pending｜待觀察' },
    { id: 'Watching', label: 'Watching｜持續觀察' },
    { id: 'NewEvidence', label: 'New Evidence｜新 Evidence' },
    { id: 'Challenge', label: 'Challenge｜出現挑戰' },
    { id: 'Supported', label: 'Supported｜得到支持' },
    { id: 'ThesisImpact', label: 'Thesis Impact｜可能影響投資假設' },
    { id: 'Closed', label: 'Closed｜已結束' }
  ],

  // Noisy enough to surface on Today (not a daily reminder for quiet Watching).
  ATTENTION_STATUSES: ['Pending', 'NewEvidence', 'Challenge', 'Supported', 'ThesisImpact'],

  escapeHtml(value) {
    return String(value ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  },

  statusLabel(status) {
    const hit = this.STATUSES.find(row => row.id === status);
    return hit ? hit.label : (status || 'Pending');
  },

  async load() {
    const res = await fetch('/api/investor-watch?t=' + Date.now());
    if (!res.ok) {
      this.items = [];
      return this.items;
    }
    const data = await res.json();
    this.items = Array.isArray(data.items) ? data.items : [];
    return this.items;
  },

  async post(body) {
    const res = await fetch('/api/investor-watch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body || {})
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      return { ok: false, message: data.message || data.error || 'Investor Watch action failed' };
    }
    this.items = Array.isArray(data.items) ? data.items : this.items;
    return { ok: true, data };
  },

  attentionItems(list) {
    const rows = Array.isArray(list) ? list : this.items;
    return rows.filter(item => this.ATTENTION_STATUSES.includes(item?.status || 'Pending'));
  },

  quietWatchingCount(list) {
    const rows = Array.isArray(list) ? list : this.items;
    return rows.filter(item => (item?.status || '') === 'Watching').length;
  },

  shapeWatchTheme(raw) {
    let text = String(raw || '').trim();
    text = text
      .replace(/^請幫我注意[：:\s]*/u, '')
      .replace(/^幫我注意[：:\s]*/u, '')
      .replace(/^請注意[：:\s]*/u, '')
      .replace(/^我覺得/u, '')
      .trim();
    text = text.replace(/[。.!]+$/u, '');
    if (!/[？?]$/u.test(text)) text += '？';
    return text;
  },

  async addFromAttention(candidate) {
    const eventRef = String(candidate?.eventRef || '').trim();
    const question = String(candidate?.researchQuestion || '').trim();
    const basis = String(candidate?.relevanceBasis || '').trim();
    const defaultTheme = this.shapeWatchTheme(question || basis || eventRef || '請幫我持續注意這個投資變化');
    const input = window.prompt(
      '👁️ Investor Watch｜請確認／編輯你想持續注意的觀察（不是 FACT／結論）：',
      defaultTheme
    );
    if (input === null) return { ok: false, cancelled: true };
    const text = String(input).trim();
    if (!text) {
      window.alert('請先輸入觀察或疑問。');
      return { ok: false };
    }
    return this.post({
      action: 'add',
      text,
      watchTheme: this.shapeWatchTheme(text),
      eventRef: eventRef || null,
      source: 'today-attention'
    });
  },

  displayDirection(item) {
    const raw = String(item?.attentionDirection || '');
    if (!raw || raw.startsWith('Seek Evidence')) {
      return '持續尋找可驗證／可挑戰此觀察的 Evidence；無重大新 Evidence 前保持安靜。';
    }
    return raw;
  },

  displayVerification(item) {
    const raw = String(item?.verificationNote || '');
    if (!raw || raw.startsWith('Awaiting Evidence')) {
      return '目前尚待 Evidence 驗證。使用者觀察不是 FACT，也不是投資結論。';
    }
    return raw;
  },

  async render(container) {
    if (!container) return;
    await this.load();
    const formHtml = `
      <div class="investor-watch-form" data-investor-watch-form="1">
        <label class="sr-only" for="investorWatchInput">我想請 Investor Twin 幫我注意</label>
        <div class="investor-watch-form-row">
          <textarea id="investorWatchInput" rows="2" placeholder="輸入你想追蹤的觀察或疑問（例如：CPO 商業化是否正在加速？）"></textarea>
          <button type="button" id="investorWatchAddBtn" class="mr-btn-primary">加入觀察</button>
        </div>
      </div>`;

    const attention = this.attentionItems();
    const quiet = this.quietWatchingCount();
    let listHtml = '';
    if (!attention.length) {
      listHtml = quiet
        ? `<p class="investor-watch-quiet muted">目前沒有需要提高注意力的 Watch 變化；另有 ${quiet} 項持續靜音追蹤中。</p>`
        : `<p class="investor-watch-quiet muted">目前沒有進行中的觀察項目，有想法時隨時寫進上方輸入框即可。</p>`;
    } else {
      listHtml = attention.map(item => this.cardHtml(item)).join('');
      if (quiet) {
        listHtml += `<p class="investor-watch-quiet muted">另有 ${quiet} 項持續靜音追蹤中（無新 Evidence 不打擾）。</p>`;
      }
    }

    container.innerHTML = formHtml + `<div class="investor-watch-list">${listHtml}</div>`;
    if (typeof window !== 'undefined' && typeof window.updateTodayWorkbenchSummary === 'function') {
      window.updateTodayWorkbenchSummary();
    }

    const addBtn = container.querySelector('#investorWatchAddBtn');
    const input = container.querySelector('#investorWatchInput');
    if (addBtn && input) {
      addBtn.onclick = async () => {
        const text = String(input.value || '').trim();
        if (!text) {
          window.alert('請先輸入你想請 Investor Twin 注意的觀察或疑問。');
          return;
        }
        const result = await this.post({
          action: 'add',
          text,
          watchTheme: this.shapeWatchTheme(text)
        });
        if (!result.ok) {
          window.alert(result.message || '新增失敗');
          return;
        }
        input.value = '';
        await this.render(container);
      };
    }

    container.querySelectorAll('[data-watch-status]').forEach(select => {
      select.onchange = async () => {
        const id = select.getAttribute('data-watch-id');
        const status = select.value;
        const result = await this.post({ action: 'updateStatus', id, status });
        if (!result.ok) {
          window.alert(result.message || '更新失敗');
          return;
        }
        await this.render(container);
      };
    });

    container.querySelectorAll('[data-watch-close]').forEach(button => {
      button.onclick = async () => {
        const id = button.getAttribute('data-watch-id');
        const result = await this.post({ action: 'close', id });
        if (!result.ok) {
          window.alert(result.message || '關閉失敗');
          return;
        }
        await this.render(container);
      };
    });

    container.querySelectorAll('[data-watch-to-queue]').forEach(button => {
      button.onclick = () => {
        if (typeof showPage === 'function') showPage('queue');
      };
    });

    container.querySelectorAll('[data-watch-ai-scan]').forEach(button => {
      button.onclick = async () => {
        const id = button.getAttribute('data-watch-id');
        if (!id || this._busyById?.[id]) return;
        this._busyById = this._busyById || {};
        this._draftsById = this._draftsById || {};
        this._errorsById = this._errorsById || {};
        this._busyById[id] = true;
        delete this._errorsById[id];
        await this.render(container);
        try {
          const res = await fetch('/api/today-verify/watch', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id })
          });
          const data = await res.json().catch(() => ({}));
          if (!res.ok || !data.ok) {
            this._errorsById[id] = data.message || data.error || 'AI 查核失敗';
          } else {
            this._draftsById[id] = data;
          }
        } catch (_) {
          this._errorsById[id] = '無法連線至本機伺服器（請確認 serve.ps1 已啟動）';
        } finally {
          this._busyById[id] = false;
          await this.render(container);
        }
      };
    });

    container.querySelectorAll('[data-watch-apply-note]').forEach(button => {
      button.onclick = async () => {
        const id = button.getAttribute('data-watch-id');
        const panel = button.closest('.tv-review-panel');
        const noteEl = panel ? panel.querySelector('[data-watch-note-input]') : null;
        const statusEl = panel ? panel.querySelector('[data-watch-status-apply]') : null;
        const verificationNote = String(noteEl?.value || '').trim();
        if (!verificationNote) {
          window.alert('驗證備註不可為空。');
          return;
        }
        const payload = { action: 'updateVerification', id, verificationNote };
        if (statusEl && statusEl.value) payload.status = statusEl.value;
        const result = await this.post(payload);
        if (!result.ok) {
          window.alert(result.message || '寫入驗證備註失敗');
          return;
        }
        if (this._draftsById) delete this._draftsById[id];
        await this.render(container);
      };
    });

    container.querySelectorAll('[data-watch-to-check]').forEach(button => {
      button.onclick = async () => {
        const id = button.getAttribute('data-watch-id');
        const item = this.items.find(r => r.id === id);
        if (!item || typeof InvestmentCheck === 'undefined') return;
        const res = await InvestmentCheck.createFromAttention({
          eventRef: item.eventRef || '',
          researchQuestion: item.watchTheme || item.rawObservation || ''
        });
        if (res?.ok) {
          const checkEl = document.getElementById('todayInvestmentCheck');
          if (checkEl) await InvestmentCheck.render(checkEl);
        }
      };
    });

    container.querySelectorAll('[data-watch-dismiss-draft]').forEach(button => {
      button.onclick = async () => {
        const id = button.getAttribute('data-watch-id');
        if (this._draftsById) delete this._draftsById[id];
        if (this._errorsById) delete this._errorsById[id];
        await this.render(container);
      };
    });
  },

  renderDraftPanel(item) {
    const id = item.id;
    const busy = !!(this._busyById && this._busyById[id]);
    const err = this._errorsById && this._errorsById[id];
    const draft = this._draftsById && this._draftsById[id];
    if (busy) {
      return '<div class="tv-review-panel"><p class="muted">🔍 正在透過公開來源靜音查核最新 Evidence（僅產草稿，不會自動改寫資料）…</p></div>';
    }
    if (err) {
      return `<div class="tv-review-panel tv-review-error">
        <p>${this.escapeHtml(err)}</p>
        <button type="button" data-watch-dismiss-draft="1" data-watch-id="${this.escapeHtml(id)}">關閉</button>
      </div>`;
    }
    if (!draft) return '';
    const hasEv = !!draft.hasMaterialEvidence;
    const badgeHtml = hasEv
      ? '<span class="it-badge it-badge-warning">發現新 Evidence 候選 · 待人工確認</span>'
      : '<span class="it-badge it-badge-neutral">保持安靜 · 尚無重大新 Evidence</span>';
    const ev = draft.evidence || {};
    const classes = ['FACT', 'ESTIMATE', 'INFERENCE', 'UNKNOWN'];
    const evHtml = classes.map(cls => {
      const rows = Array.isArray(ev[cls]) ? ev[cls] : [];
      const body = rows.length ? rows.map(r => `<li>${this.escapeHtml(r)}</li>`).join('') : '<li class="muted">—</li>';
      return `<div class="tv-ev-col"><span class="evidence-class-${cls.toLowerCase()}">${cls}</span><ul>${body}</ul></div>`;
    }).join('');
    const sources = Array.isArray(draft.sources) ? draft.sources : [];
    const srcHtml = sources.length
      ? `<div class="tv-sources-block"><span class="today-meta-label">公開查核來源</span><ul class="tv-sources-list">${sources.map(s => {
          const label = this.escapeHtml([s.source, s.title, s.date].filter(Boolean).join(' · '));
          return s.url
            ? `<li><a href="${this.escapeHtml(s.url)}" target="_blank" rel="noopener noreferrer">${label}</a></li>`
            : `<li>${label}</li>`;
        }).join('')}</ul></div>`
      : '';
    return `<div class="tv-review-panel" data-watch-draft-panel="1">
      <div class="tv-review-head">
        <div class="today-card-badges">${badgeHtml}<span class="it-badge it-badge-neutral it-num">查核日 ${this.escapeHtml(draft.asOf || '--')}</span></div>
        <button type="button" data-watch-dismiss-draft="1" data-watch-id="${this.escapeHtml(id)}">收合</button>
      </div>
      <p class="tv-review-summary">${this.escapeHtml(draft.quietVerdict || '')}</p>
      <div class="tv-evidence-grid">${evHtml}</div>
      ${srcHtml}
      <div class="tv-inline-form">
        <label class="mr-block-label">擬寫入之驗證備註（確認後才會更新本機檔案）
          <textarea data-watch-note-input="1" rows="2">${this.escapeHtml(draft.suggestedVerificationNote || '')}</textarea>
        </label>
        <div class="tv-inline-actions">
          <label class="today-status-label">同步更新狀態
            <select data-watch-status-apply="1">
              <option value="">維持原狀態</option>
              <option value="Watching"${!hasEv ? ' selected' : ''}>Watching（持續安靜觀察）</option>
              <option value="NewEvidence"${hasEv ? ' selected' : ''}>NewEvidence（已有新證據）</option>
            </select>
          </label>
          <button type="button" class="mr-btn-primary" data-watch-apply-note="1" data-watch-id="${this.escapeHtml(id)}">確認寫入驗證備註</button>
          ${hasEv ? `<button type="button" class="mr-btn-secondary" data-watch-to-check="1" data-watch-id="${this.escapeHtml(id)}">→ 升級為 Investment Check</button>` : ''}
        </div>
      </div>
    </div>`;
  },

  cardHtml(item) {
    const status = item.status || 'Pending';
    const statusMeta = this.STATUSES.find(row => row.id === status) || { id: status, label: status };
    const badgeTone = status === 'Pending'
      ? 'it-badge-warning'
      : (status === 'Escalated' || status === 'NewEvidence' ? 'it-badge-positive' : 'it-badge-info');
    const options = this.STATUSES.map(row =>
      `<option value="${this.escapeHtml(row.id)}"${row.id === status ? ' selected' : ''}>${this.escapeHtml(row.label)}</option>`
    ).join('');
    const themeText = String(item.watchTheme || item.rawObservation || '--').trim();
    const rawText = String(item.rawObservation || '').trim();
    const showRawSeparately = rawText && rawText !== themeText;
    const createdDate = String(item.createdAt || '').slice(0, 10);
    const busy = !!(this._busyById && this._busyById[item.id]);
    return `<article class="investor-watch-card" data-watch-id="${this.escapeHtml(item.id)}">
      <div class="today-card-head">
        <div class="today-card-badges">
          <span class="it-badge ${badgeTone}">${this.escapeHtml(statusMeta.label)}</span>
          <span class="it-badge it-badge-neutral"><span class="evidence-class-unknown">${this.escapeHtml(item.evidenceClass || 'UNKNOWN')}</span></span>
        </div>
        ${createdDate ? `<span class="today-card-date it-num muted">${this.escapeHtml(createdDate)}</span>` : ''}
      </div>
      <p class="investor-watch-theme">${this.escapeHtml(themeText)}</p>
      ${showRawSeparately ? `<p class="today-card-sub muted"><b>原始觀察：</b>${this.escapeHtml(rawText)}</p>` : ''}
      <div class="today-meta-grid">
        <div class="today-meta-item"><span class="today-meta-label">注意方向</span><span>${this.escapeHtml(this.displayDirection(item))}</span></div>
        <div class="today-meta-item"><span class="today-meta-label">驗證狀態</span><span>${this.escapeHtml(this.displayVerification(item))}</span></div>
      </div>
      ${item.eventRef ? `<p class="today-card-ref muted">來源 eventRef：<code>${this.escapeHtml(item.eventRef)}</code></p>` : ''}
      <div class="investor-watch-actions">
        <label class="today-status-label">狀態
          <select data-watch-status="1" data-watch-id="${this.escapeHtml(item.id)}">${options}</select>
        </label>
        <button type="button" class="tv-btn-ai" data-watch-ai-scan="1" data-watch-id="${this.escapeHtml(item.id)}"${busy ? ' disabled' : ''}>${busy ? '查核中…' : '🔍 AI 查核新證據'}</button>
        <button type="button" data-watch-to-queue="1">進 Research Queue →</button>
        <button type="button" data-watch-close="1" data-watch-id="${this.escapeHtml(item.id)}">結束觀察</button>
      </div>
      ${this.renderDraftPanel(item)}
    </article>`;
  }
};
