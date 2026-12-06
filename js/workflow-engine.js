const WorkflowEngine = {
  queue: null,
  states: null,
  researchCache: {},

  async init() {
    const [queue, states] = await Promise.all([
      fetch('data/research-queue.json').then(r => r.json()),
      fetch('data/workflow-states.json').then(r => r.json())
    ]);
    this.queue = queue;
    this.states = states;
  },

  getQueueIds() {
    return this.queue.items.map(item => item.id);
  },

  isInQueue(id) {
    return this.queue.items.some(item => item.id === id);
  },

  addToQueue(id, source = 'Manual') {
    if (!this.isInQueue(id)) {
      this.queue.items.push({ id, addedFrom: source });
      return true;
    }
    return false;
  },

  async ensureInQueue(id, source) {
    if (this.isInQueue(id)) return false;
    try {
      const res = await fetch('/api/queue', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id, addedFrom: source })
      });
      if (res.ok) {
        const data = await res.json();
        this.queue.items = data.items;
        return data.added;
      }
    } catch (_) {}
    return this.addToQueue(id, source);
  },

  resolveResearchId(id) {
    const briefItem = DataEngine.morningBrief?.items?.find(item => item.id === id);
    if (briefItem?.cardRef) return briefItem.cardRef;

    const thesisCard = DataEngine.investmentThesis?.cards?.[id];
    if (thesisCard?.cardRef) return thesisCard.cardRef;

    return id.toLowerCase().replace(/\s+/g, '-');
  },

  resolveTitle(id) {
    const briefItem = DataEngine.morningBrief?.items?.find(item =>
      item.id === id || item.cardRef === id
    );
    if (briefItem) return briefItem.title;

    const radarItem = DataEngine.opportunityRadar?.items?.find(item => item.id === id);
    if (radarItem) return radarItem.name;

    const thesisCard = DataEngine.investmentThesis?.cards?.[id];
    if (thesisCard) return thesisCard.title;

    return id;
  },

  resolveSummary(id) {
    const briefItem = DataEngine.morningBrief?.items?.find(item =>
      item.id === id || item.cardRef === id
    );
    if (briefItem?.summary) return briefItem.summary;

    const thesisCard = DataEngine.investmentThesis?.cards?.[id];
    if (thesisCard?.related && thesisCard.related !== '--') {
      return `相關：${thesisCard.related}`;
    }
    return '';
  },

  resolveInvestmentThesis(id) {
    const thesisCard = DataEngine.investmentThesis?.cards?.[id];
    if (thesisCard?.investmentThesis) return thesisCard.investmentThesis;
    if (thesisCard?.related && thesisCard.related !== '--') {
      return `追蹤 ${thesisCard.related} 相關標的與供應鏈動態。`;
    }
    return '';
  },

  resolveQuestions(id) {
    const briefItem = DataEngine.morningBrief?.items?.find(item =>
      item.id === id || item.cardRef === id
    );
    if (briefItem?.summary?.includes('？') || briefItem?.summary?.includes('?')) {
      return [briefItem.summary];
    }
    return [];
  },

  resolveReason(id) {
    const queueItem = this.queue?.items?.find(item => item.id === id);
    if (queueItem?.addedFrom) return queueItem.addedFrom;

    const thesisCard = DataEngine.investmentThesis?.cards?.[id];
    if (thesisCard?.source) return thesisCard.source;

    return 'Unknown';
  },

  resolveRelated(id) {
    const thesisCard = DataEngine.investmentThesis?.cards?.[id];
    if (!thesisCard?.related || thesisCard.related === '--') return [];
    return String(thesisCard.related).split(/[、,]/).map(s => s.trim()).filter(Boolean);
  },

  normalizeCard(card) {
    if (!card) return card;

    if (card.reason == null || card.reason === '') {
      card.reason = card.source || 'Unknown';
    }

    if (!Array.isArray(card.tags)) {
      card.tags = [];
    }

    if (card.related == null) {
      card.related = [];
    } else if (!Array.isArray(card.related)) {
      const legacy = String(card.related).trim();
      card.related = (!legacy || legacy === '--')
        ? []
        : legacy.split(/[、,]/).map(s => s.trim()).filter(Boolean);
    }

    if (card.researchConclusionHistory == null) {
      card.researchConclusionHistory = [];
    } else if (!Array.isArray(card.researchConclusionHistory)) {
      card.researchConclusionHistory = [card.researchConclusionHistory];
    }

    return card;
  },

  createDefaultResearch(id) {
    const card = this.normalizeCard({
      id,
      title: this.resolveTitle(id),
      summary: this.resolveSummary(id),
      investmentThesis: this.resolveInvestmentThesis(id),
      questions: this.resolveQuestions(id),
      reason: this.resolveReason(id),
      tags: [],
      related: this.resolveRelated(id),
      status: 'researching',
      updated: new Date().toISOString().slice(0, 10)
    });
    return { id, card, timeline: [], sources: [], notes: [] };
  },

  async persistResearch(id, bundle) {
    try {
      const res = await fetch(`/api/research/${encodeURIComponent(id)}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ card: bundle.card })
      });
      return res.ok && (await res.json()).created;
    } catch (_) {
      return false;
    }
  },

  async appendResearchNote(id, text, question) {
    const appendNote = (text || '').trim();
    if (!appendNote) return { ok: false, error: 'invalid_payload' };

    const payload = { appendNote };
    const q = (question || '').trim();
    if (q) payload.question = q;

    try {
      const res = await fetch(`/api/research/${encodeURIComponent(id)}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        return { ok: false, error: data.error || 'persistence_failure', message: data.message };
      }
      delete this.researchCache[id];
      return { ok: true, updated: data.updated === true, id: data.id || id };
    } catch (_) {
      return { ok: false, error: 'persistence_failure' };
    }
  },

  async saveResearchConclusion(id, conclusion, status, asOf, reason) {
    const text = (conclusion || '').trim();
    if (!text) return { ok: false, message: 'Research Conclusion is empty' };
    const payload = {
      researchConclusion: {
        conclusion: text,
        status: (status || 'uncertain').trim() || 'uncertain',
        asOf: (asOf || '').trim() || new Date().toISOString().slice(0, 10)
      }
    };
    const reasonText = (reason || '').trim();
    if (reasonText) payload.researchConclusion.reason = reasonText;
    const confirmed = window.confirm(
      `確定保存 Research Conclusion？\n按「確定」後才會寫入 Research Card。\n不會修改 Thesis.status、Decision 或 Position Playbook。`
    );
    if (!confirmed) return { ok: false, cancelled: true, message: '已取消，未保存' };
    try {
      const res = await fetch(`/api/research/${encodeURIComponent(id)}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        return { ok: false, error: data.error || 'persistence_failure', message: data.message };
      }
      delete this.researchCache[id];
      return { ok: true, updated: data.updated === true, id: data.id || id, asOf: data.asOf };
    } catch (_) {
      return { ok: false, error: 'persistence_failure', message: 'Failed to save Research Conclusion' };
    }
  },

  parseJsonArray(data, key) {
    if (Array.isArray(data)) return data;
    if (data && Array.isArray(data[key])) return data[key];
    return [];
  },

  async loadResearch(id) {
    if (this.researchCache[id]) return this.researchCache[id];

    const base = `research/${id}`;
    let card = null;
    let timeline = [];
    let sources = [];
    let notes = [];

    try {
      const cardRes = await fetch(`${base}/card.json`);
      if (cardRes.ok) card = await cardRes.json();
    } catch (_) {}

    if (card) {
      card = this.normalizeCard(card);
      const [timelineData, sourcesData, notesData] = await Promise.all([
        fetch(`${base}/timeline.json`).then(r => r.ok ? r.json() : null).catch(() => null),
        fetch(`${base}/sources.json`).then(r => r.ok ? r.json() : null).catch(() => null),
        fetch(`${base}/notes.json`).then(r => r.ok ? r.json() : null).catch(() => null)
      ]);
      timeline = this.parseJsonArray(timelineData, 'timeline');
      sources = this.parseJsonArray(sourcesData, 'sources');
      notes = this.parseJsonArray(notesData, 'notes');
    } else {
      const bundle = this.createDefaultResearch(id);
      await this.persistResearch(id, bundle);
      this.researchCache[id] = bundle;
      return bundle;
    }

    const bundle = { id, card, timeline, sources, notes };
    this.researchCache[id] = bundle;
    return bundle;
  },

  async listTheses() {
    try {
      const res = await fetch('/api/theses');
      if (!res.ok) return [];
      const data = await res.json();
      return Array.isArray(data.items) ? data.items : [];
    } catch (_) {
      return [];
    }
  },

  async loadThesis(thesisId) {
    const id = String(thesisId || '').trim();
    if (!id) return null;
    try {
      const res = await fetch(`data/theses/${encodeURIComponent(id)}.json?t=${Date.now()}`);
      if (!res.ok) return null;
      const thesis = await res.json();
      if (!thesis || thesis.thesisId !== id) return null;
      return thesis;
    } catch (_) {
      return null;
    }
  },

  integrityGateView(card, sources, thesis) {
    const missing = [];
    const conclusion = card?.researchConclusion?.conclusion;
    if (!String(conclusion || '').trim()) missing.push('Research Conclusion');
    if (!Array.isArray(sources) || sources.length === 0) missing.push('Sources');
    const thesisId = String(card?.thesisId || '').trim();
    if (!thesisId) missing.push('Thesis link');
    else if (!thesis || thesis.thesisId !== thesisId) missing.push('Thesis file');
    const ready = missing.length === 0;
    return {
      ready,
      label: ready ? 'Ready for Thesis Review' : 'Not ready for Thesis Review',
      missing
    };
  },

  renderResearchConclusionHistory(history) {
    const list = Array.isArray(history) ? history : [];
    if (!list.length) return '';
    let reCount = 0;
    const items = list.map(entry => {
      const type = entry?.type === 're-research' ? 're-research' : 'initial';
      let label = 'Initial Research';
      if (type === 're-research') {
        reCount += 1;
        label = `Re-research #${reCount}`;
      }
      const reason = entry?.reason
        ? `<br>Reason: ${this.escapeHtml(entry.reason)}`
        : '';
      return `<li data-history-type="${type}"><b>${this.escapeHtml(label)}</b> · ${this.escapeHtml(entry.asOf || '--')}${reason}<br>${this.escapeHtml(entry.conclusion || '--')}</li>`;
    });
    return `<ul data-research-history>${items.join('')}</ul>`;
  },

  // Sprint 007: surface Sprint 006 candidateLinks[] on the existing Card.
  // Display only — does not modify Conclusion / Thesis / Decision.
  renderLinkedResearchCandidates(links) {
    const list = Array.isArray(links) ? links : [];
    if (!list.length) return '';
    let html = '<div data-linked-research-candidates="1">';
    html += '<p><b>Linked Research Candidates</b></p>';
    html += '<p>已連結的研究候選（研究問題為主，不是新聞標題）</p>';
    for (const link of list) {
      const impact = link?.impact || {};
      const impactLabel = [impact.direction, impact.strength].filter(Boolean).join(' / ') || '--';
      const refs = Array.isArray(link?.evidenceRefs) ? link.evidenceRefs : [];
      const seen = new Set();
      const evidenceItems = [];
      for (const ref of refs) {
        const source = String(ref?.source || '').trim();
        const newsRef = String(ref?.newsRef || '').trim();
        const klass = String(ref?.class || '').trim();
        const key = `${source}|${newsRef}|${klass}`;
        if (!source && !newsRef) continue;
        if (seen.has(key)) continue;
        seen.add(key);
        evidenceItems.push(
          `<li data-candidate-news-ref="${this.escapeHtml(newsRef)}" data-candidate-source="${this.escapeHtml(source)}">` +
          `${this.escapeHtml(source || '--')}` +
          (newsRef ? ` <span class="muted">(${this.escapeHtml(newsRef)})</span>` : '') +
          (klass ? ` · ${this.escapeHtml(klass)}` : '') +
          `</li>`
        );
      }
      html += `<article class="linked-candidate-card" data-candidate-event-ref="${this.escapeHtml(link?.eventRef || '')}">`;
      if (link?.status) {
        html += `<p><b>Status:</b> ${this.escapeHtml(link.status)}</p>`;
      }
      html += `<p><b>Research Question:</b> ${this.escapeHtml(link?.researchQuestion || '--')}</p>`;
      html += `<p><b>eventRef:</b> <code data-candidate-event-ref-text>${this.escapeHtml(link?.eventRef || '--')}</code></p>`;
      html += `<p><b>Importance:</b> ${this.escapeHtml(link?.importance ?? '--')}</p>`;
      html += `<p><b>Relevance:</b> ${this.escapeHtml(link?.relevance || '--')}</p>`;
      html += `<p><b>Impact:</b> ${this.escapeHtml(impactLabel)}` +
        (impact.target ? ` · ${this.escapeHtml(impact.target)}` : '') +
        `</p>`;
      html += '<p><b>Evidence / Sources:</b></p>';
      html += evidenceItems.length
        ? `<ul data-candidate-evidence-refs>${evidenceItems.join('')}</ul>`
        : '<p>--</p>';
      if (link?.linkedAt) {
        html += `<p><b>linkedAt:</b> ${this.escapeHtml(link.linkedAt)}</p>`;
      }
      html += '</article>';
    }
    html += '</div>';
    return html;
  },

  renderIntegrityGate(gate) {
    const state = gate.ready ? 'ready' : 'blocked';
    const badgeClass = gate.ready ? 'it-badge-positive' : 'it-badge-warning';
    let html = `<div class="rc-kpi-tile" data-integrity-gate="${state}">`;
    html += `<span class="rc-kpi-label">Integrity Gate</span>`;
    html += `<span class="rc-kpi-value"><span class="it-badge ${badgeClass}" data-integrity-label>${this.escapeHtml(gate.label)}</span></span>`;
    if (!gate.ready && gate.missing.length) {
      html += `<span class="rc-kpi-sub">Missing: ${this.escapeHtml(gate.missing.join(', '))}</span>`;
    } else {
      html += `<span class="rc-kpi-sub">結論、來源與 Thesis 完整</span>`;
    }
    html += '</div>';
    return html;
  },

  renderTraceChain(thesis, linkedCases) {
    const thesisLine = thesis
      ? `${thesis.title || thesis.thesisId} (${thesis.thesisId})`
      : '尚未連結';
    const caseLine = linkedCases.length
      ? linkedCases.map(item => item.title || item.id).join('、')
      : '尚未建立';
    const decisionLine = linkedCases.some(item => this.isPersistedDecision(item.decision))
      ? linkedCases
        .filter(item => this.isPersistedDecision(item.decision))
        .map(item => `${item.id}: ${this.decisionJudgment(item.decision)}`)
        .join('、')
      : '尚未建立（需在 Case 上手動建立）';
    return `<div class="rc-trace-wrap">
      <div class="today-meta-label">Research → Thesis → Case → Decision</div>
      <div class="rc-trace-chain">
        <div class="rc-trace-node" data-trace="research-conclusion"><span class="rc-trace-step">1. Research</span><span>Research Conclusion</span></div>
        <span class="rc-trace-arrow" aria-hidden="true">→</span>
        <div class="rc-trace-node" data-trace="thesis"><span class="rc-trace-step">2. Thesis</span><span>${this.escapeHtml(thesisLine)}</span></div>
        <span class="rc-trace-arrow" aria-hidden="true">→</span>
        <div class="rc-trace-node" data-trace="case"><span class="rc-trace-step">3. Case</span><span>${this.escapeHtml(caseLine)}</span></div>
        <span class="rc-trace-arrow" aria-hidden="true">→</span>
        <div class="rc-trace-node" data-trace="decision"><span class="rc-trace-step">4. Decision</span><span>${this.escapeHtml(decisionLine)}</span></div>
      </div>
    </div>`;
  },

  renderEvidenceItems(items, emptyLabel) {
    const list = Array.isArray(items) ? items : [];
    if (!list.length) return `<p>${this.escapeHtml(emptyLabel || '--')}</p>`;
    return `<ul>${list.map(item => `<li>${this.escapeHtml(item)}</li>`).join('')}</ul>`;
  },

  researchCardEvidenceLines(side, thesis, linkedCases, researchId) {
    const lines = [];
    const thesisKey = side === 'counter' ? 'contradictingEvidence' : 'supportingEvidence';
    const caseKey = side === 'counter' ? 'counterEvidence' : 'supportingEvidence';
    for (const ref of (Array.isArray(thesis?.[thesisKey]) ? thesis[thesisKey] : [])) {
      if (ref?.instrument) lines.push(`Thesis ${ref.instrument}`);
    }
    for (const caseObj of linkedCases) {
      const nested = Array.isArray(caseObj?.thesis?.[caseKey]) ? caseObj.thesis[caseKey] : [];
      for (const item of nested) {
        if (item?.researchId && item.researchId !== researchId) continue;
        if (item?.text) lines.push(item.text);
      }
    }
    return lines;
  },

  researchIntakeInstruments(thesis) {
    const ids = [];
    for (const key of ['supportingEvidence', 'contradictingEvidence']) {
      for (const ref of (Array.isArray(thesis?.[key]) ? thesis[key] : [])) {
        const instrument = String(ref?.instrument || '').trim();
        if (instrument && !ids.includes(instrument)) ids.push(instrument);
      }
    }
    return ids;
  },

  async loadLatestEvidence() {
    const emptyRecheck = { runId: null, items: [] };
    try {
      const res = await fetch('/api/evidence');
      if (!res.ok) return { writesBrief: false, items: [], recheck: emptyRecheck };
      const data = await res.json();
      return {
        writesBrief: data && data.writesBrief === true,
        items: Array.isArray(data?.items) ? data.items : [],
        recheck: {
          runId: data?.recheck?.runId || null,
          items: Array.isArray(data?.recheck?.items) ? data.recheck.items : []
        }
      };
    } catch (_) {
      return { writesBrief: false, items: [], recheck: emptyRecheck };
    }
  },

  researchRecheckItems(researchId, recheck) {
    const id = String(researchId || '').trim();
    const items = Array.isArray(recheck?.items) ? recheck.items : [];
    if (!id) return [];
    return items.filter(item =>
      item &&
      String(item.researchId || '').trim() === id &&
      item.needsReview === true
    );
  },

  renderEvidenceRecheck(items) {
    const list = Array.isArray(items) ? items.filter(item => item && item.needsReview === true) : [];
    if (!list.length) return '';
    let html = '<div data-evidence-recheck="1">';
    html += '<p><b>Evidence Recheck</b></p>';
    html += '<ul>' + list.map(item => {
      const impact = this.escapeHtml(item.conclusionImpact || 'UNKNOWN');
      const instrument = this.escapeHtml(item.instrument || '--');
      const asOf = this.escapeHtml(item.evidenceAsOf || '--');
      return `<li data-needs-review="true">` +
        `<p>Needs Review</p>` +
        `<p>Evidence As Of: ${asOf}</p>` +
        `<p>Instrument: ${instrument}</p>` +
        `<p>conclusionImpact: ${impact}</p>` +
        `</li>`;
    }).join('') + '</ul></div>';
    return html;
  },

  renderResearchIntakeEvidence(matched, writesBrief) {
    let html = '<p data-evidence-intake="1"><b>Evidence Intake</b></p>';
    html += '<p>Evidence is not Morning Brief.</p>';
    if (writesBrief === true) {
      html += '<p>Evidence API must not write Morning Brief.</p>';
    }
    if (!matched.length) return html + '<p>--</p>';
    html += '<ul>' + matched.map(item => {
      const instrument = this.escapeHtml(item.instrument || '--');
      const asOf = this.escapeHtml(item.asOf || '--');
      const status = this.escapeHtml(item.status || '--');
      const path = this.escapeHtml(item.path || '--');
      return `<li data-evidence-instrument="${instrument}">${instrument} · asOf ${asOf} · ${status} · ${path}</li>`;
    }).join('') + '</ul>';
    return html;
  },

  async linkResearchThesis(researchId, thesisId) {
    const id = String(thesisId || '').trim();
    if (!id) return { ok: false, message: 'Select a Thesis' };
    const confirmed = window.confirm(
      `確定連結 Thesis ${id}？\n按「確定」後才會寫入 Research Card。\n不會修改 Thesis.status、Decision 或 Position Playbook。`
    );
    if (!confirmed) return { ok: false, cancelled: true, message: '已取消，未寫入 Thesis' };
    try {
      const res = await fetch(`/api/research/${encodeURIComponent(researchId)}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ thesisId: id })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) return { ok: false, message: data.message || 'Failed to link Thesis' };
      delete this.researchCache[researchId];
      return { ok: true, thesisId: data.thesisId || id };
    } catch (_) {
      return { ok: false, message: 'Failed to link Thesis' };
    }
  },

  async createThesisFromResearch(researchId, thesisId, title, thesisText) {
    const id = String(thesisId || '').trim();
    const heading = String(title || '').trim();
    const text = String(thesisText || '').trim();
    if (!id || !heading || !text) {
      return { ok: false, message: 'thesisId, title, and thesis are required' };
    }
    const confirmed = window.confirm(
      `確定建立 Thesis ${id}？\n按「確定」後才會寫入 data/theses。\nstatus 會是 under_review，系統不會自動改成 confirmed。`
    );
    if (!confirmed) return { ok: false, cancelled: true, message: '已取消，未建立 Thesis' };
    try {
      const res = await fetch('/api/theses', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          thesisId: id,
          title: heading,
          thesis: text,
          researchId
        })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) return { ok: false, message: data.message || 'Failed to create Thesis' };
      delete this.researchCache[researchId];
      return { ok: true, thesisId: data.thesisId || id, status: data.status };
    } catch (_) {
      return { ok: false, message: 'Failed to create Thesis' };
    }
  },

  async persistCaseThesisId(caseId, thesisId) {
    const id = String(thesisId || '').trim();
    if (!id) return { ok: false, message: 'Select a Thesis' };
    const confirmed = window.confirm(
      `確定將 Case 連結到 Thesis ${id}？\n按「確定」後才會寫入 Investment Case。\n不會覆寫 Case working notes，也不會修改 Decision 或 Position Playbook。`
    );
    if (!confirmed) return { ok: false, cancelled: true, message: '已取消，未連結 Thesis' };
    try {
      const res = await fetch('/api/cases', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: caseId, thesisId: id })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) return { ok: false, message: data.message || 'Failed to link Thesis' };
      await DataEngine.loadInvestmentCases();
      return { ok: true, thesisId: data.thesisId || id };
    } catch (_) {
      return { ok: false, message: 'Failed to link Thesis' };
    }
  },

  nextStatus(current) {
    return this.states?.transitions?.[current] ?? null;
  },

  statusBadgeTone(status) {
    const s = String(status || '').trim().toLowerCase();
    if (s === 'supported' || s === 'active' || s === 'confirmed' || s === 'verified') return 'it-badge-positive';
    if (s === 'challenged' || s === 'invalidated' || s === 'rejected') return 'it-badge-danger';
    if (s === 'uncertain' || s === 'under_review' || s === 'pending') return 'it-badge-warning';
    return 'it-badge-neutral';
  },

  renderStructuredConclusion(conclusionText) {
    const raw = String(conclusionText || '').trim();
    if (!raw) return '<p class="muted" data-current-conclusion>--</p>';
    // Detect structured Q1 / Q2 / Q3 / Q4 blocks to render scannable rows while preserving full text inside [data-current-conclusion]
    const parts = raw.split(/(?=(?:^|[。；\s])Q\d+[^\n：:]{0,28}[：:])/).map(s => s.trim()).filter(Boolean);
    if (parts.length >= 2) {
      const itemsHtml = parts.map(seg => {
        const clean = seg.replace(/^[。；\s]+/, '');
        const m = clean.match(/^(Q\d+[^：:]{0,28})[：:]\s*([\s\S]+)$/);
        if (m) {
          const head = m[1].trim();
          const body = m[2].trim();
          const tone = /supported|verified|expanding/i.test(head)
            ? 'it-badge-positive'
            : (/challenged|invalidated/i.test(head) ? 'it-badge-danger' : 'it-badge-warning');
          return `<div class="rc-q-row"><span class="it-badge ${tone} rc-q-badge">${this.escapeHtml(head)}</span><span class="rc-q-body">${this.escapeHtml(body)}</span></div>`;
        }
        return `<div class="rc-q-row"><span class="rc-q-body">${this.escapeHtml(clean)}</span></div>`;
      }).join('');
      return `<div class="rc-conclusion-structured" data-current-conclusion>${itemsHtml}</div>`;
    }
    return `<p class="rc-conclusion-text" data-current-conclusion>${this.escapeHtml(raw)}</p>`;
  },

  renderScannableNotes(notes) {
    const list = Array.isArray(notes) ? notes : [];
    if (!list.length) return '<p class="muted">尚無研究筆記。</p>';
    return `<div class="rc-notes-list">${list.map(entry => {
      const date = this.escapeHtml(entry?.date || '--');
      const rawText = String(entry?.text || '').trim();
      let topic = '';
      let body = rawText;
      const bracketMatch = rawText.match(/^\[([^\]]{2,48})\]\s*([\s\S]*)$/);
      const colonMatch = !bracketMatch ? rawText.match(/^([^\n：:]{2,36})[：:]\s*([\s\S]*)$/) : null;
      if (bracketMatch) {
        topic = bracketMatch[1].trim();
        body = bracketMatch[2].trim() || rawText;
      } else if (colonMatch) {
        topic = colonMatch[1].trim();
        body = colonMatch[2].trim() || rawText;
      }
      const isLong = body.length > 160;
      const preview = isLong ? body.slice(0, 155).trim() + '…' : body;
      const topicTone = /CHALLENGED|INVALIDATED/i.test(topic)
        ? 'it-badge-danger'
        : (/SUPPORTED|PASS/i.test(topic) ? 'it-badge-positive' : 'it-badge-info');
      return `<article class="rc-note-card">
        <div class="rc-note-head">
          ${topic ? `<span class="it-badge ${topicTone}">${this.escapeHtml(topic)}</span>` : '<span class="it-badge it-badge-neutral">研究筆記</span>'}
          <span class="rc-note-date it-num muted">${date}</span>
        </div>
        ${isLong
          ? `<p class="rc-note-preview">${this.escapeHtml(preview)}</p>
             <details class="rc-note-expand"><summary>展開完整筆記（${body.length} 字）</summary><p class="rc-note-full">${this.escapeHtml(body)}</p></details>`
          : `<p class="rc-note-full">${this.escapeHtml(body)}</p>`}
      </article>`;
    }).join('')}</div>`;
  },

  async renderResearch(bundle, container) {
    if (!bundle?.card) {
      container.innerHTML = '找不到研究卡';
      return;
    }

    const { card, timeline, sources, notes } = bundle;
    const questions = Array.isArray(card.questions) ? card.questions : [];
    const tags = Array.isArray(card.tags) ? card.tags : [];
    const related = await KnowledgeEngine.getResolvedRelated(card.id);
    const linkedCases = DataEngine.findCasesByResearchId(card.id);
    const thesisId = String(card.thesisId || '').trim();
    const layerThesis = thesisId ? await this.loadThesis(thesisId) : null;
    const theses = await this.listTheses();
    const thesisCases = thesisId
      ? DataEngine.findCasesByThesisId(thesisId)
      : [];
    const chainCases = thesisCases.length ? thesisCases : linkedCases;
    const gate = this.integrityGateView(card, sources, layerThesis);
    const supportingLines = this.researchCardEvidenceLines('supporting', layerThesis, linkedCases, card.id);
    const counterLines = this.researchCardEvidenceLines('counter', layerThesis, linkedCases, card.id);
    const evidenceLatest = await this.loadLatestEvidence();
    const intakeWanted = this.researchIntakeInstruments(layerThesis);
    const intakeMatched = (evidenceLatest.items || []).filter(item =>
      intakeWanted.includes(String(item.instrument || '').trim())
    );
    const researchConclusion = card.researchConclusion;
    const conclStatus = researchConclusion?.status || '';
    const conclAsOf = researchConclusion?.asOf || '--';
    const historyList = Array.isArray(card.researchConclusionHistory)
      ? card.researchConclusionHistory
      : [];
    const recheckItems = this.researchRecheckItems(card.id, evidenceLatest.recheck);
    const rawCardStatus = String(card.status || 'researching').trim();
    const displayCardStatus = rawCardStatus === 'researching' ? '研究中' : rawCardStatus;

    let html = '<div class="rc-dossier">';

    // 1. Unified Header: Title, Meta, Tickers, Status & Industry Tags
    html += '<header class="rc-detail-header">';
    html += `<div class="rc-detail-title-row"><h3>${this.escapeHtml(card.title || card.id)}</h3>`;
    html += `<div class="rc-detail-meta it-num muted">ID: <code>${this.escapeHtml(card.id)}</code> · 來源：${this.escapeHtml(card.reason || 'Unknown')} · 更新：${this.escapeHtml(card.updated || '--')}</div></div>`;
    html += '<div class="rc-tag-strip">';
    linkedCases.forEach(item => {
      const tk = String(item?.company?.ticker || '').trim();
      const nm = String(item?.company?.name || '').trim();
      if (tk || nm) {
        html += `<button type="button" class="it-badge rc-badge-ticker rc-ticker-btn it-num" data-open-case-id="${this.escapeHtml(item.id)}">${this.escapeHtml([tk, nm].filter(Boolean).join(' '))} →</button>`;
      }
    });
    html += `<span class="it-badge it-badge-neutral">狀態：${this.escapeHtml(displayCardStatus)}</span>`;
    if (conclStatus) {
      html += `<span class="it-badge ${this.statusBadgeTone(conclStatus)}">結論：${this.escapeHtml(conclStatus)}</span>`;
    }
    tags.forEach(tag => {
      html += `<span class="rc-tag-pill">${this.escapeHtml(tag)}</span>`;
    });
    html += '</div></header>';

    // 2. Key Indicators Strip (4 Scannable Metric Tiles)
    html += '<div class="rc-kpi-strip">';
    html += `<div class="rc-kpi-tile">
      <span class="rc-kpi-label">研究結論狀態</span>
      <span class="rc-kpi-value"><span class="it-badge ${this.statusBadgeTone(conclStatus)}">${this.escapeHtml(conclStatus || '尚無結論')}</span></span>
      <span class="rc-kpi-sub it-num">As of ${this.escapeHtml(conclAsOf)}</span>
    </div>`;
    html += this.renderIntegrityGate(gate);
    html += `<div class="rc-kpi-tile">
      <span class="rc-kpi-label">連結 Thesis</span>
      <span class="rc-kpi-value">${layerThesis
        ? `<span class="it-badge ${this.statusBadgeTone(layerThesis.status)}">${this.escapeHtml(layerThesis.status || 'linked')}</span>`
        : '<span class="it-badge it-badge-neutral">尚未連結</span>'}</span>
      <span class="rc-kpi-sub">${layerThesis ? this.escapeHtml(layerThesis.thesisId) : '可在下方連結或建立'}</span>
    </div>`;
    html += `<div class="rc-kpi-tile">
      <span class="rc-kpi-label">研究資產統計</span>
      <span class="rc-kpi-value it-num">${sources.length} 來源 · ${notes.length} 筆記</span>
      <span class="rc-kpi-sub it-num">${questions.length} 問題 · ${linkedCases.length} 投資個案</span>
    </div>`;
    html += '</div>';

    // 3. Core Thesis Summary & Research Conclusion
    html += '<section class="rc-core-section">';
    html += '<div class="rc-two-col">';
    html += `<div class="rc-subcard">
      <div class="today-meta-label">核心摘要（Summary）</div>
      <p class="rc-core-text">${this.escapeHtml(card.summary || card.investmentThesis || '--')}</p>
    </div>`;
    html += `<div class="rc-subcard">
      <div class="today-meta-label">投資假設方向（Investment Thesis）</div>
      <p class="rc-core-text">${this.escapeHtml(card.investmentThesis || '--')}</p>
    </div>`;
    html += '</div>';

    html += '<div class="rc-conclusion-box">';
    html += `<div class="rc-conclusion-head">
      <span class="today-meta-label">Current Research Conclusion</span>
      <span class="it-num muted rc-conclusion-meta">${researchConclusion && typeof researchConclusion === 'object'
        ? `Status: ${this.escapeHtml(conclStatus || '--')} · As of: ${this.escapeHtml(conclAsOf)}`
        : '尚無研究結論'}</span>
    </div>`;
    html += (researchConclusion && typeof researchConclusion === 'object')
      ? this.renderStructuredConclusion(researchConclusion.conclusion)
      : '<p class="muted" data-current-conclusion>--</p>';
    html += '</div>';

    if (researchConclusion && typeof researchConclusion === 'object') {
      html += '<div class="rc-two-col">';
      html += `<div class="rc-subcard rc-evidence-support">
        <div class="today-meta-label">Supporting Evidence（支持證據）</div>
        ${this.renderEvidenceItems(supportingLines, '尚無對應支持證據')}
      </div>`;
      html += `<div class="rc-subcard rc-evidence-counter">
        <div class="today-meta-label">Counter Evidence（反方證據）</div>
        ${this.renderEvidenceItems(counterLines, '尚無對應反方證據')}
      </div>`;
      html += '</div>';

      // Thesis Link & Trace Chain
      html += '<div class="rc-subcard rc-thesis-panel">';
      html += '<div class="today-meta-label">Thesis Layer</div>';
      if (layerThesis) {
        html += `<div class="rc-thesis-head">
          <strong data-thesis-id="${this.escapeHtml(layerThesis.thesisId)}">${this.escapeHtml(layerThesis.title || layerThesis.thesisId)}</strong>
          <span class="it-badge ${this.statusBadgeTone(layerThesis.status)}">Status: ${this.escapeHtml(layerThesis.status || '--')}</span>
        </div>`;
        html += `<p class="rc-core-text">${this.escapeHtml(layerThesis.thesis || '--')}</p>`;
        html += `<p class="muted rc-small-meta">Source: <code>data/theses/${this.escapeHtml(layerThesis.thesisId)}.json</code></p>`;
      } else {
        html += '<p class="muted" data-thesis-id="">尚未連結 Thesis</p>';
        html += '<div class="rc-inline-actions">';
        html += '<select data-existing-thesis><option value="">選擇既有 Thesis</option>';
        html += theses.map(item =>
          `<option value="${this.escapeHtml(item.thesisId)}">${this.escapeHtml(item.title || item.thesisId)}</option>`
        ).join('');
        html += '</select>';
        html += '<button type="button" class="mr-btn-secondary" data-link-thesis>連結既有 Thesis</button>';
        html += '<button type="button" class="mr-btn-primary" data-create-thesis>建立 Thesis</button>';
        html += '</div>';
      }
      html += this.renderTraceChain(layerThesis, chainCases);
      if (linkedCases.length) {
        html += `<div class="rc-case-evidence-bar">
          <span class="muted">加入 Investment Case 證據（${linkedCases.map(item => this.escapeHtml(item.title || item.id)).join('、')}）：</span>
          <button type="button" class="mr-btn-secondary" data-case-evidence="supporting">支持投資假設</button>
          <button type="button" class="mr-btn-secondary" data-case-evidence="counter">反對投資假設</button>
        </div>`;
      }
      html += '</div>';
    }
    html += '</section>';

    // Evidence Recheck alert (surface immediately if needs review)
    if (recheckItems.length) {
      html += `<div class="rc-recheck-banner">${this.renderEvidenceRecheck(recheckItems)}</div>`;
    }

    // 4. Scannable Research Questions & Notes (Open by default, individually compact)
    html += `<details class="rc-drawer" open>
      <summary class="rc-drawer-summary"><span>核心研究問題（Questions）</span><span class="it-badge it-badge-neutral it-num">${questions.length}</span></summary>
      <div class="rc-drawer-body">
        ${questions.length
          ? `<ol class="rc-questions-list">${questions.map(q => `<li>${this.escapeHtml(q)}</li>`).join('')}</ol>`
          : '<p class="muted">尚無待研究問題。</p>'}
      </div>
    </details>`;

    html += `<details class="rc-drawer" open>
      <summary class="rc-drawer-summary"><span>研究筆記（Notes · 可展開完整內容）</span><span class="it-badge it-badge-info it-num">${notes.length}</span></summary>
      <div class="rc-drawer-body">
        ${this.renderScannableNotes(notes)}
      </div>
    </details>`;

    // 5. Secondary Drawers (Collapsed by default to keep cards concise)
    html += `<details class="rc-drawer"${sources.length <= 4 && timeline.length <= 4 ? '' : ''}>
      <summary class="rc-drawer-summary"><span>資料來源與時間軸（Sources & Timeline）</span><span class="it-badge it-badge-neutral it-num">${sources.length} 來源 · ${timeline.length} 事件</span></summary>
      <div class="rc-drawer-body rc-two-col">
        <div class="rc-subcard">
          <div class="today-meta-label">Sources</div>
          ${sources.length
            ? `<ul class="rc-compact-list">${sources.map(entry => {
                const title = this.escapeHtml(entry?.title || '--');
                const url = String(entry?.url || '').trim();
                return url
                  ? `<li><a href="${this.escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${title}</a></li>`
                  : `<li>${title}</li>`;
              }).join('')}</ul>`
            : '<p class="muted">--</p>'}
        </div>
        <div class="rc-subcard">
          <div class="today-meta-label">Timeline</div>
          ${timeline.length
            ? `<ul class="rc-compact-list it-num">${timeline.map(entry =>
                `<li><strong>${this.escapeHtml(entry?.date || '--')}</strong> — ${this.escapeHtml(entry?.event || '--')}</li>`
              ).join('')}</ul>`
            : '<p class="muted">--</p>'}
        </div>
      </div>
    </details>`;

    if (related.length || (Array.isArray(card.candidateLinks) && card.candidateLinks.length)) {
      html += `<details class="rc-drawer">
        <summary class="rc-drawer-summary"><span>相關研究與連結候選（Related & Candidates）</span><span class="it-badge it-badge-neutral it-num">${related.length} 相關</span></summary>
        <div class="rc-drawer-body">
          <div class="today-meta-label">Related Research</div>
          ${related.length
            ? `<ul class="rc-related-pills">${related.map(relatedId => {
                const label = this.cardTitle(relatedId);
                return `<li class="rc-related-pill" data-related-id="${this.escapeHtml(relatedId)}">${this.escapeHtml(label)} →</li>`;
              }).join('')}</ul>`
            : '<p class="muted">--</p>'}
          ${this.renderLinkedResearchCandidates(card.candidateLinks)}
        </div>
      </details>`;
    }

    if (historyList.length) {
      html += `<details class="rc-drawer">
        <summary class="rc-drawer-summary"><span>研究結論歷史（Research History）</span><span class="it-badge it-badge-neutral it-num">${historyList.length}</span></summary>
        <div class="rc-drawer-body">${this.renderResearchConclusionHistory(historyList)}</div>
      </details>`;
    }

    html += `<details class="rc-drawer">
      <summary class="rc-drawer-summary"><span>Evidence Intake（市場證據匯入）</span><span class="it-badge it-badge-neutral it-num">${intakeMatched.length}</span></summary>
      <div class="rc-drawer-body">${this.renderResearchIntakeEvidence(intakeMatched, evidenceLatest.writesBrief)}</div>
    </details>`;

    // 6. Action & Editing Footer (Always accessible, clean drawers so forms don't clutter reading)
    html += '<section class="rc-actions-panel">';
    html += '<div class="rc-actions-head">';
    html += '<div class="rc-linked-cases-bar"><span class="today-meta-label">Linked Investment Cases</span>';
    html += linkedCases.length
      ? `<ul class="rc-related-pills">${linkedCases.map(item =>
          `<li class="rc-related-pill" data-open-case-id="${this.escapeHtml(item.id)}">${this.escapeHtml(item.title || item.id)} →</li>`
        ).join('')}</ul>`
      : '<span class="muted">尚無連結投資個案</span>';
    html += '</div>';
    html += '<button type="button" class="mr-btn-secondary" data-queue-follow-up>Queue for follow-up</button>';
    html += '</div>';

    html += '<div class="rc-forms-grid">';
    html += `<details class="rc-drawer rc-form-drawer">
      <summary class="rc-drawer-summary"><span>＋ 新增研究筆記（Append Note）</span></summary>
      <div class="rc-drawer-body rc-form-stack">
        <textarea data-append-note rows="3" placeholder="輸入新增的研究筆記內容…"></textarea>
        <input data-append-question placeholder="可選：同時追加一個待研究問題">
        <div><button type="button" class="mr-btn-primary" data-append-save>儲存筆記</button></div>
      </div>
    </details>`;

    html += `<details class="rc-drawer rc-form-drawer">
      <summary class="rc-drawer-summary"><span>✎ 更新研究結論（Save Research Conclusion）</span></summary>
      <div class="rc-drawer-body rc-form-stack">
        <textarea data-conclusion-text rows="4" placeholder="輸入更新後的研究結論（不會自動修改 Thesis.status 或 Decision）…"></textarea>
        <div><button type="button" class="mr-btn-primary" data-conclusion-save>Save Research Conclusion</button></div>
      </div>
    </details>`;

    html += `<details class="rc-drawer rc-form-drawer">
      <summary class="rc-drawer-summary"><span>📋 從本研究卡建立 Investment Case</span></summary>
      <div class="rc-drawer-body rc-inline-actions">
        <input data-case-company placeholder="公司名稱（例如：雙鴻）">
        <input data-case-ticker placeholder="標的代號（例如：3324）">
        <button type="button" class="mr-btn-primary" data-case-create>建立 Investment Case</button>
      </div>
    </details>`;
    html += '</div></section>';

    html += '</div>';
    container.innerHTML = html;

    container.querySelectorAll('[data-related-id]').forEach(li => {
      li.onclick = () => {
        if (typeof openResearchCard === 'function') {
          openResearchCard(li.dataset.relatedId, container);
        }
      };
    });

    const conclusionSaveBtn = container.querySelector('[data-conclusion-save]');
    const conclusionInput = container.querySelector('[data-conclusion-text]');
    if (conclusionSaveBtn && conclusionInput) {
      conclusionSaveBtn.onclick = async () => {
        const result = await this.saveResearchConclusion(
          card.id,
          conclusionInput.value,
          card.researchConclusion?.status,
          null,
          null
        );
        if (result.cancelled) {
          window.alert(result.message);
          return;
        }
        if (!result.ok) {
          window.alert(result.message || 'Failed to save Research Conclusion');
          return;
        }
        if (typeof openResearchCard === 'function') {
          await openResearchCard(card.id, container, { fromNavigation: true });
        } else {
          const fresh = await this.loadResearch(card.id);
          await this.renderResearch(fresh, container);
        }
      };
    }

    const saveBtn = container.querySelector('[data-append-save]');
    const noteInput = container.querySelector('[data-append-note]');
    const questionInput = container.querySelector('[data-append-question]');
    if (saveBtn && noteInput) {
      saveBtn.onclick = async () => {
        const result = await this.appendResearchNote(
          card.id,
          noteInput.value,
          questionInput?.value
        );
        if (!result.ok) {
          window.alert(result.message || 'Failed to save note');
          return;
        }
        if (typeof openResearchCard === 'function') {
          await openResearchCard(card.id, container, { fromNavigation: true });
        } else {
          const fresh = await this.loadResearch(card.id);
          await this.renderResearch(fresh, container);
        }
      };
    }

    const queueBtn = container.querySelector('[data-queue-follow-up]');
    if (queueBtn) {
      queueBtn.onclick = async () => {
        const added = await this.ensureInQueue(card.id, 'Follow-up');
        if (!added) {
          window.alert('Already in queue');
          return;
        }
        if (typeof render === 'function') render();
      };
    }

    container.querySelectorAll('[data-open-case-id]').forEach(li => {
      li.onclick = () => {
        if (typeof openInvestmentCase === 'function') {
          openInvestmentCase(li.dataset.openCaseId);
        }
      };
    });

    const createCaseBtn = container.querySelector('[data-case-create]');
    const companyInput = container.querySelector('[data-case-company]');
    const tickerInput = container.querySelector('[data-case-ticker]');
    if (createCaseBtn) {
      createCaseBtn.onclick = async () => {
        const result = await this.createCaseFromResearch(
          card.id,
          companyInput?.value,
          tickerInput?.value
        );
        if (!result.ok) {
          window.alert(result.message || 'Failed to create Investment Case');
          return;
        }
        if (typeof render === 'function') render();
        if (typeof openInvestmentCase === 'function') {
          await openInvestmentCase(result.id);
        }
      };
    }

    const createThesisBtn = container.querySelector('[data-create-thesis]');
    if (createThesisBtn) {
      createThesisBtn.onclick = async () => {
        const defaultId = `${card.id}-thesis`;
        const thesisIdInput = window.prompt('Thesis id', defaultId);
        if (thesisIdInput == null) return;
        const titleInput = window.prompt('Thesis title', card.title || card.id);
        if (titleInput == null) return;
        const defaultText = (card.researchConclusion?.conclusion || card.investmentThesis || '').trim();
        const thesisInput = window.prompt('Thesis', defaultText);
        if (thesisInput == null) return;
        const result = await this.createThesisFromResearch(
          card.id,
          thesisIdInput,
          titleInput,
          thesisInput
        );
        if (result.cancelled) {
          window.alert(result.message);
          return;
        }
        if (!result.ok) {
          window.alert(result.message || 'Failed to create Thesis');
          return;
        }
        if (typeof openResearchCard === 'function') {
          await openResearchCard(card.id, container, { fromNavigation: true });
        } else {
          const fresh = await this.loadResearch(card.id);
          await this.renderResearch(fresh, container);
        }
      };
    }

    const linkThesisBtn = container.querySelector('[data-link-thesis]');
    const thesisSelect = container.querySelector('[data-existing-thesis]');
    if (linkThesisBtn) {
      linkThesisBtn.onclick = async () => {
        const selected = (thesisSelect?.value || '').trim();
        if (!selected) {
          window.alert('請先選擇既有 Thesis');
          return;
        }
        const result = await this.linkResearchThesis(card.id, selected);
        if (result.cancelled) {
          window.alert(result.message);
          return;
        }
        if (!result.ok) {
          window.alert(result.message || 'Failed to link Thesis');
          return;
        }
        if (typeof openResearchCard === 'function') {
          await openResearchCard(card.id, container, { fromNavigation: true });
        } else {
          const fresh = await this.loadResearch(card.id);
          await this.renderResearch(fresh, container);
        }
      };
    }

    container.querySelectorAll('[data-case-evidence]').forEach(btn => {
      btn.onclick = async () => {
        const side = btn.dataset.caseEvidence === 'counter' ? 'counter' : 'supporting';
        const evidenceLabel = side === 'counter' ? 'Counter Evidence' : 'Supporting Evidence';
        const confirmed = window.confirm(
          `確定將此研究結論加入 ${evidenceLabel}？\n按「確定」後才會寫入 Investment Case。\n按「取消」則不會寫入。`
        );
        if (!confirmed) {
          window.alert('已取消，未寫入 Investment Case');
          return;
        }

        const result = await this.addResearchConclusionToCase(card, side);
        if (!result.ok) {
          window.alert(result.message || '寫入 Investment Case 失敗');
          return;
        }
        if (result.duplicate) {
          const existing = result.duplicateSide === 'counter' ? 'Counter Evidence' : 'Supporting Evidence';
          window.alert(`此結論已存在於 ${existing}`);
          return;
        }

        window.alert(`已加入 ${evidenceLabel}`);
        await DataEngine.loadInvestmentCases();
        const caseContainer = document.getElementById('caseView');
        if (typeof openInvestmentCase === 'function' && result.id) {
          await openInvestmentCase(result.id);
        } else if (caseContainer) {
          await this.renderInvestmentCase(DataEngine.getCase(result.id), caseContainer);
        }
      };
    });
  },

  escapeHtml(value) {
    return String(value ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  },

  today() {
    return new Date().toISOString().slice(0, 10);
  },

  emptyValuation() {
    return {
      bear: null,
      base: null,
      bull: null,
      marginOfSafety: null,
      buyUnder: null,
      currentPrice: null,
      currentDiscount: null,
      methodInputs: this.emptyMethodInputs(),
      methodFairValues: this.emptyMethodFairValues()
    };
  },

  fairValueMethods: [
    'Forward PE',
    'Historical PE',
    'PB / ROE',
    'DCF',
    'EV/EBITDA',
    'EV/Sales',
    'Dividend Discount',
    'NAV'
  ],

  fairValueFormulas: {
    'Forward PE': 'forwardEPS × reasonablePE',
    'Historical PE': 'referenceEPS × historicalPEBear / historicalPEBase / historicalPEBull',
    'PB / ROE': 'BVPS × reasonablePB',
    'DCF': '5Y FCF PV + Terminal Value PV (discountRate > terminalGrowthRate)',
    'EV/EBITDA': '(EBITDA × reasonableEVEBITDA - netDebt) / sharesOutstanding',
    'EV/Sales': '(revenue × reasonableEVSales - netDebt) / sharesOutstanding',
    'Dividend Discount': 'DPS × (1 + dividendGrowthRate) / (requiredReturn - dividendGrowthRate)',
    'NAV': '(assetValue - liabilities) / sharesOutstanding'
  },

  methodInputModels: {
    'Forward PE': [
      { key: 'forwardEPS', required: true, source: 'system', unit: '元/股', inputKind: 'number', purpose: '前瞻 EPS，作為 Forward PE 的盈餘基準' },
      { key: 'reasonablePE', required: true, source: 'user', unit: '倍', inputKind: 'number', purpose: '使用者認為合理的本益比' }
    ],
    'Historical PE': [
      { key: 'referenceEPS', required: true, source: 'system', unit: '元/股', inputKind: 'number', purpose: '用來回推歷史本益比帶的參考 EPS' },
      { key: 'historicalPEBear', required: true, source: 'user', unit: '倍', inputKind: 'number', purpose: '歷史本益比空頭倍數' },
      { key: 'historicalPEBase', required: true, source: 'user', unit: '倍', inputKind: 'number', purpose: '歷史本益比基準倍數' },
      { key: 'historicalPEBull', required: true, source: 'user', unit: '倍', inputKind: 'number', purpose: '歷史本益比多頭倍數' }
    ],
    'PB / ROE': [
      { key: 'BVPS', required: true, source: 'system', unit: '元/股', inputKind: 'number', purpose: '每股淨值，作為 PB 估值的帳面基準' },
      { key: 'ROE', required: true, source: 'system', unit: '%', inputKind: 'percent', purpose: '用來判斷合理 PB 是否與獲利能力相符' },
      { key: 'reasonablePB', required: true, source: 'user', unit: '倍', inputKind: 'number', purpose: '使用者認為合理的股價淨值比' }
    ],
    'DCF': [
      { key: 'freeCashFlow', required: true, source: 'system', unit: '億元', inputKind: 'number', purpose: '自由現金流起點，尚未折現' },
      { key: 'growthRate', required: true, source: 'user', unit: '%', inputKind: 'percent', purpose: '明確成長期的現金流成長率' },
      { key: 'discountRate', required: true, source: 'user', unit: '%', inputKind: 'percent', purpose: '把未來現金流折回現值的折現率' },
      { key: 'terminalGrowthRate', required: true, source: 'user', unit: '%', inputKind: 'percent', purpose: '終值階段的長期成長率' }
    ],
    'EV/EBITDA': [
      { key: 'EBITDA', required: true, source: 'system', unit: '億元', inputKind: 'number', purpose: '企業價值對 EBITDA 的營運獲利基準' },
      { key: 'reasonableEVEBITDA', required: true, source: 'user', unit: '倍', inputKind: 'number', purpose: '使用者認為合理的 EV/EBITDA 倍數' },
      { key: 'netDebt', required: true, source: 'system', unit: '億元', inputKind: 'number', purpose: '把企業價值轉成股權價值時扣除的淨負債' },
      { key: 'sharesOutstanding', required: true, source: 'system', unit: '股', inputKind: 'number', purpose: '把股權價值換成每股價值' }
    ],
    'EV/Sales': [
      { key: 'revenue', required: true, source: 'system', unit: '億元', inputKind: 'number', purpose: '企業價值對營收的銷售基準' },
      { key: 'reasonableEVSales', required: true, source: 'user', unit: '倍', inputKind: 'number', purpose: '使用者認為合理的 EV/Sales 倍數' },
      { key: 'netDebt', required: true, source: 'system', unit: '億元', inputKind: 'number', purpose: '把企業價值轉成股權價值時扣除的淨負債' },
      { key: 'sharesOutstanding', required: true, source: 'system', unit: '股', inputKind: 'number', purpose: '把股權價值換成每股價值' }
    ],
    'Dividend Discount': [
      { key: 'DPS', required: true, source: 'system', unit: '元/股', inputKind: 'number', purpose: '每股股利，作為股利折現的起點' },
      { key: 'dividendGrowthRate', required: true, source: 'user', unit: '%', inputKind: 'percent', purpose: '股利成長率' },
      { key: 'requiredReturn', required: true, source: 'user', unit: '%', inputKind: 'percent', purpose: '投資人要求報酬率' }
    ],
    'NAV': [
      { key: 'assetValue', required: true, source: 'user', unit: '億元', inputKind: 'number', purpose: '資產價值，作為淨資產估值的分子' },
      { key: 'liabilities', required: true, source: 'system', unit: '億元', inputKind: 'number', purpose: '負債，用來從資產得到淨資產' },
      { key: 'sharesOutstanding', required: true, source: 'system', unit: '股', inputKind: 'number', purpose: '把淨資產換成每股 NAV' }
    ]
  },

  emptyMethodInput() {
    return {
      value: null,
      sourceType: null,
      researchId: null,
      period: null,
      asOf: null
    };
  },

  methodInputSourceTypes: ['user', 'research', 'external', 'system'],

  normalizeMethodInput(raw) {
    const leaf = this.emptyMethodInput();
    if (raw == null || raw === '') return leaf;
    if (typeof raw === 'number') {
      leaf.value = Number.isFinite(raw) ? raw : null;
      return leaf;
    }
    if (typeof raw !== 'object') return leaf;

    if (raw.value != null && raw.value !== '') {
      const n = Number(raw.value);
      leaf.value = Number.isFinite(n) ? n : null;
    }
    if (this.methodInputSourceTypes.includes(raw.sourceType)) {
      leaf.sourceType = raw.sourceType;
    }
    const researchId = (raw.researchId || '').trim();
    leaf.researchId = researchId || null;
    const period = (raw.period || '').trim();
    leaf.period = period || null;
    const asOf = (raw.asOf || '').trim();
    leaf.asOf = asOf || null;
    return leaf;
  },

  validateMethodInput(input, researchIds) {
    const leaf = this.normalizeMethodInput(input);
    const linked = Array.isArray(researchIds) ? researchIds : [];
    const errors = [];

    if (leaf.sourceType != null && !this.methodInputSourceTypes.includes(leaf.sourceType)) {
      errors.push('invalid_sourceType');
    }
    if (leaf.researchId && !linked.includes(leaf.researchId)) {
      errors.push('researchId_not_linked');
    }
    if (leaf.sourceType === 'research' && !leaf.researchId) {
      errors.push('research_requires_researchId');
    }

    return { ok: errors.length === 0, errors, input: leaf };
  },

  emptyMethodInputs() {
    const inputs = {};
    Object.keys(this.methodInputModels).forEach(method => {
      inputs[method] = {};
      this.methodInputModels[method].forEach(field => {
        inputs[method][field.key] = this.emptyMethodInput();
      });
    });
    return inputs;
  },

  ensureMethodInputs(valuation) {
    const current = valuation || this.emptyValuation();
    const reserved = this.emptyMethodInputs();
    const existing = current.methodInputs && typeof current.methodInputs === 'object'
      ? current.methodInputs
      : {};

    Object.keys(reserved).forEach(method => {
      const src = existing[method] && typeof existing[method] === 'object' ? existing[method] : {};
      Object.keys(reserved[method]).forEach(key => {
        reserved[method][key] = this.normalizeMethodInput(src[key]);
      });
    });

    current.methodInputs = reserved;
    return current;
  },

  emptyMethodFairValue() {
    return {
      bear: null,
      base: null,
      bull: null,
      asOf: null
    };
  },

  emptyMethodFairValues() {
    const values = {};
    this.fairValueMethods.forEach(method => {
      values[method] = this.emptyMethodFairValue();
    });
    return values;
  },

  methodInputNumber(methodInputs, method, field) {
    const raw = methodInputs?.[method]?.[field]?.value;
    if (raw == null || raw === '') return null;
    const n = Number(raw);
    return Number.isFinite(n) ? n : null;
  },

  productOrNull(left, right) {
    if (left == null || right == null) return null;
    const n = Number(left) * Number(right);
    return Number.isFinite(n) ? n : null;
  },

  withFairValueAsOf(result) {
    const leaf = {
      bear: result?.bear ?? null,
      base: result?.base ?? null,
      bull: result?.bull ?? null,
      asOf: null
    };
    if (leaf.bear != null || leaf.base != null || leaf.bull != null) {
      leaf.asOf = this.today();
    }
    return leaf;
  },

  computeOneMethodFairValue(method, methodInputs) {
    if (method === 'Forward PE') {
      return this.withFairValueAsOf({
        bear: null,
        base: this.productOrNull(
          this.methodInputNumber(methodInputs, method, 'forwardEPS'),
          this.methodInputNumber(methodInputs, method, 'reasonablePE')
        ),
        bull: null
      });
    }
    if (method === 'Historical PE') {
      const eps = this.methodInputNumber(methodInputs, method, 'referenceEPS');
      return this.withFairValueAsOf({
        bear: this.productOrNull(eps, this.methodInputNumber(methodInputs, method, 'historicalPEBear')),
        base: this.productOrNull(eps, this.methodInputNumber(methodInputs, method, 'historicalPEBase')),
        bull: this.productOrNull(eps, this.methodInputNumber(methodInputs, method, 'historicalPEBull'))
      });
    }
    if (method === 'PB / ROE') {
      return this.withFairValueAsOf({
        bear: null,
        base: this.productOrNull(
          this.methodInputNumber(methodInputs, method, 'BVPS'),
          this.methodInputNumber(methodInputs, method, 'reasonablePB')
        ),
        bull: null
      });
    }
    if (method === 'DCF') {
      const fcf = this.methodInputNumber(methodInputs, method, 'freeCashFlow');
      const g = this.methodInputNumber(methodInputs, method, 'growthRate');
      const wacc = this.methodInputNumber(methodInputs, method, 'discountRate');
      const tg = this.methodInputNumber(methodInputs, method, 'terminalGrowthRate');
      const netDebt = this.methodInputNumber(methodInputs, method, 'netDebt') || 0;
      const shares = this.methodInputNumber(methodInputs, method, 'sharesOutstanding');
      const calcDcf = (fcf0, gr, dr, tgr) => {
        if (fcf0 == null || gr == null || dr == null || tgr == null || dr <= tgr || dr <= 0) return null;
        let pv = 0;
        let curr = fcf0;
        for (let yr = 1; yr <= 5; yr += 1) {
          curr *= (1 + gr);
          pv += curr / Math.pow(1 + dr, yr);
        }
        const tv = (curr * (1 + tgr)) / (dr - tgr);
        const eq = pv + tv / Math.pow(1 + dr, 5) - netDebt;
        if (shares != null) return shares > 0 ? Math.round((eq / shares) * 100) / 100 : null;
        return Math.round(eq * 100) / 100;
      };
      return this.withFairValueAsOf({
        bear: calcDcf(fcf, g != null ? g - 0.02 : null, wacc != null ? wacc + 0.01 : null, tg != null ? Math.max(0, tg - 0.005) : null),
        base: calcDcf(fcf, g, wacc, tg),
        bull: calcDcf(fcf, g != null ? g + 0.02 : null, (wacc != null && tg != null) ? Math.max(tg + 0.015, wacc - 0.01) : null, (wacc != null && tg != null) ? Math.min(wacc - 0.015, tg + 0.005) : null)
      });
    }
    if (method === 'EV/EBITDA') {
      const ebitda = this.methodInputNumber(methodInputs, method, 'EBITDA');
      const mult = this.methodInputNumber(methodInputs, method, 'reasonableEVEBITDA');
      const netDebt = this.methodInputNumber(methodInputs, method, 'netDebt') || 0;
      const shares = this.methodInputNumber(methodInputs, method, 'sharesOutstanding');
      const base = (ebitda != null && mult != null && shares != null && shares > 0)
        ? Math.round(((ebitda * mult - netDebt) / shares) * 100) / 100
        : null;
      return this.withFairValueAsOf({ bear: null, base, bull: null });
    }
    if (method === 'EV/Sales') {
      const rev = this.methodInputNumber(methodInputs, method, 'revenue');
      const mult = this.methodInputNumber(methodInputs, method, 'reasonableEVSales');
      const netDebt = this.methodInputNumber(methodInputs, method, 'netDebt') || 0;
      const shares = this.methodInputNumber(methodInputs, method, 'sharesOutstanding');
      const base = (rev != null && mult != null && shares != null && shares > 0)
        ? Math.round(((rev * mult - netDebt) / shares) * 100) / 100
        : null;
      return this.withFairValueAsOf({ bear: null, base, bull: null });
    }
    if (method === 'Dividend Discount') {
      const dps = this.methodInputNumber(methodInputs, method, 'DPS');
      const g = this.methodInputNumber(methodInputs, method, 'dividendGrowthRate');
      const ke = this.methodInputNumber(methodInputs, method, 'requiredReturn');
      const base = (dps != null && g != null && ke != null && ke > g)
        ? Math.round(((dps * (1 + g)) / (ke - g)) * 100) / 100
        : null;
      return this.withFairValueAsOf({ bear: null, base, bull: null });
    }
    if (method === 'NAV') {
      const assets = this.methodInputNumber(methodInputs, method, 'assetValue');
      const liab = this.methodInputNumber(methodInputs, method, 'liabilities') || 0;
      const shares = this.methodInputNumber(methodInputs, method, 'sharesOutstanding');
      const base = (assets != null && shares != null && shares > 0)
        ? Math.round(((assets - liab) / shares) * 100) / 100
        : null;
      return this.withFairValueAsOf({ bear: null, base, bull: null });
    }
    return this.emptyMethodFairValue();
  },

  computeMethodFairValues(valuation, userConfirmed) {
    const ensured = this.ensureMethodInputs(valuation || this.emptyValuation());
    if (!userConfirmed) return this.emptyMethodFairValues();
    const values = {};
    this.fairValueMethods.forEach(method => {
      values[method] = this.computeOneMethodFairValue(method, ensured.methodInputs);
    });
    return values;
  },

  applyMethodFairValues(valuation, profile) {
    const current = valuation || this.emptyValuation();
    current.methodFairValues = this.computeMethodFairValues(current, profile?.userConfirmed === true);
    this.applyCaseLevelValuation(current, profile);
    return current;
  },

  fairValueNumber(value) {
    if (value == null || value === '') return null;
    const n = Number(value);
    return Number.isFinite(n) ? n : null;
  },

  applyCaseLevelValuation(valuation, profile) {
    const current = valuation || this.emptyValuation();
    const primary = profile?.primaryMethod || null;
    if (profile?.userConfirmed !== true || !primary) {
      current.bear = null;
      current.base = null;
      current.bull = null;
      current.buyUnder = null;
      return current;
    }
    const fv = current.methodFairValues?.[primary];
    current.base = this.fairValueNumber(fv?.base);
    current.bear = this.fairValueNumber(fv?.bear);
    current.bull = this.fairValueNumber(fv?.bull);
    current.buyUnder = this.computeBuyUnder(current.base, current.marginOfSafety);
    return current;
  },

  caseLevelMissingNote(profile, valuation) {
    if (!profile?.userConfirmed) return '尚未確認 valuationProfile';
    if (!profile.primaryMethod) return '尚未判定 Primary Method';
    if (!this.fairValueMethods.includes(profile.primaryMethod)) {
      return `Primary Method ${profile.primaryMethod} 本階段不計算`;
    }
    const missing = this.missingFairValueInputs(profile.primaryMethod, valuation?.methodInputs);
    if (missing.length) return `缺少 ${missing.join('、')}`;
    return '';
  },

  formatCaseLevelValue(value) {
    if (value == null || value === '') return '尚未計算';
    return `${this.formatNumber(value)} 元/股`;
  },

  ensureMethodFairValues(valuation) {
    const current = valuation || this.emptyValuation();
    const reserved = this.emptyMethodFairValues();
    const existing = current.methodFairValues && typeof current.methodFairValues === 'object'
      ? current.methodFairValues
      : {};
    this.fairValueMethods.forEach(method => {
      const src = existing[method] && typeof existing[method] === 'object' ? existing[method] : {};
      const leaf = this.emptyMethodFairValue();
      ['bear', 'base', 'bull'].forEach(key => {
        if (src[key] != null && src[key] !== '') {
          const n = Number(src[key]);
          leaf[key] = Number.isFinite(n) ? n : null;
        }
      });
      const asOf = (src.asOf || '').trim();
      leaf.asOf = (leaf.bear != null || leaf.base != null || leaf.bull != null)
        ? (asOf || null)
        : null;
      reserved[method] = leaf;
    });
    current.methodFairValues = reserved;
    return current;
  },

  missingFairValueInputs(method, methodInputs) {
    const missing = [];
    const addIfMissing = field => {
      if (this.methodInputNumber(methodInputs, method, field) == null) missing.push(field);
    };
    if (method === 'Forward PE') {
      addIfMissing('forwardEPS');
      addIfMissing('reasonablePE');
    } else if (method === 'Historical PE') {
      addIfMissing('referenceEPS');
      addIfMissing('historicalPEBear');
      addIfMissing('historicalPEBase');
      addIfMissing('historicalPEBull');
    } else if (method === 'PB / ROE') {
      addIfMissing('BVPS');
      addIfMissing('reasonablePB');
    }
    return missing;
  },

  formatFairValue(value) {
    return value == null || value === '' ? '--' : `${this.formatNumber(value)} 元/股`;
  },

  renderMethodFairValue(method, methodInputs, role) {
    if (!this.fairValueMethods.includes(method)) return '';
    const title = role ? `${role}：${method}` : method;
    const result = this.computeOneMethodFairValue(method, methodInputs);
    const missing = this.missingFairValueInputs(method, methodInputs);
    let html = `<div class="ic-method-fv-bar">`;
    html += `<div class="ic-method-fv-meta"><strong>${this.escapeHtml(title)}</strong><span class="muted">公式：${this.escapeHtml(this.fairValueFormulas[method] || '')}</span></div>`;
    html += `<div class="ic-method-fv-nums it-num">`;
    html += `<span><small class="muted">Bear</small> <strong>${this.escapeHtml(this.formatFairValue(result.bear))}</strong></span>`;
    html += `<span><small class="muted">Base</small> <strong>${this.escapeHtml(this.formatFairValue(result.base))}</strong></span>`;
    html += `<span><small class="muted">Bull</small> <strong>${this.escapeHtml(this.formatFairValue(result.bull))}</strong></span>`;
    html += `</div>`;
    if (missing.length) {
      html += `<div class="ic-method-fv-missing">尚未計算：缺少 ${this.escapeHtml(missing.join('、'))}</div>`;
    }
    html += `</div>`;
    return html;
  },

  formatInputValue(value) {
    return value == null || value === '' ? '尚未提供' : String(value);
  },

  formatSourceType(sourceType) {
    if (sourceType === 'user') return '使用者輸入';
    if (sourceType === 'research') return '直接引用研究卡';
    if (sourceType === 'external') return '外部資料';
    if (sourceType === 'system') return '系統';
    return '尚未提供';
  },

  formatResearchBasis(leaf) {
    if (!leaf?.researchId) return '尚未提供';
    if (leaf.sourceType === 'research') {
      return `直接引用：${leaf.researchId}`;
    }
    if (leaf.sourceType === 'user') {
      return `研究依據：${leaf.researchId}`;
    }
    return leaf.researchId;
  },

  selectedValuationMethods(profile) {
    const current = profile || this.emptyValuationProfile();
    return [
      { role: 'Primary Method', method: current.primaryMethod },
      { role: 'Secondary Method', method: current.secondaryMethod },
      { role: 'Cross-check Method', method: current.crossCheckMethod }
    ].filter(item => item.method);
  },

  renderOneMethodInputCard(method, ensured, role, linkedIds) {
    const fields = this.methodInputModels[method] || [];
    const values = ensured.methodInputs[method] || {};
    const roleBadge = role
      ? `<span class="it-badge ${role === 'Primary Method' ? 'it-badge-info' : 'it-badge-neutral'}">${this.escapeHtml(role)}</span>`
      : '<span class="it-badge it-badge-neutral">備用方法</span>';
    let html = `<article class="ic-method-card">`;
    html += `<div class="ic-method-card-head">
      <div class="today-card-badges"><h4>${this.escapeHtml(method)}</h4>${roleBadge}</div>
      <span class="muted ic-formula-chip">${this.escapeHtml(this.fairValueFormulas[method] || '')}</span>
    </div>`;
    html += `<div class="it-table-wrap"><table class="ic-input-table"><thead><tr>
      <th>假設參數</th>
      <th class="it-num-right">輸入數值</th>
      <th>來源與依據</th>
      <th>期間 / 日期</th>
      <th>操作</th>
    </tr></thead><tbody>`;
    fields.forEach(field => {
      const checked = this.validateMethodInput(values[field.key], linkedIds);
      const leaf = checked.input;
      const status = field.required ? '必要' : '可選';
      const currentValue = this.toUiInputValue(method, field.key, leaf.value);
      const token = `${method}::${field.key}`;
      const unit = field.unit || '';
      const warnings = this.getMethodInputWarnings(method, field.key, leaf.value);
      const warnHtml = warnings.length
        ? warnings.map(w => `<div class="ic-input-warning">Warning：${this.escapeHtml(w)}（仍可保存）</div>`).join('')
        : '';
      html += `<tr>
        <td>
          <div class="ic-param-name"><strong>${this.escapeHtml(field.key)}</strong> <span class="it-badge ${field.required ? 'it-badge-info' : 'it-badge-neutral'}">${status}</span></div>
          <div class="muted ic-param-purpose">${this.escapeHtml(field.purpose)}</div>
          ${warnHtml}
        </td>
        <td class="it-num-right ic-input-cell">
          <div class="ic-input-unit-wrap">
            <input class="it-num" data-method-value="${this.escapeHtml(token)}" type="number" step="0.01" value="${currentValue === '' ? '' : this.escapeHtml(currentValue)}">
            <span class="muted ic-unit-label">${this.escapeHtml(unit)}</span>
          </div>
        </td>
        <td class="ic-meta-cell">
          <div>${this.escapeHtml(this.formatSourceType(leaf.sourceType))}</div>
          <div class="muted">${this.escapeHtml(this.formatResearchBasis(leaf))}</div>
        </td>
        <td class="ic-meta-cell it-num">
          <div>${this.escapeHtml(this.formatInputValue(leaf.period))}</div>
          <div class="muted">${this.escapeHtml(this.formatInputValue(leaf.asOf))}</div>
        </td>
        <td><button type="button" class="mr-btn-secondary ic-save-btn" data-method-save="${this.escapeHtml(token)}">Save</button></td>
      </tr>`;
    });
    html += `</tbody></table></div>`;
    html += this.renderMethodFairValue(method, ensured.methodInputs, role);
    html += `</article>`;
    return html;
  },

  renderValuationInputs(profile, valuation, researchIds) {
    if (!profile?.userConfirmed) return '';

    const ensured = this.ensureMethodInputs(valuation);
    const selected = this.selectedValuationMethods(profile);
    const linkedIds = Array.isArray(researchIds) ? researchIds : [];
    const roleByMethod = {};
    selected.forEach(item => { roleByMethod[item.method] = item.role; });

    const allMethods = Object.keys(this.methodInputModels);
    const activeMethods = allMethods.filter(m => !!roleByMethod[m]);
    const otherMethods = allMethods.filter(m => !roleByMethod[m]);

    let html = '<section class="ic-inputs-section">';
    html += `<div class="section-head-row">
      <h3>估值計算明細與假設輸入</h3>
      <span class="it-badge it-badge-neutral">空白存為 null · 合理性 Warning 仍可保存</span>
    </div>`;
    html += '<p class="section-role muted">researchId 為此數值或判斷之研究依據（非原始提供者）；修改後點 Save 即重算目標價。</p>';

    if (activeMethods.length) {
      html += '<div class="ic-method-stack">';
      activeMethods.forEach(method => {
        html += this.renderOneMethodInputCard(method, ensured, roleByMethod[method], linkedIds);
      });
      html += '</div>';
    }

    if (otherMethods.length) {
      html += `<details class="rc-drawer ic-other-methods-drawer">
        <summary class="rc-drawer-summary"><span>其他可選估值方法（未列入本案主／次方法）</span><span class="it-badge it-badge-neutral it-num">${otherMethods.length} 種</span></summary>
        <div class="rc-drawer-body ic-method-stack">
          ${otherMethods.map(method => this.renderOneMethodInputCard(method, ensured, null, linkedIds)).join('')}
        </div>
      </details>`;
    }

    html += '</section>';
    return html;
  },

  valuationMethods: [
    'Forward PE',
    'Historical PE',
    'PB / ROE',
    'DCF',
    'EV/EBITDA',
    'EV/Sales',
    'Dividend Discount',
    'NAV'
  ],

  companyTypes: [
    'Growth',
    'Financial / Bank',
    'Mature / Value',
    'Asset-heavy'
  ],

  valuationRecommendations: {
    'Growth': {
      primaryMethod: 'Forward PE',
      secondaryMethod: 'Historical PE',
      crossCheckMethod: 'DCF'
    },
    'Financial / Bank': {
      primaryMethod: 'PB / ROE',
      secondaryMethod: 'Historical PE',
      crossCheckMethod: 'Dividend Discount'
    },
    'Mature / Value': {
      primaryMethod: 'Historical PE',
      secondaryMethod: 'Forward PE',
      crossCheckMethod: 'DCF'
    },
    'Asset-heavy': {
      primaryMethod: 'NAV',
      secondaryMethod: 'PB / ROE',
      crossCheckMethod: 'DCF'
    }
  },

  emptyValuationProfile() {
    return {
      companyType: null,
      primaryMethod: null,
      secondaryMethod: null,
      crossCheckMethod: null,
      userConfirmed: false
    };
  },

  recommendValuationMethods(companyType) {
    if (!companyType) return null;
    return this.valuationRecommendations[companyType] || null;
  },

  profileFromCompanyType(companyType) {
    const type = (companyType || '').trim();
    if (!type) return this.emptyValuationProfile();
    const rec = this.recommendValuationMethods(type);
    if (!rec) return null;
    return {
      companyType: type,
      primaryMethod: rec.primaryMethod,
      secondaryMethod: rec.secondaryMethod,
      crossCheckMethod: rec.crossCheckMethod,
      userConfirmed: false
    };
  },

  formatProfileValue(value) {
    return value ? value : '尚未判定';
  },

  parseMarginOfSafety(raw) {
    if (raw == null || String(raw).trim() === '') {
      return { ok: false, message: 'marginOfSafety is required' };
    }
    const n = Number(raw);
    if (!Number.isFinite(n) || n < 0) {
      return { ok: false, message: 'Invalid marginOfSafety' };
    }
    const mos = n > 1 && n <= 100 ? n / 100 : n;
    if (mos > 1) {
      return { ok: false, message: 'marginOfSafety must be between 0 and 1' };
    }
    return { ok: true, value: mos };
  },

  computeBuyUnder(base, marginOfSafety) {
    if (base == null || marginOfSafety == null) return null;
    const b = Number(base);
    const m = Number(marginOfSafety);
    if (!Number.isFinite(b) || !Number.isFinite(m)) return null;
    return b * (1 - m);
  },

  formatNumber(value) {
    return value == null || value === '' ? '--' : String(value);
  },

  formatPercent(value) {
    if (value == null || value === '') return '--';
    const n = Number(value);
    if (!Number.isFinite(n)) return '--';
    return `${Math.round(n * 10000) / 100}%`;
  },

  async researchTitle(id) {
    const card = await DataEngine.getCard(id);
    return card?.title ?? this.cardTitle(id);
  },

  async createCaseFromResearch(researchId, companyName, ticker) {
    const name = (companyName || '').trim();
    const code = (ticker || '').trim();
    if (!name || !code) {
      return { ok: false, message: 'Company and ticker are required' };
    }
    if (/[\\/]/.test(code) || /[\\/]/.test(researchId)) {
      return { ok: false, message: 'Invalid company or research id' };
    }

    const id = `${code}-${researchId}`;
    const existing = DataEngine.getCase(id);
    if (existing) return { ok: true, created: false, id };

    const bundle = await this.loadResearch(researchId);
    const card = bundle?.card;
    const related = await KnowledgeEngine.getResolvedRelated(researchId);
    const researchIds = [researchId, ...related.filter(item => item !== researchId)];
    const today = this.today();
    const questions = Array.isArray(card?.questions) ? card.questions : [];
    const summary = (card?.summary || '').trim();

    const caseObj = {
      id,
      title: `${name} — ${card?.title || researchId}`,
      status: 'draft',
      company: {
        name,
        ticker: code,
        exchange: null,
        currency: null
      },
      origin: {
        source: 'Research Card',
        createdAt: today,
        updatedAt: today
      },
      researchIds,
      thesisId: null,
      thesis: {
        thesis: card?.investmentThesis || '',
        growthDrivers: [],
        competitiveAdvantage: '',
        earningsTranslation: '',
        duration: '',
        supportingEvidence: summary
          ? [{ text: summary, researchId }]
          : [],
        counterEvidence: [],
        toBeVerified: questions.map(text => ({ text, researchId })),
        killCriteria: [],
        status: 'forming'
      },
      valuationProfile: this.emptyValuationProfile(),
      valuation: this.emptyValuation(),
      decision: null,
      decisionHistory: [],
      positionPlaybook: this.emptyPositionPlaybook(),
      monitoring: null
    };

    const persisted = await this.persistCaseCreate(caseObj);
    if (!persisted.ok) return persisted;
    return { ok: true, created: persisted.created !== false, id };
  },

  async persistCaseCreate(caseObj) {
    try {
      const res = await fetch('/api/cases', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ case: caseObj })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        await DataEngine.loadInvestmentCases();
        if (!DataEngine.getCase(caseObj.id)) DataEngine.upsertCase(caseObj);
        return { ok: true, created: data.created === true, id: caseObj.id };
      }
      return { ok: false, message: data.message || 'Failed to save Investment Case' };
    } catch (_) {
      DataEngine.upsertCase(caseObj);
      return { ok: true, created: true, id: caseObj.id, fallback: true };
    }
  },

  sameCaseEvidence(item, researchId, text) {
    return !!item
      && String(item.researchId || '') === String(researchId || '')
      && String(item.text || '').trim() === String(text || '').trim();
  },

  conclusionEvidenceLocation(caseObj, researchId, text) {
    const thesis = caseObj?.thesis || {};
    const supporting = Array.isArray(thesis.supportingEvidence) ? thesis.supportingEvidence : [];
    const counter = Array.isArray(thesis.counterEvidence) ? thesis.counterEvidence : [];
    if (supporting.some(item => this.sameCaseEvidence(item, researchId, text))) return 'supporting';
    if (counter.some(item => this.sameCaseEvidence(item, researchId, text))) return 'counter';
    return null;
  },

  caseHasConclusionEvidence(caseObj, researchId, text) {
    return this.conclusionEvidenceLocation(caseObj, researchId, text) != null;
  },

  async addResearchConclusionToCase(card, side) {
    const conclusion = (card?.researchConclusion?.conclusion || '').trim();
    if (!conclusion) return { ok: false, message: 'Research Conclusion is empty' };
    if (side !== 'supporting' && side !== 'counter') {
      return { ok: false, message: 'Choose supporting or counter evidence' };
    }

    const researchId = card.id;
    const linkedCases = DataEngine.findCasesByResearchId(researchId).filter(item =>
      Array.isArray(item.researchIds) && item.researchIds.includes(researchId)
    );
    if (!linkedCases.length) {
      return { ok: false, message: 'No linked Investment Case' };
    }

    const evidence = { text: conclusion, researchId };
    let lastId = null;
    let lastDuplicateSide = null;
    let wrote = false;
    let duplicateOnly = true;

    for (const caseObj of linkedCases) {
      const result = await this.persistCaseThesisEvidence(caseObj.id, side, evidence);
      if (!result.ok) return result;
      lastId = caseObj.id;
      if (result.duplicate) {
        lastDuplicateSide = result.duplicateSide || lastDuplicateSide;
        continue;
      }
      duplicateOnly = false;
      wrote = true;
    }

    if (!wrote && duplicateOnly) {
      return { ok: true, duplicate: true, duplicateSide: lastDuplicateSide, id: lastId };
    }
    return { ok: true, id: lastId };
  },

  async persistCaseThesisEvidence(caseId, side, evidence) {
    const current = DataEngine.getCase(caseId);
    if (!current) return { ok: false, message: 'Investment Case not found' };
    const researchIds = Array.isArray(current.researchIds) ? current.researchIds : [];
    if (!researchIds.includes(evidence.researchId)) {
      return { ok: false, message: 'Research Card is not linked to this Investment Case' };
    }
    const existingSide = this.conclusionEvidenceLocation(current, evidence.researchId, evidence.text);
    if (existingSide) {
      return { ok: true, duplicate: true, duplicateSide: existingSide, id: caseId };
    }

    try {
      const res = await fetch('/api/cases', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: caseId,
          thesisEvidence: {
            side,
            text: evidence.text,
            researchId: evidence.researchId
          }
        })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        await DataEngine.loadInvestmentCases();
        if (data.duplicate === true) {
          const fresh = DataEngine.getCase(caseId);
          return {
            ok: true,
            duplicate: true,
            duplicateSide: this.conclusionEvidenceLocation(fresh, evidence.researchId, evidence.text),
            id: caseId
          };
        }
        return { ok: true, id: caseId };
      }
      return { ok: false, message: data.message || '寫入 Investment Case 失敗' };
    } catch (_) {
      const thesis = current.thesis || {};
      const key = side === 'counter' ? 'counterEvidence' : 'supportingEvidence';
      const list = Array.isArray(thesis[key]) ? thesis[key] : [];
      list.push({ text: evidence.text, researchId: evidence.researchId });
      thesis[key] = list;
      current.thesis = thesis;
      current.origin = current.origin || {};
      current.origin.updatedAt = this.today();
      DataEngine.upsertCase(current);
      return { ok: true, id: caseId, fallback: true };
    }
  },

  async persistValuationProfile(caseId, payload) {
    const current = DataEngine.getCase(caseId);
    if (!current) return { ok: false, message: 'Investment Case not found' };

    try {
      const res = await fetch('/api/cases', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: caseId, ...payload })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        await DataEngine.loadInvestmentCases();
        return { ok: true, id: caseId };
      }
      return { ok: false, message: data.message || 'Failed to save valuationProfile' };
    } catch (_) {
      return { ok: false, fallback: true, current };
    }
  },

  async saveCaseCompanyType(caseId, companyType) {
    const profile = this.profileFromCompanyType(companyType);
    if (companyType && !profile) {
      return { ok: false, message: 'Unsupported companyType' };
    }

    const persisted = await this.persistValuationProfile(caseId, {
      companyType: profile.companyType
    });
    if (persisted.ok) return persisted;
    if (!persisted.fallback) return persisted;

    persisted.current.valuationProfile = profile;
    persisted.current.valuation = this.applyMethodFairValues(
      persisted.current.valuation || this.emptyValuation(),
      profile
    );
    persisted.current.origin = persisted.current.origin || {};
    persisted.current.origin.updatedAt = this.today();
    DataEngine.upsertCase(persisted.current);
    return { ok: true, id: caseId, fallback: true };
  },

  async confirmCaseValuationProfile(caseId) {
    const current = DataEngine.getCase(caseId);
    if (!current) return { ok: false, message: 'Investment Case not found' };
    const profile = current.valuationProfile || this.emptyValuationProfile();
    if (!profile.companyType || !profile.primaryMethod) {
      return { ok: false, message: 'companyType 尚未判定，無法確認' };
    }

    const persisted = await this.persistValuationProfile(caseId, {
      confirmValuationProfile: true
    });
    if (persisted.ok) return persisted;
    if (!persisted.fallback) return persisted;

    persisted.current.valuationProfile = persisted.current.valuationProfile || this.emptyValuationProfile();
    persisted.current.valuationProfile.userConfirmed = true;
    persisted.current.valuation = this.applyMethodFairValues(
      persisted.current.valuation || this.emptyValuation(),
      persisted.current.valuationProfile
    );
    persisted.current.origin = persisted.current.origin || {};
    persisted.current.origin.updatedAt = this.today();
    DataEngine.upsertCase(persisted.current);
    return { ok: true, id: caseId, fallback: true };
  },

  renderValuationProfile(profile) {
    const current = profile || this.emptyValuationProfile();
    const selected = current.companyType || '';
    const typeList = this.companyTypes.includes(selected) || !selected
      ? this.companyTypes
      : this.companyTypes.concat([selected]);
    const options = ['<option value="">尚未判定</option>']
      .concat(typeList.map(type => {
        const mark = type === selected ? ' selected' : '';
        return `<option value="${this.escapeHtml(type)}"${mark}>${this.escapeHtml(type)}</option>`;
      }));

    let html = '<section class="ic-profile-card">';
    html += `<div class="section-head-row">
      <h3>Valuation Profile｜估值方法配置</h3>
      <span class="it-badge ${current.userConfirmed ? 'it-badge-positive' : 'it-badge-warning'}">${current.userConfirmed ? '已確認' : '尚未確認'}</span>
    </div>`;
    html += '<div class="ic-profile-grid">';
    html += `<div class="ic-profile-cell"><span class="today-meta-label">公司類型</span><select data-case-company-type>${options.join('')}</select></div>`;
    html += `<div class="ic-profile-cell"><span class="today-meta-label">Primary Method</span><strong>${this.escapeHtml(this.formatProfileValue(current.primaryMethod))}</strong></div>`;
    html += `<div class="ic-profile-cell"><span class="today-meta-label">Secondary Method</span><strong>${this.escapeHtml(this.formatProfileValue(current.secondaryMethod))}</strong></div>`;
    html += `<div class="ic-profile-cell"><span class="today-meta-label">Cross-check Method</span><strong>${this.escapeHtml(this.formatProfileValue(current.crossCheckMethod))}</strong></div>`;
    html += '</div>';
    if (current.companyType && !current.userConfirmed) {
      html += '<div class="ic-profile-actions"><button type="button" class="mr-btn-primary" data-case-confirm-profile>確認這組方法</button></div>';
    } else if (!current.companyType) {
      html += '<p class="muted ic-small-note">公司類型尚未判定，不自動填入估值方法。</p>';
    }
    html += '</section>';
    return html;
  },

  getMethodField(method, field) {
    const fields = this.methodInputModels[method];
    return Array.isArray(fields) ? fields.find(item => item.key === field) : null;
  },

  isAllowedMethodField(method, field) {
    return !!this.getMethodField(method, field);
  },

  isPercentField(method, field) {
    return this.getMethodField(method, field)?.inputKind === 'percent';
  },

  toUiInputValue(method, field, storedValue) {
    if (storedValue == null || storedValue === '') return '';
    const n = Number(storedValue);
    if (!Number.isFinite(n)) return '';
    return this.isPercentField(method, field) ? n * 100 : n;
  },

  fromUiInputValue(method, field, rawValue) {
    const raw = String(rawValue ?? '').trim();
    if (raw === '') return { ok: true, value: null };
    const n = Number(raw);
    if (!Number.isFinite(n)) {
      return { ok: false, message: `${field} 必須是有效數字，未寫入 Case` };
    }
    return {
      ok: true,
      value: this.isPercentField(method, field) ? n / 100 : n
    };
  },

  getMethodInputWarnings(method, field, storedValue) {
    if (storedValue == null || storedValue === '') return [];
    const n = Number(storedValue);
    if (!Number.isFinite(n)) return [];

    const warnings = [];
    const peFields = ['reasonablePE', 'historicalPEBear', 'historicalPEBase', 'historicalPEBull'];
    const extremePercents = [
      'ROE', 'growthRate', 'discountRate', 'terminalGrowthRate',
      'dividendGrowthRate', 'requiredReturn'
    ];

    if (field === 'requiredReturn' && n < 0) {
      warnings.push('requiredReturn 為負值');
    }
    if (field === 'discountRate' && n < 0) {
      warnings.push('discountRate 為負值');
    }
    if (peFields.includes(field) && n < 0) {
      warnings.push('PE 為負值');
    }
    if (field === 'reasonablePB' && n < 0) {
      warnings.push('PB 為負值');
    }
    if ((field === 'reasonableEVEBITDA' || field === 'reasonableEVSales') && n < 0) {
      warnings.push('估值倍數為負值');
    }
    if (extremePercents.includes(field) && Math.abs(n) > 1) {
      warnings.push('百分比絕對值超過 100%，屬極端假設');
    }
    if (field === 'sharesOutstanding' && n < 0) {
      warnings.push('股數為負值');
    }

    return warnings;
  },

  async saveMethodInputValue(caseId, method, field, rawValue) {
    if (!this.isAllowedMethodField(method, field)) {
      return { ok: false, message: 'Unsupported method or field' };
    }
    const parsed = this.fromUiInputValue(method, field, rawValue);
    if (!parsed.ok) return parsed;
    const n = parsed.value;

    const current = DataEngine.getCase(caseId);
    if (!current) return { ok: false, message: 'Investment Case not found' };

    const leaf = n == null
      ? this.emptyMethodInput()
      : {
          value: n,
          sourceType: 'user',
          researchId: null,
          period: null,
          asOf: this.today()
        };

    try {
      const res = await fetch('/api/cases', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: caseId,
          methodInput: { method, field, value: n }
        })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        await DataEngine.loadInvestmentCases();
        return { ok: true, id: caseId };
      }
      return { ok: false, message: data.message || `Failed to save ${field}` };
    } catch (_) {
      const valuation = this.ensureMethodInputs(current.valuation || this.emptyValuation());
      valuation.methodInputs[method][field] = leaf;
      current.valuation = this.applyMethodFairValues(
        valuation,
        current.valuationProfile
      );
      current.origin = current.origin || {};
      current.origin.updatedAt = this.today();
      DataEngine.upsertCase(current);
      return { ok: true, id: caseId, fallback: true };
    }
  },

  async saveCaseMarginOfSafety(caseId, rawMos) {
    const parsed = this.parseMarginOfSafety(rawMos);
    if (!parsed.ok) return parsed;

    const current = DataEngine.getCase(caseId);
    if (!current) return { ok: false, message: 'Investment Case not found' };

    try {
      const res = await fetch('/api/cases', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: caseId, marginOfSafety: parsed.value })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        await DataEngine.loadInvestmentCases();
        return { ok: true, id: caseId };
      }
      return { ok: false, message: data.message || 'Failed to save marginOfSafety' };
    } catch (_) {
      if (!current.valuation) current.valuation = this.emptyValuation();
      current.valuation.marginOfSafety = parsed.value;
      this.applyCaseLevelValuation(current.valuation, current.valuationProfile);
      current.valuation.currentPrice = null;
      current.valuation.currentDiscount = null;
      current.origin = current.origin || {};
      current.origin.updatedAt = this.today();
      DataEngine.upsertCase(current);
      return { ok: true, id: caseId, fallback: true };
    }
  },

  allowedDecisionStances() {
    return ['watch', 'pass', 'initiate', 'hold', 'reduce', 'exit', 'review'];
  },

  isPersistedDecision(decision) {
    if (!decision || typeof decision !== 'object') return false;
    if (String(decision.decision || '').trim()) return true;
    return this.allowedDecisionStances().includes(String(decision.stance || ''));
  },

  decisionJudgment(decision) {
    const text = String(decision?.decision || '').trim();
    if (text) return text;
    return String(decision?.stance || '').trim();
  },

  decisionBasedOnSnapshot(caseObj) {
    const thesis = caseObj?.thesis || {};
    const supporting = Array.isArray(thesis.supportingEvidence) ? thesis.supportingEvidence : [];
    const counter = Array.isArray(thesis.counterEvidence) ? thesis.counterEvidence : [];
    const researchIds = Array.isArray(caseObj?.researchIds) ? caseObj.researchIds.slice() : [];
    return {
      researchIds,
      supportingCount: supporting.length,
      counterCount: counter.length,
      thesisStatus: thesis.status || null
    };
  },

  buildDecision(caseObj, decisionText, reason, status) {
    const judgment = String(decisionText || '').trim();
    const next = {
      decision: judgment,
      asOf: this.today(),
      reason: String(reason || '').trim(),
      status: String(status || '').trim() || 'active',
      basedOn: this.decisionBasedOnSnapshot(caseObj)
    };
    if (this.allowedDecisionStances().includes(judgment)) next.stance = judgment;
    return next;
  },

  applyDecisionLocally(caseObj, next) {
    if (this.isPersistedDecision(caseObj.decision)) {
      const history = Array.isArray(caseObj.decisionHistory) ? caseObj.decisionHistory : [];
      history.push(caseObj.decision);
      caseObj.decisionHistory = history;
    } else if (!Array.isArray(caseObj.decisionHistory)) {
      caseObj.decisionHistory = [];
    }
    caseObj.decision = next;
    caseObj.origin = caseObj.origin || {};
    caseObj.origin.updatedAt = this.today();
    return caseObj;
  },

  formatDecisionBasedOn(basedOn) {
    const src = basedOn || {};
    const ids = Array.isArray(src.researchIds) && src.researchIds.length
      ? src.researchIds.join(', ')
      : '--';
    const supporting = src.supportingCount == null ? '--' : src.supportingCount;
    const counter = src.counterCount == null ? '--' : src.counterCount;
    return `researchIds: ${ids}; supporting: ${supporting}; counter: ${counter}; thesisStatus: ${src.thesisStatus || '--'}`;
  },

  renderDecisionRecord(decision) {
    if (!this.isPersistedDecision(decision)) return '';
    const status = String(decision.status || '').trim();
    let html = `<p>Decision: ${this.escapeHtml(this.decisionJudgment(decision))}</p>`;
    html += `<p>Reason: ${this.escapeHtml(decision.reason || '--')}</p>`;
    html += `<p>Status: ${this.escapeHtml(status || '--')}</p>`;
    html += `<p>As of: ${this.escapeHtml(decision.asOf || '--')}</p>`;
    return html;
  },

  renderDecisionHistory(items) {
    const list = Array.isArray(items) ? items.filter(item => this.isPersistedDecision(item)) : [];
    if (!list.length) return '<p>--</p>';
    return `<ul>${list.map(item => {
      const basedOn = this.formatDecisionBasedOn(item.basedOn);
      return `<li>${this.escapeHtml(item.stance)} · ${this.escapeHtml(item.asOf || '--')} · ${this.escapeHtml(item.reason || '--')} · ${this.escapeHtml(basedOn)}</li>`;
    }).join('')}</ul>`;
  },

  renderDecisionSection(caseObj) {
    const hasDecision = this.isPersistedDecision(caseObj?.decision);
    let html = '<section class="rc-subcard ic-decision-card" data-investment-decision="1">';
    html += `<div class="section-head-row">
      <h3>Investment Decision｜投資決策紀錄</h3>
      <div class="section-head-right">
        <button type="button" class="tv-btn-ai" data-case-decision-memo-btn>📝 產出決策前總檢草稿</button>
        <span class="it-badge ${hasDecision ? 'it-badge-positive' : 'it-badge-neutral'}">${hasDecision ? '已建立' : '尚未建立'}</span>
      </div>
    </div>`;
    html += '<div class="dm-panel" data-case-decision-memo-panel style="display:none"></div>';
    html += hasDecision
      ? `<div class="ic-decision-record">${this.renderDecisionRecord(caseObj.decision)}</div>`
      : '<p class="muted" data-decision-empty="1">尚未建立 Decision（最終投資決策由人工手動確認建立）。</p>';
    html += `<details class="rc-drawer rc-form-drawer"${hasDecision ? '' : ''}>
      <summary class="rc-drawer-summary"><span>✎ 建立／更新 Investment Decision</span></summary>
      <div class="rc-drawer-body rc-form-stack">
        <label class="mr-block-label">Decision<input data-case-decision-text type="text" placeholder="輸入你的判斷與立場…"></label>
        <label class="mr-block-label">Reason<textarea data-case-decision-reason rows="3" placeholder="記錄決策依據與風險前提…"></textarea></label>
        <label class="mr-block-label">Status<input data-case-decision-status type="text" value="active"></label>
        <div><button type="button" class="mr-btn-primary" data-case-decision-save>Save Decision</button></div>
      </div>
    </details>`;
    html += '</section>';
    return html;
  },

  emptyPositionPlaybook() {
    return {
      targetPosition: null,
      initialPosition: null,
      addPosition: null,
      entryTriggers: [],
      addConditions: [],
      exitConditions: [],
      monitoringItems: []
    };
  },

  positionPlaybookView(playbook) {
    const empty = this.emptyPositionPlaybook();
    if (!playbook || typeof playbook !== 'object') return empty;
    return {
      targetPosition: playbook.targetPosition == null ? null : playbook.targetPosition,
      initialPosition: playbook.initialPosition == null ? null : playbook.initialPosition,
      addPosition: playbook.addPosition == null ? null : playbook.addPosition,
      entryTriggers: Array.isArray(playbook.entryTriggers) ? playbook.entryTriggers : [],
      addConditions: Array.isArray(playbook.addConditions) ? playbook.addConditions : [],
      exitConditions: Array.isArray(playbook.exitConditions) ? playbook.exitConditions : [],
      monitoringItems: this.normalizeMonitoringItems(playbook.monitoringItems)
    };
  },

  formatPlaybookValue(value) {
    if (value == null || value === '') return '--';
    return String(value);
  },

  formatPlaybookInput(value) {
    if (value == null) return '';
    return String(value);
  },

  formatPlaybookLines(items) {
    return Array.isArray(items) ? items.join('\n') : '';
  },

  parsePlaybookLines(text) {
    return String(text || '')
      .split(/\r?\n/)
      .map(line => line.trim())
      .filter(line => line.length > 0);
  },

  normalizePlaybookText(value) {
    const text = String(value == null ? '' : value).trim();
    return text ? text : null;
  },

  hasOwnPlaybookField(obj, name) {
    return !!obj && Object.prototype.hasOwnProperty.call(obj, name);
  },

  mergePlaybookTextField(current, patch, name) {
    if (!this.hasOwnPlaybookField(patch, name)) return current;
    return this.normalizePlaybookText(patch[name]);
  },

  mergePlaybookListField(current, patch, name) {
    if (!this.hasOwnPlaybookField(patch, name)) {
      return Array.isArray(current) ? current.slice() : [];
    }
    const raw = patch[name];
    if (raw == null) return [];
    if (name === 'monitoringItems') return this.normalizeMonitoringItems(raw);
    if (Array.isArray(raw)) return raw.slice();
    return this.parsePlaybookLines(String(raw));
  },

  monitoringItemView(item) {
    if (item == null || item === '') return null;
    if (typeof item === 'string') {
      const text = item.trim();
      return text ? { text, researchId: null, legacy: true } : null;
    }
    if (typeof item === 'object') {
      const text = String(item.text == null ? '' : item.text).trim();
      if (!text) return null;
      const researchId = item.researchId == null ? null : String(item.researchId).trim();
      return { text, researchId: researchId || null, legacy: false };
    }
    const text = String(item).trim();
    return text ? { text, researchId: null, legacy: true } : null;
  },

  normalizeMonitoringItems(raw) {
    const list = raw == null ? [] : Array.isArray(raw) ? raw : [raw];
    const out = [];
    for (const item of list) {
      const view = this.monitoringItemView(item);
      if (!view) continue;
      if (view.legacy && !view.researchId) {
        out.push(view.text);
      } else {
        out.push({ text: view.text, researchId: view.researchId });
      }
    }
    return out;
  },

  canTriggerMonitoringItem(item) {
    const view = this.monitoringItemView(item);
    return !!(view && view.text && view.researchId);
  },

  buildMonitoringTriggerPayload(caseId, item) {
    if (!this.canTriggerMonitoringItem(item)) return null;
    const view = this.monitoringItemView(item);
    return {
      id: caseId,
      monitoringTrigger: {
        text: view.text,
        researchId: view.researchId
      }
    };
  },

  monitoringTriggerSuccessMessage(researchId) {
    return '已觸發重新研究：' + researchId;
  },

  async triggerMonitoringItem(caseId, item) {
    const payload = this.buildMonitoringTriggerPayload(caseId, item);
    if (!payload) {
      return { ok: false, message: 'monitoring item researchId is required' };
    }
    try {
      const res = await fetch('/api/cases', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        return {
          ok: true,
          message: this.monitoringTriggerSuccessMessage(payload.monitoringTrigger.researchId)
        };
      }
      return { ok: false, message: data.message || 'Failed to trigger research' };
    } catch (_) {
      return { ok: false, error: 'persistence_failure', message: 'Failed to trigger research' };
    }
  },

  renderMonitoringItems(items) {
    const list = Array.isArray(items) ? items : [];
    const rows = [];
    for (const item of list) {
      const view = this.monitoringItemView(item);
      if (!view) continue;
      const text = this.escapeHtml(view.text);
      if (!view.researchId) {
        rows.push(`<li>${text}</li>`);
        continue;
      }
      rows.push(
        `<li>${text} <span data-case-research-id="${this.escapeHtml(view.researchId)}">[${this.escapeHtml(view.researchId)}]</span> ` +
        `<button type="button" data-monitoring-trigger data-monitoring-text="${this.escapeHtml(view.text)}" data-monitoring-research-id="${this.escapeHtml(view.researchId)}">Trigger Research</button></li>`
      );
    }
    if (!rows.length) return '<p>--</p>';
    return `<ul>${rows.join('')}</ul>`;
  },

  formatMonitoringEditorLines(items) {
    const list = Array.isArray(items) ? items : [];
    return list.map(item => {
      const view = this.monitoringItemView(item);
      if (!view) return '';
      return view.researchId ? `${view.text} | ${view.researchId}` : view.text;
    }).filter(Boolean).join('\n');
  },

  parseMonitoringEditorLines(text) {
    return String(text || '')
      .split(/\r?\n/)
      .map(line => line.trim())
      .filter(line => line.length > 0)
      .map(line => {
        const sep = line.lastIndexOf('|');
        if (sep > 0) {
          const itemText = line.slice(0, sep).trim();
          const researchId = line.slice(sep + 1).trim();
          if (itemText && researchId) return { text: itemText, researchId };
        }
        return line;
      });
  },

  applyPositionPlaybookLocally(caseObj, patch) {
    const next = this.positionPlaybookView(caseObj.positionPlaybook);
    const src = patch && typeof patch === 'object' ? patch : {};
    next.targetPosition = this.mergePlaybookTextField(next.targetPosition, src, 'targetPosition');
    next.initialPosition = this.mergePlaybookTextField(next.initialPosition, src, 'initialPosition');
    next.addPosition = this.mergePlaybookTextField(next.addPosition, src, 'addPosition');
    next.entryTriggers = this.mergePlaybookListField(next.entryTriggers, src, 'entryTriggers');
    next.addConditions = this.mergePlaybookListField(next.addConditions, src, 'addConditions');
    next.exitConditions = this.mergePlaybookListField(next.exitConditions, src, 'exitConditions');
    next.monitoringItems = this.mergePlaybookListField(next.monitoringItems, src, 'monitoringItems');
    caseObj.positionPlaybook = next;
    caseObj.origin = caseObj.origin || {};
    caseObj.origin.updatedAt = this.today();
    return caseObj;
  },

  renderPositionPlaybook(playbook) {
    const view = this.positionPlaybookView(playbook);
    let html = '<section class="rc-subcard ic-playbook-card">';
    html += '<div class="section-head-row"><h3>Position Playbook｜部位與監控劇本</h3><span class="it-badge it-badge-neutral">部位紀律</span></div>';
    html += '<div class="ic-playbook-kpi it-num">';
    html += `<div><span class="today-meta-label">Target Position</span><strong>${this.escapeHtml(this.formatPlaybookValue(view.targetPosition))}</strong></div>`;
    html += `<div><span class="today-meta-label">Initial Position</span><strong>${this.escapeHtml(this.formatPlaybookValue(view.initialPosition))}</strong></div>`;
    html += `<div><span class="today-meta-label">Add Position</span><strong>${this.escapeHtml(this.formatPlaybookValue(view.addPosition))}</strong></div>`;
    html += '</div>';
    html += '<div class="rc-two-col">';
    html += `<div class="rc-subcard"><div class="today-meta-label">Entry Triggers</div>${this.renderStringList(view.entryTriggers)}</div>`;
    html += `<div class="rc-subcard"><div class="today-meta-label">Add / Exit Conditions</div>${this.renderStringList(view.addConditions.concat(view.exitConditions))}</div>`;
    html += '</div>';
    html += `<div class="rc-subcard" style="margin-top:8px"><div class="today-meta-label">Monitoring Items</div>${this.renderMonitoringItems(view.monitoringItems)}</div>`;
    html += '<p data-monitoring-trigger-status style="display:none"></p>';
    html += `<details class="rc-drawer rc-form-drawer">
      <summary class="rc-drawer-summary"><span>✎ 編輯 Position Playbook</span></summary>
      <div class="rc-drawer-body rc-form-stack">
        <div class="rc-two-col">
          <label class="mr-block-label">Target Position<input data-case-playbook-target type="text" value="${this.escapeHtml(this.formatPlaybookInput(view.targetPosition))}"></label>
          <label class="mr-block-label">Initial Position<input data-case-playbook-initial type="text" value="${this.escapeHtml(this.formatPlaybookInput(view.initialPosition))}"></label>
        </div>
        <label class="mr-block-label">Entry Triggers（一行一個）<textarea data-case-playbook-entry-triggers rows="3">${this.escapeHtml(this.formatPlaybookLines(view.entryTriggers))}</textarea></label>
        <label class="mr-block-label">Monitoring Items（一行一個；綁定研究卡格式：文字 | researchId）<textarea data-case-playbook-monitoring-items rows="3">${this.escapeHtml(this.formatMonitoringEditorLines(view.monitoringItems))}</textarea></label>
        <div><button type="button" class="mr-btn-primary" data-case-playbook-save>Save Position Playbook</button></div>
        <p data-case-playbook-error style="display:none"></p>
      </div>
    </details>`;
    html += '</section>';
    return html;
  },

  async saveCasePositionPlaybook(caseId, targetPosition, initialPosition, entryTriggers, monitoringItems) {
    const current = DataEngine.getCase(caseId);
    if (!current) return { ok: false, message: 'Investment Case not found' };
    const payload = {
      targetPosition: this.normalizePlaybookText(targetPosition),
      initialPosition: this.normalizePlaybookText(initialPosition),
      entryTriggers: Array.isArray(entryTriggers) ? entryTriggers : [],
      monitoringItems: this.normalizeMonitoringItems(monitoringItems)
    };
    try {
      const res = await fetch('/api/cases', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: caseId, positionPlaybook: payload })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        await DataEngine.loadInvestmentCases();
        return { ok: true, id: caseId };
      }
      return { ok: false, message: data.message || 'Failed to save Position Playbook' };
    } catch (_) {
      this.applyPositionPlaybookLocally(current, payload);
      DataEngine.upsertCase(current);
      return { ok: true, id: caseId, fallback: true };
    }
  },

  async saveCaseDecision(caseId, decisionText, reason, status) {
    const current = DataEngine.getCase(caseId);
    if (!current) return { ok: false, message: 'Investment Case not found' };
    const judgment = String(decisionText || '').trim();
    if (!judgment) return { ok: false, message: 'Decision is required' };
    const trimmed = String(reason || '').trim();
    if (!trimmed) return { ok: false, message: 'Reason is required' };

    const next = this.buildDecision(current, judgment, trimmed, status);
    try {
      const res = await fetch('/api/cases', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: caseId, decision: next })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        await DataEngine.loadInvestmentCases();
        return { ok: true, id: caseId };
      }
      return { ok: false, message: data.message || 'Failed to save Decision' };
    } catch (_) {
      this.applyDecisionLocally(current, next);
      DataEngine.upsertCase(current);
      return { ok: true, id: caseId, fallback: true };
    }
  },

  renderEvidenceList(items) {
    const list = Array.isArray(items) ? items : [];
    if (!list.length) return '<p>--</p>';
    return `<ul>${list.map(item => {
      const text = this.escapeHtml(item?.text || '--');
      const researchId = item?.researchId;
      if (!researchId) return `<li>${text}</li>`;
      return `<li>${text} <span data-case-research-id="${this.escapeHtml(researchId)}">[${this.escapeHtml(researchId)}]</span></li>`;
    }).join('')}</ul>`;
  },

  renderStringList(items) {
    const list = Array.isArray(items) ? items : [];
    if (!list.length) return '<p>--</p>';
    return `<ul>${list.map(item => `<li>${this.escapeHtml(item)}</li>`).join('')}</ul>`;
  },

  computeImpliedMultiples(valuation) {
    const price = Number(valuation?.currentPrice);
    const hasPrice = valuation?.currentPrice != null && valuation?.currentPrice !== '' && Number.isFinite(price) && price > 0;
    const mi = valuation?.methodInputs || {};
    const numVal = (m, k) => {
      const v = mi?.[m]?.[k]?.value;
      const n = Number(v);
      return (v != null && v !== '' && Number.isFinite(n)) ? n : null;
    };
    const refEps = numVal('Historical PE', 'referenceEPS');
    const fwdEps = numVal('Forward PE', 'forwardEPS');
    const bvps = numVal('PB / ROE', 'BVPS');
    return {
      ttmPE: (hasPrice && refEps && refEps > 0) ? (price / refEps) : null,
      basePE: numVal('Historical PE', 'historicalPEBase'),
      fwdPE: (hasPrice && fwdEps && fwdEps > 0) ? (price / fwdEps) : null,
      baseFwdPE: numVal('Forward PE', 'reasonablePE'),
      pb: (hasPrice && bvps && bvps > 0) ? (price / bvps) : null,
      basePB: numVal('PB / ROE', 'reasonablePB')
    };
  },

  formatFixedNum(val, digits = 2, suffix = '') {
    if (val == null || val === '' || !Number.isFinite(Number(val))) return '--';
    return Number(val).toLocaleString('en-US', {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits
    }) + suffix;
  },

  renderValuationSummaryHero(caseObj, valuation) {
    const company = caseObj.company || {};
    const currency = company.currency || '';
    const profile = caseObj.valuationProfile || this.emptyValuationProfile();
    const multiples = this.computeImpliedMultiples(valuation);
    const ensured = this.ensureMethodInputs(valuation);
    const selected = this.selectedValuationMethods(profile);
    const roleByMethod = {};
    selected.forEach(item => { roleByMethod[item.method] = item.role; });

    const discNum = valuation.currentDiscount != null && Number.isFinite(Number(valuation.currentDiscount))
      ? Number(valuation.currentDiscount)
      : null;
    const discBadgeClass = discNum == null
      ? 'it-badge-neutral'
      : (discNum >= 0 ? 'it-badge-positive' : 'it-badge-warning');
    const discCaption = discNum == null
      ? '尚未輸入現價或 Base'
      : (discNum >= 0 ? '低於 Base（具折價空間）' : '高於 Base（現價溢價）');

    const bear = valuation.bear != null && Number.isFinite(Number(valuation.bear)) ? Number(valuation.bear) : null;
    const base = valuation.base != null && Number.isFinite(Number(valuation.base)) ? Number(valuation.base) : null;
    const bull = valuation.bull != null && Number.isFinite(Number(valuation.bull)) ? Number(valuation.bull) : null;
    const cur = valuation.currentPrice != null && Number.isFinite(Number(valuation.currentPrice)) ? Number(valuation.currentPrice) : null;
    const caseNote = this.caseLevelMissingNote(profile, valuation);

    let rangeBarHtml = '';
    if (bear != null && base != null && bull != null && bull > bear) {
      const span = bull - bear;
      const clampPct = (v) => Math.max(0, Math.min(100, ((v - bear) / span) * 100));
      const basePct = clampPct(base);
      const curPct = cur != null ? clampPct(cur) : null;
      rangeBarHtml = `<div class="ic-range-track" title="Bear → Base → Bull 區間定位">
        <div class="ic-range-fill" style="width:${basePct.toFixed(1)}%"></div>
        <span class="ic-range-base-tick" style="left:${basePct.toFixed(1)}%" title="Base ${this.formatFixedNum(base)}"></span>
        ${curPct != null ? `<span class="ic-range-price-dot" style="left:${curPct.toFixed(1)}%" title="現價 ${this.formatFixedNum(cur)}"></span>` : ''}
      </div>`;
    }

    const compareMethods = Object.keys(this.methodInputModels).filter(method => {
      if (roleByMethod[method]) return true;
      const fv = this.computeOneMethodFairValue(method, ensured.methodInputs);
      return fv.bear != null || fv.base != null || fv.bull != null;
    });

    let html = '<section class="ic-val-hero" data-valuation-summary="1">';
    if (caseNote && base == null && bear == null && bull == null) {
      html += `<div class="ic-val-alert">尚未計算 Case 層級 Fair Value：${this.escapeHtml(caseNote)}</div>`;
    }

    html += '<div class="ic-kpi-grid">';

    html += `<div class="ic-kpi-card">
      <span class="rc-kpi-label">現價與折溢價</span>
      <div class="ic-kpi-primary it-num">${cur != null ? this.escapeHtml(this.formatFixedNum(cur, 2)) : '--'} <small class="muted">${this.escapeHtml(currency)}</small></div>
      <div class="ic-kpi-row">
        <span class="it-badge ${discBadgeClass} it-num">折溢價 ${this.escapeHtml(this.formatPercent(valuation.currentDiscount))}</span>
      </div>
      <span class="rc-kpi-sub">${discCaption}</span>
    </div>`;

    html += `<div class="ic-kpi-card ic-kpi-card-highlight">
      <span class="rc-kpi-label">目標價區間（${this.escapeHtml(profile.primaryMethod || '尚未指定主方法')}）</span>
      <div class="ic-kpi-primary it-num">${this.escapeHtml(this.formatCaseLevelValue(valuation.base))}</div>
      <div class="ic-scenario-mini it-num">
        <span>Bear <strong>${this.escapeHtml(this.formatCaseLevelValue(valuation.bear))}</strong></span>
        <span>Bull <strong>${this.escapeHtml(this.formatCaseLevelValue(valuation.bull))}</strong></span>
      </div>
      ${rangeBarHtml}
    </div>`;

    html += `<div class="ic-kpi-card">
      <span class="rc-kpi-label">安全邊際與買進上限（Buy Under）</span>
      <div class="ic-kpi-primary it-num">${this.escapeHtml(this.formatCaseLevelValue(valuation.buyUnder))}</div>
      <div class="ic-mos-inline">
        <span class="muted">MoS</span>
        <input class="it-num" data-case-mos type="number" min="0" max="100" step="0.01" placeholder="0.20" value="${valuation.marginOfSafety == null ? '' : this.escapeHtml(valuation.marginOfSafety)}">
        <button type="button" class="mr-btn-secondary ic-save-btn" data-case-mos-save>Save</button>
      </div>
      <span class="rc-kpi-sub it-num">目前設定：${this.escapeHtml(this.formatPercent(valuation.marginOfSafety))} 安全邊際</span>
    </div>`;

    html += `<div class="ic-kpi-card">
      <span class="rc-kpi-label">本益比 / PB 位階（現價隱含）</span>
      <div class="ic-multiples-list it-num">
        <div><span>TTM P/E</span><strong>${this.escapeHtml(this.formatFixedNum(multiples.ttmPE, 2, 'x'))}</strong><small class="muted">基準 ${this.escapeHtml(this.formatFixedNum(multiples.basePE, 1, 'x'))}</small></div>
        <div><span>Fwd P/E</span><strong>${this.escapeHtml(this.formatFixedNum(multiples.fwdPE, 2, 'x'))}</strong><small class="muted">基準 ${this.escapeHtml(this.formatFixedNum(multiples.baseFwdPE, 1, 'x'))}</small></div>
        <div><span>P/B</span><strong>${this.escapeHtml(this.formatFixedNum(multiples.pb, 2, 'x'))}</strong><small class="muted">基準 ${this.escapeHtml(this.formatFixedNum(multiples.basePB, 1, 'x'))}</small></div>
      </div>
    </div>`;

    html += '</div>';

    if (compareMethods.length) {
      html += `<div class="ic-compare-block">
        <div class="ic-compare-head">
          <span class="today-meta-label">多方法情境估值對照表（Scenario Matrix）</span>
          <span class="muted it-num">單位：${this.escapeHtml(currency || '元/股')} · 等寬對齊</span>
        </div>
        <div class="it-table-wrap">
          <table class="ic-compare-table">
            <thead>
              <tr>
                <th>估值方法</th>
                <th>角色</th>
                <th class="it-num-right">Bear（悲觀）</th>
                <th class="it-num-right">Base（基準）</th>
                <th class="it-num-right">Bull（樂觀）</th>
                <th>公式</th>
              </tr>
            </thead>
            <tbody>
              ${compareMethods.map(method => {
                const fv = this.computeOneMethodFairValue(method, ensured.methodInputs);
                const role = roleByMethod[method] || '交叉參考';
                const isPrimary = role === 'Primary Method';
                return `<tr class="${isPrimary ? 'ic-row-primary' : ''}">
                  <td><strong>${this.escapeHtml(method)}</strong></td>
                  <td><span class="it-badge ${isPrimary ? 'it-badge-info' : 'it-badge-neutral'}">${this.escapeHtml(role)}</span></td>
                  <td class="it-num it-num-right">${this.escapeHtml(this.formatFixedNum(fv.bear))}</td>
                  <td class="it-num it-num-right"><strong>${this.escapeHtml(this.formatFixedNum(fv.base))}</strong></td>
                  <td class="it-num it-num-right">${this.escapeHtml(this.formatFixedNum(fv.bull))}</td>
                  <td class="muted ic-formula-col">${this.escapeHtml(this.fairValueFormulas[method] || '--')}</td>
                </tr>`;
              }).join('')}
            </tbody>
          </table>
        </div>
      </div>`;
    }

    html += '</section>';
    return html;
  },

  async renderInvestmentCase(caseObj, container) {
    if (!container) return;
    if (!caseObj) {
      container.innerHTML = '找不到 Investment Case';
      return;
    }

    const company = caseObj.company || {};
    const thesis = caseObj.thesis || {};
    const valuation = caseObj.valuation || this.emptyValuation();
    this.applyMethodFairValues(valuation, caseObj.valuationProfile);
    const researchIds = Array.isArray(caseObj.researchIds) ? caseObj.researchIds : [];
    const companyLine = [company.name, company.ticker && `(${company.ticker})`, company.exchange, company.currency]
      .filter(Boolean)
      .join(' ');

    const researchItems = [];
    for (const researchId of researchIds) {
      const title = await this.researchTitle(researchId);
      researchItems.push(
        `<li class="rc-related-pill" data-case-research-id="${this.escapeHtml(researchId)}">${this.escapeHtml(title)} →</li>`
      );
    }

    const layerThesis = caseObj.thesisId ? await this.loadThesis(caseObj.thesisId) : null;
    const theses = layerThesis ? [] : await this.listTheses();
    const chainCases = [caseObj];
    let gateCard = { researchConclusion: null, thesisId: caseObj.thesisId || null };
    let gateSources = [];
    if (researchIds[0]) {
      try {
        const cardRes = await fetch(`research/${encodeURIComponent(researchIds[0])}/card.json`);
        if (cardRes.ok) gateCard = await cardRes.json();
        const srcRes = await fetch(`research/${encodeURIComponent(researchIds[0])}/sources.json`);
        if (srcRes.ok) gateSources = this.parseJsonArray(await srcRes.json(), 'sources');
      } catch (_) {}
    }
    const gate = this.integrityGateView(gateCard, gateSources, layerThesis);

    let html = '<div class="ic-dossier">';

    html += '<header class="rc-detail-header">';
    html += `<div class="rc-detail-title-row"><h3>${this.escapeHtml(caseObj.title || caseObj.id)}</h3>`;
    html += `<div class="rc-detail-meta it-num muted">${this.escapeHtml(companyLine || '--')} · 更新：${this.escapeHtml(caseObj.origin?.updatedAt || '--')}</div></div>`;
    html += '<div class="rc-tag-strip">';
    if (company.ticker) {
      html += `<span class="it-badge rc-badge-ticker it-num">${this.escapeHtml(company.ticker)}</span>`;
    }
    html += `<span class="it-badge it-badge-neutral">狀態：${this.escapeHtml(caseObj.status || 'draft')}</span>`;
    if (caseObj.valuationProfile?.companyType) {
      html += `<span class="it-badge it-badge-info">${this.escapeHtml(caseObj.valuationProfile.companyType)}</span>`;
    }
    if (thesis.duration) {
      html += `<span class="rc-tag-pill">週期：${this.escapeHtml(thesis.duration)}</span>`;
    }
    html += '</div>';
    if (researchItems.length) {
      html += `<div class="ic-linked-research"><span class="today-meta-label">關聯研究卡</span><ul class="rc-related-pills">${researchItems.join('')}</ul></div>`;
    }
    html += '</header>';

    html += this.renderValuationSummaryHero(caseObj, valuation);
    html += this.renderValuationProfile(caseObj.valuationProfile);
    html += this.renderValuationInputs(caseObj.valuationProfile, valuation, caseObj.researchIds);

    html += `<details class="rc-drawer" open>
      <summary class="rc-drawer-summary"><span>投資假設、正反證據與 Kill Criteria（Thesis & Working Notes）</span><span class="it-badge ${this.statusBadgeTone(layerThesis?.status || thesis.status)}">${this.escapeHtml(layerThesis?.status || thesis.status || 'forming')}</span></summary>
      <div class="rc-drawer-body rc-core-section">
        <div class="rc-two-col">
          <div class="rc-subcard rc-thesis-panel">
            <div class="today-meta-label">Thesis Layer</div>
            ${layerThesis
              ? `<div class="rc-thesis-head"><strong data-case-thesis-id="${this.escapeHtml(layerThesis.thesisId)}">${this.escapeHtml(layerThesis.title || layerThesis.thesisId)}</strong><span class="it-badge ${this.statusBadgeTone(layerThesis.status)}">Status: ${this.escapeHtml(layerThesis.status || '--')}</span></div>
                 <p class="rc-core-text">${this.escapeHtml(layerThesis.thesis || '--')}</p>
                 <p class="muted rc-small-meta">Source: <code>data/theses/${this.escapeHtml(layerThesis.thesisId)}.json</code></p>`
              : `<p class="muted" data-case-thesis-id="">尚未連結 Thesis</p>
                 <div class="rc-inline-actions">
                   <select data-case-existing-thesis><option value="">選擇既有 Thesis</option>${theses.map(item =>
                     `<option value="${this.escapeHtml(item.thesisId)}">${this.escapeHtml(item.title || item.thesisId)}</option>`
                   ).join('')}</select>
                   <button type="button" class="mr-btn-secondary" data-case-link-thesis>連結 Thesis</button>
                 </div>`}
          </div>
          ${this.renderIntegrityGate(gate)}
        </div>
        ${this.renderTraceChain(layerThesis, chainCases)}

        <div class="rc-subcard">
          <div class="today-meta-label">Case working notes（狀態：${this.escapeHtml(thesis.status || '--')}）</div>
          <p class="rc-core-text">${this.escapeHtml(thesis.thesis || '--')}</p>
        </div>

        <div class="rc-two-col">
          <div class="rc-subcard"><div class="today-meta-label">Growth Drivers（成長動能）</div>${this.renderStringList(thesis.growthDrivers)}</div>
          <div class="rc-subcard"><div class="today-meta-label">Competitive Advantage（競爭優勢）</div><p class="rc-core-text">${this.escapeHtml(thesis.competitiveAdvantage || '--')}</p></div>
        </div>
        <div class="rc-subcard">
          <div class="today-meta-label">Earnings Translation（獲利與現金流轉化）</div>
          <p class="rc-core-text">${this.escapeHtml(thesis.earningsTranslation || '--')}</p>
        </div>
        <div class="rc-two-col">
          <div class="rc-subcard rc-evidence-support"><div class="today-meta-label">Supporting Evidence（支持證據）</div>${this.renderEvidenceList(thesis.supportingEvidence)}</div>
          <div class="rc-subcard rc-evidence-counter"><div class="today-meta-label">Counter Evidence（反方證據）</div>${this.renderEvidenceList(thesis.counterEvidence)}</div>
        </div>
        <div class="rc-two-col">
          <div class="rc-subcard"><div class="today-meta-label">To Be Verified（待驗證項目）</div>${this.renderEvidenceList(thesis.toBeVerified)}</div>
          <div class="rc-subcard rc-evidence-counter"><div class="today-meta-label">Kill Criteria（假設失效條件）</div>${this.renderStringList(thesis.killCriteria)}</div>
        </div>
      </div>
    </details>`;

    html += this.renderDecisionSection(caseObj);
    html += '<p data-case-decision-error style="display:none"></p>';
    html += this.renderPositionPlaybook(caseObj.positionPlaybook);

    html += '</div>';
    container.innerHTML = html;

    container.querySelectorAll('[data-case-research-id]').forEach(el => {
      el.style.cursor = 'pointer';
      el.onclick = () => {
        if (typeof openResearchCard === 'function') {
          showPage('cards');
          openResearchCard(el.dataset.caseResearchId, document.getElementById('card'), {
            resetPath: true,
            fromPage: 'cases'
          });
        }
      };
    });

    const linkCaseThesisBtn = container.querySelector('[data-case-link-thesis]');
    const caseThesisSelect = container.querySelector('[data-case-existing-thesis]');
    if (linkCaseThesisBtn) {
      linkCaseThesisBtn.onclick = async () => {
        const selected = (caseThesisSelect?.value || '').trim();
        if (!selected) {
          window.alert('請先選擇既有 Thesis');
          return;
        }
        const result = await this.persistCaseThesisId(caseObj.id, selected);
        if (result.cancelled) {
          window.alert(result.message);
          return;
        }
        if (!result.ok) {
          window.alert(result.message || 'Failed to link Thesis');
          return;
        }
        await this.renderInvestmentCase(DataEngine.getCase(caseObj.id), container);
      };
    }

    const typeSelect = container.querySelector('[data-case-company-type]');
    if (typeSelect) {
      typeSelect.onchange = async () => {
        const result = await this.saveCaseCompanyType(caseObj.id, typeSelect.value);
        if (!result.ok) {
          window.alert(result.message || 'Failed to save companyType');
          return;
        }
        await this.renderInvestmentCase(DataEngine.getCase(caseObj.id), container);
      };
    }

    const confirmBtn = container.querySelector('[data-case-confirm-profile]');
    if (confirmBtn) {
      confirmBtn.onclick = async () => {
        const result = await this.confirmCaseValuationProfile(caseObj.id);
        if (!result.ok) {
          window.alert(result.message || 'Failed to confirm valuationProfile');
          return;
        }
        await this.renderInvestmentCase(DataEngine.getCase(caseObj.id), container);
      };
    }

    container.querySelectorAll('[data-method-save]').forEach(btn => {
      btn.onclick = async () => {
        const token = btn.dataset.methodSave || '';
        const sep = token.indexOf('::');
        if (sep < 0) return;
        const method = token.slice(0, sep);
        const field = token.slice(sep + 2);
        const input = container.querySelector(`[data-method-value="${token}"]`);
        const result = await this.saveMethodInputValue(caseObj.id, method, field, input?.value);
        if (!result.ok) {
          window.alert(result.message || `Failed to save ${field}`);
          return;
        }
        await this.renderInvestmentCase(DataEngine.getCase(caseObj.id), container);
      };
    });

    const saveMosBtn = container.querySelector('[data-case-mos-save]');
    const mosInput = container.querySelector('[data-case-mos]');
    if (saveMosBtn && mosInput) {
      saveMosBtn.onclick = async () => {
        const result = await this.saveCaseMarginOfSafety(caseObj.id, mosInput.value);
        if (!result.ok) {
          window.alert(result.message || 'Failed to save marginOfSafety');
          return;
        }
        await this.renderInvestmentCase(DataEngine.getCase(caseObj.id), container);
      };
    }

    const saveDecisionBtn = container.querySelector('[data-case-decision-save]');
    const decisionInput = container.querySelector('[data-case-decision-text]');
    const reasonInput = container.querySelector('[data-case-decision-reason]');
    const statusInput = container.querySelector('[data-case-decision-status]');
    const decisionError = container.querySelector('[data-case-decision-error]');
    if (saveDecisionBtn && decisionInput && reasonInput) {
      saveDecisionBtn.onclick = async () => {
        const judgment = decisionInput.value;
        const reason = reasonInput.value;
        const status = statusInput ? statusInput.value : 'active';
        if (decisionError) {
          decisionError.style.display = 'none';
          decisionError.textContent = '';
        }
        if (!String(judgment || '').trim()) {
          if (decisionError) {
            decisionError.textContent = 'Decision 必填';
            decisionError.style.display = '';
          }
          return;
        }
        if (!String(reason || '').trim()) {
          if (decisionError) {
            decisionError.textContent = 'Reason 必填';
            decisionError.style.display = '';
          }
          return;
        }
        const confirmed = window.confirm(
          '確定儲存 Investment Decision？\n按「確定」後才會寫入 Investment Case。\n按「取消」則不會寫入。'
        );
        if (!confirmed) {
          window.alert('已取消，未寫入 Decision');
          return;
        }
        const result = await this.saveCaseDecision(caseObj.id, judgment, reason, status);
        if (!result.ok) {
          window.alert(result.message || 'Failed to save Decision');
          return;
        }
        await this.renderInvestmentCase(DataEngine.getCase(caseObj.id), container);
      };
    }

    if (typeof DecisionMemoUI !== 'undefined' && DecisionMemoUI.bindToCaseContainer) {
      DecisionMemoUI.bindToCaseContainer(caseObj, container);
    }

    const savePlaybookBtn = container.querySelector('[data-case-playbook-save]');
    const targetInput = container.querySelector('[data-case-playbook-target]');
    const initialInput = container.querySelector('[data-case-playbook-initial]');
    const entryInput = container.querySelector('[data-case-playbook-entry-triggers]');
    const monitoringInput = container.querySelector('[data-case-playbook-monitoring-items]');
    const playbookError = container.querySelector('[data-case-playbook-error]');
    const triggerStatus = container.querySelector('[data-monitoring-trigger-status]');
    container.querySelectorAll('[data-monitoring-trigger]').forEach(btn => {
      btn.onclick = async (event) => {
        event.preventDefault();
        event.stopPropagation();
        const item = {
          text: btn.dataset.monitoringText || '',
          researchId: btn.dataset.monitoringResearchId || ''
        };
        if (!this.canTriggerMonitoringItem(item)) return;
        if (triggerStatus) {
          triggerStatus.style.display = 'none';
          triggerStatus.textContent = '';
        }
        btn.disabled = true;
        const result = await this.triggerMonitoringItem(caseObj.id, item);
        btn.disabled = false;
        if (triggerStatus) {
          triggerStatus.textContent = result.message || (result.ok ? this.monitoringTriggerSuccessMessage(item.researchId) : 'Failed to trigger research');
          triggerStatus.style.display = '';
        }
      };
    });
    if (savePlaybookBtn && targetInput && initialInput && entryInput && monitoringInput) {
      savePlaybookBtn.onclick = async () => {
        if (playbookError) {
          playbookError.style.display = 'none';
          playbookError.textContent = '';
        }
        const result = await this.saveCasePositionPlaybook(
          caseObj.id,
          targetInput.value,
          initialInput.value,
          this.parsePlaybookLines(entryInput.value),
          this.parseMonitoringEditorLines(monitoringInput.value)
        );
        if (!result.ok) {
          if (playbookError) {
            playbookError.textContent = result.message || 'Failed to save Position Playbook';
            playbookError.style.display = '';
          }
          return;
        }
        await this.renderInvestmentCase(DataEngine.getCase(caseObj.id), container);
      };
    }
  },

  cardTitle(id) {
    return this.researchCache[id]?.card?.title
      ?? DataEngine.researchCards[id]?.title
      ?? DataEngine.investmentThesis?.cards?.[id]?.title
      ?? id;
  }
};
