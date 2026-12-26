/**
 * View 3: 图表与脉络 (Native SVG Curves + Domain Readiness + Collapsible Infrastructure Health)
 */

import {
  fetchChartsOverview,
  fetchMarketCurves,
  fetchQuarantine,
  fetchSourcesMatrix,
  rebuildCatalog,
  resolveQuarantine,
} from '../api.js';
import {
  drawCnUsYieldSvg,
  drawFuturesSvg,
  drawMonthlyIngestionSvg,
  drawPolicyToneSvg,
} from '../charts.js';
import {
  cnDomain,
  cnRawType,
  esc,
  fmtBytes,
  LAUNCH_STATUS_CN,
  QUARANTINE_STATUS_CN,
  showToast,
  state,
} from '../state.js';

let onJumpDomainCb = null;

export function initChartsView({ onJumpDomain } = {}) {
  onJumpDomainCb = onJumpDomain || null;

  document.querySelectorAll('#curveSeg .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      selectCurve(btn.dataset.curve);
    });
  });

  const healthBar = document.getElementById('healthSummaryBar');
  healthBar?.addEventListener('click', () => toggleHealthDrawer());
  healthBar?.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      toggleHealthDrawer();
    }
  });

  document.getElementById('rebuildCatalogBtn')?.addEventListener('click', async () => {
    try {
      const d = await rebuildCatalog();
      if (d.ok) showToast(`已刷新 ${d.generated_files} 个静态 Markdown 目录`);
    } catch (err) {
      showToast(err.message || '刷新目录失败');
    }
  });
}

export async function loadChartsTab() {
  state.chartsLoaded = true;
  try {
    const [curves, overview] = await Promise.all([fetchMarketCurves(), fetchChartsOverview()]);
    state.curvesData = curves;
    state.overviewData = overview;

    if (curves[state.activeCurve] && !curves[state.activeCurve].available) {
      const firstAvail = ['futures_5m', 'cn_us_yield', 'policy_tone'].find(
        (k) => curves[k] && curves[k].available
      );
      if (firstAvail) state.activeCurve = firstAvail;
    }
    selectCurve(state.activeCurve);
    renderOverviewCharts();
    renderHealthSummary(overview.headline || {});
  } catch (err) {
    document.getElementById('mainCurveStage').innerHTML = `<div class="error-state">${esc(err.message || '加载图表数据失败')}</div>`;
  }
}

export function selectCurve(id) {
  state.activeCurve = id;
  document.querySelectorAll('#curveSeg .seg-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.curve === id);
  });
  renderActiveCurve();
}

export function renderActiveCurve() {
  if (!state.curvesData) return;
  const c = state.curvesData[state.activeCurve];
  const stage = document.getElementById('mainCurveStage');
  if (!c || !stage) return;

  document.getElementById('curveTitle').textContent = c.title || '真实市场与宏观曲线';
  document.getElementById('curveSubtitle').textContent = c.subtitle || '';

  const headEl = document.getElementById('curveHeadline');
  if (!c.available || !c.points || !c.points.length) {
    headEl.innerHTML = '';
    stage.innerHTML = `<div class="empty-state">${esc(c.subtitle || '暂无可用实采曲线数据')}</div>`;
    return;
  }

  if (state.activeCurve === 'futures_5m') {
    const sign = (c.change || 0) >= 0 ? '+' : '';
    headEl.innerHTML = `
      <div class="chart-big-num">${Number(c.latest).toFixed(3)} <span style="font-family:var(--font-ui);font-size:13px;font-weight:400;color:var(--muted)">元</span></div>
      <div class="chart-delta">区间变动 ${sign}${Number(c.change).toFixed(3)} (${sign}${Number(c.change_pct).toFixed(2)}%)</div>
    `;
    drawFuturesSvg(stage, c.points);
  } else if (state.activeCurve === 'cn_us_yield') {
    headEl.innerHTML = `
      <div class="chart-big-num">CN ${Number(c.latest_cn10y).toFixed(2)}% <span style="color:var(--faint);font-weight:400">/</span> <span style="color:var(--muted)">US ${Number(c.latest_us10y).toFixed(2)}%</span></div>
      <div class="chart-delta">中美 10Y 利差 ${c.latest_spread_bp > 0 ? '+' : ''}${c.latest_spread_bp} bp</div>
    `;
    drawCnUsYieldSvg(stage, c.points);
  } else {
    headEl.innerHTML = `
      <div class="chart-big-num">${c.latest !== null && c.latest !== undefined ? Number(c.latest).toFixed(2) : '—'}</div>
      <div class="chart-delta">最新月度语调均值</div>
    `;
    drawPolicyToneSvg(stage, c.points);
  }
}

export function renderOverviewCharts() {
  if (!state.overviewData) return;
  const ov = state.overviewData;

  const headline = ov.headline || {};
  document.getElementById('ingestionTrendSub').textContent = `累计沉淀 ${(headline.total_raw_items || 0).toLocaleString()} 篇原件 · ${fmtBytes(headline.total_raw_bytes || 0)}`;
  drawMonthlyIngestionSvg(document.getElementById('ingestionTrendStage'), ov.monthly_ingestion || []);

  const doms = ov.domain_readiness || [];
  const domStage = document.getElementById('domainBarsStage');
  if (!doms.length) {
    domStage.innerHTML = '<div class="empty-state" style="padding:36px">暂无研究假设统计</div>';
    return;
  }

  const maxCnt = Math.max(...doms.map((d) => d.count), 1);
  domStage.innerHTML = doms
    .slice(0, 7)
    .map((d) => {
      const wPct = Math.max(6, Math.round((d.count / maxCnt) * 100));
      const rPct = Math.round((d.avg_readiness || 0) * 100);
      return `
        <div class="domain-row" data-domain="${esc(d.domain)}">
          <div class="domain-row-top">
            <span class="domain-name">${esc(cnDomain(d.domain))}</span>
            <span class="domain-nums">${d.count} 条 · 通用 ${d.agnostic_count || 0} · 均就绪 ${rPct}%</span>
          </div>
          <div class="bar-track"><div class="bar-fill" style="width:${wPct}%"></div></div>
        </div>
      `;
    })
    .join('');

  domStage.querySelectorAll('.domain-row').forEach((row) => {
    row.addEventListener('click', () => {
      if (typeof onJumpDomainCb === 'function') {
        onJumpDomainCb(row.dataset.domain);
      }
    });
  });
}

function renderHealthSummary(h) {
  document.getElementById('healthSummaryText').textContent =
    `采集基建概览：${h.active_sources || 0} 源已启动 · ${h.ready_sources || 0} 就绪待跑 · ${h.needs_auth_sources || 0} 需登录 · ${h.blocked_sources || 0} 受限 · 隔离区待审 ${h.quarantine_open || 0} 条`;
}

async function toggleHealthDrawer() {
  state.healthOpen = !state.healthOpen;
  document.getElementById('healthBody')?.classList.toggle('hidden', !state.healthOpen);
  const lbl = document.getElementById('healthToggleLabel');
  if (lbl) lbl.textContent = state.healthOpen ? '收起明细' : '展开明细';
  if (state.healthOpen) await loadHealthDetails();
}

async function loadHealthDetails() {
  try {
    const [matrix, quar] = await Promise.all([fetchSourcesMatrix(), fetchQuarantine(50)]);
    const stDot = {
      active_with_data: '<span style="color:var(--dot-ok)">● 已启动</span>',
      ready_not_run: '<span style="color:var(--accent)">● 就绪待跑</span>',
      needs_auth_or_tool: '<span style="color:var(--dot-warn)">◐ 需登录</span>',
      blocked: '<span style="color:var(--muted)">○ 受限</span>',
    };

    document.getElementById('healthSourcesWrap').innerHTML = `
      <table class="clean-table">
        <thead><tr><th>状态</th><th>信源</th><th>条数</th><th>最新日期</th><th>备注 / 替代</th></tr></thead>
        <tbody>${(matrix.sources || [])
          .map((s) => {
            const note = [s.notes, s.blocked_reason, s.alternative ? `替代：${s.alternative}` : '']
              .filter(Boolean)
              .join(' · ');
            return `
              <tr>
                <td style="white-space:nowrap">${stDot[s.launch_status] || esc(LAUNCH_STATUS_CN[s.launch_status] || '未知状态')}</td>
                <td><strong>${esc(s.name)}</strong></td>
                <td>${(s.count || 0).toLocaleString()}</td>
                <td style="white-space:nowrap">${esc(s.max_date || '—')}</td>
                <td style="font-size:13px;color:var(--muted)">${esc(note || '—')}</td>
              </tr>
            `;
          })
          .join('')}</tbody>
      </table>
    `;

    const quarList = Array.isArray(quar) ? quar : quar.items || [];
    const quarWrap = document.getElementById('healthQuarWrap');
    if (!quarList.length) {
      quarWrap.innerHTML = '<p style="font-size:13.5px;color:var(--muted);margin:0">隔离区干净，暂无异常拦截记录。</p>';
      return;
    }

    quarWrap.innerHTML = `
      <table class="clean-table">
        <thead><tr><th>时间</th><th>来源</th><th>原因</th><th>状态</th><th></th></tr></thead>
        <tbody>${quarList
          .map(
            (q) => `
          <tr>
            <td style="white-space:nowrap">${esc((q.detected_at || '').slice(0, 16))}</td>
            <td>${esc(cnRawType(q.source_type))}</td>
            <td>${esc(q.reason_detail ? q.reason_detail.slice(0, 60) : q.reason_code || '质检拦截')}</td>
            <td>${esc(QUARANTINE_STATUS_CN[q.resolved_status] || '待审')}</td>
            <td><button class="text-btn quar-ignore-btn" type="button" data-qid="${esc(q.quarantine_id)}">忽略</button></td>
          </tr>
        `
          )
          .join('')}</tbody>
      </table>
    `;

    quarWrap.querySelectorAll('.quar-ignore-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        try {
          await resolveQuarantine(btn.dataset.qid, 'discarded');
          showToast('已标记忽略');
          loadHealthDetails();
        } catch (err) {
          showToast(err.message || '操作失败');
        }
      });
    });
  } catch (err) {
    document.getElementById('healthSourcesWrap').innerHTML = `<div class="error-state">${esc(err.message || '加载基建状态失败')}</div>`;
  }
}
