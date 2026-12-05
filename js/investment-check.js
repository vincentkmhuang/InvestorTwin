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

    container.querySelectorAll('[data-check-assess]').forEach(button => {
      button.onclick = async () => {
        const id = button.getAttribute('data-check-id');
        const current = this.items.find(row => row.id === id);
        const researchRef = String(current?.researchRef || '').trim();
        if (!researchRef) {
          window.alert('請先 Link 既有 Research Card，再寫入 Assessment。');
          return;
        }
        const statusInput = window.prompt(
          'Assessment status（不是買賣建議）：\nSUPPORTED | CHALLENGED | CHANGED | UNKNOWN',
          'UNKNOWN'
        );
        if (statusInput === null) return;
        const status = String(statusInput).trim().toUpperCase();
        if (!['SUPPORTED', 'CHALLENGED', 'CHANGED', 'UNKNOWN'].includes(status)) {
          window.alert('status 必須是 SUPPORTED / CHALLENGED / CHANGED / UNKNOWN');
          return;
        }
        const note = window.prompt(
          'Assessment note（禁止 BUY/SELL/ADD/EXIT；這不是交易指令）：',
          ''
        );
        if (note === null) return;
        const evidenceRaw = window.prompt(
          'evidenceRefs（可選）：貼一筆 newsRef 或 claim 文字，可留空',
          ''
        );
        if (evidenceRaw === null) return;
        const evidenceRefs = String(evidenceRaw).trim()
          ? [{ class: 'UNKNOWN', newsRef: String(evidenceRaw).trim(), claim: null }]
          : [];
        const asOf = new Date().toISOString().slice(0, 10);
        const result = await this.post({
          action: 'addAssessment',
          id,
          assessment: {
            status,
            researchRef,
            evidenceRefs,
            note: String(note).trim(),
            asOf
          }
        });
        if (!result.ok) {
          window.alert(result.message || 'Assessment 寫入失敗');
          return;
        }
        await this.render(container);
      };
    });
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
        <button type="button" data-check-link="1" data-check-id="${this.escapeHtml(item.id)}">Link 研究卡</button>
        <button type="button" data-check-to-queue="1" data-check-id="${this.escapeHtml(item.id)}">進 Research Queue</button>
        <button type="button" data-check-assess="1" data-check-id="${this.escapeHtml(item.id)}">寫入 Assessment</button>
        <button type="button" data-check-close="1" data-check-id="${this.escapeHtml(item.id)}">結束</button>
      </div>
    </article>`;
  }
};
