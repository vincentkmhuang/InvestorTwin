const InvestmentCheck = {
  items: [],
  creating: false,

  STATUSES: [
    { id: 'Pending', label: 'Pending｜待檢查' },
    { id: 'Open', label: 'Open｜檢查中（入口）' },
    { id: 'EscalatedToQueue', label: 'Escalated｜已導向 Research Queue' },
    { id: 'Closed', label: 'Closed｜已結束' }
  ],

  ASSESSMENT_STATUSES: [
    { id: 'SUPPORTED', label: 'SUPPORTED｜支持' },
    { id: 'CHALLENGED', label: 'CHALLENGED｜挑戰' },
    { id: 'CHANGED', label: 'CHANGED｜理解改變' },
    { id: 'UNKNOWN', label: 'UNKNOWN｜尚無法判斷' }
  ],

  OPEN_STATUSES: ['Pending', 'Open'],

  // Non-Closed counts as active for duplicate guard (includes EscalatedToQueue).
  isActiveStatus(status) {
    return String(status || 'Pending') !== 'Closed';
  },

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

  shapeQuestion(raw) {
    let text = String(raw || '').trim();
    text = text.replace(/[。.!]+$/u, '');
    if (!/[？?]$/u.test(text)) text += '？';
    return text;
  },

  normalizeQuestionKey(raw) {
    return this.shapeQuestion(raw)
      .replace(/？/g, '?')
      .trim()
      .toLowerCase();
  },

  findActiveDuplicate(eventRef, question, list) {
    const keyEvent = String(eventRef || '').trim();
    const keyQuestion = this.normalizeQuestionKey(question);
    if (!keyQuestion) return null;
    const rows = Array.isArray(list) ? list : this.items;
    return rows.find(item => {
      if (!this.isActiveStatus(item?.status)) return false;
      const rowEvent = String(item?.triggerEventRef || '').trim();
      const rowQuestion = this.normalizeQuestionKey(item?.question || '');
      if (keyEvent) return rowEvent === keyEvent && rowQuestion === keyQuestion;
      return !rowEvent && rowQuestion === keyQuestion;
    }) || null;
  },

  async load() {
    const res = await fetch('/api/investment-check?t=' + Date.now());
    if (!res.ok) {
      this.items = [];
      return this.items;
    }
    const data = await res.json();
    this.items = Array.isArray(data.items) ? data.items : [];
    return this.items;
  },

  async post(body) {
    const res = await fetch('/api/investment-check', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body || {})
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      return { ok: false, message: data.message || data.error || 'Investment Check action failed', data };
    }
    this.items = Array.isArray(data.items) ? data.items : this.items;
    return { ok: true, data, reused: !!data.reused };
  },

  openItems(list) {
    const rows = Array.isArray(list) ? list : this.items;
    return rows.filter(item => this.OPEN_STATUSES.includes(item?.status || 'Pending'));
  },

  visibleItems(list) {
    // Show open + escalated so handoff does not make the Check "disappear" from Today.
    const rows = Array.isArray(list) ? list : this.items;
    return rows.filter(item => {
      const status = item?.status || 'Pending';
      return this.OPEN_STATUSES.includes(status) || status === 'EscalatedToQueue';
    });
  },

  async createFromAttention(candidate) {
    if (this.creating) {
      return { ok: false, busy: true, message: 'Investment Check 建立中，請稍候。' };
    }
    this.creating = true;
    try {
      const eventRef = String(candidate?.eventRef || '').trim();
      const triggerTitle = String(
        candidate?.researchQuestion || candidate?.relevanceBasis || eventRef || ''
      ).trim();
      const defaultQ = triggerTitle
        ? `這個變化會不會影響我的投資？依據：${triggerTitle}`
        : '這個市場變化會不會影響我的投資？';

      await this.load();
      const early = this.findActiveDuplicate(eventRef, this.shapeQuestion(defaultQ));
      if (early) {
        window.alert('這個問題已經在檢查中，不會建立第二筆。\nID: ' + (early.id || ''));
        return { ok: true, reused: true, data: { item: early, items: this.items, reused: true } };
      }

      const input = window.prompt(
        '🔎 Investment Check｜請輸入你想檢查的投資問題（這是待檢查問題，不是 FACT／結論）：\n' +
          '可選：若已知相關公司 ticker／名稱，可寫在問題中；系統不會自行猜測公司。',
        this.shapeQuestion(defaultQ)
      );
      if (input === null) return { ok: false, cancelled: true };
      const question = this.shapeQuestion(input);
      if (!question) {
        window.alert('請先輸入待檢查問題。');
        return { ok: false };
      }

      const localDup = this.findActiveDuplicate(eventRef, question);
      if (localDup) {
        window.alert('這個問題已經在檢查中，不會建立第二筆。\nID: ' + (localDup.id || ''));
        return { ok: true, reused: true, data: { item: localDup, items: this.items, reused: true } };
      }

      let relatedCompany = null;
      const companyInput = window.prompt(
        '相關公司／持股（可留空）。\n不要猜測：只有你明確知道時才填 ticker 或公司名。',
        ''
      );
      if (companyInput !== null && String(companyInput).trim()) {
        relatedCompany = String(companyInput).trim();
      }

      const result = await this.post({
        action: 'add',
        question,
        triggerEventRef: eventRef || null,
        triggerTitle: triggerTitle || null,
        relatedCompany
      });
      if (result.ok && result.reused) {
        window.alert(
          '這個問題已經在檢查中，已使用既有 Investment Check，未建立第二筆。\nID: ' +
            (result.data?.item?.id || '')
        );
      }
      return result;
    } finally {
      this.creating = false;
    }
  },

  bindActions(container) {
    container.querySelectorAll('[data-check-status]').forEach(select => {
      select.onchange = async () => {
        const id = select.getAttribute('data-check-id');
        const result = await this.post({ action: 'updateStatus', id, status: select.value });
        if (!result.ok) {
          window.alert(result.message || '更新失敗');
          return;
        }
        await this.render(container);
      };
    });

    container.querySelectorAll('[data-check-close]').forEach(button => {
      button.onclick = async () => {
        const id = button.getAttribute('data-check-id');
        const result = await this.post({ action: 'close', id });
        if (!result.ok) {
          window.alert(result.message || '關閉失敗');
          return;
        }
        await this.render(container);
      };
    });

    container.querySelectorAll('[data-check-link]').forEach(button => {
      button.onclick = async () => {
        const id = button.getAttribute('data-check-id');
        const current = this.items.find(row => row.id === id);
        const input = window.prompt(
          'Link 既有 Research Card id（必須已存在；不會自動建立新 Card）：',
          String(current?.researchRef || '')
        );
        if (input === null) return;
        const researchRef = String(input).trim();
        if (!researchRef) {
          window.alert('請輸入既有 Research Card id。');
          return;
        }
        const result = await this.post({ action: 'linkResearch', id, researchRef });
        if (!result.ok) {
          window.alert(result.message || 'Link 失敗（Card 必須已存在）');
          return;
        }
        await this.render(container);
      };
    });

    container.querySelectorAll('[data-check-to-queue]').forEach(button => {
      button.onclick = async () => {
        const id = button.getAttribute('data-check-id');
        const current = this.items.find(row => row.id === id);
        if (!String(current?.researchRef || '').trim()) {
          window.alert('請先 Link 既有 Research Card，再正式進入 Research Queue。');
          return;
        }
        const result = await this.post({ action: 'handoffToQueue', id });
        if (!result.ok) {
          window.alert(result.message || 'Handoff 失敗');
          return;
        }
        // Prefer server write; optionally sync client queue cache without rewriting WorkflowEngine.
        if (typeof WorkflowEngine !== 'undefined' && WorkflowEngine.ensureInQueue) {
          await WorkflowEngine.ensureInQueue(String(current.researchRef).trim(), 'Investment Check');
        }
        if (typeof showPage === 'function') showPage('queue');
        await this.render(container);
      };
    });

    container.querySelectorAll('[data-check-ai-verify]').forEach(button => {
      button.onclick = async () => {
        const id = button.getAttribute('data-check-id');
        if (!id || this._busyById?.[id]) return;
        this._busyById = this._busyById || {};
        this._draftsById = this._draftsById || {};
        this._errorsById = this._errorsById || {};
        this._openPanelById = this._openPanelById || {};
        this._busyById[id] = true;
        this._openPanelById[id] = true;
        delete this._errorsById[id];
        await this.render(container);
        try {
          const res = await fetch('/api/today-verify/check', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id })
          });
          const data = await res.json().catch(() => ({}));
          if (!res.ok || !data.ok) {
            this._errorsById[id] = data.message || data.error || 'AI 查證失敗';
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

    container.querySelectorAll('[data-check-assess]').forEach(button => {
      button.onclick = async () => {
        const id = button.getAttribute('data-check-id');
        this._openPanelById = this._openPanelById || {};
        this._openPanelById[id] = !this._openPanelById[id];
        await this.render(container);
      };
    });

    container.querySelectorAll('[data-check-confirm-assess]').forEach(button => {
      button.onclick = async () => {
        const id = button.getAttribute('data-check-id');
        const current = this.items.find(row => row.id === id);
        const researchRef = String(current?.researchRef || '').trim();
        if (!researchRef) {
          window.alert('請先點「Link 研究卡」連結既有 Research Card，再確認寫入 Assessment。');
          return;
        }
        const panel = button.closest('.tv-review-panel');
        const status = String(panel?.querySelector('[data-assess-status-select]')?.value || 'UNKNOWN').trim().toUpperCase();
        if (!['SUPPORTED', 'CHALLENGED', 'CHANGED', 'UNKNOWN'].includes(status)) {
          window.alert('status 必須是 SUPPORTED / CHALLENGED / CHANGED / UNKNOWN');
          return;
        }
        const note = String(panel?.querySelector('[data-assess-note-input]')?.value || '').trim();
        const evidenceRaw = String(panel?.querySelector('[data-assess-evidence-input]')?.value || '').trim();
        const evidenceRefs = evidenceRaw
          ? [{ class: 'INFERENCE', newsRef: evidenceRaw, claim: null }]
          : [];
        const asOf = new Date().toISOString().slice(0, 10);
        const result = await this.post({
          action: 'addAssessment',
          id,
          assessment: {
            status,
            researchRef,
            evidenceRefs,
            note,
            asOf
          }
        });
        if (!result.ok) {
          window.alert(result.message || 'Assessment 寫入失敗');
          return;
        }
        if (this._draftsById) delete this._draftsById[id];
        if (this._openPanelById) delete this._openPanelById[id];
        await this.render(container);
      };
    });

    container.querySelectorAll('[data-check-dismiss-panel]').forEach(button => {
      button.onclick = async () => {
        const id = button.getAttribute('data-check-id');
        if (this._draftsById) delete this._draftsById[id];
        if (this._errorsById) delete this._errorsById[id];
        if (this._openPanelById) delete this._openPanelById[id];
        await this.render(container);
      };
    });
  },

  renderReviewPanel(item) {
    const id = item.id;
    const busy = !!(this._busyById && this._busyById[id]);
    const err = this._errorsById && this._errorsById[id];
    const draft = this._draftsById && this._draftsById[id];
    const openManual = !!(this._openPanelById && this._openPanelById[id]);
    if (!busy && !err && !draft && !openManual) return '';
    if (busy) {
      return '<div class="tv-review-panel"><p class="muted">🤖 正在結合公開來源與既有研究卡／Thesis 產出查證草稿（不會自動寫入，不做估值或買賣建議）…</p></div>';
    }
    const statusSuggestion = draft?.suggestedStatus || 'UNKNOWN';
    const statusTone = statusSuggestion === 'SUPPORTED'
      ? 'it-badge-positive'
      : (statusSuggestion === 'CHALLENGED' || statusSuggestion === 'CHANGED' ? 'it-badge-warning' : 'it-badge-neutral');
    const ev = draft?.evidence || {};
    const classes = ['FACT', 'ESTIMATE', 'INFERENCE', 'UNKNOWN'];
    const evHtml = draft
      ? `<div class="tv-evidence-grid">${classes.map(cls => {
          const rows = Array.isArray(ev[cls]) ? ev[cls] : [];
          const body = rows.length ? rows.map(r => `<li>${this.escapeHtml(r)}</li>`).join('') : '<li class="muted">—</li>';
          return `<div class="tv-ev-col"><span class="evidence-class-${cls.toLowerCase()}">${cls}</span><ul>${body}</ul></div>`;
        }).join('')}</div>`
      : '';
    const sources = Array.isArray(draft?.sources) ? draft.sources : [];
    const srcHtml = sources.length
      ? `<div class="tv-sources-block"><span class="today-meta-label">公開查核來源</span><ul class="tv-sources-list">${sources.map(s => {
          const label = this.escapeHtml([s.source, s.title, s.date].filter(Boolean).join(' · '));
          return s.url
            ? `<li><a href="${this.escapeHtml(s.url)}" target="_blank" rel="noopener noreferrer">${label}</a></li>`
            : `<li>${label}</li>`;
        }).join('')}</ul></div>`
      : '';
    const defaultEvRef = sources.length ? (sources[0].url || sources[0].title || sources[0].source || '') : '';
    const hasLink = !!String(item.researchRef || '').trim();

    return `<div class="tv-review-panel" data-check-review-panel="1">
      <div class="tv-review-head">
        <div class="today-card-badges">
          ${draft
            ? `<span class="it-badge ${statusTone}">AI 建議：${this.escapeHtml(statusSuggestion)}</span><span class="it-badge it-badge-neutral">唯讀草稿 · 須人工確認寫入</span>`
            : '<span class="it-badge it-badge-info">手動寫入 Assessment（非買賣建議）</span>'}
        </div>
        <button type="button" data-check-dismiss-panel="1" data-check-id="${this.escapeHtml(id)}">收合</button>
      </div>
      ${err ? `<p class="tv-review-error-msg">${this.escapeHtml(err)}</p>` : ''}
      ${draft?.summary ? `<p class="tv-review-summary">${this.escapeHtml(draft.summary)}</p>` : ''}
      ${evHtml}
      ${srcHtml}
      ${draft?.recommendedNextStep ? `<p class="today-card-sub muted"><b>建議下一步：</b>${this.escapeHtml(draft.recommendedNextStep)}</p>` : ''}
      <div class="tv-inline-form">
        ${!hasLink ? '<p class="tv-link-warn">⚠️ 寫入 Assessment 前請先點上方「Link 研究卡」連結既有 Research Card。</p>' : ''}
        <div class="tv-assess-row">
          <label class="today-status-label">Assessment 判定
            <select data-assess-status-select="1">
              ${['UNKNOWN', 'SUPPORTED', 'CHALLENGED', 'CHANGED'].map(st =>
                `<option value="${st}"${st === statusSuggestion ? ' selected' : ''}>${st}</option>`
              ).join('')}
            </select>
          </label>
          <label class="mr-block-label tv-flex-1">Evidence Ref（可選，來源連結或簡述）
            <input type="text" data-assess-evidence-input="1" value="${this.escapeHtml(defaultEvRef)}" placeholder="例如：公開法說／新聞連結">
          </label>
        </div>
        <label class="mr-block-label">Assessment 紀錄（禁止 BUY/SELL/ADD/EXIT，這不是交易指令）
          <textarea data-assess-note-input="1" rows="2" placeholder="輸入你的判斷摘要…">${this.escapeHtml(draft?.suggestedNote || '')}</textarea>
        </label>
        <div class="tv-inline-actions">
          <button type="button" class="mr-btn-primary" data-check-confirm-assess="1" data-check-id="${this.escapeHtml(id)}">確認寫入 Assessment</button>
          <button type="button" class="mr-btn-secondary" data-check-dismiss-panel="1" data-check-id="${this.escapeHtml(id)}">取消</button>
        </div>
      </div>
    </div>`;
  },

  async render(container) {
    if (!container) return;
    await this.load();
    const visible = this.visibleItems();
    let listHtml = '';
    if (!visible.length) {
      listHtml = '<p class="investment-check-empty muted">目前沒有進行中的投資檢查。可從「今日值得注意的投資變化」點 🔎 幫我檢查 建立入口。</p>';
    } else {
      listHtml = visible.map(item => this.cardHtml(item)).join('');
    }
    container.innerHTML = `<div class="investment-check-list">${listHtml}</div>`;
    this.bindActions(container);
    if (typeof window !== 'undefined' && typeof window.updateTodayWorkbenchSummary === 'function') {
      window.updateTodayWorkbenchSummary();
    }
  },

  assessmentSummary(item) {
    const latest = item?.latestAssessment;
    const history = Array.isArray(item?.assessmentHistory) ? item.assessmentHistory : [];
    if (!latest && !history.length) {
      return '<span class="muted">尚無（研究後可回寫）</span>';
    }
    const status = this.escapeHtml(latest?.status || history[history.length - 1]?.status || '--');
    const note = this.escapeHtml(latest?.note || '');
    const count = history.length || (latest ? 1 : 0);
    return `<strong>${status}</strong> · ${count} 筆${note ? ' · ' + note : ''}`;
  },

  cardHtml(item) {
    const status = item.status || 'Pending';
    const statusMeta = this.STATUSES.find(row => row.id === status) || { id: status, label: status };
    const badgeTone = status === 'Pending'
      ? 'it-badge-warning'
      : (status === 'Queued' ? 'it-badge-positive' : 'it-badge-info');
    const options = this.STATUSES.map(row =>
      `<option value="${this.escapeHtml(row.id)}"${row.id === status ? ' selected' : ''}>${this.escapeHtml(row.label)}</option>`
    ).join('');
    const company = item.relatedCompany
      ? this.escapeHtml(item.relatedCompany)
      : '<span class="muted">未指定</span>';
    const researchRef = item.researchRef
      ? `<code>${this.escapeHtml(item.researchRef)}</code>`
      : '<span class="muted">未連結</span>';
    const questionText = String(item.question || '--').trim();
    const triggerText = String(item.triggerTitle || item.triggerEventRef || '').trim();
    const showTrigger = triggerText && !questionText.includes(triggerText);
    const createdDate = String(item.createdAt || '').slice(0, 10) || '--';
    const busy = !!(this._busyById && this._busyById[item.id]);
    return `<article class="investment-check-card" data-check-id="${this.escapeHtml(item.id)}">
      <div class="today-card-head">
        <div class="today-card-badges">
          <span class="it-badge ${badgeTone}">${this.escapeHtml(statusMeta.label)}</span>
          <span class="it-badge it-badge-neutral"><span class="evidence-class-unknown">UNKNOWN</span></span>
        </div>
        <span class="today-card-date it-num muted">${this.escapeHtml(createdDate)}</span>
      </div>
      <p class="investment-check-question">${this.escapeHtml(questionText)}</p>
      <div class="today-meta-grid">
        ${showTrigger ? `<div class="today-meta-item"><span class="today-meta-label">觸發事件</span><span>${this.escapeHtml(triggerText)}</span></div>` : ''}
        <div class="today-meta-item"><span class="today-meta-label">相關公司／持股</span><span>${company}</span></div>
        <div class="today-meta-item"><span class="today-meta-label">Research Card</span><span>${researchRef}</span></div>
        <div class="today-meta-item"><span class="today-meta-label">Assessment</span><span>${this.assessmentSummary(item)}</span></div>
      </div>
      <div class="investment-check-actions">
        <label class="today-status-label">狀態
          <select data-check-status="1" data-check-id="${this.escapeHtml(item.id)}">${options}</select>
        </label>
        <button type="button" class="tv-btn-ai" data-check-ai-verify="1" data-check-id="${this.escapeHtml(item.id)}"${busy ? ' disabled' : ''}>${busy ? '查證中…' : '🤖 AI 查證草稿'}</button>
        <button type="button" data-check-link="1" data-check-id="${this.escapeHtml(item.id)}">Link 研究卡</button>
        <button type="button" data-check-to-queue="1" data-check-id="${this.escapeHtml(item.id)}">進 Research Queue</button>
        <button type="button" data-check-assess="1" data-check-id="${this.escapeHtml(item.id)}">寫入 Assessment</button>
        <button type="button" data-check-close="1" data-check-id="${this.escapeHtml(item.id)}">結束</button>
      </div>
      ${this.renderReviewPanel(item)}
    </article>`;
  }
};
