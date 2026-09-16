const DataEngine = {
  morningBrief: null,
  morningBriefHome: null,
  opportunityRadar: null,
  investmentThesis: null,
  investmentCases: null,
  researchCards: {},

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
    try {
      const response = await fetch('data/morning-brief.json?t=' + Date.now());
      this.morningBriefHome = response.ok
        ? this.normalizeMorningBrief(await response.json())
        : this.emptyMorningBrief();
    } catch (_) {
      this.morningBriefHome = this.emptyMorningBrief();
    }
    this.morningBrief = this.morningBriefHome;
    return this.morningBriefHome;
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
      opportunityRadarException: false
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
      opportunityRadarException: raw.opportunityRadarException === true
    };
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
      (items || []).forEach(item => {
        const kind = String(item?.kind || '').trim();
        const title = (item?.title || '').trim();
        if (!title) return;
        const li = document.createElement('li');
        li.className = 'morning-brief-static';
        const titleEl = document.createElement('div');
        titleEl.className = 'morning-brief-title';
        if (kind === 'event') {
          titleEl.style.whiteSpace = 'pre-wrap';
          titleEl.textContent = title;
          li.appendChild(titleEl);
          const source = String(item.source || '').trim();
          const url = String(item.url || '').trim();
          const newsTitle = String(item.newsTitle || '').trim();
          if (source) {
            const srcEl = document.createElement('div');
            srcEl.className = 'morning-brief-summary';
            srcEl.textContent = '來源：' + source;
            li.appendChild(srcEl);
          }
          if (url) {
            const link = document.createElement('a');
            link.className = 'morning-brief-summary';
            link.href = url;
            link.target = '_blank';
            link.rel = 'noopener noreferrer';
            link.textContent = newsTitle || url;
            li.appendChild(link);
          }
        } else if (kind === 'snapshot') {
          return;
        } else {
          titleEl.textContent = this.briefCleanText(title);
          li.appendChild(titleEl);
        }
        listEl.appendChild(li);
      });
    };

    const renderEvents = (listId, items) => {
      const listEl = document.getElementById(listId);
      if (!listEl) return;
      listEl.innerHTML = '';
      (items || []).forEach(item => {
        const title = (item?.title || '').trim();
        if (!title) return;
        const li = document.createElement('li');
        li.className = 'morning-brief-static';
        const titleEl = document.createElement('div');
        titleEl.className = 'morning-brief-title';
        titleEl.textContent = this.briefCleanText(title);
        li.appendChild(titleEl);
        const whenRaw = (item?.when || '').trim();
        const when = (!whenRaw || whenRaw === 'UNKNOWN' || whenRaw === '--') ? '' : whenRaw;
        const why = (item?.whyItMatters || '').trim();
        const meta = document.createElement('div');
        meta.className = 'morning-brief-summary';
        meta.style.whiteSpace = 'pre-wrap';
        meta.textContent = [when, why].filter(Boolean).join('\n');
        if (meta.textContent) li.appendChild(meta);
        listEl.appendChild(li);
      });
    };

    const renderThreeThings = (listId, items) => {
      const listEl = document.getElementById(listId);
      if (!listEl) return;
      listEl.innerHTML = '';
      (items || []).forEach(item => {
        if (item == null) return;
        const li = document.createElement('li');
        li.className = 'morning-brief-static';
        const titleEl = document.createElement('div');
        titleEl.className = 'morning-brief-title';
        titleEl.style.whiteSpace = 'pre-wrap';
        if (typeof item === 'string') {
          titleEl.textContent = item.trim();
        } else {
          const prose = String(item.readerProse || item.text || '').trim();
          const titled = String(item.title || '').trim();
          const looksLabeled = /發生什麼：|為什麼重要：|What happened|Why it matters/.test(titled);
          if (prose && !looksLabeled && (titled === prose || !titled.includes('\n'))) {
            titleEl.textContent = titled || prose;
          } else if (prose && item.readerProse) {
            titleEl.textContent = item.readerProse;
          } else {
            const label = titled.split('\n')[0].trim();
            const what = String(item.whatHappened || '').trim();
            const why = String(item.whyItMatters || '').trim();
            const next = String(item.nextResearchImplication || '').trim();
            titleEl.textContent = prose || [label, what, why, next].filter(Boolean).join('\n');
          }
        }
        if (!titleEl.textContent.trim()) return;
        li.appendChild(titleEl);
        listEl.appendChild(li);
      });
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
        const item = document.createElement('div');
        item.className = 'morning-market-item';
        const nameEl = document.createElement('div');
        nameEl.className = 'morning-market-name';
        nameEl.textContent = name;
        const valueEl = document.createElement('div');
        valueEl.className = 'morning-market-value';
        valueEl.textContent = this.briefQuoteStamp(row.value, row.asOf);
        item.appendChild(nameEl);
        item.appendChild(valueEl);
        el.appendChild(item);
        if (row.value && String(row.value).trim()
            && String(row.value) !== 'unavailable'
            && String(row.value) !== 'UNKNOWN') {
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
    if (tempNoteEl) tempNoteEl.textContent = data.marketTemperatureNote || '';
    setText('morningBriefDate', data.date || '--');
    setText('morningExecutiveSummary', data.executiveSummary || data.summary);
    renderTextList('morningMacroLens', data.macroDecisionLens, { keepResidual: true, mode: 'judgment' });
    renderThreeThings('morningTodaysThreeThings', data.today3Things);

    setText('morningGlobalMarket', data.globalMarketAndNews && data.globalMarketAndNews.summary);
    setText('morningTaiwanMarket', data.taiwanMarketAndNews && data.taiwanMarketAndNews.summary);
    renderNews('morningGlobalNews', data.globalMarketAndNews && data.globalMarketAndNews.items);
    renderNews('morningTaiwanNews', data.taiwanMarketAndNews && data.taiwanMarketAndNews.items);
    renderEvents('morningUpcomingEvents', data.upcomingEvents);
    renderHighlights('morningAiHighlights', data.aiIndustryHighlights);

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
    container.innerHTML = items.map(item =>
      `<li data-id="${item.id}">${item.name}</li>`
    ).join('');
    container.querySelectorAll('li').forEach(el => {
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
