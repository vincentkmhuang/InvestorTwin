const DataEngine = {
  morningBrief: null,
  morningBriefHome: null,
  opportunityRadar: null,
  investmentThesis: null,
  investmentCases: null,
  researchCards: {},
  morningBriefAvailable: false,
  morningBriefUpdateStatus: null,
  morningBriefTaskDefinition: null,

  // Must equal scripts/morning-brief-task.definition.json; used only when that file cannot be read.
  MORNING_BRIEF_SCHEDULE_FALLBACK: { triggerAt: '08:00', expectedTimeZoneId: 'Taipei Standard Time', executionTimeLimitMinutes: 30 },
  // Fixed offsets: only zones without daylight saving may be listed.
  MORNING_BRIEF_TZ_OFFSET_MINUTES: { 'Taipei Standard Time': 480 },
  MORNING_BRIEF_FRESHNESS_STATUSES: ['FRESH', 'NO_NEW_NEWS', 'STALE', 'INCOMPLETE'],
  REVA2_MISSING: '找不到可靠資料／待確認',
  REVA2_DISCLAIMER: '僅作資訊整理，不構成投資建議',
  REVA2_MARKET_TABLE_SPEC: [
    { id: 'Dow', name: '道瓊工業指數' },
    { id: 'S&P 500', name: 'S&P 500指數' },
    { id: 'Nasdaq', name: 'Nasdaq指數' },
    { id: 'SOX', name: 'SOX 費城半導體指數' },
    { id: 'TAIEX', name: '台灣加權指數' },
    { id: 'WTI', name: 'WTI 西德州原油期貨' },
    { id: 'Brent', name: 'Brent 布蘭特原油期貨' },
    { id: 'Gold', name: '黃金現貨' },
    { id: 'Bitcoin', name: 'Bitcoin 價格（幣安）' },
    { id: 'US10Y', name: '美國 10 年期公債殖利率' }
  ],

  emptyCaseStore() {
    return { schemaVersion: '1.0', updated: null, cases: [] };
  },

  async init() {
    const [morningBrief, opportunityRadar, investmentThesis, investmentCases] = await Promise.all([
      fetch('data/morning-brief.json?t=' + Date.now()).then(r => r.json()),
      fetch('data/opportunity-radar.json').then(r => r.json()),
      fetch('data/investment-thesis.json').then(r => r.json()),
      fetch('data/investment-cases.json')
        .then(r => r.ok ? r.json() : this.emptyCaseStore())
        .catch(() => this.emptyCaseStore())
    ]);
    this.morningBrief = this.normalizeMorningBrief(morningBrief);
    this.morningBriefHome = this.morningBrief;
    this.morningBriefAvailable = true;
    this.opportunityRadar = opportunityRadar;
    this.investmentThesis = investmentThesis;
    this.investmentCases = investmentCases && Array.isArray(investmentCases.cases)
      ? investmentCases
      : this.emptyCaseStore();
  },

  async loadInvestmentCases() {
    try {
      const response = await fetch('data/investment-cases.json?t=' + Date.now());
      this.investmentCases = response.ok
        ? await response.json()
        : this.emptyCaseStore();
    } catch (_) {
      if (!this.investmentCases) this.investmentCases = this.emptyCaseStore();
    }
    if (!Array.isArray(this.investmentCases.cases)) this.investmentCases.cases = [];
    return this.investmentCases;
  },

  getCases() {
    return Array.isArray(this.investmentCases?.cases) ? this.investmentCases.cases : [];
  },

  getCase(id) {
    return this.getCases().find(item => item.id === id) ?? null;
  },

  findCasesByResearchId(researchId) {
    return this.getCases().filter(item =>
      Array.isArray(item.researchIds) && item.researchIds.includes(researchId)
    );
  },

  findCasesByThesisId(thesisId) {
    if (!thesisId) return [];
    return this.getCases().filter(item => item && item.thesisId === thesisId);
  },

  upsertCase(caseObj) {
    if (!this.investmentCases) this.investmentCases = this.emptyCaseStore();
    if (!Array.isArray(this.investmentCases.cases)) this.investmentCases.cases = [];
    const index = this.investmentCases.cases.findIndex(item => item.id === caseObj.id);
    if (index >= 0) this.investmentCases.cases[index] = caseObj;
    else this.investmentCases.cases.push(caseObj);
    return caseObj;
  },

  async loadMorningBrief() {
    const fetchJson = async (path) => {
      try {
        const response = await fetch(path + '?t=' + Date.now());
        if (!response.ok) return null;
        const body = await response.json();
        return body && typeof body === 'object' && !Array.isArray(body) ? body : null;
      } catch (_) {
        return null;
      }
    };
    const [brief, updateStatus, taskDefinition] = await Promise.all([
      fetchJson('data/morning-brief.json'),
      fetchJson('data/morning-brief-update-status.json'),
      fetchJson('scripts/morning-brief-task.definition.json')
    ]);
    this.morningBriefAvailable = !!brief;
    this.morningBriefHome = brief ? this.normalizeMorningBrief(brief) : this.emptyMorningBrief();
    this.morningBriefUpdateStatus = updateStatus;
    this.morningBriefTaskDefinition = taskDefinition;
    this.morningBrief = this.morningBriefHome;
    return this.morningBriefHome;
  },

  currentTime() {
    return new Date();
  },

  morningBriefSchedule(taskDefinition) {
    const fallback = { ...this.MORNING_BRIEF_SCHEDULE_FALLBACK, source: 'fallback' };
    const trigger = taskDefinition && taskDefinition.trigger;
    const settings = taskDefinition && taskDefinition.settings;
    if (!trigger || !settings) return fallback;
    const triggerAt = String(trigger.at || '');
    const zone = String(trigger.expectedTimeZoneId || '');
    const limit = Number(settings.executionTimeLimitMinutes);
    if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(triggerAt)
      || !Object.prototype.hasOwnProperty.call(this.MORNING_BRIEF_TZ_OFFSET_MINUTES, zone)
      || !Number.isFinite(limit) || limit < 0) {
      return fallback;
    }
    return { triggerAt, expectedTimeZoneId: zone, executionTimeLimitMinutes: limit, source: 'definition' };
  },

  // Brief date of the latest scheduled run whose deadline (trigger + execution limit) has passed.
  expectedMorningBriefDate(now, schedule) {
    const offset = this.MORNING_BRIEF_TZ_OFFSET_MINUTES[schedule.expectedTimeZoneId];
    const nowMs = now instanceof Date ? now.getTime() : NaN;
    if (offset == null || !Number.isFinite(nowMs)) return null;
    const [hh, mm] = schedule.triggerAt.split(':').map(Number);
    const zoned = new Date(nowMs + offset * 60000);
    const zonedMidnight = Date.UTC(zoned.getUTCFullYear(), zoned.getUTCMonth(), zoned.getUTCDate());
    const limitMs = schedule.executionTimeLimitMinutes * 60000;
    for (let daysBack = 0; daysBack <= 3; daysBack += 1) {
      const triggerMs = zonedMidnight - daysBack * 86400000 + (hh * 60 + mm - offset) * 60000;
      if (triggerMs + limitMs <= nowMs) return new Date(triggerMs).toISOString().slice(0, 10);
    }
    return null;
  },

  resolveBriefFreshnessDisplay({ brief, available, updateStatus, taskDefinition, now }) {
    const expectedBriefDate = this.expectedMorningBriefDate(now, this.morningBriefSchedule(taskDefinition));
    const briefDate = available && brief && brief.date ? String(brief.date) : null;
    const isoDay = /^\d{4}-\d{2}-\d{2}$/;
    const lagDays = briefDate && expectedBriefDate && isoDay.test(briefDate)
      ? Math.max(0, Math.round((Date.parse(expectedBriefDate) - Date.parse(briefDate)) / 86400000))
      : null;
    const result = (status, reason) => ({ status, reason, briefDate, expectedBriefDate, lagDays });

    if (!available || !brief) return result('INCOMPLETE', 'brief_unavailable');
    if (updateStatus && updateStatus.ok === false) {
      const failed = updateStatus.freshness && updateStatus.freshness.status;
      const stage = String(updateStatus.stage || 'unknown');
      return result(failed === 'STALE' || failed === 'INCOMPLETE' ? failed : 'INCOMPLETE', 'update_failed:' + stage);
    }
    if (!briefDate || (expectedBriefDate && briefDate < expectedBriefDate)) {
      return result('INCOMPLETE', 'update_not_run');
    }
    const canonical = brief.freshness && brief.freshness.status;
    if (!this.MORNING_BRIEF_FRESHNESS_STATUSES.includes(canonical)) return result('INCOMPLETE', 'freshness_missing');
    const reasons = { FRESH: 'fresh', NO_NEW_NEWS: 'no_new_news', STALE: 'freshness_stale', INCOMPLETE: 'freshness_incomplete' };
    return result(canonical, reasons[canonical]);
  },

  morningBriefFreshnessReasonText(display) {
    const reason = String(display.reason || '');
    if (reason.startsWith('update_failed:')) {
      return '最近一次更新失敗（階段：' + reason.slice('update_failed:'.length) + '），以下保留舊 Brief 內容';
    }
    const texts = {
      update_not_run: '排程更新尚未執行或未成功完成，以下保留舊 Brief 內容',
      freshness_missing: 'Brief 缺少新鮮度標記，無法確認是否為最新',
      freshness_stale: '新聞內容已超過新鮮度窗口',
      freshness_incomplete: '資料完整性無法確認',
      brief_unavailable: '無法讀取 Brief',
      no_new_news: '新聞來源已確認今日沒有新新聞'
    };
    return texts[reason] || reason;
  },

  renderMorningBriefFreshness(display) {
    const dateEl = document.getElementById('morningBriefDate');
    const anchor = dateEl && dateEl.closest('.morning-brief-date');
    if (!anchor) return null;
    let banner = document.getElementById('morningBriefFreshness');
    if (!banner) {
      banner = document.createElement('div');
      banner.id = 'morningBriefFreshness';
      anchor.insertAdjacentElement('afterend', banner);
    }
    banner.dataset.status = display.status;
    banner.dataset.reason = display.reason;
    banner.dataset.briefDate = display.briefDate || '';
    banner.dataset.expectedBriefDate = display.expectedBriefDate || '';
    if (display.status === 'FRESH') {
      banner.className = 'morning-brief-freshness';
      banner.hidden = true;
      banner.removeAttribute('role');
      banner.textContent = '';
      return banner;
    }
    const warn = display.status === 'STALE' || display.status === 'INCOMPLETE';
    const reasonText = this.morningBriefFreshnessReasonText(display);
    banner.hidden = false;
    banner.className = 'morning-brief-freshness ' + (warn ? 'morning-brief-freshness-warn' : 'morning-brief-freshness-info');
    if (warn) banner.setAttribute('role', 'alert');
    else banner.removeAttribute('role');
    if (!warn) {
      banner.textContent = `${reasonText}（Brief 日期：${display.briefDate || '--'}）`;
      return banner;
    }
    const lag = display.lagDays > 0 ? `（落後 ${display.lagDays} 天）` : '';
    banner.textContent = `此 Brief 不是最新狀態（${display.status}）：${reasonText}。`
      + `目前 Brief 日期：${display.briefDate || '--'}；應有日期：${display.expectedBriefDate || '--'}${lag}；原因：${display.reason}`;
    return banner;
  },

  emptyRevA2() {
    return {
      spec: null,
      marketCoreSummary: null,
      marketTable: [],
      macroView: { observations: [], myInterpretation: null },
      taiwanTop5: { items: [], note: null },
      globalTop5: { items: [], note: null },
      upcomingNotes: { items: [], note: null }
    };
  },

  emptyMorningBrief() {
    return {
      date: null,
      executiveSummary: null,
      summary: null,
      macroDecisionLens: [],
      marketTemperature: {},
      marketTemperatureNote: null,
      globalMarketAndNews: { summary: null, items: [] },
      taiwanMarketAndNews: { summary: null, items: [] },
      aiIndustryHighlights: [],
      upcomingEvents: [],
      today3Things: [],
      opportunityRadar: [],
      opportunityRadarException: false,
      freshness: null,
      revA2: this.emptyRevA2()
    };
  },

  researchLinkId(item) {
    if (item == null) return null;
    if (typeof item === 'string') {
      const id = item.trim();
      return id || null;
    }
    if (typeof item !== 'object') return null;
    const raw = item.researchId != null ? item.researchId : item.cardRef;
    const id = String(raw == null ? '' : raw).trim();
    return id || null;
  },

  normalizeNewsGroup(raw, legacySummary, legacyItems) {
    if (raw && typeof raw === 'object' && !Array.isArray(raw)) {
      const items = Array.isArray(raw.items) ? raw.items : (Array.isArray(raw.news) ? raw.news : []);
      const summary = raw.summary != null ? String(raw.summary) : (legacySummary != null ? String(legacySummary) : null);
      return { summary, items };
    }
    return {
      summary: legacySummary == null ? null : String(legacySummary),
      items: Array.isArray(legacyItems) ? legacyItems : []
    };
  },

  normalizeMorningBrief(raw) {
    const empty = this.emptyMorningBrief();
    if (!raw || typeof raw !== 'object') return empty;
    const executiveSummary = raw.executiveSummary != null
      ? String(raw.executiveSummary)
      : (raw.summary != null ? String(raw.summary) : null);
    return {
      date: raw.date == null ? null : String(raw.date).trim() || null,
      executiveSummary,
      summary: raw.summary != null ? String(raw.summary) : executiveSummary,
      macroDecisionLens: Array.isArray(raw.macroDecisionLens)
        ? raw.macroDecisionLens
        : (Array.isArray(raw.topThings) ? raw.topThings : []),
      marketTemperature: raw.marketTemperature && typeof raw.marketTemperature === 'object'
        ? raw.marketTemperature
        : {},
      marketTemperatureNote: raw.marketTemperatureNote != null
        ? String(raw.marketTemperatureNote)
        : null,
      globalMarketAndNews: this.normalizeNewsGroup(raw.globalMarketAndNews, raw.globalMarket, raw.globalNews),
      taiwanMarketAndNews: this.normalizeNewsGroup(raw.taiwanMarketAndNews, raw.taiwanMarket, raw.taiwanNews),
      aiIndustryHighlights: Array.isArray(raw.aiIndustryHighlights)
        ? raw.aiIndustryHighlights
        : (Array.isArray(raw.aiHighlights) ? raw.aiHighlights : []),
      upcomingEvents: Array.isArray(raw.upcomingEvents) ? raw.upcomingEvents : [],
      today3Things: Array.isArray(raw.today3Things)
        ? raw.today3Things
        : (Array.isArray(raw.todaysThreeThings) ? raw.todaysThreeThings : []),
      opportunityRadar: Array.isArray(raw.opportunityRadar) ? raw.opportunityRadar : [],
      opportunityRadarException: raw.opportunityRadarException === true,
      freshness: raw.freshness && typeof raw.freshness === 'object' && !Array.isArray(raw.freshness)
        ? raw.freshness
        : null,
      aiMeta: raw.aiMeta && typeof raw.aiMeta === 'object' && !Array.isArray(raw.aiMeta)
        ? raw.aiMeta
        : null,
      revA2: this.normalizeRevA2(raw.revA2)
    };
  },

  normalizeRevA2NewsBlock(raw) {
    if (Array.isArray(raw)) {
      return {
        items: raw.filter((item) => item && typeof item === 'object' && !Array.isArray(item)),
        note: null
      };
    }
    if (raw && typeof raw === 'object') {
      return {
        items: Array.isArray(raw.items)
          ? raw.items.filter((item) => item && typeof item === 'object' && !Array.isArray(item))
          : [],
        note: raw.note != null && String(raw.note).trim() ? String(raw.note) : null
      };
    }
    return { items: [], note: null };
  },

  normalizeRevA2(raw) {
    const empty = this.emptyRevA2();
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return empty;
    let macroView = empty.macroView;
    if (Array.isArray(raw.macroView)) {
      macroView = { dimensions: [], causalChain: null, observations: raw.macroView, myInterpretation: null };
    } else if (raw.macroView && typeof raw.macroView === 'object') {
      macroView = {
        dimensions: Array.isArray(raw.macroView.dimensions)
          ? raw.macroView.dimensions.filter((d) => d && typeof d === 'object')
          : [],
        causalChain: raw.macroView.causalChain != null && String(raw.macroView.causalChain).trim()
          ? String(raw.macroView.causalChain).trim()
          : null,
        observations: Array.isArray(raw.macroView.observations) ? raw.macroView.observations : [],
        myInterpretation: raw.macroView.myInterpretation != null
          ? String(raw.macroView.myInterpretation)
          : null
      };
    }
    let upcomingNotes = empty.upcomingNotes;
    if (Array.isArray(raw.upcomingNotes)) {
      upcomingNotes = this.normalizeRevA2NewsBlock(raw.upcomingNotes);
    } else if (raw.upcomingNotes && typeof raw.upcomingNotes === 'object') {
      upcomingNotes = this.normalizeRevA2NewsBlock(raw.upcomingNotes);
      if (raw.upcomingNotes.watchReminder != null && String(raw.upcomingNotes.watchReminder).trim()) {
        upcomingNotes.watchReminder = String(raw.upcomingNotes.watchReminder).trim();
      }
      if (raw.upcomingNotes.disclaimer != null && String(raw.upcomingNotes.disclaimer).trim()) {
        upcomingNotes.disclaimer = String(raw.upcomingNotes.disclaimer).trim();
      }
    }
    return {
      spec: raw.spec != null && String(raw.spec).trim() ? String(raw.spec) : empty.spec,
      version: raw.version != null && String(raw.version).trim() ? String(raw.version).trim() : null,
      marketCoreSummary: raw.marketCoreSummary != null ? String(raw.marketCoreSummary) : null,
      marketTable: Array.isArray(raw.marketTable)
        ? raw.marketTable.filter((row) => row && typeof row === 'object' && !Array.isArray(row))
        : [],
      macroView,
      taiwanTop5: this.normalizeRevA2NewsBlock(raw.taiwanTop5),
      globalTop5: this.normalizeRevA2NewsBlock(raw.globalTop5),
      upcomingNotes
    };
  },

  reva2Display(value) {
    const text = value == null ? '' : String(value).trim();
    if (!text || text.toUpperCase() === 'UNKNOWN' || text === '--') return this.REVA2_MISSING;
    return text;
  },

  resolveRevA2MarketTable(brief) {
    const rev = (brief && brief.revA2) || this.emptyRevA2();
    const byId = {};
    (rev.marketTable || []).forEach((row) => {
      const id = String(row && row.id != null ? row.id : '').trim();
      if (id) byId[id] = row;
    });
    const temp = (brief && brief.marketTemperature) || {};
    return this.REVA2_MARKET_TABLE_SPEC.map((spec) => {
      const row = byId[spec.id] || {};
      const snap = temp[spec.id] && typeof temp[spec.id] === 'object' ? temp[spec.id] : {};
      return {
        id: spec.id,
        name: String(row.name || spec.name),
        value: row.value != null ? row.value : snap.value,
        changeDoD: row.changeDoD != null ? row.changeDoD : snap.changeDoD,
        asOf: row.asOf != null ? row.asOf : snap.asOf,
        source: row.source
      };
    });
  },

  mapLegacyNewsToRevA2(item) {
    if (!item || typeof item !== 'object') {
      return {
        title: this.REVA2_MISSING,
        source: this.REVA2_MISSING,
        when: this.REVA2_MISSING,
        summary: this.REVA2_MISSING,
        impact: this.REVA2_MISSING
      };
    }
    const title = String(item.title || '').trim().split('\n')[0].trim();
    return {
      title: item.newsTitle || title,
      source: item.source,
      when: item.publishedTime || item.when,
      summary: item.whatHappened || item.summary,
      impact: item.whyItMatters || item.impact
    };
  },

  renderRevA2Empty(listEl, text) {
    if (!listEl) return;
    listEl.innerHTML = '';
    const li = document.createElement('li');
    li.className = 'morning-brief-static brief-scan-empty';
    li.textContent = text || this.REVA2_MISSING;
    listEl.appendChild(li);
  },

  renderRevA2CoreSummary(data) {
    const el = document.getElementById('morningRevA2CoreSummary');
    if (el) {
      const rev = (data && data.revA2) || this.emptyRevA2();
      const text = String(
        rev.marketCoreSummary
        || (data && data.executiveSummary)
        || (data && data.summary)
        || ''
      ).trim();
      el.innerHTML = '';
      if (!text) {
        const p = document.createElement('p');
        p.className = 'brief-core-lead muted';
        p.textContent = this.REVA2_MISSING;
        el.appendChild(p);
      } else {
        const blocks = text.split(/\n\s*\n+/).map((s) => s.trim()).filter(Boolean);
        const leadParts = [];
        const focusItems = [];
        blocks.forEach((blk) => {
          const m = blk.match(/^(台灣焦點|全球焦點|市場焦點|關鍵焦點)[：:]\s*([\s\S]+)$/);
          if (m) {
            focusItems.push({ label: m[1], body: m[2].trim() });
          } else {
            leadParts.push(blk);
          }
        });
        leadParts.forEach((part) => {
          const p = document.createElement('p');
          p.className = 'brief-core-lead';
          p.textContent = part;
          el.appendChild(p);
        });
        if (focusItems.length) {
          const grid = document.createElement('div');
          grid.className = 'brief-focus-grid';
          focusItems.forEach((item) => {
            const card = document.createElement('div');
            card.className = 'brief-focus-card';
            const tag = document.createElement('span');
            tag.className = item.label.includes('台灣')
              ? 'it-badge it-badge-info brief-focus-tag'
              : 'it-badge it-badge-neutral brief-focus-tag';
            tag.textContent = item.label;
            const body = document.createElement('p');
            body.className = 'brief-focus-body';
            body.textContent = item.body;
            card.appendChild(tag);
            card.appendChild(body);
            grid.appendChild(card);
          });
          el.appendChild(grid);
        }
      }
    }
    const badge = document.getElementById('morningBriefSpecBadge');
    if (badge) {
      const rev = (data && data.revA2) || {};
      const aiMeta = (data && data.aiMeta) || {};
      if (aiMeta.enabled || rev.version === 'Rev A8') {
        badge.textContent = 'Rev A8 · AI 搜尋增強';
        badge.style.display = 'inline-block';
      } else {
        badge.textContent = '';
        badge.style.display = 'none';
      }
    }
  },

  detectDeltaDirection(text) {
    const s = String(text || '').trim();
    if (!s || s === this.REVA2_MISSING || s === '[UNSOURCED]' || s === '--') return null;
    if (/^(?:\+|▲|↑|上漲|漲)/.test(s) || /\(\+/.test(s)) return 'up';
    if (/^(?:-|−|▼|↓|下跌|跌)/.test(s) || /\(-/.test(s)) return 'down';
    if (/^(?:0(?:\.0+)?%?|平盤|持平)/.test(s)) return 'flat';
    return null;
  },

  renderRevA2MarketTable(data) {
    const host = document.getElementById('morningRevA2MarketTable');
    if (!host) return;
    host.innerHTML = '';
    this.resolveRevA2MarketTable(data).forEach((row) => {
      const isTaiwan = String(row.id || '').toUpperCase() === 'TAIEX' || /台灣|台股/.test(String(row.name || ''));
      const marketConvention = isTaiwan ? 'tw' : 'intl';
      const tile = document.createElement('div');
      tile.className = 'brief-market-tile';
      tile.setAttribute('role', 'listitem');
      const changeText = this.reva2Display(row.changeDoD);
      const dir = changeText === this.REVA2_MISSING ? null : this.detectDeltaDirection(changeText);
      if (dir) {
        tile.dataset.market = marketConvention;
        tile.dataset.dir = dir;
      }
      const add = (className, text) => {
        const el = document.createElement('div');
        el.className = className;
        el.textContent = text;
        tile.appendChild(el);
        return el;
      };
      add('brief-market-tile-name', String(row.name || '').replace('優先）', '）'));
      const valueText = this.reva2Display(row.value);
      const valueEl = add('brief-market-tile-value it-num', valueText);
      if (valueText === this.REVA2_MISSING) valueEl.classList.add('reva2-missing');
      const foot = document.createElement('div');
      foot.className = 'brief-market-tile-foot';
      const changeEl = document.createElement('span');
      changeEl.className = 'brief-market-tile-change it-num';
      changeEl.textContent = changeText;
      if (changeText === this.REVA2_MISSING) changeEl.classList.add('reva2-missing');
      else if (dir) {
        changeEl.dataset.market = marketConvention;
        changeEl.dataset.dir = dir;
      }
      const asOfEl = document.createElement('span');
      asOfEl.className = 'brief-market-tile-asof it-num';
      asOfEl.textContent = this.reva2Display(row.asOf);
      foot.appendChild(changeEl);
      foot.appendChild(asOfEl);
      tile.appendChild(foot);
      host.appendChild(tile);
    });
  },

  renderRevA2MacroView(data) {
    const rev = (data && data.revA2) || this.emptyRevA2();
    const macro = rev.macroView || {};

    const dimsEl = document.getElementById('morningRevA8MacroDimensions');
    if (dimsEl) {
      dimsEl.innerHTML = '';
      const dims = Array.isArray(macro.dimensions) ? macro.dimensions : [];
      if (dims.length) {
        dimsEl.style.display = '';
        dims.forEach((dim) => {
          const li = document.createElement('li');
          li.className = 'morning-brief-static reva8-macro-dim-item';
          const label = document.createElement('strong');
          label.textContent = String(dim.label || dim.key || '') + '：';
          li.appendChild(label);
          li.appendChild(document.createTextNode(this.reva2Display(dim.text)));
          dimsEl.appendChild(li);
        });
      } else {
        dimsEl.style.display = 'none';
      }
    }

    const chainEl = document.getElementById('morningRevA8CausalChain');
    if (chainEl) {
      const chain = String(macro.causalChain || '').trim();
      if (chain) {
        chainEl.innerHTML = '';
        const title = document.createElement('strong');
        title.textContent = '【因果傳導速覽】';
        chainEl.appendChild(title);
        chainEl.appendChild(document.createTextNode(chain));
        chainEl.style.display = 'block';
      } else {
        chainEl.textContent = '';
        chainEl.style.display = 'none';
      }
    }

    const el = document.getElementById('morningRevA2Interpretation');
    if (!el) return;
    let interpretation = String(macro.myInterpretation || '').trim();
    if (!interpretation) {
      const observations = Array.isArray(macro.observations) ? macro.observations : [];
      const fallbackLens = Array.isArray(data && data.macroDecisionLens) ? data.macroDecisionLens : [];
      const body = (observations.length ? observations : fallbackLens)
        .map((item) => String(item || '').trim())
        .filter(Boolean)
        .join('');
      interpretation = body
        ? ('我的判讀：' + body)
        : ('我的判讀：' + this.REVA2_MISSING);
    }
    if (interpretation.indexOf('我的判讀') < 0) {
      interpretation = '【我的判讀】' + interpretation;
    }
    if (interpretation.indexOf(this.REVA2_DISCLAIMER) < 0 && interpretation.indexOf('不構成') < 0) {
      interpretation += '（' + this.REVA2_DISCLAIMER + '）';
    }
    el.textContent = interpretation;
  },

  renderRevA2NewsList(listId, block, fallbackItems, emptyNote, onOpenResearch) {
    const listEl = document.getElementById(listId);
    if (!listEl) return;
    listEl.innerHTML = '';
    const sourceBlock = block && typeof block === 'object' ? block : { items: [], note: null };
    let items = Array.isArray(sourceBlock.items) ? sourceBlock.items.slice(0, 5) : [];
    if (!items.length && Array.isArray(fallbackItems) && fallbackItems.length) {
      items = fallbackItems.slice(0, 5).map((item) => this.mapLegacyNewsToRevA2(item));
    }
    if (!items.length) {
      this.renderRevA2Empty(listEl, sourceBlock.note || emptyNote || this.REVA2_MISSING);
      return;
    }
    items.forEach((raw, idx) => {
      const item = raw && typeof raw === 'object' ? raw : {};
      const li = document.createElement('li');
      li.className = 'morning-brief-static reva2-news-card';
      const titleEl = document.createElement('div');
      titleEl.className = 'reva2-news-title';
      const rankNum = item.rank || (idx + 1);
      const rankBadge = document.createElement('span');
      rankBadge.className = 'brief-rank-pill it-num';
      rankBadge.textContent = `#${rankNum}`;
      titleEl.appendChild(rankBadge);
      titleEl.appendChild(document.createTextNode(' ' + this.reva2Display(item.title || item.newsTitle)));
      li.appendChild(titleEl);
      const meta = document.createElement('div');
      meta.className = 'reva2-news-meta it-num';
      meta.textContent = this.reva2Display(item.source)
        + ' · ' + this.reva2Display(item.when || item.publishedTime);
      if (item.researchId) {
        const pill = document.createElement('button');
        pill.type = 'button';
        pill.className = 'reva8-research-pill';
        pill.textContent = '關聯研究卡：' + item.researchId;
        pill.onclick = (ev) => {
          ev.stopPropagation();
          if (typeof onOpenResearch === 'function') onOpenResearch(item.researchId);
        };
        meta.appendChild(document.createTextNode(' '));
        meta.appendChild(pill);
      }
      li.appendChild(meta);
      const summary = this.reva2Display(item.summary || item.whatHappened);
      const impact = this.reva2Display(item.impact || item.whyItMatters);
      const summaryEl = document.createElement('div');
      summaryEl.className = 'reva2-news-summary';
      const sumTag = document.createElement('span');
      sumTag.className = 'brief-inline-tag';
      sumTag.textContent = '摘要';
      summaryEl.appendChild(sumTag);
      summaryEl.appendChild(document.createTextNode(summary));
      li.appendChild(summaryEl);
      const impactText = (impact === this.REVA2_MISSING && summary !== this.REVA2_MISSING)
        ? summary
        : impact;
      if (impactText && impactText !== summary) {
        const impactEl = document.createElement('div');
        impactEl.className = 'reva2-news-impact';
        const impTag = document.createElement('span');
        impTag.className = 'brief-inline-tag brief-inline-tag-impact';
        impTag.textContent = '影響';
        impactEl.appendChild(impTag);
        impactEl.appendChild(document.createTextNode(impactText));
        li.appendChild(impactEl);
      }
      listEl.appendChild(li);
    });
  },

  renderRevA2Upcoming(data, onOpenResearch) {
    const listEl = document.getElementById('morningRevA2Upcoming');
    if (!listEl) return;
    listEl.innerHTML = '';
    const rev = (data && data.revA2) || this.emptyRevA2();
    const block = rev.upcomingNotes || { items: [], note: null };
    let items = Array.isArray(block.items) ? block.items : [];
    if (!items.length && Array.isArray(data && data.upcomingEvents)) {
      items = data.upcomingEvents.filter((item) => item && typeof item === 'object');
    }
    const reminderEl = document.getElementById('morningRevA8WatchReminder');
    if (reminderEl) {
      const reminder = String(block.watchReminder || '').trim();
      if (reminder) {
        reminderEl.innerHTML = '';
        const strong = document.createElement('strong');
        strong.textContent = '本週觀察重點：';
        reminderEl.appendChild(strong);
        reminderEl.appendChild(document.createTextNode(reminder));
        reminderEl.style.display = 'block';
      } else {
        reminderEl.textContent = '';
        reminderEl.style.display = 'none';
      }
    }
    if (!items.length) {
      this.renderRevA2Empty(listEl, block.note || '目前沒有可靠的後續事件、財報、央行會議或數據公布提醒。');
      return;
    }
    items.forEach((raw) => {
      const item = raw && typeof raw === 'object' ? raw : {};
      const li = document.createElement('li');
      li.className = 'morning-brief-static reva2-upcoming-card';
      const titleEl = document.createElement('div');
      titleEl.className = 'reva2-upcoming-title';
      if (item.riskLight || item.riskLevel) {
        const riskLevel = String(item.riskLevel || 'medium').toLowerCase();
        const badge = document.createElement('span');
        badge.className = 'reva8-risk-badge reva8-risk-' + riskLevel;
        badge.textContent = (item.riskLight || '🟡') + ' ' + (item.riskLabel || riskLevel);
        titleEl.appendChild(badge);
      }
      const whenVal = this.reva2Display(item.when);
      if (whenVal && whenVal !== this.REVA2_MISSING) {
        const dateBadge = document.createElement('span');
        dateBadge.className = 'it-badge it-badge-neutral it-num brief-event-date';
        dateBadge.textContent = whenVal;
        titleEl.appendChild(dateBadge);
      }
      if (item.ticker) {
        const tk = document.createElement('span');
        tk.className = 'it-badge rc-badge-ticker it-num brief-event-date';
        tk.textContent = String(item.ticker);
        titleEl.appendChild(tk);
      }
      titleEl.appendChild(document.createTextNode(this.reva2Display(item.title)));
      li.appendChild(titleEl);
      const meta = document.createElement('div');
      meta.className = 'reva2-upcoming-meta';
      meta.textContent = '來源：' + this.reva2Display(item.source);
      if (item.caseId) {
        const caseBtn = document.createElement('button');
        caseBtn.type = 'button';
        caseBtn.className = 'reva8-research-pill';
        caseBtn.textContent = '關聯個案：' + item.caseId + ' →';
        caseBtn.onclick = (ev) => {
          ev.stopPropagation();
          if (typeof openInvestmentCase === 'function') openInvestmentCase(item.caseId);
        };
        meta.appendChild(document.createTextNode(' '));
        meta.appendChild(caseBtn);
      }
      if (item.researchId) {
        const resBtn = document.createElement('button');
        resBtn.type = 'button';
        resBtn.className = 'reva8-research-pill';
        resBtn.textContent = '研究卡：' + item.researchId;
        resBtn.onclick = (ev) => {
          ev.stopPropagation();
          if (typeof onOpenResearch === 'function') onOpenResearch(item.researchId);
        };
        meta.appendChild(document.createTextNode(' '));
        meta.appendChild(resBtn);
      }
      li.appendChild(meta);
      const why = this.reva2Display(item.whyItMatters);
      const whyEl = document.createElement('div');
      whyEl.className = 'reva2-upcoming-why';
      const whyTag = document.createElement('span');
      whyTag.className = 'brief-inline-tag';
      whyTag.textContent = '關注點';
      whyEl.appendChild(whyTag);
      whyEl.appendChild(document.createTextNode(why));
      li.appendChild(whyEl);

      if (item.linkedVerifyPoint) {
        const verifyEl = document.createElement('div');
        verifyEl.className = 'brief-verify-row';
        const vTag = document.createElement('span');
        vTag.className = 'brief-inline-tag brief-inline-tag-impact';
        vTag.textContent = '檢驗假設';
        verifyEl.appendChild(vTag);
        verifyEl.appendChild(document.createTextNode(String(item.linkedVerifyPoint)));
        li.appendChild(verifyEl);
      }

      if (Array.isArray(item.previewCheckpoints) && item.previewCheckpoints.length) {
        const previewBox = document.createElement('div');
        previewBox.className = 'brief-preview-box';
        const pTitle = document.createElement('div');
        pTitle.className = 'brief-preview-title';
        const daysLabel = typeof item.previewDaysAhead === 'number'
          ? `（${item.previewDaysAhead === 0 ? '今日' : `${item.previewDaysAhead} 天後`}）`
          : '（7 日內）';
        pTitle.textContent = `📋 財報／法說前瞻必看指標${daysLabel}`;
        const ul = document.createElement('ul');
        ul.className = 'brief-preview-list';
        item.previewCheckpoints.forEach((pt) => {
          const pli = document.createElement('li');
          pli.textContent = String(pt);
          ul.appendChild(pli);
        });
        previewBox.appendChild(pTitle);
        previewBox.appendChild(ul);
        li.appendChild(previewBox);
      }
      listEl.appendChild(li);
    });
  },

  renderRevA2(data, onOpenResearch) {
    const brief = data || this.emptyMorningBrief();
    const rev = brief.revA2 || this.emptyRevA2();
    this.renderRevA2CoreSummary(brief);
    this.renderRevA2MarketTable(brief);
    this.renderRevA2MacroView(brief);
    this.renderRevA2NewsList(
      'morningRevA2TaiwanTop5',
      rev.taiwanTop5,
      brief.taiwanMarketAndNews && brief.taiwanMarketAndNews.items,
      '目前沒有足夠的台灣新聞項目可列入前五則。',
      onOpenResearch
    );
    this.renderRevA2NewsList(
      'morningRevA2GlobalTop5',
      rev.globalTop5,
      brief.globalMarketAndNews && brief.globalMarketAndNews.items,
      '目前沒有足夠的全球新聞項目可列入前五則。',
      onOpenResearch
    );
    this.renderRevA2Upcoming(brief, onOpenResearch);
  },

  collectMorningBriefResearchIds(data) {
    const brief = data || this.morningBriefHome || this.emptyMorningBrief();
    const ids = [];
    const seen = {};
    const push = (value) => {
      const id = this.researchLinkId(value);
      if (!id || seen[id]) return;
      seen[id] = true;
      ids.push(id);
    };
    const group = (block) => {
      (block && Array.isArray(block.items) ? block.items : []).forEach(push);
    };
    group(brief.globalMarketAndNews);
    group(brief.taiwanMarketAndNews);
    (brief.aiIndustryHighlights || []).forEach(push);
    (brief.upcomingEvents || []).forEach(push);
    (brief.today3Things || []).forEach(push);
    (brief.opportunityRadar || []).forEach(push);
    return ids;
  },

  async getCard(id) {
    if (!this.researchCards[id]) {
      try {
        const response = await fetch(`research/${id}/card.json`);
        if (response.ok) {
          this.researchCards[id] = await response.json();
        }
      } catch (_) {}
    }
    return this.researchCards[id] ?? this.investmentThesis?.cards?.[id] ?? null;
  },

  weekdayFromBriefDate(dateStr) {
    if (!dateStr || typeof dateStr !== 'string') return null;
    const matched = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dateStr.trim());
    if (!matched) return null;
    const year = Number(matched[1]);
    const month = Number(matched[2]);
    const day = Number(matched[3]);
    const utc = new Date(Date.UTC(year, month - 1, day));
    if (
      utc.getUTCFullYear() !== year
      || utc.getUTCMonth() !== month - 1
      || utc.getUTCDate() !== day
    ) return null;
    return utc.getUTCDay();
  },

  shouldShowOpportunityRadar(data) {
    const weekday = this.weekdayFromBriefDate(data?.date);
    if (weekday === 1) return true;
    if (data?.opportunityRadarException === true && weekday >= 2 && weekday <= 5) return true;
    return false;
  },

  briefCleanText(value) {
    if (value == null) return '';
    let text = String(value);
    const qty = '([0-9][0-9,.]*(?:%|億)?)';
    const name = '([A-Za-z][A-Za-z0-9_./&+\\-]*)';
    const day = '(\\d{4}-\\d{2}-\\d{2})';
    text = text.replace(new RegExp(name + '\\s*｜\\s*' + qty + '\\s*：\\s*asOf\\s+' + day + '(?:\\s+close)?(?:，非最新)?(?:（Evidence [^）]*）)?。?', 'g'), '$1 $2｜$3');
    text = text.replace(new RegExp(name + '\\s+' + qty + '\\s*（asOf\\s+' + day + '(?:\\s+close)?(?:，非最新)?）', 'g'), '$1 $2｜$3');
    text = text.replace(/，非最新/g, '');
    text = text.replace(/非最新/g, '');
    text = text.replace(/（Evidence [^）]*）/g, '');
    text = text.replace(/\s*Evidence [A-Za-z0-9_/+\-]+。/g, '');
    text = text.replace(/\s*asOf\s+(\d{4}-\d{2}-\d{2})(?:\s+close)?/g, '｜$1');
    return text.replace(/[ \t]{2,}/g, ' ').trim();
  },

  briefQuoteStamp(value, asOf) {
    const rawAsOf = String(asOf || '').trim();
    const dateMatch = rawAsOf.match(/\d{4}-\d{2}-\d{2}/);
    const date = dateMatch ? dateMatch[0] : (rawAsOf || 'UNKNOWN');
    const raw = value == null ? '' : String(value).trim();
    const text = raw ? raw : 'UNKNOWN';
    return text + '｜' + date;
  },

  briefChangeText(changeDoD) {
    const raw = changeDoD == null ? '' : String(changeDoD).trim();
    if (!raw || raw === 'unavailable') return 'UNKNOWN';
    return raw;
  },

  briefChangeDisplay(changeDoD, changeDoDPercent) {
    const changeText = this.briefChangeText(changeDoD);
    const percentText = this.briefChangeText(changeDoDPercent);
    if (changeText === 'UNKNOWN' && percentText === 'UNKNOWN') return 'UNKNOWN';
    if (changeText === 'UNKNOWN') return percentText;
    if (percentText === 'UNKNOWN') return `${changeText} (UNKNOWN)`;
    return `${changeText} (${percentText})`;
  },

  briefCanonName(name) {
    const n = String(name || '');
    if (n === 'S&P 500' || n === 'SPX') return 'SPX';
    if (n === 'Dow' || n === 'DJI') return 'DJI';
    return n;
  },

  briefQuotePattern() {
    return /([A-Za-z][A-Za-z0-9_./&+\-]*)\s+([0-9][0-9,.]*(?:%|億)?)\s*｜\s*(\d{4}-\d{2}-\d{2})/g;
  },

  briefMarkShown(shown, name) {
    if (!shown || !name) return;
    shown[this.briefCanonName(name)] = true;
  },

  briefWasShown(shown, name) {
    return !!(shown && shown[this.briefCanonName(name)]);
  },

  briefTidyDedup(text) {
    return String(text || '')
      .replace(/[ \t]{2,}/g, ' ')
      .replace(/[、；]{2,}/g, '、')
      .replace(/[：:]\s*(?=[、；。]|$)/g, '')
      .replace(/[、；]\s*(?=[。]|$)/g, '')
      .replace(/（\s*）/g, '')
      .replace(/^\s*[、；。]+|[、；]+\s*$/g, '')
      .replace(/\s+。/g, '。')
      .trim();
  },

  briefIsMarketResidue(text) {
    const leftover = String(text || '')
      .replace(this.briefQuotePattern(), '')
      .replace(/[A-Za-z][A-Za-z0-9_./&+\-]*/g, '')
      .replace(/美債|美股指數|油價|台股|三大法人|半導體|美股|全球|台灣/g, '')
      .replace(/[、；：:。.\s,，/／｜\d\-–—％%億()（）]+/g, '');
    return !leftover.trim();
  },

  briefDedupText(value, shown, mode) {
    let text = this.briefCleanText(value);
    if (!text) return '';
    text = text.replace(this.briefQuotePattern(), (full, name) => {
      if (this.briefWasShown(shown, name)) return mode === 'news' ? '' : name;
      this.briefMarkShown(shown, name);
      return full;
    });
    return this.briefTidyDedup(text);
  },

  // Sprint 010: shorten display for secondary sections without inventing data.
  briefShortenDisplay(text, maxLen) {
    const clean = this.briefCleanText(text);
    if (!clean) return '';
    const limit = maxLen || 110;
    if (clean.length <= limit) return clean;
    return clean.slice(0, Math.max(0, limit - 1)).trim() + '…';
  },

  /** P2-105A: collapse redundant 尚未確認 / UNKNOWN copy for first-layer scan. */
  briefSimplifyPendingCopy(text) {
    let t = String(text || '').trim();
    if (!t) return '';
    t = t.replace(/^(尚未確認|待確認)[:：]\s*/u, '');
    t = t.replace(/目前尚未確認/g, '');
    t = t.replace(/目前仍\s*UNKNOWN/gi, '');
    t = t.replace(/\bUNKNOWN\b/gi, '');
    t = t.replace(/(尚未確認|待確認)[:：]/g, '');
    t = t.replace(/[；;]{2,}/g, '；');
    t = t.replace(/[。．]{2,}/g, '。');
    t = t.replace(/[ \t]{2,}/g, ' ');
    t = t.replace(/^[；;。．、\s]+|[；;。．、\s]+$/g, '').trim();
    if (!t) return '';
    return '待確認：' + t;
  },

  /** P2-106: Today attention fingerprint — same mention/change → one card. */
  todayItemFingerprint(item) {
    if (item == null) return '';
    if (typeof item === 'string') return item.trim().slice(0, 80).toLowerCase();
    const explicit = String(item.todayFingerprint || '').trim();
    if (explicit) return explicit.toLowerCase();
    const what = String(item.whatHappened || '').trim();
    const titled = String(item.title || '').trim().split('\n')[0].trim();
    const core = what || titled;
    if (/主體[／/]?主題提及/.test(core)) {
      const m = core.match(/[（(]([^）)]+)[）)]/);
      return 'mention:' + String(m ? m[1] : core).trim().toLowerCase();
    }
    const why = String(item.whyItMatters || '').trim().slice(0, 40);
    const eid = String(
      item.eventRef
      || (Array.isArray(item.evidence) && item.evidence[0])
      || item.researchId
      || ''
    ).trim();
    return [core.slice(0, 60), why, eid].filter(Boolean).join('|').toLowerCase();
  },

  isWeakTodayMention(item) {
    if (!item || typeof item === 'string') return false;
    const what = String(item.whatHappened || item.title || '');
    const why = String(item.whyItMatters || '');
    const blob = (what + ' ' + why).toLowerCase();
    if (/主體[／/]?主題提及/.test(what)) return true;
    if (blob.includes('market evidence 不足') || blob.includes('無法形成 event-conditioned')) return true;
    return false;
  },

  dedupeTodayItems(items) {
    const seen = {};
    const out = [];
    (items || []).forEach((item) => {
      if (item == null) return;
      if (out.length >= 3) return;
      if (this.isWeakTodayMention(item)) return;
      const key = this.todayItemFingerprint(item);
      if (!key || seen[key]) return;
      seen[key] = true;
      out.push(item);
    });
    return out.slice(0, 3);
  },

  appendTodayAttentionCard(listEl, item, onOpenResearch) {
    const li = document.createElement('li');
    const thSig = typeof item === 'object' && item ? String(item.thesisSignal || '').toUpperCase() : '';
    li.className = 'morning-brief-static brief-today-card'
      + (thSig === 'KILL_WATCH' ? ' brief-today-card-danger' : '');

    if (typeof item === 'object' && item && (item.ticker || thSig || item.signalType || item.evidenceClass)) {
      const headBadges = document.createElement('div');
      headBadges.className = 'brief-signal-head';
      if (item.ticker) {
        const tk = document.createElement('span');
        tk.className = 'it-badge rc-badge-ticker it-num';
        tk.textContent = String(item.ticker);
        headBadges.appendChild(tk);
      }
      if (thSig === 'KILL_WATCH') {
        const b = document.createElement('span');
        b.className = 'it-badge it-badge-danger';
        b.textContent = '⚠️ Kill Criteria 警戒 · 待查證';
        headBadges.appendChild(b);
      } else if (thSig === 'CHALLENGING') {
        const b = document.createElement('span');
        b.className = 'it-badge it-badge-warning';
        b.textContent = '假設挑戰訊號 · 待查證';
        headBadges.appendChild(b);
      } else if (thSig === 'SUPPORTING') {
        const b = document.createElement('span');
        b.className = 'it-badge it-badge-positive';
        b.textContent = '假設支持訊號';
        headBadges.appendChild(b);
      } else if (item.signalType === 'coverage_pulse') {
        const b = document.createElement('span');
        b.className = 'it-badge it-badge-info';
        b.textContent = '持股／個案動態';
        headBadges.appendChild(b);
      }
      if (item.evidenceClass) {
        const evB = document.createElement('span');
        evB.className = 'it-badge it-badge-neutral';
        evB.textContent = String(item.evidenceClass);
        headBadges.appendChild(evB);
      }
      if (headBadges.childNodes.length) li.appendChild(headBadges);
    }

    const headline = document.createElement('div');
    headline.className = 'brief-today-headline';
    let title = '';
    let what = '';
    let why = '';
    let next = '';
    let action = '';
    let evidenceLines = [];
    if (typeof item === 'string') {
      title = item.trim();
    } else {
      title = String(item.title || '').trim().split('\n')[0].trim();
      what = String(item.whatHappened || '').trim();
      why = String(item.whyItMatters || '').trim();
      next = String(item.nextResearchImplication || '').trim();
      action = String(item.nextAction || '').trim();
      if (Array.isArray(item.evidenceLines)) {
        evidenceLines = item.evidenceLines.map((x) => String(x || '').trim()).filter(Boolean);
      }
      if (!evidenceLines.length && Array.isArray(item.evidence)) {
        evidenceLines = item.evidence.slice(0, 3).map((x) => 'FACT｜' + String(x));
      }
      const prose = String(item.readerProse || item.text || '').trim();
      if (!title || title === prose) {
        title = what || title || '今日投資意義變化';
      }
    }
    headline.textContent = title;
    li.appendChild(headline);
    const addRow = (label, bodyText, extraClass) => {
      if (!bodyText) return;
      const row = document.createElement('div');
      row.className = 'brief-today-row' + (extraClass ? ' ' + extraClass : '');
      const lab = document.createElement('span');
      lab.className = 'brief-today-label';
      lab.textContent = label;
      row.appendChild(lab);
      const body = document.createElement(extraClass === 'brief-today-evidence' ? 'div' : 'span');
      if (extraClass === 'brief-today-evidence') {
        body.className = 'brief-today-evidence-list';
        String(bodyText).split('\n').forEach((line) => {
          if (!line.trim()) return;
          const lineEl = document.createElement('div');
          lineEl.textContent = line.trim();
          body.appendChild(lineEl);
        });
      } else {
        body.textContent = bodyText;
      }
      row.appendChild(body);
      li.appendChild(row);
    };
    addRow('發生什麼', what);
    addRow('為什麼值得注意', why);
    if (evidenceLines.length) {
      addRow('Evidence', evidenceLines.join('\n'), 'brief-today-evidence');
    }
    addRow('下一步', action || next, 'brief-today-next');

    if (typeof item === 'object' && item && (item.caseId || item.researchId)) {
      const links = document.createElement('div');
      links.className = 'brief-card-links';
      if (item.caseId) {
        const cBtn = document.createElement('button');
        cBtn.type = 'button';
        cBtn.className = 'reva8-research-pill';
        cBtn.textContent = '檢視投資個案：' + item.caseId + ' →';
        cBtn.onclick = (ev) => {
          ev.stopPropagation();
          if (typeof openInvestmentCase === 'function') openInvestmentCase(item.caseId);
        };
        links.appendChild(cBtn);
      }
      if (item.researchId) {
        const rBtn = document.createElement('button');
        rBtn.type = 'button';
        rBtn.className = 'reva8-research-pill';
        rBtn.textContent = '開啟研究卡：' + item.researchId + ' →';
        rBtn.onclick = (ev) => {
          ev.stopPropagation();
          if (typeof onOpenResearch === 'function') onOpenResearch(item.researchId);
        };
        links.appendChild(rBtn);
      }
      li.appendChild(links);
    }

    if (!headline.textContent.trim()) return;
    listEl.appendChild(li);
  },

  /** P2-103: split Executive string into Top-N scan cards (What / Why / Evidence). */
  parseExecutiveScanCards(raw) {
    const text = String(raw || '').trim();
    if (!text) return [];
    const chunks = text
      .split(/\n\s*\n+/)
      .map((part) => part.replace(/^\d+\.\s*/, '').trim())
      .filter(Boolean);
    const source = chunks.length ? chunks : [text];
    return source.slice(0, 3).map((block) => {
      let rest = block;
      let what = rest;
      let why = '';
      let evidence = '';
      const whyIdx = rest.indexOf('財經意義：');
      if (whyIdx >= 0) {
        what = rest.slice(0, whyIdx).trim();
        rest = rest.slice(whyIdx + '財經意義：'.length);
        const evIdx = rest.search(/Evidence：|尚未確認：|待確認：/);
        if (evIdx >= 0) {
          why = rest.slice(0, evIdx).trim();
          const tail = rest.slice(evIdx);
          const evMatch = tail.match(/^Evidence：([\s\S]*?)(?=尚未確認：|待確認：|$)/);
          const unkMatch = tail.match(/(?:尚未確認：|待確認：)([\s\S]*)$/);
          const bits = [];
          if (evMatch && evMatch[1].trim()) bits.push(evMatch[1].trim().replace(/[。．]\s*$/, ''));
          if (unkMatch && unkMatch[1].trim()) {
            const pending = this.briefSimplifyPendingCopy(unkMatch[1]);
            if (pending) bits.push(pending);
          }
          evidence = bits.join('；');
        } else {
          why = rest.trim();
        }
      }
      return {
        what: what.replace(/[。．]\s*$/, '').trim(),
        why: why.replace(/[。．]\s*$/, '').trim(),
        evidence: evidence.replace(/[。．]\s*$/, '').trim(),
      };
    }).filter((card) => card.what);
  },

  appendBriefScanCard(parent, card, options) {
    const opts = options || {};
    const el = document.createElement(opts.tagName || 'li');
    el.className = (opts.className || 'brief-scan-card') + (opts.extraClass ? ' ' + opts.extraClass : '');
    if (opts.rankLabel) {
      const rank = document.createElement('div');
      rank.className = 'brief-scan-rank';
      rank.textContent = opts.rankLabel;
      el.appendChild(rank);
    }
    const what = String(card.what || '').trim();
    if (what) {
      const whatEl = document.createElement('div');
      whatEl.className = 'brief-scan-what';
      if (opts.whatLabel) {
        const lab = document.createElement('span');
        lab.className = 'brief-scan-label';
        lab.textContent = opts.whatLabel;
        whatEl.appendChild(lab);
      }
      const whatText = document.createElement('span');
      whatText.textContent = what;
      whatEl.appendChild(whatText);
      el.appendChild(whatEl);
    }
    const why = String(card.why || '').trim();
    if (why) {
      const whyEl = document.createElement('div');
      whyEl.className = 'brief-scan-why';
      if (opts.whyLabel) {
        const lab = document.createElement('span');
        lab.className = 'brief-scan-label';
        lab.textContent = opts.whyLabel;
        whyEl.appendChild(lab);
      }
      const whyText = document.createElement('span');
      whyText.textContent = why;
      whyEl.appendChild(whyText);
      el.appendChild(whyEl);
    }
    const evidence = String(card.evidence || '').trim();
    if (evidence) {
      const evEl = document.createElement('div');
      evEl.className = 'brief-scan-evidence';
      if (opts.evidenceLabel) {
        const lab = document.createElement('span');
        lab.className = 'brief-scan-label';
        lab.textContent = opts.evidenceLabel;
        evEl.appendChild(lab);
      }
      const evText = document.createElement('span');
      evText.textContent = evidence;
      evEl.appendChild(evText);
      el.appendChild(evEl);
    }
    parent.appendChild(el);
    return el;
  },

  async renderMorningBrief(onItemClick) {
    const data = this.morningBriefHome;
    if (!data) return;
    const shown = {};

    const setText = (id, value, options) => {
      const el = document.getElementById(id);
      if (!el) return;
      if (id === 'morningBriefDate') {
        el.textContent = value || '--';
        return;
      }
      const opts = options || {};
      const mode = opts.mode || (id === 'morningExecutiveSummary' ? 'judgment' : 'news');
      let text = (id === 'morningExecutiveSummary' || id === 'morningGlobalMarket' || id === 'morningTaiwanMarket')
        ? this.briefDedupText(value, shown, mode)
        : this.briefCleanText(value);
      // Dedup safety: do not leave supporting summaries empty solely because instruments
      // were already marked by market temperature / primary sections.
      if ((!text || this.briefIsMarketResidue(text)) && opts.keepResidual) {
        text = this.briefShortenDisplay(value, opts.maxLen || 140);
        if (text) el.classList.add('morning-brief-residual');
      }
      el.textContent = text || '--';
    };

    const bindResearchClick = (el, researchId, clickFn) => {
      const handler = clickFn || onItemClick;
      if (!researchId || typeof handler !== 'function') {
        el.classList.add('morning-brief-static');
        return;
      }
      el.classList.add('morning-brief-linked');
      el.dataset.researchId = researchId;
      el.onclick = () => handler(researchId);
    };

    const renderEmpty = (listEl) => {
      const li = document.createElement('li');
      li.className = 'morning-brief-static';
      li.textContent = '--';
      listEl.appendChild(li);
    };

    const renderTextList = (listId, values, options) => {
      const listEl = document.getElementById(listId);
      if (!listEl) return;
      listEl.innerHTML = '';
      const opts = options || {};
      (values || []).forEach(value => {
        const text = typeof value === 'string'
          ? value.trim()
          : String(value && value.text != null ? value.text : '').trim();
        if (!text) return;
        let display = this.briefDedupText(text, shown, opts.mode || 'judgment');
        let residual = false;
        if ((!display || (listId === 'morningTopThings' && this.briefIsMarketResidue(display))) && opts.keepResidual) {
          display = this.briefShortenDisplay(text, opts.maxLen || 120);
          residual = !!display;
        }
        if (!display || (listId === 'morningTopThings' && this.briefIsMarketResidue(display) && !opts.keepResidual)) return;
        const li = document.createElement('li');
        li.className = 'morning-brief-static';
        li.style.whiteSpace = 'pre-wrap';
        li.textContent = display;
        listEl.appendChild(li);
      });
      if (!listEl.children.length) {
        if (listId === 'morningTopThings' && opts.keepResidual && (values || []).length) {
          (values || []).slice(0, 3).forEach(value => {
            const text = typeof value === 'string' ? value.trim() : String(value?.text || '').trim();
            if (!text) return;
            const li = document.createElement('li');
            li.className = 'morning-brief-static morning-brief-residual';
            li.textContent = this.briefShortenDisplay(text, 120);
            listEl.appendChild(li);
          });
        }
        if (!listEl.children.length) renderEmpty(listEl);
      }
    };

    const renderNews = (listId, items, options) => {
      const listEl = document.getElementById(listId);
      if (!listEl) return;
      listEl.innerHTML = '';
      const opts = options || {};
      const rows = (items || []).filter((item) => {
        if (!item) return false;
        if (String(item.kind || '').trim() === 'snapshot') return false;
        return !!(
          String(item.whatHappened || '').trim()
          || String(item.newsTitle || '').trim()
          || String(item.title || '').trim()
        );
      });
      if (!rows.length) {
        if (opts.emptyText) {
          const empty = document.createElement('li');
          empty.className = 'morning-brief-static brief-scan-empty';
          empty.textContent = opts.emptyText;
          listEl.appendChild(empty);
        }
        return;
      }
      rows.forEach((item) => {
        const what = String(item.whatHappened || item.newsTitle || '').trim()
          || this.briefCleanText(item.title || '');
        const why = String(item.whyItMatters || '').trim();
        let evidence = String(item.evidenceNote || '').trim();
        const unknown = String(item.unknownNote || '').trim();
        if (unknown) {
          const pending = this.briefSimplifyPendingCopy(unknown);
          if (pending) {
            evidence = evidence ? (evidence + '；' + pending) : pending;
          }
        } else if (/尚未確認|待確認|UNKNOWN/i.test(evidence)) {
          const parts = evidence.split(/；|;/);
          const kept = [];
          const pendingBits = [];
          parts.forEach((part) => {
            const p = part.trim();
            if (!p) return;
            if (/尚未確認|待確認|UNKNOWN/i.test(p)) pendingBits.push(p);
            else kept.push(p);
          });
          const pending = this.briefSimplifyPendingCopy(pendingBits.join('；'));
          evidence = [...kept, pending].filter(Boolean).join('；');
        }
        const li = this.appendBriefScanCard(listEl, { what, why, evidence }, {
          className: 'morning-brief-static brief-scan-card',
          evidenceLabel: 'Evidence',
        });
        const source = String(item.source || '').trim();
        const url = String(item.url || '').trim();
        const newsTitle = String(item.newsTitle || '').trim();
        if (source) {
          const srcEl = document.createElement('div');
          srcEl.className = 'brief-scan-source';
          srcEl.textContent = '來源：' + source;
          li.appendChild(srcEl);
        }
        if (url) {
          const link = document.createElement('a');
          link.className = 'brief-scan-source';
          link.href = url;
          link.target = '_blank';
          link.rel = 'noopener noreferrer';
          link.textContent = newsTitle || url;
          li.appendChild(link);
        }
      });
    };

    const renderEvents = (listId, items) => {
      const listEl = document.getElementById(listId);
      if (!listEl) return;
      listEl.innerHTML = '';
      const dated = (items || [])
        .map((item) => {
          const title = String(item?.title || '').trim();
          const whenRaw = String(item?.when || '').trim();
          const when = (!whenRaw || whenRaw === 'UNKNOWN' || whenRaw === '--') ? '' : whenRaw;
          return { item, title, when };
        })
        .filter((row) => row.title && row.when)
        .sort((a, b) => String(a.when).localeCompare(String(b.when)));
      dated.forEach(({ item, title, when }) => {
        const source = String(item.source || '').trim() || '—';
        const li = document.createElement('li');
        li.className = 'morning-brief-static brief-key-event';
        const line = document.createElement('div');
        line.className = 'brief-key-event-line';
        line.textContent = `${when}｜${this.briefCleanText(title)}｜${source}`;
        li.appendChild(line);
        const badges = document.createElement('div');
        badges.className = 'brief-key-event-badges';
        const provenance = String(item.provenance || '').trim().toLowerCase();
        const confidence = String(item.confidence || '').trim().toLowerCase();
        if (provenance === 'official') {
          const b = document.createElement('span');
          b.className = 'brief-badge brief-badge-official';
          b.textContent = 'official';
          badges.appendChild(b);
        }
        if (confidence === 'verified') {
          const b = document.createElement('span');
          b.className = 'brief-badge brief-badge-verified';
          b.textContent = 'verified';
          badges.appendChild(b);
        }
        if (badges.childNodes.length) li.appendChild(badges);
        listEl.appendChild(li);
      });
    };

    const renderExecutive = (raw) => {
      const host = document.getElementById('morningExecutiveSummary');
      if (!host) return;
      host.innerHTML = '';
      host.className = 'brief-exec-cards';
      const cards = this.parseExecutiveScanCards(raw);
      if (!cards.length) {
        host.textContent = '';
        return;
      }
      cards.forEach((card, index) => {
        this.appendBriefScanCard(host, card, {
          tagName: 'div',
          className: 'brief-scan-card brief-exec-card',
          rankLabel: `Top ${index + 1}`,
        });
      });
    };

    const renderThreeThings = (listId, items) => {
      const listEl = document.getElementById(listId);
      if (!listEl) return;
      listEl.innerHTML = '';
      const deduped = this.dedupeTodayItems(items);
      if (!deduped.length) {
        const empty = document.createElement('li');
        empty.className = 'morning-brief-static brief-today-empty';
        empty.textContent = '今天沒有足夠的投資意義變化，值得特別提高注意力。';
        listEl.appendChild(empty);
        return;
      }
      deduped.forEach((item) => this.appendTodayAttentionCard(listEl, item, onItemClick));
    };

    const renderMarketTemperature = () => {
      const el = document.getElementById('morningMarketTemperature');
      if (!el) return;
      el.innerHTML = '';
      const table = data.marketTemperature || {};
      const names = [
        'Dow', 'S&P 500', 'Nasdaq', 'SOX', 'TAIEX',
        'US2Y', 'US10Y', 'US30Y', 'WTI', 'Brent', 'Gold', 'Bitcoin', 'VIX',
      ];
      names.forEach(name => {
        const row = table[name] || {};
        const valueText = (row.value == null || String(row.value).trim() === '')
          ? 'UNKNOWN'
          : String(row.value).trim();
        const changeAbs = this.briefChangeText(row.changeDoD);
        const changePct = this.briefChangeText(row.changeDoDPercent);
        const rawAsOf = String(row.asOf || '').trim();
        const dateMatch = rawAsOf.match(/\d{4}-\d{2}-\d{2}/);
        const asOfText = dateMatch ? dateMatch[0] : (rawAsOf || 'UNKNOWN');
        const item = document.createElement('div');
        item.className = 'morning-market-item';
        const nameEl = document.createElement('div');
        nameEl.className = 'morning-market-name';
        nameEl.textContent = name;
        const valueEl = document.createElement('div');
        valueEl.className = 'morning-market-value';
        valueEl.textContent = valueText;
        const metrics = document.createElement('div');
        metrics.className = 'morning-market-metrics';
        const changeEl = document.createElement('span');
        changeEl.className = 'morning-market-change';
        changeEl.textContent = changeAbs;
        const pctEl = document.createElement('span');
        pctEl.className = 'morning-market-pct';
        pctEl.textContent = changePct;
        const dir = (changeAbs !== 'UNKNOWN' ? changeAbs : changePct);
        if (String(dir).startsWith('+')) {
          changeEl.dataset.dir = 'up';
          pctEl.dataset.dir = 'up';
        } else if (String(dir).startsWith('-')) {
          changeEl.dataset.dir = 'down';
          pctEl.dataset.dir = 'down';
        } else {
          changeEl.dataset.dir = 'flat';
          pctEl.dataset.dir = 'flat';
        }
        metrics.appendChild(changeEl);
        metrics.appendChild(pctEl);
        const asOfEl = document.createElement('div');
        asOfEl.className = 'morning-market-asof';
        asOfEl.textContent = asOfText;
        item.appendChild(nameEl);
        item.appendChild(valueEl);
        item.appendChild(metrics);
        item.appendChild(asOfEl);
        el.appendChild(item);
        if (valueText !== 'unavailable' && valueText !== 'UNKNOWN') {
          this.briefMarkShown(shown, name);
        }
      });
    };

    const renderHighlights = (listId, items) => {
      const listEl = document.getElementById(listId);
      if (!listEl) return;
      listEl.innerHTML = '';
      const section = document.getElementById('todayAiHighlights');
      (items || []).forEach(item => {
        const title = (item?.title || '').trim();
        if (!title) return;
        if (this.briefIsMarketResidue(this.briefCleanText(title))) return;
        const li = document.createElement('li');
        li.textContent = this.briefCleanText(title);
        bindResearchClick(li, this.researchLinkId(item));
        listEl.appendChild(li);
      });
      if (section) {
        section.style.display = listEl.children.length ? '' : 'none';
      }
    };

    renderMarketTemperature();
    const tempNoteEl = document.getElementById('morningMarketTemperatureNote');
    if (tempNoteEl) {
      const noteText = String(data.marketTemperatureNote || '').trim();
      tempNoteEl.textContent = noteText;
      tempNoteEl.style.display = noteText ? '' : 'none';
    }
    setText('morningBriefDate', data.date || '--');
    this.renderMorningBriefFreshness(this.resolveBriefFreshnessDisplay({
      brief: data,
      available: this.morningBriefAvailable,
      updateStatus: this.morningBriefUpdateStatus,
      taskDefinition: this.morningBriefTaskDefinition,
      now: this.currentTime()
    }));
    this.renderRevA2(data, onItemClick);
    const isRevA8Ai = !!(
      (data.aiMeta && data.aiMeta.enabled)
      || (data.revA2 && data.revA2.version === 'Rev A8')
    );
    const toggleLegacyEl = (id, show) => {
      const el = document.getElementById(id);
      if (el) el.style.display = show ? '' : 'none';
    };
    if (isRevA8Ai) {
      // Rev A8 AI mode renders all 6 structured sections cleanly via renderRevA2;
      // hide redundant legacy duplicate lists and legacy UNKNOWN temperature tiles.
      toggleLegacyEl('morningExecutiveSummary', false);
      toggleLegacyEl('morningMarketTemperature', false);
      toggleLegacyEl('morningMacroLens', false);
      toggleLegacyEl('morningGlobalNews', false);
      toggleLegacyEl('morningTaiwanNews', false);
      toggleLegacyEl('morningUpcomingEvents', false);
      renderThreeThings('morningTodaysThreeThings', data.today3Things);
      renderHighlights('morningAiHighlights', data.aiIndustryHighlights);
    } else {
      toggleLegacyEl('morningExecutiveSummary', true);
      toggleLegacyEl('morningMarketTemperature', true);
      toggleLegacyEl('morningMacroLens', true);
      toggleLegacyEl('morningGlobalNews', true);
      toggleLegacyEl('morningTaiwanNews', true);
      toggleLegacyEl('morningUpcomingEvents', true);
      renderExecutive(data.executiveSummary || data.summary);
      renderTextList('morningMacroLens', data.macroDecisionLens, { keepResidual: true, mode: 'judgment' });
      renderThreeThings('morningTodaysThreeThings', data.today3Things);

      // P2-105A: Global/Taiwan section blurbs hidden — cards start immediately under the title.
      const globalSummaryEl = document.getElementById('morningGlobalMarket');
      if (globalSummaryEl) globalSummaryEl.textContent = '';
      const taiwanSummaryEl = document.getElementById('morningTaiwanMarket');
      if (taiwanSummaryEl) taiwanSummaryEl.textContent = '';
      renderNews('morningGlobalNews', data.globalMarketAndNews && data.globalMarketAndNews.items);
      renderNews(
        'morningTaiwanNews',
        data.taiwanMarketAndNews && data.taiwanMarketAndNews.items,
        { emptyText: '今天沒有可靠的重要台灣財經新聞' },
      );
      renderEvents('morningUpcomingEvents', data.upcomingEvents);
      renderHighlights('morningAiHighlights', data.aiIndustryHighlights);
    }

    const renderResearchIds = async (listId, ids) => {
      const listEl = document.getElementById(listId);
      if (!listEl) return;
      listEl.innerHTML = '';

      for (const rawId of ids || []) {
        const id = typeof rawId === 'string' ? rawId : rawId?.id;
        if (!id) continue;

        const card = await this.getCard(id);
        const title = card?.title || id;
        let summary = (card?.summary || '').trim();
        if (summary.startsWith(title)) {
          summary = summary.slice(title.length).replace(/^[\s—\-–：:]+/, '').trim();
        }

        const li = document.createElement('li');
        const titleEl = document.createElement('div');
        titleEl.className = 'morning-brief-title';
        titleEl.textContent = title;
        li.appendChild(titleEl);

        if (summary) {
          const summaryEl = document.createElement('div');
          summaryEl.className = 'morning-brief-summary';
          summaryEl.textContent = summary;
          li.appendChild(summaryEl);
        }

        const radarClick = (typeof openFromOpportunityRadar === 'function')
          ? ((rid) => openFromOpportunityRadar(rid, 'today'))
          : onItemClick;
        bindResearchClick(li, id, radarClick);
        listEl.appendChild(li);
      }
      if (!listEl.children.length) renderEmpty(listEl);
    };

    const radarSection = document.getElementById('morningRadarSection');
    const radarTitle = document.getElementById('morningRadarTitle');
    const showRadar = this.shouldShowOpportunityRadar(data);
    if (radarSection) radarSection.style.display = showRadar ? '' : 'none';
    if (showRadar) {
      const weekday = this.weekdayFromBriefDate(data.date);
      if (radarTitle) {
        radarTitle.textContent = weekday === 1
          ? 'Opportunity Radar｜上週機會變化'
          : 'Opportunity Radar';
      }
      await renderResearchIds('morningOpportunityRadar', data.opportunityRadar);
    }
  },

  renderOpportunityRadar(container, onItemClick) {
    if (!container) return;
    const items = Array.isArray(this.opportunityRadar?.items) ? this.opportunityRadar.items : [];
    if (!items.length) {
      container.innerHTML = '<li class="rc-empty-item muted">目前沒有 Opportunity Radar 項目。</li>';
      return;
    }
    container.innerHTML = items.map(item =>
      `<li class="rc-radar-card" data-id="${this.escapeAttr ? this.escapeAttr(item.id) : item.id}"><span class="rc-radar-name">${item.name}</span><span class="rc-radar-cue">開啟研究卡 →</span></li>`
    ).join('');
    container.querySelectorAll('li[data-id]').forEach(el => {
      el.onclick = () => {
        if (typeof onItemClick === 'function') onItemClick(el.dataset.id);
      };
    });
  },

  renderCard(card, container) {
    if (!card) {
      container.innerHTML = '找不到研究卡';
      return;
    }
    container.innerHTML = `<h3>${card.title}</h3>
<p><b>狀態：</b>${card.status}</p>
<p><b>相關：</b>${card.related}</p>
<p><b>來源：</b>${card.source}</p>`;
  }
};
