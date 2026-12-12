let navigationState = {
  currentId: null,
  breadcrumb: [],
  backStack: [],
  forwardStack: []
};
let navigationContainer = null;
let researchHistory = [];
let explorerCardIds = [];
let applyingHistory = false;
let skipNextViewHash = false;

async function init() {
  await DataEngine.init();
  await WorkflowEngine.init();
  await KnowledgeEngine.init();
  await loadVersionInfo();

  for (const id of WorkflowEngine.getQueueIds()) {
    await WorkflowEngine.loadResearch(id);
  }

  bindBriefFontPicker();
  await bindMorningBriefPage();
  await bindTodayWorkspaceFromMorningBrief();
  await loadExplorerCardIds();
  renderKnowledgeExplorer();
  renderRecentResearch();
  render();
  renderCaseList();
  if (typeof MarketResearchUI !== 'undefined') {
    await MarketResearchUI.init({
      cardIds: explorerCardIds,
      onApproved: async (cardId) => {
        await WorkflowEngine.init();
        await KnowledgeEngine.init();
        await loadExplorerCardIds();
        if (cardId) {
          try { await WorkflowEngine.loadResearch(cardId); } catch (_) {}
        }
        MarketResearchUI.populateExistingCardsSelect(explorerCardIds);
        renderKnowledgeExplorer();
        renderRecentResearch();
        await render();
        if (cardId) {
          await openResearchCard(cardId, document.getElementById('card'), {
            resetPath: true,
            fromPage: 'cards'
          });
        }
      }
    });
  }
  if (typeof ModelBuilderUI !== 'undefined') {
    await ModelBuilderUI.init({
      cardIds: explorerCardIds,
      onApproved: async (caseId) => {
        await DataEngine.init();
        renderCaseList();
        if (typeof EarningsReviewUI !== 'undefined') {
          EarningsReviewUI.populateCasesSelect(DataEngine.getCases());
        }
        if (caseId) {
          await openInvestmentCase(caseId);
        }
      }
    });
  }
  if (typeof EarningsReviewUI !== 'undefined') {
    await EarningsReviewUI.init({
      cases: DataEngine.getCases(),
      onApproved: async (caseId) => {
        await DataEngine.init();
        await WorkflowEngine.init();
        renderCaseList();
        if (typeof PortfolioUI !== 'undefined') PortfolioUI.render();
        if (caseId) {
          await openInvestmentCase(caseId);
        }
      }
    });
  }
  if (typeof PortfolioUI !== 'undefined') {
    await PortfolioUI.init();
  }
  if (typeof QueueScreenUI !== 'undefined') {
    QueueScreenUI.init();
  }
  applyingHistory = true;
  try {
    await restoreViewFromHash();
  } finally {
    applyingHistory = false;
  }
}

function bindBriefFontPicker() {
  const brief = document.getElementById('brief');
  const select = document.getElementById('briefFontSelect');
  if (!brief || !select) return;
  let saved = 'sans';
  try { saved = localStorage.getItem('it-brief-font') || 'sans'; } catch (_) {}
  if (!['sans', 'kai', 'ming'].includes(saved)) saved = 'sans';
  brief.dataset.font = saved;
  select.value = saved;
  select.addEventListener('change', () => {
    brief.dataset.font = select.value;
    try { localStorage.setItem('it-brief-font', select.value); } catch (_) {}
  });
}

async function bindMorningBriefPage() {
  // Default home: Morning Brief via existing DataEngine renderer (no second Brief system).
  try { await DataEngine.loadMorningBrief(); } catch (_) {}
  await DataEngine.renderMorningBrief(openMorningBriefResearch);
}

async function bindTodayWorkspaceFromMorningBrief() {
  // Today V2: do not render Morning Brief dumps on Today (market temperature / news / highlights).
  // Brief data may still load for shared state; generator / schema untouched.
  try { await DataEngine.loadMorningBrief(); } catch (_) {}
  await renderTodayMeaningChanges();
  const watchEl = document.getElementById('todayInvestorWatch');
  if (watchEl && typeof InvestorWatch !== 'undefined') {
    await InvestorWatch.render(watchEl);
  }
  const checkEl = document.getElementById('todayInvestmentCheck');
  if (checkEl && typeof InvestmentCheck !== 'undefined') {
    await InvestmentCheck.render(checkEl);
  }
  await renderTodayQueueStrip();
  updateTodayWorkbenchSummary();
  const openQueueBtn = document.getElementById('todayQueueOpenBtn');
  if (openQueueBtn) {
    openQueueBtn.onclick = () => showPage('queue');
  }
}

function updateTodayWorkbenchSummary() {
  const meaningList = document.getElementById('morningCandidateAttention');
  const meaningCount = meaningList
    ? meaningList.querySelectorAll('.meaning-change-card, .candidate-attention-card').length
    : 0;
  const watchActive = (typeof InvestorWatch !== 'undefined' && typeof InvestorWatch.attentionItems === 'function')
    ? InvestorWatch.attentionItems().length
    : 0;
  const watchQuiet = (typeof InvestorWatch !== 'undefined' && typeof InvestorWatch.quietWatchingCount === 'function')
    ? InvestorWatch.quietWatchingCount()
    : 0;
  const checkCount = (typeof InvestmentCheck !== 'undefined' && typeof InvestmentCheck.visibleItems === 'function')
    ? InvestmentCheck.visibleItems().length
    : 0;
  const queueCount = (typeof WorkflowEngine !== 'undefined' && typeof WorkflowEngine.getQueueIds === 'function')
    ? WorkflowEngine.getQueueIds().length
    : 0;

  const setEl = (id, text) => {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  };
  setEl('todayKpiMeaning', String(meaningCount));
  setEl('todayKpiMeaningSub', meaningCount ? `${meaningCount} 件待檢視` : '今日無新增變化');
  setEl('todayMeaningBadge', meaningCount ? `${meaningCount} 件待檢視` : '目前安靜 · 0 件');

  setEl('todayKpiWatch', String(watchActive));
  setEl('todayKpiWatchSub', watchQuiet ? `另 ${watchQuiet} 筆靜音追蹤` : (watchActive ? '待 Evidence 驗證' : '目前無待關注項目'));
  setEl('todayWatchBadge', watchActive ? `${watchActive} 筆待驗證 · 非 FACT` : '非 FACT · 待驗證');

  setEl('todayKpiCheck', String(checkCount));
  setEl('todayKpiCheckSub', checkCount ? `${checkCount} 筆待檢查問題` : '目前無待檢查問題');
  setEl('todayCheckBadge', checkCount ? `${checkCount} 筆待檢查 · 非買賣建議` : '入口階段 · 不做買賣建議');

  setEl('todayKpiQueue', String(queueCount));
  setEl('todayKpiQueueSub', queueCount ? '點選可開啟研究卡' : '佇列目前為空');
  setEl('todayQueueBadge', `${queueCount} 項`);

  const cueParts = [];
  if (meaningCount > 0) cueParts.push(`優先檢視 ${meaningCount} 件投資意義變化`);
  if (checkCount > 0) cueParts.push(`${checkCount} 筆投資問題待檢查`);
  if (watchActive > 0) cueParts.push(`${watchActive} 筆觀察待驗證`);
  if (queueCount > 0) cueParts.push(`${queueCount} 項研究排程中`);
  setEl(
    'todayNextActionCue',
    cueParts.length
      ? `今日重點：${cueParts.join(' · ')}（Impact ≠ Recommendation）`
      : '今日盤面與待辦項目皆為安靜狀態，可返回 Morning Brief 或新增觀察方向。'
  );
}
window.updateTodayWorkbenchSummary = updateTodayWorkbenchSummary;

async function renderTodayMeaningChanges() {
  const listEl = document.getElementById('morningCandidateAttention');
  const emptyEl = document.getElementById('todayMeaningEmpty');
  if (!listEl) return;
  if (typeof CandidateGate === 'undefined') {
    if (emptyEl) emptyEl.style.display = 'block';
    updateTodayWorkbenchSummary();
    return;
  }
  await CandidateGate.load();
  // Investment Meaning Gate: do not show merely because Candidate is Pending/Watching.
  const items = typeof CandidateGate.attentionCandidatesForToday === 'function'
    ? await CandidateGate.attentionCandidatesForToday()
    : [];
  if (!items.length) {
    listEl.innerHTML = '';
    if (emptyEl) emptyEl.style.display = 'block';
    updateTodayWorkbenchSummary();
    return;
  }
  if (emptyEl) emptyEl.style.display = 'none';
  await CandidateGate.renderAttention(listEl);
  updateTodayWorkbenchSummary();
}

async function renderTodayQueueStrip() {
  const listEl = document.getElementById('todayQueueList');
  if (!listEl || typeof WorkflowEngine === 'undefined') return;
  listEl.innerHTML = '';
  const ids = WorkflowEngine.getQueueIds();
  if (!ids.length) {
    const li = document.createElement('li');
    li.className = 'today-queue-empty muted';
    li.textContent = '研究佇列目前是空的。當 Investor Watch 或投資意義變化值得正式研究時，再加入佇列。';
    li.style.cursor = 'default';
    listEl.appendChild(li);
    updateTodayWorkbenchSummary();
    return;
  }
  for (const q of ids) {
    if (!WorkflowEngine.researchCache[q]) {
      try { await WorkflowEngine.loadResearch(q); } catch (_) {}
    }
    const li = document.createElement('li');
    li.className = 'today-queue-card';
    const candidateLabel = typeof CandidateGate !== 'undefined'
      ? CandidateGate.queueDisplayLabel(q)
      : null;
    const queueItem = WorkflowEngine.queue?.items?.find(item => item.id === q);
    const sourceRaw = String(queueItem?.addedFrom || 'Queue').trim();
    const fromCandidate = sourceRaw === 'Research Candidate';
    const titleText = (fromCandidate && candidateLabel)
      ? candidateLabel
      : WorkflowEngine.cardTitle(q);

    const titleEl = document.createElement('div');
    titleEl.className = 'today-queue-card-title';
    titleEl.textContent = titleText;

    const footEl = document.createElement('div');
    footEl.className = 'today-queue-card-foot';
    const badge = document.createElement('span');
    badge.className = sourceRaw === 'Market Research Workflow'
      ? 'it-badge it-badge-info'
      : (sourceRaw === 'Investor Watch' ? 'it-badge it-badge-warning' : 'it-badge it-badge-neutral');
    badge.textContent = sourceRaw;
    const cue = document.createElement('span');
    cue.className = 'today-queue-card-cue';
    cue.textContent = '開啟研究卡 →';
    footEl.appendChild(badge);
    footEl.appendChild(cue);

    li.appendChild(titleEl);
    li.appendChild(footEl);
    li.onclick = () => {
      showPage('cards', { skipHash: true });
      openResearchCard(q, document.getElementById('card'), {
        resetPath: true,
        fromPage: 'today'
      });
    };
    listEl.appendChild(li);
  }
  updateTodayWorkbenchSummary();
}

async function loadVersionInfo() {
  const bust = '?t=' + Date.now();
  try {
    const res = await fetch('/api/version' + bust, { cache: 'no-store' });
    if (res.ok) {
      const info = await res.json();
      document.getElementById('version').textContent = info.version || '--';
      document.getElementById('sprint').textContent = info.sprint || '--';
      document.getElementById('build').textContent = info.build || '--';
      document.getElementById('commit').textContent = info.commit || '--';
      return;
    }
  } catch (_) {}

  const fallback = await fetch('data/version.json' + bust, { cache: 'no-store' }).then(r => r.json()).catch(() => null);
  if (fallback) {
    document.getElementById('version').textContent = fallback.version || '--';
    document.getElementById('sprint').textContent = fallback.sprint || '--';
    document.getElementById('build').textContent = fallback.build || '--';
    document.getElementById('commit').textContent = '--';
  }
}

function showPage(id, options) {
  document.querySelectorAll('.page').forEach(p => p.style.display = 'none');
  const pageEl = document.getElementById(id);
  if (pageEl) pageEl.style.display = 'block';
  if (id === 'portfolio' && typeof PortfolioUI !== 'undefined') {
    PortfolioUI.render();
  }
  const titleEl = document.getElementById('title');
  if (titleEl) {
    if (id === 'brief') titleEl.textContent = 'Morning Brief';
    else if (id === 'today') titleEl.textContent = '今日工作台';
    else {
      const nav = document.querySelector('[onclick="showPage(\'' + id + '\')"]');
      titleEl.textContent = nav ? nav.textContent.trim() : id;
    }
  }
  document.querySelectorAll('aside .nav').forEach(nav => {
    const onclick = nav.getAttribute('onclick') || '';
    nav.classList.toggle('active', onclick.indexOf("showPage('" + id + "')") >= 0);
  });
  const skipHash = options?.skipHash === true || skipNextViewHash;
  skipNextViewHash = false;
  if (skipHash) return;
  if (id !== 'cards' && id !== 'knowledge' && !options?.replay) {
    navigationState.currentId = null;
  }
  if (options?.replay || applyingHistory) {
    setViewHash(id);
    return;
  }
  pushViewHash(id);
}

function hashPath() {
  return (window.location.hash || '').replace(/^#/, '');
}

function decodeHashSegment(value) {
  try {
    return decodeURIComponent(value || '').trim();
  } catch (_) {
    return (value || '').trim();
  }
}

function navSnapshot() {
  return {
    currentId: navigationState.currentId,
    breadcrumb: navigationState.breadcrumb.slice(),
    backStack: JSON.parse(JSON.stringify(navigationState.backStack)),
    forwardStack: JSON.parse(JSON.stringify(navigationState.forwardStack))
  };
}

function applyNavSnapshot(snap) {
  if (!snap || typeof snap !== 'object') return;
  navigationState.currentId = snap.currentId == null ? null : snap.currentId;
  navigationState.breadcrumb = Array.isArray(snap.breadcrumb) ? snap.breadcrumb.slice() : [];
  navigationState.backStack = Array.isArray(snap.backStack) ? JSON.parse(JSON.stringify(snap.backStack)) : [];
  navigationState.forwardStack = Array.isArray(snap.forwardStack) ? JSON.parse(JSON.stringify(snap.forwardStack)) : [];
}

function buildViewHash(page, contentId) {
  const currentPage = (page || '').trim();
  if (!currentPage) return '';
  const content = (contentId || '').trim();
  if (currentPage === 'cases' && content) {
    return '#case/' + encodeURIComponent(content);
  }
  if (content) {
    return '#' + currentPage + '/' + encodeURIComponent(content);
  }
  return '#' + currentPage;
}

function setViewHash(page, contentId) {
  const next = buildViewHash(page, contentId);
  if (!next) return;
  history.replaceState({ nav: navSnapshot() }, '', next);
}

function pushViewHash(page, contentId) {
  if (applyingHistory) {
    setViewHash(page, contentId);
    return;
  }
  const next = buildViewHash(page, contentId);
  if (!next) return;
  const state = { nav: navSnapshot() };
  if (window.location.hash === next) {
    history.replaceState(state, '', next);
    return;
  }
  history.pushState(state, '', next);
}

function parseViewHash() {
  const raw = hashPath();
  if (!raw || raw === 'brief') return { page: 'brief' };
  if (raw === 'today') return { page: 'today' };

  if (raw.startsWith('case/')) {
    return { page: 'cases', caseId: decodeHashSegment(raw.slice('case/'.length)) };
  }
  if (raw.startsWith('cards/')) {
    return { page: 'cards', researchId: decodeHashSegment(raw.slice('cards/'.length)) };
  }
  if (raw.startsWith('knowledge/')) {
    return { page: 'knowledge', knowledgeKey: decodeHashSegment(raw.slice('knowledge/'.length)) };
  }

  const pages = ['brief', 'today', 'queue', 'cards', 'cases', 'knowledge', 'sources', 'portfolio'];
  if (pages.includes(raw)) return { page: raw };
  return { page: 'brief' };
}

async function restoreViewFromHash() {
  const resume = applyingHistory;
  applyingHistory = true;
  try {
    const view = parseViewHash();
    if (view.caseId) {
      if (DataEngine.getCase(view.caseId)) {
        await openInvestmentCase(view.caseId, { replay: true });
        return;
      }
      showPage('cases');
      return;
    }
    if (view.page === 'cards' && view.researchId) {
      showPage('cards', { skipHash: true });
      await openResearchCard(view.researchId, document.getElementById('card'), {
        resetPath: true,
        fromNavigation: true
      });
      return;
    }
    if (view.page === 'knowledge' && view.knowledgeKey) {
      showPage('knowledge', { skipHash: true });
      if (isKnowledgeTag(view.knowledgeKey)) {
        await selectKnowledgeTag(view.knowledgeKey);
        return;
      }
      await openResearchCard(view.knowledgeKey, document.getElementById('knowledgeExplorerCard'), {
        resetPath: true,
        fromNavigation: true
      });
      return;
    }
    showPage(view.page || 'brief');
    if (view.page === 'cards' && !view.researchId) {
      const cardEl = document.getElementById('card');
      if (cardEl) cardEl.textContent = '請選擇研究卡';
    }
    if (!(view.page === 'cards' && view.researchId) && view.page !== 'knowledge') {
      navigationState.currentId = null;
    }
  } finally {
    applyingHistory = resume;
  }
}

window.addEventListener('popstate', async (event) => {
  if (applyingHistory) return;
  applyingHistory = true;
  try {
    if (event.state && event.state.nav) applyNavSnapshot(event.state.nav);
    await restoreViewFromHash();
  } finally {
    applyingHistory = false;
  }
});

function isKnowledgeTag(value) {
  return KnowledgeEngine.getTags().includes(value);
}

async function openMorningBriefResearch(id) {
  const researchId = WorkflowEngine.resolveResearchId(id);
  const added = await WorkflowEngine.ensureInQueue(researchId, 'Morning Brief');
  if (added) render();

  skipNextViewHash = true;
  showPage('cards');
  openResearchCard(id, document.getElementById('card'), {
    resetPath: true,
    fromPage: 'today'
  });
}

async function openFromOpportunityRadar(id, fromPage) {
  const researchId = WorkflowEngine.resolveResearchId(id);
  const added = await WorkflowEngine.ensureInQueue(researchId, 'Opportunity Radar');
  if (added) render();

  showPage('cards', { skipHash: true });
  openResearchCard(id, document.getElementById('card'), {
    resetPath: true,
    fromPage: fromPage || 'queue'
  });
}

async function openFromMorningBrief(id) {
  const researchId = WorkflowEngine.resolveResearchId(id);
  const added = await WorkflowEngine.ensureInQueue(researchId, 'Morning Brief');
  if (added) render();
  await openResearchCard(id, undefined, { resetPath: true });
}

async function openResearchCard(id, container, options) {
  const researchId = WorkflowEngine.resolveResearchId(id);
  const fromNavigation = options?.fromNavigation === true;
  const target = container || document.getElementById('card');
  navigationContainer = target;

  if (!fromNavigation) {
    if (navigationState.currentId != null && navigationState.currentId !== researchId) {
      navigationState.backStack.push({
        id: navigationState.currentId,
        breadcrumb: [...navigationState.breadcrumb]
      });
    } else if (navigationState.currentId == null && options?.fromPage) {
      navigationState.backStack = [{ type: 'page', pageId: options.fromPage }];
    }
    navigationState.forwardStack = [];

    if (options?.resetPath) {
      navigationState.breadcrumb = [researchId];
    } else {
      navigationState.breadcrumb = [...navigationState.breadcrumb, researchId];
    }
  }

  navigationState.currentId = researchId;
  document.querySelectorAll('.rc-list-card').forEach(el => {
    el.classList.toggle('rc-list-card-active', el.dataset.cardId === researchId);
  });
  trackResearchHistory(researchId);

  const bundle = await WorkflowEngine.loadResearch(researchId);
  await WorkflowEngine.renderResearch(bundle, target);
  renderResearchNavigation(target);

  const replayHash = fromNavigation || applyingHistory;
  if (target && target.id === 'knowledgeExplorerCard') {
    const graph = await KnowledgeEngine.getGraph(researchId);
    renderKnowledgeConnections(graph);
    renderKnowledgeMap(graph);
    if (replayHash) setViewHash('knowledge', researchId);
    else pushViewHash('knowledge', researchId);
  } else if (replayHash) {
    setViewHash('cards', researchId);
  } else {
    pushViewHash('cards', researchId);
  }
}

function navigationBack() {
  if (!navigationState.backStack.length) return;

  const top = navigationState.backStack[navigationState.backStack.length - 1];
  if (history.state && history.state.nav) {
    history.back();
    return;
  }
  if (top?.type === 'page') {
    navigationState.backStack.pop();
    navigationState.currentId = null;
    if (top.pageId === 'cards') {
      const cardEl = document.getElementById('card');
      if (cardEl) cardEl.textContent = '請選擇研究卡';
    }
    applyingHistory = true;
    try {
      showPage(top.pageId);
    } finally {
      applyingHistory = false;
    }
    return;
  }

  navigationState.forwardStack.push({
    id: navigationState.currentId,
    breadcrumb: [...navigationState.breadcrumb]
  });
  const entry = navigationState.backStack.pop();
  navigationState.breadcrumb = [...entry.breadcrumb];

  openResearchCard(entry.id, navigationContainer, { fromNavigation: true });
}

function navigationForward() {
  if (history.state && history.state.nav) {
    history.forward();
    return;
  }
  if (!navigationState.forwardStack.length) return;

  navigationState.backStack.push({
    id: navigationState.currentId,
    breadcrumb: [...navigationState.breadcrumb]
  });
  const entry = navigationState.forwardStack.pop();
  navigationState.breadcrumb = [...entry.breadcrumb];

  openResearchCard(entry.id, navigationContainer, { fromNavigation: true });
}

function trackResearchHistory(researchId) {
  researchHistory = [researchId, ...researchHistory.filter(id => id !== researchId)].slice(0, 10);
  renderRecentResearch();
}

function renderKnowledgeConnections(graph) {
  const outgoingEl = document.getElementById('connectionsOutgoing');
  const incomingEl = document.getElementById('connectionsIncoming');
  if (!outgoingEl || !incomingEl || !graph) return;

  const cardEl = document.getElementById('knowledgeExplorerCard');
  const outgoing = Array.isArray(graph.outgoing) ? graph.outgoing : [];
  const incoming = Array.isArray(graph.incoming) ? graph.incoming : [];

  const renderLinks = (listEl, ids) => {
    listEl.innerHTML = '';
    if (!ids.length) {
      listEl.innerHTML = '<li>--</li>';
      return;
    }
    ids.forEach(nodeId => {
      const li = document.createElement('li');
      li.textContent = WorkflowEngine.cardTitle(nodeId);
      li.onclick = () => openResearchCard(nodeId, cardEl);
      listEl.appendChild(li);
    });
  };

  renderLinks(outgoingEl, outgoing);
  renderLinks(incomingEl, incoming);
}

function renderKnowledgeMap(graph) {
  const mapEl = document.getElementById('knowledgeMap');
  if (!mapEl || !graph) return;

  const cardEl = document.getElementById('knowledgeExplorerCard');
  const outgoing = Array.isArray(graph.outgoing) ? graph.outgoing : [];
  const incoming = Array.isArray(graph.incoming) ? graph.incoming : [];
  const center = graph.center;

  mapEl.textContent = '';

  const appendNode = (nodeId) => {
    const span = document.createElement('span');
    span.textContent = WorkflowEngine.cardTitle(nodeId);
    span.style.cursor = 'pointer';
    span.onclick = () => openResearchCard(nodeId, cardEl);
    mapEl.appendChild(span);
  };

  mapEl.appendChild(document.createTextNode('● '));
  appendNode(center);
  mapEl.appendChild(document.createTextNode('\n'));

  outgoing.forEach((nodeId, index) => {
    const branch = index === outgoing.length - 1 ? ' └─ ' : ' ├─ ';
    mapEl.appendChild(document.createTextNode(branch));
    appendNode(nodeId);
    mapEl.appendChild(document.createTextNode('\n'));
  });

  mapEl.appendChild(document.createTextNode('\nIncoming\n'));
  if (!incoming.length) {
    mapEl.appendChild(document.createTextNode('(none)'));
    return;
  }

  incoming.forEach((nodeId, index) => {
    if (index > 0) mapEl.appendChild(document.createTextNode('\n\n'));
    appendNode(nodeId);
    mapEl.appendChild(document.createTextNode('\n    │\n    ▼\n   '));
    appendNode(center);
  });
}

function renderRecentResearch() {
  const listEl = document.getElementById('recentResearch');
  if (!listEl) return;

  listEl.innerHTML = '';
  const cardEl = document.getElementById('knowledgeExplorerCard');

  researchHistory.forEach(id => {
    const li = document.createElement('li');
    li.textContent = WorkflowEngine.cardTitle(id);
    li.onclick = () => openResearchCard(id, cardEl, { resetPath: true });
    listEl.appendChild(li);
  });
}

function renderResearchNavigation(container) {
  const navBar = document.createElement('div');
  navBar.className = 'rc-nav-bar';

  const controls = document.createElement('div');
  controls.className = 'research-nav-controls';

  const backBtn = document.createElement('button');
  backBtn.type = 'button';
  backBtn.className = 'rc-nav-btn';
  backBtn.textContent = '← 返回';
  backBtn.onclick = () => navigationBack();
  controls.appendChild(backBtn);

  const forwardBtn = document.createElement('button');
  forwardBtn.type = 'button';
  forwardBtn.className = 'rc-nav-btn';
  forwardBtn.textContent = '前進 →';
  forwardBtn.onclick = () => navigationForward();
  controls.appendChild(forwardBtn);

  navBar.appendChild(controls);

  if (navigationState.breadcrumb.length) {
    const crumb = document.createElement('div');
    crumb.className = 'research-breadcrumb';

    navigationState.breadcrumb.forEach((pathId, index) => {
      if (index > 0) {
        const sep = document.createElement('span');
        sep.className = 'rc-crumb-sep';
        sep.textContent = '/';
        crumb.appendChild(sep);
      }

      const item = document.createElement('span');
      item.className = 'rc-crumb-item';
      item.textContent = WorkflowEngine.cardTitle(pathId);
      item.onclick = () => {
        const targetId = navigationState.breadcrumb[index];
        navigationState.breadcrumb = navigationState.breadcrumb.slice(0, index + 1);
        openResearchCard(targetId, container, { fromNavigation: true });
      };
      crumb.appendChild(item);
    });

    navBar.appendChild(crumb);
  }

  container.insertBefore(navBar, container.firstChild);
}

function renderKnowledgeExplorer() {
  const tagsEl = document.getElementById('knowledgeTags');
  tagsEl.innerHTML = '';

  KnowledgeEngine.getTags().forEach(tag => {
    const li = document.createElement('li');
    li.textContent = tag;
    li.onclick = () => selectKnowledgeTag(tag);
    tagsEl.appendChild(li);
  });
}

async function selectKnowledgeTag(tag) {
  setViewHash('knowledge', tag);
  document.getElementById('knowledgeResultsTitle').textContent = `Research Cards — ${tag}`;

  const resultsEl = document.getElementById('knowledgeResults');
  const cardEl = document.getElementById('knowledgeExplorerCard');
  resultsEl.innerHTML = '';
  cardEl.textContent = 'Select a research card';
  const outgoingEl = document.getElementById('connectionsOutgoing');
  const incomingEl = document.getElementById('connectionsIncoming');
  const mapEl = document.getElementById('knowledgeMap');
  if (outgoingEl) outgoingEl.innerHTML = '';
  if (incomingEl) incomingEl.innerHTML = '';
  if (mapEl) mapEl.textContent = '';

  const ids = KnowledgeEngine.searchByTag(tag);
  if (!ids.length) {
    resultsEl.innerHTML = '<p>--</p>';
    return;
  }

  for (const id of ids) {
    const card = await KnowledgeEngine.searchById(id);
    const li = document.createElement('li');
    li.textContent = card?.title ?? WorkflowEngine.cardTitle(id);
    li.onclick = () => openResearchCard(id, cardEl, { resetPath: true });
    resultsEl.appendChild(li);
  }
}

async function loadExplorerCardIds() {
  try {
    const index = await fetch('data/knowledge-index.json?t=' + Date.now()).then(r => r.ok ? r.json() : null);
    explorerCardIds = Array.isArray(index?.cardIds)
      ? index.cardIds.map(id => String(id || '').trim()).filter(Boolean)
      : [];
  } catch (_) {
    explorerCardIds = [];
  }
}

async function researchCardFileExists(id) {
  try {
    const res = await fetch('research/' + encodeURIComponent(id) + '/card.json');
    return res.ok;
  } catch (_) {
    return false;
  }
}

function buildResearchListCard(id, opts) {
  const bundle = WorkflowEngine.researchCache[id];
  const card = bundle?.card || null;
  const linkedCases = typeof DataEngine.findCasesByResearchId === 'function'
    ? DataEngine.findCasesByResearchId(id)
    : [];
  const li = document.createElement('li');
  li.className = 'rc-list-card' + (navigationState.currentId === id ? ' rc-list-card-active' : '');
  li.dataset.cardId = id;

  // Top badges row: Ticker(s), Research Status, Conclusion Status, Source
  const badgeRow = document.createElement('div');
  badgeRow.className = 'rc-card-badges';

  const tickers = linkedCases
    .map(c => String(c?.company?.ticker || '').trim())
    .filter(Boolean);
  tickers.slice(0, 3).forEach(ticker => {
    const t = document.createElement('span');
    t.className = 'it-badge rc-badge-ticker it-num';
    t.textContent = ticker;
    badgeRow.appendChild(t);
  });

  const conclStatus = String(card?.researchConclusion?.status || '').trim().toLowerCase();
  if (conclStatus) {
    const cBadge = document.createElement('span');
    const tone = conclStatus === 'supported'
      ? 'it-badge-positive'
      : (conclStatus === 'challenged' || conclStatus === 'invalidated' ? 'it-badge-danger' : 'it-badge-warning');
    cBadge.className = `it-badge ${tone}`;
    cBadge.textContent = conclStatus;
    badgeRow.appendChild(cBadge);
  } else {
    const rawStatus = String(card?.status || '待研究').trim();
    const sBadge = document.createElement('span');
    sBadge.className = 'it-badge it-badge-neutral';
    sBadge.textContent = rawStatus === 'researching' ? '研究中' : rawStatus;
    badgeRow.appendChild(sBadge);
  }

  if (opts?.sourceLabel) {
    const srcBadge = document.createElement('span');
    srcBadge.className = opts.sourceLabel === 'Market Research Workflow'
      ? 'it-badge it-badge-info'
      : 'it-badge it-badge-neutral';
    srcBadge.textContent = opts.sourceLabel;
    badgeRow.appendChild(srcBadge);
  }

  // Title
  const titleEl = document.createElement('div');
  titleEl.className = 'rc-list-card-title';
  titleEl.textContent = opts?.overrideTitle || card?.title || WorkflowEngine.cardTitle(id);

  // Scannable 2-line summary / thesis snippet
  const snippetText = String(card?.summary || card?.investmentThesis || '').trim();
  const snippetEl = document.createElement('p');
  snippetEl.className = 'rc-list-card-snippet';
  snippetEl.textContent = snippetText || '尚未填寫核心摘要，點選開啟研究卡。';

  // Footer: Industry tags + updated date + indicator counts
  const footEl = document.createElement('div');
  footEl.className = 'rc-list-card-foot';
  const tagWrap = document.createElement('div');
  tagWrap.className = 'rc-tag-strip-compact';
  const tags = Array.isArray(card?.tags) ? card.tags.slice(0, 3) : [];
  tags.forEach(tag => {
    const chip = document.createElement('span');
    chip.className = 'rc-tag-pill';
    chip.textContent = tag;
    tagWrap.appendChild(chip);
  });
  if (!tags.length && card?.thesisId) {
    const chip = document.createElement('span');
    chip.className = 'rc-tag-pill';
    chip.textContent = card.thesisId;
    tagWrap.appendChild(chip);
  }
  const metaRight = document.createElement('span');
  metaRight.className = 'rc-list-card-meta it-num';
  const noteCount = Array.isArray(bundle?.notes) ? bundle.notes.length : 0;
  const updated = String(card?.updated || '').slice(0, 10);
  metaRight.textContent = [noteCount ? `${noteCount} 筆記` : '', updated].filter(Boolean).join(' · ') || '開啟 →';

  footEl.appendChild(tagWrap);
  footEl.appendChild(metaRight);

  li.appendChild(badgeRow);
  li.appendChild(titleEl);
  li.appendChild(snippetEl);
  li.appendChild(footEl);
  return li;
}

async function render() {
  queueList.innerHTML = '';
  cardList.innerHTML = '';
  const queueIds = WorkflowEngine.getQueueIds();
  const queueBadge = document.getElementById('queueCountBadge');
  if (queueBadge) queueBadge.textContent = `${queueIds.length} 項`;

  for (const q of queueIds) {
    if (!WorkflowEngine.researchCache[q]) {
      try { await WorkflowEngine.loadResearch(q); } catch (_) {}
    }
    const candidateLabel = typeof CandidateGate !== 'undefined'
      ? CandidateGate.queueDisplayLabel(q)
      : null;
    const queueItem = WorkflowEngine.queue?.items?.find(item => item.id === q);
    const sourceLabel = String(queueItem?.addedFrom || 'Manual').trim();
    const fromCandidate = sourceLabel === 'Research Candidate';
    const li = buildResearchListCard(q, {
      sourceLabel,
      overrideTitle: (fromCandidate && candidateLabel) ? candidateLabel : null
    });
    li.onclick = () => {
      showPage('cards', { skipHash: true });
      openResearchCard(q, document.getElementById('card'), {
        resetPath: true,
        fromPage: 'queue'
      });
    };
    queueList.appendChild(li);
  }
  if (!queueIds.length) {
    const empty = document.createElement('li');
    empty.className = 'rc-empty-item muted';
    empty.textContent = '研究佇列目前為空，可在上方新增研究主題或從 Candidate Gate 加入。';
    queueList.appendChild(empty);
  }

  let cardCount = 0;
  for (const id of explorerCardIds) {
    if (!(await researchCardFileExists(id))) continue;
    if (!WorkflowEngine.researchCache[id]) {
      try { await WorkflowEngine.loadResearch(id); } catch (_) {}
    }
    cardCount += 1;
    const li2 = buildResearchListCard(id, {});
    li2.onclick = () => {
      openResearchCard(id, undefined, {
        resetPath: true,
        fromPage: 'cards'
      });
    };
    cardList.appendChild(li2);
  }
  const cardListBadge = document.getElementById('cardListCountBadge');
  if (cardListBadge) cardListBadge.textContent = `${cardCount} 張`;

  const candidatesEl = document.getElementById('queueResearchCandidates');
  if (candidatesEl && typeof CandidateGate !== 'undefined') {
    await CandidateGate.render(candidatesEl);
  }
  const radarEl = document.getElementById('queueOpportunityRadar');
  if (radarEl) {
    DataEngine.renderOpportunityRadar(radarEl, openFromOpportunityRadar);
  }
  try { await renderTodayQueueStrip(); } catch (_) {}
  try { await renderTodayMeaningChanges(); } catch (_) {}
  renderCaseList();
}

let activeCaseId = null;

function renderCaseList() {
  const listEl = document.getElementById('caseList');
  if (!listEl) return;
  listEl.innerHTML = '';
  const cases = DataEngine.getCases();
  const countBadge = document.getElementById('caseListCountBadge');
  if (countBadge) countBadge.textContent = `${cases.length} 筆`;

  if (!cases.length) {
    const empty = document.createElement('li');
    empty.className = 'rc-empty-item muted';
    empty.textContent = '目前尚無 Investment Case，可從研究卡或上方 Model Builder 建立。';
    listEl.appendChild(empty);
    return;
  }

  cases.forEach(item => {
    const li = document.createElement('li');
    li.className = 'rc-list-card ic-list-card' + (activeCaseId === item.id ? ' rc-list-card-active' : '');
    li.dataset.caseId = item.id;

    const company = item.company || {};
    const val = item.valuation || {};
    const prof = item.valuationProfile || {};

    const badges = document.createElement('div');
    badges.className = 'rc-card-badges';
    if (company.ticker) {
      const tk = document.createElement('span');
      tk.className = 'it-badge rc-badge-ticker it-num';
      tk.textContent = company.ticker;
      badges.appendChild(tk);
    }
    if (prof.primaryMethod) {
      const pm = document.createElement('span');
      pm.className = 'it-badge it-badge-info';
      pm.textContent = prof.primaryMethod;
      badges.appendChild(pm);
    }
    const st = document.createElement('span');
    st.className = 'it-badge it-badge-neutral';
    st.textContent = item.status || 'draft';
    badges.appendChild(st);

    const titleEl = document.createElement('div');
    titleEl.className = 'rc-list-card-title';
    titleEl.textContent = item.title || item.id;

    const fmtVal = (v) => (v == null || v === '' ? '--' : Number(v).toLocaleString('en-US', { maximumFractionDigits: 2 }));
    const metrics = document.createElement('div');
    metrics.className = 'ic-list-metrics it-num';
    metrics.innerHTML = `
      <div><span class="ic-mini-label">現價</span><strong>${fmtVal(val.currentPrice)}</strong></div>
      <div><span class="ic-mini-label">Base</span><strong>${fmtVal(val.base)}</strong></div>
      <div><span class="ic-mini-label">Buy Under</span><strong>${fmtVal(val.buyUnder)}</strong></div>
    `;

    const foot = document.createElement('div');
    foot.className = 'rc-list-card-foot';
    const metaLeft = document.createElement('span');
    metaLeft.className = 'rc-list-card-meta';
    metaLeft.textContent = [company.exchange, company.currency].filter(Boolean).join(' · ') || item.id;
    const cue = document.createElement('span');
    cue.className = 'today-queue-card-cue';
    cue.textContent = '檢視估值 →';
    foot.appendChild(metaLeft);
    foot.appendChild(cue);

    li.appendChild(badges);
    li.appendChild(titleEl);
    li.appendChild(metrics);
    li.appendChild(foot);
    li.onclick = () => openInvestmentCase(item.id);
    listEl.appendChild(li);
  });
}

async function openInvestmentCase(id, options) {
  activeCaseId = id;
  document.querySelectorAll('.ic-list-card').forEach(el => {
    el.classList.toggle('rc-list-card-active', el.dataset.caseId === id);
  });
  showPage('cases', { skipHash: true });
  if (options?.replay || applyingHistory) setViewHash('cases', id);
  else pushViewHash('cases', id);
  const container = document.getElementById('caseView');
  await WorkflowEngine.renderInvestmentCase(DataEngine.getCase(id), container);
}

async function add() {
  let t = topic.value.trim();
  if (!t) return;
  const slug = t.toLowerCase().replace(/\s+/g, '-');
  await WorkflowEngine.ensureInQueue(slug, 'Manual');
  if (!DataEngine.investmentThesis.cards[slug]) {
    DataEngine.investmentThesis.cards[slug] = {
      id: slug,
      title: t,
      status: '待研究',
      related: '--',
      source: 'Manual'
    };
  }
  topic.value = '';
  render();
}

init();
