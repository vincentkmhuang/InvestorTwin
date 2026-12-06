const KeyPriceApp = (() => {
  let activeWindow = '1y';
  let currentAnalysis = null;
  let searchTimer = null;

  const DEFAULT_QUICK = [
    { ticker: '2330', name: '台積電' },
    { ticker: '3324', name: '雙鴻' },
    { ticker: '3017', name: '奇鋐' },
    { ticker: '2382', name: '廣達' },
    { ticker: '2308', name: '台達電' },
    { ticker: '3363', name: '上詮' },
    { ticker: '6805', name: '富世達' },
    { ticker: '0050', name: '元大台灣50' }
  ];

  function esc(v) {
    return String(v ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function fmt(v, d = 2) {
    if (v == null || !Number.isFinite(Number(v))) return '--';
    return Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  }

  function fmtSigned(v, d = 2, suffix = '') {
    if (v == null || !Number.isFinite(Number(v))) return '--';
    const n = Number(v);
    return (n > 0 ? '+' : '') + fmt(n, d) + suffix;
  }

  function setStatus(msg, isError = false) {
    const el = document.getElementById('kpStatusBar');
    if (!el) return;
    el.textContent = msg || '';
    el.className = 'kp-status' + (isError ? ' is-error' : '');
    el.style.display = msg ? 'block' : 'none';
  }

  async function loadQuickChips() {
    let items = DEFAULT_QUICK.slice();
    try {
      const res = await fetch('/api/recent');
      if (res.ok) {
        const data = await res.json();
        const recent = Array.isArray(data.recent) ? data.recent : [];
        const seen = new Set(recent.map(r => r.ticker));
        items = [...recent, ...DEFAULT_QUICK.filter(x => !seen.has(x.ticker))].slice(0, 10);
      }
    } catch (_) {}

    const wrap = document.getElementById('kpQuickChips');
    if (!wrap) return;
    wrap.innerHTML = items.map(it =>
      `<button type="button" class="kp-chip-btn kp-num" data-q="${esc(it.ticker)}">${esc(it.ticker)} ${esc(it.name)}</button>`
    ).join('');
    wrap.querySelectorAll('button').forEach(btn => {
      btn.onclick = () => {
        const q = btn.getAttribute('data-q');
        document.getElementById('kpQueryInput').value = q;
        runAnalysis(q, false);
      };
    });
  }

  async function handleSuggest(query) {
    const box = document.getElementById('kpSuggestBox');
    if (!box) return;
    const q = String(query || '').trim();
    if (!q) {
      box.style.display = 'none';
      return;
    }
    try {
      const res = await fetch('/api/search?q=' + encodeURIComponent(q));
      if (!res.ok) return;
      const data = await res.json();
      const items = Array.isArray(data.items) ? data.items : [];
      if (!items.length) {
        box.style.display = 'none';
        return;
      }
      box.innerHTML = items.map(it => `
        <div class="kp-suggest-item" data-tk="${esc(it.ticker)}" data-lbl="${esc(it.ticker + ' ' + it.name)}">
          <span><strong class="kp-num">${esc(it.ticker)}</strong> ${esc(it.name)}</span>
          <span class="kp-pill kp-pill-neutral">${it.market === 'OTC' ? '上櫃 TPEx' : '上市 TWSE'}</span>
        </div>
      `).join('');
      box.style.display = 'block';
      box.querySelectorAll('.kp-suggest-item').forEach(row => {
        row.onclick = () => {
          document.getElementById('kpQueryInput').value = row.getAttribute('data-lbl');
          box.style.display = 'none';
          runAnalysis(row.getAttribute('data-tk'), false);
        };
      });
    } catch (_) {}
  }

  async function runAnalysis(queryOverride, forceRefresh = false) {
    const input = document.getElementById('kpQueryInput');
    const q = String(queryOverride ?? input?.value ?? '').trim();
    if (!q) {
      setStatus('請先輸入台股股號或公司簡稱（例如：2330、台積電、3324、雙鴻）。', true);
      return;
    }
    const btn = document.getElementById('kpAnalyzeBtn');
    if (btn) btn.disabled = true;
    setStatus(`正在抓取「${q}」${activeWindow === '6m' ? '近半年' : '近一年'}台股日K並計算六維度關鍵價位...`, false);
    try {
      const url = `/api/analyze?q=${encodeURIComponent(q)}&window=${encodeURIComponent(activeWindow)}&refresh=${forceRefresh ? '1' : '0'}`;
      const res = await fetch(url, { cache: 'no-store' });
      const data = await res.json();
      if (!res.ok || !data.ok || !data.analysis) {
        setStatus(data.message || '抓取或分析失敗，請確認股號與網路連線。', true);
        return;
      }
      currentAnalysis = data.analysis;
      setStatus('');
      renderAll(currentAnalysis);
      await loadNotes(currentAnalysis.stock.ticker);
      await loadQuickChips();
    } catch (err) {
      setStatus('無法連線至本機伺服器：' + (err?.message || String(err)), true);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function renderAll(a) {
    document.getElementById('kpResultRoot').style.display = 'block';

    // Hero header
    document.getElementById('kpTickerBadge').textContent = a.stock.ticker;
    document.getElementById('kpStockName').textContent = a.stock.name;
    document.getElementById('kpMarketBadge').textContent = a.stock.market === 'OTC' ? '上櫃 TPEx' : '上市 TWSE';
    document.getElementById('kpWindowBadge').textContent = `${a.windowLabel} · ${a.barsCount} 交易日`;

    const src = a.source || {};
    const adjNote = src.priceAdjusted ? '已還原除權息' : '⚠ 未還原除權息（官方備援）';
    const cacheNote = src.fromCache ? '本機快取' : '即時更新';
    document.getElementById('kpSourceMeta').textContent =
      `資料截至：${a.asOf}｜來源：${src.sourceLabel || '--'}（${adjNote} · ${cacheNote}）｜${a.governanceNote}`;

    const q = a.quote;
    const dirCls = q.dayChange > 0 ? 'dir-up' : (q.dayChange < 0 ? 'dir-down' : 'dir-flat');
    const closeEl = document.getElementById('kpClosePrice');
    const deltaEl = document.getElementById('kpDayDelta');
    closeEl.textContent = fmt(q.close, 2);
    closeEl.className = 'kp-price-main kp-num ' + dirCls;
    deltaEl.textContent = `${fmtSigned(q.dayChange, 2)} (${fmtSigned(q.dayChangePct, 2, '%')})`;
    deltaEl.className = 'kp-price-delta kp-num ' + dirCls;

    // Active structural signals strip
    const sigStrip = document.getElementById('kpSignalsStrip');
    const sigs = a.activeSignals || [];
    sigStrip.innerHTML = sigs.map(s => {
      let cls = 'kp-pill-neutral';
      if (s.kind === 'BULL_STRUCTURE') cls = 'kp-pill-up';
      else if (s.kind === 'BEAR_STRUCTURE') cls = 'kp-pill-down';
      else if (s.kind === 'LEFT_SIDE_EXTREME') cls = 'kp-pill-info';
      else if (s.kind === 'OVEREXTENDED_EXTREME') cls = 'kp-pill-warn';
      return `<span class="kp-pill ${cls}" title="${esc(s.detail)}">${esc(s.badge)}</span>`;
    }).join('');

    // Top 4 KPI tiles
    const ind = a.indicators;
    const ma20 = ind.ma20 || {};
    const ma60 = ind.ma60 || {};
    const wbb = ind.weeklyBB || {};
    const vpoc = a.volumeProfile?.vpoc;
    const phl = ind.priorHighLow || {};
    document.getElementById('kpKpiGrid').innerHTML = `
      <div class="kp-kpi-tile">
        <div class="kp-kpi-label">月線（MA20）位置與最新穿越</div>
        <div class="kp-kpi-val kp-num">${fmt(ma20.value)} <small class="${ma20.position === 'ABOVE' ? 'dir-up' : 'dir-down'}">(${fmtSigned(ma20.biasPct, 2, '%')})</small></div>
        <div class="kp-kpi-sub">${esc(ma20.lastCrossDate ? `${ma20.lastCrossType === 'BREAKOUT' ? '突破' : '跌破'}於 ${ma20.lastCrossDate}（已 ${(ma20.barsSinceCross ?? 0) + 1} 日）` : '維持原趨勢區間')}</div>
      </div>
      <div class="kp-kpi-tile">
        <div class="kp-kpi-label">季線（MA60）位置與最新穿越</div>
        <div class="kp-kpi-val kp-num">${fmt(ma60.value)} <small class="${ma60.position === 'ABOVE' ? 'dir-up' : 'dir-down'}">(${fmtSigned(ma60.biasPct, 2, '%')})</small></div>
        <div class="kp-kpi-sub">${esc(ma60.lastCrossDate ? `${ma60.lastCrossType === 'BREAKOUT' ? '突破' : '跌破'}於 ${ma60.lastCrossDate}（已 ${(ma60.barsSinceCross ?? 0) + 1} 日）` : '維持原趨勢區間')}</div>
      </div>
      <div class="kp-kpi-tile">
        <div class="kp-kpi-label">週線布林通道 ±2σ（Handbook 4.4）</div>
        <div class="kp-kpi-val kp-num">Z = ${fmtSigned(wbb.zScore, 2)}σ</div>
        <div class="kp-kpi-sub kp-num">下軌 ${fmt(wbb.lower)} ｜ 中軌 ${fmt(wbb.mid)} ｜ 上軌 ${fmt(wbb.upper)}</div>
      </div>
      <div class="kp-kpi-tile">
        <div class="kp-kpi-label">成交密集核心（VPOC）與前高／前低</div>
        <div class="kp-kpi-val kp-num">${vpoc ? `${fmt(vpoc.low)}–${fmt(vpoc.high)}` : '--'}</div>
        <div class="kp-kpi-sub kp-num">前高 ${phl.nearestOverheadHigh ? fmt(phl.nearestOverheadHigh.price) : fmt(q.windowHigh)} ｜ 前低 ${phl.nearestUnderlyingLow ? fmt(phl.nearestUnderlyingLow.price) : fmt(q.windowLow)}</div>
      </div>
    `;

    renderChart(a);
    renderZones(a);
    renderStructureDetails(a);
  }

  function renderChart(a) {
    const svg = document.getElementById('kpChartSvg');
    if (!svg) return;
    const bars = a.chartBars || [];
    if (!bars.length) return;

    const showZones = document.getElementById('tgZones')?.checked !== false;
    const showBB = document.getElementById('tgBB')?.checked !== false;
    const showMA20 = document.getElementById('tgMA20')?.checked !== false;
    const showMA60 = document.getElementById('tgMA60')?.checked !== false;
    const showMA240 = document.getElementById('tgMA240')?.checked !== false;
    const showVP = document.getElementById('tgVP')?.checked !== false;

    const W = 1120, H = 460;
    const padL = 62, padT = 22, padB = 34;
    const vpWidth = showVP ? 165 : 18;
    const chartW = W - padL - vpWidth - 16;
    const priceH = 315;
    const volTop = padT + priceH + 14;
    const volH = H - volTop - padB;

    const allPrices = [];
    bars.forEach(b => {
      allPrices.push(b.low, b.high);
      if (showBB && b.bbUpper) allPrices.push(b.bbUpper);
      if (showBB && b.bbLower) allPrices.push(b.bbLower);
    });
    const minP = Math.min(...allPrices) * 0.985;
    const maxP = Math.max(...allPrices) * 1.015;
    const pSpan = Math.max(maxP - minP, 0.01);
    const maxV = Math.max(...bars.map(b => b.volume || 0), 1);

    const xOf = (i) => padL + ((i + 0.5) / bars.length) * chartW;
    const yOf = (p) => padT + ((maxP - p) / pSpan) * priceH;
    const candleW = Math.max(1.5, Math.min(8, (chartW / bars.length) * 0.68));

    let parts = [];

    // Grid lines & Y-axis labels
    const ticks = 6;
    for (let t = 0; t <= ticks; t++) {
      const val = minP + (pSpan * t) / ticks;
      const y = yOf(val);
      parts.push(`<line x1="${padL}" y1="${y.toFixed(1)}" x2="${padL + chartW}" y2="${y.toFixed(1)}" stroke="#E2E8F0" stroke-width="1"/>`);
      parts.push(`<text x="${padL - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="#64748B">${val.toFixed(val >= 100 ? 0 : 1)}</text>`);
    }

    // Key Price Zones horizontal bands
    if (showZones) {
      (a.keyPriceZones || []).forEach(z => {
        const y1 = Math.max(padT, yOf(z.high));
        const y2 = Math.min(padT + priceH, yOf(z.low));
        if (y2 < padT || y1 > padT + priceH) return;
        const h = Math.max(3, y2 - y1);
        const fill = z.role === 'RESISTANCE'
          ? 'rgba(220, 38, 38, 0.09)'
          : (z.role === 'SUPPORT' ? 'rgba(22, 163, 74, 0.10)' : 'rgba(37, 99, 235, 0.11)');
        const stroke = z.role === 'RESISTANCE' ? '#DC2626' : (z.role === 'SUPPORT' ? '#16A34A' : '#2563EB');
        parts.push(`<rect x="${padL}" y="${y1.toFixed(1)}" width="${chartW}" height="${h.toFixed(1)}" fill="${fill}"/>`);
        const yc = yOf(z.center);
        if (yc >= padT && yc <= padT + priceH) {
          parts.push(`<line x1="${padL}" y1="${yc.toFixed(1)}" x2="${padL + chartW}" y2="${yc.toFixed(1)}" stroke="${stroke}" stroke-width="1" stroke-dasharray="4 3" opacity="0.75"/>`);
          parts.push(`<text x="${padL + 6}" y="${(yc - 3).toFixed(1)}" font-size="10.5" font-weight="700" fill="${stroke}">${esc(z.roleZh)} ${z.low.toFixed(1)}–${z.high.toFixed(1)} (${esc(z.strengthZh)})</text>`);
        }
      });
    }

    // Bollinger Bands shaded area
    if (showBB) {
      const upPts = [];
      const loPts = [];
      bars.forEach((b, i) => {
        if (b.bbUpper != null && b.bbLower != null) {
          upPts.push(`${xOf(i).toFixed(1)},${yOf(b.bbUpper).toFixed(1)}`);
          loPts.unshift(`${xOf(i).toFixed(1)},${yOf(b.bbLower).toFixed(1)}`);
        }
      });
      if (upPts.length >= 2) {
        parts.push(`<polygon points="${upPts.join(' ')} ${loPts.join(' ')}" fill="rgba(148, 163, 184, 0.15)"/>`);
        parts.push(`<polyline points="${upPts.join(' ')}" fill="none" stroke="#94A3B8" stroke-width="1" stroke-dasharray="2 2"/>`);
        parts.push(`<polyline points="${loPts.reverse().join(' ')}" fill="none" stroke="#94A3B8" stroke-width="1" stroke-dasharray="2 2"/>`);
      }
    }

    // Candlesticks + bottom volume bars (Taiwan: red up, green down)
    bars.forEach((b, i) => {
      const cx = xOf(i);
      const isUp = b.close >= b.open;
      const color = isUp ? '#DC2626' : '#16A34A';
      const yH = yOf(b.high), yL = yOf(b.low);
      const yO = yOf(b.open), yC = yOf(b.close);
      const bodyTop = Math.min(yO, yC);
      const bodyH = Math.max(1.2, Math.abs(yC - yO));
      parts.push(`<line x1="${cx.toFixed(1)}" y1="${yH.toFixed(1)}" x2="${cx.toFixed(1)}" y2="${yL.toFixed(1)}" stroke="${color}" stroke-width="1"/>`);
      parts.push(`<rect x="${(cx - candleW / 2).toFixed(1)}" y="${bodyTop.toFixed(1)}" width="${candleW.toFixed(1)}" height="${bodyH.toFixed(1)}" fill="${color}"/>`);

      const vh = ((b.volume || 0) / maxV) * volH;
      parts.push(`<rect x="${(cx - candleW / 2).toFixed(1)}" y="${(volTop + volH - vh).toFixed(1)}" width="${candleW.toFixed(1)}" height="${Math.max(1, vh).toFixed(1)}" fill="${color}" opacity="0.45"/>`);
    });

    // Moving Average lines
    const drawMA = (field, stroke, sw) => {
      const pts = [];
      bars.forEach((b, i) => {
        if (b[field] != null) pts.push(`${xOf(i).toFixed(1)},${yOf(b[field]).toFixed(1)}`);
      });
      if (pts.length >= 2) {
        parts.push(`<polyline points="${pts.join(' ')}" fill="none" stroke="${stroke}" stroke-width="${sw}"/>`);
      }
    };
    if (showMA20) drawMA('ma20', '#D97706', 1.6);
    if (showMA60) drawMA('ma60', '#2563EB', 1.8);
    if (showMA240) drawMA('ma240', '#7C3AED', 1.6);

    // X-axis date ticks
    const stepIdx = Math.max(1, Math.floor(bars.length / 6));
    for (let i = 0; i < bars.length; i += stepIdx) {
      parts.push(`<text x="${xOf(i).toFixed(1)}" y="${H - 10}" text-anchor="middle" font-size="10.5" fill="#64748B">${bars[i].date.slice(2)}</text>`);
    }

    // Right-side Volume Profile Histogram
    if (showVP && a.volumeProfile && Array.isArray(a.volumeProfile.bins)) {
      const vpLeft = padL + chartW + 14;
      const vpMaxW = vpWidth - 18;
      const bins = a.volumeProfile.bins;
      const maxBinVol = Math.max(...bins.map(bn => bn.volume || 0), 1);
      const vpocIdx = a.volumeProfile.vpoc ? a.volumeProfile.vpoc.index : -1;
      const valP = a.volumeProfile.val;
      const vahP = a.volumeProfile.vah;

      parts.push(`<line x1="${vpLeft}" y1="${padT}" x2="${vpLeft}" y2="${padT + priceH}" stroke="#CBD5E1" stroke-width="1"/>`);
      parts.push(`<text x="${vpLeft + 4}" y="${padT - 6}" font-size="10.5" font-weight="600" fill="#475569">成交量分布 (VP)</text>`);
      bins.forEach(bn => {
        const y1 = Math.max(padT, yOf(bn.high));
        const y2 = Math.min(padT + priceH, yOf(bn.low));
        if (y2 <= y1) return;
        const bw = ((bn.volume || 0) / maxBinVol) * vpMaxW;
        let fill = 'rgba(100, 116, 139, 0.28)';
        if (bn.index === vpocIdx) fill = 'rgba(37, 99, 235, 0.72)';
        else if (valP != null && vahP != null && bn.center >= valP && bn.center <= vahP) fill = 'rgba(37, 99, 235, 0.30)';
        parts.push(`<rect x="${vpLeft + 1}" y="${y1.toFixed(1)}" width="${Math.max(1, bw).toFixed(1)}" height="${Math.max(1.5, y2 - y1 - 0.8).toFixed(1)}" fill="${fill}"/>`);
      });
    }

    // Crosshair group + interactive overlay
    parts.push(`<line id="kpCrossX" x1="0" y1="${padT}" x2="0" y2="${volTop + volH}" stroke="#64748B" stroke-width="1" stroke-dasharray="3 3" style="display:none"/>`);
    parts.push(`<rect id="kpHitRect" x="${padL}" y="${padT}" width="${chartW}" height="${volTop + volH - padT}" fill="transparent" style="cursor:crosshair"/>`);

    svg.innerHTML = parts.join('');

    const hit = document.getElementById('kpHitRect');
    const cross = document.getElementById('kpCrossX');
    const tip = document.getElementById('kpTooltip');
    if (hit && cross && tip) {
      hit.onmousemove = (evt) => {
        const rect = svg.getBoundingClientRect();
        const relX = ((evt.clientX - rect.left) / rect.width) * W;
        const idx = Math.max(0, Math.min(bars.length - 1, Math.floor(((relX - padL) / chartW) * bars.length)));
        const b = bars[idx];
        const cx = xOf(idx);
        cross.setAttribute('x1', cx.toFixed(1));
        cross.setAttribute('x2', cx.toFixed(1));
        cross.style.display = 'block';
        const lots = Math.round((b.volume || 0) / 1000).toLocaleString('en-US');
        tip.innerHTML =
          `<strong>${b.date}</strong>｜開 ${fmt(b.open)} · 高 ${fmt(b.high)} · 低 ${fmt(b.low)} · <strong>收 ${fmt(b.close)}</strong><br>` +
          `成交量 ${lots} 張｜月線 ${fmt(b.ma20)}｜季線 ${fmt(b.ma60)}｜年線 ${fmt(b.ma240)}`;
        tip.style.display = 'block';
      };
      hit.onmouseleave = () => {
        cross.style.display = 'none';
        tip.style.display = 'none';
      };
    }
  }

  function renderZones(a) {
    const list = document.getElementById('kpZonesList');
    const zones = a.keyPriceZones || [];
    if (!zones.length) {
      list.innerHTML = '<p class="kp-meta">目前沒有可計算的關鍵價位帶。</p>';
      return;
    }
    list.innerHTML = zones.map(z => {
      const roleCls = z.role === 'RESISTANCE' ? 'kp-pill-up' : (z.role === 'SUPPORT' ? 'kp-pill-down' : 'kp-pill-info');
      const strCls = z.strength === 'STRONG' ? 'kp-pill-warn' : 'kp-pill-neutral';
      return `<div class="kp-zone-item role-${esc(z.role)}">
        <div class="kp-zone-head">
          <div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px">
            <span class="kp-pill ${roleCls}">${esc(z.roleZh)}</span>
            <span class="kp-zone-price kp-num">${fmt(z.low)} – ${fmt(z.high)}</span>
            <span class="kp-pill ${strCls}">強度：${esc(z.strengthZh)}（${z.factorCount} 因子匯聚）</span>
          </div>
          <span class="kp-num" style="font-weight:700;font-size:13px;color:var(--kp-text-secondary)">距現價 ${fmtSigned(z.distancePct, 2, '%')}</span>
        </div>
        <div class="kp-zone-tags">${(z.tags || []).map(t => `<span class="kp-pill kp-pill-neutral">${esc(t)}</span>`).join('')}</div>
        <ul class="kp-zone-reasons">${(z.reasons || []).map(r => `<li>${esc(r)}</li>`).join('')}</ul>
      </div>`;
    }).join('');
  }

  function renderStructureDetails(a) {
    const ind = a.indicators;
    const phl = ind.priorHighLow || {};
    const gaps = ind.unfilledGaps || [];
    const dbb = ind.dailyBB || {};
    const wbb = ind.weeklyBB || {};
    document.getElementById('kpStructureDetails').innerHTML = `
      <div class="kp-struct-box">
        <h4>突破／跌破月線與季線追蹤</h4>
        <p>${esc(ind.ma20?.summary || '--')}</p>
        <p>${esc(ind.ma60?.summary || '--')}</p>
        <p class="kp-num">半年線 MA120：${fmt(ind.ma120)}｜年線 MA240：${fmt(ind.ma240)}</p>
      </div>
      <div class="kp-struct-box">
        <h4>突破／跌破前高與前低檢核</h4>
        <p>${esc(phl.breakoutPriorHigh ? phl.breakoutPriorHigh.summary : '近 15 日無新突破前高事件。')}</p>
        <p>${esc(phl.breakdownPriorLow ? phl.breakdownPriorLow.summary : '近 15 日無新跌破前低事件。')}</p>
        <p class="kp-num">最近上方前高：${phl.nearestOverheadHigh ? `${fmt(phl.nearestOverheadHigh.price)}（${phl.nearestOverheadHigh.date}）` : '已創區間新高'}<br>最近下方前低：${phl.nearestUnderlyingLow ? `${fmt(phl.nearestUnderlyingLow.price)}（${phl.nearestUnderlyingLow.date}）` : '已觸區間新低'}</p>
      </div>
      <div class="kp-struct-box">
        <h4>布林通道 ±2σ 與未回補跳空缺口</h4>
        <p class="kp-num">日線 BB(20)：${fmt(dbb.lower)} / ${fmt(dbb.mid)} / ${fmt(dbb.upper)}（Z=${fmtSigned(dbb.zScore, 2)}σ）</p>
        <p class="kp-num">週線 BB(20W)：${fmt(wbb.lower)} / ${fmt(wbb.mid)} / ${fmt(wbb.upper)}（Z=${fmtSigned(wbb.zScore, 2)}σ）</p>
        <p>${gaps.length ? gaps.map(g => `${g.date} ${g.direction === 'UP' ? '向上' : '向下'}缺口 ${fmt(g.low)}–${fmt(g.high)} (${g.gapPct}%)`).join('；') : '觀察區間內無未回補 ≥2% 跳空缺口。'}</p>
      </div>
    `;
  }

  async function loadNotes(ticker) {
    const list = document.getElementById('kpNotesList');
    if (!list) return;
    try {
      const res = await fetch('/api/notes?ticker=' + encodeURIComponent(ticker));
      const data = await res.json();
      const notes = Array.isArray(data.notes) ? data.notes : [];
      if (!notes.length) {
        list.innerHTML = '<li class="kp-meta">尚無此標的的個人觀察筆記。</li>';
        return;
      }
      list.innerHTML = notes.map(n => `
        <li class="kp-note-item">
          <div>
            <div class="kp-meta kp-num">${esc(n.date)}｜期間 ${esc(n.window || '1y')}${n.priceAtNote != null ? `｜當時收盤 ${fmt(n.priceAtNote)}` : ''}</div>
            <div style="margin-top:4px">${esc(n.text)}</div>
          </div>
          <button type="button" class="kp-note-del" data-del-id="${esc(n.id)}">刪除</button>
        </li>
      `).join('');
      list.querySelectorAll('[data-del-id]').forEach(btn => {
        btn.onclick = async () => {
          await fetch('/api/notes', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ action: 'delete', ticker, id: btn.getAttribute('data-del-id') })
          });
          await loadNotes(ticker);
        };
      });
    } catch (_) {}
  }

  function init() {
    const form = document.getElementById('kpSearchForm');
    const input = document.getElementById('kpQueryInput');
    const box = document.getElementById('kpSuggestBox');

    form.onsubmit = (e) => {
      e.preventDefault();
      box.style.display = 'none';
      runAnalysis(input.value, false);
    };

    input.oninput = () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => handleSuggest(input.value), 160);
    };
    document.addEventListener('click', (e) => {
      if (!e.target.closest('.kp-input-wrap')) box.style.display = 'none';
    });

    document.querySelectorAll('.kp-win-btn').forEach(btn => {
      btn.onclick = () => {
        activeWindow = btn.getAttribute('data-win') || '1y';
        document.querySelectorAll('.kp-win-btn').forEach(b => b.classList.toggle('active', b === btn));
        if (currentAnalysis) runAnalysis(currentAnalysis.stock.ticker, false);
      };
    });

    document.getElementById('kpRefreshBtn').onclick = () => {
      const q = currentAnalysis ? currentAnalysis.stock.ticker : input.value;
      runAnalysis(q, true);
    };

    ['tgZones', 'tgBB', 'tgMA20', 'tgMA60', 'tgMA240', 'tgVP'].forEach(id => {
      const cb = document.getElementById(id);
      if (cb) cb.onchange = () => { if (currentAnalysis) renderChart(currentAnalysis); };
    });

    document.getElementById('kpSaveNoteBtn').onclick = async () => {
      if (!currentAnalysis) return;
      const ta = document.getElementById('kpNoteInput');
      const text = String(ta?.value || '').trim();
      if (!text) return;
      await fetch('/api/notes', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action: 'add',
          ticker: currentAnalysis.stock.ticker,
          window: activeWindow,
          priceAtNote: currentAnalysis.quote.close,
          text
        })
      });
      ta.value = '';
      await loadNotes(currentAnalysis.stock.ticker);
    };

    loadQuickChips();
  }

  return { init };
})();

window.addEventListener('DOMContentLoaded', KeyPriceApp.init);
